# HushhFundA A27 Strategy Workspace

Private research and execution workspace for the HushhFundA India A27 model.

## Contents

- `Hushh Docs/` - source strategy, allocation, research, and operating documents.
- `scripts/` - Python and notebook code used for strategy research and backtests.
- `notebooks/` - backtesting notebooks.
- `outputs/india_a27_paper_model/` - A27 paper model workbooks.
- `outputs/` - option strategy backtest summaries, charts, and presentation deliverables.

## Current Model Direction

The latest operating view combines the A27 equity execution model with a base RSI cash-secured put overlay. Covered calls and put-wall strikes were reviewed, but the base approach favors fixed/deeper OTM cash-secured puts because it better aligns with the mandate to increase share count over time.

## Notes

- This repository is intended to remain private.
- Local machine artifacts and Office lock files are ignored.
- API keys and broker credentials should be supplied through local environment/config only, not committed.
