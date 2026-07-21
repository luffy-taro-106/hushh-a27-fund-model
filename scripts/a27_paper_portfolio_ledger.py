from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from io import TextIOWrapper
import json
import math
from pathlib import Path
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile


ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "outputs/india_a27_paper_model/India_A27_Model_v0.2.xlsx"
OUT_DIR = ROOT / "outputs/a27_paper_trading_dashboard"
CACHE_DIR = OUT_DIR / "cache/nse_exact"
OUT_JSON = OUT_DIR / "paper-ledger.json"
OUT_REPORT = OUT_DIR / "report.md"

START_DATE = date(2026, 6, 29)
TREASURY_REFERENCE_AUCTION_DATE = date(2026, 6, 24)
TREASURY_ISSUE_DATE = date(2026, 6, 25)
TREASURY_TRADE_DATE = START_DATE
# RBI and NSE standardise outright secondary-market G-Sec settlement to T+1.
TREASURY_SETTLEMENT_DATE = date(2026, 6, 30)
# The paper model waits until the trading day after settlement before pledging so
# it never assumes that securities credited late on T+1 were available intraday.
TREASURY_PLEDGE_DATE = date(2026, 7, 1)

INITIAL_NAV = 1_000_000.0
EQUITY_TARGET = 780_000.0
TREASURY_TARGET = 220_000.0
TREASURY_HAIRCUT = 0.10
TREASURY_FACE_PER_TENOR = 110_000.0
PLEDGE_CHARGE_PER_ISIN = 30.0
GST_RATE = 0.18

MARGIN_PER_NIFTY_SPREAD = 37_200.0
MAX_RAMP_SPREADS = 2
MAX_NORMAL_SPREADS = 5
MIN_FREE_COLLATERAL = 10_000.0
NIFTY_LOT_SIZE = 65
NIFTY_OTM_PCT = 0.01
NIFTY_SPREAD_WIDTH = 100.0
NIFTY_STRIKE_STEP = 50.0
MIN_NET_CREDIT_POINTS = 10.0

# Zerodha charge schedule checked on 2026-07-13. These are estimates because a
# paper account has no broker contract note and statutory charges can be rounded
# at contract-note level.
EQUITY_STT_RATE = 0.001
EQUITY_EXCHANGE_RATE = 0.0000307
SEBI_RATE = 0.000001
EQUITY_STAMP_RATE = 0.00015
IPFT_RATE = 0.01 / 10_000_000

OPTION_BROKERAGE_PER_ORDER = 20.0
OPTION_STT_SELL_RATE = 0.0015
OPTION_EXCHANGE_RATE = 0.0003553
OPTION_STAMP_BUY_RATE = 0.00003

RBI_AUCTION_RESULT_URL = (
    "https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=63005"
)
NSE_TBILL_LISTING_URL = (
    "https://nsearchives.nseindia.com/content/circulars/CML74854.pdf"
)
NSE_CM_TRADING_URL = (
    "https://www.nseindia.com/static/products-services/traded-on-cm"
)
NSE_20260629_BHAVCOPY_URL = (
    "https://nsearchives.nseindia.com/content/cm/"
    "BhavCopy_NSE_CM_0_0_0_20260629_F_0000.csv.zip"
)
ZERODHA_CHARGES_URL = "https://zerodha.com/charges/"

SYMBOL_ALIASES = {"TATAMOTORS": "TMPV"}

XML_NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


@dataclass(frozen=True)
class TrancheSpec:
    key: str
    amount_col: str
    trigger_col: str
    order: int
    phase_start_session: int
    phase_end_session: int


TRANCHES = [
    TrancheSpec("T1", "T1 Rs", "Entry Upper", 1, 1, 30),
    TrancheSpec("T2", "T2 Rs", "Entry Mid", 2, 31, 60),
    TrancheSpec("T3", "T3 Rs", "Entry Lower", 3, 61, 90),
]

TRANCHE_PHASES = {
    tranche.key: {
        "startSession": tranche.phase_start_session,
        "endSession": tranche.phase_end_session,
    }
    for tranche in TRANCHES
}


@dataclass(frozen=True)
class TreasurySpec:
    tenor_days: int
    symbol: str
    isin: str
    issue_price_per_100: float
    execution_price_per_100: float
    ytm: float
    maturity: date


TREASURY_SPECS = [
    # RBI's 24-Jun weighted-average yields are rolled from the 25-Jun issue date
    # to the 29-Jun trade date. The derived prices (97.4146 and 94.7315) are
    # rounded upward to NSE's tradable Rs 0.01 tick for a conservative buy fill.
    TreasurySpec(
        182,
        "182D241226",
        "IN002026Y121",
        97.3580,
        97.42,
        0.054423,
        date(2026, 12, 24),
    ),
    TreasurySpec(
        364,
        "364D240627",
        "IN002026Z128",
        94.6761,
        94.74,
        0.056387,
        date(2027, 6, 24),
    ),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build the India A27 day-by-day ultra-real paper ledger."
    )
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=date.today(),
        help="Requested as-of date in YYYY-MM-DD format (default: today).",
    )
    return parser.parse_args()


def nse_headers() -> dict[str, str]:
    return {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36"
        ),
        "Accept": "text/csv,application/zip,*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.nseindia.com/",
    }


def clean_col(value: object) -> str:
    return " ".join(str(value).strip().replace("₹", "Rs").split())


def as_float(value: object, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def round2(value: float) -> float:
    return round(float(value) + 1e-10, 2)


def iter_weekdays(start: date, end: date) -> list[date]:
    out: list[date] = []
    current = start
    while current <= end:
        if current.weekday() < 5:
            out.append(current)
        current += timedelta(days=1)
    return out


def download_url(url: str, target: Path) -> Path | None:
    if target.exists() and target.stat().st_size > 100:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers=nse_headers())
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status != 200:
                return None
            body = response.read()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
        return None
    if len(body) < 100:
        return None
    target.write_bytes(body)
    time.sleep(0.01)
    return target


def cm_url(dt: date) -> str:
    return (
        "https://archives.nseindia.com/products/content/"
        f"sec_bhavdata_full_{dt:%d%m%Y}.csv"
    )


def fo_url(dt: date) -> str:
    return (
        "https://archives.nseindia.com/content/fo/"
        f"BhavCopy_NSE_FO_0_0_0_{dt:%Y%m%d}_F_0000.csv.zip"
    )


def index_url(dt: date) -> str:
    return f"https://archives.nseindia.com/content/indices/ind_close_all_{dt:%d%m%Y}.csv"


def csv_rows_from_path(path: Path) -> list[dict[str, str]]:
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
            if not names:
                return []
            with archive.open(names[0]) as raw:
                reader = csv.DictReader(TextIOWrapper(raw, encoding="utf-8-sig"))
                return [
                    {clean_col(key): (value or "").strip() for key, value in row.items()}
                    for row in reader
                ]
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return [
            {clean_col(key): (value or "").strip() for key, value in row.items()}
            for row in reader
        ]


def load_cm_day(dt: date, symbols: set[str]) -> dict[str, dict]:
    path = download_url(cm_url(dt), CACHE_DIR / "cm" / f"{dt:%Y%m%d}_0.csv")
    if path is None:
        return {}
    out: dict[str, dict] = {}
    for row in csv_rows_from_path(path):
        symbol = row.get("SYMBOL", "")
        if row.get("SERIES") != "EQ" or symbol not in symbols:
            continue
        out[symbol] = {
            "date": dt.isoformat(),
            "symbol": symbol,
            "open": as_float(row.get("OPEN_PRICE")),
            "high": as_float(row.get("HIGH_PRICE")),
            "low": as_float(row.get("LOW_PRICE")),
            "close": as_float(row.get("CLOSE_PRICE")),
            "vwap": as_float(row.get("AVG_PRICE"), as_float(row.get("CLOSE_PRICE"))),
            "volume": int(as_float(row.get("TTL_TRD_QNTY"))),
            "sourcePath": str(path.relative_to(ROOT)),
            "sourceUrl": cm_url(dt),
        }
    return out


def load_cm_history(
    start: date, requested_end: date, symbols: set[str]
) -> tuple[dict[date, dict[str, dict]], date]:
    panel: dict[date, dict[str, dict]] = {}
    for dt in iter_weekdays(start, requested_end):
        day = load_cm_day(dt, symbols)
        if day:
            panel[dt] = day
    if not panel:
        raise RuntimeError("No A27 cash-market rows were available from NSE archives.")
    return panel, max(panel)


def load_fo_day(dt: date) -> list[dict]:
    path = download_url(fo_url(dt), CACHE_DIR / "fo" / f"{dt:%Y%m%d}_0.zip")
    if path is None:
        return []
    out: list[dict] = []
    for row in csv_rows_from_path(path):
        if (
            row.get("FinInstrmTp") != "IDO"
            or row.get("TckrSymb") != "NIFTY"
            or row.get("OptnTp") not in {"PE", "CE"}
        ):
            continue
        try:
            expiry = date.fromisoformat(row["XpryDt"])
        except (KeyError, ValueError):
            continue
        out.append(
            {
                "date": dt,
                "expiry": expiry,
                "strike": as_float(row.get("StrkPric")),
                "optionType": row.get("OptnTp"),
                "open": as_float(row.get("OpnPric")),
                "high": as_float(row.get("HghPric")),
                "low": as_float(row.get("LwPric")),
                "close": as_float(row.get("ClsPric")),
                "settlement": as_float(row.get("SttlmPric")),
                "underlying": as_float(row.get("UndrlygPric")),
                "volume": int(as_float(row.get("TtlTradgVol"))),
                "openInterest": int(as_float(row.get("OpnIntrst"))),
                "lotSize": int(as_float(row.get("NewBrdLotQty"), NIFTY_LOT_SIZE)),
                "sourcePath": str(path.relative_to(ROOT)),
                "sourceUrl": fo_url(dt),
            }
        )
    return out


def load_index_day(dt: date) -> dict | None:
    path = download_url(
        index_url(dt), CACHE_DIR / "index" / f"ind_close_all_{dt:%d%m%Y}.csv"
    )
    if path is None:
        return None
    for row in csv_rows_from_path(path):
        name = row.get("Index Name", "").upper().replace(" ", "")
        if name == "NIFTY50":
            return {
                "date": dt,
                "open": as_float(row.get("Open Index Value")),
                "high": as_float(row.get("High Index Value")),
                "low": as_float(row.get("Low Index Value")),
                "close": as_float(row.get("Closing Index Value")),
                "sourceUrl": index_url(dt),
                "sourcePath": str(path.relative_to(ROOT)),
            }
    return None


