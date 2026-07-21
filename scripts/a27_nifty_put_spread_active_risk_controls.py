from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from a27_nifty_put_spread_backtest import (
    BacktestConfig,
    european_put_price,
    fmt_inr,
    fmt_pct,
    load_nifty_history,
    max_drawdown,
    previous_trading_day,
    scheduled_expiry_dates,
    strike_floor,
)


OUTPUT_DIR = Path("outputs/a27_nifty_put_spread_backtest/active_risk_controls")


@dataclass(frozen=True)
class ActiveRule:
    name: str
    otm_pct: float = 0.01
    width: float = 100.0
    spreads: int = 5
    entry_delay_trading_days: int = 0
    profit_take_fraction: float | None = None
    stop_debit_multiple: float | None = None
    exit_on_short_strike_breach: bool = False
    exit_on_breakeven_breach: bool = False
    exit_on_close_below_20dma: bool = False
    exit_on_close_below_50dma: bool = False
    extra_long_put_gap: float | None = None
    min_credit_points: float = 5.0
    exit_friction_points: float = 1.0


def strong_trend(row: pd.Series) -> bool:
    return bool(row["close"] > row["ma_100"] and row["ma_50"] > row["ma_100"])


def put_price(row: pd.Series, strike: float, expiry: pd.Timestamp, cfg: BacktestConfig) -> float:
    days = max((expiry - pd.Timestamp(row["date"])).days, 0)
    years = days / 365.0
    return european_put_price(
        float(row["close"]),
        float(strike),
        years,
        cfg.annual_risk_free_rate,
        float(row["iv_proxy"]),
    )


def package_debit(
    row: pd.Series,
    expiry: pd.Timestamp,
    short_strike: float,
    long_strike: float,
    hedge_strike: float | None,
    cfg: BacktestConfig,
) -> float:
    debit = put_price(row, short_strike, expiry, cfg) - put_price(row, long_strike, expiry, cfg)
    if hedge_strike is not None:
        debit -= put_price(row, hedge_strike, expiry, cfg)
    return float(debit)


def actual_expiry_dates(df: pd.DataFrame, cfg: BacktestConfig) -> list[pd.Timestamp]:
    trading_dates = pd.DatetimeIndex(df["date"])
    expiries = scheduled_expiry_dates(pd.Timestamp(cfg.start_date), df["date"].max())
    actual: list[pd.Timestamp] = []
    for expiry in expiries:
        dt = previous_trading_day(trading_dates, expiry)
        if dt is not None and (not actual or dt != actual[-1]):
            actual.append(dt)
    return actual


