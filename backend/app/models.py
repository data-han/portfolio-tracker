import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    broker = Column(String, nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    total_value = Column(Float, default=0.0)
    cash_balance = Column(Float, default=0.0)
    unrealized_pnl = Column(Float, default=0.0)
    realized_pnl = Column(Float, default=0.0)
    is_stale = Column(Boolean, default=False)

    positions = relationship(
        "Position", back_populates="snapshot", cascade="all, delete-orphan"
    )


class Position(Base):
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, index=True)
    snapshot_id = Column(Integer, ForeignKey("portfolio_snapshots.id"), nullable=False)
    broker = Column(String, nullable=False)
    ticker = Column(String, default="")
    name = Column(String, default="")
    quantity = Column(Float, default=0.0)
    avg_cost = Column(Float, default=0.0)
    current_price = Column(Float, default=0.0)
    market_value = Column(Float, default=0.0)
    unrealized_pnl = Column(Float, default=0.0)
    pnl_pct = Column(Float, default=0.0)
    asset_class = Column(String, default="Unknown")
    currency = Column(String, default="USD")

    snapshot = relationship("PortfolioSnapshot", back_populates="positions")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    broker = Column(String, nullable=False, index=True)
    timestamp = Column(DateTime, index=True)
    transaction_type = Column(String, default="")  # BUY, SELL, DIVIDEND, etc.
    ticker = Column(String, default="")
    quantity = Column(Float, default=0.0)
    price = Column(Float, default=0.0)
    amount = Column(Float, default=0.0)
    currency = Column(String, default="USD")
    realized_pnl = Column(Float, default=0.0)
