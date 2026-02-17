import requests
import pandas as pd
from datetime import datetime, timedelta
from config import Config
import os

def get_historical_data_v3(instrument_key, unit, interval, to_date, from_date, access_token):
    """Fetches historical OHLC data using V3 endpoint."""
    url = f"{Config.DATA_V3_URL}/{instrument_key}/{unit}/{interval}/{to_date}/{from_date}"
    
    headers = {
        'Accept': 'application/json',
        'Authorization': f'Bearer {access_token}'
    }
    
    response = requests.get(url, headers=headers)
    return _parse_candle_response(response)

def get_intraday_data_v3(instrument_key, unit, interval, access_token):
    """Fetches intraday OHLC data for the current day using V3 endpoint."""
    url = f"{Config.DATA_V3_URL}/intraday/{instrument_key}/{unit}/{interval}"
    
    headers = {
        'Accept': 'application/json',
        'Authorization': f'Bearer {access_token}'
    }
    
    response = requests.get(url, headers=headers)
    return _parse_candle_response(response)

def get_today_1h_data_v3(instrument_key, access_token):
    """
    ⭐ CRITICAL FIX: Fetches ONLY today's 1H candles using intraday endpoint.
    This guarantees iloc[0] is today's first candle, not yesterday's.
    Used specifically for gap detection.
    """
    return get_intraday_data_v3(instrument_key, "hours", "1", access_token)


def _parse_candle_response(response):
    """Parses Upstox candle data into a Pandas DataFrame."""
    if response.status_code == 200:
        data = response.json()
        if data['status'] == 'success' and data['data']['candles']:
            # Upstox V3 columns: [timestamp, open, high, low, close, volume, oi]
            df = pd.DataFrame(data['data']['candles'], columns=['timestamp', 'open', 'high', 'low', 'close', 'volume', 'oi'])
            
            # Convert timestamp to datetime (handles ISO 8601 format from V3)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            
            # Ensure numeric types
            for col in ['open', 'high', 'low', 'close', 'volume', 'oi']:
                df[col] = pd.to_numeric(df[col])
            
            # Sort by time ascending
            df = df.sort_values('timestamp').reset_index(drop=True)
            return df
        else:
            print(f"⚠️ No data or invalid status: {data}")
    else:
        print(f"❌ API Error: {response.status_code} - {response.text}")
    return None