def run_active_rule(df: pd.DataFrame, cfg: BacktestConfig, rule: ActiveRule) -> pd.DataFrame:
    df = df.copy().reset_index(drop=True)
    by_date = df.set_index("date")
    date_to_idx = {pd.Timestamp(d): i for i, d in enumerate(df["date"])}
    expiries = actual_expiry_dates(df, cfg)
    rows: list[dict] = []

    for prev_expiry, expiry in zip(expiries[:-1], expiries[1:]):
        prev_idx = date_to_idx.get(pd.Timestamp(prev_expiry))
        expiry_idx = date_to_idx.get(pd.Timestamp(expiry))
        if prev_idx is None or expiry_idx is None:
            continue
        entry_idx = prev_idx + rule.entry_delay_trading_days
        if entry_idx >= expiry_idx:
            continue

        entry = df.iloc[entry_idx]
        if not strong_trend(entry):
            rows.append(
                {
                    "entry_date": pd.Timestamp(entry["date"]).date().isoformat(),
                    "expiry_date": pd.Timestamp(expiry).date().isoformat(),
                    "exit_date": pd.Timestamp(expiry).date().isoformat(),
                    "active_spreads": 0,
                    "pnl_rupees": 0.0,
                    "exit_reason": "strong_trend_filter_skip",
                    "days_held": 0,
                }
            )
            continue

        spot_entry = float(entry["close"])
        short_strike = strike_floor(spot_entry * (1.0 - rule.otm_pct), cfg.strike_step)
        long_strike = short_strike - rule.width
        hedge_strike = (
            long_strike - rule.extra_long_put_gap if rule.extra_long_put_gap is not None else None
        )

        gross_debit_entry = package_debit(
            entry, pd.Timestamp(expiry), short_strike, long_strike, hedge_strike, cfg
        )
        net_credit = max(gross_debit_entry - cfg.entry_friction_points, 0.0)
        if net_credit < rule.min_credit_points:
            rows.append(
                {
                    "entry_date": pd.Timestamp(entry["date"]).date().isoformat(),
                    "expiry_date": pd.Timestamp(expiry).date().isoformat(),
                    "exit_date": pd.Timestamp(expiry).date().isoformat(),
                    "active_spreads": 0,
                    "pnl_rupees": 0.0,
                    "exit_reason": "min_credit_skip",
                    "days_held": 0,
                    "net_credit_points": net_credit,
                }
            )
            continue

        breakeven = short_strike - net_credit
        exit_reason = "expiry"
        exit_date = pd.Timestamp(expiry)
        exit_debit = None
        days_held = max((pd.Timestamp(expiry) - pd.Timestamp(entry["date"])).days, 0)

        for idx in range(entry_idx + 1, expiry_idx + 1):
            row = df.iloc[idx]
            current_date = pd.Timestamp(row["date"])
            current_debit = package_debit(
                row, pd.Timestamp(expiry), short_strike, long_strike, hedge_strike, cfg
            )
            if current_date < pd.Timestamp(expiry):
                current_debit += rule.exit_friction_points

            reason = None
            if (
                rule.profit_take_fraction is not None
                and current_debit <= net_credit * (1.0 - rule.profit_take_fraction)
            ):
                reason = f"profit_{int(rule.profit_take_fraction * 100)}"
            if reason is None and (
                rule.stop_debit_multiple is not None
                and current_debit >= net_credit * rule.stop_debit_multiple
            ):
                reason = f"stop_{rule.stop_debit_multiple:g}x_credit"
            if reason is None and rule.exit_on_short_strike_breach and row["close"] <= short_strike:
                reason = "short_strike_breach"
            if reason is None and rule.exit_on_breakeven_breach and row["close"] <= breakeven:
                reason = "breakeven_breach"
            if reason is None and rule.exit_on_close_below_20dma and row["close"] < row["ma_20"]:
                reason = "close_below_20dma"
            if reason is None and rule.exit_on_close_below_50dma and row["close"] < row["ma_50"]:
                reason = "close_below_50dma"

            if reason is not None or current_date >= pd.Timestamp(expiry):
                exit_reason = reason or "expiry"
                exit_date = current_date
                exit_debit = current_debit if current_date < pd.Timestamp(expiry) else package_debit(
                    row, pd.Timestamp(expiry), short_strike, long_strike, hedge_strike, cfg
                )
                days_held = max((exit_date - pd.Timestamp(entry["date"])).days, 0)
                break

        if exit_debit is None:
            expiry_row = by_date.loc[pd.Timestamp(expiry)]
            exit_debit = package_debit(
                expiry_row, pd.Timestamp(expiry), short_strike, long_strike, hedge_strike, cfg
            )

        pnl_points = net_credit - float(exit_debit)
        rows.append(
            {
                "entry_date": pd.Timestamp(entry["date"]).date().isoformat(),
                "expiry_date": pd.Timestamp(expiry).date().isoformat(),
                "exit_date": exit_date.date().isoformat(),
                "active_spreads": rule.spreads,
                "entry_close": spot_entry,
                "exit_close": float(by_date.loc[exit_date]["close"]),
                "short_pe": short_strike,
                "long_pe": long_strike,
                "hedge_pe": hedge_strike if hedge_strike is not None else np.nan,
                "net_credit_points": net_credit,
                "exit_debit_points": float(exit_debit),
                "pnl_points_1_spread": pnl_points,
                "pnl_rupees": pnl_points * cfg.lot_size * rule.spreads,
                "exit_reason": exit_reason,
                "days_held": days_held,
                "breakeven": breakeven,
            }
        )

    return pd.DataFrame(rows)


