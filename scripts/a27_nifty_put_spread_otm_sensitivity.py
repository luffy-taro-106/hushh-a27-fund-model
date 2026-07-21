from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from a27_nifty_put_spread_backtest import (
    BacktestConfig,
    fmt_inr,
    fmt_pct,
    load_nifty_history,
    max_drawdown,
    run_strategy,
)
from a27_nifty_put_spread_risk_controls import strong_trend_mask


OUTPUT_DIR = Path("outputs/a27_nifty_put_spread_backtest/otm_sensitivity")


def summarize(trades: pd.DataFrame, cfg: BacktestConfig, label: str, otm_pct: float) -> dict:
    pnl = trades["pnl_rupees"]
    curve = pnl.cumsum()
    expiry_dates = pd.to_datetime(trades["expiry_date"])
    years = max(
        (expiry_dates.max() - pd.to_datetime(trades["entry_date"]).min()).days / 365.25,
        1 / 365.25,
    )
    monthly = trades.assign(expiry_date=expiry_dates).set_index("expiry_date")["pnl_rupees"].resample("ME").sum()
    active = trades[trades["active_spreads"] > 0]
    total = float(pnl.sum())
    dd = max_drawdown(curve)
    return {
        "strategy": label,
        "otm_pct": otm_pct,
        "active_trades": int((trades["active_spreads"] > 0).sum()),
        "skipped_weeks": int((trades["active_spreads"] == 0).sum()),
        "avg_credit_per_spread": float(active["net_credit_rupees"].mean()) if not active.empty else 0.0,
        "median_credit_per_spread": float(active["net_credit_rupees"].median()) if not active.empty else 0.0,
        "zero_credit_rate": float((active["net_credit_rupees"] <= 1.0).mean()) if not active.empty else 0.0,
        "total_pnl": total,
        "avg_monthly_pnl": total / (years * 12.0),
        "annualized_on_treasury": total / cfg.initial_treasury / years,
        "max_drawdown": dd,
        "worst_week": float(pnl.min()),
        "worst_month": float(monthly.min()) if len(monthly) else 0.0,
        "positive_month_rate": float((monthly > 0).mean()) if len(monthly) else 0.0,
        "full_loss_rate": float(active["full_loss"].mean()) if not active.empty else 0.0,
    }


def write_report(summary: pd.DataFrame, cfg: BacktestConfig) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    rows = []
    for _, row in summary.sort_values("otm_pct").iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    f"{row['otm_pct'] * 100:.1f}%",
                    fmt_inr(row["avg_credit_per_spread"]),
                    fmt_inr(row["avg_monthly_pnl"]),
                    fmt_inr(row["total_pnl"]),
                    fmt_inr(row["max_drawdown"]),
                    fmt_inr(row["worst_week"]),
                    fmt_pct(row["full_loss_rate"]),
                    fmt_pct(row["zero_credit_rate"]),
                ]
            )
            + " |"
        )

    report = f"""# NIFTY Put Spread OTM Sensitivity

## Setup

- Entry filter fixed: NIFTY close above 100-DMA and 50-DMA above 100-DMA.
- Size fixed: 5 spreads.
- Spread width: 100 NIFTY points.
- Exit: hold to expiry.
- Treasury: {fmt_inr(cfg.initial_treasury)}
- Haircut: {fmt_pct(cfg.treasury_haircut)}
- Usable collateral: {fmt_inr(usable)}

## Results

| Short strike distance | Avg credit / spread | Avg monthly P&L | Total P&L | Max drawdown | Worst week | Full-loss rate | Near-zero credit |
|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Read

Moving the short strike very far OTM reduces assignment-style tail hits, but it also destroys premium. In this model, the income engine starts collapsing beyond about 2% OTM. At 4%-8% OTM, most weeks do not pay enough credit for the risk and execution cost.
"""
    (OUTPUT_DIR / "otm_sensitivity_report.md").write_text(report)


def main() -> None:
    cfg = BacktestConfig()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_nifty_history(cfg)
    summaries = []

    for otm_pct in [0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08]:
        trades, _ = run_strategy(df, cfg, otm_pct)
        mask = strong_trend_mask(trades)
        trades = trades.copy()
        trades["active_spreads"] = np.where(mask, 5, 0)
        trades["pnl_rupees"] = trades["pnl_rupees_1_spread"] * trades["active_spreads"]
        label = f"{int(otm_pct * 10000):04d}bp_otm_5_spreads_strong_trend"
        trades.to_csv(OUTPUT_DIR / f"{label}.csv", index=False)
        summaries.append(summarize(trades, cfg, label, otm_pct))

    summary = pd.DataFrame(summaries)
    summary.to_csv(OUTPUT_DIR / "otm_sensitivity_summary.csv", index=False)
    pd.Series(asdict(cfg)).to_json(OUTPUT_DIR / "otm_sensitivity_metadata.json", indent=2)
    write_report(summary, cfg)
    print(
        summary.sort_values("otm_pct")[
            [
                "otm_pct",
                "active_trades",
                "avg_credit_per_spread",
                "avg_monthly_pnl",
                "total_pnl",
                "max_drawdown",
                "worst_week",
                "full_loss_rate",
                "zero_credit_rate",
            ]
        ].to_string(index=False)
    )
    print(f"\nWrote outputs to {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
