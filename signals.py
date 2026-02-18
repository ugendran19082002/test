from datetime import datetime
from config import Config
from indicators import is_body_dominant, calculate_slope, calculate_range_avg
from logger_config import debug_logger, system_logger

def get_1h_trend_deep(df_1h):
    """
    BUY: EMA20 > EMA50 AND Close > EMA20 AND EMA20 Slope > 0
    SELL: EMA20 < EMA50 AND Close < EMA20 AND EMA20 Slope < 0
    """
    debug_logger.debug("[get_1h_trend_deep]")
    
    if df_1h is None or len(df_1h) < 20:
        debug_logger.warning(f"    ❌ Insufficient data: {len(df_1h) if df_1h is not None else 0} candles")
        return "NO_TRADE", "DATA_INSUFFICIENT"
    
    last_row = df_1h.iloc[-1]
    ema20_slope = calculate_slope(df_1h['ema20'], 3)
    
    debug_logger.debug(f"    EMA20: {last_row['ema20']:.2f}, EMA50: {last_row['ema50']:.2f}")
    debug_logger.debug(f"    Close: {last_row['close']:.2f}, Slope: {ema20_slope:.4f}")
    
    # Sideways detection (EMA Compression)
    ema_diff = abs(last_row['ema20'] - last_row['ema50'])
    compression_threshold = last_row['close'] * Config.EMA_COMPRESSION_PCT
    debug_logger.debug(f"    EMA Diff: {ema_diff:.2f}, Compression Threshold: {compression_threshold:.2f}")
    
    if ema_diff < compression_threshold:
        debug_logger.debug(f"    ❌ SIDEWAYS (EMA compression)")
        return "NO_TRADE", "SIDEWAYS_AMP"

    if last_row['ema20'] > last_row['ema50'] and last_row['close'] > last_row['ema20']:
        if ema20_slope > 0:
            debug_logger.debug(f"    ✅ BUY trend confirmed")
            return "BUY", ema20_slope
    elif last_row['ema20'] < last_row['ema50'] and last_row['close'] < last_row['ema20']:
        if ema20_slope < 0:
            debug_logger.debug(f"    ✅ SELL trend confirmed")
            return "SELL", ema20_slope
    
    debug_logger.debug(f"    ❌ Trend not clear")
    return "NO_TRADE", "TREND_NOT_CLEAR"


def validate_15m_trend_alignment(df_15m, trend_bias):
    """
    ⭐ CRITICAL FIX: Validates 15m trend aligns with 1H bias.
    """
    debug_logger.debug("[validate_15m_trend_alignment]")
    
    if df_15m is None or len(df_15m) < 20:
        debug_logger.warning(f"    ❌ Insufficient 15m data")
        return False, "DATA_INSUFFICIENT_15M"
    
    last_row = df_15m.iloc[-1]
    
    debug_logger.debug(f"    15m Close: {last_row['close']:.2f}, 15m EMA20: {last_row['ema20']:.2f}")
    debug_logger.debug(f"    1H Bias: {trend_bias}")
    
    if trend_bias == "BUY":
        if last_row['close'] < last_row['ema20']:
            debug_logger.debug(f"    ❌ 15m below EMA20 (misaligned for BUY)")
            return False, "15M_TREND_MISALIGNMENT"
    
    elif trend_bias == "SELL":
        if last_row['close'] > last_row['ema20']:
            debug_logger.debug(f"    ❌ 15m above EMA20 (misaligned for SELL)")
            return False, "15M_TREND_MISALIGNMENT"
    
    debug_logger.debug(f"    ✅ 15m aligned with {trend_bias}")
    return True, None

