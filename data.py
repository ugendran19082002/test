# File: data.py

import requests
import pandas as pd
import time as time_module
from typing import Optional
from config import Config
from logger_config import system_logger, error_logger


# ==========================================================
# GLOBAL SESSION (Connection Reuse)
# ==========================================================

_session = requests.Session()


# ==========================================================
# CORE REQUEST HANDLER WITH RETRY
# ==========================================================

def _make_request(url: str, access_token: str, max_retries: int = 3) -> Optional[requests.Response]:
    """
    Centralized API request handler with:
    - Retry mechanism
    - Exponential backoff
    - Timeout safety
    - Rate limit handling
    """

    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}"
    }

    for attempt in range(max_retries):
        try:
            response = _session.get(url, headers=headers, timeout=10)

            # Rate limit handling
            if response.status_code == 429:
                wait_time = 2 ** attempt
                error_logger.warning(f"[DATA] Rate limited. Retrying in {wait_time}s...")
                time_module.sleep(wait_time)
                continue

            return response

        except requests.RequestException as e:
            error_logger.error(f"[DATA] Request failed (Attempt {attempt+1}): {str(e)}")
            time_module.sleep(2 ** attempt)

    error_logger.error("[DATA] Max retries exceeded.")
    return None


# ==========================================================
# HISTORICAL DATA FETCH
# ==========================================================

def get_historical_data(
    instrument_key: str,
    unit: str,
    interval: str,
    to_date: str,
    from_date: str,
    access_token: str
) -> Optional[pd.DataFrame]:

    url = f"{Config.DATA_V3_URL}/{instrument_key}/{unit}/{interval}/{to_date}/{from_date}"
    response = _make_request(url, access_token)

    return _parse_candle_response(response, unit, interval)


# ==========================================================
# INTRADAY DATA FETCH
# ==========================================================

def get_intraday_data(
    instrument_key: str,
    unit: str,
    interval: str,
    access_token: str
) -> Optional[pd.DataFrame]:

    url = f"{Config.DATA_V3_URL}/intraday/{instrument_key}/{unit}/{interval}"
    response = _make_request(url, access_token)

    return _parse_candle_response(response, unit, interval)


# ==========================================================
# TODAY 1H DATA (FOR GAP DETECTION)
# ==========================================================

def get_today_1h_data(instrument_key: str, access_token: str):
    return get_intraday_data(instrument_key, "hours", "1", access_token)


# ==========================================================
# RESPONSE PARSER (STRICT MODE)
# ==========================================================

def _parse_candle_response(
    response: Optional[requests.Response],
    unit: str,
    interval: str
) -> Optional[pd.DataFrame]:

    if response is None:
        return None

    if response.status_code != 200:
        error_logger.error(f"[DATA] API Error {response.status_code}: {response.text}")
        return None

    data = response.json()

    if data.get("status") != "success":
        error_logger.error(f"[DATA] Invalid response status: {data}")
        return None

    candles = data.get("data", {}).get("candles")

    if not candles:
        system_logger.warning("[DATA] No candle data returned.")
        return None

    try:
        # Handle possible OI absence
        first_len = len(candles[0])
        if first_len == 7:
            columns = ["timestamp", "open", "high", "low", "close", "volume", "oi"]
        else:
            columns = ["timestamp", "open", "high", "low", "close", "volume"]

        df = pd.DataFrame(candles, columns=columns)

        # ======================================================
        # TIMEZONE NORMALIZATION (UTC → IST)
        # ======================================================
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert(Config.IST)

        # ======================================================
        # NUMERIC CONVERSION
        # ======================================================
        numeric_cols = ["open", "high", "low", "close", "volume"]
        if "oi" in df.columns:
            numeric_cols.append("oi")

        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # Drop NaNs
        df = df.dropna()

        # Sort
        df = df.sort_values("timestamp").reset_index(drop=True)

        # ======================================================
        # STRICT DATA VALIDATION
        # ======================================================

        # Remove duplicate timestamps
        df = df.drop_duplicates(subset=["timestamp"])

        # High >= Low check
        if (df["high"] < df["low"]).any():
            error_logger.error("[DATA] Invalid candle: High < Low detected.")
            return None

        # Open/Close inside range
        if ((df["open"] > df["high"]) | (df["open"] < df["low"])).any():
            error_logger.error("[DATA] Invalid candle: Open outside range.")
            return None

        if ((df["close"] > df["high"]) | (df["close"] < df["low"])).any():
            error_logger.error("[DATA] Invalid candle: Close outside range.")
            return None

        # Volume negative check
        if (df["volume"] < 0).any():
            error_logger.error("[DATA] Invalid candle: Negative volume.")
            return None

        # ======================================================
        # MINIMUM CANDLE CHECK
        # ======================================================
        tf_key = _resolve_timeframe_key(unit, interval)

        if tf_key in Config.MIN_CANDLES:
            if len(df) < Config.MIN_CANDLES[tf_key]:
                system_logger.warning(f"[DATA] Not enough candles for {tf_key}.")
                return None

        return df

    except Exception as e:
        error_logger.error(f"[DATA] Parsing failed: {str(e)}")
        return None



# ==========================================================
# TIMEFRAME RESOLVER
# ==========================================================

def _resolve_timeframe_key(unit: str, interval: str) -> str:
    """
    Converts API unit/interval to Config timeframe keys.
    Example:
        hours + 1 -> 1H
        minutes + 5 -> 5M
    """
    if unit == "hours":
        return f"{interval}H"
    if unit == "minutes":
        return f"{interval}M"
    if unit == "days":
        return "1D"
    return ""
