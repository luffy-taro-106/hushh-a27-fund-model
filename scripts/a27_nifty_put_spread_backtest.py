from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass
from math import erf, exp, log, sqrt
from pathlib import Path
import urllib.request

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class BacktestConfig:
    data_url: str = (
        "https://raw.githubusercontent.com/kalilurrahman/"
        "NIFTY_50_STOCK_DATA/main/NIFTY50_stock_history.csv"
    )
    output_dir: str = "outputs/a27_nifty_put_spread_backtest"
    start_date: str = "2019-02-14"
    initial_treasury: float = 220_000.0
    treasury_haircut: float = 0.10
    lot_size: int = 65
    spread_width: float = 100.0
    strike_step: float = 50.0
    annual_risk_free_rate: float = 0.065
    iv_floor: float = 0.12
    iv_cap: float = 0.45
    realized_vol_window: int = 20
    realized_vol_multiplier: float = 1.05
    entry_friction_points: float = 2.0
    current_margin_per_spread: float = 37_200.0


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def european_put_price(spot: float, strike: float, years: float, rate: float, vol: float) -> float:
    if years <= 0 or vol <= 0:
        return max(strike - spot, 0.0)
    d1 = (log(spot / strike) + (rate + 0.5 * vol * vol) * years) / (vol * sqrt(years))
    d2 = d1 - vol * sqrt(years)
    return strike * exp(-rate * years) * norm_cdf(-d2) - spot * norm_cdf(-d1)


def max_drawdown(series: pd.Series) -> float:
    if series.empty:
        return 0.0
    running_max = series.cummax()
    drawdown = series - running_max
    return float(drawdown.min())


