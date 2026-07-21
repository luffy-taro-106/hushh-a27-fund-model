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


OUTPUT_DIR = Path("outputs/a27_nifty_put_spread_backtest/risk_controls")


def strong_trend_mask(trades: pd.DataFrame) -> pd.Series:
    return (trades["entry_close"] > trades["ma_100"]) & (trades["ma_50"] > trades["ma_100"])


def summarize(trades: pd.DataFrame, cfg: BacktestConfig, strategy: str) -> dict:
    pnl = trades["pnl_rupees"]
    curve = pnl.cumsum()
    dates = pd.to_datetime(trades["expiry_date"])
    years = max((dates.max() - pd.to_datetime(trades["entry_date"]).min()).days / 365.25, 1 / 365.25)
    monthly = trades.assign(expiry_date=dates).set_index("expiry_date")["pnl_rupees"].resample("ME").sum()
    active = trades[trades["active_spreads"] > 0]
    max_active = int(trades["active_spreads"].max())
    avg_active = float(active["active_spreads"].mean()) if not active.empty else 0.0
    total = float(pnl.sum())
    dd = max_drawdown(curve)
    return {
        "strategy": strategy,
        "weeks": int(len(trades)),
        "active_trades": int((trades["active_spreads"] > 0).sum()),
        "skipped_weeks": int((trades["active_spreads"] == 0).sum()),
        "max_active_spreads": max_active,
        "avg_active_spreads": avg_active,
        "margin_at_max_active": max_active * cfg.current_margin_per_spread,
        "total_pnl": total,
        "avg_monthly_pnl": total / (years * 12.0),
        "annualized_on_treasury": total / cfg.initial_treasury / years,
        "max_drawdown": dd,
        "worst_week": float(pnl.min()),
        "worst_month": float(monthly.min()) if len(monthly) else 0.0,
        "positive_month_rate": float((monthly > 0).mean()) if len(monthly) else 0.0,
        "monthly_pnl_std": float(monthly.std(ddof=0)) if len(monthly) else 0.0,
        "full_loss_rate": float(active["full_loss"].mean()) if not active.empty else 0.0,
        "pnl_to_abs_drawdown": total / abs(dd) if dd < 0 else np.nan,
    }


def with_fixed_size(base: pd.DataFrame, size: int, label: str) -> pd.DataFrame:
    trades = base.copy()
    mask = strong_trend_mask(trades)
    trades["active_spreads"] = np.where(mask, size, 0)
    trades["pnl_rupees"] = trades["pnl_rupees_1_spread"] * trades["active_spreads"]
    trades["risk_control"] = label
    return trades


def with_farther_otm(cfg: BacktestConfig, otm_pct: float, size: int) -> pd.DataFrame:
    df = load_nifty_history(cfg)
    trades, _ = run_strategy(df, cfg, otm_pct)
    out = with_fixed_size(trades, size, f"strong_trend_{otm_pct:.1%}_otm_{size}spreads")
    return out


def with_drawdown_derisk(
    base: pd.DataFrame,
    cfg: BacktestConfig,
    full_size: int,
    reduced_size: int,
    trigger_drawdown: float,
    label: str,
) -> pd.DataFrame:
    trades = base.copy().reset_index(drop=True)
    allowed = strong_trend_mask(trades)
    curve = 0.0
    peak = 0.0
    active_spreads = []
    pnl_rupees = []
    de_risked = False

    for idx, row in trades.iterrows():
        current_drawdown = curve - peak
        if current_drawdown <= -abs(trigger_drawdown):
            de_risked = True
        if curve >= peak:
            de_risked = False

        size = reduced_size if de_risked else full_size
        if not bool(allowed.iloc[idx]):
            size = 0
        pnl = float(row["pnl_rupees_1_spread"]) * size
        curve += pnl
        peak = max(peak, curve)
        active_spreads.append(size)
        pnl_rupees.append(pnl)

    trades["active_spreads"] = active_spreads
    trades["pnl_rupees"] = pnl_rupees
    trades["risk_control"] = label
    return trades


