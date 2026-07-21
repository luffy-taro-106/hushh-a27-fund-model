# NIFTY Monthly Put Spread Filter Search

## Setup

- Trade tested: NIFTY 100-point put credit spread, held monthly expiry to monthly expiry.
- Expiry schedule: monthly Thursday expiries until August 2025, monthly Tuesday expiries from September 2025 onward.
- Source data: 2007-09-17 to 2026-04-13.
- Backtest trades: 2019-02-28 to 2026-04-13.
- Treasury: Rs 220,000; haircut: 10.0%; usable collateral: Rs 198,000.
- Size: 5 spreads, using Rs 37,200 margin per spread.
- Premium model: Black-Scholes with trailing realized-volatility proxy, 12% IV floor, 45% IV cap, and 2 NIFTY-point entry friction. This is not historical option-chain replay.
- Qualified result filter for ranking: at least 24 active monthly trades, positive total P&L, average active credit above Rs 500, and zero-credit rate no more than 20%.

## Best Qualified By Sharpe

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ma50_slope_gt_0_2pct | 3.0% | 40 | Rs 4,599 | Rs 86,464 | Rs 1,012 | 0.59 | -Rs 28,759 | -Rs 28,759 | 7.5% |
| ma50_slope_gt_0_2pct | 2.0% | 40 | Rs 6,812 | Rs 109,970 | Rs 1,287 | 0.59 | -Rs 57,220 | -Rs 26,815 | 12.5% |
| price_above_20dma | 2.0% | 33 | Rs 6,800 | Rs 94,394 | Rs 1,105 | 0.57 | -Rs 43,244 | -Rs 26,815 | 12.1% |
| premium_floor_10pts | 3.0% | 78 | Rs 5,333 | Rs 129,501 | Rs 1,515 | 0.55 | -Rs 43,651 | -Rs 28,759 | 10.3% |
| simple_price_above_100dma | 3.0% | 60 | Rs 4,731 | Rs 102,061 | Rs 1,194 | 0.52 | -Rs 29,439 | -Rs 29,439 | 8.3% |
| price_above_20dma | 1.0% | 33 | Rs 9,519 | Rs 99,968 | Rs 1,170 | 0.50 | -Rs 39,967 | -Rs 24,445 | 18.2% |
| balanced_recovery_guard | 2.0% | 31 | Rs 6,856 | Rs 82,546 | Rs 966 | 0.50 | -Rs 43,244 | -Rs 26,815 | 12.9% |
| simple_price_above_100dma | 2.0% | 60 | Rs 6,921 | Rs 122,787 | Rs 1,437 | 0.49 | -Rs 37,479 | -Rs 27,215 | 15.0% |
| price_above_20dma | 0.5% | 33 | Rs 11,070 | Rs 103,652 | Rs 1,213 | 0.49 | -Rs 45,136 | -Rs 22,236 | 21.2% |
| strong_trend_baseline | 3.0% | 50 | Rs 4,552 | Rs 78,279 | Rs 916 | 0.45 | -Rs 48,654 | -Rs 29,439 | 8.0% |
| slope_20_50_positive | 2.0% | 36 | Rs 6,738 | Rs 80,077 | Rs 937 | 0.44 | -Rs 43,244 | -Rs 26,948 | 13.9% |
| no_filter | 3.0% | 86 | Rs 5,116 | Rs 107,096 | Rs 1,253 | 0.42 | -Rs 43,651 | -Rs 29,439 | 10.5% |
| premium_floor_5pts | 3.0% | 86 | Rs 5,116 | Rs 107,096 | Rs 1,253 | 0.42 | -Rs 43,651 | -Rs 29,439 | 10.5% |
| ma50_slope_gt_0_2pct | 1.5% | 40 | Rs 8,091 | Rs 88,220 | Rs 1,032 | 0.42 | -Rs 49,335 | -Rs 25,680 | 12.5% |
| simple_price_above_100dma | 1.5% | 60 | Rs 8,190 | Rs 110,985 | Rs 1,299 | 0.42 | -Rs 58,753 | -Rs 25,680 | 15.0% |

