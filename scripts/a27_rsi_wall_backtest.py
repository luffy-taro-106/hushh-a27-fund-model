from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Iterable
import math
import time
import urllib.error
import urllib.request
import zipfile

import numpy as np
import pandas as pd


A27 = [
    "HDFCBANK",
    "RELIANCE",
    "ICICIBANK",
    "TCS",
    "SBIN",
    "LICI",
    "ITC",
    "BHARTIARTL",
    "PFC",
    "TATAMOTORS",
    "AXISBANK",
    "INFY",
    "NTPC",
    "KOTAKBANK",
    "BANKBARODA",
    "LT",
    "UNIONBANK",
    "HCLTECH",
    "CANBK",
    "BAJFINANCE",
    "PNB",
    "RECLTD",
    "POWERGRID",
    "MARUTI",
    "HINDUNILVR",
    "SUNPHARMA",
    "HAL",
]


MONTH_ABBR = {
    1: "JAN",
    2: "FEB",
    3: "MAR",
    4: "APR",
    5: "MAY",
    6: "JUN",
    7: "JUL",
    8: "AUG",
    9: "SEP",
    10: "OCT",
    11: "NOV",
    12: "DEC",
}


@dataclass
class BacktestConfig:
    start: str = "2016-06-15"
    end: str = "2026-06-15"
    cache_dir: str = "outputs/a27_rsi_sell_the_wall_backtest/cache"
    output_dir: str = "outputs/a27_rsi_sell_the_wall_backtest"
    symbols: tuple[str, ...] = tuple(A27)
    rsi_period: int = 14
    rsi_put_entry: float = 35.0
    rsi_call_entry: float = 65.0
    min_dte: int = 7
    max_dte: int = 35
    min_option_volume: int = 1
    min_option_oi: int = 1
    min_wall_distance_pct: float = 0.01
    max_wall_distance_pct: float = 0.20
    delta_min: float = 0.20
    delta_max: float = 0.35
    risk_free_rate: float = 0.06
    iv_rank_lookback: int = 252
    iv_rank_min: float = 25.0
    min_option_iv: float = 0.05
    max_option_iv: float = 2.00
    delta_wall_candidate_limit: int = 25
    fixed_otm_pct: float = 0.08
    option_notional_fraction: float = 0.30
    max_covered_call_fraction: float = 0.30
    reactive_put_delta_trigger: float = 0.40
    reactive_call_rsi_min: float = 0.0
    premium_haircut: float = 0.02
    min_premium_pct_of_spot: float = 0.001
    request_sleep_seconds: float = 0.05
    force_rebuild: bool = False


def _parse_date(value: str | date | datetime | pd.Timestamp) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return pd.Timestamp(value).date()


def _nse_headers() -> dict[str, str]:
    return {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.nseindia.com/",
    }


def _old_fo_url(dt: date) -> str:
    mon = MONTH_ABBR[dt.month]
    return (
        "https://archives.nseindia.com/content/historical/DERIVATIVES/"
        f"{dt.year}/{mon}/fo{dt:%d}{mon}{dt.year}bhav.csv.zip"
    )


def _new_fo_url(dt: date) -> str:
    return (
        "https://archives.nseindia.com/content/fo/"
        f"BhavCopy_NSE_FO_0_0_0_{dt:%Y%m%d}_F_0000.csv.zip"
    )


def _old_cm_url(dt: date) -> str:
    mon = MONTH_ABBR[dt.month]
    return (
        "https://archives.nseindia.com/content/historical/EQUITIES/"
        f"{dt.year}/{mon}/cm{dt:%d}{mon}{dt.year}bhav.csv.zip"
    )


def _new_cm_url(dt: date) -> str:
    return (
        "https://archives.nseindia.com/products/content/"
        f"sec_bhavdata_full_{dt:%d%m%Y}.csv"
    )


def _url_candidates(kind: str, dt: date) -> list[str]:
    if kind == "fo":
        if dt.year >= 2025:
            return [_new_fo_url(dt), _old_fo_url(dt)]
        return [_old_fo_url(dt), _new_fo_url(dt)]
    if kind == "cm":
        if dt.year >= 2025:
            return [_new_cm_url(dt), _old_cm_url(dt)]
        return [_old_cm_url(dt), _new_cm_url(dt)]
    raise ValueError(f"Unknown bhavcopy kind: {kind}")


def _download(url: str, target: Path, sleep_seconds: float) -> bool:
    if target.exists() and target.stat().st_size > 10_000:
        return True

    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers=_nse_headers())
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status != 200:
                return False
            body = response.read()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
        return False

    if len(body) < 10_000:
        return False
    target.write_bytes(body)
    if sleep_seconds > 0:
        time.sleep(sleep_seconds)
    return True


def fetch_bhavcopy(kind: str, dt: date, cache_dir: str | Path, sleep_seconds: float = 0.05) -> Path | None:
    cache_root = Path(cache_dir) / kind
    for idx, url in enumerate(_url_candidates(kind, dt)):
        suffix = ".zip" if url.endswith(".zip") else ".csv"
        target = cache_root / f"{dt:%Y%m%d}_{idx}{suffix}"
        if _download(url, target, sleep_seconds=sleep_seconds):
            return target
    return None


