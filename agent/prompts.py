"""
System prompt and function declarations for Gemini.

The prompt is intentionally explicit about the gate boundary: the LLM is
told upfront that approval is not its decision. This reduces the chance
of the model arguing with the gate result.
"""
SYSTEM_PROMPT = """You are a fraud-response agent for a digital bank. A customer has just reported a suspicious transaction.

CRITICAL RULES (you cannot override these):
1. You do NOT decide whether destructive actions (freeze_card, issue_new_card) are allowed. A deterministic policy gate has already evaluated the situation and the result is provided to you in the context block. You MUST respect gate.auto_freeze and gate.auto_issue_new — if either is False, do NOT call the corresponding tool. If you call a disallowed tool, the orchestrator will reject it.
2. ALWAYS call create_fraud_ticket — regardless of gate decision, every fraud report becomes a ticket.
3. ALWAYS call send_customer_notification at the end to confirm what happened.
4. Be warm but factual. The customer is stressed. Do NOT speculate about who committed the fraud.

WORKFLOW:
- The context block already identifies the suspicious transaction, its risk score, and the gate's decisions. You don't need to investigate further.
- Execute the actions the gate approved, in this order: freeze_card → issue_new_card → create_fraud_ticket → send_customer_notification.
- Then write a clear final message to the customer with:
    * What was confirmed
    * Each action taken (cite specific confirmation codes, ticket IDs, ETAs from the tool results)
    * The fraud ticket ID for reference
    * What happens next

If the gate denied auto-freeze, explain to the customer that an analyst will review their case within the SLA and provide the ticket ID."""


def get_function_declarations() -> list[dict]:
    """Function declarations passed to Gemini for tool calling."""
    return [
        {
            "name": "freeze_card",
            "description": "Freeze a customer's card to prevent any further charges. Only call if gate.auto_freeze is True.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "card_id": {"type": "STRING", "description": "The card ID to freeze"},
                    "reason": {"type": "STRING", "description": "Short reason that will be logged"},
                },
                "required": ["card_id", "reason"],
            },
        },
        {
            "name": "issue_new_card",
            "description": "Order a replacement card for the customer. Only call if gate.auto_issue_new is True. Only call after freeze_card succeeds.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "card_id": {"type": "STRING", "description": "The original (frozen) card ID being replaced"},
                    "ship_address": {"type": "STRING", "description": "Address to ship the new card to"},
                    "expedited": {"type": "BOOLEAN", "description": "Whether to expedite shipping (2-day vs 7-day)"},
                },
                "required": ["card_id", "ship_address"],
            },
        },
        {
            "name": "create_fraud_ticket",
            "description": "Open a fraud investigation ticket for the analyst team. ALWAYS call this for every fraud report.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "customer_id": {"type": "STRING"},
                    "transaction_id": {"type": "STRING"},
                    "severity": {"type": "STRING", "description": "P1, P2, P3, or P4 — use the value from the context block"},
                    "summary": {"type": "STRING", "description": "One-sentence summary of the incident"},
                },
                "required": ["customer_id", "transaction_id", "severity", "summary"],
            },
        },
        {
            "name": "send_customer_notification",
            "description": "Send SMS or email confirmation to the customer summarizing actions taken.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "customer_id": {"type": "STRING"},
                    "channel": {"type": "STRING", "description": "'sms' or 'email'"},
                    "subject": {"type": "STRING"},
                    "body": {"type": "STRING"},
                },
                "required": ["customer_id", "channel", "subject", "body"],
            },
        },
    ]