## Best Qualified By Monthly P&L

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| premium_floor_10pts | 3.0% | 78 | Rs 5,333 | Rs 129,501 | Rs 1,515 | 0.55 | -Rs 43,651 | -Rs 28,759 | 10.3% |
| simple_price_above_100dma | 2.0% | 60 | Rs 6,921 | Rs 122,787 | Rs 1,437 | 0.49 | -Rs 37,479 | -Rs 27,215 | 15.0% |
| rsi_45_to_70_simple | 0.5% | 51 | Rs 11,291 | Rs 113,459 | Rs 1,328 | 0.41 | -Rs 80,632 | -Rs 22,771 | 27.5% |
| simple_price_above_100dma | 1.5% | 60 | Rs 8,190 | Rs 110,985 | Rs 1,299 | 0.42 | -Rs 58,753 | -Rs 25,680 | 15.0% |
| ma50_slope_gt_0_2pct | 2.0% | 40 | Rs 6,812 | Rs 109,970 | Rs 1,287 | 0.59 | -Rs 57,220 | -Rs 26,815 | 12.5% |
| simple_price_above_50dma | 1.0% | 53 | Rs 9,817 | Rs 109,542 | Rs 1,282 | 0.41 | -Rs 61,400 | -Rs 24,445 | 22.6% |
| trend_premium_floor_5pts | 1.0% | 53 | Rs 9,817 | Rs 109,542 | Rs 1,282 | 0.41 | -Rs 61,400 | -Rs 24,445 | 22.6% |
| simple_price_above_50dma | 0.5% | 53 | Rs 11,252 | Rs 107,214 | Rs 1,255 | 0.38 | -Rs 85,620 | -Rs 22,771 | 26.4% |
| trend_premium_floor_5pts | 0.5% | 53 | Rs 11,252 | Rs 107,214 | Rs 1,255 | 0.38 | -Rs 85,620 | -Rs 22,771 | 26.4% |
| no_filter | 3.0% | 86 | Rs 5,116 | Rs 107,096 | Rs 1,253 | 0.42 | -Rs 43,651 | -Rs 29,439 | 10.5% |
| premium_floor_5pts | 3.0% | 86 | Rs 5,116 | Rs 107,096 | Rs 1,253 | 0.42 | -Rs 43,651 | -Rs 29,439 | 10.5% |
| price_above_20dma | 0.5% | 33 | Rs 11,070 | Rs 103,652 | Rs 1,213 | 0.49 | -Rs 45,136 | -Rs 22,236 | 21.2% |
| simple_price_above_100dma | 3.0% | 60 | Rs 4,731 | Rs 102,061 | Rs 1,194 | 0.52 | -Rs 29,439 | -Rs 29,439 | 8.3% |
| simple_price_above_100dma | 1.0% | 60 | Rs 9,610 | Rs 100,836 | Rs 1,180 | 0.35 | -Rs 91,149 | -Rs 24,445 | 23.3% |
| price_above_20dma | 1.0% | 33 | Rs 9,519 | Rs 99,968 | Rs 1,170 | 0.50 | -Rs 39,967 | -Rs 24,445 | 18.2% |

