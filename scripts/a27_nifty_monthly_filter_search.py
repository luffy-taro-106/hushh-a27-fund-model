from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from a27_nifty_indicator_filter_backtest import (
    add_indicator_features,
    build_filters,
    merge_entry_features,
)
from a27_nifty_monthly_put_spread_backtest import (
    annualized_monthly_sharpe,
    run_monthly_base_trades,
)
from a27_nifty_put_spread_backtest import (
    BacktestConfig,
    fmt_inr,
    fmt_pct,
    load_nifty_history,
    max_drawdown,
)


OUTPUT_DIR = Path("outputs/a27_nifty_monthly_put_spread_backtest/filter_search")


def safe_check(check: Callable[[pd.Series], bool], row: pd.Series) -> bool:
    try:
        value = check(row)
    except Exception:
        return False
    if pd.isna(value):
        return False
    return bool(value)


def base_filter_specs() -> list[tuple[str, list[Callable[[pd.Series], bool]], str]]:
    specs: list[tuple[str, list[Callable[[pd.Series], bool]], str]] = [
        ("no_filter", [lambda row: True], "Trade every monthly expiry."),
        (
            "price_above_50dma_atr_calm",
            [
                lambda row: row["entry_close"] > row["ma_50"],
                lambda row: row["atr_pct_14_rank_252"] <= 0.60,
            ],
            "Prior chosen monthly check: price above 50-DMA and ATR percentile <= 60.",
        ),
        (
            "simple_price_above_50dma",
            [lambda row: row["entry_close"] > row["ma_50"]],
            "Price above 50-DMA only.",
        ),
        (
            "simple_price_above_100dma",
            [lambda row: row["entry_close"] > row["ma_100"]],
            "Price above 100-DMA only.",
        ),
        (
            "simple_price_above_200dma",
            [lambda row: row["entry_close"] > row["ma_200"]],
            "Price above 200-DMA only.",
        ),
        (
            "premium_floor_5pts",
            [lambda row: row["net_credit_points"] >= 5.0],
            "Require at least 5 NIFTY points of net credit.",
        ),
        (
            "premium_floor_10pts",
            [lambda row: row["net_credit_points"] >= 10.0],
            "Require at least 10 NIFTY points of net credit.",
        ),
        (
            "premium_floor_15pts",
            [lambda row: row["net_credit_points"] >= 15.0],
            "Require at least 15 NIFTY points of net credit.",
        ),
        (
            "rsi_45_to_70_simple",
            [lambda row: row["rsi_14"] >= 45.0, lambda row: row["rsi_14"] <= 70.0],
            "Avoid weak RSI and overextended RSI.",
        ),
        (
            "atr_calm_only",
            [lambda row: row["atr_pct_14_rank_252"] <= 0.60],
            "ATR percentile <= 60 only.",
        ),
        (
            "trend_premium_floor_5pts",
            [
                lambda row: row["entry_close"] > row["ma_50"],
                lambda row: row["net_credit_points"] >= 5.0,
            ],
            "50-DMA trend plus minimum 5-point credit.",
        ),
        (
            "trend_atr_premium_floor_5pts",
            [
                lambda row: row["entry_close"] > row["ma_50"],
                lambda row: row["atr_pct_14_rank_252"] <= 0.60,
                lambda row: row["net_credit_points"] >= 5.0,
            ],
            "50-DMA, calm ATR, and minimum 5-point credit.",
        ),
    ]

    for name, checks, description in build_filters():
        specs.append((name, checks, description))
    return specs


