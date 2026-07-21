from __future__ import annotations

from collections.abc import Callable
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


OUTPUT_DIR = Path("outputs/a27_nifty_put_spread_backtest/indicator_filters")


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def add_indicator_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy().sort_values("date").reset_index(drop=True)
    close = df["close"]
    high = df["high"]
    low = df["low"]

    df["ma_5"] = close.rolling(5).mean()
    df["ma_10"] = close.rolling(10).mean()
    df["ma_20_slope_5d"] = df["ma_20"] / df["ma_20"].shift(5) - 1.0
    df["ma_50_slope_5d"] = df["ma_50"] / df["ma_50"].shift(5) - 1.0
    df["ma_100_slope_5d"] = df["ma_100"] / df["ma_100"].shift(5) - 1.0
    df["dist_ma_20"] = close / df["ma_20"] - 1.0
    df["dist_ma_50"] = close / df["ma_50"] - 1.0
    df["dist_ma_100"] = close / df["ma_100"] - 1.0

    rolling_std_20 = close.rolling(20).std()
    df["z20"] = (close - df["ma_20"]) / rolling_std_20
    df["z20_delta_1d"] = df["z20"] - df["z20"].shift(1)
    df["z20_delta_3d"] = df["z20"] - df["z20"].shift(3)
    df["bb_lower_20"] = df["ma_20"] - 2.0 * rolling_std_20
    df["bb_upper_20"] = df["ma_20"] + 2.0 * rolling_std_20
    df["bb_position_20"] = (close - df["bb_lower_20"]) / (df["bb_upper_20"] - df["bb_lower_20"])

    prev_close = close.shift(1)
    true_range = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    df["atr_14"] = true_range.rolling(14).mean()
    df["atr_pct_14"] = df["atr_14"] / close
    df["atr_pct_14_change_5d"] = df["atr_pct_14"] / df["atr_pct_14"].shift(5) - 1.0
    df["atr_pct_14_rank_252"] = df["atr_pct_14"].rolling(252).rank(pct=True)

    ema_12 = ema(close, 12)
    ema_26 = ema(close, 26)
    df["macd"] = ema_12 - ema_26
    df["macd_signal"] = ema(df["macd"], 9)
    df["macd_hist"] = df["macd"] - df["macd_signal"]
    df["macd_hist_delta_3d"] = df["macd_hist"] - df["macd_hist"].shift(3)

    df["prior_20d_low"] = low.shift(1).rolling(20).min()
    df["prior_10d_low"] = low.shift(1).rolling(10).min()
    df["donchian_20_break"] = close < df["prior_20d_low"]
    df["swing_10_break"] = close < df["prior_10d_low"]
    df["close_recovered_5dma"] = close > df["ma_5"]
    df["fall_then_recover_5dma"] = (df["dist_ma_20"].rolling(5).min() < -0.015) & (
        close > df["ma_5"]
    )
    df["rsi_recover_45"] = (df["rsi_14"] >= 45.0) & (df["rsi_14"] > df["rsi_14"].shift(3))
    return df


