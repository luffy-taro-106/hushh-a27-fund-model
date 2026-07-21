# India A27 + T-Bill Collateral + NIFTY Put Spread Execution Plan

Date: 2026-07-07  
Account size used in this plan: Rs 10,00,000  
Broker assumed: Zerodha  
Base portfolio: 78% India A27 equity sleeve + 22% T-bill treasury sleeve  
Options overlay: NIFTY weekly 100-point bull put spread, only when the trend and volatility filters pass

Current paper-ledger correction (2026-07-13): the treasury sleeve belongs to the portfolio from its 2026-06-29 start date. It is therefore booked as a secondary-market paper purchase on 2026-06-29, not as a 2026-07-08 primary-auction purchase. The two positions are `182D241226` (ISIN `IN002026Y121`) and `364D240627` (ISIN `IN002026Z128`), Rs 1,10,000 face value each, with T+1 settlement on 2026-06-30. Any later-auction language below applies only to future rollovers.

This is an execution plan, not a return guarantee. Every live order must pass the checks in this file before execution. If Zerodha, NSE, RBI, or the clearing corporation changes margin, haircut, lot size, expiry, pledge eligibility, or settlement rules, the live rule wins over this document.

## 1. Final Strategy Snapshot

| Sleeve | Allocation | Amount | Role |
|---|---:|---:|---|
| India A27 equities | 78% | Rs 7,80,000 | Core long-only equity portfolio |
| Treasury / T-bills | 22% | Rs 2,20,000 | Low-risk collateral pool for option margin |
| Total | 100% | Rs 10,00,000 | Personal account model |

The equity sleeve is the real portfolio. The option strategy is an overlay on the treasury sleeve. It is not a hedge for the 78% equity book. It adds option-income risk when the NIFTY regime is favorable and stays inactive when the signal fails.

## 2. Why This Structure Is Being Used

1. Individual stock options are rejected.
   - Stock F&O contracts in India are physically settled.
   - If an in-the-money stock option is held into expiry, the account may need to give or take delivery of the full contract value.
   - A Rs 10 lakh account cannot safely run single-stock option lots on A27 names because one lot can be too large relative to the account.

2. Covered calls on individual A27 stocks are rejected for this Rs 10 lakh account.
   - Covered calls require holding the exchange lot quantity of the stock.
   - Many A27 holdings in a Rs 10 lakh account are far below one full F&O lot.
   - Selling a call without enough stock would create physical-settlement risk.

3. Cash-secured puts on individual A27 stocks are rejected.
   - A short stock put can create stock delivery obligation if it expires ITM.
   - The assignment value for one lot can exceed the available account capital.

4. NIFTY index options are accepted.
   - Index F&O is cash-settled, so there is no delivery of underlying shares.
   - NIFTY is the best available liquid index proxy for the A27 equity sleeve.
   - The strategy uses a spread, not naked selling, so maximum loss is capped.

5. T-bills are used as the collateral source.
   - 182-day and 364-day T-bills are pledge-eligible at Zerodha.
   - They are treated as cash-component collateral on Zerodha's approved securities page.
   - Current working haircut is 10%, meaning Rs 2,20,000 of T-bills gives about Rs 1,98,000 usable collateral.

## 3. Sources Checked For India Feasibility

The plan is built around the following live-market constraints:

| Constraint | Verified rule used in this plan | Source |
|---|---|---|
| Stock F&O settlement | Stock F&O contracts require delivery if held ITM into expiry; index F&O is cash-settled | Zerodha physical settlement policy |
| T-bill pledge eligibility | Zerodha supports pledging 182-day and 364-day T-bills | Zerodha pledge support |
| Current T-bill haircut | Zerodha approved-securities data lists 182D/364D T-bills as cash collateral with 10.00% haircut on 2026-07-07 | Zerodha approved securities page and public approved-securities JSON |
| Cash collateral treatment | Cash-component securities can be used fully toward margin; non-cash collateral is subject to the 50% rule | Zerodha approved securities page |
| Pledge timing | Pledge requests can be placed 8:00 AM to 5:00 PM on trading days; successful pledge collateral is credited within about 15 minutes | Zerodha approved securities page |
| Pledge cost | Rs 30 + GST per scrip, regardless of pledged quantity | Zerodha pledge support |
| T-bill purchase route | Kite -> Bids -> Govt. securities -> Place bid; minimum Rs 10,000 and maximum Rs 2 crore | Zerodha G-sec support |
| T-bill bid window | Zerodha T-bill bidding normally opens Monday and closes Tuesday | Zerodha G-sec cutoff support |
| Zerodha T-bill allotment | Zerodha says T-bill allotment is received within T+2 after auction day, excluding holidays | Zerodha allotment support |
| Opening T-bill purchase | The paper portfolio buys `182D241226` and `364D240627` on 2026-06-29 through the secondary-market route, settling T+1 on 2026-06-30 | RBI 2026-06-24 auction result, RBI T+1 rule and NSE listing circular |
| NIFTY expiry day | NSE F&O expiry moved to Tuesday from contracts expiring on or after 2025-09-01 | Zerodha bulletin and NSE circular |
| NIFTY lot size | NIFTY lot size revised from 75 to 65 for 2026 weekly/monthly contracts | NSE circular dated 2025-10-03 |
| Equity settlement | Equity delivery settlement in India is T+1 | Zerodha Varsity / support |

## 4. Capital Map