def with_monthly_loss_stop(
    base: pd.DataFrame,
    full_size: int,
    monthly_stop: float,
    label: str,
) -> pd.DataFrame:
    trades = base.copy().reset_index(drop=True)
    allowed = strong_trend_mask(trades)
    month_key = pd.to_datetime(trades["expiry_date"]).dt.to_period("M")
    current_month = None
    month_pnl = 0.0
    stopped = False
    active_spreads = []
    pnl_rupees = []

    for idx, row in trades.iterrows():
        if current_month != month_key.iloc[idx]:
            current_month = month_key.iloc[idx]
            month_pnl = 0.0
            stopped = False

        size = 0
        if bool(allowed.iloc[idx]) and not stopped:
            size = full_size
        pnl = float(row["pnl_rupees_1_spread"]) * size
        month_pnl += pnl
        if month_pnl <= -abs(monthly_stop):
            stopped = True
        active_spreads.append(size)
        pnl_rupees.append(pnl)

    trades["active_spreads"] = active_spreads
    trades["pnl_rupees"] = pnl_rupees
    trades["risk_control"] = label
    return trades


def with_loss_cooldown(
    base: pd.DataFrame,
    full_size: int,
    reduced_size: int,
    loss_threshold: float,
    cooldown_weeks: int,
    label: str,
) -> pd.DataFrame:
    trades = base.copy().reset_index(drop=True)
    allowed = strong_trend_mask(trades)
    cooldown = 0
    active_spreads = []
    pnl_rupees = []

    for idx, row in trades.iterrows():
        if bool(allowed.iloc[idx]):
            size = reduced_size if cooldown > 0 else full_size
        else:
            size = 0
        pnl = float(row["pnl_rupees_1_spread"]) * size
        if cooldown > 0:
            cooldown -= 1
        if pnl <= -abs(loss_threshold):
            cooldown = cooldown_weeks
        active_spreads.append(size)
        pnl_rupees.append(pnl)

    trades["active_spreads"] = active_spreads
    trades["pnl_rupees"] = pnl_rupees
    trades["risk_control"] = label
    return trades


def with_trend_strength_size(
    base: pd.DataFrame,
    base_size: int,
    high_size: int,
    buffer_above_100dma: float,
    label: str,
) -> pd.DataFrame:
    trades = base.copy().reset_index(drop=True)
    allowed = strong_trend_mask(trades)
    high_quality = (
        (trades["entry_close"] > trades["ma_100"] * (1.0 + buffer_above_100dma))
        & (trades["ma_50"] > trades["ma_100"])
    )
    trades["active_spreads"] = np.where(high_quality, high_size, np.where(allowed, base_size, 0))
    trades["pnl_rupees"] = trades["pnl_rupees_1_spread"] * trades["active_spreads"]
    trades["risk_control"] = label
    return trades


def with_stop_loss_proxy(
    base: pd.DataFrame,
    full_size: int,
    stop_multiple_of_credit: float,
    label: str,
) -> pd.DataFrame:
    trades = base.copy()
    mask = strong_trend_mask(trades)
    trades["active_spreads"] = np.where(mask, full_size, 0)
    raw = trades["pnl_rupees_1_spread"] * trades["active_spreads"]
    stop_loss = -stop_multiple_of_credit * trades["net_credit_rupees"] * trades["active_spreads"]
    trades["pnl_rupees"] = np.where(mask, np.maximum(raw, stop_loss), 0.0)
    trades["risk_control"] = label
    return trades


def write_report(summary: pd.DataFrame, cfg: BacktestConfig) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    rows = []
    display = summary.sort_values(["max_drawdown", "avg_monthly_pnl"], ascending=[False, False])
    for _, row in display.iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    str(row["strategy"]),
                    str(int(row["max_active_spreads"])),
                    f"{row['avg_active_spreads']:.1f}",
                    fmt_inr(row["avg_monthly_pnl"]),
                    fmt_inr(row["total_pnl"]),
                    fmt_inr(row["max_drawdown"]),
                    fmt_inr(row["worst_month"]),
                    fmt_inr(row["worst_week"]),
                ]
            )
            + " |"
        )

    report = f"""# Strong-Trend NIFTY Put Spread Risk Controls

## Setup

- Entry filter fixed: NIFTY close above 100-DMA and 50-DMA above 100-DMA.
- Base trade: weekly NIFTY put credit spread.
- Treasury: {fmt_inr(cfg.initial_treasury)}
- Haircut: {fmt_pct(cfg.treasury_haircut)}
- Usable collateral: {fmt_inr(usable)}
- Margin assumption: {fmt_inr(cfg.current_margin_per_spread)} per 100-point spread.

## Risk-Control Results

| Strategy | Max spreads | Avg active spreads | Avg monthly P&L | Total P&L | Max drawdown | Worst month | Worst week |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Read

The cleanest way to reduce risk is not another entry signal. It is a sizing rule. Moving from 5 spreads to 3 spreads keeps the same trade logic but cuts drawdown and worst-week loss roughly in proportion.

The monthly-loss stop helps control calendar-month damage, but it does not improve the worst-week risk because a single weekly expiry can still lose before the stop activates.

The stop-loss proxy is shown only as an execution-risk scenario. It assumes a losing spread can be closed around a multiple of entry credit, which cannot be validated from daily index data alone.
"""
    (OUTPUT_DIR / "risk_control_report.md").write_text(report)


