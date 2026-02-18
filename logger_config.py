# File: logger_config.py
import logging
import os
from logging.handlers import RotatingFileHandler
from datetime import datetime

# Create date-based log directory
DATE_STR = datetime.now().strftime("%Y-%m-%d")
LOG_DIR = os.path.join("logs", DATE_STR)

if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

# Log Formatter
FORMATTER = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(module)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

import sys

# Ensure UTF-8 for console output on Windows to support emojis
if sys.platform == "win32":
    # Reconfigure stdout/stderr to use utf-8 if they support it
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

def _setup_logger(name, log_file, level=logging.INFO):
    """
    Internal helper to setup a logger with file and console handlers.
    Ensures no duplicate handlers are added.
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Check if handlers already exist to avoid duplicates
    if not logger.handlers:
        # File Handler (Rotating: 5MB size, keep 5 backups)
        file_handler = RotatingFileHandler(
            os.path.join(LOG_DIR, log_file), 
            maxBytes=5*1024*1024, 
            backupCount=5,
            encoding="utf-8"  # Explicitly set UTF-8 encoding
        )
        file_handler.setFormatter(FORMATTER)
        logger.addHandler(file_handler)

        # Console Handler (Only for System & Error logs usually, but requested for all)
        # User requested: Console should display INFO and above only
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(FORMATTER)
        console_handler.setLevel(logging.INFO)
        logger.addHandler(console_handler)

    return logger

# Public centralized loggers
system_logger = _setup_logger("system", "system.log")
breakout_logger = _setup_logger("breakout", "breakout.log")
trade_logger = _setup_logger("trades", "trades.log")
error_logger = _setup_logger("errors", "errors.log")
debug_logger = _setup_logger("debug", "debug.log", level=logging.DEBUG)

def get_logger(logger_name):
    """Factory method to get specific loggers."""
    loggers = {
        "system": system_logger,
        "breakout": breakout_logger,
        "trades": trade_logger,
        "errors": error_logger,
        "debug": debug_logger
    }
    return loggers.get(logger_name, system_logger)
