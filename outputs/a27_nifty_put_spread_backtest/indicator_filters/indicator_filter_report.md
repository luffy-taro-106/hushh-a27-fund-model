# NIFTY Indicator Filter Backtest

## Setup

- Base trade: weekly NIFTY 1% OTM 100-point put credit spread.
- Size: 5 spreads when the filter allows trading.
- Core filter retained: NIFTY above 100-DMA and 50-DMA above 100-DMA.
- Treasury: Rs 220,000
- Haircut: 10.0%
- Usable collateral: Rs 198,000
- Data limitation: this tests price-derived indicators from daily NIFTY data. VIX, breadth, FII/DII, futures OI, and sector breadth are not included because those historical datasets are not in the workspace.

## Results

| Strategy | Active trades | Avg monthly P&L | Total P&L | Max drawdown | Worst week | Worst month | Weeks <= -20k |
|---|---:|---:|---:|---:|---:|---:|---:|
| mean_reversion_recovery_5dma | 21 | Rs 1,171 | Rs 100,380 | -Rs 31,766 | -Rs 23,637 | -Rs 23,637 | 1 |
| ma50_slope_gt_0_2pct_atr_calm | 133 | Rs 4,085 | Rs 350,118 | -Rs 40,617 | -Rs 28,236 | -Rs 23,410 | 9 |
| ma20_slope_positive_atr_calm | 133 | Rs 4,195 | Rs 359,579 | -Rs 52,254 | -Rs 28,236 | -Rs 26,508 | 9 |
| ma50_slope_gt_0_2pct | 180 | Rs 5,124 | Rs 439,195 | -Rs 52,695 | -Rs 28,236 | -Rs 21,721 | 16 |
| slope_50_100_positive | 205 | Rs 3,814 | Rs 326,935 | -Rs 69,047 | -Rs 28,484 | -Rs 52,242 | 24 |
| no_donchian_20_break | 228 | Rs 3,995 | Rs 342,435 | -Rs 69,047 | -Rs 28,484 | -Rs 47,502 | 27 |
| strong_trend_baseline | 234 | Rs 4,426 | Rs 379,401 | -Rs 69,047 | -Rs 28,484 | -Rs 47,502 | 27 |
| bollinger_not_lower_band | 202 | Rs 3,293 | Rs 282,263 | -Rs 74,556 | -Rs 28,484 | -Rs 52,242 | 25 |
| price_above_50dma | 193 | Rs 4,351 | Rs 372,940 | -Rs 74,556 | -Rs 28,418 | -Rs 43,466 | 21 |
| no_swing_10_break | 220 | Rs 3,703 | Rs 317,411 | -Rs 75,518 | -Rs 28,484 | -Rs 47,502 | 27 |
| z20_not_deep_negative | 192 | Rs 3,045 | Rs 260,973 | -Rs 83,339 | -Rs 28,418 | -Rs 43,466 | 24 |
| price_above_20dma | 168 | Rs 2,870 | Rs 246,041 | -Rs 85,488 | -Rs 28,418 | -Rs 43,466 | 21 |
| slope_20_50_positive | 165 | Rs 4,219 | Rs 361,598 | -Rs 86,442 | -Rs 28,236 | -Rs 48,915 | 16 |
| recent_damage_guard | 219 | Rs 3,606 | Rs 309,059 | -Rs 95,584 | -Rs 28,484 | -Rs 52,242 | 27 |
| trend_slope_damage_combo | 160 | Rs 3,886 | Rs 333,102 | -Rs 96,495 | -Rs 28,236 | -Rs 48,915 | 16 |
| atr_expansion_guard | 197 | Rs 3,068 | Rs 263,008 | -Rs 99,003 | -Rs 28,484 | -Rs 46,906 | 23 |
| balanced_recovery_guard | 144 | Rs 3,100 | Rs 265,690 | -Rs 102,034 | -Rs 28,236 | -Rs 48,915 | 16 |
| z20_turning_up | 100 | -Rs 16 | -Rs 1,370 | -Rs 104,877 | -Rs 28,484 | -Rs 46,906 | 18 |
| rsi_recovery_45 | 110 | Rs 378 | Rs 32,377 | -Rs 105,797 | -Rs 28,418 | -Rs 43,466 | 19 |
| mean_reversion_combo | 97 | -Rs 230 | -Rs 19,700 | -Rs 114,887 | -Rs 28,484 | -Rs 52,242 | 18 |
| macd_hist_positive | 106 | Rs 688 | Rs 59,013 | -Rs 133,319 | -Rs 28,418 | -Rs 54,033 | 16 |
| macd_hist_improving | 115 | -Rs 634 | -Rs 54,307 | -Rs 155,169 | -Rs 28,484 | -Rs 52,242 | 22 |
| continuation_risk_guard | 74 | -Rs 330 | -Rs 28,287 | -Rs 164,518 | -Rs 27,677 | -Rs 48,915 | 14 |

## Recommended Filter

Use `ma50_slope_gt_0_2pct` for the next version. It produced Rs 5,124 average monthly P&L with -Rs 52,695 max drawdown and -Rs 28,236 worst weekly loss.

## Filter Definitions

- `strong_trend_baseline`: Current filter: NIFTY above 100-DMA and 50-DMA above 100-DMA.
- `slope_20_50_positive`: Avoid when the 20-DMA or 50-DMA is rolling down.
- `slope_50_100_positive`: Avoid when the intermediate trend is rolling over.
- `ma50_slope_gt_0_2pct`: Threshold sweep winner: trade only when 50-DMA has risen at least 0.2% over five sessions.
- `ma50_slope_gt_0_2pct_atr_calm`: Lower-drawdown version: 50-DMA rising and ATR regime not above its 60th percentile.
- `ma20_slope_positive_atr_calm`: Short-term trend repaired and volatility regime calm.
- `price_above_20dma`: Only sell when price is back above the 20-DMA.
- `price_above_50dma`: Only sell when price is back above the 50-DMA.
- `mean_reversion_recovery_5dma`: After a pullback below 20-DMA, wait for close back above 5-DMA.
- `z20_turning_up`: Do not sell while the z-score is still deteriorating.
- `z20_not_deep_negative`: Avoid selling when price is deeply below its 20-DMA.
- `bollinger_not_lower_band`: Avoid when price is near the lower Bollinger band.
- `recent_damage_guard`: Avoid fresh sharp selloffs.
- `atr_expansion_guard`: Avoid volatility expansion regimes.
- `macd_hist_improving`: Sell only when MACD momentum is improving.
- `macd_hist_positive`: Sell only when MACD histogram is positive.
- `no_donchian_20_break`: Avoid fresh 20-day low breakdowns.
- `no_swing_10_break`: Avoid fresh 10-day swing-low breaks.
- `rsi_recovery_45`: RSI must be back above 45 and rising.
- `trend_slope_damage_combo`: Trend slope plus recent-damage guard.
- `mean_reversion_combo`: Mean-reversion recovery: z-score turning up, not lower-band breakdown.
- `continuation_risk_guard`: Avoid conditions that signal fall continuation.
- `balanced_recovery_guard`: Balanced filter: price repaired, mean not deeply negative, no swing break.