def apply_monthly_filter(
    trades: pd.DataFrame,
    cfg: BacktestConfig,
    strategy: str,
    checks: list[Callable[[pd.Series], bool]],
    spreads: int,
) -> tuple[pd.DataFrame, dict]:
    filtered = trades.copy().reset_index(drop=True)
    active_spreads: list[int] = []
    skip_reasons: list[str] = []

    for _, row in filtered.iterrows():
        allowed = all(safe_check(check, row) for check in checks)
        active_spreads.append(spreads if allowed else 0)
        skip_reasons.append("" if allowed else "filter_skip")

    filtered["active_spreads"] = active_spreads
    filtered["skip_reason"] = skip_reasons
    filtered["pnl_rupees"] = filtered["pnl_rupees_1_spread"] * filtered["active_spreads"]
    filtered["net_credit_rupees_total"] = filtered["net_credit_rupees"] * filtered["active_spreads"]

    expiry_dates = pd.to_datetime(filtered["expiry_date"])
    years = max(
        (expiry_dates.max() - pd.to_datetime(filtered["entry_date"]).min()).days / 365.25,
        1 / 365.25,
    )
    monthly_pnl = (
        filtered.assign(expiry_date=expiry_dates)
        .set_index("expiry_date")["pnl_rupees"]
        .resample("ME")
        .sum()
    )
    active = filtered[filtered["active_spreads"] > 0]
    total_pnl = float(filtered["pnl_rupees"].sum())
    curve = filtered["pnl_rupees"].cumsum()
    max_dd = max_drawdown(curve)

    summary = {
        "strategy": strategy,
        "otm_pct": float(filtered["otm_pct"].iloc[0]),
        "spreads": spreads,
        "months": int(len(filtered)),
        "active_trades": int((filtered["active_spreads"] > 0).sum()),
        "skipped_months": int((filtered["active_spreads"] == 0).sum()),
        "start_date": str(filtered["entry_date"].iloc[0]),
        "end_date": str(filtered["expiry_date"].iloc[-1]),
        "total_pnl": total_pnl,
        "avg_monthly_pnl": total_pnl / (years * 12.0),
        "annualized_on_treasury": total_pnl / cfg.initial_treasury / years,
        "monthly_sharpe": annualized_monthly_sharpe(monthly_pnl / cfg.initial_treasury),
        "max_drawdown": max_dd,
        "worst_month": float(monthly_pnl.min()) if len(monthly_pnl) else 0.0,
        "best_month": float(monthly_pnl.max()) if len(monthly_pnl) else 0.0,
        "positive_month_rate": float((monthly_pnl > 0).mean()) if len(monthly_pnl) else 0.0,
        "win_rate_active": float(active["win"].mean()) if not active.empty else 0.0,
        "full_loss_rate_active": float(active["full_loss"].mean()) if not active.empty else 0.0,
        "avg_credit_active": float(active["net_credit_rupees_total"].mean())
        if not active.empty
        else 0.0,
        "median_credit_active": float(active["net_credit_rupees_total"].median())
        if not active.empty
        else 0.0,
        "zero_credit_rate_active": float((active["net_credit_rupees_total"] <= 0).mean())
        if not active.empty
        else 0.0,
        "pnl_to_abs_drawdown": total_pnl / abs(max_dd) if max_dd < 0 else np.nan,
    }
    return filtered, summary


def make_markdown_table(rows: pd.DataFrame) -> str:
    lines = []
    for _, row in rows.iterrows():
        sharpe = row["monthly_sharpe"]
        lines.append(
            "| "
            + " | ".join(
                [
                    str(row["strategy"]),
                    f"{row['otm_pct'] * 100:.1f}%",
                    str(int(row["active_trades"])),
                    fmt_inr(row["avg_credit_active"]),
                    fmt_inr(row["total_pnl"]),
                    fmt_inr(row["avg_monthly_pnl"]),
                    f"{sharpe:.2f}" if pd.notna(sharpe) else "n/a",
                    fmt_inr(row["max_drawdown"]),
                    fmt_inr(row["worst_month"]),
                    fmt_pct(row["full_loss_rate_active"]),
                ]
            )
            + " |"
        )
    return "\n".join(lines)


def make_scaled_table(rows: pd.DataFrame, max_spreads: int, target_spreads: int) -> str:
    scale = target_spreads / max_spreads
    lines = []
    for _, row in rows.iterrows():
        lines.append(
            "| "
            + " | ".join(
                [
                    str(row["strategy"]),
                    f"{row['otm_pct'] * 100:.1f}%",
                    str(int(row["active_trades"])),
                    fmt_inr(row["avg_credit_active"] * scale),
                    fmt_inr(row["total_pnl"] * scale),
                    fmt_inr(row["avg_monthly_pnl"] * scale),
                    f"{row['monthly_sharpe']:.2f}" if pd.notna(row["monthly_sharpe"]) else "n/a",
                    fmt_inr(row["max_drawdown"] * scale),
                    fmt_inr(row["worst_month"] * scale),
                ]
            )
            + " |"
        )
    return "\n".join(lines)


