import os
import glob
import re
import logging
import datetime
from typing import Optional

import httpx
import pandas as pd

from ..config import settings

logger = logging.getLogger(__name__)

BROKER_NAME = "syfe"

_PORTFOLIO_HEADER_RE = re.compile(
    r"Portfolio name\s*:\s*(.+?)\s+\w+\s+Currency\s*:\s*(\w+)\s+Closing balance\s*:\s*([\d,]+\.?\d*)"
)
_TXN_HEADER_RE = re.compile(r"Transaction statement")
_STATEMENT_DATE_RE = re.compile(r"Statement date\s*:\s*(\d{2} \w+ \d{4})")
_PERIOD_END_RE = re.compile(r"\(\d{2} \w+ \d{4}\s*-\s*(\d{2} \w+ \d{4})\)")
_ACCOUNT_GLANCE_RE = re.compile(
    r"Your account at a glance\s+Currency\s*:\s*(\w+)\s+Investment portfolio\(s\)\s+([\d,]+\.?\d*)"
)


def fetch_data() -> dict:
    data_dir = os.path.abspath(settings.SYFE_DATA_DIR)
    pdf_files = sorted(glob.glob(os.path.join(data_dir, "*.pdf")))
    csv_files = sorted(glob.glob(os.path.join(data_dir, "*.csv")))

    if pdf_files:
        # Use the most recent PDF (sorted alphabetically, works for "Month YYYY" naming)
        return _parse_pdf(pdf_files[-1])

    if csv_files:
        return _parse_csvs(csv_files)

    logger.info("No Syfe files found in %s", data_dir)
    return _empty_result()


def check_connection() -> bool:
    return True


# ---------------------------------------------------------------------------
# PDF parser
# ---------------------------------------------------------------------------

