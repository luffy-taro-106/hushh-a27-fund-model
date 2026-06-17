# Hushh Docs — quick index (for fast lookup, avoid re-reading everything)

## HushhFundA PM Operating Procedures v0.2 DRAFT.pdf
Internal trading-desk rulebook for the India A27 sleeve. Key sections:
- §1-2: Mandate + sleeve allocation (78% equity / 22% Sovereign Sleeve, GoI debt)
- §3: Universe (Core 27 + Watchlist 28-69), modification controls
- §4: Q×G sizing formula, multipliers, FY33 PAT anchor
- §5: ENTRY RULES — Entry Range (FY33 fair value discounted at 13% p.a., ±15% band).
  **Three-tranche rule (§5.2)**: Tranche 1 = 40% of target weight @ upper Entry Range or below;
  Tranche 2 = 35% @ midpoint or below; Tranche 3 = 25% @ lower boundary or below.
  No-Chase Ceiling = upper boundary ×1.10 — halt & notify FM if breached.
  VWAP over ≥2 sessions, max 8% ADV participation.
  §5.3: initial build phased 30%/40%/30% over ~1 quarter (30 trading days each).
- §6: Five exit triggers (A-Valuation, B-Thesis break, C-Quality downgrade, D-Universe retirement, E-Sleeve rebalance)
- §7: Sovereign Sleeve (22% NAV, GoI short-duration debt) — liquidity + dry powder for tranches
- §8: Options overlay (covered calls phase 1, cash-secured puts phase 2)
- §10: Standing instructions for trading desk — VWAP, no-chase, blackout windows (48h around results, F&O ban, first/last session minutes), T+1 settlement checks
- Appendix A: 5-step entry-price methodology (FVFY33 → discount 13% → ±15% range → No-Chase Ceiling). Specific ₹ prices intentionally blank pending SEBI registration — must be computed live.

## HushhFundA Strategy Brief v0.1 NDA.pdf
LP-facing strategy brief (under NDA, pre-SEBI-registration). Describes India A27 sleeve as concentrated long-equity strategy in India's 27 most profitable listed cos, selected on absolute FCF, franchise quality, GDP capture. High-level framework only — no execution mechanics.

## HushhFundA IC Memo Vehicle Structure v1_1.pdf
IC memo on which legal vehicle (SEBI/IFSCA/FSRA/DFSA, across India/US/UAE) to house Fund A in. Same A27 strategy, 5 possible regulatory wrappers — choice is operational/tax-driven, not strategy-driven. For FM + counsel only.

## India FCF Alpha Bets Volume I.pdf
Editorial/thesis piece: "10.6% base CAGR for India's 27 most profitable listed cos vs ~11.5% nominal GDP growth, three names explain the gap" (the 3 weak names later swapped — ONGC/Coal India/Vedanta type). Framing piece for the IC.

## India FCF Alpha Bets Research Report.pdf / Research Report 2.pdf
Volume I research report (Apr 30 2026): defines Core 27 + Watchlist 69 universe, GDP-capture lens, Q grades (Ace/King/Queen/Jack). Key stats: Core 27 FY25 net profit ₹8.56L cr (2.59% of GDP), implied FY33 Base PAT ₹19.2L cr, 8/27 names are "Aces". Contains the full 27-name table with PAT, mcap, sub-sector, Q grade (SBI #1, BoB #18, Union Bank #20, Canara #22, PNB #24 — all PSU banks in Core 27).

## India FCF Alpha Bets Research 2.pdf
React/recharts source code for the interactive Research Report 2 visualization (data module behind the report) — the raw COMPANIES array (rank, name, sub-sector, PAT, mcap, Q grade) for all 27 names. Useful for pulling exact PAT/mcap/Q-grade numbers programmatically.

## The Compounder Vol I No 03 Inversion.pdf
Internal red-team / pre-IC walkthrough (Spring 2026) — stress-tests the thesis via inversion (what would have to be true for it to fail). Pre-IC critical review document.

## India FCF Alpha Bets v3.xlsx / v3.pptx
Forecast model workbook + companion deck. Contains FY25 actuals baseline + FY26-33 forecasts, sector multiples, CAGR by name (Forecast Model sheet, "CAGR Base" column = col index 18).

## Fund A LP 25M Allocation Model.xlsx
LP-level allocation model — how a $25M (or ₹ equivalent) LP commitment maps to sleeve weights / position sizes.

## Fund A Return Projection Addendum.xlsx
Supplementary return projections for the fund (likely scenario/sensitivity table on top of the main forecast model).

## /outputs/india_a27_paper_model/
- India_A27_100pct_Equity_Model_v0.2.xlsx — current working portfolio model (78/22 split applied per Manish's update)
- India_A27_Paper_Model_v0.1.xlsx — earlier version
- hushh_valuation.xlsx — valuation workings
