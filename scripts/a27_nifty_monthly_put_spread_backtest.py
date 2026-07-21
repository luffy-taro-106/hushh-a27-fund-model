from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from a27_nifty_indicator_filter_backtest import add_indicator_features
from a27_nifty_put_spread_backtest import (
    BacktestConfig,
    european_put_price,
    fmt_inr,
    fmt_pct,
    load_nifty_history,
    max_drawdown,
    previous_trading_day,
    strike_floor,
)


OUTPUT_DIR = Path("outputs/a27_nifty_monthly_put_spread_backtest")


def scheduled_monthly_expiry_dates(start: pd.Timestamp, end: pd.Timestamp) -> list[pd.Timestamp]:
    """Return scheduled NIFTY monthly expiries, before holiday adjustment."""
    expiries: list[pd.Timestamp] = []
    for month in pd.period_range(start=start, end=end, freq="M"):
        month_start = month.to_timestamp()
        month_end = month.to_timestamp(how="end").normalize()
        weekday = "W-THU" if month_end < pd.Timestamp("2025-09-01") else "W-TUE"
        candidates = pd.date_range(month_start, month_end, freq=weekday)
        if len(candidates):
            expiries.append(pd.Timestamp(candidates[-1]))
    return expiries


def actual_monthly_expiry_dates(df: pd.DataFrame, cfg: BacktestConfig) -> list[pd.Timestamp]:
    trading_dates = pd.DatetimeIndex(df["date"])
    scheduled = scheduled_monthly_expiry_dates(pd.Timestamp(cfg.start_date), df["date"].max())
    actual: list[pd.Timestamp] = []
    for expiry in scheduled:
        trading_day = previous_trading_day(trading_dates, expiry)
        if trading_day is not None and (not actual or trading_day != actual[-1]):
            actual.append(trading_day)
    return actual


def run_monthly_base_trades(df: pd.DataFrame, cfg: BacktestConfig, otm_pct: float) -> pd.DataFrame:
    by_date = df.set_index("date")
    expiries = actual_monthly_expiry_dates(df, cfg)
    rows: list[dict] = []

    for entry_date, expiry_date in zip(expiries[:-1], expiries[1:]):
        if entry_date not in by_date.index or expiry_date not in by_date.index or expiry_date <= entry_date:
            continue

        entry = by_date.loc[entry_date]
        expiry = by_date.loc[expiry_date]
        spot_entry = float(entry["close"])
        spot_expiry = float(expiry["close"])
        short_strike = strike_floor(spot_entry * (1.0 - otm_pct), cfg.strike_step)
        long_strike = short_strike - cfg.spread_width
        days = max((expiry_date - entry_date).days, 1)
        years = days / 365.0
        iv = float(entry["iv_proxy"])

        short_put = european_put_price(
            spot_entry, short_strike, years, cfg.annual_risk_free_rate, iv
        )
        long_put = european_put_price(
            spot_entry, long_strike, years, cfg.annual_risk_free_rate, iv
        )
        gross_credit_points = max(short_put - long_put, 0.0)
        net_credit_points = max(gross_credit_points - cfg.entry_friction_points, 0.0)
        expiry_payoff_points = max(short_strike - spot_expiry, 0.0) - max(
            long_strike - spot_expiry, 0.0
        )
        pnl_points = net_credit_points - expiry_payoff_points

        rows.append(
            {
                "entry_date": entry_date.date().isoformat(),
                "expiry_date": expiry_date.date().isoformat(),
                "days_held": days,
                "entry_close": spot_entry,
                "expiry_close": spot_expiry,
                "short_pe": short_strike,
                "long_pe": long_strike,
                "otm_pct": otm_pct,
                "iv_proxy": iv,
                "ret_5d": float(entry.get("ret_5d", np.nan)),
                "ret_10d": float(entry.get("ret_10d", np.nan)),
                "ma_20": float(entry.get("ma_20", np.nan)),
                "ma_50": float(entry.get("ma_50", np.nan)),
                "ma_100": float(entry.get("ma_100", np.nan)),
                "ma_200": float(entry.get("ma_200", np.nan)),
                "ma_50_slope_5d": float(entry.get("ma_50_slope_5d", np.nan)),
                "atr_pct_14_rank_252": float(entry.get("atr_pct_14_rank_252", np.nan)),
                "drawdown_20": float(entry.get("drawdown_20", np.nan)),
                "rsi_14": float(entry.get("rsi_14", np.nan)),
                "gross_credit_points": gross_credit_points,
                "net_credit_points": net_credit_points,
                "net_credit_rupees": net_credit_points * cfg.lot_size,
                "expiry_payoff_points": expiry_payoff_points,
                "pnl_points": pnl_points,
                "pnl_rupees_1_spread": pnl_points * cfg.lot_size,
                "breakeven": short_strike - net_credit_points,
                "full_loss": expiry_payoff_points >= cfg.spread_width - 1e-9,
                "win": pnl_points > 0,
            }
        )

    trades = pd.DataFrame(rows)
    if trades.empty:
        raise RuntimeError(f"No monthly trades generated for otm_pct={otm_pct}")
    return trades