def run_staggered_rule(
    df: pd.DataFrame,
    cfg: BacktestConfig,
    name: str,
    tranches: list[tuple[int, int]],
) -> pd.DataFrame:
    parts = []
    for delay, spreads in tranches:
        rule = ActiveRule(
            name=f"{name}_delay{delay}_{spreads}spreads",
            spreads=spreads,
            entry_delay_trading_days=delay,
        )
        part = run_active_rule(df, cfg, rule)
        part["tranche_delay"] = delay
        part["tranche_spreads"] = spreads
        parts.append(part)

    raw = pd.concat(parts, ignore_index=True)
    grouped_rows = []
    for expiry_date, group in raw.groupby("expiry_date"):
        active = group[group["active_spreads"] > 0]
        grouped_rows.append(
            {
                "entry_date": group["entry_date"].min(),
                "expiry_date": expiry_date,
                "exit_date": group["exit_date"].max(),
                "active_spreads": int(group["active_spreads"].sum()),
                "pnl_rupees": float(group["pnl_rupees"].sum()),
                "exit_reason": "staggered",
                "days_held": (
                    float(np.average(active["days_held"], weights=active["active_spreads"]))
                    if not active.empty and active["active_spreads"].sum() > 0
                    else 0.0
                ),
                "net_credit_points": (
                    float(np.average(active["net_credit_points"], weights=active["active_spreads"]))
                    if not active.empty
                    and "net_credit_points" in active
                    and active["active_spreads"].sum() > 0
                    else 0.0
                ),
            }
        )
    return pd.DataFrame(grouped_rows)


def summarize(trades: pd.DataFrame, cfg: BacktestConfig, rule: ActiveRule) -> dict:
    pnl = trades["pnl_rupees"]
    curve = pnl.cumsum()
    dates = pd.to_datetime(trades["expiry_date"])
    years = max((dates.max() - pd.to_datetime(trades["entry_date"]).min()).days / 365.25, 1 / 365.25)
    monthly = trades.assign(expiry_date=dates).set_index("expiry_date")["pnl_rupees"].resample("ME").sum()
    active = trades[trades["active_spreads"] > 0]
    reasons = Counter(active["exit_reason"]) if not active.empty else Counter()
    total = float(pnl.sum())
    dd = max_drawdown(curve)
    return {
        "strategy": rule.name,
        "spreads": rule.spreads,
        "entry_delay_days": rule.entry_delay_trading_days,
        "active_trades": int((trades["active_spreads"] > 0).sum()),
        "skipped_weeks": int((trades["active_spreads"] == 0).sum()),
        "avg_days_held": float(active["days_held"].mean()) if not active.empty else 0.0,
        "total_pnl": total,
        "avg_monthly_pnl": total / (years * 12.0),
        "annualized_on_treasury": total / cfg.initial_treasury / years,
        "max_drawdown": dd,
        "worst_week": float(pnl.min()),
        "worst_month": float(monthly.min()) if len(monthly) else 0.0,
        "positive_month_rate": float((monthly > 0).mean()) if len(monthly) else 0.0,
        "monthly_pnl_std": float(monthly.std(ddof=0)) if len(monthly) else 0.0,
        "avg_credit_points": float(active["net_credit_points"].mean()) if not active.empty else 0.0,
        "expiry_exits": reasons.get("expiry", 0),
        "profit_exits": sum(count for reason, count in reasons.items() if reason.startswith("profit_")),
        "stop_exits": sum(count for reason, count in reasons.items() if reason.startswith("stop_")),
        "breach_exits": reasons.get("short_strike_breach", 0) + reasons.get("breakeven_breach", 0),
        "trend_exits": reasons.get("close_below_20dma", 0) + reasons.get("close_below_50dma", 0),
    }


