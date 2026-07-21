# Filtered NIFTY Put Spread Backtest

## Objective

Reduce drawdown and make option income less dependent on selling every week. All variants use the same base trade as the prior test: 1.0% OTM NIFTY 100-point put credit spread. When a filter allows trading, the model sells the maximum size allowed by collateral: 5 spreads.

## Collateral

- Treasury: Rs 220,000
- Haircut: 10.0%
- Usable collateral: Rs 198,000
- Margin assumption per spread: Rs 37,200
- Max active spreads: 5

## Filter Results

| Strategy | Active trades | Skipped weeks | Avg monthly P&L | Total P&L | Max drawdown | Worst month | Positive months | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| strong_trend_price100_50gt100 | 234 | 139 | Rs 4,426 | Rs 379,401 | -Rs 69,047 | -Rs 47,502 | 44.8% | 10.7% |
| trend_close_gt_100dma | 270 | 103 | Rs 5,013 | Rs 429,678 | -Rs 73,589 | -Rs 47,502 | 50.6% | 11.1% |
| strong_trend_rsi_45_to_70 | 171 | 202 | Rs 3,665 | Rs 314,165 | -Rs 74,556 | -Rs 43,466 | 42.5% | 10.5% |
| trend_100_damage | 253 | 120 | Rs 5,136 | Rs 440,214 | -Rs 78,925 | -Rs 52,242 | 50.6% | 10.7% |
| trend_100_damage_rsi_gt_50 | 215 | 158 | Rs 4,542 | Rs 389,323 | -Rs 79,949 | -Rs 43,466 | 48.3% | 10.7% |
| trend_100_rsi_gt_50 | 216 | 157 | Rs 4,228 | Rs 362,394 | -Rs 79,949 | -Rs 44,682 | 48.3% | 11.1% |
| strong_trend_rsi_gt_50 | 180 | 193 | Rs 3,641 | Rs 312,117 | -Rs 84,494 | -Rs 43,466 | 42.5% | 10.6% |
| trend_close_gt_200dma | 296 | 77 | Rs 3,800 | Rs 325,682 | -Rs 102,392 | -Rs 46,906 | 51.7% | 12.8% |
| trend_close_gt_50dma | 249 | 124 | Rs 4,591 | Rs 393,565 | -Rs 116,006 | -Rs 44,682 | 51.7% | 11.6% |
| rsi_45_to_70 | 241 | 132 | Rs 4,098 | Rs 351,240 | -Rs 116,387 | -Rs 43,466 | 57.5% | 13.3% |
| rsi_gt_55 | 190 | 183 | Rs 3,169 | Rs 271,628 | -Rs 119,201 | -Rs 48,915 | 48.3% | 12.1% |
| conservative_combo | 208 | 165 | Rs 3,271 | Rs 280,384 | -Rs 120,549 | -Rs 54,033 | 44.8% | 11.1% |
| trend_damage_premium_cooldown | 219 | 154 | Rs 3,972 | Rs 340,489 | -Rs 121,622 | -Rs 54,033 | 48.3% | 11.4% |
| rsi_50_to_70 | 197 | 176 | Rs 3,906 | Rs 334,851 | -Rs 122,764 | -Rs 44,682 | 58.6% | 12.2% |
| trend_damage | 243 | 130 | Rs 4,847 | Rs 415,457 | -Rs 130,150 | -Rs 43,466 | 50.6% | 11.1% |
| trend_damage_premium | 242 | 131 | Rs 4,811 | Rs 412,343 | -Rs 130,150 | -Rs 43,466 | 50.6% | 11.2% |
| rsi_gt_45 | 281 | 92 | Rs 4,216 | Rs 361,382 | -Rs 142,567 | -Rs 43,466 | 52.9% | 13.2% |
| baseline_max_lots | 373 | 0 | Rs 4,421 | Rs 378,915 | -Rs 149,896 | -Rs 121,243 | 60.9% | 14.5% |
| premium_floor_10pts | 372 | 1 | Rs 4,384 | Rs 375,801 | -Rs 149,896 | -Rs 121,243 | 60.9% | 14.5% |
| quality_combo | 214 | 159 | Rs 3,677 | Rs 315,196 | -Rs 156,516 | -Rs 54,033 | 47.1% | 11.2% |
| no_recent_damage | 307 | 66 | Rs 4,514 | Rs 386,954 | -Rs 161,570 | -Rs 52,242 | 56.3% | 12.7% |
| rsi_gt_50 | 237 | 136 | Rs 4,025 | Rs 344,993 | -Rs 175,813 | -Rs 44,682 | 55.2% | 12.2% |
| volatility_cap | 338 | 35 | Rs 1,576 | Rs 135,083 | -Rs 183,753 | -Rs 121,243 | 56.3% | 14.8% |

## Recommended Filter

Use `strong_trend_price100_50gt100` as the first filtered version. It produced Rs 4,426 average monthly P&L with -Rs 69,047 max drawdown at max sizing.

The strictest drawdown result was `strong_trend_price100_50gt100`. The recommendation prefers a filter that keeps at least the baseline average monthly P&L while reducing drawdown.

## Filter Definitions

- `trend_close_gt_50dma`: trade only when NIFTY closes above its 50-day moving average.
- `trend_close_gt_100dma`: trade only when NIFTY closes above its 100-day moving average.
- `trend_close_gt_200dma`: trade only when NIFTY closes above its 200-day moving average.
- `trend_100_damage`: 100-DMA trend plus recent-damage filter.
- `strong_trend_price100_50gt100`: trade only when NIFTY closes above its 100-DMA and the 50-DMA is above the 100-DMA.
- `rsi_gt_45`, `rsi_gt_50`, `rsi_gt_55`: trade only when 14-day RSI is above the threshold.
- `rsi_45_to_70`, `rsi_50_to_70`: trade only when RSI is constructive but not overheated.
- `trend_100_rsi_gt_50`, `strong_trend_rsi_gt_50`, `strong_trend_rsi_45_to_70`, `trend_100_damage_rsi_gt_50`: RSI combined with trend and damage filters.
- `no_recent_damage`: skip if 5-day return is below -2.5% or 20-day drawdown is worse than -4%.
- `volatility_cap`: skip if volatility proxy is above 25% or has jumped more than 35% in five sessions.
- `premium_floor_10pts`: trade only if modelled spread credit is at least 10 NIFTY points.
- `trend_damage`: 50-DMA trend plus recent-damage filter.
- `trend_damage_premium`: trend, damage, and minimum premium.
- `trend_damage_premium_cooldown`: same as above, then skip two weeks after a large losing week.
- `quality_combo`: trend, damage, IV cap at 30%, minimum premium, and two-week cooldown.
- `conservative_combo`: 100-DMA trend, tighter damage filter, IV cap at 25%, minimum premium, and two-week cooldown.