def main() -> None:
    cfg = BacktestConfig()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_nifty_history(cfg)
    base, _ = run_strategy(df, cfg, 0.01)

    variants: list[tuple[str, pd.DataFrame]] = []
    for size in [5, 4, 3, 2, 1]:
        label = f"fixed_{size}_spreads"
        variants.append((label, with_fixed_size(base, size, label)))

    variants.extend(
        [
            (
                "drawdown_40k_derisk_5_to_2",
                with_drawdown_derisk(base, cfg, 5, 2, 40_000, "drawdown_40k_derisk_5_to_2"),
            ),
            (
                "drawdown_30k_derisk_5_to_2",
                with_drawdown_derisk(base, cfg, 5, 2, 30_000, "drawdown_30k_derisk_5_to_2"),
            ),
            (
                "monthly_loss_stop_25k",
                with_monthly_loss_stop(base, 5, 25_000, "monthly_loss_stop_25k"),
            ),
            (
                "monthly_loss_stop_15k",
                with_monthly_loss_stop(base, 5, 15_000, "monthly_loss_stop_15k"),
            ),
            (
                "fixed3_monthly_loss_stop_15k",
                with_monthly_loss_stop(base, 3, 15_000, "fixed3_monthly_loss_stop_15k"),
            ),
            (
                "fixed3_loss10k_cooldown_3w_to1",
                with_loss_cooldown(
                    base,
                    full_size=3,
                    reduced_size=1,
                    loss_threshold=10_000,
                    cooldown_weeks=3,
                    label="fixed3_loss10k_cooldown_3w_to1",
                ),
            ),
            (
                "base2_high3_if_5pct_above100dma",
                with_trend_strength_size(
                    base,
                    base_size=2,
                    high_size=3,
                    buffer_above_100dma=0.05,
                    label="base2_high3_if_5pct_above100dma",
                ),
            ),
            (
                "base2_high4_if_5pct_above100dma",
                with_trend_strength_size(
                    base,
                    base_size=2,
                    high_size=4,
                    buffer_above_100dma=0.05,
                    label="base2_high4_if_5pct_above100dma",
                ),
            ),
            (
                "stop_loss_proxy_2x_credit",
                with_stop_loss_proxy(base, 5, 2.0, "stop_loss_proxy_2x_credit"),
            ),
            (
                "stop_loss_proxy_3x_credit",
                with_stop_loss_proxy(base, 5, 3.0, "stop_loss_proxy_3x_credit"),
            ),
            ("fixed_5_1_5pct_otm", with_farther_otm(cfg, 0.015, 5)),
            ("fixed_5_2pct_otm", with_farther_otm(cfg, 0.02, 5)),
            ("fixed_3_1_5pct_otm", with_farther_otm(cfg, 0.015, 3)),
        ]
    )

    summaries = []
    for label, trades in variants:
        trades.to_csv(OUTPUT_DIR / f"{label}.csv", index=False)
        summaries.append(summarize(trades, cfg, label))

    summary = pd.DataFrame(summaries)
    summary.to_csv(OUTPUT_DIR / "risk_control_summary.csv", index=False)
    pd.Series(asdict(cfg)).to_json(OUTPUT_DIR / "risk_control_metadata.json", indent=2)
    write_report(summary, cfg)
    print(
        summary.sort_values(["max_drawdown", "avg_monthly_pnl"], ascending=[False, False])[
            [
                "strategy",
                "active_trades",
                "max_active_spreads",
                "avg_monthly_pnl",
                "total_pnl",
                "max_drawdown",
                "worst_month",
                "worst_week",
            ]
        ].to_string(index=False)
    )
    print(f"\nWrote outputs to {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
