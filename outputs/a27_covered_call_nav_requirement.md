# India A27 — Portfolio (NAV) Required to Sell Covered Calls, By Name

Prepared for: Manish
Date: 15 July 2026
Broker assumed: Zerodha
Scope: Personal account. Covered calls on individual A27 stocks, funded from the 78% equity sleeve + 22% T-bill reserve.

This report answers one question: **for each A27 name, how large does the portfolio (NAV) have to be before we can sell one covered call on it?** All numbers are computed, and every market assumption was fact-checked against Zerodha's live policy pages before the math (Section 2). This is a feasibility model, not a return guarantee; the live Zerodha basket margin wins over any figure here.

---

## 1. What actually drives the number

A covered call needs you to **own one full exchange lot of the stock**, because Indian single-stock options are **physically settled** — if the call is in-the-money at expiry, you must deliver the shares. Options trade only in whole lots, so the binding constraint is:

> Your holding in a name must be worth at least **one lot** before you can write one covered call on it.

Because each A27 name is a fixed % of NAV, this converts directly into a minimum NAV per name:

```
NAV required (1 covered call on name i) = lot notional_i / weight_i
lot notional_i = F&O lot size_i × share price_i
weight_i       = name i's target weight as a % of NAV
```

The stock margin question ("do we need extra margin to sell the call?") turns out **not** to be the binding constraint — see Section 3.

---

## 2. Fact-checked assumptions (Zerodha, verified 15 Jul 2026)

| # | Assumption | Verified position | Impact on model |
|---|---|---|---|
| A | **No covered-call margin benefit** | Zerodha/exchanges do **not** net a short call against underlying stock you hold. "Spread benefit is only passed for futures and not for options." | Holding shares does **not** reduce the call's margin. It only lets you deliver on assignment. So a "half-covered" call is a naked short call for margin + carries delivery risk — rejected. |
| B | **Normal short-option margin** | SPAN + Exposure. Exposure = **3.5% of contract value** (or 1.5 SD, higher wins); SPAN ~10–15%. Total ≈ **15–20% of contract value**, reduced by premium received. Model uses **17.5%**. | Small vs the lot cost; fundable from pledged shares + T-bill cash. |
| C | **Expiry-week delivery margin (if ITM)** | Ramps E-4: 10%, E-3: 25%, E-2: 45% of (VaR+ELM); E-1: 25% of contract value; **expiry day: 50% of contract value**. | Worst-case cash spike, still covered by the reserve (Section 3). |
| D | **50:50 cash rule** | ≥50% of overnight F&O margin must be cash / cash-equivalent. **T-bills (182/364-day) are cash-equivalent** and already pledged in this book. Shortfall funded by shares → 12.775% p.a. penalty. | The existing 22% T-bill sleeve supplies the cash half of the call margin. |
| E | **Physical settlement** | Covered call ITM at expiry → your full lot is auto-delivered at the strike. | Full lot must be held; this is why the lot, not the margin, is binding. |
| F | **Lot sizes & prices** | Taken from the **actual NSE F&O bhavcopy dated 2026-07-13** (`NewBrdLotQty`, `UndrlygPric`) — the same dataset the paper model is built on, so lot notional and portfolio weights are internally consistent. | Real, current data — not the ₹15–20 lakh generic band in the old fund doc. |

Sources: Zerodha covered-call margin policy, physical-settlement policy, SPAN/Exposure docs, pledging/50:50 docs (see Section 8).

---

## 3. How a covered call is actually funded on Zerodha (worked example: HDFC Bank)

One HDFC covered call, at the 2026-07-13 lot (650 shares @ ₹817.95):

| Step | Amount | Where it comes from |
|---|---:|---|
| 1. Own 1 lot of shares (deliverable) | ₹5,31,668 | Equity sleeve |
| 2. Pledge those shares → collateral (non-cash) | ~₹4.5 lakh after haircut | The same shares |
| 3. Short-call NRML margin (~17.5% of ₹5.32L, less premium) | ~₹0.93 lakh | Pledged shares cover the non-cash half |
| 4. Cash half of that margin (50:50 rule) | ~₹0.47 lakh | T-bill reserve (cash-equivalent) |
| 5. Expiry-week spike **if ITM** (50% of CV) | up to ~₹2.66 lakh, cash half ~₹1.33 lakh | Reserve; or just deliver the shares and close |

**Key point:** the lot of shares does double duty — it is both the deliverable asset **and** the collateral that funds the call margin. The only *new* cash the reserve must add is the cash half of the margin, which is tiny relative to the lot. So the NAV needed per name is set by **Step 1 (the full lot)**, and the reserve check (Section 5) is never binding.

---

## 4. NAV required to sell 1 covered call, by name

