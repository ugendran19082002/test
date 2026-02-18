import time
import os
import json
import pandas as pd
from datetime import datetime, timedelta
from config import Config
from logger_config import system_logger, breakout_logger, trade_logger, error_logger, debug_logger, get_logger
from data import get_historical_data_v3, get_intraday_data_v3, get_today_1h_data_v3
from indicators import add_indicators, get_pdh_pdl
from signals import (
    get_1h_trend_deep,
    validate_15m_trend_alignment,
    check_15m_breakout_confirmed,
    check_oi_confirmation_strict,
    validate_swing_space,
    check_target_space
)
from risk import RiskManager, check_range_filter, validate_risk
from pullback_state import PullbackStateMachine
from cache_helper import DataCache  # 🔴 CRITICAL FIX: API call caching


def validate_data(dfs):
    """Hard Data Validation Layer: NaN and length checks."""
    system_logger.info("  [DATA VALIDATION]")
    for name, df in dfs.items():
        if df is None or df.empty:
            error_logger.error(f"  ❌ {name}: Data is None or empty")
            return False, f"DATA_INSUFFICIENT_{name}"
        if len(df) < Config.MIN_DATA_LENGTH:
            error_logger.error(f"  ❌ {name}: Length {len(df)} < {Config.MIN_DATA_LENGTH}")
            return False, f"DATA_TOO_SHORT_{name}"
        # Check only the last row for NaNs (indicators have warmup period)
        if pd.isna(df.iloc[-1]['ema20']) or pd.isna(df.iloc[-1]['atr']):
            error_logger.warning(f"  ❌ {name}: Metrics contain NaN (EMA20/ATR not ready)")
            return False, f"DATA_CONTAINS_NAN_{name}"
        debug_logger.debug(f"  ✅ {name}: {len(df)} candles, EMA20={df.iloc[-1]['ema20']:.2f}, ATR={df.iloc[-1]['atr']:.2f}")
    return True, None


def detect_gap(df_daily, df_5m):
    """
    🔴 CRITICAL CORRECTED GAP LOGIC:
    - Yesterday Close: From daily data (validated date)
    - Today Open: From first 5m candle of current day
    """
    debug_logger.debug("[GAP DETECTION]")
    if df_daily is None or len(df_daily) < 2:
        system_logger.warning("  ⚠️ Insufficient daily data")
        return False, 0.0
    
    if df_5m is None or df_5m.empty:
        system_logger.warning("  ⚠️ Insufficient 5m data for Gap check")
        return False, 0.0
        
    # 1. Determine Yesterday Close
    # Check if last candle in df_daily is Today
    last_daily_date = pd.to_datetime(df_daily.iloc[-1]['timestamp']).date()
    today_date = Config.get_current_time().date()
    
    if last_daily_date == today_date:
        yesterday_close = df_daily.iloc[-2]['close']
        yesterday_date_val = pd.to_datetime(df_daily.iloc[-2]['timestamp']).date()
    else:
        yesterday_close = df_daily.iloc[-1]['close']
        yesterday_date_val = last_daily_date
        
    # 2. Determine Today Open (Real Open)
    today_open = df_5m.iloc[0]['open']
    today_open_date = pd.to_datetime(df_5m.iloc[0]['timestamp']).date()
    
    gap_pct = abs(today_open - yesterday_close) / yesterday_close
    
    is_gap = gap_pct > Config.GAP_THRESHOLD
    
    debug_logger.debug(f"  Yesterday ({yesterday_date_val}) Close: {yesterday_close:.2f}")
    debug_logger.debug(f"  Today ({today_open_date}) Open: {today_open:.2f}")
    debug_logger.debug(f"  Gap: {gap_pct*100:.2f}% (threshold: {Config.GAP_THRESHOLD*100:.2f}%)")
    
    if is_gap:
        system_logger.warning(f"  ❌ GAP DAY detected - skipping trading")
    else:
        debug_logger.debug(f"  ✅ No significant gap")
    
    return is_gap, gap_pct


def is_market_session_active():
    """Checks time windows, entry cutoff, and session close."""
    now = Config.get_current_time()
    now_str = now.strftime("%H:%M")
    
    debug_logger.debug(f"[TIME FILTER] Current time: {now_str}")
    
    # Entry Cutoff Protection
    if now_str > Config.ENTRY_CUTOFF_TIME:
        system_logger.info(f"  ❌ Too late for entry (cutoff: {Config.ENTRY_CUTOFF_TIME})")
        return False, "TOO_LATE_FOR_ENTRY"
    
    # Session Close Protection
    if now_str > Config.SESSION_CLOSE_LIMIT:
        system_logger.info(f"  ❌ Session closed (limit: {Config.SESSION_CLOSE_LIMIT})")
        return False, "SESSION_CLOSED"
        
    for start, end in Config.TIME_WINDOWS:
        if start <= now_str <= end:
            debug_logger.debug(f"  ✅ Within trading window: {start}-{end}")
            return True, None

    system_logger.info(f"  ❌ Outside trading windows")
    return False, "TIME_FILTER"


