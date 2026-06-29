from decimal import Decimal
from typing import Any

import requests

from portfolio.models import Asset, TransactionType

BRAPI_BASE = "https://brapi.dev/api"
BCB_BASE = "https://api.bcb.gov.br/dados/serie/bcdata.sgs"


def get_quote(ticker: str) -> dict[str, Any] | None:
    """Fetch current price for a single ticker from brapi.dev."""
    try:
        response = requests.get(f"{BRAPI_BASE}/quote/{ticker}", timeout=10)
        response.raise_for_status()
        data = response.json()
        results = data.get("results", [])
        return results[0] if results else None
    except (requests.RequestException, KeyError, IndexError):
        return None


def get_bcb_rate(series_code: int) -> Decimal | None:
    """Fetch latest value from BCB time series (CDI=12, IPCA=433, SELIC=11)."""
    try:
        response = requests.get(
            f"{BCB_BASE}.{series_code}/dados/ultimos/1?formato=json",
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        return Decimal(str(data[0]["valor"])) if data else None
    except (requests.RequestException, KeyError, IndexError, Exception):
        return None


def calculate_position(asset: Asset) -> dict[str, Any]:
    """Calculate current position for an asset based on its transactions."""
    transactions = asset.transactions.all()
    quantity = Decimal("0")
    total_cost = Decimal("0")

    for tx in transactions:
        if tx.transaction_type == TransactionType.BUY:
            total_cost += tx.quantity * tx.price + tx.fees
            quantity += tx.quantity
        else:
            if quantity > 0:
                avg_cost = total_cost / quantity
                total_cost -= tx.quantity * avg_cost
            quantity -= tx.quantity

    avg_price = (total_cost / quantity) if quantity > 0 else Decimal("0")

    return {
        "asset": asset,
        "quantity": quantity,
        "avg_price": avg_price,
        "total_cost": total_cost,
    }


def calculate_portfolio_summary(positions: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate portfolio-level metrics from a list of enriched positions."""
    total_cost = sum(p["total_cost"] for p in positions)
    total_current = sum(p.get("current_value", p["total_cost"]) for p in positions)
    gain_loss = total_current - total_cost
    gain_loss_pct = (gain_loss / total_cost * 100) if total_cost > 0 else Decimal("0")

    return {
        "total_cost": total_cost,
        "total_current": total_current,
        "gain_loss": gain_loss,
        "gain_loss_pct": gain_loss_pct,
    }
