"""Customer notification tool. Mock SMS / email."""
import time
import uuid
from datetime import datetime


def send_customer_notification(
    customer_id: str,
    channel: str,
    subject: str,
    body: str,
) -> dict:
    """Mock: send SMS or email confirmation to customer."""
    time.sleep(0.15)
    delivered_to = "(***) ***-0123" if channel == "sms" else "s****chen@****.com"
    return {
        "success": True,
        "customer_id": customer_id,
        "channel": channel,
        "delivered_to": delivered_to,
        "subject": subject,
        "message_id": f"MSG-{uuid.uuid4().hex[:10].upper()}",
        "sent_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
