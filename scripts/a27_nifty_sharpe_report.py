from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path("outputs/a27_nifty_put_spread_backtest")
OUTPUT_PATH = ROOT / "sharpe_report.csv"
REPORT_PATH = ROOT / "sharpe_report.md"
INITIAL_TREASURY = 220_000.0


GROUP_DIRS = {
    "alpha_signal": ROOT / "alpha_signal",
    "indicator_filters": ROOT / "indicator_filters",
    "active_risk_controls": ROOT / "active_risk_controls",
    "risk_controls": ROOT / "risk_controls",
    "filtered": ROOT / "filtered",
}


EXCLUDE_NAMES = {
    "weekly_alpha_scores",
    "alpha_signal_summary",
    "feature_diagnostics",
    "score_buckets",
    "latest_walk_forward_coefficients",
    "indicator_filter_summary",
    "grid_search_summary",
    "active_risk_control_summary",
    "risk_control_summary",
    "filtered_summary",
}


def max_drawdown(series: pd.Series) -> float:
    if series.empty:
        return 0.0
    cumulative = series.cumsum()
    return float((cumulative - cumulative.cummax()).min())


def annualized_sharpe(returns: pd.Series, periods_per_year: float) -> float:
    returns = returns.replace([np.inf, -np.inf], np.nan).dropna()
    if len(returns) < 3:
        return np.nan
    std = returns.std(ddof=1)
    if std == 0 or not np.isfinite(std):
        return np.nan
    return float(returns.mean() / std * np.sqrt(periods_per_year))


def annualized_sortino(returns: pd.Series, periods_per_year: float) -> float:
    returns = returns.replace([np.inf, -np.inf], np.nan).dropna()
    downside = returns[returns < 0]
    if len(returns) < 3 or len(downside) < 2:
        return np.nan
    downside_std = downside.std(ddof=1)
    if downside_std == 0 or not np.isfinite(downside_std):
        return np.nan
    return float(returns.mean() / downside_std * np.sqrt(periods_per_year))


def pnl_series(df: pd.DataFrame) -> pd.Series:
    if "pnl_rupees" in df.columns:
        return pd.to_numeric(df["pnl_rupees"], errors="coerce").fillna(0.0)
    if "pnl_rupees_1_spread" in df.columns and "active_spreads" in df.columns:
        pnl_one = pd.to_numeric(df["pnl_rupees_1_spread"], errors="coerce").fillna(0.0)
        spreads = pd.to_numeric(df["active_spreads"], errors="coerce").fillna(0.0)
        return pnl_one * spreads
    if "pnl_rupees_1_spread" in df.columns:
        return pd.to_numeric(df["pnl_rupees_1_spread"], errors="coerce").fillna(0.0)
    raise ValueError("No P&L column found")


def summarize_file(group: str, path: Path) -> dict | None:
    if path.stem in EXCLUDE_NAMES:
        return None
    try:
        df = pd.read_csv(path)
    except Exception:
        return None
    if "expiry_date" not in df.columns:
        return None
    try:
        pnl = pnl_series(df)
    except ValueError:
        return None

    expiry = pd.to_datetime(df["expiry_date"], errors="coerce")
    valid = expiry.notna()
    if valid.sum() < 5:
        return None
    pnl = pnl.loc[valid].reset_index(drop=True)
    expiry = expiry.loc[valid].reset_index(drop=True)
    returns = pnl / INITIAL_TREASURY
    monthly_pnl = pd.DataFrame({"expiry_date": expiry, "pnl": pnl}).set_index("expiry_date")["pnl"].resample("ME").sum()
    monthly_returns = monthly_pnl / INITIAL_TREASURY
    active_trades = int((pnl != 0).sum()) if "active_spreads" not in df.columns else int((pd.to_numeric(df.loc[valid, "active_spreads"], errors="coerce").fillna(0) > 0).sum())
    total = float(pnl.sum())
    years = max((expiry.max() - expiry.min()).days / 365.25, 1 / 365.25)
    return {
        "group": group,
        "strategy": path.stem,
        "weeks": int(len(pnl)),
        "active_trades": active_trades,
        "total_pnl": total,
        "avg_monthly_pnl": total / (years * 12.0),
        "annualized_return_on_treasury": total / INITIAL_TREASURY / years,
        "weekly_sharpe": annualized_sharpe(returns, 52.0),
        "weekly_sortino": annualized_sortino(returns, 52.0),
        "monthly_sharpe": annualized_sharpe(monthly_returns, 12.0),
        "max_drawdown": max_drawdown(pnl),
        "worst_week": float(pnl.min()),
        "worst_month": float(monthly_pnl.min()) if len(monthly_pnl) else 0.0,
        "loss_weeks_over_20k": int((pnl <= -20_000).sum()),
    }


