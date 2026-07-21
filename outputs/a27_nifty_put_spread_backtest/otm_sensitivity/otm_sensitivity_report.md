# NIFTY Put Spread OTM Sensitivity

## Setup

- Entry filter fixed: NIFTY close above 100-DMA and 50-DMA above 100-DMA.
- Size fixed: 5 spreads.
- Spread width: 100 NIFTY points.
- Exit: hold to expiry.
- Treasury: Rs 220,000
- Haircut: 10.0%
- Usable collateral: Rs 198,000

## Results

| Short strike distance | Avg credit / spread | Avg monthly P&L | Total P&L | Max drawdown | Worst week | Full-loss rate | Near-zero credit |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.0% | Rs 1,225 | Rs 4,426 | Rs 379,401 | -Rs 69,047 | -Rs 28,484 | 10.7% | 0.0% |
| 1.5% | Rs 798 | Rs 3,447 | Rs 295,484 | -Rs 76,895 | -Rs 30,882 | 6.8% | 0.0% |
| 2.0% | Rs 485 | Rs 1,097 | Rs 94,027 | -Rs 89,891 | -Rs 31,813 | 5.6% | 0.0% |
| 3.0% | Rs 136 | -Rs 1,432 | -Rs 122,782 | -Rs 137,943 | -Rs 32,500 | 3.0% | 52.1% |
| 4.0% | Rs 48 | -Rs 414 | -Rs 35,526 | -Rs 60,997 | -Rs 32,500 | 0.9% | 79.5% |
| 5.0% | Rs 17 | -Rs 253 | -Rs 21,654 | -Rs 40,969 | -Rs 30,696 | 0.0% | 90.6% |
| 6.0% | Rs 6 | Rs 84 | Rs 7,177 | Rs 0 | Rs 0 | 0.0% | 95.7% |
| 8.0% | Rs 0 | Rs 1 | Rs 73 | Rs 0 | Rs 0 | 0.0% | 99.1% |

## Read

Moving the short strike very far OTM reduces assignment-style tail hits, but it also destroys premium. In this model, the income engine starts collapsing beyond about 2% OTM. At 4%-8% OTM, most weeks do not pay enough credit for the risk and execution cost.