def rsi(series: pd.Series, window: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    avg_loss = loss.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def load_nifty_history(cfg: BacktestConfig) -> pd.DataFrame:
    out_dir = Path(cfg.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_path = out_dir / "nifty50_daily_source.csv"

    with urllib.request.urlopen(cfg.data_url, timeout=60) as response:
        raw_path.write_bytes(response.read())

    df = pd.read_csv(raw_path)
    required = {"Date", "Open", "High", "Low", "Close"}
    missing = required - set(df.columns)
    if missing:
        raise RuntimeError(f"NIFTY source missing columns: {sorted(missing)}")

    df = df[["Date", "Open", "High", "Low", "Close"]].copy()
    df["date"] = pd.to_datetime(df["Date"], errors="coerce")
    for col in ["Open", "High", "Low", "Close"]:
        df[col.lower()] = pd.to_numeric(df[col], errors="coerce")
    df = (
        df.dropna(subset=["date", "open", "high", "low", "close"])
        .drop_duplicates(subset=["date"])
        .sort_values("date")
        .reset_index(drop=True)
    )
    df["ret"] = df["close"].pct_change()
    df["ret_5d"] = df["close"].pct_change(5)
    df["ret_10d"] = df["close"].pct_change(10)
    df["ma_20"] = df["close"].rolling(20).mean()
    df["ma_50"] = df["close"].rolling(50).mean()
    df["ma_100"] = df["close"].rolling(100).mean()
    df["ma_200"] = df["close"].rolling(200).mean()
    df["drawdown_20"] = df["close"] / df["close"].rolling(20).max() - 1.0
    df["rsi_14"] = rsi(df["close"], 14)
    df["realized_vol"] = (
        df["ret"].rolling(cfg.realized_vol_window).std() * sqrt(252.0) * cfg.realized_vol_multiplier
    )
    df["iv_proxy"] = df["realized_vol"].clip(lower=cfg.iv_floor, upper=cfg.iv_cap).fillna(cfg.iv_floor)
    df["iv_change_5d"] = df["iv_proxy"].pct_change(5).replace([np.inf, -np.inf], np.nan)
    return df


def scheduled_expiry_dates(start: pd.Timestamp, end: pd.Timestamp) -> list[pd.Timestamp]:
    # NIFTY weekly options launched in Feb 2019. Before Sep 2025, weekly expiry was Thursday;
    # for contracts expiring on/after Sep 1, 2025, NSE moved expiry to Tuesday.
    thursdays = pd.date_range(start=start, end=min(end, pd.Timestamp("2025-08-31")), freq="W-THU")
    tuesdays = pd.date_range(start=max(start, pd.Timestamp("2025-09-01")), end=end, freq="W-TUE")
    return sorted(list(thursdays) + list(tuesdays))


def previous_trading_day(trading_dates: pd.DatetimeIndex, target: pd.Timestamp) -> pd.Timestamp | None:
    idx = trading_dates.searchsorted(target, side="right") - 1
    if idx < 0:
        return None
    return pd.Timestamp(trading_dates[idx])


def strike_floor(value: float, step: float) -> float:
    return float(np.floor(value / step) * step)


def run_strategy(df: pd.DataFrame, cfg: BacktestConfig, otm_pct: float) -> tuple[pd.DataFrame, dict]:
    trading_dates = pd.DatetimeIndex(df["date"])
    by_date = df.set_index("date")
    expiries = scheduled_expiry_dates(pd.Timestamp(cfg.start_date), df["date"].max())
    actual_expiries: list[pd.Timestamp] = []
    for expiry in expiries:
        actual = previous_trading_day(trading_dates, expiry)
        if actual is not None and (not actual_expiries or actual != actual_expiries[-1]):
            actual_expiries.append(actual)

    rows: list[dict] = []
    for entry_date, expiry_date in zip(actual_expiries[:-1], actual_expiries[1:]):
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
        pnl_rupees = pnl_points * cfg.lot_size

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
                "iv_change_5d": float(entry.get("iv_change_5d", np.nan)),
                "ret_5d": float(entry.get("ret_5d", np.nan)),
                "ret_10d": float(entry.get("ret_10d", np.nan)),
                "ma_20": float(entry.get("ma_20", np.nan)),
                "ma_50": float(entry.get("ma_50", np.nan)),
                "ma_100": float(entry.get("ma_100", np.nan)),
                "ma_200": float(entry.get("ma_200", np.nan)),
                "drawdown_20": float(entry.get("drawdown_20", np.nan)),
                "rsi_14": float(entry.get("rsi_14", np.nan)),
                "gross_credit_points": gross_credit_points,
                "net_credit_points": net_credit_points,
                "net_credit_rupees": net_credit_points * cfg.lot_size,
                "expiry_payoff_points": expiry_payoff_points,
                "pnl_points": pnl_points,
                "pnl_rupees_1_spread": pnl_rupees,
                "breakeven": short_strike - net_credit_points,
                "full_loss": expiry_payoff_points >= cfg.spread_width - 1e-9,
                "win": pnl_rupees > 0,
            }
        )

    trades = pd.DataFrame(rows)
    if trades.empty:
        raise RuntimeError(f"No trades generated for otm_pct={otm_pct}")

    collateral_after_haircut = cfg.initial_treasury * (1.0 - cfg.treasury_haircut)
    max_spreads_by_margin = int(collateral_after_haircut // cfg.current_margin_per_spread)
    curve = trades["pnl_rupees_1_spread"].cumsum()
    years = max(
        (
            pd.Timestamp(trades["expiry_date"].iloc[-1])
            - pd.Timestamp(trades["entry_date"].iloc[0])
        ).days
        / 365.25,
        1 / 365.25,
    )
    summary = {
        "otm_pct": otm_pct,
        "start_date": trades["entry_date"].iloc[0],
        "end_date": trades["expiry_date"].iloc[-1],
        "trades": int(len(trades)),
        "win_rate": float(trades["win"].mean()),
        "full_loss_count": int(trades["full_loss"].sum()),
        "full_loss_rate": float(trades["full_loss"].mean()),
        "avg_net_credit_points": float(trades["net_credit_points"].mean()),
        "avg_net_credit_rupees": float(trades["net_credit_rupees"].mean()),
        "total_pnl_1_spread": float(trades["pnl_rupees_1_spread"].sum()),
        "avg_pnl_per_trade_1_spread": float(trades["pnl_rupees_1_spread"].mean()),
        "worst_trade_1_spread": float(trades["pnl_rupees_1_spread"].min()),
        "best_trade_1_spread": float(trades["pnl_rupees_1_spread"].max()),
        "max_drawdown_1_spread": max_drawdown(curve),
        "years": years,
        "initial_treasury": cfg.initial_treasury,
        "treasury_haircut": cfg.treasury_haircut,
        "usable_collateral": collateral_after_haircut,
        "current_margin_per_spread": cfg.current_margin_per_spread,
        "max_spreads_by_margin": max_spreads_by_margin,
        "margin_at_max_spreads": max_spreads_by_margin * cfg.current_margin_per_spread,
    }
    for spreads in [1, 2, max_spreads_by_margin]:
        if spreads <= 0:
            continue
        prefix = f"{spreads}_spread"
        scaled_curve = trades["pnl_rupees_1_spread"].cumsum() * spreads
        total = float(trades["pnl_rupees_1_spread"].sum() * spreads)
        summary[f"{prefix}_total_pnl"] = total
        summary[f"{prefix}_avg_monthly_pnl"] = total / (years * 12.0)
        summary[f"{prefix}_annualized_on_treasury"] = total / cfg.initial_treasury / years
        summary[f"{prefix}_max_drawdown"] = max_drawdown(scaled_curve)
        summary[f"{prefix}_margin_used"] = spreads * cfg.current_margin_per_spread
        summary[f"{prefix}_collateral_utilization"] = (
            spreads * cfg.current_margin_per_spread / collateral_after_haircut
        )
    return trades, summary


def summarize_trade_frame(
    trades: pd.DataFrame,
    cfg: BacktestConfig,
    label: str,
    otm_pct: float,
    spreads: int,
) -> dict:
    if trades.empty:
        raise RuntimeError(f"No rows to summarize for {label}")

    pnl_col = f"pnl_rupees_{spreads}_spreads"
    credit_col = f"net_credit_rupees_{spreads}_spreads"
    trades = trades.copy()
    trades[pnl_col] = trades["pnl_rupees_1_spread"] * trades["active_spreads"]
    trades[credit_col] = trades["net_credit_rupees"] * trades["active_spreads"]
    active = trades[trades["active_spreads"] > 0].copy()

    curve = trades[pnl_col].cumsum()
    expiry_dates = pd.to_datetime(trades["expiry_date"])
    years = max((expiry_dates.max() - pd.to_datetime(trades["entry_date"]).min()).days / 365.25, 1 / 365.25)
    monthly = (
        trades.assign(expiry_date=expiry_dates)
        .set_index("expiry_date")[pnl_col]
        .resample("ME")
        .sum()
    )
    total_pnl = float(trades[pnl_col].sum())
    active_trade_count = int((trades["active_spreads"] > 0).sum())
    win_rate = float(active["win"].mean()) if active_trade_count else 0.0
    full_loss_rate = float(active["full_loss"].mean()) if active_trade_count else 0.0
    avg_credit = float(active[credit_col].mean()) if active_trade_count else 0.0
    worst_trade = float(active[pnl_col].min()) if active_trade_count else 0.0
    best_trade = float(active[pnl_col].max()) if active_trade_count else 0.0
    max_dd = max_drawdown(curve)
    monthly_std = float(monthly.std(ddof=0)) if len(monthly) else 0.0

    return {
        "strategy": label,
        "otm_pct": otm_pct,
        "start_date": str(trades["entry_date"].iloc[0]),
        "end_date": str(trades["expiry_date"].iloc[-1]),
        "weeks": int(len(trades)),
        "active_trades": active_trade_count,
        "skipped_weeks": int(len(trades) - active_trade_count),
        "trade_rate": active_trade_count / len(trades),
        "active_spreads": spreads,
        "margin_used_when_active": spreads * cfg.current_margin_per_spread,
        "collateral_utilization_when_active": (
            spreads * cfg.current_margin_per_spread
            / (cfg.initial_treasury * (1 - cfg.treasury_haircut))
        ),
        "total_pnl": total_pnl,
        "avg_monthly_pnl": total_pnl / (years * 12.0),
        "annualized_on_treasury": total_pnl / cfg.initial_treasury / years,
        "max_drawdown": max_dd,
        "pnl_to_abs_drawdown": total_pnl / abs(max_dd) if max_dd < 0 else np.nan,
        "win_rate": win_rate,
        "full_loss_rate": full_loss_rate,
        "avg_credit": avg_credit,
        "worst_trade": worst_trade,
        "best_trade": best_trade,
        "positive_month_rate": float((monthly > 0).mean()) if len(monthly) else 0.0,
        "worst_month": float(monthly.min()) if len(monthly) else 0.0,
        "monthly_pnl_std": monthly_std,
        "monthly_stability_score": (
            float(monthly.mean() / monthly_std) if monthly_std > 0 else np.nan
        ),
    }


def _passes(row: pd.Series, checks: list[Callable[[pd.Series], bool]]) -> bool:
    return all(check(row) for check in checks)


def apply_filtered_strategy(
    trades: pd.DataFrame,
    cfg: BacktestConfig,
    label: str,
    otm_pct: float,
    checks: list[Callable[[pd.Series], bool]],
    cooldown_weeks_after_loss: int = 0,
    cooldown_loss_threshold_1_spread: float = -4_000.0,
) -> tuple[pd.DataFrame, dict]:
    collateral_after_haircut = cfg.initial_treasury * (1.0 - cfg.treasury_haircut)
    max_spreads = int(collateral_after_haircut // cfg.current_margin_per_spread)
    filtered = trades.copy().reset_index(drop=True)
    filtered["filter_pass"] = False
    filtered["active_spreads"] = 0
    filtered["skip_reason"] = "filter"
    cooldown = 0

    for idx, row in filtered.iterrows():
        if cooldown > 0:
            filtered.at[idx, "skip_reason"] = "cooldown"
            cooldown -= 1
            continue
        if not _passes(row, checks):
            continue

        filtered.at[idx, "filter_pass"] = True
        filtered.at[idx, "active_spreads"] = max_spreads
        filtered.at[idx, "skip_reason"] = ""
        if (
            cooldown_weeks_after_loss > 0
            and row["pnl_rupees_1_spread"] <= cooldown_loss_threshold_1_spread
        ):
            cooldown = cooldown_weeks_after_loss

    summary = summarize_trade_frame(filtered, cfg, label, otm_pct, max_spreads)
    return filtered, summary


def build_filter_variants() -> list[dict]:
    return [
        {
            "label": "baseline_max_lots",
            "checks": [lambda row: True],
            "cooldown": 0,
        },
        {
            "label": "trend_close_gt_50dma",
            "checks": [lambda row: row["entry_close"] > row["ma_50"]],
            "cooldown": 0,
        },
        {
            "label": "trend_close_gt_100dma",
            "checks": [lambda row: row["entry_close"] > row["ma_100"]],
            "cooldown": 0,
        },
        {
            "label": "trend_close_gt_200dma",
            "checks": [lambda row: row["entry_close"] > row["ma_200"]],
            "cooldown": 0,
        },
        {
            "label": "trend_100_damage",
            "checks": [
                lambda row: row["entry_close"] > row["ma_100"],
                lambda row: row["ret_5d"] >= -0.025,
                lambda row: row["drawdown_20"] >= -0.04,
            ],
            "cooldown": 0,
        },
        {
            "label": "strong_trend_price100_50gt100",
            "checks": [
                lambda row: row["entry_close"] > row["ma_100"],
                lambda row: row["ma_50"] > row["ma_100"],
            ],
            "cooldown": 0,
        },
        {
            "label": "rsi_gt_45",
            "checks": [lambda row: row["rsi_14"] >= 45.0],
            "cooldown": 0,
        },
        {
            "label": "rsi_gt_50",
            "checks": [lambda row: row["rsi_14"] >= 50.0],
            "cooldown": 0,
        },
        {
            "label": "rsi_gt_55",
            "checks": [lambda row: row["rsi_14"] >= 55.0],
            "cooldown": 0,
        },
        {
            "label": "rsi_45_to_70",
            "checks": [
                lambda row: row["rsi_14"] >= 45.0,
                lambda row: row["rsi_14"] <= 70.0,
            ],
            "cooldown": 0,
        },
        {
            "label": "rsi_50_to_70",
            "checks": [
                lambda row: row["rsi_14"] >= 50.0,
                lambda row: row["rsi_14"] <= 70.0,
            ],
            "cooldown": 0,
        },
        {
            "label": "trend_100_rsi_gt_50",
            "checks": [
                lambda row: row["entry_close"] > row["ma_100"],
                lambda row: row["rsi_14"] >= 50.0,
            ],
            "cooldown": 0,
        },
        {
            "label": "strong_trend_rsi_gt_50",
            "checks": [
                lambda row: row["entry_close"] > row["ma_100"],
                lambda row: row["ma_50"] > row["ma_100"],
                lambda row: row["rsi_14"] >= 50.0,
            ],
            "cooldown": 0,
        },
        {
            "label": "strong_trend_rsi_45_to_70",
            "checks": [
                lambda row: row["entry_close"] > row["ma_100"],
                lambda row: row["ma_50"] > row["ma_100"],
                lambda row: row["rsi_14"] >= 45.0,
                lambda row: row["rsi_14"] <= 70.0,
            ],
            "cooldown": 0,
        },
        {
            "label": "trend_100_damage_rsi_gt_50",
            "checks": [
                lambda row: row["entry_close"] > row["ma_100"],
                lambda row: row["ret_5d"] >= -0.025,
                lambda row: row["drawdown_20"] >= -0.04,
                lambda row: row["rsi_14"] >= 50.0,
            ],
            "cooldown": 0,
        },
        {
            "label": "no_recent_damage",
            "checks": [
                lambda row: row["ret_5d"] >= -0.025,
                lambda row: row["drawdown_20"] >= -0.04,
            ],
            "cooldown": 0,
        },
        {
            "label": "volatility_cap",
            "checks": [
                lambda row: row["iv_proxy"] <= 0.25,
                lambda row: pd.isna(row["iv_change_5d"]) or row["iv_change_5d"] <= 0.35,
            ],
            "cooldown": 0,
        },
        {
            "label": "premium_floor_10pts",
            "checks": [lambda row: row["net_credit_points"] >= 10.0],
            "cooldown": 0,
        },
        {
            "label": "trend_damage",
            "checks": [
                lambda row: row["entry_close"] > row["ma_50"],
                lambda row: row["ret_5d"] >= -0.025,
                lambda row: row["drawdown_20"] >= -0.04,
            ],
            "cooldown": 0,
        },
        {
            "label": "trend_damage_premium",
            "checks": [
                lambda row: row["entry_close"] > row["ma_50"],
                lambda row: row["ret_5d"] >= -0.025,
                lambda row: row["drawdown_20"] >= -0.04,
                lambda row: row["net_credit_points"] >= 10.0,
            ],
            "cooldown": 0,
        },
        {
            "label": "trend_damage_premium_cooldown",
            "checks": [
                lambda row: row["entry_close"] > row["ma_50"],
                lambda row: row["ret_5d"] >= -0.025,
                lambda row: row["drawdown_20"] >= -0.04,
                lambda row: row["net_credit_points"] >= 10.0,
            ],
            "cooldown": 2,
        },
        {
            "label": "quality_combo",
            "checks": [
                lambda row: row["entry_close"] > row["ma_50"],
                lambda row: row["ret_5d"] >= -0.025,
                lambda row: row["drawdown_20"] >= -0.04,
                lambda row: row["iv_proxy"] <= 0.30,
                lambda row: row["net_credit_points"] >= 10.0,
            ],
            "cooldown": 2,
        },
        {
            "label": "conservative_combo",
            "checks": [
                lambda row: row["entry_close"] > row["ma_100"],
                lambda row: row["ret_5d"] >= -0.02,
                lambda row: row["drawdown_20"] >= -0.03,
                lambda row: row["iv_proxy"] <= 0.25,
                lambda row: row["net_credit_points"] >= 10.0,
            ],
            "cooldown": 2,
        },
    ]


def main() -> None:
    cfg = BacktestConfig()
    out_dir = Path(cfg.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = load_nifty_history(cfg)
    summaries: list[dict] = []
    base_100bp_trades: pd.DataFrame | None = None
    for otm_pct in [0.005, 0.01, 0.015, 0.02]:
        trades, summary = run_strategy(df, cfg, otm_pct)
        trades.to_csv(out_dir / f"trades_{int(otm_pct * 10000):03d}bp_otm.csv", index=False)
        if abs(otm_pct - 0.01) < 1e-12:
            base_100bp_trades = trades.copy()
        summaries.append(summary)

    summary_df = pd.DataFrame(summaries)
    summary_df.to_csv(out_dir / "summary.csv", index=False)

    if base_100bp_trades is None:
        raise RuntimeError("Missing 100bp OTM base trade set")
    filter_summaries: list[dict] = []
    filter_dir = out_dir / "filtered"
    filter_dir.mkdir(parents=True, exist_ok=True)
    for variant in build_filter_variants():
        filtered_trades, filtered_summary = apply_filtered_strategy(
            base_100bp_trades,
            cfg,
            label=variant["label"],
            otm_pct=0.01,
            checks=variant["checks"],
            cooldown_weeks_after_loss=variant["cooldown"],
        )
        filtered_trades.to_csv(filter_dir / f"{variant['label']}.csv", index=False)
        filter_summaries.append(filtered_summary)
    filter_summary_df = pd.DataFrame(filter_summaries)
    filter_summary_df.to_csv(filter_dir / "filtered_summary.csv", index=False)

    metadata = {
        **asdict(cfg),
        "source_rows": int(len(df)),
        "source_start": df["date"].min().date().isoformat(),
        "source_end": df["date"].max().date().isoformat(),
        "notes": (
            "Premium is modelled with European Black-Scholes using trailing 20-day realized "
            "volatility floored at 12%, less 2 index points friction. This is a spread payoff "
            "backtest, not historical option-chain replay."
        ),
    }
    pd.Series(metadata).to_json(out_dir / "metadata.json", indent=2)
    write_report(out_dir, summary_df, cfg, metadata)
    write_filtered_report(filter_dir, filter_summary_df, cfg)

    print(summary_df.to_string(index=False))
    print("\nFiltered 100bp OTM variants at max lots")
    cols = [
        "strategy",
        "active_trades",
        "skipped_weeks",
        "total_pnl",
        "avg_monthly_pnl",
        "annualized_on_treasury",
        "max_drawdown",
        "worst_month",
        "positive_month_rate",
        "full_loss_rate",
    ]
    print(filter_summary_df[cols].sort_values("max_drawdown", ascending=False).to_string(index=False))
    print(f"\nWrote outputs to {out_dir.resolve()}")


def fmt_inr(value: float) -> str:
    sign = "-" if value < 0 else ""
    value = abs(float(value))
    return f"{sign}Rs {value:,.0f}"


def fmt_pct(value: float) -> str:
    return f"{float(value) * 100:.1f}%"


def write_report(
    out_dir: Path, summary_df: pd.DataFrame, cfg: BacktestConfig, metadata: dict
) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    max_spreads = int(usable // cfg.current_margin_per_spread)
    base = summary_df.loc[summary_df["otm_pct"].sub(0.01).abs().idxmin()]

    rows = []
    for _, row in summary_df.iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    f"{row['otm_pct'] * 100:.1f}%",
                    str(int(row["trades"])),
                    fmt_pct(row["win_rate"]),
                    fmt_inr(row["avg_net_credit_rupees"]),
                    fmt_inr(row["total_pnl_1_spread"]),
                    fmt_inr(row["1_spread_avg_monthly_pnl"]),
                    fmt_inr(row["max_drawdown_1_spread"]),
                ]
            )
            + " |"
        )

    sizing = []
    for spreads in [1, 2, max_spreads]:
        prefix = f"{spreads}_spread"
        sizing.append(
            "| "
            + " | ".join(
                [
                    str(spreads),
                    fmt_inr(base[f"{prefix}_margin_used"]),
                    fmt_pct(base[f"{prefix}_collateral_utilization"]),
                    fmt_inr(base[f"{prefix}_total_pnl"]),
                    fmt_inr(base[f"{prefix}_avg_monthly_pnl"]),
                    fmt_pct(base[f"{prefix}_annualized_on_treasury"]),
                    fmt_inr(base[f"{prefix}_max_drawdown"]),
                ]
            )
            + " |"
        )

    report = f"""# A27 NIFTY Put Spread Backtest

## Setup

- Strategy: weekly NIFTY 100-point put credit spread.
- Base rule: short PE about 1.0% below NIFTY close; buy PE 100 points lower.
- Holding period: entry at previous expiry close, exit at next expiry close.
- Data range used for trades: {base['start_date']} to {base['end_date']}.
- Treasury collateral: {fmt_inr(cfg.initial_treasury)} less {fmt_pct(cfg.treasury_haircut)} haircut = {fmt_inr(usable)} usable collateral.
- Current margin assumption: {fmt_inr(cfg.current_margin_per_spread)} per 100-point spread; max by treasury collateral = {max_spreads} spreads.
- Premium model: Black-Scholes with trailing 20-day realized volatility proxy, 12% IV floor, 45% IV cap, less 2 NIFTY points entry friction. This is not a historical option-chain replay.

## Strike Sensitivity, 1 Spread

| Short strike distance | Trades | Win rate | Avg credit | Total P&L | Avg monthly P&L | Max drawdown |
|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Base 1.0% OTM Sizing

| Spreads | Margin used | Collateral use | Total P&L | Avg monthly P&L | Annualized on treasury | Max drawdown |
|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(sizing)}

## Read

The 1.0% OTM spread was the best balance in this test: enough credit to absorb normal down weeks, but not as close to spot as the 0.5% OTM version. Using all available collateral produced the highest profit, but the drawdown was too large for a Rs 2.2 lakh treasury sleeve. The practical starting size is 1 spread; 2 spreads is already a materially more aggressive test.

## Files

- `summary.csv`: scenario-level results.
- `trades_100bp_otm.csv`: base 1.0% OTM trade log.
- `metadata.json`: exact model assumptions.
- Source data cache: `nifty50_daily_source.csv`.

Source data URL: {metadata['data_url']}
"""
    (out_dir / "report.md").write_text(report)


def write_filtered_report(out_dir: Path, summary_df: pd.DataFrame, cfg: BacktestConfig) -> None:
    usable = cfg.initial_treasury * (1 - cfg.treasury_haircut)
    max_spreads = int(usable // cfg.current_margin_per_spread)
    display = summary_df.sort_values(
        ["max_drawdown", "avg_monthly_pnl"], ascending=[False, False]
    )

    rows = []
    for _, row in display.iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    str(row["strategy"]),
                    str(int(row["active_trades"])),
                    str(int(row["skipped_weeks"])),
                    fmt_inr(row["avg_monthly_pnl"]),
                    fmt_inr(row["total_pnl"]),
                    fmt_inr(row["max_drawdown"]),
                    fmt_inr(row["worst_month"]),
                    fmt_pct(row["positive_month_rate"]),
                    fmt_pct(row["full_loss_rate"]),
                ]
            )
            + " |"
        )

    best_stability = summary_df.sort_values(
        ["max_drawdown", "avg_monthly_pnl"], ascending=[False, False]
    ).iloc[0]
    baseline_monthly = float(
        summary_df.loc[
            summary_df["strategy"].eq("baseline_max_lots"), "avg_monthly_pnl"
        ].iloc[0]
    )
    best_balance = summary_df[
        (summary_df["avg_monthly_pnl"] >= baseline_monthly)
        & (summary_df["strategy"] != "baseline_max_lots")
    ].sort_values(["max_drawdown", "monthly_pnl_std"], ascending=[False, True])
    recommended = best_balance.iloc[0] if not best_balance.empty else best_stability

    report = f"""# Filtered NIFTY Put Spread Backtest

## Objective

Reduce drawdown and make option income less dependent on selling every week. All variants use the same base trade as the prior test: 1.0% OTM NIFTY 100-point put credit spread. When a filter allows trading, the model sells the maximum size allowed by collateral: {max_spreads} spreads.

## Collateral

- Treasury: {fmt_inr(cfg.initial_treasury)}
- Haircut: {fmt_pct(cfg.treasury_haircut)}
- Usable collateral: {fmt_inr(usable)}
- Margin assumption per spread: {fmt_inr(cfg.current_margin_per_spread)}
- Max active spreads: {max_spreads}

## Filter Results

| Strategy | Active trades | Skipped weeks | Avg monthly P&L | Total P&L | Max drawdown | Worst month | Positive months | Full-loss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Recommended Filter

Use `{recommended['strategy']}` as the first filtered version. It produced {fmt_inr(recommended['avg_monthly_pnl'])} average monthly P&L with {fmt_inr(recommended['max_drawdown'])} max drawdown at max sizing.

The strictest drawdown result was `{best_stability['strategy']}`. The recommendation prefers a filter that keeps at least the baseline average monthly P&L while reducing drawdown.

## Filter Definitions

- `trend_close_gt_50dma`: trade only when NIFTY closes above its 50-day moving average.
- `trend_close_gt_100dma`: trade only when NIFTY closes above its 100-day moving average.
- `trend_close_gt_200dma`: trade only when NIFTY closes above its 200-day moving average.
- `trend_100_damage`: 100-DMA trend plus recent-damage filter.
- `strong_trend_price100_50gt100`: trade only when NIFTY closes above its 100-DMA and the 50-DMA is above the 100-DMA.
- `rsi_gt_45`, `rsi_gt_50`, `rsi_gt_55`: trade only when 14-day RSI is above the threshold.
- `rsi_45_to_70`, `rsi_50_to_70`: trade only when RSI is constructive but not overheated.
- `trend_100_rsi_gt_50`, `strong_trend_rsi_gt_50`, `strong_trend_rsi_45_to_70`, `trend_100_damage_rsi_gt_50`: RSI combined with trend and damage filters.
- `no_recent_damage`: skip if 5-day return is below -2.5% or 20-day drawdown is worse than -4%.
- `volatility_cap`: skip if volatility proxy is above 25% or has jumped more than 35% in five sessions.
- `premium_floor_10pts`: trade only if modelled spread credit is at least 10 NIFTY points.
- `trend_damage`: 50-DMA trend plus recent-damage filter.
- `trend_damage_premium`: trend, damage, and minimum premium.
- `trend_damage_premium_cooldown`: same as above, then skip two weeks after a large losing week.
- `quality_combo`: trend, damage, IV cap at 30%, minimum premium, and two-week cooldown.
- `conservative_combo`: 100-DMA trend, tighter damage filter, IV cap at 25%, minimum premium, and two-week cooldown.
"""
    (out_dir / "filtered_report.md").write_text(report)


if __name__ == "__main__":
    main()