Sorted cheapest first. `NAV for 1 lot = lot notional / weight`. Margin columns use the 17.5% normal assumption; "Cash ½" is the reserve's share under the 50:50 rule.

| # | Name | Lot | Price ₹ | Lot notional ₹ | Wt (NAV) | **NAV for 1 covered call** | Normal margin ₹ | Cash ½ ₹ |
|--|--|--:|--:|--:|--:|--:|--:|--:|
| 1 | HDFC Bank | 650 | 818 | 5,31,668 | 10.79% | **₹0.49 cr** | 93,042 | 46,521 |
| 2 | Reliance | 500 | 1,297 | 6,48,450 | 6.90% | **₹0.94 cr** | 1,13,479 | 56,739 |
| 3 | TCS | 225 | 2,182 | 4,90,838 | 4.80% | **₹1.02 cr** | 85,897 | 42,948 |
| 4 | ICICI Bank | 700 | 1,410 | 9,86,650 | 7.78% | **₹1.27 cr** | 1,72,664 | 86,332 |
| 5 | SBI | 750 | 1,037 | 7,77,750 | 5.51% | **₹1.41 cr** | 1,36,106 | 68,053 |
| 6 | Infosys | 400 | 1,103 | 4,41,040 | 2.58% | **₹1.71 cr** | 77,182 | 38,591 |
| 7 | LIC | 1400 | 441 | 6,17,820 | 3.52% | **₹1.76 cr** | 1,08,118 | 54,059 |
| 8 | Bharti Airtel | 475 | 1,902 | 9,03,355 | 4.78% | **₹1.89 cr** | 1,58,087 | 79,044 |
| 9 | PFC | 1300 | 405 | 5,26,630 | 2.45% | **₹2.15 cr** | 92,160 | 46,080 |
| 10 | Kotak | 2000 | 385 | 7,69,300 | 3.45% | **₹2.23 cr** | 1,34,628 | 67,314 |
| 11 | L&T | 175 | 3,928 | 6,87,488 | 2.89% | **₹2.38 cr** | 1,20,310 | 60,155 |
| 12 | Axis Bank | 625 | 1,319 | 8,24,625 | 3.29% | **₹2.51 cr** | 1,44,309 | 72,155 |
| 13 | ITC | 1725 | 280 | 4,82,396 | 1.84% | **₹2.62 cr** | 84,419 | 42,210 |
| 14 | NTPC | 1500 | 352 | 5,27,625 | 1.93% | **₹2.73 cr** | 92,334 | 46,167 |
| 15 | Bajaj Finance | 750 | 1,023 | 7,66,950 | 2.78% | **₹2.76 cr** | 1,34,216 | 67,108 |
| 16 | HCL Tech | 400 | 1,221 | 4,88,480 | 1.65% | **₹2.96 cr** | 85,484 | 42,742 |
| 17 | Tata Motors PV | 1600 | 342 | 5,47,600 | 1.43% | **₹3.83 cr** | 95,830 | 47,915 |
| 18 | REC | 1575 | 351 | 5,52,904 | 1.26% | **₹4.39 cr** | 96,758 | 48,379 |
| 19 | Power Grid | 1900 | 286 | 5,43,400 | 1.19% | **₹4.57 cr** | 95,095 | 47,548 |
| 20 | Maruti | 50 | 13,695 | 6,84,750 | 1.42% | **₹4.82 cr** | 1,19,831 | 59,916 |
| 21 | Sun Pharma | 350 | 1,922 | 6,72,525 | 1.15% | **₹5.85 cr** | 1,17,692 | 58,846 |
| 22 | HUL | 300 | 2,131 | 6,39,180 | 0.98% | **₹6.52 cr** | 1,11,856 | 55,928 |
| 23 | HAL | 150 | 4,511 | 6,76,695 | 0.94% | **₹7.20 cr** | 1,18,422 | 59,211 |
| 24 | BoB | 2925 | 251 | 7,33,151 | 0.75% | **₹9.78 cr** | 1,28,301 | 64,151 |
| 25 | Union Bank | 4425 | 170 | 7,53,976 | 0.69% | **₹10.93 cr** | 1,31,946 | 65,973 |
| 26 | Canara | 6750 | 129 | 8,72,978 | 0.64% | **₹13.64 cr** | 1,52,771 | 76,386 |
| 27 | PNB | 8000 | 106 | 8,50,720 | 0.62% | **₹13.72 cr** | 1,48,876 | 74,438 |

HDFC sets the floor (largest weight, modest lot). The PSU-bank tail (BoB, Union, Canara, PNB) sets the ceiling — tiny weights against large lots.

---

## 5. Reserve is never the bottleneck