def check_15m_breakout_confirmed(df_15m, pdh, pdl, trend_bias):
    """
    ⭐ ENHANCED: ATR-based buffer, volatility spike detection, simplified volume check.
    """
    debug_logger.debug("[check_15m_breakout_confirmed]")
    
    if df_15m is None or len(df_15m) < 4:
        debug_logger.warning(f"    ❌ Insufficient data")
        return False, {"reason": "DATA_INSUFFICIENT"}
        
    last_row = df_15m.iloc[-1]
    prev_row = df_15m.iloc[-2]
    
    # ATR-based buffer (CRITICAL FIX)
    buffer = last_row['atr'] * Config.BREAKOUT_BUFFER_ATR_MULT
    debug_logger.debug(f"    ATR: {last_row['atr']:.2f}, Buffer: {buffer:.2f}")
    
    # Volume expansion logic
    if "INDEX" in Config.INSTRUMENT_KEY:
        # SENSEX/Index has no volume or 0 volume
        debug_logger.debug(f"    ⚠️ Index detected - Bypassing volume check")
        volume_expansion = True
        vol_ratio = 0.0
    else:
        # Existing logic for equities
        volume_expansion = last_row['volume'] >= (last_row['vol_avg_20'] * 1.5)
        vol_ratio = last_row['volume'] / last_row['vol_avg_20'] if last_row['vol_avg_20'] > 0 else 0
        debug_logger.debug(f"    Volume: {last_row['volume']:.0f}, Avg: {last_row['vol_avg_20']:.0f}, Ratio: {vol_ratio:.2f}")
        debug_logger.debug(f"    Volume Expansion: {volume_expansion}")
    
    # Volatility expansion
    range_avg = calculate_range_avg(df_15m, 3).iloc[-2]
    volat_expansion = (last_row['high'] - last_row['low']) > range_avg
    debug_logger.debug(f"    Candle Range: {last_row['high'] - last_row['low']:.2f}, Avg Range: {range_avg:.2f}")
    debug_logger.debug(f"    Volatility Expansion: {volat_expansion}")
    
    # Body dominance
    body_dominant = is_body_dominant(last_row, Config.BODY_PCT_THRESHOLD)
    debug_logger.debug(f"    Body Dominant: {body_dominant}")
    
    # Volatility spike detection (NEW - news protection)
    candle_range = last_row['high'] - last_row['low']
    is_volatility_spike = candle_range > (last_row['atr'] * Config.VOLATILITY_SPIKE_MULT)
    debug_logger.debug(f"    Volatility Spike Check: {is_volatility_spike} (range: {candle_range:.2f}, threshold: {last_row['atr'] * Config.VOLATILITY_SPIKE_MULT:.2f})")
    
    if is_volatility_spike:
        debug_logger.debug(f"    ❌ VOLATILITY SPIKE detected")
        return False, {"reason": "VOLATILITY_SPIKE"}
    
    diagnostics = {
        "volume_ratio": vol_ratio,
        "breakout_strength": abs(last_row['close'] - last_row['open']) / candle_range if candle_range > 0 else 0,
        "buffer_used": buffer
    }
    
    if trend_bias == "BUY":
        debug_logger.debug(f"    PDH: {pdh:.2f if pdh else 'N/A'}, Close: {last_row['close']:.2f}, Target: {(pdh + buffer) if pdh else 'N/A'}")
        if pdh and last_row['close'] > (pdh + buffer) and body_dominant and volume_expansion and volat_expansion:
            debug_logger.debug(f"    ✅ BUY breakout confirmed")
            return True, diagnostics
    elif trend_bias == "SELL":
        debug_logger.debug(f"    PDL: {pdl:.2f if pdl else 'N/A'}, Close: {last_row['close']:.2f}, Target: {(pdl - buffer) if pdl else 'N/A'}")
        if pdl and last_row['close'] < (pdl - buffer) and body_dominant and volume_expansion and volat_expansion:
            debug_logger.debug(f"    ✅ SELL breakout confirmed")
            return True, diagnostics
    
    debug_logger.debug(f"    ❌ Breakout conditions not met")
    return False, diagnostics