def fmt_inr(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}Rs {abs(float(value)):,.0f}"


def fmt_num(value: float) -> str:
    if pd.isna(value):
        return ""
    return f"{float(value):.2f}"


def write_markdown(report: pd.DataFrame) -> None:
    preferred = [
        "strong_trend_baseline",
        "known_best_ma50_slope",
        "known_best_ma50_slope_atr_calm",
        "wf_combined_top_50pct",
        "wf_low_risk_bottom_50pct",
        "ma50_slope_gt_0_2pct",
        "ma50_slope_gt_0_2pct_atr_calm",
        "hold_to_expiry_5",
        "extra_put_150_profit50_stop4x",
        "base2_high3_if_5pct_above100dma",
        "fixed_3_spreads",
        "fixed_5_spreads",
    ]
    focus = report[report["strategy"].isin(preferred)].copy()
    focus = focus.sort_values("weekly_sharpe", ascending=False)
    top = report.sort_values("weekly_sharpe", ascending=False).head(20)

    def table(df: pd.DataFrame) -> str:
        lines = [
            "| Group | Strategy | Sharpe | Sortino | Avg monthly | Max DD | Worst week | Bad weeks <= -20k |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
        for _, row in df.iterrows():
            lines.append(
                "| "
                + " | ".join(
                    [
                        str(row["group"]),
                        str(row["strategy"]),
                        fmt_num(row["weekly_sharpe"]),
                        fmt_num(row["weekly_sortino"]),
                        fmt_inr(row["avg_monthly_pnl"]),
                        fmt_inr(row["max_drawdown"]),
                        fmt_inr(row["worst_week"]),
                        str(int(row["loss_weeks_over_20k"])),
                    ]
                )
                + " |"
            )
        return "\n".join(lines)

    text = f"""# NIFTY Put Spread Sharpe Report

Sharpe is calculated from weekly option-overlay returns on the Rs 2.2 lakh treasury sleeve. Skipped weeks are included as zero-P&L weeks. The table also includes annualized weekly Sortino for downside-volatility context.

## Key Strategies

{table(focus)}

## Top 20 By Weekly Sharpe

{table(top)}
"""
    REPORT_PATH.write_text(text)


def main() -> None:
    rows = []
    for group, directory in GROUP_DIRS.items():
        if not directory.exists():
            continue
        for path in sorted(directory.glob("*.csv")):
            row = summarize_file(group, path)
            if row is not None:
                rows.append(row)
    report = pd.DataFrame(rows)
    if report.empty:
        raise RuntimeError("No strategy CSVs found")
    report = report.sort_values(["weekly_sharpe", "avg_monthly_pnl"], ascending=[False, False])
    report.to_csv(OUTPUT_PATH, index=False)
    write_markdown(report)
    print(report[["group", "strategy", "weekly_sharpe", "weekly_sortino", "avg_monthly_pnl", "max_drawdown", "worst_week"]].head(40).to_string(index=False))
    print(f"\nWrote {OUTPUT_PATH.resolve()}")
    print(f"Wrote {REPORT_PATH.resolve()}")


if __name__ == "__main__":
    main()
