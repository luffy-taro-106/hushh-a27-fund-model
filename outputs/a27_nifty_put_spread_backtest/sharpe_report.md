# NIFTY Put Spread Sharpe Report

Sharpe is calculated from weekly option-overlay returns on the Rs 2.2 lakh treasury sleeve. Skipped weeks are included as zero-P&L weeks. The table also includes annualized weekly Sortino for downside-volatility context.

## Key Strategies

| Group | Strategy | Sharpe | Sortino | Avg monthly | Max DD | Worst week | Bad weeks <= -20k |
|---|---|---:|---:|---:|---:|---:|---:|
| alpha_signal | known_best_ma50_slope_atr_calm | 1.26 | 0.91 | Rs 4,096 | -Rs 40,617 | -Rs 28,236 | 9 |
| indicator_filters | ma50_slope_gt_0_2pct_atr_calm | 1.26 | 0.91 | Rs 4,096 | -Rs 40,617 | -Rs 28,236 | 9 |
| alpha_signal | known_best_ma50_slope | 1.24 | 1.32 | Rs 5,138 | -Rs 52,695 | -Rs 28,236 | 16 |
| indicator_filters | ma50_slope_gt_0_2pct | 1.24 | 1.32 | Rs 5,138 | -Rs 52,695 | -Rs 28,236 | 16 |
| alpha_signal | wf_combined_top_50pct | 1.19 | 0.67 | Rs 3,152 | -Rs 34,052 | -Rs 28,236 | 6 |
| alpha_signal | wf_low_risk_bottom_50pct | 0.96 | 0.59 | Rs 2,662 | -Rs 34,052 | -Rs 28,236 | 7 |
| risk_controls | base2_high3_if_5pct_above100dma | 0.91 | 0.87 | Rs 2,406 | -Rs 36,986 | -Rs 16,942 | 0 |
| alpha_signal | strong_trend_baseline | 0.86 | 0.95 | Rs 4,438 | -Rs 69,047 | -Rs 28,484 | 27 |
| indicator_filters | strong_trend_baseline | 0.86 | 0.95 | Rs 4,438 | -Rs 69,047 | -Rs 28,484 | 27 |
| active_risk_controls | hold_to_expiry_5 | 0.86 | 0.95 | Rs 4,438 | -Rs 69,047 | -Rs 28,484 | 27 |
| risk_controls | fixed_5_spreads | 0.86 | 0.95 | Rs 4,438 | -Rs 69,047 | -Rs 28,484 | 27 |
| risk_controls | fixed_3_spreads | 0.86 | 0.95 | Rs 2,663 | -Rs 41,428 | -Rs 17,091 | 0 |
| active_risk_controls | extra_put_150_profit50_stop4x | 0.62 | 0.66 | Rs 2,291 | -Rs 48,472 | -Rs 20,788 | 2 |

## Top 20 By Weekly Sharpe

| Group | Strategy | Sharpe | Sortino | Avg monthly | Max DD | Worst week | Bad weeks <= -20k |
|---|---|---:|---:|---:|---:|---:|---:|
| risk_controls | stop_loss_proxy_2x_credit | 2.66 | 3.64 | Rs 8,919 | -Rs 34,268 | -Rs 19,721 | 0 |
| risk_controls | stop_loss_proxy_3x_credit | 1.71 | 2.06 | Rs 6,998 | -Rs 49,982 | -Rs 24,307 | 7 |
| alpha_signal | wf_alpha60_ma50slope | 1.36 | 1.90 | Rs 2,694 | -Rs 28,236 | -Rs 28,236 | 3 |
| indicator_filters | ma20_slope_positive_atr_calm | 1.28 | 0.92 | Rs 4,206 | -Rs 52,254 | -Rs 28,236 | 9 |
| alpha_signal | known_best_ma50_slope_atr_calm | 1.26 | 0.91 | Rs 4,096 | -Rs 40,617 | -Rs 28,236 | 9 |
| indicator_filters | ma50_slope_gt_0_2pct_atr_calm | 1.26 | 0.91 | Rs 4,096 | -Rs 40,617 | -Rs 28,236 | 9 |
| alpha_signal | known_best_ma50_slope | 1.24 | 1.32 | Rs 5,138 | -Rs 52,695 | -Rs 28,236 | 16 |
| indicator_filters | ma50_slope_gt_0_2pct | 1.24 | 1.32 | Rs 5,138 | -Rs 52,695 | -Rs 28,236 | 16 |
| alpha_signal | wf_combined_top_50pct | 1.19 | 0.67 | Rs 3,152 | -Rs 34,052 | -Rs 28,236 | 6 |
| alpha_signal | wf_alpha_top_40pct | 1.08 | 0.39 | Rs 2,332 | -Rs 28,236 | -Rs 28,236 | 4 |
| indicator_filters | slope_20_50_positive | 1.03 | 1.08 | Rs 4,230 | -Rs 86,442 | -Rs 28,236 | 16 |
| alpha_signal | wf_alpha60_lowrisk60 | 1.03 | 0.37 | Rs 2,196 | -Rs 28,236 | -Rs 28,236 | 4 |
| alpha_signal | wf_combined60_ma50slope | 1.00 | 2.27 | Rs 2,325 | -Rs 35,257 | -Rs 28,236 | 5 |
| alpha_signal | wf_low_risk_bottom_50pct | 0.96 | 0.59 | Rs 2,662 | -Rs 34,052 | -Rs 28,236 | 7 |
| indicator_filters | trend_slope_damage_combo | 0.96 | 0.99 | Rs 3,897 | -Rs 96,495 | -Rs 28,236 | 16 |
| filtered | trend_100_damage | 0.95 | 1.14 | Rs 5,150 | -Rs 78,925 | -Rs 28,484 | 30 |
| indicator_filters | price_above_50dma | 0.95 | 1.04 | Rs 4,363 | -Rs 74,556 | -Rs 28,418 | 21 |
| alpha_signal | wf_low_risk_bottom_70pct | 0.95 | 0.87 | Rs 3,402 | -Rs 53,214 | -Rs 28,236 | 12 |
| alpha_signal | wf_alpha50_lowrisk50 | 0.94 | 0.47 | Rs 2,351 | -Rs 35,257 | -Rs 28,236 | 6 |
| indicator_filters | mean_reversion_recovery_5dma | 0.94 | 0.18 | Rs 1,174 | -Rs 31,766 | -Rs 23,637 | 1 |