def load_index_history(start: date, end: date) -> list[dict]:
    rows: list[dict] = []
    for dt in iter_weekdays(start, end):
        row = load_index_day(dt)
        if row:
            rows.append(row)
    if not rows:
        raise RuntimeError("No NIFTY index history was available from NSE archives.")
    return sorted(rows, key=lambda item: item["date"])


def _xlsx_cell_value(cell: ET.Element, shared_strings: list[str]) -> object:
    cell_type = cell.attrib.get("t")
    value_node = cell.find("m:v", XML_NS)
    if cell_type == "inlineStr":
        return "".join(
            node.text or "" for node in cell.findall(".//m:t", XML_NS)
        )
    if value_node is None:
        return None
    raw = value_node.text or ""
    if cell_type == "s":
        return shared_strings[int(raw)] if raw else ""
    if cell_type in {"str", "e"}:
        return raw
    if cell_type == "b":
        return raw == "1"
    try:
        return float(raw)
    except ValueError:
        return raw


def load_xlsx_sheet(path: Path, sheet_name: str) -> dict[str, object]:
    with zipfile.ZipFile(path) as archive:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared_strings = [
                "".join(node.text or "" for node in item.findall(".//m:t", XML_NS))
                for item in root.findall("m:si", XML_NS)
            ]
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rels_root = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        rels = {item.attrib["Id"]: item.attrib["Target"] for item in rels_root}
        target = None
        sheets = workbook.find("m:sheets", XML_NS)
        if sheets is None:
            raise RuntimeError(f"Workbook {path} has no sheets collection")
        for sheet in sheets:
            if sheet.attrib.get("name") == sheet_name:
                rel_id = sheet.attrib[f"{{{XML_NS['r']}}}id"]
                target = rels[rel_id].lstrip("/")
                break
        if target is None:
            raise KeyError(f"Sheet {sheet_name!r} not found in {path}")
        if not target.startswith("xl/"):
            target = f"xl/{target}"
        sheet_root = ET.fromstring(archive.read(target))
        return {
            cell.attrib["r"]: _xlsx_cell_value(cell, shared_strings)
            for cell in sheet_root.findall(".//m:sheetData/m:row/m:c", XML_NS)
        }


def column_name(number: int) -> str:
    name = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        name = chr(65 + remainder) + name
    return name


def sheet_table(cells: dict[str, object], header_row: int) -> list[dict[str, object]]:
    headers: dict[int, str] = {}
    for column in range(1, 60):
        value = cells.get(f"{column_name(column)}{header_row}")
        if value is not None:
            headers[column] = clean_col(value)
    rows: list[dict[str, object]] = []
    row_number = header_row + 1
    while row_number < header_row + 500:
        values = {
            header: cells.get(f"{column_name(column)}{row_number}")
            for column, header in headers.items()
        }
        if not any(value is not None for value in values.values()):
            if row_number > header_row + 40:
                break
        else:
            rows.append(values)
        row_number += 1
    return rows


def load_targets() -> list[dict]:
    target_rows = sheet_table(load_xlsx_sheet(WORKBOOK, "Target Weights"), 4)
    entry_rows = sheet_table(load_xlsx_sheet(WORKBOOK, "Entry Ranges"), 4)
    entries = {
        int(as_float(row.get("Rank"))): row
        for row in entry_rows
        if as_float(row.get("Rank")) > 0
    }
    out: list[dict] = []
    for row in target_rows:
        rank = int(as_float(row.get("Rank")))
        if rank <= 0 or rank > 27:
            continue
        entry = entries.get(rank, {})
        ticker = str(row.get("Ticker") or "").strip()
        out.append(
            {
                "Rank": rank,
                "Ticker": ticker,
                "nseSymbol": SYMBOL_ALIASES.get(ticker, ticker),
                "Company": str(row.get("Company") or "").strip(),
                "Sector": str(row.get("Sector") or "").strip(),
                "Equity Sleeve %": as_float(row.get("Equity Sleeve %")),
                "NAV %": as_float(row.get("NAV %")),
                "Target Rs": as_float(row.get("Target Rs")),
                "T1 Rs": as_float(row.get("T1 Rs")),
                "T2 Rs": as_float(row.get("T2 Rs")),
                "T3 Rs": as_float(row.get("T3 Rs")),
                "Entry Upper": as_float(entry.get("Entry Upper")),
                "Entry Mid": as_float(entry.get("Entry Mid")),
                "Entry Lower": as_float(entry.get("Entry Lower")),
                "No-Chase": as_float(entry.get("No-Chase")),
                "Confidence": str(entry.get("Confidence") or "").strip(),
            }
        )
    if len(out) != 27:
        raise RuntimeError(f"Expected 27 A27 targets, found {len(out)}")
    return sorted(out, key=lambda item: item["Rank"])


def equity_buy_charges(gross: float) -> dict[str, float]:
    stt = gross * EQUITY_STT_RATE
    exchange = gross * EQUITY_EXCHANGE_RATE
    sebi = gross * SEBI_RATE
    ipft = gross * IPFT_RATE
    stamp = gross * EQUITY_STAMP_RATE
    gst = (exchange + sebi + ipft) * GST_RATE
    total = stt + exchange + sebi + ipft + stamp + gst
    return {
        "brokerage": 0.0,
        "stt": round2(stt),
        "exchange": round2(exchange),
        "sebi": round2(sebi),
        "ipft": round2(ipft),
        "stamp": round2(stamp),
        "gst": round2(gst),
        "total": round2(total),
    }


def max_quantity_with_charges(budget: float, price: float) -> tuple[int, float, dict[str, float]]:
    quantity = int(math.floor(budget / price)) if price > 0 else 0
    while quantity > 0:
        gross = round2(quantity * price)
        charges = equity_buy_charges(gross)
        if gross + charges["total"] <= budget + 0.005:
            return quantity, gross, charges
        quantity -= 1
    return 0, 0.0, equity_buy_charges(0.0)


def price_state(price: float, target: dict) -> str:
    if price > target["No-Chase"]:
        return "ABOVE_NOCHASE"
    if price <= target["Entry Lower"]:
        return "READY_T3"
    if price <= target["Entry Mid"]:
        return "READY_T2"
    if price <= target["Entry Upper"]:
        return "READY_T1"
    return "WAIT"