## Lowest Drawdown Among Qualified Results

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ma50_slope_gt_0_2pct | 3.0% | 40 | Rs 4,599 | Rs 86,464 | Rs 1,012 | 0.59 | -Rs 28,759 | -Rs 28,759 | 7.5% |
| simple_price_above_100dma | 3.0% | 60 | Rs 4,731 | Rs 102,061 | Rs 1,194 | 0.52 | -Rs 29,439 | -Rs 29,439 | 8.3% |
| premium_floor_5pts | 5.0% | 37 | Rs 4,079 | Rs 52,760 | Rs 617 | 0.34 | -Rs 29,878 | -Rs 29,878 | 8.1% |
| slope_20_50_positive | 3.0% | 36 | Rs 4,524 | Rs 51,481 | Rs 602 | 0.35 | -Rs 31,520 | -Rs 28,759 | 8.3% |
| simple_price_above_100dma | 5.0% | 60 | Rs 1,790 | Rs 42,429 | Rs 497 | 0.33 | -Rs 31,760 | -Rs 31,760 | 3.3% |
| strong_trend_baseline | 5.0% | 50 | Rs 1,609 | Rs 15,456 | Rs 181 | 0.12 | -Rs 31,760 | -Rs 31,760 | 4.0% |
| slope_50_100_positive | 5.0% | 45 | Rs 1,600 | Rs 6,989 | Rs 82 | 0.06 | -Rs 31,760 | -Rs 31,760 | 4.4% |
| atr_expansion_guard | 5.0% | 44 | Rs 1,570 | Rs 4,069 | Rs 48 | 0.03 | -Rs 31,760 | -Rs 31,760 | 4.5% |
| no_donchian_20_break | 5.0% | 46 | Rs 1,442 | Rs 1,342 | Rs 16 | 0.01 | -Rs 31,760 | -Rs 31,760 | 4.3% |
| ma50_slope_gt_0_2pct | 5.0% | 40 | Rs 1,635 | Rs 410 | Rs 5 | 0.00 | -Rs 31,760 | -Rs 31,760 | 5.0% |
| rsi_45_to_70_simple | 5.0% | 51 | Rs 2,197 | Rs 47,033 | Rs 550 | 0.37 | -Rs 34,105 | -Rs 31,760 | 3.9% |
| premium_floor_15pts | 3.0% | 36 | Rs 7,199 | Rs 77,189 | Rs 903 | 0.41 | -Rs 34,538 | -Rs 26,996 | 13.9% |
| ma50_slope_gt_0_2pct | 4.0% | 40 | Rs 2,893 | Rs 18,200 | Rs 213 | 0.13 | -Rs 36,498 | -Rs 30,854 | 7.5% |
| simple_price_above_100dma | 2.5% | 60 | Rs 5,741 | Rs 71,056 | Rs 832 | 0.30 | -Rs 36,741 | -Rs 28,602 | 11.7% |
| trend_slope_damage_combo | 3.0% | 34 | Rs 4,517 | Rs 42,201 | Rs 494 | 0.29 | -Rs 37,321 | -Rs 28,759 | 8.8% |

## Practical 50% Collateral Sizing

These rows scale selected max-size results from 5 spreads down to 2 spreads, which keeps margin usage near 50% of usable collateral.

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ma50_slope_gt_0_2pct | 3.0% | 40 | Rs 1,840 | Rs 34,585 | Rs 405 | 0.59 | -Rs 11,504 | -Rs 11,504 |
| simple_price_above_100dma | 3.0% | 60 | Rs 1,893 | Rs 40,824 | Rs 478 | 0.52 | -Rs 11,775 | -Rs 11,775 |
| premium_floor_10pts | 3.0% | 78 | Rs 2,133 | Rs 51,800 | Rs 606 | 0.55 | -Rs 17,460 | -Rs 11,504 |
| simple_price_above_100dma | 2.0% | 60 | Rs 2,769 | Rs 49,115 | Rs 575 | 0.49 | -Rs 14,992 | -Rs 10,886 |

## 8% OTM Check

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| premium_floor_5pts | 8.0% | 12 | Rs 3,798 | Rs 45,576 | Rs 533 | 1.22 | Rs 0 | Rs 0 | 0.0% |
| simple_price_above_100dma | 8.0% | 60 | Rs 372 | Rs 22,347 | Rs 262 | 1.16 | Rs 0 | Rs 0 | 0.0% |
| rsi_45_to_70_simple | 8.0% | 51 | Rs 638 | Rs 32,552 | Rs 381 | 1.13 | Rs 0 | Rs 0 | 0.0% |
| simple_price_above_50dma | 8.0% | 53 | Rs 599 | Rs 31,745 | Rs 371 | 1.10 | Rs 0 | Rs 0 | 0.0% |
| trend_premium_floor_5pts | 8.0% | 8 | Rs 3,527 | Rs 28,215 | Rs 330 | 0.98 | Rs 0 | Rs 0 | 0.0% |
| premium_floor_10pts | 8.0% | 6 | Rs 5,339 | Rs 32,033 | Rs 375 | 0.90 | Rs 0 | Rs 0 | 0.0% |
| strong_trend_baseline | 8.0% | 50 | Rs 264 | Rs 13,183 | Rs 154 | 0.88 | Rs 0 | Rs 0 | 0.0% |
| atr_expansion_guard | 8.0% | 44 | Rs 282 | Rs 12,429 | Rs 145 | 0.83 | Rs 0 | Rs 0 | 0.0% |
| slope_50_100_positive | 8.0% | 45 | Rs 255 | Rs 11,478 | Rs 134 | 0.80 | Rs 0 | Rs 0 | 0.0% |
| ma50_slope_gt_0_2pct | 8.0% | 40 | Rs 284 | Rs 11,374 | Rs 133 | 0.79 | Rs 0 | Rs 0 | 0.0% |
| no_donchian_20_break | 8.0% | 46 | Rs 207 | Rs 9,532 | Rs 112 | 0.72 | Rs 0 | Rs 0 | 0.0% |
| no_swing_10_break | 8.0% | 44 | Rs 217 | Rs 9,532 | Rs 112 | 0.72 | Rs 0 | Rs 0 | 0.0% |
| price_above_50dma | 8.0% | 40 | Rs 237 | Rs 9,469 | Rs 111 | 0.71 | Rs 0 | Rs 0 | 0.0% |
| price_above_20dma | 8.0% | 33 | Rs 286 | Rs 9,429 | Rs 110 | 0.71 | Rs 0 | Rs 0 | 0.0% |
| z20_not_deep_negative | 8.0% | 39 | Rs 242 | Rs 9,429 | Rs 110 | 0.71 | Rs 0 | Rs 0 | 0.0% |

