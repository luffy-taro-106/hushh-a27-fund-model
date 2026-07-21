# Combined Alpha Signal Search

## Setup

- Base trade: weekly NIFTY 1% OTM 100-point put credit spread.
- Size: 5 spreads when active.
- Treasury: Rs 220,000
- Haircut: 10.0%
- Usable collateral: Rs 198,000
- Method: walk-forward ridge models. Each weekly score uses only prior weeks, then the next week is scored out-of-sample.
- Target 1: next spread P&L per spread.
- Target 2: bad-week probability, defined as P&L <= -Rs 4,000 per spread.

## Strategy Results

| Strategy | Active trades | Avg monthly P&L | Total P&L | Max drawdown | Worst week | Weeks <= -20k | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| known_best_ma50_slope_atr_calm | 133 | Rs 4,085 | Rs 350,118 | -Rs 40,617 | -Rs 28,236 | 9 | 5.3% |
| known_best_ma50_slope | 180 | Rs 5,124 | Rs 439,195 | -Rs 52,695 | -Rs 28,236 | 16 | 7.8% |
| wf_alpha60_ma50slope | 51 | Rs 2,687 | Rs 230,322 | -Rs 28,236 | -Rs 28,236 | 3 | 3.9% |
| wf_combined_top_50pct | 82 | Rs 3,144 | Rs 269,463 | -Rs 34,052 | -Rs 28,236 | 6 | 4.9% |
| wf_alpha_top_40pct | 53 | Rs 2,326 | Rs 199,380 | -Rs 28,236 | -Rs 28,236 | 4 | 5.7% |
| wf_low_risk_bottom_50pct | 83 | Rs 2,655 | Rs 227,544 | -Rs 34,052 | -Rs 28,236 | 7 | 6.0% |
| wf_alpha60_lowrisk60 | 52 | Rs 2,190 | Rs 187,702 | -Rs 28,236 | -Rs 28,236 | 4 | 5.8% |
| wf_alpha50_lowrisk50 | 66 | Rs 2,345 | Rs 201,018 | -Rs 35,257 | -Rs 28,236 | 6 | 6.1% |
| wf_combined60_ma50slope | 57 | Rs 2,319 | Rs 198,786 | -Rs 35,257 | -Rs 28,236 | 5 | 5.3% |
| wf_low_risk_bottom_80pct | 149 | Rs 3,457 | Rs 296,322 | -Rs 53,214 | -Rs 28,236 | 16 | 9.4% |
| wf_alpha_top_50pct | 77 | Rs 2,393 | Rs 205,146 | -Rs 37,187 | -Rs 28,236 | 8 | 7.8% |
| strong_trend_baseline | 234 | Rs 4,426 | Rs 379,401 | -Rs 69,047 | -Rs 28,484 | 27 | 10.7% |
| wf_low_risk_bottom_40pct | 70 | Rs 2,174 | Rs 186,353 | -Rs 34,052 | -Rs 28,236 | 6 | 5.7% |
| wf_low_risk_bottom_70pct | 126 | Rs 3,393 | Rs 290,859 | -Rs 53,214 | -Rs 28,236 | 12 | 7.9% |
| wf_combined_top_30pct | 45 | Rs 1,660 | Rs 142,272 | -Rs 28,236 | -Rs 28,236 | 4 | 6.7% |
| wf_combined_top_40pct | 60 | Rs 2,019 | Rs 173,078 | -Rs 35,257 | -Rs 28,236 | 6 | 6.7% |
| wf_alpha_top_60pct | 99 | Rs 2,569 | Rs 220,194 | -Rs 48,248 | -Rs 28,236 | 10 | 8.1% |
| wf_combined50_ma50slope_atr_calm | 61 | Rs 1,891 | Rs 162,064 | -Rs 37,600 | -Rs 28,236 | 5 | 4.9% |
| wf_low_risk_bottom_60pct | 103 | Rs 2,442 | Rs 209,333 | -Rs 53,621 | -Rs 28,236 | 10 | 7.8% |
| wf_alpha_top_19pct | 23 | Rs 1,176 | Rs 100,764 | -Rs 26,706 | -Rs 26,706 | 2 | 8.7% |
| wf_combined_top_60pct | 100 | Rs 2,353 | Rs 201,691 | -Rs 58,823 | -Rs 28,236 | 10 | 8.0% |
| wf_alpha_top_30pct | 38 | Rs 1,450 | Rs 124,277 | -Rs 38,314 | -Rs 28,236 | 4 | 7.9% |
| wf_combined_top_19pct | 24 | Rs 812 | Rs 69,634 | -Rs 43,758 | -Rs 26,706 | 3 | 8.3% |

