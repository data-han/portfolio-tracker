from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


class PositionSchema(BaseModel):
    broker: str
    ticker: str
    name: str
    quantity: float
    avg_cost: float
    current_price: float
    market_value: float
    unrealized_pnl: float
    pnl_pct: float
    asset_class: str
    currency: str

    model_config = {"from_attributes": True}


class BrokerAllocation(BaseModel):
    broker: str
    value: float
    pct: float


class BrokerStatus(BaseModel):
    broker: str
    connected: bool
    last_sync: Optional[datetime]
    is_stale: bool


class PortfolioSummary(BaseModel):
    total_value: float
    total_unrealized_pnl: float
    total_realized_pnl: float
    total_pnl: float
    broker_allocations: List[BrokerAllocation]
    last_sync: Optional[datetime]
    broker_statuses: List[BrokerStatus]


class PortfolioPositions(BaseModel):
    positions: List[PositionSchema]
    total: int


class HistoryPoint(BaseModel):
    timestamp: datetime
    total_value: float
    unrealized_pnl: float
    realized_pnl: float


class TransactionSchema(BaseModel):
    broker: str
    timestamp: Optional[datetime]
    transaction_type: str
    ticker: str
    quantity: float
    price: float
    amount: float
    currency: str
    realized_pnl: float

    model_config = {"from_attributes": True}


class SyncResult(BaseModel):
    status: str
    synced_brokers: List[str]
    errors: List[str]


class HealthCheck(BaseModel):
    status: str
    brokers: List[BrokerStatus]
