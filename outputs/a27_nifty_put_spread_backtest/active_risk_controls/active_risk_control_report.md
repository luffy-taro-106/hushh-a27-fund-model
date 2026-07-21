# Active Risk Controls For Strong-Trend NIFTY Put Spreads

## Setup

- Entry filter fixed: NIFTY close above 100-DMA and 50-DMA above 100-DMA.
- Size fixed at 5 spreads unless the strategy explicitly changes structure.
- Treasury: Rs 220,000
- Haircut: 10.0%
- Usable collateral: Rs 198,000
- Model limitation: exits use daily close and modelled option values, not intraday option-chain fills.

## Results

| Strategy | Avg monthly P&L | Total P&L | Max drawdown | Worst month | Worst week | Avg days held | Profit exits | Stop exits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| extra_put_150_profit50_stop4x | Rs 2,285 | Rs 195,889 | -Rs 48,472 | -Rs 29,101 | -Rs 20,788 | 4.9 | 129 | 24 |
| extra_put_100_profit50 | Rs 3,908 | Rs 334,975 | -Rs 50,473 | -Rs 28,447 | -Rs 31,470 | 5.3 | 125 | 0 |
| extra_put_150_profit50 | Rs 4,055 | Rs 347,577 | -Rs 53,818 | -Rs 50,318 | -Rs 31,245 | 5.2 | 142 | 0 |
| extra_put_100_profit50_stop4x | Rs 1,871 | Rs 160,372 | -Rs 54,896 | -Rs 17,829 | -Rs 20,935 | 4.9 | 109 | 24 |
| extra_put_250_profit50 | Rs 5,045 | Rs 432,440 | -Rs 54,946 | -Rs 50,191 | -Rs 31,319 | 4.9 | 183 | 0 |
| extra_put_200_profit50 | Rs 4,852 | Rs 415,918 | -Rs 63,818 | -Rs 50,771 | -Rs 31,188 | 5.1 | 179 | 0 |
| entry_delay_1d_profit50_stop2x | Rs 1,935 | Rs 165,807 | -Rs 63,846 | -Rs 23,663 | -Rs 26,835 | 3.6 | 179 | 47 |
| stagger_2_2_1_d0_d1_d2 | Rs 3,002 | Rs 257,316 | -Rs 67,241 | -Rs 47,106 | -Rs 28,303 | 5.8 | 0 | 0 |
| entry_delay_1d | Rs 3,142 | Rs 269,196 | -Rs 67,453 | -Rs 48,674 | -Rs 29,626 | 5.8 | 0 | 0 |
| hold_to_expiry_5 | Rs 4,426 | Rs 379,401 | -Rs 69,047 | -Rs 47,502 | -Rs 28,484 | 7.0 | 0 | 0 |
| extra_put_300_lower | Rs 4,770 | Rs 408,838 | -Rs 71,891 | -Rs 55,455 | -Rs 30,260 | 7.0 | 0 | 0 |
| stagger_1_2_2_d0_d1_d2 | Rs 2,092 | Rs 179,314 | -Rs 73,178 | -Rs 56,221 | -Rs 28,700 | 5.1 | 0 | 0 |
| farther_otm_1_5pct | Rs 3,808 | Rs 326,367 | -Rs 76,895 | -Rs 53,686 | -Rs 30,118 | 7.0 | 0 | 0 |
| stagger_2_3_d0_d2 | Rs 1,696 | Rs 145,393 | -Rs 78,246 | -Rs 64,672 | -Rs 29,427 | 5.0 | 0 | 0 |
| stagger_1_1_3_d0_d1_d2 | Rs 1,439 | Rs 123,352 | -Rs 78,680 | -Rs 65,004 | -Rs 29,262 | 4.7 | 0 | 0 |
| stagger_2_3_d1_d2 | Rs 1,182 | Rs 101,311 | -Rs 79,115 | -Rs 65,337 | -Rs 29,332 | 4.4 | 0 | 0 |
| profit75 | Rs 3,989 | Rs 341,956 | -Rs 83,087 | -Rs 48,199 | -Rs 28,484 | 5.6 | 197 | 0 |
| breakeven_breach_exit | Rs 1,243 | Rs 106,577 | -Rs 83,296 | -Rs 45,056 | -Rs 27,194 | 6.3 | 0 | 0 |
| stop3x_only | Rs 2,653 | Rs 227,381 | -Rs 90,948 | -Rs 43,377 | -Rs 27,194 | 6.5 | 0 | 47 |
| profit50_stop3x | Rs 1,415 | Rs 121,247 | -Rs 94,766 | -Rs 43,377 | -Rs 27,194 | 4.4 | 188 | 43 |
| extra_put_200_lower | Rs 6,113 | Rs 523,980 | -Rs 98,511 | -Rs 61,357 | -Rs 31,408 | 7.0 | 0 | 0 |
| profit25 | Rs 1,939 | Rs 166,213 | -Rs 101,932 | -Rs 51,785 | -Rs 28,484 | 4.1 | 206 | 0 |
| profit50 | Rs 2,826 | Rs 242,258 | -Rs 103,482 | -Rs 49,773 | -Rs 28,484 | 4.8 | 201 | 0 |
| close_below_50dma_exit | Rs 2,144 | Rs 183,808 | -Rs 107,229 | -Rs 43,466 | -Rs 28,236 | 5.7 | 0 | 0 |
| entry_delay_2d_profit50_stop2x | Rs 12 | Rs 1,012 | -Rs 114,812 | -Rs 66,369 | -Rs 28,883 | 1.8 | 153 | 39 |
| short_strike_breach_exit | Rs 873 | Rs 74,815 | -Rs 115,241 | -Rs 34,878 | -Rs 27,194 | 6.1 | 0 | 0 |
| profit50_stop2x_short_strike | -Rs 685 | -Rs 58,726 | -Rs 117,923 | -Rs 35,452 | -Rs 26,706 | 3.7 | 159 | 67 |
| entry_delay_2d | -Rs 124 | -Rs 10,612 | -Rs 119,633 | -Rs 82,902 | -Rs 30,221 | 3.1 | 0 | 0 |
| stop2x_only | Rs 31 | Rs 2,677 | -Rs 124,156 | -Rs 45,056 | -Rs 26,706 | 5.8 | 0 | 79 |
| close_below_20dma_exit | -Rs 748 | -Rs 64,137 | -Rs 126,870 | -Rs 30,918 | -Rs 27,194 | 4.8 | 0 | 0 |
| profit50_short_strike_exit | -Rs 477 | -Rs 40,918 | -Rs 131,186 | -Rs 35,452 | -Rs 27,194 | 4.0 | 169 | 0 |
| profit50_stop2x | -Rs 923 | -Rs 79,128 | -Rs 132,615 | -Rs 45,056 | -Rs 26,706 | 3.8 | 161 | 73 |
| farther_otm_1_5pct_profit50_stop2x | -Rs 1,404 | -Rs 120,306 | -Rs 153,537 | -Rs 34,431 | -Rs 29,207 | 3.3 | 156 | 76 |

## Read

Daily exit rules can reduce realized drawdown without simply reducing spread count. The cleanest non-sizing control in this model is an early profit-take rule. Stop-loss rules help worst-week risk, but they also cut the income engine and rely on execution quality.

Delayed entry reduces time in market, but the lower premium makes the trade less attractive unless paired with disciplined profit-taking.

Extra long tail puts reduce some crash exposure, but the extra premium drag is large for weekly trades.