| Item | Formula | Amount |
|---|---:|---:|
| Starting NAV | Input | Rs 10,00,000 |
| Equity sleeve | 78% of NAV | Rs 7,80,000 |
| Treasury sleeve face value | Opening instruction | Rs 2,20,000 |
| T-bill market value on 2026-07-13 | Constant-yield daily mark | Rs 2,11,793 |
| T-bill haircut | 10% of current market value | Rs 21,179.30 |
| Usable T-bill collateral | Rs 2,11,793 x 90% | Rs 1,90,613.70 |
| Operating free buffer | max(Rs 10,000, 5% of usable collateral) | Rs 10,000 |
| Maximum deployable option margin | Rs 1,90,613.70 - Rs 10,000 | Rs 1,80,613.70 |

Working margin assumption from the backtest:

| Spread type | Margin assumption | Max spreads before buffer | Max spreads after Rs 10,000 buffer |
|---|---:|---:|---:|
| NIFTY 100-point bull put spread | Rs 37,200 per spread | 5 | 4 |

Live rule: the number of spreads must be calculated from Zerodha's live basket margin, not from this assumption. If Zerodha shows higher required margin or final margin, reduce size or skip.

## 5. Opening Execution Timeline From 2026-06-29

| Date | Action |
|---|---|
| Mon 2026-06-29 | Portfolio starts. Buy Rs 1,10,000 face of `182D241226` at the Rs 97.42 paper limit and Rs 1,10,000 face of `364D240627` at the Rs 94.74 paper limit. |
| Tue 2026-06-30 | T+1 funds/securities settlement. Tuesday option signal fails, so no option order is placed. |
| Wed 2026-07-01 | Paper pledge both settled T-bill ISINs; book Rs 70.80 total pledge fee including GST. |
| Tue 2026-07-07 | Weekly option signal fails again; no option order is placed on 2026-07-08. |
| Mon 2026-07-13 | Treasury remains pledged. Continue the equity VWAP schedule; no option position is open. |
| Tue 2026-07-14 after close | Calculate the next weekly NIFTY signal. Enter only on the following session if every gate passes. |

The 29 June fill is a disclosed benchmark paper fill because the selected symbols had no NSE exchange print that day: the RBI 24 June weighted-average yields are rolled to 29 June and the prices are rounded upward to the NSE Rs 0.01 tick. Replace the price or pledge timestamp only when a broker contract note is available.

## 6. Phase 0 - Account Readiness

Complete this before buying equities, T-bills, or options.

1. Confirm Zerodha account is active.
2. Confirm equity delivery segment is active.
3. Confirm F&O segment is active.
4. Confirm the linked bank account has the Rs 10,00,000 available.
5. Confirm nominee, PAN, KYC, demat, and CDSL authorization flow are functional.
6. Confirm Zerodha Console access is working.
7. Confirm Kite Bids -> Govt. securities is visible.
8. Confirm Kite Baskets are available for multi-leg option orders.
9. Confirm the account can receive pledge OTPs from CDSL.
10. Set up the execution log files listed in Section 18.

India feasibility check:
- This is executable in India through Zerodha if the account has equity, F&O, and demat access.
- Do not trade options until F&O activation and risk disclosure are complete.
- Do not pledge securities until CDSL authorization is working.

## 7. Phase 1 - Fund Transfer And Cash Split

Transfer Rs 10,00,000 to Zerodha.

| Use | Amount | Ledger treatment |
|---|---:|---|
| A27 equity buy program | Rs 7,80,000 | Equity deployment ledger |
| T-bill purchase program | Rs 2,20,000 | Treasury ledger |
| Total | Rs 10,00,000 | Zerodha trading balance before execution |

Rules:

1. Do not use equity-sleeve cash for option margin.
2. Do not use treasury-sleeve cash for equity averaging unless Manish approves a sleeve change.
3. The opening T-bills are bought on 2026-06-29, settle on 2026-06-30 and are paper-pledged on 2026-07-01; residual discount cash stays in the treasury ledger.
4. Any unspent odd-lot equity cash remains in the equity ledger.
5. Any T-bill bid excess or refund remains in the treasury ledger.

India feasibility check:
- Zerodha G-sec bids require sufficient funds in the trading account on bid closing date.
- Equity delivery orders require cash before execution.

## 8. Phase 2 - Build The 78% A27 Equity Sleeve

Total equity sleeve: Rs 7,80,000.

Use CNC delivery orders only. Do not use MIS, MTF, intraday leverage, or F&O for the equity build.

### Equity Tranche Schedule

| Equity tranche | % of equity sleeve | Amount | Execution condition |
|---|---:|---:|---|
| T1 | 40% | Rs 3,12,000 | Buy only when the stock is at or below the upper entry range in the model |
| T2 | 35% | Rs 2,73,000 | Buy only when the stock is at or below the midpoint entry range in the model |
| T3 | 25% | Rs 1,95,000 | Buy only when the stock is at or below the lower entry range in the model |
| Total | 100% | Rs 7,80,000 | Full A27 sleeve target |

Timing:

