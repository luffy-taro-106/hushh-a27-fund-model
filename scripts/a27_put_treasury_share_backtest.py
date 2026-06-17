from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.a27_rsi_wall_backtest import A27, max_drawdown


@dataclass
class PutTreasuryConfig:
    feature_panel_path: str = "outputs/a27_rsi_sell_the_wall_backtest/feature_panel.pkl"
    output_dir: str = "outputs/a27_put_treasury_share_backtest"
    symbols: tuple[str, ...] = tuple(A27)
    initial_equity_per_stock: float = 1_000_000.0
    equity_target_weight: float = 0.78
    treasury_target_weight: float = 0.22
    put_coverage_fraction: float = 0.30
    premium_haircut: float = 0.02
    rsi_put_entry: float = 35.0
    min_premium_pct_of_spot: float = 0.001
    rebalance_every_days: int = 30
    reinvest_premium_immediately: bool = True
    force_treasury_cash_secured: bool = True


def _buy_shares_with_cash(cash: float, spot: float) -> tuple[int, float]:
    if not np.isfinite(cash) or not np.isfinite(spot) or spot <= 0:
        return 0, cash
    shares = int(cash // spot)
    return shares, cash - shares * spot


def _select_put(row: pd.Series, strike_mode: str) -> tuple[float, float, float] | None:
    prefix = "put_wall" if strike_mode == "wall" else "put_fixed"
    strike = row.get(f"{prefix}_strike")
    premium = row.get(f"{prefix}_premium")
    distance = row.get(f"{prefix}_distance_pct")
    if pd.isna(strike) or pd.isna(premium) or pd.isna(distance):
        return None
    return float(strike), float(premium), float(distance)


def _portfolio_nav(
    shares: dict[str, int],
    latest_prices: dict[str, float],
    treasury_cash: float,
    equity_cash: float,
    pending_equity_cash: dict[str, float],
) -> float:
    equity_value = sum(shares.get(sym, 0) * latest_prices.get(sym, 0.0) for sym in shares)
    pending = sum(pending_equity_cash.values())
    return equity_value + treasury_cash + equity_cash + pending


def _total_shares(shares: dict[str, int]) -> int:
    return int(sum(shares.values()))


def _sell_shares_to_raise_cash(
    shares: dict[str, int],
    latest_prices: dict[str, float],
    need_cash: float,
) -> tuple[float, int, list[dict]]:
    if need_cash <= 0:
        return 0.0, 0, []

    position_values = {
        sym: shares.get(sym, 0) * latest_prices.get(sym, 0.0)
        for sym in shares
        if shares.get(sym, 0) > 0 and latest_prices.get(sym, 0.0) > 0
    }
    total_equity = sum(position_values.values())
    if total_equity <= 0:
        return 0.0, 0, []

    sold_cash = 0.0
    sold_shares = 0
    details: list[dict] = []

    # First pass: pro-rata sales by market value.
    for sym, value in sorted(position_values.items(), key=lambda kv: kv[1], reverse=True):
        target_value = need_cash * value / total_equity
        px = latest_prices[sym]
        qty = min(shares[sym], int(target_value // px))
        if qty <= 0:
            continue
        shares[sym] -= qty
        cash = qty * px
        sold_cash += cash
        sold_shares += qty
        details.append({"symbol": sym, "shares_sold": qty, "price": px, "cash": cash})

    # Top-up pass: sell one share at a time from the largest remaining positions until target is met.
    while sold_cash < need_cash:
        candidates = [
            (sym, shares.get(sym, 0) * latest_prices.get(sym, 0.0))
            for sym in shares
            if shares.get(sym, 0) > 0 and latest_prices.get(sym, 0.0) > 0
        ]
        if not candidates:
            break
        sym = max(candidates, key=lambda kv: kv[1])[0]
        px = latest_prices[sym]
        shares[sym] -= 1
        sold_cash += px
        sold_shares += 1
        details.append({"symbol": sym, "shares_sold": 1, "price": px, "cash": px})

    return sold_cash, sold_shares, details


def backtest_put_portfolio(
    panel: pd.DataFrame,
    cfg: PutTreasuryConfig,
    signal_mode: str = "rsi",
    strike_mode: str = "wall",
) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if signal_mode not in {"rsi", "always"}:
        raise ValueError("signal_mode must be 'rsi' or 'always'")
    if strike_mode not in {"wall", "fixed"}:
        raise ValueError("strike_mode must be 'wall' or 'fixed'")

    symbols = list(cfg.symbols)
    df = panel[panel["symbol"].isin(symbols)].copy().sort_values(["date", "symbol"])
    if df.empty:
        raise RuntimeError("feature panel has no requested symbols")

    all_dates = sorted(pd.to_datetime(df["date"]).dropna().unique())
    latest_prices: dict[str, float] = {}
    shares: dict[str, int] = {sym: 0 for sym in symbols}
    pending_equity_cash: dict[str, float] = {sym: cfg.initial_equity_per_stock for sym in symbols}
    active_symbols: set[str] = set()
    initial_equity_total = cfg.initial_equity_per_stock * len(symbols)
    initial_nav = initial_equity_total / cfg.equity_target_weight
    treasury_cash = initial_nav * cfg.treasury_target_weight
    equity_cash = 0.0
    open_puts: dict[str, dict] = {}
    trades: list[dict] = []
    rebalances: list[dict] = []
    curve: list[dict] = []
    next_rebalance_date = pd.Timestamp(all_dates[0]) + pd.Timedelta(days=cfg.rebalance_every_days)

    rows_by_date = {pd.Timestamp(k): v.copy() for k, v in df.groupby("date")}

    for dt in all_dates:
        dt = pd.Timestamp(dt)
        day = rows_by_date.get(dt)
        if day is None:
            continue

        # Bring in latest prices and buy current A27 names when they first become available.
        for _, row in day.iterrows():
            sym = row["symbol"]
            spot = float(row["close"])
            if not np.isfinite(spot) or spot <= 0:
                continue
            latest_prices[sym] = spot
            if sym not in active_symbols and pending_equity_cash.get(sym, 0.0) > 0:
                bought, leftover = _buy_shares_with_cash(pending_equity_cash[sym], spot)
                shares[sym] += bought
                equity_cash += leftover
                pending_equity_cash[sym] = 0.0
                active_symbols.add(sym)

        # Settle expired puts before opening new ones.
        for sym, pos in list(open_puts.items()):
            if dt >= pd.Timestamp(pos["expiry"]):
                spot = latest_prices.get(sym, np.nan)
                if not np.isfinite(spot):
                    continue
                assigned = spot < pos["strike"]
                shares_before = shares.get(sym, 0)
                reserve = pos["reserved_cash"]
                assignment_cost = 0.0
                intrinsic = max(pos["strike"] - spot, 0.0)
                if assigned:
                    assignment_cost = pos["put_shares"] * pos["strike"]
                    treasury_cash -= assignment_cost
                    shares[sym] += pos["put_shares"]
                trade = dict(pos)
                trade.update(
                    {
                        "exit_date": dt,
                        "exit_spot": spot,
                        "assigned": assigned,
                        "intrinsic": intrinsic,
                        "assignment_cost": assignment_cost,
                        "shares_before_expiry": shares_before,
                        "shares_after_expiry": shares.get(sym, 0),
                        "share_delta_from_expiry": shares.get(sym, 0) - shares_before,
                    }
                )
                trades.append(trade)
                del open_puts[sym]

        reserved_cash = sum(pos["reserved_cash"] for pos in open_puts.values())

        # Open new puts from today's option-wall rows.
        for _, row in day.iterrows():
            sym = row["symbol"]
            if sym in open_puts or shares.get(sym, 0) <= 0 or pd.isna(row.get("expiry")):
                continue
            if signal_mode == "rsi" and float(row.get("rsi", 50.0)) > cfg.rsi_put_entry:
                continue
            put = _select_put(row, strike_mode)
            if put is None:
                continue
            strike, premium, distance = put
            spot = latest_prices.get(sym, np.nan)
            if not np.isfinite(spot) or premium < cfg.min_premium_pct_of_spot * spot:
                continue
            put_shares = int(shares[sym] * cfg.put_coverage_fraction)
            if put_shares <= 0:
                continue
            required_cash = put_shares * strike
            free_treasury = treasury_cash - reserved_cash
            if cfg.force_treasury_cash_secured and required_cash > free_treasury:
                continue

            premium_net = premium * (1 - cfg.premium_haircut)
            premium_cash = premium_net * put_shares
            equity_cash += premium_cash
            premium_bought_shares = 0
            if cfg.reinvest_premium_immediately:
                premium_bought_shares, equity_cash = _buy_shares_with_cash(equity_cash, spot)
                shares[sym] += premium_bought_shares

            open_puts[sym] = {
                "symbol": sym,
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
                "oi": float(row.get("put_wall_oi" if strike_mode == "wall" else "put_fixed_oi", np.nan)),
                "volume": float(row.get("put_wall_volume" if strike_mode == "wall" else "put_fixed_volume", np.nan)),
                "put_shares": put_shares,
                "premium_bought_shares": premium_bought_shares,
                "reserved_cash": required_cash,
            }
            reserved_cash += required_cash

        # Thirty-day treasury rebalance check.
        while dt >= next_rebalance_date:
            nav_before = _portfolio_nav(shares, latest_prices, treasury_cash, equity_cash, pending_equity_cash)
            target_treasury = nav_before * cfg.treasury_target_weight
            treasury_weight_before = treasury_cash / nav_before if nav_before > 0 else np.nan
            if treasury_cash < target_treasury:
                need_cash = target_treasury - treasury_cash
                shares_before = _total_shares(shares)
                sold_cash, sold_shares, details = _sell_shares_to_raise_cash(shares, latest_prices, need_cash)
                treasury_cash += sold_cash
                shares_after = _total_shares(shares)
                nav_after = _portfolio_nav(shares, latest_prices, treasury_cash, equity_cash, pending_equity_cash)
                rebalances.append(
                    {
                        "date": dt,
                        "nav_before": nav_before,
                        "nav_after": nav_after,
                        "treasury_before": treasury_cash - sold_cash,
                        "treasury_after": treasury_cash,
                        "treasury_weight_before": treasury_weight_before,
                        "treasury_weight_after": treasury_cash / nav_after if nav_after > 0 else np.nan,
                        "target_treasury": target_treasury,
                        "cash_needed": need_cash,
                        "cash_raised": sold_cash,
                        "shares_sold": sold_shares,
                        "shares_before": shares_before,
                        "shares_after": shares_after,
                        "sale_details": details,
                    }
                )
            next_rebalance_date += pd.Timedelta(days=cfg.rebalance_every_days)

        nav = _portfolio_nav(shares, latest_prices, treasury_cash, equity_cash, pending_equity_cash)
        total_shares = _total_shares(shares)
        curve.append(
            {
                "date": dt,
                "nav": nav,
                "normalized_nav": nav / initial_nav,
                "treasury_cash": treasury_cash,
                "treasury_weight": treasury_cash / nav if nav > 0 else np.nan,
                "equity_cash": equity_cash,
                "pending_equity_cash": sum(pending_equity_cash.values()),
                "reserved_cash": sum(pos["reserved_cash"] for pos in open_puts.values()),
                "open_puts": len(open_puts),
                "total_shares": total_shares,
                "active_symbols": len(active_symbols),
            }
        )

    curve_df = pd.DataFrame(curve)
    trades_df = pd.DataFrame(trades)
    rebalances_df = pd.DataFrame(rebalances)
    final_nav = float(curve_df["nav"].iloc[-1]) if not curve_df.empty else np.nan
    initial_total_shares = int(curve_df["total_shares"].iloc[0]) if not curve_df.empty else 0
    final_total_shares = int(curve_df["total_shares"].iloc[-1]) if not curve_df.empty else 0
    min_total_shares = int(curve_df["total_shares"].min()) if not curve_df.empty else 0
    assigned_count = int(trades_df["assigned"].sum()) if not trades_df.empty else 0

    # Per-symbol share summary at final date.
    by_symbol = pd.DataFrame(
        {
            "symbol": symbols,
            "final_shares": [shares.get(sym, 0) for sym in symbols],
            "last_price": [latest_prices.get(sym, np.nan) for sym in symbols],
        }
    )

    summary = {
        "signal_mode": signal_mode,
        "strike_mode": strike_mode,
        "start_date": curve_df["date"].min() if not curve_df.empty else pd.NaT,
        "end_date": curve_df["date"].max() if not curve_df.empty else pd.NaT,
        "initial_nav": initial_nav,
        "final_nav": final_nav,
        "strategy_return": final_nav / initial_nav - 1 if initial_nav else np.nan,
        "max_drawdown": max_drawdown(curve_df["normalized_nav"]) if not curve_df.empty else np.nan,
        "initial_total_shares": initial_total_shares,
        "final_total_shares": final_total_shares,
        "min_total_shares": min_total_shares,
        "total_share_growth": final_total_shares / initial_total_shares - 1 if initial_total_shares else np.nan,
        "total_share_breach_days": int((curve_df["total_shares"] < initial_total_shares).sum()) if not curve_df.empty else 0,
        "trade_count": int(len(trades_df)),
        "assigned_count": assigned_count,
        "assignment_rate": assigned_count / len(trades_df) if len(trades_df) else np.nan,
        "premium_bought_shares": int(trades_df["premium_bought_shares"].sum()) if not trades_df.empty else 0,
        "assigned_shares": int(trades_df.loc[trades_df["assigned"], "put_shares"].sum()) if not trades_df.empty else 0,
        "rebalance_count": int(len(rebalances_df)),
        "rebalance_shares_sold": int(rebalances_df["shares_sold"].sum()) if not rebalances_df.empty else 0,
        "final_treasury_cash": float(curve_df["treasury_cash"].iloc[-1]) if not curve_df.empty else np.nan,
        "final_treasury_weight": float(curve_df["treasury_weight"].iloc[-1]) if not curve_df.empty else np.nan,
    }
    return summary, trades_df, rebalances_df, curve_df, by_symbol


def run_default() -> dict[str, pd.DataFrame | dict]:
    cfg = PutTreasuryConfig()
    out = Path(cfg.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    panel = pd.read_pickle(cfg.feature_panel_path)

    results: dict[str, pd.DataFrame | dict] = {}
    for signal_mode in ["rsi"]:
        for strike_mode in ["wall", "fixed"]:
            key = f"{signal_mode}_{strike_mode}"
            summary, trades, rebalances, curve, by_symbol = backtest_put_portfolio(panel, cfg, signal_mode, strike_mode)
            pd.DataFrame([summary]).to_csv(out / f"summary_{key}.csv", index=False)
            trades.to_csv(out / f"trades_{key}.csv", index=False)
            rebalances.to_csv(out / f"rebalances_{key}.csv", index=False)
            curve.to_csv(out / f"curve_{key}.csv", index=False)
            by_symbol.to_csv(out / f"final_shares_by_symbol_{key}.csv", index=False)
            results[f"summary_{key}"] = summary
            results[f"trades_{key}"] = trades
            results[f"rebalances_{key}"] = rebalances
            results[f"curve_{key}"] = curve
            results[f"by_symbol_{key}"] = by_symbol

    summaries = []
    for key, value in results.items():
        if key.startswith("summary_"):
            row = dict(value)
            row["variant"] = key.replace("summary_", "")
            summaries.append(row)
    pd.DataFrame(summaries).to_csv(out / "aggregate_summary.csv", index=False)
    pd.Series(asdict(cfg)).to_json(out / "config.json", indent=2)
    return results


if __name__ == "__main__":
    res = run_default()
    agg = pd.DataFrame([dict(v, variant=k.replace("summary_", "")) for k, v in res.items() if k.startswith("summary_")])
    print(
        agg[
            [
                "variant",
                "initial_nav",
                "final_nav",
                "strategy_return",
                "initial_total_shares",
                "final_total_shares",
                "total_share_growth",
                "trade_count",
                "assigned_count",
                "premium_bought_shares",
                "assigned_shares",
                "rebalance_count",
                "rebalance_shares_sold",
                "final_treasury_weight",
            ]
        ].to_string(index=False)
    )
