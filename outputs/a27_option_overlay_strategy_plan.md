# India A27 Option Overlay Strategy

Prepared for: Manish  
Date: 8 July 2026  
Portfolio base: Rs 10,00,000 paper portfolio

## 1. Objective

The objective is to add a controlled option-income overlay on top of the India A27 equity portfolio without disturbing the long-term equity allocation.

The portfolio is structured as:

| Sleeve | Amount | Purpose |
|---|---:|---|
| Equity basket | Rs 7,80,000 | Core long-term portfolio |
| Treasury / T-bill sleeve | Rs 2,20,000 | Low-risk collateral sleeve |
| Total portfolio | Rs 10,00,000 | Paper model capital |

The option strategy should use the treasury sleeve as collateral, generate incremental income, and avoid taking assignment or stock-specific settlement risk.

## 2. Why We Rejected Individual Stock Options

We first checked whether we could sell options on the individual stocks in the 27-stock portfolio.

This was rejected for three reasons:

1. Indian stock options are physically settled.
2. Lot sizes are large, so even one stock-option lot can create a very large delivery or assignment obligation.
3. With a Rs 10 lakh portfolio, the margin or settlement value of many single-stock option lots is too large compared with available capital.

This makes individual covered calls and cash-secured puts impractical for the current portfolio size. The issue is not just premium or margin; the bigger issue is physical settlement and lot-size mismatch.

## 3. Why We Shifted To Index Options

We then shifted the overlay from individual stock options to index options.

NIFTY index options are better suited because:

1. They are cash-settled, so there is no physical delivery of shares.
2. They are highly liquid compared with most stock options.
3. Margin requirement is more manageable.
4. NIFTY is a reasonable proxy for our 27-stock portfolio because the portfolio has high NIFTY exposure.
5. The risk can be managed at the index level instead of managing 27 separate option books.

For this portfolio, NIFTY was preferred over individual stock options because it gives cleaner execution, cleaner settlement, and better scalability.

## 4. Why Not Naked NIFTY Put Selling

Plain NIFTY put selling was also rejected as the main operating strategy.

Although naked NIFTY put selling gives higher premium, it has two problems:

1. Downside loss can become very large during a sharp market fall.
2. Margin requirement can expand when volatility rises.

Since the equity portfolio is already long market risk, selling naked puts would add more downside exposure exactly when the equity book is also losing money.

The conclusion was that naked selling is not suitable as the default strategy for this portfolio.

## 5. Final Strategy: Weekly NIFTY Bull Put Spread

The selected strategy is a weekly NIFTY bull put spread.

Structure:

1. Sell one NIFTY put option around 1% out-of-the-money.
2. Buy one NIFTY put option 100 points below the short put.
3. Hold until weekly expiry, unless manually overridden.

Example from paper trade:

| Item | Value |
|---|---:|
| Entry date | 1 July 2026 |
| Expiry | 7 July 2026 |
| NIFTY entry close | 24,005.85 |
| Short put | 23,750 PE |
| Long put | 23,650 PE |
| Spread width | 100 points |
| Lot size | 65 |
| Number of spreads | 2 |
| Net credit | 17.40 points |
| Premium received | Rs 2,262 |
| Margin used | Rs 74,400 |
| Maximum loss | Rs 10,738 |
| Expiry NIFTY close | 24,398.70 |
| Realized P&L | Rs 2,262 |

## 6. Payoff Logic

For each spread:

Maximum profit:

```text
Net credit received x NIFTY lot size
```

Maximum loss:

```text
(Spread width - net credit) x NIFTY lot size
```

For 2 spreads:

```text
Maximum profit = net credit x 65 x 2
Maximum loss = (100 - net credit) x 65 x 2
```

This is why the spread is preferred over naked selling. The upside is smaller, but the downside is capped before entering the trade.

## 7. Collateral And Sizing Rule

The treasury sleeve is used as collateral.

| Item | Value |
|---|---:|
| Treasury sleeve | Rs 2,20,000 |
| Assumed haircut | 10% |
| Usable collateral | Rs 1,98,000 |
| Margin budget rule | Use max 50% of usable collateral |
| Working margin budget | Rs 99,000 |
| Estimated margin per 100-point NIFTY spread | Rs 37,200 |
| Default allowed spreads | 2 |

