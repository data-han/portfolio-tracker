import logging
import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..database import get_db
from ..models import PortfolioSnapshot, Position, Transaction
from ..schemas import (
    PortfolioSummary,
    PortfolioPositions,
    HistoryPoint,
    TransactionSchema,
    SyncResult,
    HealthCheck,
    BrokerAllocation,
    BrokerStatus,
    PositionSchema,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/portfolio", tags=["portfolio"])

BROKERS = ["moomoo", "ibkr", "syfe"]
BROKER_CURRENCIES = {"moomoo": "USD", "ibkr": "USD", "syfe": "SGD"}

_fx_cache: dict = {}


@router.get("/fx")
def get_fx_rates():
    """Return USD/SGD exchange rate. Cached for 1 hour, falls back to 1.35 if offline."""
    import time
    import httpx

    now = time.time()
    if _fx_cache.get("ts", 0) > now - 3600:
        return _fx_cache["rates"]

    try:
        resp = httpx.get("https://open.er-api.com/v6/latest/USD", timeout=5)
        sgd = resp.json()["rates"]["SGD"]
        rates = {"USD_SGD": sgd, "SGD_USD": 1 / sgd}
    except Exception:
        logger.warning("FX fetch failed, using fallback rate")
        rates = {"USD_SGD": 1.35, "SGD_USD": 0.741}

    _fx_cache["rates"] = rates
    _fx_cache["ts"] = now
    return rates


# ---------------------------------------------------------------------------
# Helper: load & run sync inline (avoids circular import with main.py)
# ---------------------------------------------------------------------------

def _do_sync(db: Session) -> tuple[list[str], list[str]]:
    from .. import brokers as broker_pkg  # noqa – resolved at call time
    from ..brokers import moomoo as mm_broker
    from ..brokers import ibkr as ib_broker
    from ..brokers import syfe as sy_broker

    synced, errors = [], []

    for name, module in [("moomoo", mm_broker), ("ibkr", ib_broker), ("syfe", sy_broker)]:
        try:
            data = module.fetch_data()
            _persist_broker_data(db, data, stale=False)
            synced.append(name)
        except Exception as exc:
            logger.warning("%s sync failed: %s — using stale data", name, exc)
            errors.append(f"{name}: {exc}")
            _mark_stale(db, name)

    return synced, errors


def _persist_broker_data(db: Session, data: dict, stale: bool = False):
    snap = PortfolioSnapshot(
        broker=data["broker"],
        timestamp=data.get("timestamp", datetime.datetime.utcnow()),
        total_value=data.get("total_value", 0.0),
        cash_balance=data.get("cash_balance", 0.0),
        unrealized_pnl=data.get("unrealized_pnl", 0.0),
        realized_pnl=data.get("realized_pnl", 0.0),
        is_stale=stale,
    )
    db.add(snap)
    db.flush()

    for p in data.get("positions", []):
        db.add(Position(snapshot_id=snap.id, **p))

    for t in data.get("transactions", []):
        existing = (
            db.query(Transaction)
            .filter(
                Transaction.broker == t["broker"],
                Transaction.timestamp == t.get("timestamp"),
                Transaction.ticker == t.get("ticker"),
                Transaction.amount == t.get("amount"),
            )
            .first()
        )
        if not existing:
            db.add(Transaction(**t))

    db.commit()


def _mark_stale(db: Session, broker: str):
    latest = (
        db.query(PortfolioSnapshot)
        .filter(PortfolioSnapshot.broker == broker)
        .order_by(PortfolioSnapshot.timestamp.desc())
        .first()
    )
    if latest:
        latest.is_stale = True
        db.commit()


def _latest_snapshot(db: Session, broker: str) -> PortfolioSnapshot | None:
    return (
        db.query(PortfolioSnapshot)
        .filter(PortfolioSnapshot.broker == broker)
        .order_by(PortfolioSnapshot.id.desc())
        .first()
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/summary", response_model=PortfolioSummary)
def get_summary(db: Session = Depends(get_db)):
    try:
        fx = get_fx_rates()
        usd_to_sgd = fx.get("USD_SGD", 1.35)
    except Exception:
        usd_to_sgd = 1.35

    def to_sgd(value: float, broker: str) -> float:
        if BROKER_CURRENCIES.get(broker, "USD") == "USD":
            return value * usd_to_sgd
        return value

    total_value = 0.0
    total_unrealized = 0.0
    total_realized = 0.0
    allocations = []
    statuses = []

    for broker in BROKERS:
        snap = _latest_snapshot(db, broker)
        if snap:
            value_sgd = to_sgd(snap.total_value, broker)
            upnl_sgd = to_sgd(snap.unrealized_pnl, broker)
            rpnl_sgd = to_sgd(snap.realized_pnl, broker)
            total_value += value_sgd
            total_unrealized += upnl_sgd
            total_realized += rpnl_sgd
            allocations.append({"broker": broker, "value": value_sgd, "snap": snap})
            statuses.append(
                BrokerStatus(
                    broker=broker,
                    connected=not snap.is_stale,
                    last_sync=snap.timestamp,
                    is_stale=snap.is_stale,
                )
            )
        else:
            statuses.append(
                BrokerStatus(broker=broker, connected=False, last_sync=None, is_stale=True)
            )

    broker_allocs = [
        BrokerAllocation(
            broker=a["broker"],
            value=a["value"],
            pct=(a["value"] / total_value * 100) if total_value else 0.0,
        )
        for a in allocations
    ]

    last_sync = None
    snaps_with_ts = [s for s in statuses if s.last_sync]
    if snaps_with_ts:
        last_sync = max(s.last_sync for s in snaps_with_ts)

    return PortfolioSummary(
        total_value=total_value,
        total_unrealized_pnl=total_unrealized,
        total_realized_pnl=total_realized,
        total_pnl=total_unrealized + total_realized,
        broker_allocations=broker_allocs,
        last_sync=last_sync,
        broker_statuses=statuses,
    )


@router.get("/positions", response_model=PortfolioPositions)
def get_positions(db: Session = Depends(get_db)):
    all_positions = []
    for broker in BROKERS:
        snap = _latest_snapshot(db, broker)
        if snap:
            for p in snap.positions:
                all_positions.append(PositionSchema.model_validate(p))
            if snap.cash_balance:
                currency = "SGD" if BROKER_CURRENCIES.get(broker) == "SGD" else "USD"
                all_positions.append(PositionSchema(
                    broker=broker,
                    ticker="CASH",
                    name="Cash",
                    quantity=1.0,
                    avg_cost=snap.cash_balance,
                    current_price=snap.cash_balance,
                    market_value=snap.cash_balance,
                    unrealized_pnl=0.0,
                    pnl_pct=0.0,
                    asset_class="Cash",
                    currency=currency,
                ))

    return PortfolioPositions(positions=all_positions, total=len(all_positions))


@router.get("/history", response_model=List[HistoryPoint])
def get_history(days: int = 90, db: Session = Depends(get_db)):
    since = datetime.datetime.utcnow() - datetime.timedelta(days=days)

    # Step 1: latest snapshot ID per broker per day (avoids double-counting multiple syncs)
    best_per_broker_day = (
        db.query(func.max(PortfolioSnapshot.id).label("max_id"))
        .filter(PortfolioSnapshot.timestamp >= since)
        .group_by(
            PortfolioSnapshot.broker,
            func.strftime("%Y-%m-%d", PortfolioSnapshot.timestamp),
        )
        .subquery()
    )

    # Step 2: sum those single-best snapshots across brokers, grouped by day
    rows = (
        db.query(
            func.strftime("%Y-%m-%d", PortfolioSnapshot.timestamp).label("day"),
            func.sum(PortfolioSnapshot.total_value).label("total_value"),
            func.sum(PortfolioSnapshot.unrealized_pnl).label("unrealized_pnl"),
            func.sum(PortfolioSnapshot.realized_pnl).label("realized_pnl"),
            func.max(PortfolioSnapshot.timestamp).label("timestamp"),
        )
        .join(best_per_broker_day, PortfolioSnapshot.id == best_per_broker_day.c.max_id)
        .group_by("day")
        .order_by("day")
        .all()
    )

    return [
        HistoryPoint(
            timestamp=r.timestamp,
            total_value=r.total_value or 0.0,
            unrealized_pnl=r.unrealized_pnl or 0.0,
            realized_pnl=r.realized_pnl or 0.0,
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Geography lookup
# ---------------------------------------------------------------------------

_TICKER_GEO: dict[str, str] = {
    # Moomoo US equities
    "US.NVDA": "US", "US.AAPL": "US", "US.AMZN": "US", "US.META": "US",
    "US.MSFT": "US", "US.SNOW": "US", "SNOW": "US", "US.NIO": "China",
    "US.PSFE": "US", "US.PYPL": "US", "US.EVGO": "US", "KVYO": "US",
    "US.SOFI260605P14500": "US",
    # IBKR
    "VWRA": "Global",
    # Syfe Globalequity
    "CSPX": "US", "QQQ": "US", "XDEW": "US", "DUHP": "US",
    "DFAT": "US", "MOAT": "US",
    "EFA": "Developed ex-US",
    "EIMI": "Emerging Markets", "MCHI": "China", "KWEB": "China",
    # Syfe REITs
    "KDCREIT": "Singapore", "MLT": "Singapore", "CICT": "Singapore",
    "CLAR": "Singapore", "FCT": "Singapore", "FLT": "Singapore",
    "MINT": "Singapore", "KREIT": "Singapore", "MPACT": "Singapore",
    "SUN": "Singapore", "LREIT": "Singapore", "CAREIT": "Singapore",
    "PREIT": "Singapore", "CLAS": "Singapore", "AAREIT": "Singapore",
    "CLINT": "India", "EREIT": "Singapore", "CLCT": "China",
    "CDREIT": "Singapore", "SGREIT": "Singapore",
    # Syfe Disruptive Technology
    "SMH": "US", "CHAT": "Global", "QTUM": "Global", "BOTZ": "Global",
    "CIBR": "US", "ESPO": "Global", "CLOU": "US", "BLOK": "Global",
    # J.P. Morgan multi-region
    "JREU": "US", "JERA": "Europe", "JREM": "Emerging Markets",
    "JREJ": "Japan", "JREA": "Asia Pacific",
}

_GEO_ORDER = ["US", "Singapore", "Global", "Emerging Markets",
               "Developed ex-US", "Europe", "China", "Japan", "Asia Pacific", "India", "Other"]


def _ticker_geo(ticker: str) -> str:
    if ticker in _TICKER_GEO:
        return _TICKER_GEO[ticker]
    if ticker.startswith("US."):
        return "US"
    return "Other"


@router.get("/insights")
def get_insights(db: Session = Depends(get_db)):
    try:
        fx = get_fx_rates()
        usd_to_sgd = fx.get("USD_SGD", 1.35)
    except Exception:
        usd_to_sgd = 1.35

    def to_sgd(value: float, currency: str) -> float:
        return value * usd_to_sgd if currency == "USD" else value

    by_class: dict[str, float] = {}
    by_geo: dict[str, float] = {}

    for broker in BROKERS:
        snap = _latest_snapshot(db, broker)
        if not snap:
            continue
        for p in snap.positions:
            if not p.market_value:
                continue
            val = to_sgd(p.market_value, p.currency or "USD")
            asset_class = p.asset_class or "Other"
            by_class[asset_class] = by_class.get(asset_class, 0.0) + val

            if asset_class == "Cash":
                geo = "Cash"
            else:
                geo = _ticker_geo(p.ticker or "")
            by_geo[geo] = by_geo.get(geo, 0.0) + val

    total_class = sum(by_class.values()) or 1.0
    total_geo = sum(by_geo.values()) or 1.0

    class_order = ["Equity", "ETF", "REIT", "Fund", "Cash", "Bond", "Options", "Futures", "Crypto", "Other"]
    by_class_list = sorted(
        [{"name": k, "value": round(v, 2), "pct": round(v / total_class * 100, 1)} for k, v in by_class.items()],
        key=lambda x: class_order.index(x["name"]) if x["name"] in class_order else 99,
    )

    geo_order = _GEO_ORDER + ["Cash"]
    by_geo_list = sorted(
        [{"name": k, "value": round(v, 2), "pct": round(v / total_geo * 100, 1)} for k, v in by_geo.items()],
        key=lambda x: geo_order.index(x["name"]) if x["name"] in geo_order else 99,
    )

    return {"by_asset_class": by_class_list, "by_geography": by_geo_list}


@router.get("/earnings", response_model=List[TransactionSchema])
def get_earnings(db: Session = Depends(get_db)):
    txns = (
        db.query(Transaction)
        .order_by(Transaction.timestamp.desc())
        .limit(500)
        .all()
    )
    return [TransactionSchema.model_validate(t) for t in txns]


@router.post("/sync", response_model=SyncResult)
def trigger_sync(db: Session = Depends(get_db)):
    synced, errors = _do_sync(db)
    return SyncResult(
        status="ok" if not errors else "partial",
        synced_brokers=synced,
        errors=errors,
    )
