# A27 NIFTY Put Spread Operating Rule

## Selected Rule

Use the NIFTY put spread only when the strong-trend filter is active.

Entry filter:

- NIFTY close > 100-DMA
- 50-DMA > 100-DMA

Sizing:

- Default size: 2 NIFTY put spreads
- Step-up size: 3 NIFTY put spreads only when NIFTY close is at least 5% above its 100-DMA
- No trade when the entry filter is not active
- Do not use 4 or 5 spreads for the Rs 2.2 lakh treasury sleeve

Spread structure:

- Weekly NIFTY put credit spread
- Short put: about 1% OTM
- Long put: 100 points below the short put
- Hold to weekly expiry unless manually overridden by risk committee

Collateral assumption:

- Treasury sleeve: Rs 220,000
- Zerodha collateral haircut assumption: 10%
- Usable collateral: Rs 198,000
- Margin assumption: about Rs 37,200 per 100-point NIFTY spread

## Backtest Result

Variant: `base2_high3_if_5pct_above100dma`

| Metric | Result |
|---|---:|
| Active trades | 234 |
| Max active spreads | 3 |
| Average active spreads | 2.5 |
| Average monthly option P&L | Rs 2,399 |
| Total option P&L | Rs 205,642 |
| Max drawdown | -Rs 36,986 |
| Worst month | -Rs 20,175 |
| Worst week | -Rs 16,942 |

## Practical Read

This rule keeps the same NIFTY spread logic but avoids maxing collateral. It preserves upside in strong markets by stepping up to 3 spreads only when trend strength is clearly above normal, while keeping the default exposure at 2 spreads.

The main control is position sizing by regime. Extra exits, RSI, premium filters, and staggered entry did not improve the result enough to replace this rule.

## Weekly Execution Checklist

Before selling the spread:

1. Check NIFTY close.
2. Check 50-DMA and 100-DMA.
3. If NIFTY close <= 100-DMA, do not trade.
4. If 50-DMA <= 100-DMA, do not trade.
5. If both trend checks pass, sell 2 spreads.
6. If NIFTY close >= 1.05 x 100-DMA, sell 3 spreads.
7. Do not exceed 3 spreads for this Rs 2.2 lakh treasury sleeve.

## Files

- Full risk-control comparison: `outputs/a27_nifty_put_spread_backtest/risk_controls/risk_control_summary.csv`
- Risk-control report: `outputs/a27_nifty_put_spread_backtest/risk_controls/risk_control_report.md`
- Backtest script: `scripts/a27_nifty_put_spread_risk_controls.py`