def check_oi_confirmation_strict(df_15m, direction):
    """
    ⭐ MODERATE FIX: Relaxed OI confirmation (total change only).
    """
    debug_logger.debug("[check_oi_confirmation_strict]")
    
    if df_15m is None or len(df_15m) < 3:
        debug_logger.warning(f"    ❌ Insufficient data")
        return False, 0
        
    current = df_15m.iloc[-1]
    two_candles_ago = df_15m.iloc[-3]
    
    debug_logger.debug(f"    Current OI: {current['oi']:.0f}, 2 candles ago: {two_candles_ago['oi']:.0f}")
    
    # Only check total OI change over 2 candles (relaxed from per-candle check)
    if two_candles_ago['oi'] == 0:
        debug_logger.warning(f"    ❌ Zero OI (cannot calculate change)")
        return False, 0
    
    total_oi_change = (current['oi'] - two_candles_ago['oi']) / two_candles_ago['oi']
    debug_logger.debug(f"    OI Change: {total_oi_change*100:.2f}%, Threshold: {Config.OI_CHANGE_THRESHOLD*100:.2f}%")
    
    if total_oi_change >= Config.OI_CHANGE_THRESHOLD:
        debug_logger.debug(f"    ✅ OI confirmed")
        return True, total_oi_change
    
    debug_logger.debug(f"    ❌ Weak OI")
    return False, total_oi_change

def validate_swing_space(df_1h, entry_price, risk, direction, pdh, pdl):
    """
    ⭐ CRITICAL FIX: Validates 1R space to next swing level (was MISSING - Step 6).
    """
    debug_logger.debug("[validate_swing_space]")
    debug_logger.debug(f"    Entry: {entry_price:.2f}, Risk: {risk:.2f}, Direction: {direction}")
    
    # Get swing levels from last 30 candles (extended from 10)
    highs = df_1h['high'].tail(Config.SPACE_CHECK_LOOKBACK).tolist()
    lows = df_1h['low'].tail(Config.SPACE_CHECK_LOOKBACK).tolist()
    
    # Include PDH/PDL (CRITICAL FIX)
    if pdh:
        highs.append(pdh)
    if pdl:
        lows.append(pdl)
    
    min_space = risk * Config.SWING_SPACE_MULTIPLIER  # 1R minimum
    buffer = risk * 0.1  # Small buffer for filtering
    
    debug_logger.debug(f"    Min Space Required: {min_space:.2f} (1R)")
    
    if direction == "BUY":
        # Find next resistance above entry
        resistances = [h for h in highs if h > (entry_price + buffer)]
        
        if not resistances:
            debug_logger.debug(f"    ❌ No clear resistance found")
            return False, "NO_CLEAR_RESISTANCE"
        
        next_resistance = min(resistances)
        space = next_resistance - entry_price
        
        debug_logger.debug(f"    Next Resistance: {next_resistance:.2f}, Space: {space:.2f}")
        
        if space < min_space:
            debug_logger.debug(f"    ❌ Insufficient swing space ({space:.2f} < {min_space:.2f})")
            return False, "NO_SWING_SPACE"
    
    else:  # SELL
        # Find next support below entry
        supports = [l for l in lows if l < (entry_price - buffer)]
        
        if not supports:
            debug_logger.debug(f"    ❌ No clear support found")
            return False, "NO_CLEAR_SUPPORT"
        
        next_support = max(supports)
        space = entry_price - next_support
        
        debug_logger.debug(f"    Next Support: {next_support:.2f}, Space: {space:.2f}")
        
        if space < min_space:
            debug_logger.debug(f"    ❌ Insufficient swing space ({space:.2f} < {min_space:.2f})")
            return False, "NO_SWING_SPACE"
    
    debug_logger.debug(f"    ✅ Swing space validated")
    return True, None