1. T1 phase opens in portfolio trading sessions 1-30, beginning with 29 June 2026 as session 1.
2. T2 is phase-locked until portfolio trading session 31. Reaching the midpoint trigger early does not pull T2 forward.
3. T3 is phase-locked until portfolio trading session 61. Reaching the lower trigger early does not pull T3 forward.
4. Each tranche still requires its own price trigger and two separate VWAP sessions.
5. A name that remains out of range carries its reserved cash forward for that same name. Do not reallocate the cash to another stock and do not skip the earlier tranche.
6. After a phase gate opens, the preceding tranche must also have completed both VWAP sessions and T+1 progression before the next tranche may begin.
7. If a tranche trigger is not reached, do not force the order merely because its phase window opened or ended.
8. If a stock breaches the no-chase ceiling, halt that stock and notify Manish before doing anything.

### Equity Order Execution Rules

1. Use the latest workbook target table before order placement.
2. Recalculate share quantity using live price:
   - quantity = floor(tranche_rupees / intended_limit_price)
   - estimated_order_value = quantity x intended_limit_price
   - unspent_cash = tranche_rupees - estimated_order_value
3. If quantity is zero because the stock price is higher than the tranche amount, do not force the order. Carry the amount as unspent equity cash and combine it with the next same-stock tranche or a later rebalance.
4. Use limit orders.
5. Do not use market orders.
6. Avoid the first 15 minutes and last 15 minutes of the trading session.
7. Preferred execution windows:
   - 10:00 AM to 11:30 AM IST
   - 1:45 PM to 3:00 PM IST
8. Split larger orders over at least 2 sessions where practical.
9. Do not exceed 8% of average daily volume in any stock.
10. Cancel unfilled limit orders at day end. Do not convert them into market orders.
11. Record filled quantity, average price, brokerage/taxes, and final cost.
12. Verify shares move from T1 holdings to demat holdings by T+1, subject to settlement holidays.

India feasibility check:
- India cash equities settle on T+1.
- Indian equities cannot be bought fractionally, so odd-lot cash is normal in a Rs 10 lakh account.
- Delivery trades should be placed as CNC in Zerodha.

## 9. A27 Equity Target And Tranche Table

The table below comes from `India_A27_Model_v0.2.xlsx` and scales the A27 book to the Rs 7,80,000 equity sleeve.

| Ticker | Company | Equity sleeve % | NAV % | Target Rs | T1 40% Rs | T2 35% Rs | T3 25% Rs |
|---|---|---:|---:|---:|---:|---:|---:|
| HDFCBANK | HDFC Bank | 13.83% | 10.79% | 107,874 | 43,150 | 37,756 | 26,969 |
| ICICIBANK | ICICI Bank | 9.98% | 7.78% | 77,844 | 31,138 | 27,245 | 19,461 |
| RELIANCE | Reliance Industries | 8.84% | 6.90% | 68,952 | 27,581 | 24,133 | 17,238 |
| SBIN | State Bank of India | 7.07% | 5.51% | 55,146 | 22,058 | 19,301 | 13,786 |
| TCS | Tata Consultancy Services | 6.16% | 4.80% | 48,048 | 19,219 | 16,817 | 12,012 |
| BHARTIARTL | Bharti Airtel | 6.13% | 4.78% | 47,814 | 19,126 | 16,735 | 11,954 |
| LICI | Life Insurance Corp | 4.51% | 3.52% | 35,178 | 14,071 | 12,312 | 8,794 |
| KOTAKBANK | Kotak Mahindra Bank | 4.42% | 3.45% | 34,476 | 13,790 | 12,067 | 8,619 |
| AXISBANK | Axis Bank | 4.22% | 3.29% | 32,916 | 13,166 | 11,521 | 8,229 |
| LT | Larsen & Toubro | 3.71% | 2.89% | 28,938 | 11,575 | 10,128 | 7,235 |
| BAJFINANCE | Bajaj Finance | 3.56% | 2.78% | 27,768 | 11,107 | 9,719 | 6,942 |
| INFY | Infosys | 3.31% | 2.58% | 25,818 | 10,327 | 9,036 | 6,454 |
| PFC | Power Finance Corp | 3.14% | 2.45% | 24,492 | 9,797 | 8,572 | 6,123 |
| NTPC | NTPC | 2.47% | 1.93% | 19,266 | 7,706 | 6,743 | 4,817 |
| ITC | ITC | 2.36% | 1.84% | 18,408 | 7,363 | 6,443 | 4,602 |
| HCLTECH | HCL Technologies | 2.11% | 1.65% | 16,458 | 6,583 | 5,760 | 4,114 |
| TATAMOTORS | Tata Motors | 1.83% | 1.43% | 14,274 | 5,710 | 4,996 | 3,568 |
| MARUTI | Maruti Suzuki | 1.82% | 1.42% | 14,196 | 5,678 | 4,969 | 3,549 |
| RECLTD | REC Limited | 1.62% | 1.26% | 12,636 | 5,054 | 4,423 | 3,159 |
| POWERGRID | Power Grid Corp | 1.52% | 1.19% | 11,856 | 4,742 | 4,150 | 2,964 |
| SUNPHARMA | Sun Pharmaceutical | 1.48% | 1.15% | 11,544 | 4,618 | 4,040 | 2,886 |
| HINDUNILVR | Hindustan Unilever | 1.25% | 0.98% | 9,750 | 3,900 | 3,413 | 2,438 |
| HAL | Hindustan Aeronautics | 1.20% | 0.94% | 9,360 | 3,744 | 3,276 | 2,340 |
| BANKBARODA | Bank of Baroda | 0.96% | 0.75% | 7,488 | 2,995 | 2,621 | 1,872 |
| UNIONBANK | Union Bank of India | 0.88% | 0.69% | 6,864 | 2,746 | 2,402 | 1,716 |
| CANBK | Canara Bank | 0.82% | 0.64% | 6,396 | 2,558 | 2,239 | 1,599 |
| PNB | Punjab National Bank | 0.80% | 0.62% | 6,240 | 2,496 | 2,184 | 1,560 |

