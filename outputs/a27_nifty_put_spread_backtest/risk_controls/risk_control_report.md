# Strong-Trend NIFTY Put Spread Risk Controls

## Setup

- Entry filter fixed: NIFTY close above 100-DMA and 50-DMA above 100-DMA.
- Base trade: weekly NIFTY put credit spread.
- Treasury: Rs 220,000
- Haircut: 10.0%
- Usable collateral: Rs 198,000
- Margin assumption: Rs 37,200 per 100-point spread.

## Risk-Control Results

| Strategy | Max spreads | Avg active spreads | Avg monthly P&L | Total P&L | Max drawdown | Worst month | Worst week |
|---|---:|---:|---:|---:|---:|---:|---:|
| fixed_1_spreads | 1 | 1.0 | Rs 885 | Rs 75,880 | -Rs 13,809 | -Rs 9,500 | -Rs 5,697 |
| fixed_2_spreads | 2 | 2.0 | Rs 1,770 | Rs 151,760 | -Rs 27,619 | -Rs 19,001 | -Rs 11,394 |
| stop_loss_proxy_2x_credit | 5 | 5.0 | Rs 8,895 | Rs 762,414 | -Rs 34,268 | -Rs 17,860 | -Rs 19,721 |
| base2_high3_if_5pct_above100dma | 3 | 2.5 | Rs 2,399 | Rs 205,642 | -Rs 36,986 | -Rs 20,175 | -Rs 16,942 |
| fixed3_monthly_loss_stop_15k | 3 | 3.0 | Rs 2,733 | Rs 234,302 | -Rs 41,428 | -Rs 28,501 | -Rs 17,091 |
| fixed_3_spreads | 3 | 3.0 | Rs 2,656 | Rs 227,641 | -Rs 41,428 | -Rs 28,501 | -Rs 17,091 |
| fixed3_loss10k_cooldown_3w_to1 | 3 | 2.5 | Rs 2,046 | Rs 175,374 | -Rs 41,938 | -Rs 18,884 | -Rs 17,051 |
| fixed_3_1_5pct_otm | 3 | 3.0 | Rs 2,068 | Rs 177,291 | -Rs 46,137 | -Rs 32,212 | -Rs 18,529 |
| base2_high4_if_5pct_above100dma | 4 | 3.1 | Rs 3,028 | Rs 259,524 | -Rs 48,760 | -Rs 25,420 | -Rs 22,589 |
| stop_loss_proxy_3x_credit | 5 | 5.0 | Rs 6,979 | Rs 598,251 | -Rs 49,982 | -Rs 29,646 | -Rs 24,307 |
| drawdown_30k_derisk_5_to_2 | 5 | 2.8 | Rs 1,861 | Rs 159,496 | -Rs 51,566 | -Rs 46,906 | -Rs 28,484 |
| fixed_4_spreads | 4 | 4.0 | Rs 3,541 | Rs 303,521 | -Rs 55,237 | -Rs 38,002 | -Rs 22,787 |
| drawdown_40k_derisk_5_to_2 | 5 | 2.9 | Rs 1,635 | Rs 140,177 | -Rs 55,999 | -Rs 46,906 | -Rs 28,484 |
| monthly_loss_stop_25k | 5 | 5.0 | Rs 4,556 | Rs 390,503 | -Rs 69,047 | -Rs 47,502 | -Rs 28,484 |
| fixed_5_spreads | 5 | 5.0 | Rs 4,426 | Rs 379,401 | -Rs 69,047 | -Rs 47,502 | -Rs 28,484 |
| monthly_loss_stop_15k | 5 | 5.0 | Rs 4,161 | Rs 356,682 | -Rs 70,888 | -Rs 26,777 | -Rs 28,418 |
| fixed_5_1_5pct_otm | 5 | 5.0 | Rs 3,447 | Rs 295,484 | -Rs 76,895 | -Rs 53,686 | -Rs 30,882 |
| fixed_5_2pct_otm | 5 | 5.0 | Rs 1,097 | Rs 94,027 | -Rs 89,891 | -Rs 58,007 | -Rs 31,813 |

## Read

The cleanest way to reduce risk is not another entry signal. It is a sizing rule. Moving from 5 spreads to 3 spreads keeps the same trade logic but cuts drawdown and worst-week loss roughly in proportion.

The monthly-loss stop helps control calendar-month damage, but it does not improve the worst-week risk because a single weekly expiry can still lose before the stop activates.

The stop-loss proxy is shown only as an execution-risk scenario. It assumes a losing spread can be closed around a multiple of entry credit, which cannot be validated from daily index data alone.