## Recommended Alpha Signals

Best interpretable combined alpha:

`known_best_ma50_slope_atr_calm`

It produced Rs 4,085 average monthly P&L, -Rs 40,617 max drawdown, and -Rs 28,236 worst week.

Best walk-forward model score alpha with enough trades:

`wf_combined_top_50pct`

It produced Rs 3,144 average monthly P&L, -Rs 34,052 max drawdown, and -Rs 28,236 worst week.

## Feature Diagnostics

| Feature | Corr to P&L | Corr to bad week | Low bucket avg P&L | High bucket avg P&L | Low bucket bad rate | High bucket bad rate |
|---|---:|---:|---:|---:|---:|---:|
| wf_combined_percentile | 0.130 | -0.121 | Rs 48 | Rs 740 | 17.6% | 8.8% |
| iv_proxy | 0.160 | -0.060 | Rs 43 | Rs 720 | 13.6% | 10.6% |
| ma_50_slope_5d | 0.082 | -0.072 | Rs 165 | Rs 816 | 14.9% | 6.4% |
| wf_pred_pnl_1_spread | 0.070 | -0.072 | -Rs 3 | Rs 605 | 18.4% | 7.9% |
| wf_alpha_percentile | 0.111 | -0.083 | Rs 204 | Rs 802 | 14.7% | 8.8% |
| ma_20_slope_5d | 0.073 | -0.069 | -Rs 13 | Rs 574 | 17.0% | 6.4% |
| iv_change_5d | 0.085 | -0.045 | Rs 170 | Rs 720 | 14.9% | 6.4% |
| atr_pct_14 | 0.090 | -0.019 | Rs 126 | Rs 633 | 14.9% | 10.6% |
| net_credit_points | 0.094 | 0.023 | Rs 152 | Rs 588 | 10.6% | 12.8% |
| dist_ma_50 | 0.043 | -0.026 | -Rs 7 | Rs 408 | 14.9% | 12.8% |
| atr_pct_14_rank_252 | 0.002 | 0.069 | Rs 629 | Rs 761 | 4.2% | 8.7% |
| dist_ma_100 | 0.047 | -0.020 | Rs 116 | Rs 143 | 14.9% | 17.0% |

## Score Buckets


`wf_alpha_percentile`
| Bucket | Trades | Avg P&L / spread | Bad-week rate | Avg score |
|---:|---:|---:|---:|---:|
| 0 | 34 | Rs 204 | 14.7% | 0.13 |
| 1 | 34 | -Rs 39 | 17.6% | 0.31 |
| 2 | 34 | -Rs 4 | 14.7% | 0.46 |
| 3 | 34 | Rs 414 | 8.8% | 0.63 |
| 4 | 34 | Rs 802 | 8.8% | 0.85 |

`wf_combined_percentile`
| Bucket | Trades | Avg P&L / spread | Bad-week rate | Avg score |
|---:|---:|---:|---:|---:|
| 0 | 34 | Rs 48 | 17.6% | 0.14 |
| 1 | 34 | Rs 222 | 14.7% | 0.32 |
| 2 | 34 | -Rs 176 | 14.7% | 0.48 |
| 3 | 34 | Rs 543 | 8.8% | 0.66 |
| 4 | 34 | Rs 740 | 8.8% | 0.85 |

`wf_risk_percentile`
| Bucket | Trades | Avg P&L / spread | Bad-week rate | Avg score |
|---:|---:|---:|---:|---:|
| 0 | 34 | Rs 560 | 8.8% | 0.19 |
| 1 | 34 | Rs 493 | 8.8% | 0.33 |
| 2 | 34 | Rs 334 | 8.8% | 0.50 |
| 3 | 34 | Rs 59 | 17.6% | 0.66 |
| 4 | 34 | -Rs 68 | 20.6% | 0.85 |

## Read

The strongest alpha in this small sample still comes from trend-quality features, especially the 50-DMA slope. The walk-forward combined model is useful as a confirmation layer, but it does not dominate the simpler slope rule in every risk metric.

Treat the combined signal as a second gate: use it to avoid low-quality weeks after the core trend/slope filter passes, not as a standalone black-box model.