def _parse_pdf(path: str) -> dict:
    try:
        import pdfplumber
    except ImportError:
        logger.error("pdfplumber not installed — cannot parse Syfe PDF")
        return _empty_result()

    positions = []
    transactions = []
    total_value_sgd = 0.0
    total_value_usd = 0.0
    unrealized_pnl = 0.0
    statement_ts = datetime.datetime.utcnow()

    logger.info("Parsing Syfe PDF: %s", os.path.basename(path))

    with pdfplumber.open(path) as pdf:
        full_text = "\n".join(p.extract_text() or "" for p in pdf.pages)

        # Use period end date (e.g. "30 Apr 2026") as snapshot timestamp so the
        # frontend can display which month the data covers.
        pm = _PERIOD_END_RE.search(full_text)
        if pm:
            try:
                statement_ts = datetime.datetime.strptime(pm.group(1), "%d %b %Y")
            except ValueError:
                pass

        # Account-level totals from "Your account at a glance" blocks
        for m in _ACCOUNT_GLANCE_RE.finditer(full_text):
            ccy, amt = m.group(1), _amt(m.group(2))
            if ccy == "SGD":
                total_value_sgd = amt
            elif ccy == "USD":
                total_value_usd = amt

        # Track portfolio context across pages (for multi-page tables with no header on continuation pages)
        current_portfolio_name = ""
        current_currency = "SGD"
        current_asset_class = "Fund"

        for page in pdf.pages:
            text = page.extract_text() or ""

            # --- Portfolio detail page ---
            pm = _PORTFOLIO_HEADER_RE.search(text)
            is_txn_page = _TXN_HEADER_RE.search(text)

            if pm and not is_txn_page:
                current_portfolio_name = pm.group(1).strip()
                current_currency = pm.group(2).strip()
                current_asset_class = _portfolio_asset_class(current_portfolio_name)

            if (pm or (current_portfolio_name and not is_txn_page)) and not is_txn_page:
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        if not row or len(row) < 5:
                            continue
                        name = _clean(row[0])
                        symbol = _clean(row[1])
                        opening_s = _clean(row[2])
                        closing_s = _clean(row[4])

                        if not symbol or symbol in ("Symbol", "—", "-", ""):
                            continue
                        if symbol == "CASH":
                            continue

                        opening = _amt(opening_s)
                        closing = _amt(closing_s)
                        if closing == 0:
                            continue

                        upnl = closing - opening
                        pnl_pct = (upnl / opening * 100) if opening else 0.0

                        positions.append({
                            "broker": BROKER_NAME,
                            "ticker": symbol,
                            "name": name,
                            "quantity": 1.0,
                            "avg_cost": opening,
                            "current_price": closing,
                            "market_value": closing,
                            "unrealized_pnl": upnl,
                            "pnl_pct": pnl_pct,
                            "asset_class": current_asset_class,
                            "currency": current_currency,
                        })

                        if current_currency == "SGD":
                            unrealized_pnl += upnl

            # --- Transaction page ---
            elif is_txn_page:
                pm2 = re.search(r"Portfolio name\s*:\s*(.+)", text)
                portfolio_name = pm2.group(1).strip() if pm2 else ""

                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        if not row or len(row) < 5:
                            continue
                        date_s = _clean(row[0])
                        details = _clean(row[1])
                        symbol = _clean(row[2])
                        currency = _clean(row[3])
                        amount_s = _clean(row[-1])

                        if not date_s or date_s == "Date":
                            continue

                        try:
                            ts = datetime.datetime.strptime(date_s, "%Y-%m-%d")
                        except ValueError:
                            continue

                        amount = _amt(amount_s)
                        details_up = details.upper()

                        if "DIVIDEND" in details_up:
                            txn_type = "DIVIDEND"
                        elif "FEE" in details_up:
                            txn_type = "FEE"
                        else:
                            txn_type = details_up.replace(" ", "_")

                        ticker = symbol if symbol and symbol not in ("-", "") else portfolio_name
                        ccy = currency if currency in ("USD", "SGD") else "SGD"

                        transactions.append({
                            "broker": BROKER_NAME,
                            "timestamp": ts,
                            "transaction_type": txn_type,
                            "ticker": ticker,
                            "quantity": 0.0,
                            "price": 0.0,
                            "amount": amount,
                            "currency": ccy,
                            "realized_pnl": amount if txn_type == "DIVIDEND" else 0.0,
                        })

    # Convert USD portfolio total to SGD and add to total
    if total_value_usd:
        try:
            r = httpx.get("https://open.er-api.com/v6/latest/USD", timeout=5)
            usd_sgd = r.json()["rates"]["SGD"]
        except Exception:
            usd_sgd = 1.35
        total_value_sgd += total_value_usd * usd_sgd

    logger.info(
        "Syfe PDF parsed: %d positions, %d transactions, total_sgd=%.2f upnl=%.2f",
        len(positions), len(transactions), total_value_sgd, unrealized_pnl,
    )

    return {
        "broker": BROKER_NAME,
        "total_value": total_value_sgd,
        "cash_balance": 0.0,
        "unrealized_pnl": unrealized_pnl,
        "realized_pnl": 0.0,
        "positions": positions,
        "transactions": transactions,
        "timestamp": statement_ts,
        "connected": True,
    }


# ---------------------------------------------------------------------------
# CSV parser (kept as fallback)
# ---------------------------------------------------------------------------

_COL_ALIASES = {
    "date": ["date", "transaction date", "trade date", "value date"],
    "portfolio": ["portfolio", "portfolio name", "fund", "account"],
    "value": ["value", "portfolio value", "total value", "net asset value", "nav", "amount"],
    "returns": ["returns", "return", "gain/loss", "pnl", "profit/loss", "unrealized pnl"],
    "transaction_type": ["type", "transaction type", "action", "activity"],
    "ticker": ["ticker", "symbol", "code", "security"],
    "quantity": ["quantity", "units", "shares", "qty"],
    "price": ["price", "unit price", "nav price"],
    "amount": ["amount", "transaction amount", "gross amount"],
}


def _resolve_col(df: pd.DataFrame, canonical: str) -> Optional[str]:
    lower_cols = {c.lower().strip(): c for c in df.columns}
    for alias in _COL_ALIASES.get(canonical, []):
        if alias in lower_cols:
            return lower_cols[alias]
    return None


