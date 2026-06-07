"""Fraud investigation ticketing. Mock implementation."""
import random
import time
from datetime import datetime


_ANALYSTS = ["Maria Chen", "David Patel", "Aisha Williams", "Marcus Johnson"]
_ticket_counter = [8730]


def create_fraud_ticket(
    customer_id: str,
    transaction_id: str,
    severity: str,
    summary: str,
) -> dict:
    """Mock: open a fraud investigation ticket."""
    time.sleep(0.2)
    _ticket_counter[0] += 1
    ticket_id = f"FRD-{datetime.now().year}-{_ticket_counter[0]:05d}"
    analyst = random.choice(_ANALYSTS)
    sla_hours = 24 if severity in ("P1", "P2") else 72
    return {
        "success": True,
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "transaction_id": transaction_id,
        "severity": severity,
        "summary": summary,
        "assigned_to": analyst,
        "opened_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sla_response_hours": sla_hours,
    }