def check_target_space(df_1h, entry_price, risk, direction, pdh, pdl):
    """
    ⭐ CRITICAL FIX: Enhanced target space validation.
    """
    debug_logger.debug("[check_target_space]")
    debug_logger.debug(f"    Entry: {entry_price:.2f}, Risk: {risk:.2f}, Direction: {direction}")
    
    # Get levels from last 30 candles (extended)
    highs = df_1h['high'].tail(Config.SPACE_CHECK_LOOKBACK).tolist()
    lows = df_1h['low'].tail(Config.SPACE_CHECK_LOOKBACK).tolist()
    
    # Include PDH/PDL (CRITICAL FIX)
    if pdh:
        highs.append(pdh)
    if pdl:
        lows.append(pdl)
    
    min_space = risk * Config.TARGET_SPACE_MULTIPLIER  # 2R
    buffer = risk * 0.1  # ATR-based buffer
    
    debug_logger.debug(f"    Min Space Required: {min_space:.2f} (2R)")
    
    if direction == "BUY":
        resistances = [h for h in highs if h > (entry_price + buffer)]
        
        # NO FALLBACK - if no resistance found, reject (CRITICAL FIX)
        if not resistances:
            debug_logger.debug(f"    ❌ No clear resistance found")
            return False, "NO_CLEAR_RESISTANCE"
        
        next_resistance = min(resistances)
        space = next_resistance - entry_price
        
        debug_logger.debug(f"    Next Resistance: {next_resistance:.2f}, Space: {space:.2f}")
        
        if space < min_space:
            debug_logger.debug(f"    ❌ Insufficient target space ({space:.2f} < {min_space:.2f})")
            return False, "NO_TARGET_SPACE"
    
    else:  # SELL
        supports = [l for l in lows if l < (entry_price - buffer)]
        
        if not supports:
            debug_logger.debug(f"    ❌ No clear support found")
            return False, "NO_CLEAR_SUPPORT"
        
        next_support = max(supports)
        space = entry_price - next_support
        
        debug_logger.debug(f"    Next Support: {next_support:.2f}, Space: {space:.2f}")
        
        if space < min_space:
            debug_logger.debug(f"    ❌ Insufficient target space ({space:.2f} < {min_space:.2f})")
            return False, "NO_TARGET_SPACE"
    
    debug_logger.debug(f"    ✅ Target space validated")
    return True, None

def check_pullback_quality(df_5m, breakout_candle, direction, pdh, pdl):
    """Weak pullback = volume < breakout volume."""
    if df_5m is None or len(df_5m) < 2:
        return False, None
        
    last_row = df_5m.iloc[-1]
    prev_row = df_5m.iloc[-2]
    
    # breakout_candle is 15m, compare its avg 5m volume roughly or just the 5m component
    # Simplified: Pullback volume check against breakout volume is for the 5m candle that broke.
    # We use volume < breakout_candle['volume']/3 as a proxy for 5m vs 15m volume comparison.
    low_volume_pullback = prev_row['volume'] < (breakout_candle['volume'] / 4)
    
    breakout_mid = (breakout_candle['high'] + breakout_candle['low']) / 2
    
    if direction == "BUY":
        is_bearish_pb = prev_row['close'] < prev_row['open']
        retracement_ok = prev_row['low'] > breakout_mid
        above_pdh = prev_row['close'] > pdh if pdh else True
        trigger = last_row['close'] > prev_row['high']
        
        if is_bearish_pb and retracement_ok and above_pdh and low_volume_pullback and trigger:
            return True, last_row['close']
            
    elif direction == "SELL":
        is_bullish_pb = prev_row['close'] > prev_row['open']
        retracement_ok = prev_row['high'] < breakout_mid
        below_pdl = prev_row['close'] < pdl if pdl else True
        trigger = last_row['close'] < prev_row['low']
        
        if is_bullish_pb and retracement_ok and below_pdl and low_volume_pullback and trigger:
            return True, last_row['close']
            
    return False, None

def calculate_diagnostics_signal(entry, breakout_low, breakout_high, direction, atr, trend_strength, breakout_stats, oi_change):
    """Calculates risk, target and returns full diagnostic signal."""
    if direction == "BUY":
        risk = entry - breakout_low
        target = entry + (risk * Config.RR_RATIO)
    else:
        risk = breakout_high - entry
        target = entry - (risk * Config.RR_RATIO)
        
    return {
        "status": "SIGNAL",
        "direction": direction,
        "entry_price": entry,
        "stop_loss": breakout_low if direction == "BUY" else breakout_high,
        "target": target,
        "risk": risk,
        "rr": Config.RR_RATIO,
        "trend_strength": trend_strength,
        "breakout_strength": breakout_stats.get("breakout_strength", 0),
        "volume_ratio": breakout_stats.get("volume_ratio", 0),
        "oi_change": oi_change,
        "timestamp": Config.get_current_time().strftime("%Y-%m-%d %H:%M:%S"),
        "reason": "TREND+BREAK+VOL+OI+PULLBACK"
    }