## 10. Equity Sleeve Monitoring

Daily during build:

1. Check unfilled orders.
2. Check filled order prices versus intended limit prices.
3. Check cash left in the equity ledger.
4. Check T+1 settlement status.
5. Check whether any stock moved from WAIT to READY in the workbook.

Weekly after build starts:

1. Update current holdings and current market value.
2. Compare current weight versus target weight.
3. Check if any stock has crossed the no-chase ceiling.
4. Check if any material result, corporate action, split, bonus, rights issue, merger, or thesis break occurred.

Quarterly:

1. Recalculate target drift.
2. Do not rebalance just because there is a small drift.
3. Rebalance only if:
   - total sleeve drift is more than 2% of NAV, or
   - a single name is more than 25% away from its target weight, and
   - the trade value is large enough to justify costs.

## 11. Phase 3 - Buy The 22% Treasury Sleeve In T-Bills

Treasury amount: Rs 2,20,000.

Because Zerodha supports pledging 182-day and 364-day T-bills, the treasury sleeve will be split into two T-bill tranches.

| T-bill tranche | Instrument | Face value | Why |
|---|---|---:|---|
| TB1 | `182D241226`, ISIN `IN002026Y121` | Rs 1,10,000 | Shorter maturity, starts rollover cycle sooner |
| TB2 | `364D240627`, ISIN `IN002026Z128` | Rs 1,10,000 | Longer maturity, keeps collateral stable longer |
| Total | 182D + 364D | Rs 2,20,000 | Full treasury sleeve |

Opening execution record:

1. Trade date is 2026-06-29 through the NSE capital-market secondary route.
2. Buy 1,100 units (Rs 1,10,000 face) of `182D241226` at Rs 97.42; cash cost Rs 1,07,162.
3. Buy 1,100 units (Rs 1,10,000 face) of `364D240627` at Rs 94.74; cash cost Rs 1,04,214.
4. Total cash cost is Rs 2,11,376 and residual treasury cash is Rs 8,624 before pledge fees.
5. Settle both trades T+1 on 2026-06-30 and paper-pledge them on 2026-07-01.

Important:

1. Enter bid amounts in valid Rs 10,000 multiples.
2. Do not bid for 91-day T-bills for this strategy unless Zerodha has made them pledge-eligible and the approved-securities page confirms it.
3. Do not buy through RBI Retail Direct for this execution plan if the purpose is Zerodha option collateral. The securities need to be easily visible and pledgeable in the Zerodha demat/trading ecosystem.
4. The opening trade is a secondary-market paper fill, not a primary-auction allotment.
5. Do not start the option overlay until the T-bills are settled, visible, pledged, and showing as collateral.

India feasibility check:
- Zerodha allows retail bidding in G-secs and T-bills through Kite.
- Zerodha minimum investment is Rs 10,000.
- 182D and 364D T-bills are currently pledge-eligible. This must be checked again on the day of pledge.

## 12. Phase 4 - Pledge T-Bills For Collateral

Pledge only after the T-bills are visible in Zerodha holdings.

Expected pledge math:

| Item | Amount |
|---|---:|
| T-bill face value | Rs 2,20,000 |
| Purchase cost on 2026-06-29 | Rs 2,11,376 |
| Market value on 2026-07-13 | Rs 2,11,793 |
| Working haircut | 10% |
| Modeled usable collateral on 2026-07-13 | Rs 1,90,613.70 |
| Pledge cost for two T-bill ISINs | Rs 70.80 including GST |

Steps:

1. Open Zerodha Console.
2. Go to Portfolio / Holdings.
3. Select the settled `182D241226` T-bill.
4. Click pledge.
5. Select full quantity.
6. Submit pledge request.
7. Authorize via CDSL OTP.
8. Repeat for the settled `364D240627` T-bill.
9. Wait for collateral to show in funds.
10. Confirm collateral is shown as cash-component collateral.
11. Record:
    - ISIN
    - symbol
    - maturity date
    - quantity
    - pledge value
    - haircut
    - collateral received
    - pledge request time
    - collateral credit time

Hard checks before using collateral:

1. Haircut must be 10% or better. If haircut is higher, recalculate size.
2. Security segment must be cash, not non-cash.
3. Limit-breached flag must not prevent pledge.
4. Collateral must be visible in Zerodha before the option order.
5. If collateral is not visible, skip options that week.

India feasibility check:
- This is executable at Zerodha through the pledge system.
- Zerodha states pledged cash-component securities can be used fully toward margin.
- If Zerodha changes the security classification or haircut, the option size changes immediately.

## 13. T-Bill Maturity And Rollover Plan

The treasury sleeve must not disappear while option margin is open.

Rules:

1. Maintain a T-bill ladder log from day one.
2. Record maturity date for each T-bill ISIN.
3. 30 calendar days before maturity, mark the instrument as "maturity approaching".
4. 10 business days before maturity, calculate collateral excluding that maturing T-bill.
5. Do not open a weekly NIFTY spread if the maturing T-bill will reduce collateral below required margin before expiry.
6. On maturity, let the T-bill redeem to cash.
7. Rebid the redeemed amount into a new 182D or 364D T-bill in the next available Zerodha auction.
8. Repledge the new T-bill after allotment.
9. Skip option trades during any gap where pledged collateral is insufficient.