def _parse_csvs(csv_files: list) -> dict:
    all_positions, all_transactions = [], []
    latest_value = 0.0
    latest_returns = 0.0
    latest_ts = None

    for path in csv_files:
        try:
            df = pd.read_csv(path)
            df.columns = [c.strip() for c in df.columns]

            date_col = _resolve_col(df, "date")
            portfolio_col = _resolve_col(df, "portfolio")
            value_col = _resolve_col(df, "value")
            returns_col = _resolve_col(df, "returns")
            type_col = _resolve_col(df, "transaction_type")
            ticker_col = _resolve_col(df, "ticker")
            qty_col = _resolve_col(df, "quantity")
            price_col = _resolve_col(df, "price")
            amount_col = _resolve_col(df, "amount")

            df["_parsed_date"] = (
                pd.to_datetime(df[date_col], errors="coerce", dayfirst=True) if date_col else pd.NaT
            )

            if value_col:
                portfolios = df[portfolio_col].dropna().unique() if portfolio_col else ["Syfe"]
                for portfolio in portfolios:
                    sub = df[df[portfolio_col] == portfolio].copy() if portfolio_col else df.copy()
                    if sub.empty:
                        continue
                    sub = sub.sort_values("_parsed_date", ascending=False)
                    row = sub.iloc[0]
                    val = float(row[value_col]) if value_col else 0.0
                    ret = float(row[returns_col]) if returns_col else 0.0
                    ts = row["_parsed_date"]
                    ts = ts.to_pydatetime() if pd.notna(ts) else datetime.datetime.utcnow()
                    latest_value += val
                    latest_returns += ret
                    if latest_ts is None or ts > latest_ts:
                        latest_ts = ts
                    all_positions.append({
                        "broker": BROKER_NAME, "ticker": str(portfolio), "name": str(portfolio),
                        "quantity": 1.0, "avg_cost": 0.0, "current_price": val, "market_value": val,
                        "unrealized_pnl": ret,
                        "pnl_pct": (ret / (val - ret) * 100) if (val - ret) != 0 else 0.0,
                        "asset_class": "Fund", "currency": "SGD",
                    })

            if type_col:
                for _, row in df.iterrows():
                    ts = row["_parsed_date"]
                    ts = ts.to_pydatetime() if pd.notna(ts) else None
                    qty = float(row[qty_col]) if qty_col else 0.0
                    price = float(row[price_col]) if price_col else 0.0
                    amt = float(row[amount_col]) if amount_col else qty * price
                    ticker = (str(row[ticker_col]) if ticker_col else
                              (str(row[portfolio_col]) if portfolio_col else "SYFE"))
                    all_transactions.append({
                        "broker": BROKER_NAME, "timestamp": ts,
                        "transaction_type": str(row[type_col]).upper(),
                        "ticker": ticker, "quantity": qty, "price": price,
                        "amount": amt, "currency": "SGD", "realized_pnl": 0.0,
                    })
        except Exception as exc:
            logger.warning("Failed to parse Syfe CSV %s: %s", path, exc)

    return {
        "broker": BROKER_NAME,
        "total_value": latest_value,
        "cash_balance": 0.0,
        "unrealized_pnl": latest_returns,
        "realized_pnl": 0.0,
        "positions": all_positions,
        "transactions": all_transactions,
        "timestamp": latest_ts or datetime.datetime.utcnow(),
        "connected": True,
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _empty_result() -> dict:
    return {
        "broker": BROKER_NAME, "total_value": 0.0, "cash_balance": 0.0,
        "unrealized_pnl": 0.0, "realized_pnl": 0.0,
        "positions": [], "transactions": [],
        "timestamp": datetime.datetime.utcnow(), "connected": True,
    }


def _clean(val) -> str:
    return (val or "").strip().replace("\n", " ")


def _amt(s: str) -> float:
    try:
        return float(str(s).replace(",", "").strip())
    except (ValueError, TypeError):
        return 0.0


def _portfolio_asset_class(name: str) -> str:
    n = name.lower()
    if "reit" in n:
        return "REIT"
    if "tech" in n or "disrupt" in n:
        return "ETF"
    if "equity" in n or "global" in n or "jpmorgan" in n or "j.p" in n:
        return "ETF"
    return "Fund"
