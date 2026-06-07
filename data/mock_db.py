"""
Mock customer + transaction data for the demo.

Sarah Chen, Omaha-based customer with one obviously fraudulent transaction
(Best Buy Orlando, $4,247.83) and six normal Omaha-area transactions.
"""
from datetime import datetime, timedelta
from schemas.models import Transaction


_CUSTOMER = {
    "id": "CUST-7842",
    "name": "Sarah Chen",
    "tier": "medium",
    "home_location": "Omaha, NE",
    "typical_amount": 85.0,  # avg per non-fraud transaction
    "phone": "(***) ***-0123",
    "email": "s****chen@****.com",
    "address": "1842 Maple St, Omaha NE 68114",
    "cards": ["CARD-4729", "CARD-8856"],
}

_now = datetime.now()

_TXNS: dict[str, Transaction] = {
    "TXN-0001": Transaction(
        id="TXN-0001", amount=4247.83, merchant="Best Buy",
        merchant_category="electronics", location="Orlando, FL",
        timestamp=_now - timedelta(minutes=14), card_id="CARD-4729"
    ),
    "TXN-0002": Transaction(
        id="TXN-0002", amount=47.20, merchant="Whole Foods",
        merchant_category="grocery", location="Omaha, NE",
        timestamp=_now - timedelta(hours=8), card_id="CARD-4729"
    ),
    "TXN-0003": Transaction(
        id="TXN-0003", amount=12.50, merchant="Starbucks",
        merchant_category="restaurant", location="Omaha, NE",
        timestamp=_now - timedelta(hours=14), card_id="CARD-4729"
    ),
    "TXN-0004": Transaction(
        id="TXN-0004", amount=128.93, merchant="Target",
        merchant_category="retail", location="Omaha, NE",
        timestamp=_now - timedelta(days=1), card_id="CARD-4729"
    ),
    "TXN-0005": Transaction(
        id="TXN-0005", amount=68.40, merchant="Hy-Vee",
        merchant_category="grocery", location="Omaha, NE",
        timestamp=_now - timedelta(days=2), card_id="CARD-4729"
    ),
    "TXN-0006": Transaction(
        id="TXN-0006", amount=22.85, merchant="Shell",
        merchant_category="fuel", location="Omaha, NE",
        timestamp=_now - timedelta(days=2), card_id="CARD-4729"
    ),
    "TXN-0007": Transaction(
        id="TXN-0007", amount=94.12, merchant="Amazon",
        merchant_category="retail", location="online",
        timestamp=_now - timedelta(days=3), card_id="CARD-4729"
    ),
}


def get_customer(customer_id: str | None = None) -> dict:
    """Single-customer demo; ignores the ID."""
    return _CUSTOMER


def get_recent_transactions_for_customer(customer_id: str, limit: int = 10) -> list[Transaction]:
    return sorted(_TXNS.values(), key=lambda t: t.timestamp, reverse=True)[:limit]


def get_transaction_by_id(transaction_id: str) -> Transaction | None:
    return _TXNS.get(transaction_id)
