"""
Card action tools. Mock implementations — return realistic-looking confirmations.

Each tool returns a concrete result (confirmation codes, tracking numbers,
ETAs). This is what makes the demo feel real instead of "I have completed
the request."
"""
import time
import uuid
from datetime import datetime, timedelta


def freeze_card(card_id: str, reason: str) -> dict:
    """Mock: freeze a customer's card to prevent further charges."""
    time.sleep(0.3)  # simulate network round-trip
    return {
        "success": True,
        "card_id": card_id,
        "status": "FROZEN",
        "frozen_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S %Z").strip(),
        "reason": reason,
        "confirmation_code": f"FRZ-{uuid.uuid4().hex[:8].upper()}",
    }


def issue_new_card(card_id: str, ship_address: str, expedited: bool = True) -> dict:
    """Mock: order a replacement card."""
    time.sleep(0.4)
    eta = datetime.now() + (timedelta(days=2) if expedited else timedelta(days=7))
    last4 = str(uuid.uuid4().int)[:4]
    return {
        "success": True,
        "original_card_id": card_id,
        "new_card_last4": last4,
        "tracking_number": f"USPS-{uuid.uuid4().hex[:10].upper()}",
        "estimated_arrival": eta.strftime("%a %b %d, %Y"),
        "expedited": expedited,
        "ship_address": ship_address,
    }