At every NAV where names become writeable, the 22% T-bill reserve dwarfs the cash-margin demand — even in the worst case where every open call goes ITM into expiry week simultaneously:

| NAV | Names writeable | 22% reserve | Cash-margin need (normal) | Cash-margin need (all ITM, expiry) |
|---|---:|---:|---:|---:|
| ₹1 cr | 2 | ₹0.22 cr | ₹0.01 cr | ₹0.03 cr |
| ₹2 cr | 8 | ₹0.44 cr | ₹0.05 cr | ₹0.13 cr |
| ₹3 cr | 16 | ₹0.66 cr | ₹0.09 cr | ₹0.26 cr |
| ₹5 cr | 20 | ₹1.10 cr | ₹0.11 cr | ₹0.32 cr |
| ₹7 cr | 22 | ₹1.54 cr | ₹0.12 cr | ₹0.35 cr |
| ₹13.7 cr | 26–27 | ₹3.02 cr | ₹0.15 cr | ₹0.43 cr |

So the full lot of shares is the only real gate. (This is also why the reserve can keep doing its other jobs — tranche dry powder and, if retained, NIFTY-spread margin — while backing the covered-call book.)

---

## 6. How many names unlock at each portfolio size

| Portfolio (NAV) | Covered-call names writeable | What that buys |
|---|---:|---|
| **₹0.5 cr** | 1 | HDFC only — token program |
| **₹1 cr** | 3 | + Reliance, TCS |
| **₹2 cr** | 8 | The full liquid core: + ICICI, SBI, Infosys, LIC, Bharti |
| **₹3 cr** | 16 | + PFC, Kotak, L&T, Axis, ITC, NTPC, Bajaj, HCL |
| **₹5 cr** | 20 | Most of the book |
| **₹7 cr** | 22 | + Sun Pharma, HUL, HAL |
| **₹13.7 cr** | 27 | Whole book incl. PSU-bank tail |

---

## 7. Bottom line

- **First covered call (HDFC only): ~₹0.5 cr.**
- **Genuine multi-name program on the liquid core (8 names): ~₹2 cr** — this is the clean "lot size stops being a constraint" number.
- **~20 names: ~₹5 cr. Whole 27-name book: ~₹13.7 cr** (PSU-bank tail is the drag).
- Margin is **not** the gate on Zerodha — there is no covered-call margin benefit, but the lot of shares you must hold anyway is pledged to fund the call margin, and the T-bill reserve easily covers the cash half.
- **Half-covered calls are rejected**: Zerodha charges full short-option margin regardless of shares held, and holding less than a full lot creates physical-delivery risk (forced buy-in at market on assignment).

Within Manish's ₹10L → ₹1 cr range, only 1–3 names are writeable, so covered calls remain a token overlay; a meaningful individual-name covered-call book needs **~₹2 cr and up**. Below that, the NIFTY bull put spread overlay remains the more capital-efficient income route.

---

## 8. Sources

- Zerodha — margin benefit for covered call: https://support.zerodha.com/category/trading-and-markets/margins/margin-leverage-and-product-and-order-types/articles/margin-benefit-for-covered-call
- Zerodha — physical settlement policy: https://support.zerodha.com/category/trading-and-markets/trading-faqs/f-otrading/articles/policy-on-physical-settlement
- Zerodha Varsity — physical settlement (delivery, margins, obligations): https://zerodha.com/varsity/chapter/quick-note-on-physical-settlement-2/
- Zerodha — SPAN & exposure margin: https://support.zerodha.com/category/trading-and-markets/general-kite/funds/articles/what-is-span-and-exposure-margin
- Zerodha — additional margin near expiry (physical delivery): https://support.zerodha.com/category/trading-and-markets/margins/margin-leverage-and-product-and-order-types/articles/additional-margin-physical-delivery
- Zerodha — pledging & 50:50 cash-collateral: https://support.zerodha.com/category/console/portfolio/pledging/articles/what-is-pledging
- Lot sizes & prices: NSE F&O bhavcopy dated 2026-07-13 (`NewBrdLotQty`, `UndrlygPric`).
- Weights: A27 execution plan §9 target table (`India_A27_Model_v0.2.xlsx`).

## 9. Caveats

- Lot sizes and prices are a single-day snapshot; SEBI revises lot sizes semi-annually and prices move, so re-run against a fresh bhavcopy before acting.
- The 17.5% normal margin is a modelling assumption; the live Zerodha basket/SPAN margin is authoritative and must be checked per name at trade time.
- This models the *ability to hold one lot*, not position sizing, premium yield, or the §8 institutional governance gate (NAV ≥ ₹100 cr, NISM-certified KMP, trustee-approved derivatives policy) which still applies to the fund vehicle, separately from this personal-account analysis.