The key rule is that we do not use the full collateral. The default size is 2 spreads, even though theoretically more may be possible at times.

## 8. Entry Filter

We do not sell the spread every week blindly.

The trade is allowed only when NIFTY trend conditions are healthy.

Current operating filter:

1. NIFTY close must be above 100-DMA.
2. 50-DMA must be above 100-DMA.
3. Prefer 50-DMA slope to be positive.
4. Avoid trade when volatility is elevated.

Current 8 July 2026 reading:

| Indicator | Value |
|---|---:|
| NIFTY close | 23,882.05 |
| 50-DMA | 23,828.03 |
| 100-DMA | 24,055.83 |
| 50-DMA 5-session slope | -0.02% |
| ATR rank | 59.92% |
| Signal | Failed |

Reason: NIFTY is below the 100-DMA and the 50-DMA is also below the 100-DMA. So the next weekly spread is blocked in the paper model.

## 9. Weekly Vs Monthly Expiry

We compared weekly and monthly expiries.

Weekly expiry was preferred because:

1. Theta decay is faster in the final week.
2. Risk is reviewed every week.
3. The filter has more chances to avoid bad market regimes.
4. Capital is not locked for a full month.
5. Backtest behaviour was better for the weekly overlay.

Monthly options had a wider time window, which means the market has more time to move against the position. Even when the strike is safer, the risk stays open for longer.

## 10. Backtest-Based Operating Rule

The selected operating rule from the backtest is:

1. Default: sell 2 weekly NIFTY put spreads when trend filter passes.
2. Step-up: sell 3 spreads only when NIFTY is at least 5% above its 100-DMA.
3. No trade when the trend filter fails.
4. Do not use 4 or 5 spreads for the Rs 2.2 lakh treasury sleeve.

Backtest result for this rule:

| Metric | Result |
|---|---:|
| Active trades | 234 |
| Max active spreads | 3 |
| Average active spreads | 2.5 |
| Average monthly option P&L | Rs 2,399 |
| Total option P&L | Rs 2,05,642 |
| Max drawdown | -Rs 36,986 |
| Worst month | -Rs 20,175 |
| Worst week | -Rs 16,942 |
| Sharpe | 0.91 |

This rule was chosen because it balances return and drawdown. Higher-size strategies produced more income but had worse drawdowns and larger weekly losses.

## 11. Paper Trading Status

The paper portfolio has been implemented in the dashboard.

Current status as of 8 July 2026:

| Item | Value |
|---|---:|
| Portfolio NAV | Rs 9,99,973 |
| Cash | Rs 4,42,943 |
| Treasury sleeve | Rs 2,20,000 |
| Usable collateral | Rs 1,98,000 |
| Equity market value | Rs 3,37,030 |
| Realized option P&L | Rs 2,262 |
| Current option margin used | Rs 0 |

The first weekly NIFTY put spread expired profitably. The next weekly spread is currently blocked because the market filter has failed.

## 12. Execution Checklist

Before placing a weekly spread:

1. Confirm treasury collateral and available margin.
2. Check NIFTY close, 50-DMA, and 100-DMA.
3. If NIFTY close is below 100-DMA, skip.
4. If 50-DMA is below 100-DMA, skip.
5. If filter passes, select the weekly expiry.
6. Sell the put around 1% OTM.
7. Buy the put 100 points below the short strike.
8. Use 2 spreads by default.
9. Use 3 spreads only in very strong trend conditions.
10. Do not exceed 3 spreads for this portfolio size.

## 13. Final View

The option overlay is not meant to be the primary return engine. The primary portfolio return still comes from the equity basket.

The option overlay is designed to:

1. Use idle treasury collateral efficiently.
2. Generate incremental weekly income.
3. Avoid individual stock option settlement issues.
4. Keep downside capped through spreads.
5. Skip trades when NIFTY trend risk is unfavourable.

In short, the final plan is:

```text
India A27 equity portfolio
+ Rs 2.2 lakh treasury collateral
+ weekly NIFTY bull put spread
+ strict trend filter
+ capped size
+ no trade in weak NIFTY regime
```

This gives us a controlled and scalable option overlay without taking physical settlement risk or overusing collateral.