def rules() -> list[ActiveRule]:
    return [
        ActiveRule("hold_to_expiry_5"),
        ActiveRule("profit25", profit_take_fraction=0.25),
        ActiveRule("profit50", profit_take_fraction=0.50),
        ActiveRule("profit75", profit_take_fraction=0.75),
        ActiveRule("profit50_stop2x", profit_take_fraction=0.50, stop_debit_multiple=2.0),
        ActiveRule("profit50_stop3x", profit_take_fraction=0.50, stop_debit_multiple=3.0),
        ActiveRule("stop2x_only", stop_debit_multiple=2.0),
        ActiveRule("stop3x_only", stop_debit_multiple=3.0),
        ActiveRule("short_strike_breach_exit", exit_on_short_strike_breach=True),
        ActiveRule("breakeven_breach_exit", exit_on_breakeven_breach=True),
        ActiveRule("close_below_20dma_exit", exit_on_close_below_20dma=True),
        ActiveRule("close_below_50dma_exit", exit_on_close_below_50dma=True),
        ActiveRule("profit50_short_strike_exit", profit_take_fraction=0.50, exit_on_short_strike_breach=True),
        ActiveRule(
            "profit50_stop2x_short_strike",
            profit_take_fraction=0.50,
            stop_debit_multiple=2.0,
            exit_on_short_strike_breach=True,
        ),
        ActiveRule("entry_delay_1d", entry_delay_trading_days=1),
        ActiveRule("entry_delay_2d", entry_delay_trading_days=2),
        ActiveRule(
            "entry_delay_1d_profit50_stop2x",
            entry_delay_trading_days=1,
            profit_take_fraction=0.50,
            stop_debit_multiple=2.0,
        ),
        ActiveRule(
            "entry_delay_2d_profit50_stop2x",
            entry_delay_trading_days=2,
            profit_take_fraction=0.50,
            stop_debit_multiple=2.0,
        ),
        ActiveRule("extra_put_200_lower", extra_long_put_gap=200.0, min_credit_points=3.0),
        ActiveRule("extra_put_300_lower", extra_long_put_gap=300.0, min_credit_points=3.0),
        ActiveRule(
            "extra_put_100_profit50",
            extra_long_put_gap=100.0,
            profit_take_fraction=0.50,
            min_credit_points=1.0,
        ),
        ActiveRule(
            "extra_put_150_profit50",
            extra_long_put_gap=150.0,
            profit_take_fraction=0.50,
            min_credit_points=2.0,
        ),
        ActiveRule(
            "extra_put_200_profit50",
            extra_long_put_gap=200.0,
            profit_take_fraction=0.50,
            min_credit_points=3.0,
        ),
        ActiveRule(
            "extra_put_250_profit50",
            extra_long_put_gap=250.0,
            profit_take_fraction=0.50,
            min_credit_points=3.0,
        ),
        ActiveRule(
            "extra_put_150_profit50_stop4x",
            extra_long_put_gap=150.0,
            profit_take_fraction=0.50,
            stop_debit_multiple=4.0,
            min_credit_points=2.0,
        ),
        ActiveRule(
            "extra_put_100_profit50_stop4x",
            extra_long_put_gap=100.0,
            profit_take_fraction=0.50,
            stop_debit_multiple=4.0,
            min_credit_points=1.0,
        ),
        ActiveRule("farther_otm_1_5pct", otm_pct=0.015),
        ActiveRule("farther_otm_1_5pct_profit50_stop2x", otm_pct=0.015, profit_take_fraction=0.50, stop_debit_multiple=2.0),
    ]