Rollover preference:

| Maturing instrument | Default reinvestment | Reason |
|---|---|---|
| 182D T-bill | New 182D T-bill | Keeps shorter rollover bucket alive |
| 364D T-bill | New 364D T-bill | Keeps longer collateral bucket alive |

Exception:
- If margin availability is tight, prefer the auction that settles and becomes pledgeable sooner in Zerodha.

## 14. Phase 5 - NIFTY Put Spread Strategy

Instrument: NIFTY weekly options on NSE.  
Expiry: Tuesday weekly expiry.  
Lot size used in the plan: 65.  
Spread type: bull put spread.  
Width: 100 NIFTY points.  
Direction: short downside put spread.  
Core purpose: earn option premium when trend is strong and volatility is calm.

Trade construction:

1. Sell one NIFTY put around 1% below spot/reference close.
2. Buy one NIFTY put 100 points below the short put.
3. Same expiry for both legs.
4. Same quantity for both legs.
5. Net position must be a credit spread.

Example, for illustration only:

| Leg | Example strike | Action |
|---|---:|---|
| Short put | 23,800 PE | Sell |
| Long put | 23,700 PE | Buy |
| Spread width | 100 points | Fixed |

Payoff per spread:

| Metric | Formula |
|---|---|
| Max profit | net credit points x 65 |
| Max loss | (100 - net credit points) x 65 |
| Breakeven | short strike - net credit points |

Example if credit is 10 points:

| Metric | 1 spread | 5 spreads |
|---|---:|---:|
| Max profit | Rs 650 | Rs 3,250 |
| Max loss | Rs 5,850 | Rs 29,250 |

## 15. Weekly Signal Rules

Trade only if all four filters pass.

| Filter | Pass condition | Why it exists |
|---|---|---|
| Price trend | NIFTY close > 100-DMA | Avoid selling puts in broad downtrend |
| Trend structure | 50-DMA > 100-DMA | Require medium trend above long trend |
| Trend quality | 50-DMA 5-session slope >= +0.20% | Avoid flat or weakening trend |
| Volatility calm | ATR(14)% percentile over 252 sessions <= 60% | Avoid selling when realized volatility is already stressed |

Definitions:

1. 50-DMA = average of last 50 NIFTY daily closes.
2. 100-DMA = average of last 100 NIFTY daily closes.
3. 50-DMA 5-session slope = (50-DMA today / 50-DMA five trading sessions ago) - 1.
4. True range = max(high - low, abs(high - previous close), abs(low - previous close)).
5. ATR(14)% = 14-session average true range / NIFTY close.
6. ATR percentile = today's ATR(14)% ranked against the last 252 trading sessions.

Data rules:

1. Use completed daily candles only.
2. Do not calculate signals intraday.
3. If any data is missing or stale, skip.
4. If there are fewer than 252 daily observations for ATR percentile due to data issue, skip.
5. Keep the signal calculation sheet/code unchanged once live unless a formal model change is approved.

## 16. Weekly Option Execution Calendar

The strategy uses the next Tuesday weekly expiry.

| Day | Action |
|---|---|
| Tuesday after market close | Update NIFTY close/high/low data and calculate filters. |
| Tuesday evening | If filters fail, mark the week SKIP. If filters pass, prepare the next expiry spread. |
| Wednesday 9:15-9:30 AM | Recheck live NIFTY, pledge collateral, haircut, basket margin, and event risk. |
| Wednesday 9:30-10:30 AM | Enter spread if all checks still pass. |
| Thursday to Monday | Monitor EOD MTM, short strike distance, collateral, and margin. |
| Tuesday expiry day | Close or let expire based on the expiry-day rules below. |

If Wednesday is a market holiday, place the trade on the next trading day only if at least 3 calendar days remain until expiry. If fewer than 3 calendar days remain, skip the week.

## 17. Strike Selection

Inputs:

1. NIFTY reference = latest completed NIFTY close from Tuesday signal day.
2. Live NIFTY spot at entry.
3. Next Tuesday expiry option chain.
4. Current bid/ask depth in both strikes.

Rules:

1. Start with short put around 1% below the NIFTY reference.
2. Use a listed strike with good liquidity.
3. Prefer the nearest liquid strike in the 0.8% to 1.2% OTM range.
4. Buy the protective put exactly 100 points below the short put.
5. Minimum net credit: 10 NIFTY points after bid/ask and estimated friction.
6. If the 1% OTM spread gives less than 10 points credit, do not move dangerously close just to force credit. Skip the week unless Manish approves a documented exception.
7. Do not widen beyond 100 points without a separate backtest and approval.
8. Do not sell naked puts.

## 18. Position Sizing

Normal post-ramp target: up to 5 spreads, subject to live margin and collateral checks.

Formula:

1. pledged_collateral = visible cash-component collateral in Zerodha.
2. required_buffer = max(Rs 10,000, 5% of pledged_collateral).
3. usable_for_new_trade = pledged_collateral - existing_blocked_margin - required_buffer.
4. candidate_spreads = min(5, floor(usable_for_new_trade / live_final_margin_per_spread)).
5. candidate_spreads must also pass Zerodha's live required-margin check.