def annualized_monthly_sharpe(monthly_returns: pd.Series) -> float:
    std = monthly_returns.std(ddof=0)
    if std == 0 or pd.isna(std):
        return np.nan
    return float(monthly_returns.mean() / std * np.sqrt(12.0))


def apply_variant(
    trades: pd.DataFrame,
    cfg: BacktestConfig,
    name: str,
    spreads: int,
    checks: list[Callable[[pd.Series], bool]],
) -> tuple[pd.DataFrame, dict]:
    out = trades.copy().reset_index(drop=True)
    active_spreads: list[int] = []
    skip_reasons: list[str] = []

    for _, row in out.iterrows():
        allowed = all(check(row) for check in checks)
        active_spreads.append(spreads if allowed else 0)
        skip_reasons.append("" if allowed else "filter_skip")

    out["active_spreads"] = active_spreads
    out["skip_reason"] = skip_reasons
    out["pnl_rupees"] = out["pnl_rupees_1_spread"] * out["active_spreads"]
    out["net_credit_rupees_total"] = out["net_credit_rupees"] * out["active_spreads"]

    expiry_dates = pd.to_datetime(out["expiry_date"])
    years = max(
        (expiry_dates.max() - pd.to_datetime(out["entry_date"]).min()).days / 365.25,
        1 / 365.25,
    )
    monthly_pnl = out.assign(expiry_date=expiry_dates).set_index("expiry_date")[
        "pnl_rupees"
    ].resample("ME").sum()
    monthly_returns = monthly_pnl / cfg.initial_treasury
    active = out[out["active_spreads"] > 0]
    curve = out["pnl_rupees"].cumsum()
    total = float(out["pnl_rupees"].sum())
    max_dd = max_drawdown(curve)

    summary = {
        "strategy": name,
        "otm_pct": float(out["otm_pct"].iloc[0]),
        "spreads": spreads,
        "start_date": str(out["entry_date"].iloc[0]),
        "end_date": str(out["expiry_date"].iloc[-1]),
        "months": int(len(out)),
        "active_trades": int((out["active_spreads"] > 0).sum()),
        "skipped_months": int((out["active_spreads"] == 0).sum()),
        "avg_days_held": float(out["days_held"].mean()),
        "total_pnl": total,
        "avg_monthly_pnl": total / (years * 12.0),
        "annualized_on_treasury": total / cfg.initial_treasury / years,
        "monthly_sharpe": annualized_monthly_sharpe(monthly_returns),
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
    }
    return out, summary


def write_report(summary: pd.DataFrame, cfg: BacktestConfig, source: pd.DataFrame) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    max_spreads = int(usable // cfg.current_margin_per_spread)
    display = summary.sort_values(["monthly_sharpe", "avg_monthly_pnl"], ascending=[False, False])

    rows = []
    for _, row in display.iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    str(row["strategy"]),
                    f"{row['otm_pct'] * 100:.1f}%",
                    str(int(row["active_trades"])),
                    fmt_inr(row["avg_credit_active"]),
                    fmt_inr(row["total_pnl"]),
                    fmt_inr(row["avg_monthly_pnl"]),
                    f"{row['monthly_sharpe']:.2f}" if pd.notna(row["monthly_sharpe"]) else "n/a",
                    fmt_inr(row["max_drawdown"]),
                    fmt_inr(row["worst_month"]),
                    fmt_pct(row["full_loss_rate_active"]),
                ]
            )
            + " |"
        )

    report = f"""# A27 NIFTY Monthly Put Spread Backtest

## Setup

- Strategy: NIFTY 100-point put credit spread held monthly-expiry to monthly-expiry.
- Expiry schedule: last Thursday until August 2025, last Tuesday from September 2025 onward.
- Treasury collateral: {fmt_inr(cfg.initial_treasury)} less {fmt_pct(cfg.treasury_haircut)} haircut = {fmt_inr(usable)} usable.
- Max-size assumption: {max_spreads} spreads using {fmt_inr(cfg.current_margin_per_spread)} margin per spread.
- Premium model: Black-Scholes using trailing 20-day realized-volatility proxy, 12% IV floor, 45% IV cap, less 2 NIFTY points friction. This is not historical option-chain replay.
- Source range: {source['date'].min().date().isoformat()} to {source['date'].max().date().isoformat()}.

## Results

| Strategy | OTM | Active trades | Avg credit | Total P&L | Avg monthly P&L | Monthly Sharpe | Max DD | Worst month | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Read

The exact 8% OTM monthly spread does not produce meaningful premium in this model. It mostly sits at zero or near-zero credit after friction, so the income case is weak even before taxes and slippage. The closer monthly strikes earn premium, but their drawdowns are materially larger and need explicit sizing/risk controls.
"""
    (OUTPUT_DIR / "report.md").write_text(report)