def build_equity_book(
    targets: list[dict], cm_panel: dict[date, dict[str, dict]], as_of: date
) -> tuple[list[dict], list[dict], list[dict]]:
    trading_dates = sorted(cm_panel)
    current_session = len(trading_dates)
    ledger: list[dict] = []
    orders: list[dict] = []
    holdings: list[dict] = []

    for target in targets:
        symbol = target["nseSymbol"]
        model_ticker = target["Ticker"]
        fills: list[dict] = []
        tranche_progress: dict[str, int] = {}
        next_eligible_index = 0
        previous_tranche_complete = True

        for tranche in TRANCHES:
            budget = target[tranche.amount_col]
            trigger = target[tranche.trigger_col]
            tranche_fills: list[dict] = []
            first_touch = None
            first_eligible_date = None
            no_whole_share = False

            # Construction is phase-gated across the portfolio: T1 opens in sessions
            # 1-30, T2 cannot open before session 31, and T3 cannot open before
            # session 61. A missed earlier tranche carries forward for the same name;
            # it is never skipped or reallocated to another ticker.
            phase_start_index = tranche.phase_start_session - 1
            eligible_index = max(next_eligible_index, phase_start_index)
            phase_open = current_session >= tranche.phase_start_session
            if (
                phase_open
                and previous_tranche_complete
                and eligible_index < len(trading_dates)
            ):
                first_eligible_date = trading_dates[eligible_index]
                day_one_budget = round2(budget / 2.0)
                session_budgets = [day_one_budget, round2(budget - day_one_budget)]

                for session_number, session_budget in enumerate(
                    session_budgets, start=1
                ):
                    session_fill = None
                    session_start_index = max(next_eligible_index, phase_start_index)
                    for market_index in range(session_start_index, len(trading_dates)):
                        dt = trading_dates[market_index]
                        market = cm_panel[dt].get(symbol)
                        if market is None or market["low"] > trigger:
                            continue

                        if first_touch is None:
                            first_touch = dt
                        fill_price = round2(min(market["vwap"], trigger))
                        quantity, gross, charges = max_quantity_with_charges(
                            session_budget, fill_price
                        )
                        if quantity <= 0:
                            no_whole_share = True
                            break

                        total_cost = round2(gross + charges["total"])
                        settlement_date = (
                            trading_dates[market_index + 1].isoformat()
                            if market_index + 1 < len(trading_dates)
                            else None
                        )
                        session_fill = {
                            "date": dt.isoformat(),
                            "portfolioSession": market_index + 1,
                            "constructionPhase": tranche.key,
                            "executionSession": session_number,
                            "executionSessionsRequired": 2,
                            "sessionBudget": session_budget,
                            "settlementDate": settlement_date,
                            "settlementStatus": (
                                "CONFIRMED_T1" if settlement_date else "PENDING_T1"
                            ),
                            "quantity": quantity,
                            "price": fill_price,
                            "grossValue": gross,
                            "charges": charges,
                            "totalCost": total_cost,
                            "unspentCash": round2(session_budget - total_cost),
                            "dayOpen": round2(market["open"]),
                            "dayHigh": round2(market["high"]),
                            "dayLow": round2(market["low"]),
                            "dayClose": round2(market["close"]),
                            "dayVwap": round2(market["vwap"]),
                            "volume": market["volume"],
                            "sourcePath": market["sourcePath"],
                            "sourceUrl": market["sourceUrl"],
                            "fillPolicy": (
                                f"Excel VWAP schedule session {session_number}/2: filled "
                                "when the NSE daily low touched the tranche limit; paper "
                                "price is min(NSE AVG_PRICE, trigger). The next slice or "
                                "tranche cannot execute in the same NSE session."
                            ),
                        }
                        tranche_fills.append(session_fill)
                        fills.append({"tranche": tranche.key, **session_fill})
                        ledger.append(
                            {
                                "date": dt.isoformat(),
                                "portfolioSession": market_index + 1,
                                "constructionPhase": tranche.key,
                                "assetClass": "Equity",
                                "type": "BUY",
                                "ticker": symbol,
                                "modelTicker": model_ticker,
                                "company": target["Company"],
                                "tranche": tranche.key,
                                "executionSession": session_number,
                                "executionSessionsRequired": 2,
                                "sessionBudget": session_budget,
                                "settlementDate": settlement_date,
                                "settlementStatus": session_fill["settlementStatus"],
                                "product": "CNC",
                                "orderType": "VWAP_LIMIT",
                                "quantity": quantity,
                                "price": fill_price,
                                "grossValue": gross,
                                "charges": charges["total"],
                                "cashFlow": -total_cost,
                                "value": gross,
                                "source": (
                                    "NSE CM bhavcopy; Excel two-session VWAP "
                                    f"slice {session_number}/2"
                                ),
                                "sourceUrl": market["sourceUrl"],
                            }
                        )
                        # The next execution for this ticker cannot be earlier than
                        # the following completed market session.
                        next_eligible_index = market_index + 1
                        break

                    if session_fill is None:
                        break

            current_market = cm_panel[as_of].get(symbol)
            current_close = current_market["close"] if current_market else 0.0
            tranche_progress[tranche.key] = len(tranche_fills)
            if len(tranche_fills) == 2:
                status = "EXECUTED"
                previous_tranche_complete = True
            elif len(tranche_fills) == 1:
                status = "PARTIAL"
                previous_tranche_complete = False
            elif not phase_open:
                status = "PHASE_WAIT"
                previous_tranche_complete = False
            elif not previous_tranche_complete:
                status = "SEQUENCE_WAIT"
            elif no_whole_share:
                status = "NO_WHOLE_SHARE"
                previous_tranche_complete = False
            elif first_touch is not None:
                status = "NO_WHOLE_SHARE"
                previous_tranche_complete = False
            elif current_close > target["No-Chase"]:
                status = "HALT"
                previous_tranche_complete = False
            else:
                status = "WAIT"
                previous_tranche_complete = False

            tranche_quantity = sum(fill["quantity"] for fill in tranche_fills)
            tranche_gross = round2(
                sum(fill["grossValue"] for fill in tranche_fills)
            )
            tranche_charges = round2(
                sum(fill["charges"]["total"] for fill in tranche_fills)
            )
            tranche_cost = round2(
                sum(fill["totalCost"] for fill in tranche_fills)
            )
            orders.append(
                {
                    "order": len(orders) + 1,
                    "ticker": symbol,
                    "modelTicker": model_ticker,
                    "company": target["Company"],
                    "tranche": tranche.key,
                    "phaseStartSession": tranche.phase_start_session,
                    "phaseEndSession": tranche.phase_end_session,
                    "phaseOpen": phase_open,
                    "targetAmount": round2(budget),
                    "trigger": round2(trigger),
                    "firstEligibleDate": (
                        first_eligible_date.isoformat() if first_eligible_date else None
                    ),
                    "firstTouchDate": first_touch.isoformat() if first_touch else None,
                    "executionSessionsRequired": 2,
                    "executionSessionsCompleted": len(tranche_fills),
                    "remainingSessions": 2 - len(tranche_fills),
                    "currentClose": round2(current_close),
                    "currentState": price_state(current_close, target),
                    "quantity": tranche_quantity,
                    "averageFillPrice": (
                        round2(tranche_gross / tranche_quantity)
                        if tranche_quantity
                        else 0.0
                    ),
                    "value": tranche_gross,
                    "charges": tranche_charges,
                    "totalCost": tranche_cost,
                    "fills": tranche_fills,
                    "status": status,
                }
            )

        quantity = sum(item["quantity"] for item in fills)
        gross_cost = sum(item["grossValue"] for item in fills)
        charges = sum(item["charges"]["total"] for item in fills)
        total_cost = gross_cost + charges
        current_market = cm_panel[as_of].get(symbol)
        current_close = current_market["close"] if current_market else 0.0
        market_value = quantity * current_close
        holdings.append(
            {
                "rank": target["Rank"],
                "ticker": symbol,
                "modelTicker": model_ticker,
                "company": target["Company"],
                "sector": target["Sector"],
                "target": round2(target["Target Rs"]),
                "targetWeight": target["NAV %"],
                "currentClose": round2(current_close),
                "currentState": price_state(current_close, target),
                "filledTranches": [
                    tranche.key
                    for tranche in TRANCHES
                    if tranche_progress.get(tranche.key) == 2
                ],
                "partialTranches": [
                    tranche.key
                    for tranche in TRANCHES
                    if tranche_progress.get(tranche.key) == 1
                ],
                "trancheProgress": tranche_progress,
                "fills": fills,
                "quantity": quantity,
                "avgCost": round2(total_cost / quantity) if quantity else 0.0,
                "grossCost": round2(gross_cost),
                "charges": round2(charges),
                "cost": round2(total_cost),
                "marketValue": round2(market_value),
                "unrealizedPnl": round2(market_value - total_cost),
                "fillPctOfTarget": round(total_cost / target["Target Rs"], 6)
                if target["Target Rs"]
                else 0.0,
            }
        )
    return ledger, orders, holdings


def validate_equity_session_sequence(
    equity_ledger: list[dict], orders: list[dict]
) -> None:
    """Fail closed if a future change breaks the Excel session schedule."""
    ticker_dates: set[tuple[str, str]] = set()
    for fill in equity_ledger:
        key = (fill["ticker"], fill["date"])
        if key in ticker_dates:
            raise RuntimeError(
                f"Same-session execution violation for {fill['ticker']} on {fill['date']}"
            )
        ticker_dates.add(key)
        phase = TRANCHE_PHASES[fill["tranche"]]
        if fill["portfolioSession"] < phase["startSession"]:
            raise RuntimeError(
                f"Phase-gate violation for {fill['ticker']} {fill['tranche']}: "
                f"session {fill['portfolioSession']} precedes session "
                f"{phase['startSession']}"
            )

    orders_by_ticker: dict[str, list[dict]] = {}
    for order in orders:
        orders_by_ticker.setdefault(order["ticker"], []).append(order)

    for ticker, ticker_orders in orders_by_ticker.items():
        previous_last_date: str | None = None
        previous_complete = True
        for order in sorted(ticker_orders, key=lambda item: item["order"]):
            fills = order["fills"]
            sessions = [fill["executionSession"] for fill in fills]
            fill_dates = [fill["date"] for fill in fills]
            if sessions != list(range(1, len(fills) + 1)):
                raise RuntimeError(
                    f"VWAP session numbering violation for {ticker} {order['tranche']}"
                )
            if fill_dates != sorted(set(fill_dates)):
                raise RuntimeError(
                    f"VWAP fill dates are not unique and increasing for {ticker} "
                    f"{order['tranche']}"
                )
            if fills and not previous_complete:
                raise RuntimeError(
                    f"Tranche sequencing violation for {ticker} {order['tranche']}"
                )
            if fills and previous_last_date and fill_dates[0] <= previous_last_date:
                raise RuntimeError(
                    f"T+1 sequencing violation for {ticker} {order['tranche']}"
                )
            if any(
                fill["portfolioSession"] < order["phaseStartSession"]
                for fill in fills
            ):
                raise RuntimeError(
                    f"Construction phase violation for {ticker} {order['tranche']}"
                )
            if len(fills) == 2:
                previous_complete = True
                previous_last_date = fill_dates[-1]
            else:
                previous_complete = False


def treasury_mark_value(spec: TreasurySpec, as_of: date) -> float:
    if as_of < TREASURY_TRADE_DATE:
        return 0.0
    remaining_days = max((spec.maturity - as_of).days, 0)
    price = (
        100.0
        if remaining_days == 0
        else 100.0 / (1.0 + spec.ytm * remaining_days / 365.0)
    )
    return TREASURY_FACE_PER_TENOR * price / 100.0