For Rs 2,20,000 T-bills with 10% haircut:

| Item | Amount |
|---|---:|
| Pledged collateral expected | Rs 1,98,000 |
| Buffer | Rs 10,000 |
| Available after buffer | Rs 1,88,000 |
| Backtest margin assumption per spread | Rs 37,200 |
| Formula result | 5 spreads |

But Zerodha shows two numbers in a basket:

1. Required margin: funds needed to place the basket initially.
2. Final margin: funds blocked after the basket executes.

Hard rule:
- The trade is allowed only if both Zerodha's required margin and final margin can be handled by the account.

Execution sizing workflow:

1. Create the full candidate basket in Zerodha.
2. Check required margin.
3. Check final margin.
4. If both are acceptable and free buffer remains, execute.
5. If required margin is too high, reduce spread count and retry.
6. If a multi-lot basket is rejected due to required margin, enter in smaller baskets only if Zerodha permits and the final total margin remains within limits.
7. Stop adding spreads as soon as the next order would break the buffer.

Recommended live ramp:

| Stage | Max spreads | When |
|---|---:|---|
| Dry run | 0 | First signal week after T-bills are pledged; calculate and screenshot basket only |
| Live trade 1-2 | 2 | Validate fills, pledge behavior, margin behavior, and logs |
| Live trade 3-4 | 3 | Scale only if first two live trades followed process cleanly |
| Normal mode | up to 5 | Only after execution process is stable and Manish approves full operation |

Backtest results shown later assume normal mode of 5 spreads when active. The ramp is an execution-control layer, not part of the historical model.

## 19. Zerodha Order Placement Rules

Use Kite Basket whenever possible.

Preferred basket:

1. Buy lower-strike protective put.
2. Sell higher-strike short put.
3. Same expiry.
4. Same quantity.
5. Product: NRML.
6. Order type: limit.

Execution rules:

1. Never place the short put first as a naked position unless the protective put is already filled.
2. Preferred method is one basket with both legs.
3. If legging is unavoidable:
   - buy the protective put first,
   - then sell the short put immediately,
   - abort if the short leg does not fill within the defined price limit.
4. Do not use market orders.
5. Do not chase the spread if net credit falls below 10 points.
6. Do not trade if bid/ask is too wide or depth is weak.
7. Record the order ID of both legs.
8. Confirm final position is a spread with equal long and short quantities.
9. Confirm margin blocked after execution.

Partial-fill rule:

1. If only the long protective put fills, either complete the short leg within limit or close the long put.
2. If the short leg fills but the long leg does not, immediately buy protection or close the short leg.
3. No naked short put exposure may remain open intentionally.

## 20. Monitoring And Exit Rules

The spread has capped max loss, so the base method is not to panic-exit every drawdown. However, margin and expiry discipline are mandatory.

Daily checks while a spread is open:

1. NIFTY close.
2. Distance from short strike.
3. Spread mark-to-market.
4. Available margin.
5. Pledged collateral value and haircut.
6. Any margin shortfall alert.
7. Any exchange or broker circular affecting expiry, margins, or contracts.

Profit exit:

1. If the spread can be bought back at 30% or less of the original credit and more than 2 trading days remain to expiry, closing is allowed.
2. If fewer than 2 trading days remain and the spread is safely OTM, holding to expiry is allowed.
3. Do not re-enter the same week after closing early unless separately approved.

Risk exit:

1. If NIFTY closes below the short strike, mark the position RED.
2. If spread MTM loss exceeds 60% of maximum possible loss, mark the position RED.
3. RED status requires review before the next trading session.
4. Do not average down.
5. Do not roll to a larger risk position.
6. Do not double quantity after a loss.
7. If margin shortfall occurs, reduce or close immediately.

Expiry-day rule:

1. If the spread is far OTM and margin is fine, expiry can be allowed because NIFTY options are cash-settled.
2. If NIFTY is near the short strike or inside the spread, square off before 3:10 PM IST to control execution uncertainty.
3. Confirm no residual position remains after expiry.

## 21. Stop-Loss And Drawdown Controls

These are portfolio-level controls, not broker stop-loss orders.

| Control | Rule |
|---|---|
| Weekly max loss expectation | Before entry, record max possible loss. If max loss for planned size is above Rs 30,000, reduce size. |
| Monthly option-overlay stop | If option overlay loses Rs 30,000 or more in a calendar month, stop new option trades for the rest of the month. |
| Drawdown review | If option overlay drawdown from peak exceeds Rs 45,000, stop and review the model. |
| Consecutive bad weeks | If there are 2 losing option weeks in a row, next qualifying week size is capped at 2 spreads. |
| Margin stress | If free collateral after margin falls below Rs 10,000, reduce position or skip new trades. |
| Data failure | If signal data is incomplete, stale, or inconsistent, skip. |
| T-bill maturity stress | If an upcoming maturity can reduce collateral before option expiry, skip or reduce. |

## 22. Backtest Summary For Chosen Option Rule

Chosen tested rule:

1. NIFTY weekly 1% OTM 100-point bull put spread.
2. 5 spreads when active.
3. Treasury collateral: Rs 2,20,000.
4. T-bill haircut: 10%.
5. Usable collateral: Rs 1,98,000.
6. Margin assumption: Rs 37,200 per spread.
7. Entry filter:
   - NIFTY close > 100-DMA
   - 50-DMA > 100-DMA
   - 50-DMA 5-session slope >= +0.20%
   - ATR calm filter passes

