import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from datetime import datetime, timedelta, timezone

class Config:
    # Global Timezone: Asia/Kolkata (IST)
    IST = timezone(timedelta(hours=5, minutes=30))
    
    @staticmethod
    def get_current_time():
        """Returns current time in IST."""
        return datetime.now(Config.IST)

    CLIENT_ID = os.getenv("UPSTOX_CLIENT_ID")
    CLIENT_SECRET = os.getenv("UPSTOX_CLIENT_SECRET")
    REDIRECT_URI = os.getenv("UPSTOX_REDIRECT_URI")
    ACCESS_TOKEN = os.getenv("UPSTOX_ACCESS_TOKEN") # Added for bot execution
    
    # API Endpoints
    AUTH_URL = "https://api.upstox.com/v2/login/authorization/dialog"
    TOKEN_URL = "https://api.upstox.com/v2/login/authorization/token"
    INDIE_TOKEN_REQUEST_URL = "https://api.upstox.com/v3/login/auth/token/request"
    LOGOUT_URL = "https://api.upstox.com/v2/logout"
    DATA_V3_URL = "https://api.upstox.com/v3/historical-candle"
    
    # Trading Parameters
    INSTRUMENT_KEY = "BSE_INDEX|SENSEX" # Default: SBIN
    DEFAULT_QUANTITY = 1 # Change as per risk appetite
    MAX_TRADES_PER_DAY = 3
    MAX_CONSECUTIVE_LOSS = 2
    TIME_WINDOWS = [("09:25", "11:15"), ("14:00", "15:00")]
    RR_RATIO = 2
    ATR_PERIOD = 14
    VOL_AVG_PERIOD = 20
    OI_CHANGE_THRESHOLD = 0.03
    BODY_PCT_THRESHOLD = 0.6
    SWING_LOOKBACK = 10
    
    MAX_RISK_ATR_MULTIPLIER = 1.5
    BREAKOUT_BUFFER_PCT = 0.001 # 0.1% of price (DEPRECATED - use BREAKOUT_BUFFER_ATR_MULT)
    EMA_COMPRESSION_PCT = 0.0005 # 0.05% of price
    COOLDOWN_CANDLES = 2
    SESSION_CLOSE_LIMIT = "14:50"
    MIN_TICK_SIZE = 0.05 # NSE default
    
    # NEW: Time Management (Critical Fix)
    ENTRY_CUTOFF_TIME = "14:30"  # No new entries after this time
    FORCE_EXIT_TIME = "15:20"    # Force exit open positions before market close
    
    # NEW: Gap Detection (Critical Fix) - Adjusted for SENSEX
    GAP_THRESHOLD = 0.003  # 0.3% gap triggers skip trading (indices gap less)
    
    # NEW: ATR-Based Buffers (Enhanced)
    BREAKOUT_BUFFER_ATR_MULT = 0.2  # Breakout buffer = ATR × 0.2 (tighter for indices)
    
    # NEW: Pullback State Machine (Critical Fix)
    MAX_PULLBACK_WAIT_CANDLES = 10  # Max 50 minutes wait on 5m TF
    
    # NEW: Volatility Spike Detection (Safety Layer)
    VOLATILITY_SPIKE_MULT = 2.5  # Reject if candle range > ATR × 2.5 (indices less volatile)
    
    # NEW: Data Validation
    MIN_DATA_LENGTH = 7  # Minimum candles required for indicators (reduced for testing)
    
    # NEW: Space Validation (Critical Fix)
    SWING_SPACE_MULTIPLIER = 1.0  # 1R minimum to next swing level
    TARGET_SPACE_MULTIPLIER = 2.0  # 2R to target (same as RR_RATIO)
    SPACE_CHECK_LOOKBACK = 30  # Candles to check for resistance/support levels
    
    # Timeframes
    TF_TREND = "1hour"
    TF_STRUCTURE = "15min"
    TF_ENTRY = "5min"

