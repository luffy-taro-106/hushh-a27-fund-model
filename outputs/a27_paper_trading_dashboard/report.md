# India A27 Ultra-Real Paper Model — 2026-07-13

This is a paper model built from official end-of-day NSE and RBI data. It does not claim broker fills that did not occur.

## Account summary

- NAV: Rs 1,002,738.82
- Paper P&L: Rs 2,738.82
- Equity market value: Rs 196,078.30
- Equity all-in cost: Rs 193,685.68
- Treasury market value: Rs 211,793.00
- Free cash: Rs 594,867.52
- Usable pledged collateral: Rs 190,613.70
- Construction phase: T1 (portfolio session 11/30)

## Equity execution timeline

- 2026-06-29: AXISBANK T1 S1/2, BAJFINANCE T1 S1/2, BHARTIARTL T1 S1/2, HCLTECH T1 S1/2, HDFCBANK T1 S1/2, ICICIBANK T1 S1/2, INFY T1 S1/2, ITC T1 S1/2, KOTAKBANK T1 S1/2, LT T1 S1/2, PFC T1 S1/2, RECLTD T1 S1/2, TCS T1 S1/2, TMPV T1 S1/2
- 2026-06-30: AXISBANK T1 S2/2, BAJFINANCE T1 S2/2, BHARTIARTL T1 S2/2, HCLTECH T1 S2/2, HDFCBANK T1 S2/2, ICICIBANK T1 S2/2, INFY T1 S2/2, ITC T1 S2/2, KOTAKBANK T1 S2/2, LT T1 S2/2, PFC T1 S2/2, RECLTD T1 S2/2, TCS T1 S2/2, TMPV T1 S2/2
- 2026-07-07: BANKBARODA T1 S1/2
- 2026-07-08: BANKBARODA T1 S2/2

## Treasury execution

- 182-day T-bill: Rs 1,10,000 face bought 29-Jun at Rs 97.42; cash cost Rs 107,162.00.
- 364-day T-bill: Rs 1,10,000 face bought 29-Jun at Rs 94.74; cash cost Rs 104,214.00.
- Trade date: 2026-06-29; T+1 settlement: 2026-06-30; status: PLEDGED; paper pledge date 2026-07-01.
- Residual treasury cash from discount: Rs 8,624.00.

## Options

- No NIFTY option position is open.
- Current action: WAIT_FOR_TUESDAY_SIGNAL.
- Indicative 23950/23850 PE spread for 2026-07-21 shows 22.45 points, but it is not a trade.
- Wait for the completed Tuesday signal before any Wednesday entry.

## Execution and valuation policies

- Equity: Construction phase policy applied from 2026-06-29: T1 opens in portfolio sessions 1-30, T2 in sessions 31-60, and T3 in sessions 61-90. Every tranche is split into Day 1 and Day 2 sessions; a ticker can have at most one execution slice per completed NSE session. Later tranches require both their phase gate and the preceding tranche's second session/T+1 progression. Missed allocations remain reserved for the same ticker. Each slice fills only when the official daily low touches its limit, at min(NSE daily AVG_PRICE, trigger), with estimated buy charges included.
- Treasury: Daily constant-yield T-bill valuation from the RBI 24-Jun weighted-average yield and exact remaining calendar days to maturity.
- Charges: estimated from Zerodha's published schedule; actual contract-note rounding is unavailable in paper trading.

## Sources

- RBI T-bill auction result: https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=63005
- Zerodha charges: https://zerodha.com/charges/
- NSE equity bhavdata: https://archives.nseindia.com/products/content/sec_bhavdata_full_DDMMYYYY.csv
- NSE index close data: https://archives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv
- NSE F&O bhavcopy: https://archives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_YYYYMMDD_F_0000.csv.zip