Backtest result:

| Metric | Result |
|---|---:|
| Total weeks tested | 373 |
| Active trades | 133 |
| Skipped weeks | 240 |
| Total modeled P&L | Rs 3,50,118 |
| Average monthly P&L | Rs 4,096 |
| Annualized return on treasury sleeve | 22.3% |
| Weekly Sharpe | 1.26 |
| Weekly Sortino | 0.91 |
| Max drawdown | -Rs 40,617 |
| Worst week | -Rs 28,236 |
| Weeks <= -Rs 20,000 | 9 |
| Full-loss rate | 5.3% |

Backtest limitation:
- The backtest used a modeled option premium framework from NIFTY daily data, not a full historical option-chain replay.
- It included an option-pricing model and friction assumption, but live bid/ask, liquidity, margin, and slippage can differ.
- Therefore live size must follow Zerodha margin and execution checks, not only the backtest.

## 23. Why Equity Collateral Is Not Used In This Plan

The 78% A27 equity sleeve can technically be pledged if the securities are approved. However, this plan does not rely on equity collateral.

Reasons:

1. Equity collateral is generally non-cash collateral.
2. F&O margin requires at least 50% cash or cash-equivalent collateral.
3. T-bills are cash-component collateral and can cover the margin requirement more cleanly.
4. Using long equity collateral to support short option risk increases operational stress during market falls.
5. The A27 equity sleeve is the core portfolio, not the margin engine.

Rule:
- Use pledged 182D/364D T-bills for option margin.
- Keep A27 equity unpledged unless Manish approves a separate collateral policy.

## 24. Event And Blackout Rules

No new option spread if any of the following apply:

1. NIFTY signal fails.
2. Zerodha margin check fails.
3. Pledged collateral is not visible.
4. T-bill haircut changed and size was not recalculated.
5. There is a known settlement issue, pledge issue, or exchange circular affecting the contract.
6. The weekly expiry has fewer than 3 calendar days remaining at intended entry.
7. Budget day, election result day, major RBI policy day, or other major binary event falls before expiry and Manish has not approved trading that week.
8. India VIX or realized volatility is visibly stressed and ATR filter data is questionable.

Equity sleeve blackout:

1. Avoid fresh stock orders 48 hours before and after that company's earnings result unless specifically approved.
2. Do not buy into unclear corporate action adjustments.
3. Do not use F&O ban stocks for single-stock option trades. The plan avoids stock options entirely.

## 25. Weekly Operating Checklist

Tuesday after close:

1. Download/update NIFTY OHLC data.
2. Calculate 50-DMA.
3. Calculate 100-DMA.
4. Calculate 50-DMA 5-session slope.
5. Calculate ATR(14)%.
6. Calculate ATR percentile over 252 sessions.
7. Mark PASS or SKIP.
8. If PASS, identify preliminary short strike and long strike.
9. Save signal report.

Wednesday before entry:

1. Confirm NIFTY weekly expiry date.
2. Confirm NIFTY lot size in Kite.
3. Confirm T-bill collateral visible.
4. Confirm haircut and collateral amount.
5. Open Zerodha basket.
6. Enter both legs.
7. Check required margin.
8. Check final margin.
9. Check max loss and max profit.
10. Check net credit >= 10 points.
11. Confirm free buffer remains >= Rs 10,000.
12. Execute only if all checks pass.

During the week:

1. Record EOD spread MTM.
2. Record NIFTY close and distance from short strike.
3. Record available margin.
4. Watch for margin shortfall.

Expiry day:

1. Check if spread is safely OTM.
2. If near or ITM, close before 3:10 PM.
3. Confirm final P&L.
4. Confirm no residual position.
5. Update trade log.

## 26. Required Logs

Create and maintain these logs.

### `equity_orders.csv`

Required fields:

1. date
2. ticker
3. tranche
4. target_rupees
5. trigger_price
6. live_price
7. limit_price
8. quantity
9. filled_quantity
10. average_fill
11. order_value
12. brokerage_and_taxes
13. unspent_cash
14. order_id
15. settlement_status
16. notes

### `tbill_ladder.csv`

Required fields:

1. bid_date
2. auction_date
3. tenor
4. bid_amount
5. allotted_amount
6. symbol
7. ISIN
8. maturity_date
9. haircut
10. collateral_value
11. pledge_status
12. pledge_date
13. rollover_alert_date
14. notes

### `pledge_log.csv`

Required fields:

1. date
2. ISIN
3. symbol
4. pledged_quantity
5. market_value
6. haircut
7. collateral_received
8. pledge_charge
9. CDSL_authorized_time
10. collateral_credit_time
11. status

### `option_signal_log.csv`

Required fields:

1. signal_date
2. NIFTY_close
3. DMA_50
4. DMA_100
5. DMA_50_slope_5d
6. ATR_14_pct
7. ATR_percentile_252
8. filter_price_above_100dma
9. filter_50dma_above_100dma
10. filter_slope
11. filter_atr
12. final_signal
13. notes

### `option_trade_log.csv`

Required fields:

1. entry_date
2. expiry_date
3. short_put_strike
4. long_put_strike
5. spread_width
6. lots
7. lot_size
8. net_credit_points
9. net_credit_rupees
10. max_profit
11. max_loss
12. required_margin
13. final_margin
14. collateral_before
15. collateral_after
16. exit_date
17. exit_debit_points
18. realized_pnl
19. reason_for_exit
20. screenshots_saved
21. notes

