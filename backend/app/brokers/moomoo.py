import logging
import datetime
from typing import Optional

from ..config import settings

logger = logging.getLogger(__name__)

BROKER_NAME = "moomoo"


def fetch_data() -> dict:
    try:
        from moomoo import OpenSecTradeContext, TrdEnv, RET_OK

        ctx = OpenSecTradeContext(host=settings.MOOMOO_HOST, port=settings.MOOMOO_PORT)
        trd_env = TrdEnv.REAL

        # --- Account list (needed to get acc_id in v10+) ---
        ret, acc_list = ctx.get_acc_list()
        logger.info("moomoo acc_list ret=%s data=%s", ret, acc_list)
        if ret != RET_OK:
            raise RuntimeError(f"get_acc_list failed: {acc_list}")

        acc_id = int(acc_list["acc_id"].iloc[0]) if not acc_list.empty else 0

        # --- Account summary ---
        ret, acc_df = ctx.accinfo_query(acc_id=acc_id, trd_env=trd_env, currency="USD")
        logger.info("moomoo accinfo ret=%s columns=%s", ret, list(acc_df.columns) if ret == RET_OK else acc_df)
        if ret != RET_OK:
            raise RuntimeError(f"accinfo_query failed: {acc_df}")

        logger.info("moomoo accinfo rows:\n%s", acc_df.to_string())

        row = acc_df.iloc[0]
        # Column names vary by SDK version — try both naming conventions
        total_value = _col(row, ["total_assets", "totalAssets"], 0.0)
        cash_balance = _col(row, ["cash", "cashBalance", "available_funds"], 0.0)
        unrealized_pnl = _col(row, ["unrealized_pl", "unrealizedPl", "unrealized_profit_loss"], 0.0)
        realized_pnl = _col(row, ["realized_pl", "realizedPl", "realized_profit_loss"], 0.0)

        logger.info(
            "moomoo summary: total=%.2f cash=%.2f upnl=%.2f rpnl=%.2f",
            total_value, cash_balance, unrealized_pnl, realized_pnl,
        )

        # --- Positions ---
        ret, pos_df = ctx.position_list_query(acc_id=acc_id, trd_env=trd_env)
        logger.info("moomoo positions ret=%s columns=%s", ret, list(pos_df.columns) if ret == RET_OK else pos_df)
        positions = []
        if ret == RET_OK and not pos_df.empty:
            logger.info("moomoo positions rows:\n%s", pos_df.to_string())
            for _, p in pos_df.iterrows():
                market_val = float(p.get("market_val", p.get("market_value", 0)))
                cost_price = float(p.get("cost_price", p.get("avg_cost", 0)))
                qty = float(p.get("qty", p.get("quantity", 0)))
                nominal_price = float(p.get("nominal_price", p.get("current_price", 0)))
                pl_val = float(p.get("pl_val", p.get("unrealized_pl", 0)))
                pl_ratio = float(p.get("pl_ratio", p.get("pnl_ratio", 0)))

                positions.append({
                    "broker": BROKER_NAME,
                    "ticker": str(p.get("code", p.get("stock_code", ""))),
                    "name": str(p.get("stock_name", "")),
                    "quantity": qty,
                    "avg_cost": cost_price,
                    "current_price": nominal_price,
                    "market_value": market_val,
                    "unrealized_pnl": pl_val,
                    "pnl_pct": pl_ratio,
                    "asset_class": "Equity",
                    "currency": str(p.get("currency", "USD")),
                })

        # --- Transaction history (last 90 days) ---
        from_date = (datetime.date.today() - datetime.timedelta(days=90)).strftime("%Y-%m-%d")
        to_date = datetime.date.today().strftime("%Y-%m-%d")
        ret, deal_df = ctx.history_deal_list_query(
            acc_id=acc_id, trd_env=trd_env, start=from_date, end=to_date
        )
        transactions = []
        if ret == RET_OK and not deal_df.empty:
            for _, t in deal_df.iterrows():
                qty = float(t.get("qty", 0))
                price = float(t.get("price", 0))
                transactions.append({
                    "broker": BROKER_NAME,
                    "timestamp": _parse_ts(str(t.get("create_time", ""))),
                    "transaction_type": str(t.get("trd_side", "UNKNOWN")).upper(),
                    "ticker": str(t.get("code", "")),
                    "quantity": qty,
                    "price": price,
                    "amount": qty * price,
                    "currency": str(t.get("currency", "USD")),
                    "realized_pnl": 0.0,
                })

        ctx.close()

        return {
            "broker": BROKER_NAME,
            "total_value": total_value,
            "cash_balance": cash_balance,
            "unrealized_pnl": unrealized_pnl,
            "realized_pnl": realized_pnl,
            "positions": positions,
            "transactions": transactions,
            "timestamp": datetime.datetime.utcnow(),
            "connected": True,
        }

    except Exception as exc:
        logger.warning("moomoo fetch failed: %s", exc, exc_info=True)
        raise


def check_connection() -> bool:
    try:
        from moomoo import OpenSecTradeContext, TrdEnv

        ctx = OpenSecTradeContext(host=settings.MOOMOO_HOST, port=settings.MOOMOO_PORT)
        ret, _ = ctx.get_acc_list()
        ctx.close()
        return ret == 0
    except Exception:
        return False


def _col(row, names: list, default: float) -> float:
    for n in names:
        if n in row.index and row[n] is not None:
            try:
                return float(row[n])
            except (TypeError, ValueError):
                pass
    return default


def _parse_ts(ts_str: str) -> Optional[datetime.datetime]:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(ts_str, fmt)
        except ValueError:
            continue
    return None