def build_treasury_book(as_of: date) -> tuple[dict, list[dict]]:
    positions: list[dict] = []
    ledger: list[dict] = []
    total_cost = 0.0
    total_market_value = 0.0
    for spec in TREASURY_SPECS:
        purchase_cost = (
            TREASURY_FACE_PER_TENOR * spec.execution_price_per_100 / 100.0
        )
        market_value = treasury_mark_value(spec, as_of)
        if as_of >= TREASURY_TRADE_DATE:
            total_cost += purchase_cost
            total_market_value += market_value
        status = "PLANNED"
        if as_of >= TREASURY_TRADE_DATE:
            status = "TRADED"
        if as_of >= TREASURY_SETTLEMENT_DATE:
            status = "SETTLED"
        if as_of >= TREASURY_PLEDGE_DATE:
            status = "PLEDGED"
        position = {
            "instrument": f"{spec.tenor_days}-day Government of India Treasury Bill",
            "tenorDays": spec.tenor_days,
            "symbol": spec.symbol,
            "tradeDate": TREASURY_TRADE_DATE.isoformat(),
            "bidDate": None,
            "auctionDate": TREASURY_REFERENCE_AUCTION_DATE.isoformat(),
            "issueDate": TREASURY_ISSUE_DATE.isoformat(),
            "settlementDate": TREASURY_SETTLEMENT_DATE.isoformat(),
            "maturityDate": spec.maturity.isoformat(),
            "faceValue": TREASURY_FACE_PER_TENOR,
            "unitFaceValue": 100.0,
            "quantity": int(TREASURY_FACE_PER_TENOR / 100),
            "issueWeightedAveragePricePer100": spec.issue_price_per_100,
            "allotmentPricePer100": spec.issue_price_per_100,
            "executionPricePer100": spec.execution_price_per_100,
            "weightedAverageYield": spec.ytm,
            "purchaseCost": round2(purchase_cost)
            if as_of >= TREASURY_TRADE_DATE
            else 0.0,
            "marketValue": round2(market_value),
            "accruedDiscount": round2(market_value - purchase_cost)
            if as_of >= TREASURY_TRADE_DATE
            else 0.0,
            "haircut": TREASURY_HAIRCUT,
            "collateralValue": round2(market_value * (1.0 - TREASURY_HAIRCUT))
            if as_of >= TREASURY_PLEDGE_DATE
            else 0.0,
            "pledgeDate": TREASURY_PLEDGE_DATE.isoformat()
            if as_of >= TREASURY_PLEDGE_DATE
            else None,
            "status": status,
            "isin": spec.isin,
            "executionVenue": "NSE capital-market secondary route (paper benchmark fill)",
            "pricingBasis": (
                "RBI 24-Jun weighted-average yield rolled to 29-Jun remaining tenor; "
                "rounded upward to NSE's Rs 0.01 tick."
            ),
            "sourceUrl": RBI_AUCTION_RESULT_URL,
        }
        positions.append(position)
        if as_of >= TREASURY_TRADE_DATE:
            ledger.append(
                {
                    "date": TREASURY_TRADE_DATE.isoformat(),
                    "assetClass": "Treasury",
                    "type": "BUY",
                    "ticker": spec.symbol,
                    "company": "Government of India",
                    "contract": f"{spec.tenor_days}D T-bill, maturity {spec.maturity}",
                    "quantity": position["quantity"],
                    "faceValue": TREASURY_FACE_PER_TENOR,
                    "price": spec.execution_price_per_100,
                    "cashFlow": -round2(purchase_cost),
                    "value": round2(purchase_cost),
                    "settlementDate": TREASURY_SETTLEMENT_DATE.isoformat(),
                    "source": (
                        "29-Jun secondary-market paper fill from RBI WAY yield, "
                        "rounded up to NSE tick"
                    ),
                    "sourceUrl": RBI_AUCTION_RESULT_URL,
                }
            )

    pledge_charges = 0.0
    if as_of >= TREASURY_PLEDGE_DATE:
        pledge_charges = round2(
            len(TREASURY_SPECS) * PLEDGE_CHARGE_PER_ISIN * (1.0 + GST_RATE)
        )
        ledger.append(
            {
                "date": TREASURY_PLEDGE_DATE.isoformat(),
                "assetClass": "Treasury",
                "type": "PLEDGE_FEE",
                "ticker": "GOI-TBILL",
                "contract": "Two T-bill ISIN pledge requests",
                "quantity": 2,
                "price": round2(PLEDGE_CHARGE_PER_ISIN * (1.0 + GST_RATE)),
                "cashFlow": -pledge_charges,
                "value": pledge_charges,
                "source": "Zerodha pledge charge: Rs 30 + GST per ISIN",
                "sourceUrl": ZERODHA_CHARGES_URL,
            }
        )

    uninvested_cash = (
        TREASURY_TARGET - total_cost if as_of >= TREASURY_TRADE_DATE else TREASURY_TARGET
    )
    usable_collateral = (
        total_market_value * (1.0 - TREASURY_HAIRCUT)
        if as_of >= TREASURY_PLEDGE_DATE
        else 0.0
    )
    treasury = {
        "status": positions[0]["status"],
        "targetCash": TREASURY_TARGET,
        "bidFaceValue": 2 * TREASURY_FACE_PER_TENOR,
        "tradeDate": TREASURY_TRADE_DATE.isoformat(),
        "settlementDate": TREASURY_SETTLEMENT_DATE.isoformat(),
        "purchaseCost": round2(total_cost),
        "marketValue": round2(total_market_value),
        "accruedDiscount": round2(total_market_value - total_cost),
        "uninvestedCash": round2(uninvested_cash),
        "pledgeCharges": pledge_charges,
        "haircut": TREASURY_HAIRCUT,
        "usableCollateral": round2(usable_collateral),
        "pledgeDate": TREASURY_PLEDGE_DATE.isoformat()
        if as_of >= TREASURY_PLEDGE_DATE
        else None,
        "positions": positions,
        "valuationPolicy": (
            "Daily constant-yield T-bill valuation from the RBI 24-Jun weighted-average "
            "yield and exact remaining calendar days to maturity."
        ),
        "paperAssumption": (
            "Bought on 29-Jun and settled T+1 on 30-Jun. The selected symbols had no "
            "29-Jun NSE exchange print, so the fill uses the RBI 24-Jun weighted-average "
            "yield rolled to 29-Jun and rounded up to the NSE tick. Replace only the fill "
            "price and 01-Jul pledge timestamp if a broker contract note is supplied."
        ),
    }
    return treasury, ledger


def validate_treasury_timeline(treasury: dict, ledger: list[dict]) -> None:
    buys = [row for row in ledger if row["type"] == "BUY"]
    if len(buys) != 2:
        raise RuntimeError("Treasury ledger must contain exactly two T-bill buys")
    if any(row["date"] != START_DATE.isoformat() for row in buys):
        raise RuntimeError("Every opening T-bill must be bought on 2026-06-29")
    if any(
        row.get("settlementDate") != TREASURY_SETTLEMENT_DATE.isoformat()
        for row in buys
    ):
        raise RuntimeError("Every opening T-bill must settle T+1 on 2026-06-30")
    if sum(row["faceValue"] for row in buys) != TREASURY_TARGET:
        raise RuntimeError("Treasury face value must remain split Rs 1.10 lakh / Rs 1.10 lakh")
    expected_symbols = {spec.symbol for spec in TREASURY_SPECS}
    if {row["ticker"] for row in buys} != expected_symbols:
        raise RuntimeError("Treasury ledger contains an unexpected June T-bill instrument")
    if treasury["tradeDate"] != START_DATE.isoformat():
        raise RuntimeError("Treasury book trade date drifted from the portfolio start date")


