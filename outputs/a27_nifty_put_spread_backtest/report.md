# A27 NIFTY Put Spread Backtest

## Setup

- Strategy: weekly NIFTY 100-point put credit spread.
- Base rule: short PE about 1.0% below NIFTY close; buy PE 100 points lower.
- Holding period: entry at previous expiry close, exit at next expiry close.
- Data range used for trades: 2019-02-14 to 2026-04-07.
- Treasury collateral: Rs 220,000 less 10.0% haircut = Rs 198,000 usable collateral.
- Current margin assumption: Rs 37,200 per 100-point spread; max by treasury collateral = 5 spreads.
- Premium model: Black-Scholes with trailing 20-day realized volatility proxy, 12% IV floor, 45% IV cap, less 2 NIFTY points entry friction. This is not a historical option-chain replay.

## Strike Sensitivity, 1 Spread

| Short strike distance | Trades | Win rate | Avg credit | Total P&L | Avg monthly P&L | Max drawdown |
|---:|---:|---:|---:|---:|---:|---:|
| 0.5% | 373 | 71.0% | Rs 1,830 | Rs 49,591 | Rs 579 | -Rs 41,321 |
| 1.0% | 373 | 81.8% | Rs 1,326 | Rs 75,783 | Rs 884 | -Rs 29,979 |
| 1.5% | 373 | 86.1% | Rs 903 | Rs 33,411 | Rs 390 | -Rs 32,436 |
| 2.0% | 373 | 88.5% | Rs 595 | -Rs 20,535 | -Rs 240 | -Rs 38,800 |

## Base 1.0% OTM Sizing

| Spreads | Margin used | Collateral use | Total P&L | Avg monthly P&L | Annualized on treasury | Max drawdown |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | Rs 37,200 | 18.8% | Rs 75,783 | Rs 884 | 4.8% | -Rs 29,979 |
| 2 | Rs 74,400 | 37.6% | Rs 151,566 | Rs 1,768 | 9.6% | -Rs 59,959 |
| 5 | Rs 186,000 | 93.9% | Rs 378,915 | Rs 4,421 | 24.1% | -Rs 149,896 |

## Read

The 1.0% OTM spread was the best balance in this test: enough credit to absorb normal down weeks, but not as close to spot as the 0.5% OTM version. Using all available collateral produced the highest profit, but the drawdown was too large for a Rs 2.2 lakh treasury sleeve. The practical starting size is 1 spread; 2 spreads is already a materially more aggressive test.

## Files

- `summary.csv`: scenario-level results.
- `trades_100bp_otm.csv`: base 1.0% OTM trade log.
- `metadata.json`: exact model assumptions.
- Source data cache: `nifty50_daily_source.csv`.

Source data URL: https://raw.githubusercontent.com/kalilurrahman/NIFTY_50_STOCK_DATA/main/NIFTY50_stock_history.csv