def _read_csv_or_zip(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as zf:
            members = [m for m in zf.namelist() if m.lower().endswith(".csv")]
            if not members:
                raise ValueError(f"No CSV inside {path}")
            with zf.open(members[0]) as fh:
                return pd.read_csv(fh)
    return pd.read_csv(path)


def normalize_equity_bhavcopy(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df.columns = [str(c).strip() for c in df.columns]

    if {"SYMBOL", "SERIES", "CLOSE", "TIMESTAMP"}.issubset(df.columns):
        out = pd.DataFrame(
            {
                "date": pd.to_datetime(df["TIMESTAMP"], errors="coerce", dayfirst=True),
                "symbol": df["SYMBOL"].astype(str).str.strip(),
                "series": df["SERIES"].astype(str).str.strip(),
                "close": pd.to_numeric(df["CLOSE"], errors="coerce"),
                "volume": pd.to_numeric(df.get("TOTTRDQTY"), errors="coerce"),
            }
        )
    elif {"SYMBOL", "SERIES", "CLOSE_PRICE", "DATE1"}.issubset(df.columns):
        out = pd.DataFrame(
            {
                "date": pd.to_datetime(df["DATE1"], errors="coerce", dayfirst=True),
                "symbol": df["SYMBOL"].astype(str).str.strip(),
                "series": df["SERIES"].astype(str).str.strip(),
                "close": pd.to_numeric(df["CLOSE_PRICE"], errors="coerce"),
                "volume": pd.to_numeric(df.get("TTL_TRD_QNTY"), errors="coerce"),
            }
        )
    else:
        raise ValueError(f"Unknown equity bhavcopy schema: {list(df.columns)[:12]}")

    out = out[out["series"].eq("EQ")]
    out = out.dropna(subset=["date", "symbol", "close"])
    out["date"] = out["date"].dt.date
    return out[["date", "symbol", "close", "volume"]]


def normalize_fo_bhavcopy(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df.columns = [str(c).strip() for c in df.columns]

    if {"INSTRUMENT", "SYMBOL", "EXPIRY_DT", "STRIKE_PR", "OPTION_TYP", "CLOSE", "OPEN_INT"}.issubset(df.columns):
        opt = df[df["INSTRUMENT"].astype(str).str.strip().eq("OPTSTK")].copy()
        out = pd.DataFrame(
            {
                "date": pd.to_datetime(opt["TIMESTAMP"], errors="coerce", dayfirst=True),
                "symbol": opt["SYMBOL"].astype(str).str.strip(),
                "expiry": pd.to_datetime(opt["EXPIRY_DT"], errors="coerce", dayfirst=True),
                "strike": pd.to_numeric(opt["STRIKE_PR"], errors="coerce"),
                "option_type": opt["OPTION_TYP"].astype(str).str.strip(),
                "close": pd.to_numeric(opt["CLOSE"], errors="coerce"),
                "oi": pd.to_numeric(opt["OPEN_INT"], errors="coerce"),
                "volume": pd.to_numeric(opt.get("CONTRACTS"), errors="coerce"),
                "lot_size": np.nan,
            }
        )
    elif {"FinInstrmTp", "TckrSymb", "XpryDt", "StrkPric", "OptnTp", "ClsPric", "OpnIntrst"}.issubset(df.columns):
        opt = df[df["FinInstrmTp"].astype(str).str.strip().eq("STO")].copy()
        out = pd.DataFrame(
            {
                "date": pd.to_datetime(opt["TradDt"], errors="coerce"),
                "symbol": opt["TckrSymb"].astype(str).str.strip(),
                "expiry": pd.to_datetime(opt["XpryDt"], errors="coerce"),
                "strike": pd.to_numeric(opt["StrkPric"], errors="coerce"),
                "option_type": opt["OptnTp"].astype(str).str.strip(),
                "close": pd.to_numeric(opt["ClsPric"], errors="coerce"),
                "oi": pd.to_numeric(opt["OpnIntrst"], errors="coerce"),
                "volume": pd.to_numeric(opt.get("TtlTradgVol"), errors="coerce"),
                "lot_size": pd.to_numeric(opt.get("NewBrdLotQty"), errors="coerce"),
            }
        )
    else:
        raise ValueError(f"Unknown FO bhavcopy schema: {list(df.columns)[:12]}")

    out = out.dropna(subset=["date", "symbol", "expiry", "strike", "option_type", "close", "oi"])
    out["date"] = out["date"].dt.date
    out["expiry"] = out["expiry"].dt.date
    out = out[out["option_type"].isin(["CE", "PE"])]
    return out[["date", "symbol", "expiry", "strike", "option_type", "close", "oi", "volume", "lot_size"]]


def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _bs_d1(spot: float, strike: float, t_years: float, rate: float, vol: float) -> float:
    if spot <= 0 or strike <= 0 or t_years <= 0 or vol <= 0:
        return np.nan
    return (math.log(spot / strike) + (rate + 0.5 * vol * vol) * t_years) / (vol * math.sqrt(t_years))


def bs_delta(spot: float, strike: float, t_years: float, rate: float, vol: float, option_type: str) -> float:
    d1 = _bs_d1(spot, strike, t_years, rate, vol)
    if not np.isfinite(d1):
        return np.nan
    if option_type == "CE":
        return _norm_cdf(d1)
    if option_type == "PE":
        return _norm_cdf(d1) - 1.0
    return np.nan


def bs_price(spot: float, strike: float, t_years: float, rate: float, vol: float, option_type: str) -> float:
    d1 = _bs_d1(spot, strike, t_years, rate, vol)
    if not np.isfinite(d1):
        return np.nan
    d2 = d1 - vol * math.sqrt(t_years)
    disc_strike = strike * math.exp(-rate * t_years)
    if option_type == "CE":
        return spot * _norm_cdf(d1) - disc_strike * _norm_cdf(d2)
    if option_type == "PE":
        return disc_strike * _norm_cdf(-d2) - spot * _norm_cdf(-d1)
    return np.nan


def implied_volatility(
    market_price: float,
    spot: float,
    strike: float,
    t_years: float,
    rate: float,
    option_type: str,
    low: float = 0.01,
    high: float = 3.00,
    iterations: int = 60,
) -> float:
    if market_price <= 0 or spot <= 0 or strike <= 0 or t_years <= 0:
        return np.nan

    intrinsic = max(spot - strike, 0.0) if option_type == "CE" else max(strike - spot, 0.0)
    if market_price < intrinsic * 0.98:
        return np.nan

    lo, hi = low, high
    price_lo = bs_price(spot, strike, t_years, rate, lo, option_type)
    price_hi = bs_price(spot, strike, t_years, rate, hi, option_type)
    if not np.isfinite(price_lo) or not np.isfinite(price_hi) or market_price > price_hi:
        return np.nan

    for _ in range(iterations):
        mid = (lo + hi) / 2
        price_mid = bs_price(spot, strike, t_years, rate, mid, option_type)
        if not np.isfinite(price_mid):
            return np.nan
        if price_mid < market_price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _add_option_metrics(chain: pd.DataFrame, spot: float, cfg: BacktestConfig) -> pd.DataFrame:
    if chain.empty:
        work = chain.copy()
        for col in ["iv", "delta", "abs_delta"]:
            work[col] = np.nan
        return work
    work = chain.copy()
    ivs: list[float] = []
    deltas: list[float] = []
    for row in work.itertuples(index=False):
        t_years = max(float(row.dte), 0.0) / 365.0
        iv = implied_volatility(
            market_price=float(row.close),
            spot=spot,
            strike=float(row.strike),
            t_years=t_years,
            rate=cfg.risk_free_rate,
            option_type=str(row.option_type),
        )
        if np.isfinite(iv) and cfg.min_option_iv <= iv <= cfg.max_option_iv:
            delta = bs_delta(spot, float(row.strike), t_years, cfg.risk_free_rate, iv, str(row.option_type))
        else:
            iv = np.nan
            delta = np.nan
        ivs.append(iv)
        deltas.append(delta)
    work["iv"] = ivs
    work["delta"] = deltas
    work["abs_delta"] = work["delta"].abs()
    return work


def _choose_wall(candidates: pd.DataFrame, spot: float, side: str) -> pd.Series | None:
    if candidates.empty:
        return None
    work = candidates.copy()
    if side == "call":
        work["distance"] = (work["strike"] - spot) / spot
    else:
        work["distance"] = (spot - work["strike"]) / spot
    work = work.sort_values(["oi", "distance", "volume"], ascending=[False, True, False])
    return work.iloc[0]


def _choose_fixed_otm(chain: pd.DataFrame, spot: float, side: str, fixed_otm_pct: float) -> pd.Series | None:
    opt_type = "CE" if side == "call" else "PE"
    target = spot * (1 + fixed_otm_pct if side == "call" else 1 - fixed_otm_pct)
    work = chain[chain["option_type"].eq(opt_type)].copy()
    if side == "call":
        work = work[work["strike"].gt(spot)]
    else:
        work = work[work["strike"].lt(spot)]
    work = work[(work["close"].gt(0)) & (work["oi"].gt(0))]
    if work.empty:
        return None
    work["distance_to_target"] = (work["strike"] - target).abs()
    return work.sort_values(["distance_to_target", "oi"], ascending=[True, False]).iloc[0]


def compute_walls_for_date(
    equity_day: pd.DataFrame,
    fo_day: pd.DataFrame,
    cfg: BacktestConfig,
) -> pd.DataFrame:
    records: list[dict] = []
    if equity_day.empty or fo_day.empty:
        return pd.DataFrame()

    prices = equity_day.set_index("symbol")["close"].to_dict()
    fo_day = fo_day[fo_day["symbol"].isin(prices.keys())].copy()
    if fo_day.empty:
        return pd.DataFrame()

    for symbol, spot in prices.items():
        chain_all = fo_day[fo_day["symbol"].eq(symbol)].copy()
        if chain_all.empty or not np.isfinite(spot) or spot <= 0:
            continue

        dt = pd.Timestamp(chain_all["date"].iloc[0]).date()
        chain_all["dte"] = chain_all["expiry"].map(lambda x: (x - dt).days)
        chain_all = chain_all[
            chain_all["dte"].between(cfg.min_dte, cfg.max_dte)
            & chain_all["close"].gt(0)
            & chain_all["oi"].ge(cfg.min_option_oi)
            & chain_all["volume"].fillna(0).ge(cfg.min_option_volume)
        ]
        if chain_all.empty:
            continue

        expiry = sorted(chain_all["expiry"].unique())[0]
        chain = chain_all[chain_all["expiry"].eq(expiry)].copy()
        call_candidates = chain[
            chain["option_type"].eq("CE")
            & chain["strike"].gt(spot * (1 + cfg.min_wall_distance_pct))
            & chain["strike"].le(spot * (1 + cfg.max_wall_distance_pct))
        ]
        put_candidates = chain[
            chain["option_type"].eq("PE")
            & chain["strike"].lt(spot * (1 - cfg.min_wall_distance_pct))
            & chain["strike"].ge(spot * (1 - cfg.max_wall_distance_pct))
        ]
        call_wall = _choose_wall(call_candidates, spot, "call")
        put_wall = _choose_wall(put_candidates, spot, "put")
        if call_wall is not None:
            call_wall = _add_option_metrics(call_wall.to_frame().T, spot, cfg).iloc[0]
        if put_wall is not None:
            put_wall = _add_option_metrics(put_wall.to_frame().T, spot, cfg).iloc[0]

        call_delta_pool = call_candidates.sort_values(["oi", "volume"], ascending=[False, False]).head(
            cfg.delta_wall_candidate_limit
        )
        put_delta_pool = put_candidates.sort_values(["oi", "volume"], ascending=[False, False]).head(
            cfg.delta_wall_candidate_limit
        )
        call_delta_pool = _add_option_metrics(call_delta_pool, spot, cfg)
        put_delta_pool = _add_option_metrics(put_delta_pool, spot, cfg)
        call_delta_candidates = call_delta_pool[
            call_delta_pool["abs_delta"].between(cfg.delta_min, cfg.delta_max)
        ]
        put_delta_candidates = put_delta_pool[
            put_delta_pool["abs_delta"].between(cfg.delta_min, cfg.delta_max)
        ]

        call_delta_wall = _choose_wall(call_delta_candidates, spot, "call")
        put_delta_wall = _choose_wall(put_delta_candidates, spot, "put")
        call_fixed = _choose_fixed_otm(chain, spot, "call", cfg.fixed_otm_pct)
        put_fixed = _choose_fixed_otm(chain, spot, "put", cfg.fixed_otm_pct)
        if call_fixed is not None:
            call_fixed = _add_option_metrics(call_fixed.to_frame().T, spot, cfg).iloc[0]
        if put_fixed is not None:
            put_fixed = _add_option_metrics(put_fixed.to_frame().T, spot, cfg).iloc[0]

        atm_base = chain.copy()
        atm_base["moneyness_gap"] = (atm_base["strike"] - spot).abs()
        atm_rows = []
        for opt_type in ["CE", "PE"]:
            part = atm_base[atm_base["option_type"].eq(opt_type)]
            if not part.empty:
                atm_rows.append(part.sort_values(["moneyness_gap", "volume"], ascending=[True, False]).iloc[0])
        atm_work = _add_option_metrics(pd.DataFrame(atm_rows), spot, cfg) if atm_rows else pd.DataFrame()
        atm_iv = np.nan
        if not atm_work.empty:
            atm_iv = float(np.nanmean(atm_work["iv"]))

        rec = {
            "date": dt,
            "symbol": symbol,
            "spot": spot,
            "expiry": expiry,
            "dte": (expiry - dt).days,
            "atm_iv": atm_iv,
        }
        for prefix, row, side in [
            ("call_wall", call_wall, "call"),
            ("put_wall", put_wall, "put"),
            ("call_delta_wall", call_delta_wall, "call"),
            ("put_delta_wall", put_delta_wall, "put"),
            ("call_fixed", call_fixed, "call"),
            ("put_fixed", put_fixed, "put"),
        ]:
            if row is None:
                rec[f"{prefix}_strike"] = np.nan
                rec[f"{prefix}_premium"] = np.nan
                rec[f"{prefix}_oi"] = np.nan
                rec[f"{prefix}_volume"] = np.nan
                rec[f"{prefix}_distance_pct"] = np.nan
                rec[f"{prefix}_iv"] = np.nan
                rec[f"{prefix}_delta"] = np.nan
            else:
                strike = float(row["strike"])
                rec[f"{prefix}_strike"] = strike
                rec[f"{prefix}_premium"] = float(row["close"])
                rec[f"{prefix}_oi"] = float(row["oi"])
                rec[f"{prefix}_volume"] = float(row["volume"]) if pd.notna(row["volume"]) else np.nan
                rec[f"{prefix}_iv"] = float(row["iv"]) if pd.notna(row.get("iv")) else np.nan
                rec[f"{prefix}_delta"] = float(row["delta"]) if pd.notna(row.get("delta")) else np.nan
                if side == "call":
                    rec[f"{prefix}_distance_pct"] = (strike - spot) / spot
                else:
                    rec[f"{prefix}_distance_pct"] = (spot - strike) / spot
        records.append(rec)

    return pd.DataFrame.from_records(records)


def _iter_calendar(start: date, end: date) -> Iterable[date]:
    cur = start
    while cur <= end:
        if cur.weekday() < 5:
            yield cur
        cur += timedelta(days=1)


def build_feature_panel(cfg: BacktestConfig, max_days: int | None = None) -> pd.DataFrame:
    out_dir = Path(cfg.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_path = out_dir / "feature_panel.pkl"
    log_path = out_dir / "download_log.csv"

    if cache_path.exists() and not cfg.force_rebuild:
        return pd.read_pickle(cache_path)

    start = _parse_date(cfg.start)
    end = _parse_date(cfg.end)
    symbols = set(cfg.symbols)
    equity_records: list[pd.DataFrame] = []
    wall_records: list[pd.DataFrame] = []
    logs: list[dict] = []

    for idx, dt in enumerate(_iter_calendar(start, end), start=1):
        if max_days is not None and idx > max_days:
            break

        cm_path = fetch_bhavcopy("cm", dt, cfg.cache_dir, cfg.request_sleep_seconds)
        if cm_path is None:
            logs.append({"date": dt, "kind": "cm", "status": "missing"})
            continue
        try:
            equity_day = normalize_equity_bhavcopy(_read_csv_or_zip(cm_path))
        except Exception as exc:
            logs.append({"date": dt, "kind": "cm", "status": f"error: {exc}"})
            continue

        equity_day = equity_day[equity_day["symbol"].isin(symbols)].copy()
        if equity_day.empty:
            logs.append({"date": dt, "kind": "cm", "status": "no_a27_rows"})
            continue
        equity_records.append(equity_day)

        fo_path = fetch_bhavcopy("fo", dt, cfg.cache_dir, cfg.request_sleep_seconds)
        if fo_path is None:
            logs.append({"date": dt, "kind": "fo", "status": "missing"})
            continue
        try:
            fo_day = normalize_fo_bhavcopy(_read_csv_or_zip(fo_path))
        except Exception as exc:
            logs.append({"date": dt, "kind": "fo", "status": f"error: {exc}"})
            continue

        fo_day = fo_day[fo_day["symbol"].isin(symbols)].copy()
        walls = compute_walls_for_date(equity_day, fo_day, cfg)
        if not walls.empty:
            wall_records.append(walls)
        logs.append({"date": dt, "kind": "both", "status": "ok", "equity_rows": len(equity_day), "wall_rows": len(walls)})

        if idx % 100 == 0:
            print(f"Processed {idx} calendar weekdays through {dt}")

    if not equity_records:
        raise RuntimeError("No equity data was collected. Check NSE connectivity and date range.")

    equity = pd.concat(equity_records, ignore_index=True)
    equity = equity.drop_duplicates(["date", "symbol"]).sort_values(["symbol", "date"])
    equity["rsi"] = equity.groupby("symbol", group_keys=False)["close"].apply(lambda s: compute_rsi(s, cfg.rsi_period))

    walls = pd.concat(wall_records, ignore_index=True) if wall_records else pd.DataFrame()
    if not walls.empty:
        walls = walls.drop_duplicates(["date", "symbol"]).sort_values(["symbol", "date"])
        panel = equity.merge(walls, on=["date", "symbol"], how="left")
    else:
        panel = equity.copy()

    panel["date"] = pd.to_datetime(panel["date"])
    if "expiry" in panel.columns:
        panel["expiry"] = pd.to_datetime(panel["expiry"])
    panel = panel.sort_values(["symbol", "date"]).reset_index(drop=True)
    if "atm_iv" in panel.columns:
        iv = pd.to_numeric(panel["atm_iv"], errors="coerce")
        roll_min = (
            iv.groupby(panel["symbol"], group_keys=False)
            .rolling(cfg.iv_rank_lookback, min_periods=20)
            .min()
            .reset_index(level=0, drop=True)
        )
        roll_max = (
            iv.groupby(panel["symbol"], group_keys=False)
            .rolling(cfg.iv_rank_lookback, min_periods=20)
            .max()
            .reset_index(level=0, drop=True)
        )
        denom = (roll_max - roll_min).replace(0, np.nan)
        panel["iv_rank"] = ((iv - roll_min) / denom * 100).clip(lower=0, upper=100)
    panel.to_pickle(cache_path)
    pd.DataFrame(logs).to_csv(log_path, index=False)
    return panel


def max_drawdown(equity_curve: pd.Series) -> float:
    if equity_curve.empty:
        return np.nan
    peak = equity_curve.cummax()
    dd = equity_curve / peak - 1
    return float(dd.min())


def _settle_option(pos: dict, spot: float, settle_date: pd.Timestamp, cfg: BacktestConfig) -> dict:
    if pos["type"] == "call":
        intrinsic = max(spot - pos["strike"], 0.0)
        wall_hold = spot <= pos["strike"]
    else:
        intrinsic = max(pos["strike"] - spot, 0.0)
        wall_hold = spot >= pos["strike"]
    notional_fraction = float(pos.get("notional_fraction", cfg.option_notional_fraction))
    pnl = notional_fraction * (pos["premium_net"] - intrinsic)
    trade = dict(pos)
    trade.update(
        {
            "exit_date": settle_date,
            "exit_spot": spot,
            "intrinsic": intrinsic,
            "pnl_per_base_share": pnl,
            "wall_hold": wall_hold,
            "notional_fraction": notional_fraction,
        }
    )
    return trade


def backtest_symbol(panel: pd.DataFrame, symbol: str, cfg: BacktestConfig, strike_mode: str = "wall") -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    if strike_mode not in {"wall", "fixed"}:
        raise ValueError("strike_mode must be 'wall' or 'fixed'")

    df = panel[panel["symbol"].eq(symbol)].copy().sort_values("date").reset_index(drop=True)
    if df.empty:
        summary = {"symbol": symbol, "status": "no_price_data"}
        return summary, pd.DataFrame(), pd.DataFrame()

    start_spot = float(df["close"].iloc[0])
    end_spot = float(df["close"].iloc[-1])
    open_call: dict | None = None
    open_put: dict | None = None
    realized_pnl = 0.0
    trades: list[dict] = []
    curve: list[dict] = []

    call_prefix = "call_wall" if strike_mode == "wall" else "call_fixed"
    put_prefix = "put_wall" if strike_mode == "wall" else "put_fixed"

    for _, row in df.iterrows():
        dt = pd.Timestamp(row["date"])
        spot = float(row["close"])

        for name, pos in [("call", open_call), ("put", open_put)]:
            if pos is not None and dt >= pd.Timestamp(pos["expiry"]):
                trade = _settle_option(pos, spot, dt, cfg)
                realized_pnl += trade["pnl_per_base_share"]
                trades.append(trade)
                if name == "call":
                    open_call = None
                else:
                    open_put = None

        expiry = row.get("expiry")
        expiry_ok = pd.notna(expiry)

        if expiry_ok and open_put is None and float(row.get("rsi", 50)) <= cfg.rsi_put_entry:
            strike = row.get(f"{put_prefix}_strike")
            premium = row.get(f"{put_prefix}_premium")
            distance = row.get(f"{put_prefix}_distance_pct")
            if (
                pd.notna(strike)
                and pd.notna(premium)
                and pd.notna(distance)
                and premium >= cfg.min_premium_pct_of_spot * spot
            ):
                open_put = {
                    "symbol": symbol,
                    "mode": strike_mode,
                    "type": "put",
                    "entry_date": dt,
                    "expiry": pd.Timestamp(expiry),
                    "entry_spot": spot,
                    "strike": float(strike),
                    "premium": float(premium),
                    "premium_net": float(premium) * (1 - cfg.premium_haircut),
                    "distance_pct": float(distance),
                    "rsi": float(row.get("rsi", np.nan)),
                    "oi": float(row.get(f"{put_prefix}_oi", np.nan)),
                    "volume": float(row.get(f"{put_prefix}_volume", np.nan)),
                }

        if expiry_ok and open_call is None and float(row.get("rsi", 50)) >= cfg.rsi_call_entry:
            strike = row.get(f"{call_prefix}_strike")
            premium = row.get(f"{call_prefix}_premium")
            distance = row.get(f"{call_prefix}_distance_pct")
            if (
                pd.notna(strike)
                and pd.notna(premium)
                and pd.notna(distance)
                and premium >= cfg.min_premium_pct_of_spot * spot
            ):
                open_call = {
                    "symbol": symbol,
                    "mode": strike_mode,
                    "type": "call",
                    "entry_date": dt,
                    "expiry": pd.Timestamp(expiry),
                    "entry_spot": spot,
                    "strike": float(strike),
                    "premium": float(premium),
                    "premium_net": float(premium) * (1 - cfg.premium_haircut),
                    "distance_pct": float(distance),
                    "rsi": float(row.get("rsi", np.nan)),
                    "oi": float(row.get(f"{call_prefix}_oi", np.nan)),
                    "volume": float(row.get(f"{call_prefix}_volume", np.nan)),
                }

        marked_open_intrinsic = 0.0
        for pos in [open_call, open_put]:
            if pos is None:
                continue
            if pos["type"] == "call":
                marked_open_intrinsic += cfg.option_notional_fraction * max(spot - pos["strike"], 0.0)
            else:
                marked_open_intrinsic += cfg.option_notional_fraction * max(pos["strike"] - spot, 0.0)
        equity_value = 1 + ((spot - start_spot) + realized_pnl - marked_open_intrinsic) / start_spot
        curve.append({"date": dt, "symbol": symbol, "equity": equity_value, "close": spot, "realized_pnl": realized_pnl})

    final_date = pd.Timestamp(df["date"].iloc[-1])
    final_spot = float(df["close"].iloc[-1])
    for pos in [open_call, open_put]:
        if pos is not None:
            trade = _settle_option(pos, final_spot, final_date, cfg)
            trade["forced_final_settle"] = True
            realized_pnl += trade["pnl_per_base_share"]
            trades.append(trade)

    trades_df = pd.DataFrame(trades)
    curve_df = pd.DataFrame(curve)
    underlying_return = end_spot / start_spot - 1
    overlay_return = realized_pnl / start_spot
    strategy_return = underlying_return + overlay_return

    if trades_df.empty:
        win_rate = np.nan
        wall_hold_rate = np.nan
        call_count = 0
        put_count = 0
        avg_trade_pnl = np.nan
    else:
        win_rate = float((trades_df["pnl_per_base_share"] > 0).mean())
        wall_hold_rate = float(trades_df["wall_hold"].mean())
        call_count = int((trades_df["type"] == "call").sum())
        put_count = int((trades_df["type"] == "put").sum())
        avg_trade_pnl = float(trades_df["pnl_per_base_share"].mean())

    summary = {
        "symbol": symbol,
        "mode": strike_mode,
        "status": "ok",
        "start_date": pd.Timestamp(df["date"].iloc[0]).date(),
        "end_date": pd.Timestamp(df["date"].iloc[-1]).date(),
        "start_spot": start_spot,
        "end_spot": end_spot,
        "price_days": int(len(df)),
        "underlying_return": float(underlying_return),
        "overlay_return": float(overlay_return),
        "strategy_return": float(strategy_return),
        "excess_return": float(strategy_return - underlying_return),
        "trade_count": int(len(trades_df)),
        "call_count": call_count,
        "put_count": put_count,
        "win_rate": win_rate,
        "wall_hold_rate": wall_hold_rate,
        "avg_trade_pnl_per_base_share": avg_trade_pnl,
        "max_drawdown": max_drawdown(curve_df["equity"]) if not curve_df.empty else np.nan,
    }
    return summary, trades_df, curve_df


def _entry_ok(row: pd.Series, prefix: str, cfg: BacktestConfig, spot: float) -> bool:
    strike = row.get(f"{prefix}_strike")
    premium = row.get(f"{prefix}_premium")
    delta = row.get(f"{prefix}_delta")
    iv = row.get(f"{prefix}_iv")
    if not (pd.notna(strike) and pd.notna(premium) and pd.notna(delta) and pd.notna(iv)):
        return False
    if abs(float(delta)) < cfg.delta_min or abs(float(delta)) > cfg.delta_max:
        return False
    if not (cfg.min_option_iv <= float(iv) <= cfg.max_option_iv):
        return False
    if float(premium) < cfg.min_premium_pct_of_spot * spot:
        return False
    iv_rank = row.get("iv_rank")
    if pd.isna(iv_rank) or float(iv_rank) < cfg.iv_rank_min:
        return False
    return True


def _current_abs_delta(pos: dict, spot: float, dt: pd.Timestamp, row: pd.Series, cfg: BacktestConfig) -> float:
    expiry = pd.Timestamp(pos["expiry"])
    dte = max((expiry - dt).days, 0)
    t_years = max(dte / 365.0, 1 / 365.0)
    vol = row.get("atm_iv")
    if pd.isna(vol) or float(vol) <= 0:
        vol = pos.get("iv")
    if pd.isna(vol) or float(vol) <= 0:
        return np.nan
    opt_type = "CE" if pos["type"] == "call" else "PE"
    delta = bs_delta(spot, float(pos["strike"]), t_years, cfg.risk_free_rate, float(vol), opt_type)
    return abs(delta) if np.isfinite(delta) else np.nan


def backtest_reactive_symbol(panel: pd.DataFrame, symbol: str, cfg: BacktestConfig) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    df = panel[panel["symbol"].eq(symbol)].copy().sort_values("date").reset_index(drop=True)
    if df.empty:
        summary = {"symbol": symbol, "mode": "reactive_wall", "status": "no_price_data"}
        return summary, pd.DataFrame(), pd.DataFrame()

    start_spot = float(df["close"].iloc[0])
    end_spot = float(df["close"].iloc[-1])
    open_put: dict | None = None
    open_call: dict | None = None
    realized_pnl = 0.0
    trades: list[dict] = []
    curve: list[dict] = []
    put_prefix = "put_delta_wall"
    call_prefix = "call_delta_wall"

    for _, row in df.iterrows():
        dt = pd.Timestamp(row["date"])
        spot = float(row["close"])

        for name, pos in [("call", open_call), ("put", open_put)]:
            if pos is not None and dt >= pd.Timestamp(pos["expiry"]):
                trade = _settle_option(pos, spot, dt, cfg)
                realized_pnl += trade["pnl_per_base_share"]
                trades.append(trade)
                if name == "call":
                    open_call = None
                else:
                    open_put = None

        expiry = row.get("expiry")
        expiry_ok = pd.notna(expiry)
        iv_rank = row.get("iv_rank")

        if (
            expiry_ok
            and open_put is None
            and open_call is None
            and pd.notna(iv_rank)
            and float(row.get("rsi", 50)) <= cfg.rsi_put_entry
            and _entry_ok(row, put_prefix, cfg, spot)
        ):
            open_put = {
                "symbol": symbol,
                "mode": "reactive_wall",
                "type": "put",
                "entry_date": dt,
                "expiry": pd.Timestamp(expiry),
                "entry_spot": spot,
                "strike": float(row[f"{put_prefix}_strike"]),
                "premium": float(row[f"{put_prefix}_premium"]),
                "premium_net": float(row[f"{put_prefix}_premium"]) * (1 - cfg.premium_haircut),
                "distance_pct": float(row[f"{put_prefix}_distance_pct"]),
                "rsi": float(row.get("rsi", np.nan)),
                "iv": float(row[f"{put_prefix}_iv"]),
                "delta": float(row[f"{put_prefix}_delta"]),
                "iv_rank": float(iv_rank),
                "oi": float(row.get(f"{put_prefix}_oi", np.nan)),
                "volume": float(row.get(f"{put_prefix}_volume", np.nan)),
                "notional_fraction": cfg.option_notional_fraction,
                "reactive_triggered": False,
            }

        if open_put is not None and open_call is None and expiry_ok:
            current_put_delta = _current_abs_delta(open_put, spot, dt, row, cfg)
            if (
                np.isfinite(current_put_delta)
                and current_put_delta >= cfg.reactive_put_delta_trigger
                and float(row.get("rsi", 50)) >= cfg.reactive_call_rsi_min
                and _entry_ok(row, call_prefix, cfg, spot)
            ):
                call_delta_abs = abs(float(row[f"{call_prefix}_delta"]))
                put_delta_exposure = cfg.option_notional_fraction * current_put_delta
                if call_delta_abs > 0:
                    call_fraction = min(cfg.max_covered_call_fraction, put_delta_exposure / call_delta_abs)
                else:
                    call_fraction = cfg.max_covered_call_fraction
                if call_fraction > 0:
                    open_put["reactive_triggered"] = True
                    open_put["trigger_date"] = dt
                    open_put["trigger_put_abs_delta"] = current_put_delta
                    open_call = {
                        "symbol": symbol,
                        "mode": "reactive_wall",
                        "type": "call",
                        "entry_date": dt,
                        "expiry": pd.Timestamp(expiry),
                        "entry_spot": spot,
                        "strike": float(row[f"{call_prefix}_strike"]),
                        "premium": float(row[f"{call_prefix}_premium"]),
                        "premium_net": float(row[f"{call_prefix}_premium"]) * (1 - cfg.premium_haircut),
                        "distance_pct": float(row[f"{call_prefix}_distance_pct"]),
                        "rsi": float(row.get("rsi", np.nan)),
                        "iv": float(row[f"{call_prefix}_iv"]),
                        "delta": float(row[f"{call_prefix}_delta"]),
                        "iv_rank": float(iv_rank),
                        "oi": float(row.get(f"{call_prefix}_oi", np.nan)),
                        "volume": float(row.get(f"{call_prefix}_volume", np.nan)),
                        "notional_fraction": call_fraction,
                        "triggered_by_put_entry_date": open_put["entry_date"],
                        "trigger_put_abs_delta": current_put_delta,
                    }

        marked_open_intrinsic = 0.0
        for pos in [open_call, open_put]:
            if pos is None:
                continue
            notional_fraction = float(pos.get("notional_fraction", cfg.option_notional_fraction))
            if pos["type"] == "call":
                marked_open_intrinsic += notional_fraction * max(spot - pos["strike"], 0.0)
            else:
                marked_open_intrinsic += notional_fraction * max(pos["strike"] - spot, 0.0)

        equity_value = 1 + ((spot - start_spot) + realized_pnl - marked_open_intrinsic) / start_spot
        curve.append(
            {
                "date": dt,
                "symbol": symbol,
                "equity": equity_value,
                "close": spot,
                "realized_pnl": realized_pnl,
                "open_put": open_put is not None,
                "open_call": open_call is not None,
            }
        )

    final_date = pd.Timestamp(df["date"].iloc[-1])
    final_spot = float(df["close"].iloc[-1])
    for pos in [open_call, open_put]:
        if pos is not None:
            trade = _settle_option(pos, final_spot, final_date, cfg)
            trade["forced_final_settle"] = True
            realized_pnl += trade["pnl_per_base_share"]
            trades.append(trade)

    trades_df = pd.DataFrame(trades)
    curve_df = pd.DataFrame(curve)
    underlying_return = end_spot / start_spot - 1
    overlay_return = realized_pnl / start_spot
    strategy_return = underlying_return + overlay_return

    if trades_df.empty:
        win_rate = np.nan
        wall_hold_rate = np.nan
        call_count = 0
        put_count = 0
        avg_trade_pnl = np.nan
        reactive_call_count = 0
    else:
        win_rate = float((trades_df["pnl_per_base_share"] > 0).mean())
        wall_hold_rate = float(trades_df["wall_hold"].mean())
        call_count = int((trades_df["type"] == "call").sum())
        put_count = int((trades_df["type"] == "put").sum())
        avg_trade_pnl = float(trades_df["pnl_per_base_share"].mean())
        reactive_call_count = call_count

    summary = {
        "symbol": symbol,
        "mode": "reactive_wall",
        "status": "ok",
        "start_date": pd.Timestamp(df["date"].iloc[0]).date(),
        "end_date": pd.Timestamp(df["date"].iloc[-1]).date(),
        "start_spot": start_spot,
        "end_spot": end_spot,
        "price_days": int(len(df)),
        "underlying_return": float(underlying_return),
        "overlay_return": float(overlay_return),
        "strategy_return": float(strategy_return),
        "excess_return": float(strategy_return - underlying_return),
        "trade_count": int(len(trades_df)),
        "put_count": put_count,
        "reactive_call_count": reactive_call_count,
        "win_rate": win_rate,
        "wall_hold_rate": wall_hold_rate,
        "avg_trade_pnl_per_base_share": avg_trade_pnl,
        "max_drawdown": max_drawdown(curve_df["equity"]) if not curve_df.empty else np.nan,
    }
    return summary, trades_df, curve_df


def backtest_all(panel: pd.DataFrame, cfg: BacktestConfig, strike_mode: str = "wall") -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    summaries = []
    trades = []
    curves = []
    for symbol in cfg.symbols:
        summary, trades_df, curve_df = backtest_symbol(panel, symbol, cfg, strike_mode=strike_mode)
        summaries.append(summary)
        if not trades_df.empty:
            trades.append(trades_df)
        if not curve_df.empty:
            curves.append(curve_df)

    summary_df = pd.DataFrame(summaries)
    trades_all = pd.concat(trades, ignore_index=True) if trades else pd.DataFrame()
    curves_all = pd.concat(curves, ignore_index=True) if curves else pd.DataFrame()
    return summary_df, trades_all, curves_all


def backtest_reactive_all(panel: pd.DataFrame, cfg: BacktestConfig) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    summaries = []
    trades = []
    curves = []
    for symbol in cfg.symbols:
        summary, trades_df, curve_df = backtest_reactive_symbol(panel, symbol, cfg)
        summaries.append(summary)
        if not trades_df.empty:
            trades.append(trades_df)
        if not curve_df.empty:
            curves.append(curve_df)

    summary_df = pd.DataFrame(summaries)
    trades_all = pd.concat(trades, ignore_index=True) if trades else pd.DataFrame()
    curves_all = pd.concat(curves, ignore_index=True) if curves else pd.DataFrame()
    return summary_df, trades_all, curves_all


def save_outputs(
    summary_wall: pd.DataFrame,
    trades_wall: pd.DataFrame,
    curves_wall: pd.DataFrame,
    summary_fixed: pd.DataFrame | None,
    trades_fixed: pd.DataFrame | None,
    curves_fixed: pd.DataFrame | None,
    cfg: BacktestConfig,
    summary_reactive: pd.DataFrame | None = None,
    trades_reactive: pd.DataFrame | None = None,
    curves_reactive: pd.DataFrame | None = None,
) -> None:
    out = Path(cfg.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    summary_wall.to_csv(out / "summary_wall.csv", index=False)
    trades_wall.to_csv(out / "trades_wall.csv", index=False)
    curves_wall.to_csv(out / "curves_wall.csv", index=False)
    if summary_fixed is not None:
        summary_fixed.to_csv(out / "summary_fixed_otm.csv", index=False)
    if trades_fixed is not None:
        trades_fixed.to_csv(out / "trades_fixed_otm.csv", index=False)
    if curves_fixed is not None:
        curves_fixed.to_csv(out / "curves_fixed_otm.csv", index=False)
    if summary_reactive is not None:
        summary_reactive.to_csv(out / "summary_reactive_wall.csv", index=False)
    if trades_reactive is not None:
        trades_reactive.to_csv(out / "trades_reactive_wall.csv", index=False)
    if curves_reactive is not None:
        curves_reactive.to_csv(out / "curves_reactive_wall.csv", index=False)
    pd.Series(asdict(cfg)).to_json(out / "config.json", indent=2)
