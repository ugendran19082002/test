import pandas as pd

def calculate_ema(df, period):
    """Calculates Exponential Moving Average."""
    return df['close'].ewm(span=period, adjust=False).mean()

def calculate_support_resistance(df, lookback=20):
    """Calculates Resistance (max of high) and Support (min of low)."""
    # Resistance = last 'lookback' high max
    # Support = last 'lookback' low min
    resistance = df['high'].rolling(window=lookback).max()
    support = df['low'].rolling(window=lookback).min()
    return resistance, support

def calculate_volume_avg(df, period=20):
    """Calculates simple moving average of volume."""
    return df['volume'].rolling(window=period).mean()

def calculate_atr(df, period=14):
    """Calculates Average True Range."""
    high_low = df['high'] - df['low']
    high_close = (df['high'] - df['close'].shift()).abs()
    low_close = (df['low'] - df['close'].shift()).abs()
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = ranges.max(axis=1)
    return true_range.rolling(window=period).mean()

def is_body_dominant(candle, threshold=0.6):
    """Checks if the candle body is greater than X% of total range."""
    full_range = candle['high'] - candle['low']
    if full_range == 0: return False
    body_range = abs(candle['close'] - candle['open'])
    return (body_range / full_range) >= threshold

def get_swing_levels(df, lookback=10):
    """Returns the last 10 local swing highs and lows."""
    if df is None or len(df) < lookback: return [], []
    swing_highs = df['high'].rolling(window=lookback, center=True).max()
    swing_lows = df['low'].rolling(window=lookback, center=True).min()
    return swing_highs.dropna().tail(10).tolist(), swing_lows.dropna().tail(10).tolist()

def calculate_oi_change(df):
    """Calculates percentage change in Open Interest."""
    if 'oi' not in df.columns or len(df) < 2: return 0
    return (df['oi'].iloc[-1] - df['oi'].iloc[-2]) / df['oi'].iloc[-2]

def calculate_range_avg(df, period=3):
    """Calculates average of high-low range over last N periods."""
    return (df['high'] - df['low']).rolling(window=period).mean()

def calculate_slope(series, period=3):
    """Calculates slope of a series over last N periods."""
    if len(series) < period: return 0
    return (series.iloc[-1] - series.iloc[-period]) / period

def add_indicators(df):
    """Adds all required indicators to the dataframe."""
    if df is None or df.empty:
        return df
        
    df = df.copy()
    
    # EMA 20 and 50
    df['ema20'] = calculate_ema(df, 20)
    df['ema50'] = calculate_ema(df, 50)
    
    # Support and Resistance
    df['resistance'], df['support'] = calculate_support_resistance(df, 20)
    
    # Volume Average
    df['vol_avg_20'] = calculate_volume_avg(df, 20)
    
    # ATR
    df['atr'] = calculate_atr(df, 14)
    
    return df

from config import Config
from datetime import datetime

def get_pdh_pdl(df_daily):
    """Gets Previous Day High and Previous Day Low."""
    if df_daily is None or len(df_daily) < 2:
        # If only 1 candle exists, and it's not today, we can theoretically use it as PDH/PDL
        # But for safety, we usually want at least history.
        # User requested: if today not present, use iloc[-1]
        
        if df_daily is not None and len(df_daily) == 1:
            last_candle = df_daily.iloc[-1]
            last_date = pd.to_datetime(last_candle['timestamp']).date()
            today_date = Config.get_current_time().date()
            
            if last_date < today_date:
                return last_candle['high'], last_candle['low']
                
        return None, None
    
    # Check if last candle is Today
    last_candle = df_daily.iloc[-1]
    last_date = pd.to_datetime(last_candle['timestamp']).date()
    today_date = Config.get_current_time().date()
    
    if last_date == today_date:
        # Today is present, so Previous Day is iloc[-2]
        prev_day = df_daily.iloc[-2]
    else:
        # Today is NOT present, so Previous Day is iloc[-1]
        prev_day = df_daily.iloc[-1]
        
    return prev_day['high'], prev_day['low']