def should_force_exit():
    """Checks if open positions should be force-exited before market close."""
    now = Config.get_current_time().strftime("%H:%M")
    return now > Config.FORCE_EXIT_TIME


def revalidate_trend(df_1h, direction):
    """Re-validates trend during trade monitoring."""
    if df_1h is None or len(df_1h) < 20:
        return True
    
    last_row = df_1h.iloc[-1]
    
    if direction == "BUY":
        return last_row['ema20'] > last_row['ema50']
    else:
        return last_row['ema20'] < last_row['ema50']


def monitor_signal_simulation(signal, access_token, risk_manager):
    """
    🔴 ENHANCED: Reduced API call frequency (5m every 30s, 1H every 5min).
    """
    trade_logger.info(f"🕵️ [MONITORING] {signal['direction']} @ {signal['entry_price']:.2f}")
    
    entry = signal['entry_price']
    current_sl = signal['stop_loss']
    target = signal['target']
    dir = signal['direction']
    risk = signal['risk']
    
    stage = 0
    last_1h_fetch = 0

    while True:
        # Force Exit Check
        if should_force_exit():
            trade_logger.warning(f"⏰ Force exit before market close")
            risk_manager.record_trade_end("FORCE_EXIT")
            return "FORCE_EXIT"
        
        # Fetch 5m data every iteration (30s)
        df_5m = get_intraday_data_v3(Config.INSTRUMENT_KEY, "minutes", "1", access_token)

        debug_logger.debug(f"df_5m: {df_5m}")
        
        # 🔴 CRITICAL FIX: Fetch 1H data only every 5 minutes (not every 10 seconds)
        current_time = time.time()
        if current_time - last_1h_fetch > 300:  # 5 minutes
            df_1h = get_historical_data_v3(
                Config.INSTRUMENT_KEY, "hours", "1",
                datetime.now().strftime("%Y-%m-%d"),
                (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d"),
                access_token
            )
            if df_1h is not None:
                df_1h = add_indicators(df_1h)
            last_1h_fetch = current_time
        
        if df_5m is None or df_5m.empty:
            time.sleep(30)  # 🔴 CRITICAL FIX: 30s instead of 10s
            continue
        
        df_5m = add_indicators(df_5m)
        last_row = df_5m.iloc[-1]
        ltp = last_row['close']
        
        # Trend Re-Validation
        if 'df_1h' in locals() and df_1h is not None and not revalidate_trend(df_1h, dir):
            trade_logger.info(f"🔄 Trend reversed, exiting at {ltp:.2f}")
            risk_manager.record_trade_end("TREND_REVERSAL")
            return "TREND_REVERSAL"
        
        # Target/SL Exit
        if (dir == "BUY" and ltp >= target) or (dir == "SELL" and ltp <= target):
            trade_logger.info(f"🎯 TARGET REACHED at {ltp}!")
            risk_manager.record_trade_end("WIN")
            return "WIN"
            
        if (dir == "BUY" and ltp <= current_sl) or (dir == "SELL" and ltp >= current_sl):
            trade_logger.info(f"🛑 SL HIT at {ltp}!")
            risk_manager.record_trade_end("LOSS")
            return "LOSS"
            
        # Multi-stage TSL
        profit_r = (ltp - entry) / risk if dir == "BUY" else (entry - ltp) / risk
        
        if stage < 1 and profit_r >= 1.0:
            current_sl = entry
            stage = 1
            trade_logger.info(f"📈 1R Reached! SL → COST ({current_sl:.2f})")
        elif stage < 2 and profit_r >= 1.5:
            current_sl = df_5m['low'].tail(5).min() if dir == "BUY" else df_5m['high'].tail(5).max()
            stage = 2
            trade_logger.info(f"🚀 1.5R Reached! SL → Swing ({current_sl:.2f})")
        elif stage >= 2 and profit_r >= 2.0:
            ema20 = last_row['ema20']
            if (dir == "BUY" and ema20 > current_sl) or (dir == "SELL" and ema20 < current_sl):
                current_sl = ema20
                if stage < 3:
                    stage = 3
                    trade_logger.info(f"🔥 2R Reached! Trailing → EMA20 ({current_sl:.2f})")

        time.sleep(30)  # 🔴 CRITICAL FIX: 30s instead of 10s


def generate_signal_object(entry_price, breakout_candle, direction, risk, target,
                          trend_strength, breakout_stats, oi_change, filters_passed):
    """Generates signal with filters_passed tracking."""
    sl = breakout_candle['low'] if direction == "BUY" else breakout_candle['high']
    
    return {
        "status": "SIGNAL",
        "direction": direction,
        "entry_price": round(entry_price, 2),
        "stop_loss": round(sl, 2),
        "target": round(target, 2),
        "risk": round(risk, 2),
        "rr": Config.RR_RATIO,
        "trend_strength": round(trend_strength, 4),
        "breakout_strength": round(breakout_stats.get("breakout_strength", 0), 2),
        "volume_ratio": round(breakout_stats.get("volume_ratio", 0), 2),
        "oi_change": round(oi_change, 4),
        "filters_passed": filters_passed,
        "rejection_reason": None,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


def main():
    system_logger.info("=" * 80)
    system_logger.info("🚀 REFACTORED PRODUCTION STRATEGY ENGINE")
    system_logger.info("✅ All critical fixes applied + Structured Logging Enabled")
    system_logger.info("=" * 80)
    
    risk_manager = RiskManager()
    pullback_sm = PullbackStateMachine()
    access_token = os.getenv("UPSTOX_ACCESS_TOKEN")
    
    if not access_token:
        error_logger.critical("❌ Error: UPSTOX_ACCESS_TOKEN not found.")
        return

    while True:
        try:
            print("\n" + "="*80)
            print(f"🔄 NEW ITERATION - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("="*80)
            
            risk_manager.update_cooldown()
            filters_passed = []
            
            # STEP 1: Time Filter
            is_open, reason = is_market_session_active()
            if not is_open:
                system_logger.info(f"❌ REJECTED: {reason}")
                time.sleep(30)
                continue
            filters_passed.append("TIME_FILTER")

            # Fetch Data
            debug_logger.debug("[FETCHING DATA]")
            today = Config.get_current_time().strftime("%Y-%m-%d")
            # CRITICAL FIX: Fetch more days to ensure enough data for indicators and PDH/PDL
            # 10 days back ensures ~70 1H candles (enough for EMA50) and valid daily data history
            from_date = (Config.get_current_time() - timedelta(days=10)).strftime("%Y-%m-%d")
            
            df_1h = get_historical_data_v3(Config.INSTRUMENT_KEY, "hours", "1", today, from_date, access_token)
            df_15m = get_intraday_data_v3(Config.INSTRUMENT_KEY, "minutes", "15", access_token)
            df_5m = get_intraday_data_v3(Config.INSTRUMENT_KEY, "minutes", "5", access_token)
            df_daily = get_historical_data_v3(Config.INSTRUMENT_KEY, "days", "1", today, from_date, access_token)
            debug_logger.debug(f"df_1h: {df_1h}")
            debug_logger.debug(f"df_15m: {df_15m}")
            debug_logger.debug(f"df_5m: {df_5m}")
            debug_logger.debug(f"df_daily: {df_daily}")

            if df_1h is None:
                error_logger.error("  ❌ API Error or token expired")
                time.sleep(30)
                continue
            debug_logger.debug("  ✅ Data fetched successfully")

            # Add Indicators
            debug_logger.debug("[ADDING INDICATORS]")
            df_1h = add_indicators(df_1h)
            df_15m = add_indicators(df_15m)
            df_5m = add_indicators(df_5m)
            pdh, pdl = get_pdh_pdl(df_daily)
            debug_logger.debug(f"  PDH: {pdh if pdh else 'N/A'}, PDL: {pdl if pdl else 'N/A'}")

            # STEP 2: Data Validation
            is_valid, reason = validate_data({"1H": df_1h, "15M": df_15m, "5M": df_5m})
            if not is_valid:
                system_logger.warning(f"❌ REJECTED: {reason}")
                time.sleep(30)
                continue
            filters_passed.append("DATA_VALIDATION")

            # STEP 3: Gap Detection
            is_gap, gap_pct = detect_gap(df_daily, df_5m)
            if is_gap:
                system_logger.warning(f"❌ REJECTED: GAP_DETECTED ({gap_pct*100:.2f}%)")
                time.sleep(30)
                continue
            filters_passed.append("GAP_CHECK")

            # STEP 4: 1H Trend Bias
            debug_logger.debug("[1H TREND BIAS]")
            trend_bias, trend_strength = get_1h_trend_deep(df_1h)
            debug_logger.info(f"  Result: {trend_bias}, Strength: {trend_strength}")
            
            if trend_bias == "NO_TRADE":
                debug_logger.debug(f"❌ REJECTED: {trend_bias}")
                # 🔴 CRITICAL FIX: Reset state machine if no trend
                if pullback_sm.is_active():
                    debug_logger.debug("  🔄 Resetting state machine (no trend)")
                    pullback_sm.reset()
                time.sleep(30)  # 🔴 CRITICAL FIX: Consistent 30s polling
                continue
            
            filters_passed.append("1H_TREND")

            # STEP 5: Trade Limits
            debug_logger.debug("[TRADE LIMITS]")
            can_trade, risk_reason = risk_manager.can_trade(trend_bias)
            if not can_trade:
                system_logger.warning(f"  ❌ {risk_reason}")
                if risk_reason == "STOP_DAY":
                    system_logger.warning(f"❌ REJECTED: STOP_DAY")
                    time.sleep(30)
                continue
            debug_logger.debug(f"  ✅ Trades today: {risk_manager.trades_today}/3, Consecutive losses: {risk_manager.consecutive_losses}/2")
            filters_passed.append("TRADE_LIMITS")

            # STEP 6: 15m Trend Alignment (CRITICAL FIX)
            debug_logger.debug("[15M TREND ALIGNMENT]")
            is_aligned, align_reason = validate_15m_trend_alignment(df_15m, trend_bias)
            if not is_aligned:
                debug_logger.debug(f"  ❌ {align_reason}")
                debug_logger.debug(f"❌ REJECTED: {align_reason}")
                # 🔴 CRITICAL FIX: Reset state machine if alignment fails
                if pullback_sm.is_active():
                    debug_logger.debug("  🔄 Resetting state machine (15m misalignment)")
                    pullback_sm.reset()
                time.sleep(30)
                continue
            debug_logger.debug(f"  ✅ 15m aligned with 1H {trend_bias}")
            filters_passed.append("15M_TREND_ALIGNMENT")

            # STEP 7: Breakout Confirmation
            debug_logger.debug("[BREAKOUT CONFIRMATION]")
            has_breakout, breakout_stats = check_15m_breakout_confirmed(df_15m, pdh, pdl, trend_bias)
            
            if not has_breakout:
                reason = breakout_stats.get("reason", "NO_BREAKOUT")
                debug_logger.debug(f"  ❌ {reason}")
                # 🔴 CRITICAL FIX: Reset state machine if no breakout
                if pullback_sm.is_active():
                    debug_logger.debug("  🔄 Resetting state machine (no breakout)")
                    pullback_sm.reset()
                time.sleep(30)
                continue
            
            breakout_logger.info(f"✅ Breakout confirmed: {trend_bias} | VolRatio: {breakout_stats.get('volume_ratio', 0):.2f}")
            debug_logger.debug(f"     Breakout Strength: {breakout_stats.get('breakout_strength', 0):.2f}")
            debug_logger.debug(f"     Buffer Used: {breakout_stats.get('buffer_used', 0):.2f}")
            filters_passed.append("BREAKOUT_CONFIRMED")
            
            # STEP 8: OI Confirmation (Skip for indices - CRITICAL FIX for SENSEX)
            debug_logger.debug("[OI CONFIRMATION]")
            if "INDEX" in Config.INSTRUMENT_KEY:
                debug_logger.debug(f"  ⏭️ Skipped (indices have no OI data)")
                oi_confirmed = True
                oi_change = 0.0
            else:
                oi_confirmed, oi_change = check_oi_confirmation_strict(df_15m, trend_bias)
                if not oi_confirmed:
                    debug_logger.debug(f"  ❌ Weak OI (change: {oi_change*100:.2f}%)")
                    # 🔴 CRITICAL FIX: Reset state machine if OI fails
                    if pullback_sm.is_active():
                        debug_logger.debug("  🔄 Resetting state machine (weak OI)")
                        pullback_sm.reset()
                    time.sleep(30)
                    continue
                debug_logger.debug(f"  ✅ OI confirmed (change: {oi_change*100:.2f}%)")
            
            filters_passed.append("OI_CONFIRMED")
            
            # STEP 9: Range Filter
            debug_logger.debug("[RANGE FILTER]")
            if not check_range_filter(df_daily, df_1h.iloc[-1]['atr']):
                debug_logger.debug(f"  ❌ Sideways day")
                # 🔴 CRITICAL FIX: Reset state machine if sideways
                if pullback_sm.is_active():
                    debug_logger.debug("  🔄 Resetting state machine (sideways)")
                    pullback_sm.reset()
                time.sleep(30)
                continue
            debug_logger.debug(f"  ✅ Sufficient volatility")
            filters_passed.append("RANGE_FILTER")
            
            # Store breakout candle
            breakout_candle = df_15m.iloc[-1]
            
            # STEP 10: Initialize State Machine (CRITICAL FIX)
            debug_logger.debug(f"[STATE MACHINE] Current state: {pullback_sm.get_state()}")
            if not pullback_sm.is_active():
                pullback_sm.on_breakout_detected(breakout_candle, trend_bias)
            
            # STEP 11: Pullback Detection
            debug_logger.debug("[PULLBACK DETECTION]")
            pb_state, pb_data = pullback_sm.check_pullback(df_5m, pdh, pdl)
            debug_logger.debug(f"  State: {pb_state}")
            
            if pb_state == "PULLBACK_CONFIRMED":
                filters_passed.append("PULLBACK_CONFIRMED")
                
                # STEP 12: Entry Trigger
                debug_logger.debug("[ENTRY TRIGGER]")
                is_triggered, entry_price = pullback_sm.check_entry_trigger(df_5m.iloc[-1])
                
                if is_triggered:
                    trade_logger.info(f"✅ Entry triggered at {entry_price:.2f}")
                    filters_passed.append("ENTRY_TRIGGERED")
                    
                    stored_breakout = pullback_sm.get_breakout_candle()
                    
                    # STEP 13: Risk Validation
                    debug_logger.debug("[RISK VALIDATION]")
                    temp_risk = abs(entry_price - (stored_breakout['low'] if trend_bias == "BUY" else stored_breakout['high']))
                    risk_ok, risk_fail_reason = validate_risk(temp_risk, df_1h.iloc[-1]['atr'], entry_price)
                    
                    if not risk_ok:
                        system_logger.warning(f"  ❌ {risk_fail_reason} (risk: {temp_risk:.2f})")
                        pullback_sm.reset()
                        continue
                    debug_logger.debug(f"  ✅ Risk validated: {temp_risk:.2f}")
                    filters_passed.append("RISK_VALIDATED")
                    
                    # STEP 14: Swing Space Check
                    debug_logger.debug("[SWING SPACE CHECK]")
                    has_swing_space, swing_reason = validate_swing_space(
                        df_1h, entry_price, temp_risk, trend_bias, pdh, pdl
                    )
                    
                    if not has_swing_space:
                        debug_logger.debug(f"  ❌ {swing_reason}")
                        pullback_sm.reset()
                        continue
                    debug_logger.debug(f"  ✅ Swing space validated (1R minimum)")
                    filters_passed.append("SWING_SPACE")
                    
                    # STEP 15: Target Space Check
                    debug_logger.debug("[TARGET SPACE CHECK]")
                    has_target_space, target_reason = check_target_space(
                        df_1h, entry_price, temp_risk, trend_bias, pdh, pdl
                    )
                    
                    if not has_target_space:
                        debug_logger.debug(f"  ❌ {target_reason}")
                        pullback_sm.reset()
                        continue
                    debug_logger.debug(f"  ✅ Target space validated (2R minimum)")
                    filters_passed.append("TARGET_SPACE")
                    
                    # SIGNAL GENERATED
                    target = entry_price + (temp_risk * Config.RR_RATIO) if trend_bias == "BUY" else entry_price - (temp_risk * Config.RR_RATIO)
                    
                    signal = generate_signal_object(
                        entry_price, stored_breakout, trend_bias, temp_risk, target,
                        trend_strength, breakout_stats, oi_change, filters_passed
                    )
                    
                    system_logger.info("="*80)
                    trade_logger.info("🎯 SIGNAL GENERATED!")
                    system_logger.info("="*80)
                    trade_logger.info(json.dumps(signal, indent=2))
                    system_logger.info("="*80)
                    
                    risk_manager.record_trade_start(trend_bias)
                    pullback_sm.reset()
                    monitor_signal_simulation(signal, access_token, risk_manager)
                else:
                    debug_logger.debug(f"  ⏳ Waiting for entry trigger...")
            
            elif pb_state == "TIMEOUT":
                debug_logger.debug(f"  ⏰ Pullback timeout")
                pullback_sm.reset()
            elif pb_state == "WAITING":
                debug_logger.debug(f"  ⏳ Waiting for pullback...")

            time.sleep(30)  # 🔴 CRITICAL FIX: 300s → 30s (5min → 30s polling)
            
        except KeyboardInterrupt:
            system_logger.info("👋 Bot stopped.")
            break
        except Exception as e:
            error_logger.exception(f"⚠️ System Error: {e}")
            time.sleep(30)

if __name__ == "__main__":
    main()
