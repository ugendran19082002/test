from datetime import datetime
from config import Config
from logger_config import system_logger, debug_logger

class RiskManager:
    def __init__(self):
        self.trades_today = 0
        self.consecutive_losses = 0
        self.last_trade_date = Config.get_current_time().date()
        self.cooldown_remaining = 0
        self.last_signal_direction = None
        self.is_trade_active = False
        system_logger.info("[RiskManager] Initialized")
        
    def reset_if_new_day(self):
        current_date = Config.get_current_time().date()
        if current_date > self.last_trade_date:
            self.trades_today = 0
            self.consecutive_losses = 0
            self.last_trade_date = current_date
            self.cooldown_remaining = 0
            self.last_signal_direction = None
            self.is_trade_active = False
            system_logger.info(f"🌅 [RiskManager] New day detected ({current_date}). Risk limits reset.")

    def can_trade(self, direction):
        """Checks if bot can take more trades today."""
        debug_logger.debug(f"[RiskManager.can_trade] Direction: {direction}")
        self.reset_if_new_day()
        
        debug_logger.debug(f"    Trades today: {self.trades_today}/{Config.MAX_TRADES_PER_DAY}")
        debug_logger.debug(f"    Consecutive losses: {self.consecutive_losses}/{Config.MAX_CONSECUTIVE_LOSS}")
        debug_logger.debug(f"    Cooldown remaining: {self.cooldown_remaining}")
        debug_logger.debug(f"    Trade active: {self.is_trade_active}, Last direction: {self.last_signal_direction}")
        
        if self.trades_today >= Config.MAX_TRADES_PER_DAY:
            system_logger.warning(f"    ❌ Max trades reached")
            return False, "STOP_DAY"
            
        if self.consecutive_losses >= Config.MAX_CONSECUTIVE_LOSS:
            system_logger.warning(f"    ❌ Max consecutive losses reached")
            return False, "STOP_DAY"

        if self.cooldown_remaining > 0:
            debug_logger.debug(f"    ❌ Cooldown active ({self.cooldown_remaining} candles remaining)")
            return False, "COOLDOWN_ACTIVE"

        if self.is_trade_active and self.last_signal_direction == direction:
            system_logger.warning(f"    ❌ Duplicate signal (already in {direction} trade)")
            return False, "DUPLICATE_SIGNAL"
        
        debug_logger.debug(f"    ✅ Can trade")
        return True, None

    def record_trade_start(self, direction):
        system_logger.info(f"[RiskManager] Recording trade start: {direction}")
        self.trades_today += 1
        self.is_trade_active = True
        self.last_signal_direction = direction
        self.cooldown_remaining = 0
        system_logger.info(f"    Trades today: {self.trades_today}")

    def record_trade_end(self, result):
        """Records trade outcome and starts cooldown."""
        system_logger.info(f"[RiskManager] Recording trade end: {result}")
        self.is_trade_active = False
        self.cooldown_remaining = Config.COOLDOWN_CANDLES
        
        if result == "LOSS":
            self.consecutive_losses += 1
            system_logger.info(f"    Consecutive losses: {self.consecutive_losses}")
        elif result == "WIN":
            self.consecutive_losses = 0
            system_logger.info(f"    Consecutive losses reset to 0")
        
        system_logger.info(f"    Cooldown set to {self.cooldown_remaining} candles")

    def update_cooldown(self):
        if self.cooldown_remaining > 0:
            self.cooldown_remaining -= 1

def validate_risk(risk, atr, entry_price):
    """Stops trades with zero risk or excessive risk cap."""
    debug_logger.debug(f"[validate_risk]")
    debug_logger.debug(f"    Risk: {risk:.2f}, ATR: {atr:.2f}, Entry: {entry_price:.2f}")
    debug_logger.debug(f"    Min Tick: {Config.MIN_TICK_SIZE}, Max Risk: {atr * Config.MAX_RISK_ATR_MULTIPLIER:.2f}")
    
    if risk <= Config.MIN_TICK_SIZE:
        system_logger.warning(f"    ❌ Invalid risk (too small)")
        return False, "INVALID_RISK"
    
    if risk > (atr * Config.MAX_RISK_ATR_MULTIPLIER):
        system_logger.warning(f"    ❌ Risk too high ({risk:.2f} > {atr * Config.MAX_RISK_ATR_MULTIPLIER:.2f})")
        return False, "RISK_TOO_HIGH"
    
    debug_logger.debug(f"    ✅ Risk validated")
    return True, None

def check_range_filter(df_daily, atr_value):
    """
    IF Day Range > ATR14 -> TRUE (Avoid Chop)
    """
    debug_logger.debug(f"[check_range_filter]")
    
    if df_daily is None or len(df_daily) < 1:
        debug_logger.warning(f"    ⚠️ No daily data, assuming pass")
        return True
        
    last_day = df_daily.iloc[-1]
    day_range = last_day['high'] - last_day['low']
    
    debug_logger.debug(f"    Day Range: {day_range:.2f}, ATR: {atr_value:.2f}")
    
    if day_range > atr_value:
        debug_logger.debug(f"    ✅ Sufficient volatility")
        return True
    
    debug_logger.debug(f"    ❌ Sideways day (range < ATR)")
    return False