## 27. Governance And Approval

Before first live option trade:

1. Send Manish the signal sheet.
2. Send Zerodha basket screenshot showing:
   - legs,
   - expiry,
   - strikes,
   - quantity,
   - required margin,
   - final margin,
   - expected credit.
3. Send max profit and max loss.
4. Confirm spread count for that week.
5. Execute only after approval during the initial live ramp.

After normal mode is approved:

1. Weekly PASS/SKIP report is still required.
2. Any rule breach needs approval.
3. Any model change needs a separate note and backtest.
4. Any move from 100-point width to wider spreads needs new approval.
5. Any use of equity collateral needs new approval.

## 28. What To Do If Something Fails

| Failure | Action |
|---|---|
| T-bill not allotted | Keep cash in treasury ledger, rebid next week, do not use expected collateral |
| T-bill pledge rejected | Do not open options; check approved list and broker limit |
| Haircut worse than 10% | Recalculate collateral and reduce spreads |
| Collateral not visible | Skip options |
| Zerodha basket required margin too high | Reduce spread count or stage smaller baskets |
| Final margin too high | Reduce spread count |
| Net credit below 10 points | Skip |
| Partial fill creates naked risk | Complete hedge immediately or close exposed leg |
| Margin shortfall after entry | Add cash or reduce/close position immediately |
| NIFTY opens sharply lower before entry | Recheck filters and skip if regime is broken |
| Data issue | Skip |
| Equity tranche cannot buy one share | Carry cash forward; no fractional buying |

## 29. First Live Cycle Checklist

Use this exact first-cycle sequence.

1. Fund account with Rs 10,00,000.
2. Allocate Rs 7,80,000 to A27 equity ledger and Rs 2,20,000 to treasury ledger.
3. Start A27 T1 order staging for names marked READY.
4. On 2026-06-29, buy Rs 1,10,000 face of `182D241226` at the Rs 97.42 paper limit.
5. On 2026-06-29, buy Rs 1,10,000 face of `364D240627` at the Rs 94.74 paper limit.
6. Settle both trades T+1 on 2026-06-30.
7. Paper-pledge both settled T-bills on 2026-07-01.
8. Confirm collateral after the 10% haircut; as of 2026-07-13 the model shows Rs 1,90,613.70.
9. Run one dry-run option signal and Zerodha basket screenshot with no order.
10. If the next weekly signal passes, enter live ramp stage:
    - first live trade maximum 2 spreads,
    - only through basket,
    - only with minimum 10-point credit,
    - only if free buffer remains at least Rs 10,000.
11. Review fills and logs.
12. Continue ramp only if execution was clean.

## 30. Final Operating Rules

1. Equity sleeve remains 78% of NAV target.
2. Treasury sleeve remains 22% of NAV target.
3. Treasury is held in 182D and 364D T-bills only.
4. T-bills are pledged for option margin after settlement; future primary-auction rollovers are pledged after allotment.
5. Equity sleeve is not the planned collateral source.
6. No individual stock option selling.
7. No naked NIFTY option selling.
8. Only NIFTY 100-point bull put spreads.
9. Only trade when all filters pass.
10. Max normal-mode size is 5 spreads for the Rs 10 lakh account, subject to live margin.
11. Keep at least Rs 10,000 free collateral buffer.
12. Skip when unsure. Missing a week is acceptable; forcing a trade is not.

## 31. Reference Links

1. Zerodha physical settlement policy: https://support.zerodha.com/category/trading-and-markets/trading-faqs/f-otrading/articles/policy-on-physical-settlement
2. Zerodha pledge eligibility for T-bills: https://support.zerodha.com/category/console/portfolio/pledging/articles/list-of-stocks-pledge-zerodha
3. Zerodha approved securities and haircut page: https://zerodha.com/approved-securities/
4. Zerodha approved securities JSON used for haircut check: https://public.zrd.sh/crux/approved-securities.json
5. Zerodha G-sec buying process: https://support.zerodha.com/category/trading-and-markets/general-kite/govt-securities/articles/buy-gsecs
6. Zerodha G-sec/T-bill bid window: https://support.zerodha.com/category/trading-and-markets/general-kite/govt-securities/articles/gsecs-cutoff-time
7. Zerodha G-sec/T-bill allotment timeline: https://support.zerodha.com/category/trading-and-markets/general-kite/govt-securities/articles/gsec-allotment-time
8. Zerodha basket required vs final margin: https://support.zerodha.com/category/trading-and-markets/charts-and-orders/basket-order/articles/final-margin-calculated-in-options-basket-orders
9. Zerodha SPAN and exposure margin: https://support.zerodha.com/category/trading-and-markets/general-kite/funds/articles/what-is-span-and-exposure-margin
10. Zerodha F&O expiry day bulletin: https://zerodha.com/marketintel/bulletin/417370/revision-in-expiry-day-of-index-and-stock-derivatives-contracts
11. NSE expiry circular: https://nsearchives.nseindia.com/content/circulars/FAOP68747.pdf
12. NSE NIFTY lot-size circular: https://nsearchives.nseindia.com/content/circulars/FAOP70616.pdf
13. RBI T-bill auction press release dated 2026-07-03: https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=63086
14. Zerodha equity settlement explainer: https://zerodha.com/varsity/chapter/clearing-and-settlement-process/