def write_report(
    summary: pd.DataFrame,
    definitions: dict[str, str],
    cfg: BacktestConfig,
    source: pd.DataFrame,
    max_spreads: int,
) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    all_positive = summary[
        (summary["active_trades"] >= 24)
        & (summary["avg_credit_active"] >= 500)
        & (summary["total_pnl"] > 0)
        & (summary["zero_credit_rate_active"] <= 0.20)
    ].copy()
    top_sharpe = all_positive.sort_values(
        ["monthly_sharpe", "avg_monthly_pnl"], ascending=[False, False]
    ).head(15)
    top_pnl = all_positive.sort_values(
        ["avg_monthly_pnl", "monthly_sharpe"], ascending=[False, False]
    ).head(15)
    low_dd = all_positive.sort_values(
        ["max_drawdown", "avg_monthly_pnl"], ascending=[False, False]
    ).head(15)

    all_8pct = summary[summary["otm_pct"].eq(0.08)].sort_values(
        ["monthly_sharpe", "avg_monthly_pnl"], ascending=[False, False]
    ).head(15)

    unfiltered = summary[summary["strategy"].eq("no_filter")].sort_values("otm_pct")
    practical_keys = [
        ("ma50_slope_gt_0_2pct", 0.03),
        ("simple_price_above_100dma", 0.03),
        ("premium_floor_10pts", 0.03),
        ("simple_price_above_100dma", 0.02),
    ]
    practical_rows = []
    for strategy, otm_pct in practical_keys:
        match = summary[
            summary["strategy"].eq(strategy) & summary["otm_pct"].round(4).eq(otm_pct)
        ]
        if not match.empty:
            practical_rows.append(match.iloc[0])
    practical = pd.DataFrame(practical_rows)
    target_spreads = max(1, int((usable * 0.50) // cfg.current_margin_per_spread))

    report = f"""# NIFTY Monthly Put Spread Filter Search

## Setup

- Trade tested: NIFTY 100-point put credit spread, held monthly expiry to monthly expiry.
- Expiry schedule: monthly Thursday expiries until August 2025, monthly Tuesday expiries from September 2025 onward.
- Source data: {source['date'].min().date().isoformat()} to {source['date'].max().date().isoformat()}.
- Backtest trades: {summary['start_date'].min()} to {summary['end_date'].max()}.
- Treasury: {fmt_inr(cfg.initial_treasury)}; haircut: {fmt_pct(cfg.treasury_haircut)}; usable collateral: {fmt_inr(usable)}.
- Size: {max_spreads} spreads, using {fmt_inr(cfg.current_margin_per_spread)} margin per spread.
- Premium model: Black-Scholes with trailing realized-volatility proxy, 12% IV floor, 45% IV cap, and 2 NIFTY-point entry friction. This is not historical option-chain replay.
- Qualified result filter for ranking: at least 24 active monthly trades, positive total P&L, average active credit above Rs 500, and zero-credit rate no more than 20%.

## Best Qualified By Sharpe

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{make_markdown_table(top_sharpe)}

## Best Qualified By Monthly P&L

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{make_markdown_table(top_pnl)}

## Lowest Drawdown Among Qualified Results

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{make_markdown_table(low_dd)}

## Practical 50% Collateral Sizing

These rows scale selected max-size results from {max_spreads} spreads down to {target_spreads} spreads, which keeps margin usage near 50% of usable collateral.

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{make_scaled_table(practical, max_spreads, target_spreads)}

## 8% OTM Check

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{make_markdown_table(all_8pct)}

## Unfiltered Strike Sweep

| Strategy | OTM | Active | Avg credit | Total P&L | Avg monthly | Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{make_markdown_table(unfiltered)}

## Filter Definitions

{chr(10).join(f"- `{name}`: {text}" for name, text in definitions.items())}
"""
    (OUTPUT_DIR / "monthly_filter_search_report.md").write_text(report)


def main() -> None:
    cfg = BacktestConfig()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = add_indicator_features(load_nifty_history(cfg))

    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    max_spreads = int(usable // cfg.current_margin_per_spread)
    otm_values = [0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.04, 0.05, 0.06, 0.08]
    specs = base_filter_specs()
    definitions = {name: text for name, _, text in specs}

    base_by_otm: dict[float, pd.DataFrame] = {}
    summaries: list[dict] = []

    for otm_pct in otm_values:
        base = run_monthly_base_trades(df, cfg, otm_pct)
        trades = merge_entry_features(base, df)
        base_by_otm[otm_pct] = trades

        for name, checks, _ in specs:
            result, summary = apply_monthly_filter(
                trades,
                cfg,
                strategy=name,
                checks=checks,
                spreads=max_spreads,
            )
            summaries.append(summary)
            if name in {
                "no_filter",
                "price_above_50dma_atr_calm",
                "ma50_slope_gt_0_2pct_atr_calm",
                "premium_floor_10pts",
            }:
                file_name = f"{int(otm_pct * 10000):04d}bp_{name}.csv"
                result.to_csv(OUTPUT_DIR / file_name, index=False)

    summary = pd.DataFrame(summaries)
    summary.to_csv(OUTPUT_DIR / "monthly_filter_search_summary.csv", index=False)
    pd.Series(
        {
            **asdict(cfg),
            "source_rows": int(len(df)),
            "source_start": df["date"].min().date().isoformat(),
            "source_end": df["date"].max().date().isoformat(),
            "otm_values": ",".join(str(v) for v in otm_values),
            "filter_count": len(specs),
            "max_spreads": max_spreads,
        }
    ).to_json(OUTPUT_DIR / "metadata.json", indent=2)
    write_report(summary, definitions, cfg, df, max_spreads)

    qualified = summary[
        (summary["active_trades"] >= 24)
        & (summary["avg_credit_active"] >= 500)
        & (summary["total_pnl"] > 0)
        & (summary["zero_credit_rate_active"] <= 0.20)
    ].copy()
    cols = [
        "strategy",
        "otm_pct",
        "active_trades",
        "avg_credit_active",
        "total_pnl",
        "avg_monthly_pnl",
        "monthly_sharpe",
        "max_drawdown",
        "worst_month",
        "full_loss_rate_active",
    ]
    print("Top qualified by Sharpe")
    print(
        qualified.sort_values(["monthly_sharpe", "avg_monthly_pnl"], ascending=[False, False])[
            cols
        ]
        .head(25)
        .to_string(index=False)
    )
    print("\nTop qualified by monthly P&L")
    print(
        qualified.sort_values(["avg_monthly_pnl", "monthly_sharpe"], ascending=[False, False])[
            cols
        ]
        .head(25)
        .to_string(index=False)
    )
    print(f"\nWrote outputs to {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
