# A27 NIFTY Monthly Put Spread Backtest

## Setup

- Strategy: NIFTY 100-point put credit spread held monthly-expiry to monthly-expiry.
- Expiry schedule: last Thursday until August 2025, last Tuesday from September 2025 onward.
- Treasury collateral: Rs 220,000 less 10.0% haircut = Rs 198,000 usable.
- Max-size assumption: 5 spreads using Rs 37,200 margin per spread.
- Premium model: Black-Scholes using trailing 20-day realized-volatility proxy, 12% IV floor, 45% IV cap, less 2 NIFTY points friction. This is not historical option-chain replay.
- Source range: 2007-09-17 to 2026-04-13.

## Results

| Strategy | OTM | Active trades | Avg credit | Total P&L | Avg monthly P&L | Monthly Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact_8pct_monthly_max | 8.0% | 36 | Rs 174 | Rs 6,279 | Rs 73 | 0.51 | Rs 0 | Rs 0 | 0.0% |
| exact_8pct_monthly_half_util | 8.0% | 36 | Rs 70 | Rs 2,511 | Rs 29 | 0.51 | Rs 0 | Rs 0 | 0.0% |
| reference_1pct_monthly_max | 1.0% | 36 | Rs 9,281 | Rs 22,437 | Rs 263 | 0.10 | -Rs 41,631 | -Rs 24,445 | 25.0% |
| reference_2pct_monthly_max | 2.0% | 36 | Rs 6,541 | Rs 7,963 | Rs 93 | 0.04 | -Rs 59,712 | -Rs 26,815 | 19.4% |
| reference_3pct_monthly_max | 3.0% | 36 | Rs 4,260 | -Rs 9,123 | -Rs 107 | -0.05 | -Rs 53,330 | -Rs 29,439 | 13.9% |
| unfiltered_8pct_monthly_max | 8.0% | 86 | Rs 612 | -Rs 12,336 | -Rs 144 | -0.10 | -Rs 32,431 | -Rs 32,431 | 2.3% |
| reference_5pct_monthly_max | 5.0% | 36 | Rs 1,337 | -Rs 16,871 | -Rs 197 | -0.14 | -Rs 31,760 | -Rs 31,760 | 5.6% |

## Read

The exact 8% OTM monthly spread does not produce meaningful premium in this model. It mostly sits at zero or near-zero credit after friction, so the income case is weak even before taxes and slippage. The closer monthly strikes earn premium, but their drawdowns are materially larger and need explicit sizing/risk controls.
