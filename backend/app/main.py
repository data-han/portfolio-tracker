import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import engine, SessionLocal, Base
from .routers.portfolio import router as portfolio_router, _do_sync
from .scheduler import start_scheduler, stop_scheduler
from .schemas import HealthCheck, BrokerStatus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ensured")

    # Initial sync on startup (best-effort)
    try:
        db = SessionLocal()
        _do_sync(db)
        db.close()
        logger.info("Initial sync complete")
    except Exception as exc:
        logger.warning("Initial sync failed: %s", exc)

    # Start background scheduler
    start_scheduler(_scheduled_sync)

    yield

    stop_scheduler()


async def _scheduled_sync():
    try:
        db = SessionLocal()
        _do_sync(db)
        db.close()
    except Exception as exc:
        logger.warning("Scheduled sync error: %s", exc)


app = FastAPI(
    title="Portfolio Tracker",
    description="Self-hosted portfolio aggregator for moomoo, IBKR, and Syfe",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(portfolio_router)


@app.get("/health", response_model=HealthCheck, tags=["health"])
def health_check():
    from .brokers import moomoo as mm
    from .brokers import ibkr as ib
    from .brokers import syfe as sy

    statuses = [
        BrokerStatus(
            broker="moomoo",
            connected=mm.check_connection(),
            last_sync=None,
            is_stale=False,
        ),
        BrokerStatus(
            broker="ibkr",
            connected=ib.check_connection(),
            last_sync=None,
            is_stale=False,
        ),
        BrokerStatus(
            broker="syfe",
            connected=True,
            last_sync=None,
            is_stale=False,
        ),
    ]

    all_ok = all(s.connected for s in statuses if s.broker != "syfe")
    return HealthCheck(status="ok" if all_ok else "degraded", brokers=statuses)