def staggered_rules() -> list[tuple[str, list[tuple[int, int]]]]:
    return [
        ("stagger_2_2_1_d0_d1_d2", [(0, 2), (1, 2), (2, 1)]),
        ("stagger_1_2_2_d0_d1_d2", [(0, 1), (1, 2), (2, 2)]),
        ("stagger_2_3_d0_d2", [(0, 2), (2, 3)]),
        ("stagger_2_3_d1_d2", [(1, 2), (2, 3)]),
        ("stagger_1_1_3_d0_d1_d2", [(0, 1), (1, 1), (2, 3)]),
    ]


def write_report(summary: pd.DataFrame, cfg: BacktestConfig) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    display = summary.sort_values(["max_drawdown", "avg_monthly_pnl"], ascending=[False, False])
    rows = []
    for _, row in display.iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    str(row["strategy"]),
                    fmt_inr(row["avg_monthly_pnl"]),
                    fmt_inr(row["total_pnl"]),
                    fmt_inr(row["max_drawdown"]),
                    fmt_inr(row["worst_month"]),
                    fmt_inr(row["worst_week"]),
                    f"{row['avg_days_held']:.1f}",
                    str(int(row["profit_exits"])),
                    str(int(row["stop_exits"])),
                ]
            )
            + " |"
        )

    report = f"""# Active Risk Controls For Strong-Trend NIFTY Put Spreads

## Setup

- Entry filter fixed: NIFTY close above 100-DMA and 50-DMA above 100-DMA.
- Size fixed at 5 spreads unless the strategy explicitly changes structure.
- Treasury: {fmt_inr(cfg.initial_treasury)}
- Haircut: {fmt_pct(cfg.treasury_haircut)}
- Usable collateral: {fmt_inr(usable)}
- Model limitation: exits use daily close and modelled option values, not intraday option-chain fills.

## Results

| Strategy | Avg monthly P&L | Total P&L | Max drawdown | Worst month | Worst week | Avg days held | Profit exits | Stop exits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Read

Daily exit rules can reduce realized drawdown without simply reducing spread count. The cleanest non-sizing control in this model is an early profit-take rule. Stop-loss rules help worst-week risk, but they also cut the income engine and rely on execution quality.

Delayed entry reduces time in market, but the lower premium makes the trade less attractive unless paired with disciplined profit-taking.

Extra long tail puts reduce some crash exposure, but the extra premium drag is large for weekly trades.
"""
    (OUTPUT_DIR / "active_risk_control_report.md").write_text(report)


def main() -> None:
    cfg = BacktestConfig()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_nifty_history(cfg)
    summaries = []
    for rule in rules():
        trades = run_active_rule(df, cfg, rule)
        trades.to_csv(OUTPUT_DIR / f"{rule.name}.csv", index=False)
        summaries.append(summarize(trades, cfg, rule))
    for name, tranches in staggered_rules():
        trades = run_staggered_rule(df, cfg, name, tranches)
        trades.to_csv(OUTPUT_DIR / f"{name}.csv", index=False)
        summaries.append(summarize(trades, cfg, ActiveRule(name=name)))
    summary = pd.DataFrame(summaries)
    summary.to_csv(OUTPUT_DIR / "active_risk_control_summary.csv", index=False)
    pd.Series(asdict(cfg)).to_json(OUTPUT_DIR / "active_risk_control_metadata.json", indent=2)
    write_report(summary, cfg)
    print(
        summary.sort_values(["max_drawdown", "avg_monthly_pnl"], ascending=[False, False])[
            [
                "strategy",
                "active_trades",
                "avg_monthly_pnl",
                "total_pnl",
                "max_drawdown",
                "worst_month",
                "worst_week",
                "avg_days_held",
                "profit_exits",
                "stop_exits",
                "breach_exits",
                "trend_exits",
            ]
        ].to_string(index=False)
    )
    print(f"\nWrote outputs to {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
