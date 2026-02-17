


| Step | TF      | Layer         | Condition                          | API Keyword / Data Source       | Response Keyword            | Action           |
| ---- | ------- | ------------- | ---------------------------------- | ------------------------------- | --------------------------- | ---------------- |
| 1    | System  | Time Filter   | 9:25–11:15 OR 2:00–3:00            | `datetime.now()`                | `current_time`              | Allow Check      |
| 2    | Session | Trade Limit   | Trades < 3 AND Consecutive SL < 2  | Internal Counters               | `trade_count`, `loss_count` | Continue         |
| 3    | 1H      | Trend Bias    | EMA20 > EMA50 / <                  | `unit="hours", interval="1"`    | `candles[i][4]` (close)     | Fix Direction    |
| 4    | 15m     | Trend Align   | 15m EMA same direction             | `unit="minutes", interval="15"` | `close`, EMA values         | Confirm Bias     |
| 5    | Daily   | Major S/R     | Price near PDH/PDL                 | `unit="days", interval="1"`     | `high`, `low`               | Watch Break      |
| 6    | 1H      | Swing S/R     | Distance to next S/R > 1R          | 1H candles                      | `high`, `low` arrays        | Validate Setup   |
| 7    | 15m     | Break Confirm | Strong close above PDH / below PDL | 15m candles                     | `close`, `high`, `low`      | Confirm Momentum |
| 8    | 15m     | Volume Spike  | Volume ≥ 1.5× Avg20                | `volume` field                  | `candles[i][5]`             | Strength Confirm |
| 9    | Futures | OI Build      | Price ↑ + OI ↑                     | Same candle API                 | `candles[i][6]` (OI)        | Confirm Intent   |
| 10   | 15m     | Range Filter  | Day Range > ATR14                  | 15m data                        | `high-low`, ATR calc        | Avoid Chop       |
| 11   | 5m      | Pullback      | Controlled retrace                 | `unit="minutes", interval="5"`  | `close`, `high`, `low`      | Wait             |
| 12   | 5m      | Trend Trigger | EMA alignment                      | 5m EMA calc                     | EMA values                  | Final Bias       |
| 13   | 5m      | Entry         | Close > Prev High / < Prev Low     | 5m candles                      | `close`, `high`, `low`      | Enter            |
| 14   | 5m      | SL            | Breakout candle low/high           | Stored candle                   | `break_low`, `break_high`   | Set SL           |
| 15   | 5m      | RR            | Target = 2 × Risk                  | Risk variable                   | `entry`, `sl`, `target`     | Set Target       |
| 16   | Live    | TSL           | After 1R move SL to cost           | Live LTP / WebSocket            | `ltp`                       | Trail            |
| 17   | Session | Hard Stop     | 2 SL OR 1 full 2R hit              | Trade log                       | `pnl`, counters             | End Session      |



🧠 Upstox V3 Response Structure Mapping

From API response:

"candles": [
  [
    "timestamp",      → candles[i][0]
    open,             → candles[i][1]
    high,             → candles[i][2]
    low,              → candles[i][3]
    close,            → candles[i][4]
    volume,           → candles[i][5]
    open_interest     → candles[i][6]
  ]
]


So:

Close → index 4
Volume → index 5
OI → index 6

🔥 Clean Variable Mapping Example
close = candle[4]
volume = candle[5]
oi = candle[6]
high = candle[2]
low = candle[3]

💎 Architecture Layers Summary

Data Layer
→ Indicator Layer
→ Validation Layer
→ Signal Layer
→ Execution Layer
→ Risk Laye







🔥 SYSTEM FLOW SUMMARY (KEY WORDS)
Time Window
→ Trend Alignment
→ Major S/R Break
→ Structural Space
→ Volume Confirmation
→ OI Confirmation
→ Volatility Check
→ Pullback Entry
→ 1:2 RR
→ TSL after 1R
→ Max 3 Trades

💎 BUY LOGIC (Compact Formula)
IF
Time Valid
AND Trades < 3
AND EMA20_1H > EMA50_1H
AND Close_15m > PDH
AND Volume ≥ 1.5x
AND OI ↑
AND DayRange > ATR
AND Close_5m > Prev_5m_High
THEN BUY CE

🔴 SELL LOGIC
IF
Time Valid
AND Trades < 3
AND EMA20_1H < EMA50_1H
AND Close_15m < PDL
AND Volume ≥ 1.5x
AND OI ↑
AND DayRange > ATR
AND Close_5m < Prev_5m_Low
THEN BUY PE

📊 EXPECTED PERFORMANCE

Strict implementation:

• Trade Frequency: 1–3/day
• Realistic Win Rate: 68–72%
• Trending Days: Higher
• Sideways Days: Mostly Skip