def add_nifty_features(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    closes: list[float] = []
    true_ranges: list[float] = []
    atr_pcts: list[float | None] = []
    for index, source in enumerate(rows):
        row = dict(source)
        close = source["close"]
        closes.append(close)
        previous_close = closes[index - 1] if index else close
        true_range = max(
            source["high"] - source["low"],
            abs(source["high"] - previous_close),
            abs(source["low"] - previous_close),
        )
        true_ranges.append(true_range)
        ma50 = sum(closes[-50:]) / 50 if len(closes) >= 50 else None
        ma100 = sum(closes[-100:]) / 100 if len(closes) >= 100 else None
        atr14 = sum(true_ranges[-14:]) / 14 if len(true_ranges) >= 14 else None
        atr_pct = atr14 / close if atr14 is not None and close else None
        atr_pcts.append(atr_pct)
        ma50_slope = None
        if ma50 is not None and index >= 5:
            previous_ma50 = out[index - 5].get("ma50")
            if previous_ma50:
                ma50_slope = ma50 / previous_ma50 - 1.0
        atr_rank = None
        valid_atr = [value for value in atr_pcts if value is not None]
        if atr_pct is not None and len(valid_atr) >= 252:
            window = valid_atr[-252:]
            less = sum(value < atr_pct for value in window)
            equal = sum(value == atr_pct for value in window)
            atr_rank = (less + 0.5 * (equal + 1)) / len(window)
        strong_trend = bool(
            ma50 is not None
            and ma100 is not None
            and close > ma100
            and ma50 > ma100
        )
        signal_pass = bool(
            strong_trend
            and ma50_slope is not None
            and ma50_slope >= 0.002
            and atr_rank is not None
            and atr_rank <= 0.60
        )
        row.update(
            {
                "ma50": ma50,
                "ma100": ma100,
                "ma50Slope5d": ma50_slope,
                "atrPct14": atr_pct,
                "atrRank252": atr_rank,
                "strongTrend": strong_trend,
                "signalPass": signal_pass,
            }
        )
        out.append(row)
    return out


def signal_snapshot(feature: dict | None) -> dict:
    if feature is None:
        return {"available": False, "signalPass": False}
    return {
        "date": feature["date"].isoformat(),
        "available": True,
        "niftyClose": round2(feature["close"]),
        "ma50": round2(feature["ma50"]) if feature["ma50"] is not None else None,
        "ma100": round2(feature["ma100"]) if feature["ma100"] is not None else None,
        "ma50Slope5d": round(feature["ma50Slope5d"], 6)
        if feature["ma50Slope5d"] is not None
        else None,
        "atrPct14": round(feature["atrPct14"], 6)
        if feature["atrPct14"] is not None
        else None,
        "atrRank252": round(feature["atrRank252"], 6)
        if feature["atrRank252"] is not None
        else None,
        "strongTrend": feature["strongTrend"],
        "signalPass": feature["signalPass"],
        "checks": {
            "priceAbove100dma": bool(
                feature["ma100"] is not None and feature["close"] > feature["ma100"]
            ),
            "ma50Above100dma": bool(
                feature["ma50"] is not None
                and feature["ma100"] is not None
                and feature["ma50"] > feature["ma100"]
            ),
            "ma50SlopePass": bool(
                feature["ma50Slope5d"] is not None
                and feature["ma50Slope5d"] >= 0.002
            ),
            "atrRankPass": bool(
                feature["atrRank252"] is not None and feature["atrRank252"] <= 0.60
            ),
        },
        "rule": (
            "NIFTY close > 100-DMA; 50-DMA > 100-DMA; 50-DMA 5-session "
            "slope >= 0.2%; ATR(14)% 252-session percentile <= 60%."
        ),
        "sourceUrl": feature["sourceUrl"],
    }


def nearest_weekly_expiry(chain: list[dict], reference_date: date) -> date | None:
    expiries = sorted({row["expiry"] for row in chain if row["expiry"] > reference_date})
    candidates = [expiry for expiry in expiries if 3 <= (expiry - reference_date).days <= 10]
    return candidates[0] if candidates else None


def option_row(
    chain: list[dict], expiry: date, strike: float, option_type: str
) -> dict | None:
    matches = [
        row
        for row in chain
        if row["expiry"] == expiry
        and row["strike"] == float(strike)
        and row["optionType"] == option_type
    ]
    if not matches:
        return None
    return max(matches, key=lambda item: (item["volume"], item["openInterest"]))


def strike_floor(value: float) -> float:
    return float(math.floor(value / NIFTY_STRIKE_STEP) * NIFTY_STRIKE_STEP)


def option_entry_charges(short_turnover: float, long_turnover: float) -> dict[str, float]:
    brokerage = 2 * OPTION_BROKERAGE_PER_ORDER
    stt = short_turnover * OPTION_STT_SELL_RATE
    exchange = (short_turnover + long_turnover) * OPTION_EXCHANGE_RATE
    sebi = (short_turnover + long_turnover) * SEBI_RATE
    stamp = long_turnover * OPTION_STAMP_BUY_RATE
    gst = (brokerage + exchange + sebi) * GST_RATE
    total = brokerage + stt + exchange + sebi + stamp + gst
    return {
        "brokerage": round2(brokerage),
        "stt": round2(stt),
        "exchange": round2(exchange),
        "sebi": round2(sebi),
        "stamp": round2(stamp),
        "gst": round2(gst),
        "total": round2(total),
    }


def indicative_spread(
    chain: list[dict], reference_date: date, spot: float, usable_collateral: float
) -> dict | None:
    expiry = nearest_weekly_expiry(chain, reference_date)
    if expiry is None:
        return None
    short_strike = strike_floor(spot * (1.0 - NIFTY_OTM_PCT))
    long_strike = short_strike - NIFTY_SPREAD_WIDTH
    short_leg = option_row(chain, expiry, short_strike, "PE")
    long_leg = option_row(chain, expiry, long_strike, "PE")
    if short_leg is None or long_leg is None:
        return None
    net_credit = short_leg["close"] - long_leg["close"]
    buffer = max(MIN_FREE_COLLATERAL, usable_collateral * 0.05)
    capacity = max(usable_collateral - buffer, 0.0)
    capacity_spreads = min(
        MAX_NORMAL_SPREADS, int(capacity // MARGIN_PER_NIFTY_SPREAD)
    )
    spreads = min(MAX_RAMP_SPREADS, capacity_spreads)
    short_turnover = short_leg["close"] * NIFTY_LOT_SIZE * spreads
    long_turnover = long_leg["close"] * NIFTY_LOT_SIZE * spreads
    charges = option_entry_charges(short_turnover, long_turnover)
    premium = net_credit * NIFTY_LOT_SIZE * spreads
    return {
        "expiryDate": expiry.isoformat(),
        "shortStrike": short_strike,
        "longStrike": long_strike,
        "width": NIFTY_SPREAD_WIDTH,
        "lotSize": NIFTY_LOT_SIZE,
        "spreads": spreads,
        "capacitySpreads": capacity_spreads,
        "shortPremium": round2(short_leg["close"]),
        "longPremium": round2(long_leg["close"]),
        "netCreditPoints": round2(net_credit),
        "premiumCashGross": round2(premium),
        "estimatedEntryCharges": charges,
        "premiumCashNet": round2(premium - charges["total"]),
        "entryMarginUsed": round2(spreads * MARGIN_PER_NIFTY_SPREAD),
        "maxLossCash": round2(
            (NIFTY_SPREAD_WIDTH - net_credit) * NIFTY_LOT_SIZE * spreads
            + charges["total"]
        ),
        "minimumCreditPass": net_credit >= MIN_NET_CREDIT_POINTS,
        "sourceRows": {
            "shortLegVolume": short_leg["volume"],
            "longLegVolume": long_leg["volume"],
            "shortLegOi": short_leg["openInterest"],
            "longLegOi": long_leg["openInterest"],
        },
        "sourceUrl": short_leg["sourceUrl"],
    }


def next_trading_day(trading_dates: list[date], dt: date) -> date | None:
    return next((candidate for candidate in trading_dates if candidate > dt), None)


def build_option_book(
    features: list[dict], trading_dates: list[date], treasury: dict, as_of: date
) -> tuple[list[dict], dict, list[dict], list[dict], list[dict]]:
    feature_by_date = {row["date"]: row for row in features}
    signals: list[dict] = []
    option_trades: list[dict] = []
    ledger: list[dict] = []

    # Evaluate every completed Tuesday signal since inception. No spread may be
    # created merely because a contract exists; the signal and collateral gate it.
    for dt in trading_dates:
        if dt.weekday() != 1:  # Tuesday
            continue
        snapshot = signal_snapshot(feature_by_date.get(dt))
        entry_date = next_trading_day(trading_dates, dt)
        status = "PASS" if snapshot.get("signalPass") else "SKIP_SIGNAL"
        reason = "All four filters passed."
        if not snapshot.get("signalPass"):
            failed = [name for name, passed in snapshot.get("checks", {}).items() if not passed]
            reason = "Failed filters: " + ", ".join(failed)
        elif entry_date is None:
            status = "WAIT_ENTRY_DAY"
            reason = "No completed next trading session is available yet."
        elif entry_date < TREASURY_PLEDGE_DATE:
            status = "SKIP_NO_COLLATERAL"
            reason = "T-bills were not yet pledged and visible as collateral."
        trade = None
        if status == "PASS" and entry_date is not None:
            entry_collateral = sum(
                treasury_mark_value(spec, entry_date) for spec in TREASURY_SPECS
            ) * (1.0 - TREASURY_HAIRCUT)
            entry_chain = load_fo_day(entry_date)
            candidate = indicative_spread(
                entry_chain, entry_date, snapshot["niftyClose"], entry_collateral
            )
            if candidate is None:
                status = "SKIP_CONTRACT_MISSING"
                reason = "Required weekly NIFTY strikes were missing from the entry bhavcopy."
            elif candidate["spreads"] <= 0:
                status = "SKIP_MARGIN"
                reason = "Pledged collateral did not support one spread after the buffer."
            elif not candidate["minimumCreditPass"]:
                status = "SKIP_CREDIT"
                reason = (
                    f"Net credit {candidate['netCreditPoints']:.2f} was below the "
                    f"{MIN_NET_CREDIT_POINTS:.2f}-point floor."
                )
            elif candidate["maxLossCash"] > 30_000:
                status = "SKIP_MAX_LOSS"
                reason = "Candidate maximum loss exceeded the Rs 30,000 weekly control."
            else:
                expiry = date.fromisoformat(candidate["expiryDate"])
                short_leg = option_row(
                    entry_chain, expiry, candidate["shortStrike"], "PE"
                )
                long_leg = option_row(
                    entry_chain, expiry, candidate["longStrike"], "PE"
                )
                assert short_leg is not None and long_leg is not None
                spreads = candidate["spreads"]
                quantity = NIFTY_LOT_SIZE * spreads
                short_cash = round2(short_leg["close"] * quantity)
                long_cash = round2(long_leg["close"] * quantity)
                entry_charges = candidate["estimatedEntryCharges"]
                gross_credit = round2(short_cash - long_cash)
                payoff_cash = 0.0
                expiry_close = None
                trade_status = "OPEN"
                if expiry <= as_of:
                    expiry_feature = feature_by_date.get(expiry)
                    if expiry_feature is None:
                        status = "DATA_ERROR"
                        reason = "Expiry NIFTY close was unavailable."
                    else:
                        expiry_close = expiry_feature["close"]
                        payoff_points = max(
                            candidate["shortStrike"] - expiry_close, 0.0
                        ) - max(candidate["longStrike"] - expiry_close, 0.0)
                        payoff_cash = round2(payoff_points * quantity)
                        trade_status = "EXPIRED"

                marks: list[dict] = []
                if status != "DATA_ERROR":
                    last_liability = -gross_credit
                    for mark_date in trading_dates:
                        if mark_date < entry_date or mark_date >= expiry:
                            continue
                        chain = load_fo_day(mark_date)
                        short_mark = option_row(
                            chain, expiry, candidate["shortStrike"], "PE"
                        )
                        long_mark = option_row(
                            chain, expiry, candidate["longStrike"], "PE"
                        )
                        if short_mark is not None and long_mark is not None:
                            last_liability = -round2(
                                (short_mark["close"] - long_mark["close"]) * quantity
                            )
                        marks.append(
                            {
                                "date": mark_date.isoformat(),
                                "marketValue": last_liability,
                            }
                        )

                    net_realized = (
                        round2(gross_credit - entry_charges["total"] - payoff_cash)
                        if trade_status == "EXPIRED"
                        else None
                    )
                    current_mark = marks[-1]["marketValue"] if marks else -gross_credit
                    unrealized = (
                        round2(gross_credit - entry_charges["total"] + current_mark)
                        if trade_status == "OPEN"
                        else 0.0
                    )
                    trade = {
                        "entryDate": entry_date.isoformat(),
                        "signalDate": dt.isoformat(),
                        "expiryDate": expiry.isoformat(),
                        "shortStrike": candidate["shortStrike"],
                        "longStrike": candidate["longStrike"],
                        "spreads": spreads,
                        "lotSize": NIFTY_LOT_SIZE,
                        "quantity": quantity,
                        "shortPremium": round2(short_leg["close"]),
                        "longPremium": round2(long_leg["close"]),
                        "netCreditPoints": candidate["netCreditPoints"],
                        "grossCredit": gross_credit,
                        "entryCharges": entry_charges,
                        "netEntryCredit": round2(gross_credit - entry_charges["total"]),
                        "entryMargin": candidate["entryMarginUsed"],
                        "maxLossCash": candidate["maxLossCash"],
                        "expiryNiftyClose": round2(expiry_close)
                        if expiry_close is not None
                        else None,
                        "expiryPayoffCash": payoff_cash,
                        "realizedPnl": net_realized,
                        "unrealizedPnl": unrealized,
                        "currentMarketValue": current_mark
                        if trade_status == "OPEN"
                        else 0.0,
                        "dailyMarks": marks,
                        "status": trade_status,
                        "signal": snapshot,
                        "sourceUrl": short_leg["sourceUrl"],
                    }
                    option_trades.append(trade)
                    ledger.extend(
                        [
                            {
                                "date": entry_date.isoformat(),
                                "assetClass": "Option",
                                "type": "SELL",
                                "ticker": "NIFTY",
                                "contract": f"NIFTY {expiry} {candidate['shortStrike']:.0f} PE",
                                "quantity": quantity,
                                "price": round2(short_leg["close"]),
                                "cashFlow": short_cash,
                                "value": short_cash,
                                "source": "NSE FO bhavcopy closing-price paper fill",
                                "sourceUrl": short_leg["sourceUrl"],
                            },
                            {
                                "date": entry_date.isoformat(),
                                "assetClass": "Option",
                                "type": "BUY",
                                "ticker": "NIFTY",
                                "contract": f"NIFTY {expiry} {candidate['longStrike']:.0f} PE",
                                "quantity": quantity,
                                "price": round2(long_leg["close"]),
                                "cashFlow": -long_cash,
                                "value": long_cash,
                                "source": "NSE FO bhavcopy closing-price paper fill",
                                "sourceUrl": long_leg["sourceUrl"],
                            },
                            {
                                "date": entry_date.isoformat(),
                                "assetClass": "Option",
                                "type": "CHARGES",
                                "ticker": "NIFTY",
                                "contract": f"{candidate['shortStrike']:.0f}/{candidate['longStrike']:.0f} PE spread",
                                "quantity": spreads,
                                "price": entry_charges["total"],
                                "cashFlow": -entry_charges["total"],
                                "value": entry_charges["total"],
                                "source": "Estimated Zerodha option charges",
                                "sourceUrl": ZERODHA_CHARGES_URL,
                            },
                        ]
                    )
                    if trade_status == "EXPIRED":
                        ledger.append(
                            {
                                "date": expiry.isoformat(),
                                "assetClass": "Option",
                                "type": "CASH_SETTLEMENT",
                                "ticker": "NIFTY",
                                "contract": f"{candidate['shortStrike']:.0f}/{candidate['longStrike']:.0f} PE spread",
                                "quantity": spreads,
                                "price": round2(expiry_close or 0.0),
                                "cashFlow": -payoff_cash,
                                "value": payoff_cash,
                                "source": "NSE NIFTY close; intrinsic cash settlement",
                                "sourceUrl": feature_by_date[expiry]["sourceUrl"],
                            }
                        )
                    status = "TRADED"
                    reason = (
                        f"Entered {spreads} spread(s); {trade_status.lower()} as of {as_of}."
                    )

        signals.append(
            {
                "signalDate": dt.isoformat(),
                "plannedEntryDate": entry_date.isoformat() if entry_date else None,
                "status": status,
                "reason": reason,
                "signal": snapshot,
                "tradeEntryDate": trade["entryDate"] if trade else None,
            }
        )

    latest_feature = features[-1]
    latest_signal = signal_snapshot(latest_feature)
    latest_chain = load_fo_day(as_of)
    candidate = indicative_spread(
        latest_chain, as_of, latest_feature["close"], treasury["usableCollateral"]
    )
    if candidate is None:
        candidate = {
            "expiryDate": None,
            "shortStrike": 0.0,
            "longStrike": 0.0,
            "width": NIFTY_SPREAD_WIDTH,
            "lotSize": NIFTY_LOT_SIZE,
            "spreads": 0,
            "capacitySpreads": 0,
            "shortPremium": 0.0,
            "longPremium": 0.0,
            "netCreditPoints": 0.0,
            "premiumCashGross": 0.0,
            "premiumCashNet": 0.0,
            "estimatedEntryCharges": {"total": 0.0},
            "entryMarginUsed": 0.0,
            "maxLossCash": 0.0,
            "minimumCreditPass": False,
        }

    if as_of.weekday() == 1:
        candidate_status = (
            "READY"
            if latest_signal.get("signalPass")
            and treasury["usableCollateral"] > 0
            and candidate["minimumCreditPass"]
            else "FILTER_BLOCKED"
        )
    else:
        candidate_status = "WAIT_FOR_TUESDAY_SIGNAL"

    open_trade = next(
        (trade for trade in reversed(option_trades) if trade["status"] == "OPEN"), None
    )
    overlay = {
        "entryDate": None,
        "expiryDate": candidate["expiryDate"],
        "status": "OPEN" if open_trade else "NO_OPEN_POSITION",
        "strategy": "Weekly NIFTY bull put spread",
        "rule": "Sell about 1% OTM PE and buy PE 100 points lower, only after all gates pass.",
        "shortStrike": candidate["shortStrike"],
        "longStrike": candidate["longStrike"],
        "width": candidate["width"],
        "lotSize": candidate["lotSize"],
        "spreads": candidate["spreads"],
        "capacitySpreads": candidate["capacitySpreads"],
        "marginPerSpread": MARGIN_PER_NIFTY_SPREAD,
        "entryMarginUsed": open_trade["entryMargin"] if open_trade else 0.0,
        "currentMarginUsed": open_trade["entryMargin"] if open_trade else 0.0,
        "usableCollateral": treasury["usableCollateral"],
        "entryNiftyClose": latest_feature["close"],
        "expiryNiftyClose": None,
        "shortPremium": candidate["shortPremium"],
        "longPremium": candidate["longPremium"],
        "netCreditPoints": candidate["netCreditPoints"],
        "premiumCash": open_trade["netEntryCredit"] if open_trade else 0.0,
        "indicativePremiumCash": candidate["premiumCashNet"],
        "estimatedEntryCharges": candidate["estimatedEntryCharges"],
        "realizedPnl": round2(
            sum(trade["realizedPnl"] or 0.0 for trade in option_trades)
        ),
        "unrealizedPnl": round2(
            sum(trade["unrealizedPnl"] or 0.0 for trade in option_trades)
        ),
        "maxLossCash": candidate["maxLossCash"],
        "entrySignal": latest_signal,
        "candidateStatus": candidate_status,
        "candidateAsOfDate": as_of.isoformat(),
        "minimumCreditPass": candidate["minimumCreditPass"],
        "sourceRows": candidate.get("sourceRows", {}),
        "note": (
            "Indicative chain only; no option is open. Historical Tuesday gates are "
            "recorded in optionSignals."
        ),
    }
    if open_trade:
        overlay.update(
            {
                "entryDate": open_trade["entryDate"],
                "expiryDate": open_trade["expiryDate"],
                "shortStrike": open_trade["shortStrike"],
                "longStrike": open_trade["longStrike"],
                "spreads": open_trade["spreads"],
                "shortPremium": open_trade["shortPremium"],
                "longPremium": open_trade["longPremium"],
                "netCreditPoints": open_trade["netCreditPoints"],
                "premiumCash": open_trade["netEntryCredit"],
                "maxLossCash": open_trade["maxLossCash"],
                "entrySignal": open_trade["signal"],
                "note": "Open rule-gated paper spread; monitor through Tuesday expiry.",
            }
        )
        next_actions = [
            {
                "date": as_of.isoformat(),
                "type": "MONITOR_OPTION_SPREAD",
                "status": "OPEN",
                "expiryDate": open_trade["expiryDate"],
                "shortStrike": open_trade["shortStrike"],
                "longStrike": open_trade["longStrike"],
                "spreads": open_trade["spreads"],
                "reason": "Monitor short-strike distance, margin and expiry-day controls.",
            }
        ]
    else:
        next_actions = [
            {
                "date": as_of.isoformat(),
                "type": "OPEN_NEXT_WEEKLY_SPREAD",
                "status": candidate_status,
                "expiryDate": candidate["expiryDate"],
                "shortStrike": candidate["shortStrike"],
                "longStrike": candidate["longStrike"],
                "spreads": candidate["spreads"],
                "estimatedNetCreditPoints": candidate["netCreditPoints"],
                "estimatedPremiumCash": candidate["premiumCashNet"],
                "signal": latest_signal,
                "reason": (
                    "Wait for the next completed Tuesday signal; do not enter early."
                    if candidate_status == "WAIT_FOR_TUESDAY_SIGNAL"
                    else "Candidate must pass signal, credit, collateral and margin gates."
                ),
            }
        ]
    return ledger, overlay, signals, option_trades, next_actions


def latest_close_for_symbol(
    cm_panel: dict[date, dict[str, dict]], symbol: str, dt: date
) -> float:
    for candidate in sorted((day for day in cm_panel if day <= dt), reverse=True):
        market = cm_panel[candidate].get(symbol)
        if market:
            return market["close"]
    return 0.0


def build_daily_nav(
    trading_dates: list[date],
    cm_panel: dict[date, dict[str, dict]],
    holdings: list[dict],
    equity_ledger: list[dict],
    treasury: dict,
    treasury_ledger: list[dict],
    option_ledger: list[dict],
    option_trades: list[dict],
) -> list[dict]:
    out: list[dict] = []
    for dt in trading_dates:
        equity_cash = sum(
            -row["cashFlow"]
            for row in equity_ledger
            if date.fromisoformat(row["date"]) <= dt
        )
        treasury_cash = sum(
            -row["cashFlow"]
            for row in treasury_ledger
            if date.fromisoformat(row["date"]) <= dt
        )
        option_cash_flow = sum(
            row["cashFlow"]
            for row in option_ledger
            if date.fromisoformat(row["date"]) <= dt
        )
        cash = INITIAL_NAV - equity_cash - treasury_cash + option_cash_flow
        equity_mv = 0.0
        for holding in holdings:
            quantity = sum(
                fill["quantity"]
                for fill in holding["fills"]
                if date.fromisoformat(fill["date"]) <= dt
            )
            equity_mv += quantity * latest_close_for_symbol(
                cm_panel, holding["ticker"], dt
            )
        treasury_mv = 0.0
        if dt >= TREASURY_TRADE_DATE:
            treasury_mv = sum(treasury_mark_value(spec, dt) for spec in TREASURY_SPECS)
        option_mv = 0.0
        for trade in option_trades:
            entry_date = date.fromisoformat(trade["entryDate"])
            expiry_date = date.fromisoformat(trade["expiryDate"])
            if not (entry_date <= dt < expiry_date):
                continue
            eligible_marks = [
                mark
                for mark in trade["dailyMarks"]
                if date.fromisoformat(mark["date"]) <= dt
            ]
            if eligible_marks:
                option_mv += eligible_marks[-1]["marketValue"]
        nav = cash + equity_mv + treasury_mv + option_mv
        out.append(
            {
                "date": dt.isoformat(),
                "cash": round2(cash),
                "equityMarketValue": round2(equity_mv),
                "treasuryMarketValue": round2(treasury_mv),
                "optionMarketValue": round2(option_mv),
                "nav": round2(nav),
                "pnl": round2(nav - INITIAL_NAV),
            }
        )
    return out


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_operating_logs(
    orders: list[dict], treasury: dict, signals: list[dict], option_trades: list[dict]
) -> None:
    equity_rows: list[dict] = []
    for order in orders:
        session_rows = order["fills"] or [{}]
        for fill in session_rows:
            if fill:
                note = fill["fillPolicy"]
            elif order["status"] == "PHASE_WAIT":
                note = (
                    f"Construction phase locked until portfolio session "
                    f"{order['phaseStartSession']}."
                )
            elif order["status"] == "SEQUENCE_WAIT":
                note = "Previous tranche has not completed both VWAP sessions and T+1 progression."
            elif order["status"] == "PARTIAL":
                note = "One of two required VWAP sessions is complete."
            else:
                note = "Trigger not reached after the tranche became eligible."
            equity_rows.append(
                {
                    "date": fill.get("date"),
                    "ticker": order["ticker"],
                    "model_ticker": order["modelTicker"],
                    "tranche": order["tranche"],
                    "portfolio_session": fill.get("portfolioSession"),
                    "phase_start_session": order["phaseStartSession"],
                    "phase_end_session": order["phaseEndSession"],
                    "vwap_session": fill.get("executionSession"),
                    "sessions_required": order["executionSessionsRequired"],
                    "first_eligible_date": order["firstEligibleDate"],
                    "target_rupees": order["targetAmount"],
                    "session_budget": fill.get("sessionBudget"),
                    "trigger_price": order["trigger"],
                    "day_low": fill.get("dayLow"),
                    "day_vwap": fill.get("dayVwap"),
                    "limit_price": order["trigger"],
                    "filled_quantity": fill.get("quantity", 0),
                    "average_fill": fill.get("price"),
                    "gross_value": fill.get("grossValue", 0),
                    "estimated_charges": fill.get("charges", {}).get("total", 0),
                    "total_cost": fill.get("totalCost", 0),
                    "unspent_cash": fill.get("unspentCash", order["targetAmount"]),
                    "settlement_date": fill.get("settlementDate"),
                    "settlement_status": fill.get("settlementStatus"),
                    "status": order["status"],
                    "source_url": fill.get("sourceUrl"),
                    "notes": note,
                }
            )
    write_csv(
        OUT_DIR / "equity_orders.csv",
        equity_rows,
        [
            "date",
            "ticker",
            "model_ticker",
            "tranche",
            "portfolio_session",
            "phase_start_session",
            "phase_end_session",
            "vwap_session",
            "sessions_required",
            "first_eligible_date",
            "target_rupees",
            "session_budget",
            "trigger_price",
            "day_low",
            "day_vwap",
            "limit_price",
            "filled_quantity",
            "average_fill",
            "gross_value",
            "estimated_charges",
            "total_cost",
            "unspent_cash",
            "settlement_date",
            "settlement_status",
            "status",
            "source_url",
            "notes",
        ],
    )

    treasury_rows = []
    pledge_rows = []
    for position in treasury["positions"]:
        treasury_rows.append(
            {
                "trade_date": position["tradeDate"],
                "bid_date": position["bidDate"],
                "auction_date": position["auctionDate"],
                "issue_date": position["issueDate"],
                "settlement_date": position["settlementDate"],
                "tenor": position["tenorDays"],
                "symbol": position["symbol"],
                "bid_face_value": position["faceValue"],
                "allotment_price_per_100": position["allotmentPricePer100"],
                "execution_price_per_100": position["executionPricePer100"],
                "purchase_cost": position["purchaseCost"],
                "weighted_average_yield": position["weightedAverageYield"],
                "isin": position["isin"],
                "maturity_date": position["maturityDate"],
                "market_value": position["marketValue"],
                "haircut": position["haircut"],
                "collateral_value": position["collateralValue"],
                "pledge_status": position["status"],
                "pledge_date": position["pledgeDate"],
                "source_url": position["sourceUrl"],
                "pricing_basis": position["pricingBasis"],
                "notes": treasury["paperAssumption"],
            }
        )
        pledge_rows.append(
            {
                "date": position["pledgeDate"],
                "isin": position["isin"],
                "symbol": position["symbol"],
                "pledged_face_value": position["faceValue"],
                "market_value": position["marketValue"],
                "haircut": position["haircut"],
                "collateral_received": position["collateralValue"],
                "pledge_charge": round2(PLEDGE_CHARGE_PER_ISIN * (1 + GST_RATE)),
                "status": position["status"],
                "notes": "Paper pledge timestamp; replace with broker confirmation if supplied.",
            }
        )
    write_csv(
        OUT_DIR / "tbill_ladder.csv",
        treasury_rows,
        list(treasury_rows[0]),
    )
    write_csv(
        OUT_DIR / "pledge_log.csv",
        pledge_rows,
        list(pledge_rows[0]),
    )

    signal_rows = []
    for item in signals:
        signal = item["signal"]
        checks = signal.get("checks", {})
        signal_rows.append(
            {
                "signal_date": item["signalDate"],
                "planned_entry_date": item["plannedEntryDate"],
                "nifty_close": signal.get("niftyClose"),
                "dma_50": signal.get("ma50"),
                "dma_100": signal.get("ma100"),
                "dma_50_slope_5d": signal.get("ma50Slope5d"),
                "atr_14_pct": signal.get("atrPct14"),
                "atr_percentile_252": signal.get("atrRank252"),
                "filter_price_above_100dma": checks.get("priceAbove100dma"),
                "filter_50dma_above_100dma": checks.get("ma50Above100dma"),
                "filter_slope": checks.get("ma50SlopePass"),
                "filter_atr": checks.get("atrRankPass"),
                "final_signal": signal.get("signalPass"),
                "status": item["status"],
                "notes": item["reason"],
                "source_url": signal.get("sourceUrl"),
            }
        )
    write_csv(
        OUT_DIR / "option_signal_log.csv",
        signal_rows,
        list(signal_rows[0]) if signal_rows else ["signal_date", "status", "notes"],
    )
    write_csv(
        OUT_DIR / "option_trade_log.csv",
        option_trades,
        [
            "entry_date",
            "expiry_date",
            "short_put_strike",
            "long_put_strike",
            "lots",
            "net_credit_points",
            "net_credit_rupees",
            "estimated_charges",
            "max_loss",
            "realized_pnl",
            "status",
            "notes",
        ],
    )


def markdown_report(data: dict) -> str:
    summary = data["summary"]
    treasury = data["treasury"]
    option = data["optionOverlay"]
    fills_by_date: dict[str, list[dict]] = {}
    for fill in data["tradeLedger"]:
        if fill["assetClass"] == "Equity" and fill["type"] == "BUY":
            fills_by_date.setdefault(fill["date"], []).append(fill)
    lines = [
        f"# India A27 Ultra-Real Paper Model — {data['asOfDate']}",
        "",
        "This is a paper model built from official end-of-day NSE and RBI data. "
        "It does not claim broker fills that did not occur.",
        "",
        "## Account summary",
        "",
        f"- NAV: Rs {summary['nav']:,.2f}",
        f"- Paper P&L: Rs {summary['paperPnl']:,.2f}",
        f"- Equity market value: Rs {summary['equityMarketValue']:,.2f}",
        f"- Equity all-in cost: Rs {summary['equityCost']:,.2f}",
        f"- Treasury market value: Rs {summary['treasuryMarketValue']:,.2f}",
        f"- Free cash: Rs {summary['cash']:,.2f}",
        f"- Usable pledged collateral: Rs {summary['usableTreasuryCollateral']:,.2f}",
        f"- Construction phase: {data['model']['construction']['activePhase']} "
        f"(portfolio session {data['model']['construction']['currentSession']}/"
        f"{data['model']['construction']['phaseEndSession']})",
        "",
        "## Equity execution timeline",
        "",
    ]
    for dt in sorted(fills_by_date):
        names = ", ".join(
            f"{fill['ticker']} {fill['tranche']} S{fill['executionSession']}/2"
            for fill in fills_by_date[dt]
        )
        lines.append(f"- {dt}: {names}")
    lines += [
        "",
        "## Treasury execution",
        "",
        f"- 182-day T-bill: Rs 1,10,000 face bought 29-Jun at Rs {treasury['positions'][0]['executionPricePer100']:.2f}; "
        f"cash cost Rs {treasury['positions'][0]['purchaseCost']:,.2f}.",
        f"- 364-day T-bill: Rs 1,10,000 face bought 29-Jun at Rs {treasury['positions'][1]['executionPricePer100']:.2f}; "
        f"cash cost Rs {treasury['positions'][1]['purchaseCost']:,.2f}.",
        f"- Trade date: 2026-06-29; T+1 settlement: 2026-06-30; status: {treasury['status']}; paper pledge date {treasury['pledgeDate'] or 'pending'}.",
        f"- Residual treasury cash from discount: Rs {treasury['uninvestedCash']:,.2f}.",
        "",
        "## Options",
        "",
        "- No NIFTY option position is open.",
        f"- Current action: {option['candidateStatus']}.",
        f"- Indicative {option['shortStrike']:.0f}/{option['longStrike']:.0f} PE spread for "
        f"{option['expiryDate'] or 'N/A'} shows {option['netCreditPoints']:.2f} points, but it is not a trade.",
        "- Wait for the completed Tuesday signal before any Wednesday entry.",
        "",
        "## Execution and valuation policies",
        "",
        f"- Equity: {data['model']['pricePolicy']}",
        f"- Treasury: {treasury['valuationPolicy']}",
        "- Charges: estimated from Zerodha's published schedule; actual contract-note rounding is unavailable in paper trading.",
        "",
        "## Sources",
        "",
        f"- RBI T-bill auction result: {RBI_AUCTION_RESULT_URL}",
        f"- Zerodha charges: {ZERODHA_CHARGES_URL}",
        "- NSE equity bhavdata: https://archives.nseindia.com/products/content/sec_bhavdata_full_DDMMYYYY.csv",
        "- NSE index close data: https://archives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv",
        "- NSE F&O bhavcopy: https://archives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_YYYYMMDD_F_0000.csv.zip",
        "",
    ]
    return "\n".join(lines)


def run(requested_as_of: date) -> dict:
    if requested_as_of < START_DATE:
        raise ValueError("As-of date cannot precede the 2026-06-29 inception date.")
    targets = load_targets()
    symbols = {target["nseSymbol"] for target in targets}
    cm_panel, actual_as_of = load_cm_history(START_DATE, requested_as_of, symbols)
    # Use the latest completed NSE session rather than inventing current-day data.
    as_of = min(requested_as_of, actual_as_of)
    cm_panel = {dt: rows for dt, rows in cm_panel.items() if dt <= as_of}
    trading_dates = sorted(cm_panel)

    index_rows = load_index_history(date(2025, 4, 1), as_of)
    features = add_nifty_features(index_rows)
    if features[-1]["date"] != as_of:
        raise RuntimeError(f"Missing NIFTY close for actual as-of date {as_of}")

    equity_ledger, orders, holdings = build_equity_book(targets, cm_panel, as_of)
    validate_equity_session_sequence(equity_ledger, orders)
    treasury, treasury_ledger = build_treasury_book(as_of)
    validate_treasury_timeline(treasury, treasury_ledger)
    option_ledger, overlay, signals, option_trades, option_actions = build_option_book(
        features, trading_dates, treasury, as_of
    )

    all_ledger = sorted(
        equity_ledger + treasury_ledger + option_ledger,
        key=lambda row: (
            row["date"],
            row["assetClass"],
            row["type"],
            row.get("ticker", ""),
        ),
    )
    daily_nav = build_daily_nav(
        trading_dates,
        cm_panel,
        holdings,
        equity_ledger,
        treasury,
        treasury_ledger,
        option_ledger,
        option_trades,
    )
    summary_nav = daily_nav[-1]
    equity_cost = sum(holding["cost"] for holding in holdings)
    equity_market_value = sum(holding["marketValue"] for holding in holdings)
    equity_charges = sum(holding["charges"] for holding in holdings)
    total_cash_debits = sum(-row["cashFlow"] for row in all_ledger)
    cash_balance = INITIAL_NAV - total_cash_debits
    treasury_market_value = treasury["marketValue"]
    option_market_value = sum(
        trade["currentMarketValue"]
        for trade in option_trades
        if trade["status"] == "OPEN"
    )
    nav = cash_balance + equity_market_value + treasury_market_value + option_market_value

    next_actions: list[dict] = []
    for order in orders:
        if order["status"] == "WAIT":
            if order["firstEligibleDate"]:
                reason = (
                    f"Eligible from {order['firstEligibleDate']}; standing limit "
                    f"{order['trigger']:.2f} was not touched through {as_of}."
                )
            else:
                reason = (
                    "Eligible only after the next completed NSE session; standing "
                    f"limit remains {order['trigger']:.2f}."
                )
            action_status = "WAIT_FOR_LIMIT"
        elif order["status"] == "PARTIAL":
            reason = (
                f"VWAP session {order['executionSessionsCompleted']}/2 completed; "
                "the remaining half can fill only on a later NSE session at or "
                f"below {order['trigger']:.2f}."
            )
            action_status = "WAIT_NEXT_VWAP_SESSION"
        elif order["status"] == "SEQUENCE_WAIT":
            reason = (
                "Not staged yet. The preceding tranche must complete both VWAP "
                "sessions and reach T+1 before this tranche becomes eligible."
            )
            action_status = "WAIT_PREVIOUS_TRANCHE"
        elif order["status"] == "PHASE_WAIT":
            reason = (
                f"{order['tranche']} is locked until portfolio trading session "
                f"{order['phaseStartSession']}; session {len(trading_dates)} is "
                "the latest completed session. Reserved cash remains undeployed."
            )
            action_status = "WAIT_PHASE_WINDOW"
        else:
            continue
        next_actions.append(
            {
                "date": as_of.isoformat(),
                "type": "EQUITY_TRANCHE",
                "ticker": order["ticker"],
                "tranche": order["tranche"],
                "status": action_status,
                "reason": reason,
                "targetAmount": order["targetAmount"],
            }
        )
    next_actions.extend(option_actions)

    current_session = len(trading_dates)
    if current_session <= 30:
        active_phase = "T1"
        phase_end = 30
    elif current_session <= 60:
        active_phase = "T2"
        phase_end = 60
    elif current_session <= 90:
        active_phase = "T3"
        phase_end = 90
    else:
        active_phase = "POST_BUILD"
        phase_end = current_session

    data = {
        "generatedAt": datetime.now().astimezone().isoformat(),
        "requestedAsOfDate": requested_as_of.isoformat(),
        "startDate": START_DATE.isoformat(),
        "asOfDate": as_of.isoformat(),
        "model": {
            "name": "India A27 ultra-real daily paper model",
            "version": "0.6",
            "initialNav": INITIAL_NAV,
            "equityTarget": EQUITY_TARGET,
            "treasuryTarget": TREASURY_TARGET,
            "treasuryHaircut": TREASURY_HAIRCUT,
            "construction": {
                "currentSession": current_session,
                "activePhase": active_phase,
                "phaseEndSession": phase_end,
                "sessionsRemainingInPhase": max(phase_end - current_session, 0),
                "trancheWindows": TRANCHE_PHASES,
                "policy": (
                    "T1 opens in portfolio sessions 1-30; T2 cannot open before "
                    "session 31; T3 cannot open before session 61. Missed earlier "
                    "tranches carry forward for the same ticker and must complete "
                    "before later tranches. Reserved cash is not reallocated."
                ),
            },
            "pricePolicy": (
                "Construction phase policy applied from 2026-06-29: T1 opens in "
                "portfolio sessions 1-30, T2 in sessions 31-60, and T3 in sessions "
                "61-90. Every tranche is split into Day 1 and Day 2 sessions; "
                "a ticker can have at most one execution slice per completed NSE "
                "session. Later tranches require both their phase gate and the preceding "
                "tranche's second session/T+1 progression. Missed allocations remain "
                "reserved for the same ticker. Each slice fills only when the "
                "official daily low touches its limit, at min(NSE daily AVG_PRICE, "
                "trigger), with estimated buy charges included."
            ),
            "symbolAliases": SYMBOL_ALIASES,
            "limitations": [
                "Daily bhavdata cannot reproduce intraday queue position, slippage or partial fills.",
                "Equity and option charges are estimates without a broker contract note.",
                "The T-bill 29-Jun fill price and 01-Jul pledge timestamp are explicit paper assumptions without a broker contract note.",
            ],
        },
        "summary": {
            "nav": round2(nav),
            "paperPnl": round2(nav - INITIAL_NAV),
            "cash": round2(cash_balance),
            "treasury": round2(treasury_market_value + treasury["uninvestedCash"]),
            "treasuryMarketValue": round2(treasury_market_value),
            "treasuryResidualCash": treasury["uninvestedCash"],
            "treasuryAccruedDiscount": treasury["accruedDiscount"],
            "usableTreasuryCollateral": treasury["usableCollateral"],
            "equityCost": round2(equity_cost),
            "equityGrossCost": round2(sum(h["grossCost"] for h in holdings)),
            "equityCharges": round2(equity_charges),
            "equityMarketValue": round2(equity_market_value),
            "equityUnrealizedPnl": round2(equity_market_value - equity_cost),
            "equityTargetRemaining": round2(max(EQUITY_TARGET - equity_cost, 0.0)),
            "realizedOptionPnl": overlay["realizedPnl"],
            "unrealizedOptionPnl": overlay["unrealizedPnl"],
            "currentOptionMarketValue": round2(option_market_value),
            "currentOptionMargin": overlay["currentMarginUsed"],
            "entryOptionMargin": overlay["entryMarginUsed"],
            "freeCollateralCurrent": round2(
                treasury["usableCollateral"] - overlay["currentMarginUsed"]
            ),
            "executedEquityTrades": len(equity_ledger),
            "executedEquityOrders": sum(order["status"] == "EXECUTED" for order in orders),
            "partiallyExecutedEquityOrders": sum(
                order["status"] == "PARTIAL" for order in orders
            ),
            "phaseWaitingEquityOrders": sum(
                order["status"] == "PHASE_WAIT" for order in orders
            ),
            "waitingEquityOrders": sum(order["status"] == "WAIT" for order in orders),
            "sequenceWaitingEquityOrders": sum(
                order["status"] == "SEQUENCE_WAIT" for order in orders
            ),
            "haltedEquityOrders": sum(order["status"] == "HALT" for order in orders),
            "ledgerRows": len(all_ledger),
            "tieToDailyNav": round2(nav - summary_nav["nav"]),
        },
        "treasury": treasury,
        "optionOverlay": overlay,
        "optionSignals": signals,
        "optionTrades": option_trades,
        "holdings": holdings,
        "orders": orders,
        "tradeLedger": all_ledger,
        "dailyNav": daily_nav,
        "nextActions": next_actions,
        "sources": [
            {
                "name": "NSE cash-market bhavdata",
                "dates": [dt.isoformat() for dt in trading_dates],
                "urlPattern": "https://archives.nseindia.com/products/content/sec_bhavdata_full_DDMMYYYY.csv",
            },
            {
                "name": "NSE NIFTY index close all",
                "dates": [row["date"].isoformat() for row in index_rows],
                "urlPattern": "https://archives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv",
            },
            {
                "name": "NSE F&O bhavcopy",
                "dates": [as_of.isoformat()],
                "urlPattern": "https://archives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_YYYYMMDD_F_0000.csv.zip",
            },
            {
                "name": "RBI 24-Jun-2026 T-bill full auction result",
                "url": RBI_AUCTION_RESULT_URL,
            },
            {
                "name": "NSE listing circular for 182D241226 and 364D240627",
                "url": NSE_TBILL_LISTING_URL,
            },
            {
                "name": "NSE Government securities traded on capital-market segment",
                "url": NSE_CM_TRADING_URL,
            },
            {
                "name": "NSE 29-Jun-2026 capital-market bhavcopy",
                "url": NSE_20260629_BHAVCOPY_URL,
            },
            {"name": "Zerodha published charges", "url": ZERODHA_CHARGES_URL},
        ],
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, indent=2), encoding="utf-8")
    OUT_REPORT.write_text(markdown_report(data), encoding="utf-8")
    option_log_rows = [
        {
            "entry_date": trade["entryDate"],
            "expiry_date": trade["expiryDate"],
            "short_put_strike": trade["shortStrike"],
            "long_put_strike": trade["longStrike"],
            "lots": trade["spreads"],
            "net_credit_points": trade["netCreditPoints"],
            "net_credit_rupees": trade["netEntryCredit"],
            "estimated_charges": trade["entryCharges"]["total"],
            "max_loss": trade["maxLossCash"],
            "realized_pnl": trade["realizedPnl"],
            "status": trade["status"],
            "notes": "Rule-gated NSE closing-price paper fill.",
        }
        for trade in option_trades
    ]
    write_operating_logs(orders, treasury, signals, option_log_rows)
    write_csv(
        OUT_DIR / "daily_nav.csv",
        daily_nav,
        [
            "date",
            "cash",
            "equityMarketValue",
            "treasuryMarketValue",
            "optionMarketValue",
            "nav",
            "pnl",
        ],
    )
    return data


def main() -> None:
    args = parse_args()
    data = run(args.as_of)
    summary = data["summary"]
    print(f"Wrote {OUT_JSON.relative_to(ROOT)}")
    print(f"As of {data['asOfDate']} | NAV {summary['nav']:.2f} | P&L {summary['paperPnl']:.2f}")
    print(
        f"Equity orders {summary['executedEquityOrders']} | "
        f"Treasury {data['treasury']['status']} | Options {data['optionOverlay']['status']}"
    )


if __name__ == "__main__":
    main()
