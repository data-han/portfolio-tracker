import logging
import datetime
import time
import xml.etree.ElementTree as ET

import httpx

from ..config import settings

logger = logging.getLogger(__name__)

BROKER_NAME = "ibkr"

_REQUEST_URL = "https://gdcdyn.interactivebrokers.com/Universal/servlet/FlexStatementService.SendRequest"
_FETCH_URL = "https://gdcdyn.interactivebrokers.com/Universal/servlet/FlexStatementService.GetStatement"


def fetch_data() -> dict:
    if not settings.IBKR_FLEX_TOKEN or not settings.IBKR_FLEX_QUERY_ID:
        raise RuntimeError("IBKR_FLEX_TOKEN and IBKR_FLEX_QUERY_ID not configured")

    xml_text = _download_flex_report()
    return _parse_flex_xml(xml_text)


def check_connection() -> bool:
    return bool(settings.IBKR_FLEX_TOKEN and settings.IBKR_FLEX_QUERY_ID)


# ---------------------------------------------------------------------------
# Flex Web Service helpers
# ---------------------------------------------------------------------------

def _download_flex_report() -> str:
    """Request a Flex report and poll until ready. Returns raw XML string."""
    with httpx.Client(timeout=30) as client:
        # Step 1 — request report generation
        resp = client.get(_REQUEST_URL, params={
            "v": "3",
            "t": settings.IBKR_FLEX_TOKEN,
            "q": settings.IBKR_FLEX_QUERY_ID,
            "type": "AF",
        })
        resp.raise_for_status()
        logger.info("IBKR Flex request response: %s", resp.text[:300])

        root = ET.fromstring(resp.text)
        status = _text(root, "Status")
        ref_code = _text(root, "ReferenceCode")

        if status != "Success" or not ref_code:
            err = _text(root, "ErrorMessage") or resp.text
            raise RuntimeError(f"Flex request failed: {err}")

        # Step 2 — poll for result (IBKR takes a few seconds to generate)
        for attempt in range(15):
            time.sleep(2)
            fetch_resp = client.get(_FETCH_URL, params={
                "v": "3",
                "t": settings.IBKR_FLEX_TOKEN,
                "q": ref_code,
                "type": "AF",
            })
            fetch_resp.raise_for_status()

            if "<FlexStatement " in fetch_resp.text or "<FlexStatements" in fetch_resp.text:
                logger.info("IBKR Flex report ready after %d polls", attempt + 1)
                return fetch_resp.text

            # Still processing
            poll_root = ET.fromstring(fetch_resp.text)
            poll_status = _text(poll_root, "Status")
            if poll_status not in ("Processing", "Success"):
                err = _text(poll_root, "ErrorMessage") or fetch_resp.text
                raise RuntimeError(f"Flex fetch failed: {err}")

        raise RuntimeError("IBKR Flex report timed out after 30s")