def merge_entry_features(trades: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    entry_features = features.copy()
    entry_features["entry_date"] = entry_features["date"].dt.date.astype(str)
    cols = [
        "entry_date",
        "ret_5d",
        "ret_10d",
        "iv_proxy",
        "iv_change_5d",
        "ma_5",
        "ma_10",
        "ma_20",
        "ma_50",
        "ma_100",
        "ma_200",
        "ma_20_slope_5d",
        "ma_50_slope_5d",
        "ma_100_slope_5d",
        "dist_ma_20",
        "dist_ma_50",
        "dist_ma_100",
        "z20",
        "z20_delta_1d",
        "z20_delta_3d",
        "bb_position_20",
        "atr_pct_14",
        "atr_pct_14_change_5d",
        "atr_pct_14_rank_252",
        "macd_hist",
        "macd_hist_delta_3d",
        "donchian_20_break",
        "swing_10_break",
        "close_recovered_5dma",
        "fall_then_recover_5dma",
        "rsi_recover_45",
    ]
    replace_cols = [col for col in cols if col != "entry_date" and col in trades.columns]
    clean_trades = trades.drop(columns=replace_cols)
    return clean_trades.merge(entry_features[cols], on="entry_date", how="left")


def strong_trend(row: pd.Series) -> bool:
    return bool(row["entry_close"] > row["ma_100"] and row["ma_50"] > row["ma_100"])


def ok(value: object) -> bool:
    return bool(pd.notna(value))


def summarize(trades: pd.DataFrame, cfg: BacktestConfig, name: str, spreads: int = 5) -> dict:
    trades = trades.copy()
    trades["pnl_rupees"] = trades["pnl_rupees_1_spread"] * trades["active_spreads"]
    pnl = trades["pnl_rupees"]
    curve = pnl.cumsum()
    dates = pd.to_datetime(trades["expiry_date"])
    years = max((dates.max() - pd.to_datetime(trades["entry_date"]).min()).days / 365.25, 1 / 365.25)
    monthly = trades.assign(expiry_date=dates).set_index("expiry_date")["pnl_rupees"].resample("ME").sum()
    active = trades[trades["active_spreads"] > 0]
    total = float(pnl.sum())
    dd = max_drawdown(curve)
    worst_week = float(pnl.min())
    return {
        "strategy": name,
        "spreads": spreads,
        "weeks": int(len(trades)),
        "active_trades": int((trades["active_spreads"] > 0).sum()),
        "skipped_weeks": int((trades["active_spreads"] == 0).sum()),
        "total_pnl": total,
        "avg_monthly_pnl": total / (years * 12.0),
        "annualized_on_treasury": total / cfg.initial_treasury / years,
        "max_drawdown": dd,
        "worst_week": worst_week,
        "worst_month": float(monthly.min()) if len(monthly) else 0.0,
        "positive_month_rate": float((monthly > 0).mean()) if len(monthly) else 0.0,
        "monthly_pnl_std": float(monthly.std(ddof=0)) if len(monthly) else 0.0,
        "full_loss_rate": float(active["full_loss"].mean()) if not active.empty else 0.0,
        "loss_weeks_over_20k": int((pnl <= -20_000).sum()),
        "loss_weeks_over_25k": int((pnl <= -25_000).sum()),
        "pnl_to_abs_drawdown": total / abs(dd) if dd < 0 else np.nan,
        "pnl_to_abs_worst_week": total / abs(worst_week) if worst_week < 0 else np.nan,
    }


def apply_filter(
    trades: pd.DataFrame,
    cfg: BacktestConfig,
    name: str,
    checks: list[Callable[[pd.Series], bool]],
    spreads: int = 5,
) -> tuple[pd.DataFrame, dict]:
    filtered = trades.copy().reset_index(drop=True)
    active = []
    reasons = []
    for _, row in filtered.iterrows():
        allowed = all(check(row) for check in checks)
        active.append(spreads if allowed else 0)
        reasons.append("" if allowed else "filter_skip")
    filtered["active_spreads"] = active
    filtered["skip_reason"] = reasons
    return filtered, summarize(filtered, cfg, name, spreads)


def build_filters() -> list[tuple[str, list[Callable[[pd.Series], bool]], str]]:
    strong = [strong_trend]
    filters: list[tuple[str, list[Callable[[pd.Series], bool]], str]] = [
        (
            "strong_trend_baseline",
            strong,
            "Current filter: NIFTY above 100-DMA and 50-DMA above 100-DMA.",
        ),
        (
            "slope_20_50_positive",
            strong
            + [
                lambda r: r["ma_20_slope_5d"] >= 0,
                lambda r: r["ma_50_slope_5d"] >= 0,
            ],
            "Avoid when the 20-DMA or 50-DMA is rolling down.",
        ),
        (
            "slope_50_100_positive",
            strong
            + [
                lambda r: r["ma_50_slope_5d"] >= 0,
                lambda r: r["ma_100_slope_5d"] >= 0,
            ],
            "Avoid when the intermediate trend is rolling over.",
        ),
        (
            "ma50_slope_gt_0_2pct",
            strong + [lambda r: r["ma_50_slope_5d"] >= 0.002],
            "Threshold sweep winner: trade only when 50-DMA has risen at least 0.2% over five sessions.",
        ),
        (
            "ma50_slope_gt_0_2pct_atr_calm",
            strong
            + [
                lambda r: r["ma_50_slope_5d"] >= 0.002,
                lambda r: r["atr_pct_14_rank_252"] <= 0.60,
            ],
            "Lower-drawdown version: 50-DMA rising and ATR regime not above its 60th percentile.",
        ),
        (
            "ma20_slope_positive_atr_calm",
            strong
            + [
                lambda r: r["ma_20_slope_5d"] >= 0,
                lambda r: r["atr_pct_14_rank_252"] <= 0.60,
            ],
            "Short-term trend repaired and volatility regime calm.",
        ),
        (
            "price_above_20dma",
            strong + [lambda r: r["entry_close"] > r["ma_20"]],
            "Only sell when price is back above the 20-DMA.",
        ),
        (
            "price_above_50dma",
            strong + [lambda r: r["entry_close"] > r["ma_50"]],
            "Only sell when price is back above the 50-DMA.",
        ),
        (
            "mean_reversion_recovery_5dma",
            strong + [lambda r: bool(r["fall_then_recover_5dma"])],
            "After a pullback below 20-DMA, wait for close back above 5-DMA.",
        ),
        (
            "z20_turning_up",
            strong
            + [
                lambda r: r["z20"] > -1.5,
                lambda r: r["z20_delta_3d"] > 0,
            ],
            "Do not sell while the z-score is still deteriorating.",
        ),
        (
            "z20_not_deep_negative",
            strong + [lambda r: r["z20"] > -0.75],
            "Avoid selling when price is deeply below its 20-DMA.",
        ),
        (
            "bollinger_not_lower_band",
            strong + [lambda r: r["bb_position_20"] > 0.25],
            "Avoid when price is near the lower Bollinger band.",
        ),
        (
            "recent_damage_guard",
            strong
            + [
                lambda r: r["ret_5d"] >= -0.02,
                lambda r: r["ret_10d"] >= -0.035,
            ],
            "Avoid fresh sharp selloffs.",
        ),
        (
            "atr_expansion_guard",
            strong
            + [
                lambda r: (pd.isna(r["atr_pct_14_change_5d"]) or r["atr_pct_14_change_5d"] <= 0.25),
                lambda r: (pd.isna(r["atr_pct_14_rank_252"]) or r["atr_pct_14_rank_252"] <= 0.85),
            ],
            "Avoid volatility expansion regimes.",
        ),
        (
            "macd_hist_improving",
            strong + [lambda r: r["macd_hist_delta_3d"] > 0],
            "Sell only when MACD momentum is improving.",
        ),
        (
            "macd_hist_positive",
            strong + [lambda r: r["macd_hist"] > 0],
            "Sell only when MACD histogram is positive.",
        ),
        (
            "no_donchian_20_break",
            strong + [lambda r: not bool(r["donchian_20_break"])],
            "Avoid fresh 20-day low breakdowns.",
        ),
        (
            "no_swing_10_break",
            strong + [lambda r: not bool(r["swing_10_break"])],
            "Avoid fresh 10-day swing-low breaks.",
        ),
        (
            "rsi_recovery_45",
            strong + [lambda r: bool(r["rsi_recover_45"])],
            "RSI must be back above 45 and rising.",
        ),
        (
            "trend_slope_damage_combo",
            strong
            + [
                lambda r: r["ma_20_slope_5d"] >= 0,
                lambda r: r["ma_50_slope_5d"] >= 0,
                lambda r: r["ret_5d"] >= -0.02,
                lambda r: not bool(r["donchian_20_break"]),
            ],
            "Trend slope plus recent-damage guard.",
        ),
        (
            "mean_reversion_combo",
            strong
            + [
                lambda r: r["z20"] > -1.5,
                lambda r: r["z20_delta_3d"] > 0,
                lambda r: r["bb_position_20"] > 0.15,
                lambda r: r["ret_5d"] >= -0.025,
            ],
            "Mean-reversion recovery: z-score turning up, not lower-band breakdown.",
        ),
        (
            "continuation_risk_guard",
            strong
            + [
                lambda r: r["ma_20_slope_5d"] >= 0,
                lambda r: r["ret_5d"] >= -0.02,
                lambda r: r["ret_10d"] >= -0.035,
                lambda r: r["atr_pct_14_change_5d"] <= 0.25,
                lambda r: r["macd_hist_delta_3d"] >= 0,
                lambda r: not bool(r["donchian_20_break"]),
            ],
            "Avoid conditions that signal fall continuation.",
        ),
        (
            "balanced_recovery_guard",
            strong
            + [
                lambda r: r["entry_close"] > r["ma_20"],
                lambda r: r["ma_20_slope_5d"] >= 0,
                lambda r: r["ret_5d"] >= -0.02,
                lambda r: r["z20"] > -0.75,
                lambda r: not bool(r["swing_10_break"]),
            ],
            "Balanced filter: price repaired, mean not deeply negative, no swing break.",
        ),
    ]
    return filters


def write_report(summary: pd.DataFrame, definitions: dict[str, str], cfg: BacktestConfig) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    display = summary.sort_values(
        ["max_drawdown", "avg_monthly_pnl", "worst_week"], ascending=[False, False, False]
    )
    rows = []
    for _, row in display.iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    str(row["strategy"]),
                    str(int(row["active_trades"])),
                    fmt_inr(row["avg_monthly_pnl"]),
                    fmt_inr(row["total_pnl"]),
                    fmt_inr(row["max_drawdown"]),
                    fmt_inr(row["worst_week"]),
                    fmt_inr(row["worst_month"]),
                    str(int(row["loss_weeks_over_20k"])),
                ]
            )
            + " |"
        )

    tradeable = summary[
        (summary["avg_monthly_pnl"] >= 2_500)
        & (summary["active_trades"] >= 120)
    ].copy()
    if tradeable.empty:
        recommended = display.iloc[0]
    else:
        tradeable["risk_score"] = (
            tradeable["avg_monthly_pnl"]
            / (tradeable["max_drawdown"].abs() + tradeable["worst_week"].abs())
        )
        recommended = tradeable.sort_values(
            ["risk_score", "max_drawdown"], ascending=[False, False]
        ).iloc[0]

    definition_rows = []
    for name, text in definitions.items():
        definition_rows.append(f"- `{name}`: {text}")

    report = f"""# NIFTY Indicator Filter Backtest

## Setup

- Base trade: weekly NIFTY 1% OTM 100-point put credit spread.
- Size: 5 spreads when the filter allows trading.
- Core filter retained: NIFTY above 100-DMA and 50-DMA above 100-DMA.
- Treasury: {fmt_inr(cfg.initial_treasury)}
- Haircut: {fmt_pct(cfg.treasury_haircut)}
- Usable collateral: {fmt_inr(usable)}
- Data limitation: this tests price-derived indicators from daily NIFTY data. VIX, breadth, FII/DII, futures OI, and sector breadth are not included because those historical datasets are not in the workspace.

## Results

| Strategy | Active trades | Avg monthly P&L | Total P&L | Max drawdown | Worst week | Worst month | Weeks <= -20k |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Recommended Filter

Use `{recommended['strategy']}` for the next version. It produced {fmt_inr(recommended['avg_monthly_pnl'])} average monthly P&L with {fmt_inr(recommended['max_drawdown'])} max drawdown and {fmt_inr(recommended['worst_week'])} worst weekly loss.

## Filter Definitions

{chr(10).join(definition_rows)}
"""
    (OUTPUT_DIR / "indicator_filter_report.md").write_text(report)


