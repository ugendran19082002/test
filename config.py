# File: config.py

import os
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone, time

# Load environment variables
load_dotenv()


class Config:
    """
    Central configuration for Institutional Signal Engine.
    Signal-only architecture.
    No execution logic included.
    """

    # ==========================================================
    # TIMEZONE
    # ==========================================================
    IST = timezone(timedelta(hours=5, minutes=30))

    @staticmethod
    def now():
        """Returns current time in IST."""
        return datetime.now(Config.IST)

    # ==========================================================
    # API CREDENTIALS (NO ACCESS TOKEN STORED HERE)
    # ==========================================================
    CLIENT_ID = os.getenv("UPSTOX_CLIENT_ID")
    CLIENT_SECRET = os.getenv("UPSTOX_CLIENT_SECRET")
    REDIRECT_URI = os.getenv("UPSTOX_REDIRECT_URI")
    ACCESS_TOKEN = os.getenv("UPSTOX_ACCESS_TOKEN")

    # ==========================================================
    # API ENDPOINTS
    # ==========================================================
    AUTH_URL = "https://api.upstox.com/v2/login/authorization/dialog"
    TOKEN_URL = "https://api.upstox.com/v2/login/authorization/token"
    INDIE_TOKEN_REQUEST_URL = "https://api.upstox.com/v3/login/auth/token/request"
    LOGOUT_URL = "https://api.upstox.com/v2/logout"
    DATA_V3_URL = "https://api.upstox.com/v3/historical-candle"
    # ==========================================================
    # INSTRUMENT CONFIG
    # ==========================================================
    # INSTRUMENT_KEY = "BSE_FO|878125|26-02-2026"
    INSTRUMENT_KEY = "BSE_INDEX|SENSEX"
    # FUTURE_INSTRUMENT_KEY = "BSE_FO%7CSENSEX26FEB"
    # INSTRUMENT_KEY = "MCX_FO|467013"

    # ==========================================================
    # MARKET TIMINGS
    # ==========================================================
    TRADING_WINDOWS = [
        (time(9, 25), time(11, 15)),
        (time(14, 0), time(15, 0))
    ]

    ENTRY_CUTOFF_TIME = time(14, 30)
    MARKET_CLOSE_TIME = time(15, 30)

    # ==========================================================
    # STRATEGY CORE PARAMETERS
    # ==========================================================
    RR_RATIO = 2

    ATR_PERIOD = 14
    VOL_AVG_PERIOD = 20

    BODY_STRENGTH_THRESHOLD = 0.6
    VOL_EXPANSION_MULT = 1.5
    VOLATILITY_SPIKE_MULTIPLIER = 2.5

    BREAKOUT_BUFFER_ATR_MULT = 0.2
    GAP_THRESHOLD = 0.003
    FAKE_BREAK_ATR_MULT = 2.0

    MAX_RISK_ATR_MULTIPLIER = 1.5
    MIN_TICK_SIZE = 0.05

    # ==========================================================
    # VOLATILITY ADAPTIVE SETTINGS
    # ==========================================================
    ZONE_BUFFER_ATR_MULT = 0.2
    MIN_ZONE_BUFFER = 15

    EMA_COMPRESSION_ATR_RATIO = 0.2

    # ==========================================================
    # DATA VALIDATION RULES
    # ==========================================================
    MIN_CANDLES = {
        "1H": 50,
        "15M": 30,
        "5M": 20,
        "1D": 5
    }

    # ==========================================================
    # SWING + STRUCTURE LOGIC
    # ==========================================================
    SWING_WINDOW = 3
    SWING_LOOKBACK = 30
    SWING_SPACE_MULTIPLIER = 1.0
    TARGET_SPACE_MULTIPLIER = 2.0

    # ==========================================================
    # OI MODEL TIERS (Percentage Change Threshold)
    # ==========================================================
    OI_THRESHOLDS = {
        "RISKY": 0.0,
        "GOOD": 0.01,
        "HIGH": 0.03
    }

    # ==========================================================
    # TIMEFRAMES
    # ==========================================================
    TF_TREND = "1H"
    TF_STRUCTURE = "15M"
    TF_ENTRY = "5M"
    TF_DAILY = "1D"

    # ==========================================================
    # ADVANCED FILTER CONTROLS
    # ==========================================================
    REQUIRE_HTF_ALIGNMENT = True
    ENABLE_LIQUIDITY_SWEEP_FILTER = True
    MAX_EXPANSION_CANDLES = 3

    # ==========================================================
    # SIGNAL ENGINE LIMITS
    # ==========================================================
    MAX_SIGNALS_PER_DAY = 3

    # ==========================================================
    # UTILITY METHODS
    # ==========================================================
    @staticmethod
    def validate_credentials():
        """Ensures required API credentials exist."""
        if not Config.CLIENT_ID or not Config.CLIENT_SECRET:
            raise ValueError("Missing Upstox API credentials.")

        if not Config.REFRESH_TOKEN:
            raise ValueError("Missing refresh token for programmatic auth.")

    @staticmethod
    def get_zone_buffer(atr_value: float) -> float:
        """
        Returns dynamic zone buffer based on ATR.
        Ensures minimum structural buffer.
        """
        atr_buffer = atr_value * Config.ZONE_BUFFER_ATR_MULT
        return max(atr_buffer, Config.MIN_ZONE_BUFFER)