def _parse_flex_xml(xml_text: str) -> dict:
    root = ET.fromstring(xml_text)

    positions = []
    transactions = []
    authoritative_total = None
    cash_by_currency: dict[str, float] = {}  # currency -> ending cash
    unrealized_pnl = 0.0
    realized_pnl = 0.0

    for stmt in root.iter("FlexStatement"):
        # --- Open Positions ---
        for pos in stmt.iter("OpenPosition"):
            symbol = pos.get("symbol", "")
            currency = pos.get("currency", "USD")
            qty = _f(pos.get("position", 0))
            mark_price = _f(pos.get("markPrice", 0))
            pos_value = _f(pos.get("positionValue", 0))
            cost_price = _f(pos.get("costBasisPrice", pos.get("openPrice", 0)))
            upnl = _f(pos.get("fifoPnlUnrealized", 0))
            pnl_pct = ((upnl / (cost_price * abs(qty))) * 100) if cost_price and qty else 0.0
            asset_cat = _map_asset_cat(pos.get("assetCategory", ""), pos.get("isETF", ""))

            unrealized_pnl += upnl

            positions.append({
                "broker": BROKER_NAME,
                "ticker": symbol,
                "name": pos.get("description", symbol),
                "quantity": qty,
                "avg_cost": cost_price,
                "current_price": mark_price,
                "market_value": pos_value,
                "unrealized_pnl": upnl,
                "pnl_pct": pnl_pct,
                "asset_class": asset_cat,
                "currency": currency,
            })

        # --- Trades ---
        for trade in stmt.iter("Trade"):
            qty = _f(trade.get("quantity", 0))
            price = _f(trade.get("tradePrice", 0))
            amount = _f(trade.get("tradeMoney", qty * price))
            rpnl = _f(trade.get("realizedPnL", 0))
            realized_pnl += rpnl

            raw_date = trade.get("tradeDate", "") or trade.get("dateTime", "")
            ts = _parse_date(raw_date)

            transactions.append({
                "broker": BROKER_NAME,
                "timestamp": ts,
                "transaction_type": (trade.get("buySell") or "UNKNOWN").upper(),
                "ticker": trade.get("symbol", ""),
                "quantity": qty,
                "price": price,
                "amount": abs(amount),
                "currency": trade.get("currency", "USD"),
                "realized_pnl": rpnl,
            })

        # --- Cash Transactions (dividends etc.) ---
        for cash in stmt.iter("CashTransaction"):
            amount = _f(cash.get("amount", 0))
            txn_type = cash.get("type", "CASH").upper().replace(" ", "_")
            raw_date = cash.get("dateTime", cash.get("date", ""))
            ts = _parse_date(raw_date)

            if txn_type in ("DIVIDENDS", "DIVIDEND"):
                transactions.append({
                    "broker": BROKER_NAME,
                    "timestamp": ts,
                    "transaction_type": "DIVIDEND",
                    "ticker": _extract_ticker(cash.get("description", "")),
                    "quantity": 0.0,
                    "price": 0.0,
                    "amount": amount,
                    "currency": cash.get("currency", "USD"),
                    "realized_pnl": amount,
                })

        # --- Cash balances per currency from CashReport ---
        for cr in stmt.iter("CashReportCurrency"):
            currency = cr.get("currency", "")
            if not currency or currency == "BASE_SUMMARY":
                continue
            ending = _f(cr.get("endingCash", 0))
            if ending:
                cash_by_currency[currency] = ending

        # --- Authoritative NAV (if Flex query includes these sections) ---
        for eq in stmt.iter("EquitySummaryByReportDateInBase"):
            v = _f(eq.get("total", 0))
            if v:
                authoritative_total = v
        for nav in stmt.iter("NetAssetValue"):
            v = _f(nav.get("total", 0))
            if v:
                authoritative_total = v
        for ai in stmt.iter("AccountInformation"):
            v = _f(ai.get("netLiquidation", ai.get("equityWithLoanValue", 0)))
            if v:
                authoritative_total = v

    # Add each currency's cash as a position so the frontend shows it correctly
    for currency, amount in cash_by_currency.items():
        positions.append({
            "broker": BROKER_NAME,
            "ticker": "CASH",
            "name": f"Cash ({currency})",
            "quantity": 1.0,
            "avg_cost": amount,
            "current_price": amount,
            "market_value": amount,
            "unrealized_pnl": 0.0,
            "pnl_pct": 0.0,
            "asset_class": "Cash",
            "currency": currency,
        })

    # total_value stored in USD so the summary's USD→SGD conversion works correctly.
    # Convert each cash currency to USD using live rates (fallback to known rates).
    fx_to_usd = _fx_rates_to_usd()
    equity_value_usd = sum(
        p["market_value"] for p in positions if p["asset_class"] != "Cash"
    )
    cash_value_usd = sum(
        amount * fx_to_usd.get(currency, 1.0)
        for currency, amount in cash_by_currency.items()
    )

    if authoritative_total:
        total_value = authoritative_total
    else:
        total_value = equity_value_usd + cash_value_usd

    logger.info(
        "IBKR Flex parsed: %d positions, cash=%s, total_usd=%.2f upnl=%.2f",
        len(positions) - len(cash_by_currency), dict(cash_by_currency), total_value, unrealized_pnl,
    )

    return {
        "broker": BROKER_NAME,
        "total_value": total_value,
        "cash_balance": 0.0,  # cash is tracked as positions with correct currencies
        "unrealized_pnl": unrealized_pnl,
        "realized_pnl": realized_pnl,
        "positions": positions,
        "transactions": transactions,
        "timestamp": datetime.datetime.utcnow(),
        "connected": True,
    }


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _text(root: ET.Element, tag: str) -> str:
    el = root.find(f".//{tag}")
    return el.text.strip() if el is not None and el.text else ""


def _f(val) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def _parse_date(s: str) -> datetime.datetime | None:
    if not s:
        return None
    # IBKR formats: "2024-01-15" or "2024-01-15;10:30:00" or "20240115"
    s = s.replace(";", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.datetime.strptime(s[:len(fmt)], fmt)
        except ValueError:
            continue
    return None


def _map_asset_cat(cat: str, is_etf: str = "") -> str:
    if is_etf and is_etf.upper() in ("Y", "YES", "1", "TRUE"):
        return "ETF"
    mapping = {
        "STK": "Equity", "OPT": "Options", "FUT": "Futures",
        "CASH": "Forex", "BOND": "Bond", "FUND": "Fund",
        "ETF": "ETF", "CFD": "CFD", "CRYPTO": "Crypto",
        "WAR": "Warrant",
    }
    return mapping.get((cat or "").upper(), "Other")


def _fx_rates_to_usd() -> dict[str, float]:
    """Return {currency: rate_to_usd} — 1 unit of currency = X USD."""
    fallback = {"USD": 1.0, "SGD": 1/1.35, "EUR": 1.08, "GBP": 1.25, "HKD": 1/7.8, "AUD": 0.65}
    try:
        resp = httpx.get("https://open.er-api.com/v6/latest/USD", timeout=5)
        rates_from_usd = resp.json().get("rates", {})
        return {ccy: 1.0 / rate for ccy, rate in rates_from_usd.items() if rate}
    except Exception:
        return fallback


def _extract_ticker(description: str) -> str:
    """Pull ticker from IBKR dividend descriptions like 'AAPL(US037...) CASH DIVIDEND'."""
    if "(" in description:
        return description.split("(")[0].strip()
    return description.split()[0] if description else ""