def main() -> None:
    cfg = BacktestConfig()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = add_indicator_features(load_nifty_history(cfg))

    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    max_spreads = int(usable // cfg.current_margin_per_spread)
    half_util_spreads = max(1, int((usable * 0.50) // cfg.current_margin_per_spread))

    filters: dict[str, list[Callable[[pd.Series], bool]]] = {
        "no_filter": [lambda row: True],
        "50dma_atr_calm": [
            lambda row: row["entry_close"] > row["ma_50"],
            lambda row: pd.notna(row["atr_pct_14_rank_252"])
            and row["atr_pct_14_rank_252"] <= 0.60,
        ],
    }

    variants: list[tuple[str, float, int, list[Callable[[pd.Series], bool]]]] = [
        ("exact_8pct_monthly_max", 0.08, max_spreads, filters["50dma_atr_calm"]),
        ("exact_8pct_monthly_half_util", 0.08, half_util_spreads, filters["50dma_atr_calm"]),
        ("reference_1pct_monthly_max", 0.01, max_spreads, filters["50dma_atr_calm"]),
        ("reference_2pct_monthly_max", 0.02, max_spreads, filters["50dma_atr_calm"]),
        ("reference_3pct_monthly_max", 0.03, max_spreads, filters["50dma_atr_calm"]),
        ("reference_5pct_monthly_max", 0.05, max_spreads, filters["50dma_atr_calm"]),
        ("unfiltered_8pct_monthly_max", 0.08, max_spreads, filters["no_filter"]),
    ]

    base_cache: dict[float, pd.DataFrame] = {}
    summaries: list[dict] = []
    for name, otm_pct, spreads, checks in variants:
        if otm_pct not in base_cache:
            base_cache[otm_pct] = run_monthly_base_trades(df, cfg, otm_pct)
        result, summary = apply_variant(base_cache[otm_pct], cfg, name, spreads, checks)
        result.to_csv(OUTPUT_DIR / f"{name}.csv", index=False)
        yearly = (
            result.assign(expiry_date=pd.to_datetime(result["expiry_date"]))
            .set_index("expiry_date")["pnl_rupees"]
            .resample("YE")
            .sum()
        )
        yearly.to_csv(OUTPUT_DIR / f"{name}_yearly_pnl.csv", header=["pnl_rupees"])
        summaries.append(summary)

    summary_df = pd.DataFrame(summaries)
    summary_df.to_csv(OUTPUT_DIR / "summary.csv", index=False)
    pd.Series(
        {
            **asdict(cfg),
            "source_rows": int(len(df)),
            "source_start": df["date"].min().date().isoformat(),
            "source_end": df["date"].max().date().isoformat(),
            "max_spreads": max_spreads,
            "half_util_spreads": half_util_spreads,
            "atr_calm_definition": "14-day ATR percent-of-price rank over trailing 252 sessions <= 60th percentile",
            "trend_definition": "entry close above 50-DMA",
        }
    ).to_json(OUTPUT_DIR / "metadata.json", indent=2)
    write_report(summary_df, cfg, df)

    cols = [
        "strategy",
        "otm_pct",
        "spreads",
        "active_trades",
        "total_pnl",
        "avg_monthly_pnl",
        "monthly_sharpe",
        "max_drawdown",
        "worst_month",
        "avg_credit_active",
        "zero_credit_rate_active",
        "full_loss_rate_active",
    ]
    print(summary_df[cols].sort_values(["monthly_sharpe", "avg_monthly_pnl"], ascending=[False, False]).to_string(index=False))
    print(f"\nWrote outputs to {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
