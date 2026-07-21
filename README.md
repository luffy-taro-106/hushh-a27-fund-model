# HushhFundA A27 Strategy Workspace

Private research and execution workspace for the HushhFundA India A27 model.

## Contents

- `Hushh Docs/` - source strategy, allocation, research, and operating documents.
- `scripts/` - Python and notebook code used for strategy research and backtests.
- `notebooks/` - backtesting notebooks.
- `outputs/india_a27_paper_model/` - A27 paper model workbooks.
- `outputs/` - option strategy backtest summaries, charts, and presentation deliverables.

## Current Model Direction

The current personal-account paper model starts on 29 June 2026 with a 78% India A27 equity sleeve and a 22% Government of India T-bill sleeve. The treasury sleeve is booked on the 29 June start date as Rs 1,10,000 face value each in the 182-day `182D241226` and 364-day `364D240627` T-bills, with T+1 settlement on 30 June. It can support a rule-gated weekly NIFTY 100-point bull put spread; no individual-stock option selling is used.

## Daily Paper Model Refresh

Run the model after the NSE close:

```bash
python3 scripts/a27_paper_portfolio_ledger.py
```

To reproduce a historical close:

```bash
python3 scripts/a27_paper_portfolio_ledger.py --as-of 2026-07-13
```

The refresh downloads official NSE end-of-day files and applies the phased construction sequence from inception: T1 opens during portfolio sessions 1-30, T2 cannot open before session 31, and T3 cannot open before session 61. Each tranche is split across two distinct VWAP sessions, and a later tranche also requires the preceding tranche's second session and T+1 progression. A name that remains out of range carries its reserved cash forward; the cash is not reassigned and the earlier tranche cannot be skipped. The refresh then updates T-bill discount accretion and collateral, runs the Tuesday NIFTY signal gate, and writes the dashboard JSON, daily NAV, execution logs, and paper-model report under `outputs/a27_paper_trading_dashboard/`.

Serve the dashboard locally (opening `index.html` directly will not allow its JSON fetch):

```bash
cd outputs/a27_paper_trading_dashboard
python3 -m http.server 8765
```

Then open `http://127.0.0.1:8765/`.

## Notes

- This repository is intended to remain private.
- Local machine artifacts and Office lock files are ignored.
- API keys and broker credentials should be supplied through local environment/config only, not committed.
