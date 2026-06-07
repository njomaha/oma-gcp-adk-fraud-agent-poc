"""Transaction lookup tools. Wrap the mock DB."""
from data.mock_db import (
    get_recent_transactions_for_customer,
    get_transaction_by_id,
)


def get_recent_transactions(customer_id: str, limit: int = 10) -> dict:
    txns = get_recent_transactions_for_customer(customer_id, limit)
    return {
        "customer_id": customer_id,
        "count": len(txns),
        "transactions": [
            {
                "id": t.id,
                "amount": t.amount,
                "merchant": t.merchant,
                "merchant_category": t.merchant_category,
                "location": t.location,
                "timestamp": t.timestamp.isoformat(),
                "card_id": t.card_id,
            }
            for t in txns
        ],
    }


def get_transaction_detail(transaction_id: str) -> dict:
    t = get_transaction_by_id(transaction_id)
    if not t:
        return {"success": False, "error": f"Transaction {transaction_id} not found"}
    return {
        "success": True,
        "id": t.id,
        "amount": t.amount,
        "merchant": t.merchant,
        "merchant_category": t.merchant_category,
        "location": t.location,
        "timestamp": t.timestamp.isoformat(),
        "card_id": t.card_id,
    }
