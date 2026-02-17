🔥 STEP-BY-STEP LOGIC FLOW
1️⃣ Fetch Multi Timeframe Data
df_1h  = get_data("1hour")
df_15m = get_data("15min")
df_5m  = get_data("5min")

2️⃣ Calculate Indicators

For each timeframe:

EMA20
EMA50
Resistance = last 20 high max
Support = last 20 low min
Volume Avg = last 5 mean

3️⃣ Trend Detection (1H)
IF EMA20_1H > EMA50_1H
   trend = UP
ELSE IF EMA20_1H < EMA50_1H
   trend = DOWN
ELSE
   trend = SIDEWAYS


If sideways → STOP (no trade)

4️⃣ Structure Break (15m)
For BUY:
IF Close_15m > Resistance_15m
AND Volume spike
   structure_break = TRUE

For SELL:
IF Close_15m < Support_15m
AND Volume spike
   structure_break = TRUE

5️⃣ Entry Trigger (5m)
BUY Condition
IF trend == UP
AND structure_break == TRUE
AND Close_5m > Previous_5m_High
   ENTRY = BUY
   SL = Current_5m_Low
   TARGET = 1:2 RR

SELL Condition
IF trend == DOWN
AND structure_break == TRUE
AND Close_5m < Previous_5m_Low
   ENTRY = SELL
   SL = Current_5m_High
   TARGET = 1:2 RR

🔥 Full Combined Logic
IF trend == UP
AND Close_15m > Resistance_15m
AND Volume_15m > AvgVol_15m
AND Close_5m > Prev_5m_High
THEN BUY

🛑 Risk Management Layer (Important)

Before placing order:

IF trades_today >= 2:
   STOP

IF time < 9:25:
   STOP

IF ATR low:
   STOP

💎 Exit Logic
IF price hits target:
   exit

IF price hits SL:
   exit

Optional:
   Trail SL after 1R

🧠 Execution Loop Structure

Every 5 minutes:

while market_open:
    fetch_data()
    calculate()
    check_conditions()
    place_trade_if_true()
    monitor_trade()
    sleep(300 seconds)

🔥 Clean Architecture View

Data Layer → Indicator Layer → Signal Layer → Risk Layer → Execution Layer

Keep everything modular.

⚠ Reality Note

If you:

Only breakout + EMA use pannina
Expect 58–65% realistic.

Add range filter → improve.





Trend + Previous Level Break + Strong Volume + Entry Trigger = High Probability Trade





Trend (1H)
+
PDH/PDL Break (15m)
+
Volume Spike
+
OI Build-up
+
Range Filter
+
Time Filter
+
Pullback Entry (5m)
+
1:2 RR
+
TSL after 1R