## Unfiltered Strike Sweep

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| no_filter | 0.5% | 86 | Rs 11,287 | -Rs 5,684 | -Rs 67 | -0.01 | -Rs 160,578 | -Rs 23,152 | 32.6% |
| no_filter | 1.0% | 86 | Rs 9,886 | Rs 5,259 | Rs 62 | 0.01 | -Rs 148,571 | -Rs 24,447 | 29.1% |
| no_filter | 1.5% | 86 | Rs 8,488 | -Rs 4,267 | -Rs 50 | -0.01 | -Rs 93,998 | -Rs 25,680 | 22.1% |
| no_filter | 2.0% | 86 | Rs 7,275 | Rs 92,259 | Rs 1,080 | 0.30 | -Rs 60,189 | -Rs 27,215 | 17.4% |
| no_filter | 2.5% | 86 | Rs 6,110 | Rs 56,521 | Rs 661 | 0.19 | -Rs 53,569 | -Rs 28,602 | 15.1% |
| no_filter | 3.0% | 86 | Rs 5,116 | Rs 107,096 | Rs 1,253 | 0.42 | -Rs 43,651 | -Rs 29,439 | 10.5% |
| no_filter | 4.0% | 86 | Rs 3,441 | Rs 36,651 | Rs 429 | 0.15 | -Rs 42,801 | -Rs 30,854 | 8.1% |
| no_filter | 5.0% | 86 | Rs 2,178 | Rs 24,113 | Rs 282 | 0.12 | -Rs 38,326 | -Rs 31,760 | 5.8% |
| no_filter | 6.0% | 86 | Rs 1,327 | -Rs 7,503 | -Rs 88 | -0.05 | -Rs 53,100 | -Rs 32,254 | 3.5% |
| no_filter | 8.0% | 86 | Rs 612 | -Rs 12,336 | -Rs 144 | -0.10 | -Rs 32,431 | -Rs 32,431 | 2.3% |

## Filter Definitions

- `no_filter`: Trade every monthly expiry.
- `price_above_50dma_atr_calm`: Prior chosen monthly check: price above 50-DMA and ATR percentile <= 60.
- `simple_price_above_50dma`: Price above 50-DMA only.
- `simple_price_above_100dma`: Price above 100-DMA only.
- `simple_price_above_200dma`: Price above 200-DMA only.
- `premium_floor_5pts`: Require at least 5 NIFTY points of net credit.
- `premium_floor_10pts`: Require at least 10 NIFTY points of net credit.
- `premium_floor_15pts`: Require at least 15 NIFTY points of net credit.
- `rsi_45_to_70_simple`: Avoid weak RSI and overextended RSI.
- `atr_calm_only`: ATR percentile <= 60 only.
- `trend_premium_floor_5pts`: 50-DMA trend plus minimum 5-point credit.
- `trend_atr_premium_floor_5pts`: 50-DMA, calm ATR, and minimum 5-point credit.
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
