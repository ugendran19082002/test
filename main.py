# File: main.py
from config import Config
from auth import auto_login_and_get_token
from data import get_intraday_data
from logger_config import system_logger


def run():

    
    access_token = auto_login_and_get_token()

    df_1h = get_intraday_data(Config.INSTRUMENT_KEY, "hours", "1", access_token)
    df_15m = get_intraday_data(Config.INSTRUMENT_KEY, "minutes", "15", access_token)
    df_5m = get_intraday_data(Config.INSTRUMENT_KEY, "minutes", "5", access_token)
    df_daily = get_intraday_data(Config.INSTRUMENT_KEY, "days", "1", access_token)
    system_logger.info(f"df_1h: {df_1h}")
    system_logger.info(f"df_15m: {df_15m}")
    system_logger.info(f"df_5m: {df_5m}")
    system_logger.info(f"df_daily: {df_daily}")



if __name__ == "__main__":
    run()