def main() -> None:
    cfg = BacktestConfig()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = add_indicator_features(load_nifty_history(cfg))
    base_trades, _ = run_strategy(df, cfg, 0.01)
    trades = merge_entry_features(base_trades, df)

    summaries = []
    definitions: dict[str, str] = {}
    for name, checks, description in build_filters():
        filtered, summary = apply_filter(trades, cfg, name, checks, spreads=5)
        filtered.to_csv(OUTPUT_DIR / f"{name}.csv", index=False)
        summaries.append(summary)
        definitions[name] = description

    summary_df = pd.DataFrame(summaries)
    summary_df.to_csv(OUTPUT_DIR / "indicator_filter_summary.csv", index=False)
    pd.Series(asdict(cfg)).to_json(OUTPUT_DIR / "indicator_filter_metadata.json", indent=2)
    write_report(summary_df, definitions, cfg)
    print(
        summary_df.sort_values(
            ["max_drawdown", "avg_monthly_pnl", "worst_week"],
            ascending=[False, False, False],
        )[
            [
                "strategy",
                "active_trades",
                "avg_monthly_pnl",
                "total_pnl",
                "max_drawdown",
                "worst_week",
                "worst_month",
                "loss_weeks_over_20k",
                "full_loss_rate",
            ]
        ].to_string(index=False)
    )
    print(f"\nWrote outputs to {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
