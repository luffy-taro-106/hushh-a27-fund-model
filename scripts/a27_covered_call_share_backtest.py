from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.a27_rsi_wall_backtest import A27, BacktestConfig, max_drawdown


@dataclass
class CoveredCallShareConfig:
    feature_panel_path: str = "outputs/a27_rsi_sell_the_wall_backtest/feature_panel.pkl"
    output_dir: str = "outputs/a27_covered_call_share_backtest"
    symbols: tuple[str, ...] = tuple(A27)
    initial_capital_per_stock: float = 1_000_000.0
    call_coverage_fraction: float = 0.30
    premium_haircut: float = 0.02
    rsi_call_entry: float = 65.0
    min_premium_pct_of_spot: float = 0.001
    reinvest_premium_immediately: bool = True
    reinvest_assignment_cash: bool = True


def _buy_shares_with_cash(cash: float, spot: float) -> tuple[int, float]:
    if not np.isfinite(cash) or not np.isfinite(spot) or spot <= 0:
        return 0, cash
    shares = int(cash // spot)
    return shares, cash - shares * spot


def _select_call(row: pd.Series, strike_mode: str) -> tuple[float, float, float] | None:
    prefix = "call_wall" if strike_mode == "wall" else "call_fixed"
    strike = row.get(f"{prefix}_strike")
    premium = row.get(f"{prefix}_premium")
    distance = row.get(f"{prefix}_distance_pct")
    if pd.isna(strike) or pd.isna(premium) or pd.isna(distance):
        return None
    return float(strike), float(premium), float(distance)


def backtest_symbol_covered_calls(
    panel: pd.DataFrame,
    symbol: str,
    cfg: CoveredCallShareConfig,
    signal_mode: str = "rsi",
    strike_mode: str = "wall",
) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    if signal_mode not in {"rsi", "always"}:
        raise ValueError("signal_mode must be 'rsi' or 'always'")
    if strike_mode not in {"wall", "fixed"}:
        raise ValueError("strike_mode must be 'wall' or 'fixed'")

    df = panel[panel["symbol"].eq(symbol)].copy().sort_values("date").reset_index(drop=True)
    if df.empty:
        return {"symbol": symbol, "status": "no_price_data"}, pd.DataFrame(), pd.DataFrame()

    first_spot = float(df["close"].iloc[0])
    shares, cash = _buy_shares_with_cash(cfg.initial_capital_per_stock, first_spot)
    if shares <= 0:
        return {"symbol": symbol, "status": "no_initial_shares"}, pd.DataFrame(), pd.DataFrame()

    initial_shares = shares
    initial_nav = shares * first_spot + cash
    peak_shares = shares
    min_shares = shares
    share_breach_days = 0
    share_down_days = 0
    open_call: dict | None = None
    trades: list[dict] = []
    curve: list[dict] = []

    for _, row in df.iterrows():
        dt = pd.Timestamp(row["date"])
        spot = float(row["close"])

        if open_call is not None and dt >= pd.Timestamp(open_call["expiry"]):
            assigned = spot > open_call["strike"]
            shares_before_expiry = shares
            assignment_cash = 0.0
            intrinsic = max(spot - open_call["strike"], 0.0)
            if assigned:
                called = min(open_call["covered_shares"], shares)
                shares -= called
                assignment_cash = called * open_call["strike"]
                cash += assignment_cash
                if cfg.reinvest_assignment_cash:
                    bought, cash = _buy_shares_with_cash(cash, spot)
                    shares += bought
            trade = dict(open_call)
            trade.update(
                {
                    "exit_date": dt,
                    "exit_spot": spot,
                    "assigned": assigned,
                    "intrinsic": intrinsic,
                    "shares_before_expiry": shares_before_expiry,
                    "shares_after_expiry": shares,
                    "assignment_cash": assignment_cash,
                    "share_delta_from_expiry": shares - shares_before_expiry,
                }
            )
            trades.append(trade)
            open_call = None

        can_sell = open_call is None and shares > 0 and pd.notna(row.get("expiry"))
        if can_sell and signal_mode == "rsi":
            can_sell = float(row.get("rsi", 50)) >= cfg.rsi_call_entry

        if can_sell:
            call = _select_call(row, strike_mode)
            if call is not None:
                strike, premium, distance = call
                if premium >= cfg.min_premium_pct_of_spot * spot:
                    covered_shares = int(shares * cfg.call_coverage_fraction)
                    if covered_shares > 0:
                        premium_net = premium * (1 - cfg.premium_haircut)
                        premium_cash = premium_net * covered_shares
                        cash += premium_cash
                        shares_before_premium_buy = shares
                        premium_bought_shares = 0
                        if cfg.reinvest_premium_immediately:
                            premium_bought_shares, cash = _buy_shares_with_cash(cash, spot)
                            shares += premium_bought_shares
                        open_call = {
                            "symbol": symbol,
                            "signal_mode": signal_mode,
                            "strike_mode": strike_mode,
                            "entry_date": dt,
                            "expiry": pd.Timestamp(row["expiry"]),
                            "entry_spot": spot,
                            "strike": strike,
                            "premium": premium,
                            "premium_net": premium_net,
                            "premium_cash": premium_cash,
                            "distance_pct": distance,
                            "rsi": float(row.get("rsi", np.nan)),
                            "oi": float(row.get("call_wall_oi" if strike_mode == "wall" else "call_fixed_oi", np.nan)),
                            "volume": float(row.get("call_wall_volume" if strike_mode == "wall" else "call_fixed_volume", np.nan)),
                            "covered_shares": covered_shares,
                            "shares_before_premium_buy": shares_before_premium_buy,
                            "premium_bought_shares": premium_bought_shares,
                        }

        if shares < initial_shares:
            share_breach_days += 1
        if shares < peak_shares:
            share_down_days += 1
        peak_shares = max(peak_shares, shares)
        min_shares = min(min_shares, shares)
        nav = shares * spot + cash
        curve.append(
            {
                "date": dt,
                "symbol": symbol,
                "close": spot,
                "shares": shares,
                "cash": cash,
                "nav": nav,
                "normalized_nav": nav / initial_nav,
                "share_ratio": shares / initial_shares,
                "open_call": open_call is not None,
            }
        )

    final_spot = float(df["close"].iloc[-1])
    final_nav = shares * final_spot + cash
    curve_df = pd.DataFrame(curve)
    trades_df = pd.DataFrame(trades)
    assigned_count = int(trades_df["assigned"].sum()) if not trades_df.empty else 0
    premium_shares = int(trades_df["premium_bought_shares"].sum()) if not trades_df.empty else 0
    assignment_share_loss = int(trades_df.loc[trades_df["share_delta_from_expiry"] < 0, "share_delta_from_expiry"].sum()) if not trades_df.empty else 0

    summary = {
        "symbol": symbol,
        "status": "ok",
        "signal_mode": signal_mode,
        "strike_mode": strike_mode,
        "start_date": pd.Timestamp(df["date"].iloc[0]).date(),
        "end_date": pd.Timestamp(df["date"].iloc[-1]).date(),
        "start_spot": first_spot,
        "end_spot": final_spot,
        "initial_shares": initial_shares,
        "final_shares": shares,
        "min_shares": min_shares,
        "share_growth": shares / initial_shares - 1,
        "min_share_drawdown": min_shares / initial_shares - 1,
        "share_breach_days": share_breach_days,
        "share_down_days": share_down_days,
        "trade_count": int(len(trades_df)),
        "assigned_count": assigned_count,
        "assignment_rate": assigned_count / len(trades_df) if len(trades_df) else np.nan,
        "premium_bought_shares": premium_shares,
        "net_assignment_share_delta": assignment_share_loss,
        "initial_nav": initial_nav,
        "final_nav": final_nav,
        "strategy_return": final_nav / initial_nav - 1,
        "buy_hold_return": final_spot / first_spot - 1,
        "excess_return": (final_nav / initial_nav - 1) - (final_spot / first_spot - 1),
        "max_drawdown": max_drawdown(curve_df["normalized_nav"]) if not curve_df.empty else np.nan,
    }
    return summary, trades_df, curve_df


def backtest_all_covered_calls(
    panel: pd.DataFrame,
    cfg: CoveredCallShareConfig,
    signal_mode: str = "rsi",
    strike_mode: str = "wall",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    summaries = []
    trades = []
    curves = []
    for symbol in cfg.symbols:
        summary, trades_df, curve_df = backtest_symbol_covered_calls(panel, symbol, cfg, signal_mode, strike_mode)
        summaries.append(summary)
        if not trades_df.empty:
            trades.append(trades_df)
        if not curve_df.empty:
            curves.append(curve_df)
    return (
        pd.DataFrame(summaries),
        pd.concat(trades, ignore_index=True) if trades else pd.DataFrame(),
        pd.concat(curves, ignore_index=True) if curves else pd.DataFrame(),
    )


def run_default() -> dict[str, pd.DataFrame]:
    cfg = CoveredCallShareConfig()
    out = Path(cfg.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    panel = pd.read_pickle(cfg.feature_panel_path)

    results: dict[str, pd.DataFrame] = {}
    for signal_mode in ["rsi", "always"]:
        for strike_mode in ["wall", "fixed"]:
            key = f"{signal_mode}_{strike_mode}"
            summary, trades, curves = backtest_all_covered_calls(panel, cfg, signal_mode, strike_mode)
            summary.to_csv(out / f"summary_{key}.csv", index=False)
            trades.to_csv(out / f"trades_{key}.csv", index=False)
            curves.to_csv(out / f"curves_{key}.csv", index=False)
            results[f"summary_{key}"] = summary
            results[f"trades_{key}"] = trades
            results[f"curves_{key}"] = curves

    pd.Series(asdict(cfg)).to_json(out / "config.json", indent=2)
    return results


if __name__ == "__main__":
    res = run_default()
    for key, df in res.items():
        if key.startswith("summary"):
            print("\n", key)
            print(
                df[
                    [
                        "symbol",
                        "initial_shares",
                        "final_shares",
                        "share_growth",
                        "min_share_drawdown",
                        "share_breach_days",
                        "trade_count",
                        "assigned_count",
                        "strategy_return",
                        "excess_return",
                    ]
                ].to_string(index=False)
            )
