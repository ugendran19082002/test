from datetime import datetime
from config import Config
from logger_config import debug_logger, trade_logger


class PullbackStateMachine:
    """
    State machine for tracking breakout → pullback → entry flow.
    Solves timing race condition in original implementation.
    
    States:
        IDLE: No active breakout
        WAITING_FOR_PULLBACK: Breakout detected, waiting for pullback
        PULLBACK_CONFIRMED: Valid pullback detected, waiting for entry trigger
        ENTRY_TRIGGERED: Entry condition met
        TIMEOUT: Pullback wait exceeded max candles
    """
    
    def __init__(self):
        self.state = "IDLE"
        self.breakout_candle = None
        self.breakout_timestamp = None
        self.pullback_candle = None
        self.candles_since_breakout = 0
        self.max_wait_candles = Config.MAX_PULLBACK_WAIT_CANDLES
        self.direction = None
        debug_logger.debug("[PullbackStateMachine] Initialized")
    
    def on_breakout_detected(self, breakout_candle, direction):
        """
        Called when breakout is confirmed.
        """
        debug_logger.info(f"[PullbackStateMachine] Breakout detected: {direction} @ {breakout_candle['close']:.2f}")
        self.state = "WAITING_FOR_PULLBACK"
        self.breakout_candle = breakout_candle.to_dict()
        self.breakout_timestamp = Config.get_current_time()
        self.candles_since_breakout = 0
        self.direction = direction
        debug_logger.debug(f"    State: IDLE → WAITING_FOR_PULLBACK")
    
    def check_pullback(self, df_5m, pdh, pdl):
        """
        Checks if pullback has occurred and is valid.
        Called on every 5m candle update.
        """
        debug_logger.debug(f"[PullbackStateMachine.check_pullback] State: {self.state}")
        
        if self.state != "WAITING_FOR_PULLBACK":
            return self.state, None
        
        self.candles_since_breakout += 1
        debug_logger.debug(f"    Candles since breakout: {self.candles_since_breakout}/{self.max_wait_candles}")
        
        # Timeout check
        if self.candles_since_breakout > self.max_wait_candles:
            debug_logger.debug(f"    ⏰ TIMEOUT after {self.candles_since_breakout} candles")
            self.reset()
            return "TIMEOUT", None
        
        if len(df_5m) < 2:
            debug_logger.warning(f"    ⚠️ Insufficient 5m data")
            return "WAITING", None
        
        current_candle = df_5m.iloc[-1]
        prev_candle = df_5m.iloc[-2]
        
        breakout_mid = (self.breakout_candle['high'] + self.breakout_candle['low']) / 2
        
        debug_logger.debug(f"    Prev candle: O={prev_candle['open']:.2f}, C={prev_candle['close']:.2f}, H={prev_candle['high']:.2f}, L={prev_candle['low']:.2f}")
        debug_logger.debug(f"    Breakout mid: {breakout_mid:.2f}")
        
        if self.direction == "BUY":
            # Check for bearish pullback candle
            is_pullback_candle = prev_candle['close'] < prev_candle['open']
            debug_logger.debug(f"    Is bearish pullback: {is_pullback_candle}")
            
            # Retracement check (not too deep - stay above 50%)
            retracement_ok = prev_candle['low'] > breakout_mid
            debug_logger.debug(f"    Retracement OK (low > mid): {retracement_ok}")
            
            # Stay above PDH (don't close back below breakout level)
            above_pdh = prev_candle['close'] > pdh if pdh else True
            debug_logger.debug(f"    Above PDH: {above_pdh}")
            
            # Weak volume (healthy pullback)
            low_volume = prev_candle['volume'] < self.breakout_candle['volume']
            debug_logger.debug(f"    Low volume: {low_volume} (pb: {prev_candle['volume']:.0f}, bo: {self.breakout_candle['volume']:.0f})")
            
            if is_pullback_candle and retracement_ok and above_pdh and low_volume:
                self.state = "PULLBACK_CONFIRMED"
                self.pullback_candle = prev_candle.to_dict()
                debug_logger.info(f"    ✅ PULLBACK CONFIRMED")
                debug_logger.debug(f"    State: WAITING_FOR_PULLBACK → PULLBACK_CONFIRMED")
                return "PULLBACK_CONFIRMED", {
                    "pullback_low": prev_candle['low'],
                    "pullback_high": prev_candle['high'],
                    "pullback_volume": prev_candle['volume']
                }
        
        elif self.direction == "SELL":
            # Check for bullish pullback candle
            is_pullback_candle = prev_candle['close'] > prev_candle['open']
            debug_logger.debug(f"    Is bullish pullback: {is_pullback_candle}")
            
            # Retracement check (not too deep - stay below 50%)
            retracement_ok = prev_candle['high'] < breakout_mid
            debug_logger.debug(f"    Retracement OK (high < mid): {retracement_ok}")
            
            # Stay below PDL
            below_pdl = prev_candle['close'] < pdl if pdl else True
            debug_logger.debug(f"    Below PDL: {below_pdl}")
            
            # Weak volume
            low_volume = prev_candle['volume'] < self.breakout_candle['volume']
            debug_logger.debug(f"    Low volume: {low_volume} (pb: {prev_candle['volume']:.0f}, bo: {self.breakout_candle['volume']:.0f})")
            
            if is_pullback_candle and retracement_ok and below_pdl and low_volume:
                self.state = "PULLBACK_CONFIRMED"
                self.pullback_candle = prev_candle.to_dict()
                debug_logger.info(f"    ✅ PULLBACK CONFIRMED")
                debug_logger.debug(f"    State: WAITING_FOR_PULLBACK → PULLBACK_CONFIRMED")
                return "PULLBACK_CONFIRMED", {
                    "pullback_low": prev_candle['low'],
                    "pullback_high": prev_candle['high'],
                    "pullback_volume": prev_candle['volume']
                }
        
        debug_logger.debug(f"    ⏳ Still waiting for pullback...")
        return "WAITING", None
    
    def check_entry_trigger(self, current_candle):
        """
        Checks if entry trigger has occurred after pullback.
        """
        debug_logger.debug(f"[PullbackStateMachine.check_entry_trigger] State: {self.state}")
        
        if self.state != "PULLBACK_CONFIRMED":
            return False, None
        
        debug_logger.debug(f"    Current candle: C={current_candle['close']:.2f}")
        debug_logger.debug(f"    Pullback: H={self.pullback_candle['high']:.2f}, L={self.pullback_candle['low']:.2f}")
        
        if self.direction == "BUY":
            # Entry: Close breaks above pullback high
            if current_candle['close'] > self.pullback_candle['high']:
                self.state = "ENTRY_TRIGGERED"
                entry_price = current_candle['close']
                trade_logger.info(f"🚀 ENTRY TRIGGERED: BUY @ {entry_price:.2f}")
                debug_logger.debug(f"    State: PULLBACK_CONFIRMED → ENTRY_TRIGGERED")
                return True, entry_price
            else:
                debug_logger.debug(f"    ⏳ Waiting for close > {self.pullback_candle['high']:.2f}")
        
        elif self.direction == "SELL":
            # Entry: Close breaks below pullback low
            if current_candle['close'] < self.pullback_candle['low']:
                self.state = "ENTRY_TRIGGERED"
                entry_price = current_candle['close']
                trade_logger.info(f"🚀 ENTRY TRIGGERED: SELL @ {entry_price:.2f}")
                debug_logger.debug(f"    State: PULLBACK_CONFIRMED → ENTRY_TRIGGERED")
                return True, entry_price
            else:
                debug_logger.debug(f"    ⏳ Waiting for close < {self.pullback_candle['low']:.2f}")
        
        return False, None
    
    def get_breakout_candle(self):
        """Returns the stored breakout candle data."""
        return self.breakout_candle
    
    def reset(self):
        """Resets state machine to IDLE."""
        debug_logger.debug(f"[PullbackStateMachine] Resetting to IDLE")
        self.state = "IDLE"
        self.breakout_candle = None
        self.pullback_candle = None
        self.candles_since_breakout = 0
        self.direction = None
        self.breakout_timestamp = None
    
    def is_active(self):
        """Returns True if state machine is actively tracking a setup."""
        return self.state in ["WAITING_FOR_PULLBACK", "PULLBACK_CONFIRMED"]
    
    def get_state(self):
        """Returns current state."""
        return self.state
