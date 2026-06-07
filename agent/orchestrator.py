"""
Fraud-response orchestrator.

Architecture mirrors the SRE agent (sre_agent at C:\\Users\\nj_ra\\startup\\sre_agent):

    User message
       ↓ load customer context (deterministic)
       ↓ fetch recent transactions (deterministic)
       ↓ compute risk score on each, find highest (TOOL-INJECTED — not LLM-trusted)
       ↓ gate.policy.decide(risk, txn, tier) → GateDecision (DETERMINISTIC)
       ↓ build augmented context, call Gemini with function declarations
       ↓ for each function call: enforce gate, dispatch tool, capture result
       ↓ loop until Gemini returns final text response
    Final response + full audit trace

The two guardrails carried over from the SRE agent:
  1. Risk score is computed by tools/risk.py — never trusted from the LLM
  2. Action authorization is computed by gate/policy.py — never decided by the LLM
"""
import time
from datetime import datetime
import os  # add this if not already imported at top

from google.genai import types

from schemas.models import StepType, TraceStep, GateDecision, RiskAssessment
from agent.llm_client import get_client, call_gemini
from agent.prompts import SYSTEM_PROMPT, get_function_declarations
from gate.policy import decide as gate_decide
from tools.risk import compute_risk_score
from tools import transactions as txn_tools
from tools import card_actions, ticketing, notifications
from data.mock_db import get_customer, get_recent_transactions_for_customer

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-001")
MAX_ITERATIONS = 8

# Tools that need gate approval before executing.
DESTRUCTIVE_TOOLS = {"freeze_card", "issue_new_card"}

# Dispatch table: Gemini function name → actual callable.
TOOL_DISPATCH = {
    "freeze_card": card_actions.freeze_card,
    "issue_new_card": card_actions.issue_new_card,
    "create_fraud_ticket": ticketing.create_fraud_ticket,
    "send_customer_notification": notifications.send_customer_notification,
}


# ─────────────────────────────────────────────────────────────────
# Trace helpers
# ─────────────────────────────────────────────────────────────────
def _append(trace: list, step_type: StepType, title: str, detail: dict, duration_ms: float = 0.0):
    trace.append(TraceStep(
        step_type=step_type,
        timestamp=datetime.now(),
        title=title,
        detail=detail,
        duration_ms=duration_ms,
    ))


# ─────────────────────────────────────────────────────────────────
# Deterministic pre-LLM phase: identify suspicious txn, score, gate
# ─────────────────────────────────────────────────────────────────
def _triage(customer: dict, trace: list) -> tuple:
    """
    Deterministic triage that runs BEFORE the LLM is invoked.

    Returns (suspicious_transaction, risk_assessment, gate_decision).
    """
    # Fetch recent transactions
    t0 = time.time()
    txns_resp = txn_tools.get_recent_transactions(customer["id"], limit=10)
    _append(trace, StepType.TOOL_CALL,
            "Pre-LLM: get_recent_transactions",
            {"customer_id": customer["id"], "limit": 10},
            duration_ms=(time.time() - t0) * 1000)
    _append(trace, StepType.TOOL_RESULT,
            f"Retrieved {txns_resp['count']} transactions",
            {"count": txns_resp["count"]})

    # Score each transaction; pick the highest risk
    txn_objects = get_recent_transactions_for_customer(customer["id"], limit=10)
    scored = [
        (txn, compute_risk_score(
            transaction=txn,
            customer_home_location=customer["home_location"],
            customer_typical_amount=customer["typical_amount"],
        ))
        for txn in txn_objects
    ]
    suspicious_txn, top_risk = max(scored, key=lambda pair: pair[1].score)

    _append(trace, StepType.RISK_ASSESSMENT,
            f"Suspicious transaction identified: {suspicious_txn.id}",
            {
                "transaction_id": suspicious_txn.id,
                "merchant": suspicious_txn.merchant,
                "amount": suspicious_txn.amount,
                "location": suspicious_txn.location,
                "risk_score": round(top_risk.score, 2),
                "severity": top_risk.severity.value,
                "factors": top_risk.factors,
                "design_note": "TOOL-INJECTED — computed deterministically, not claimed by the LLM",
            })

    # Gate decision
    gate = gate_decide(risk=top_risk, transaction=suspicious_txn, customer_tier=customer["tier"])
    _append(trace, StepType.GATE_DECISION,
            f"Gate decision: severity {gate.severity.value}",
            {
                "auto_freeze": gate.auto_freeze,
                "auto_issue_new": gate.auto_issue_new,
                "require_analyst_review": gate.require_analyst_review,
                "reason": gate.reason,
                "design_note": "DETERMINISTIC policy — LLM cannot override",
            })

    return suspicious_txn, top_risk, gate


# ─────────────────────────────────────────────────────────────────
# Gate enforcement during the LLM loop
# ─────────────────────────────────────────────────────────────────
def _gate_blocks(fc_name: str, gate: GateDecision) -> str | None:
    """Returns a denial reason if the tool is blocked, else None."""
    if fc_name == "freeze_card" and not gate.auto_freeze:
        return f"Gate denied freeze_card: {gate.reason}"
    if fc_name == "issue_new_card" and not gate.auto_issue_new:
        return f"Gate denied issue_new_card: {gate.reason}"
    return None


# ─────────────────────────────────────────────────────────────────
# Main entry point
# ─────────────────────────────────────────────────────────────────
def run_fraud_flow(user_message: str, customer_id: str = "CUST-7842") -> tuple:
    """
    Run the full fraud-response flow. Returns (final_response_text, trace_list).
    """
    trace: list[TraceStep] = []

    _append(trace, StepType.USER_INPUT,
            "Customer message received",
            {"text": user_message})

    customer = get_customer(customer_id)
    _append(trace, StepType.CLASSIFY,
            "Customer context loaded",
            {
                "customer_id": customer["id"],
                "name": customer["name"],
                "tier": customer["tier"],
                "home_location": customer["home_location"],
                "typical_txn_amount": customer["typical_amount"],
            })

    # ── Deterministic triage ──────────────────────────────────────
    suspicious_txn, risk, gate = _triage(customer, trace)

    # ── Init Gemini client ────────────────────────────────────────
    try:
        client = get_client()
    except RuntimeError as e:
        _append(trace, StepType.ERROR, "LLM client init failed", {"error": str(e)})
        return f"Configuration error: {e}", trace

    # ── Build augmented user message with full context ────────────
    context_block = f"""[CONTEXT FROM DETERMINISTIC TRIAGE LAYER]

Customer:
  id: {customer['id']}
  name: {customer['name']}
  tier: {customer['tier']}
  home: {customer['home_location']}
  ship_address: {customer['address']}

Suspicious transaction:
  id: {suspicious_txn.id}
  merchant: {suspicious_txn.merchant}
  amount: ${suspicious_txn.amount:,.2f}
  location: {suspicious_txn.location}
  card_id: {suspicious_txn.card_id}

Risk assessment:
  score: {risk.score:.2f}
  severity: {risk.severity.value}
  factors: {'; '.join(risk.factors)}

Gate decision (BINDING — you cannot override):
  auto_freeze: {gate.auto_freeze}
  auto_issue_new: {gate.auto_issue_new}
  require_analyst_review: {gate.require_analyst_review}
  reason: {gate.reason}

Customer's original message: {user_message}

Execute the gate-approved actions, then send a clear summary to the customer."""

    conversation = [
        types.Content(role="user", parts=[types.Part.from_text(text=context_block)])
    ]
    function_decls = get_function_declarations()

    # ── LLM loop ──────────────────────────────────────────────────
    for iteration in range(MAX_ITERATIONS):
        t0 = time.time()
        try:
            response = call_gemini(client, MODEL, SYSTEM_PROMPT, conversation, function_decls)
        except Exception as e:
            _append(trace, StepType.ERROR,
                    f"Gemini call failed at iteration {iteration + 1}",
                    {"error": str(e), "error_type": type(e).__name__})
            return (
                "I'm unable to complete the request right now. A fraud ticket should be opened manually. "
                f"Internal error: {e}",
                trace,
            )

        duration = (time.time() - t0) * 1000

        # Parse Gemini's response
        function_calls = []
        text_parts = []
        if response.candidates and response.candidates[0].content:
            for part in response.candidates[0].content.parts:
                if getattr(part, "function_call", None) and part.function_call.name:
                    function_calls.append(part.function_call)
                elif getattr(part, "text", None):
                    text_parts.append(part.text)

        _append(trace, StepType.LLM_REASONING,
                f"Gemini iteration {iteration + 1}",
                {
                    "model": MODEL,
                    "function_calls": [fc.name for fc in function_calls],
                    "text_preview": (
                        (text_parts[0][:200] + "...") if text_parts and len(text_parts[0]) > 200
                        else (text_parts[0] if text_parts else "")
                    ),
                },
                duration_ms=duration)

        # If no more function calls, we have the final response
        if not function_calls:
            final_text = "\n".join(text_parts) if text_parts else "Request processed."
            _append(trace, StepType.FINAL_RESPONSE,
                    "Final response composed",
                    {"text": final_text})
            return final_text, trace

        # Append Gemini's function-call message to conversation
        model_parts = [
            types.Part.from_function_call(name=fc.name, args=dict(fc.args))
            for fc in function_calls
        ]
        conversation.append(types.Content(role="model", parts=model_parts))

        # Execute each function call (with gate enforcement)
        response_parts = []
        for fc in function_calls:
            args = dict(fc.args)

            # ── Gate enforcement ────────────────────────────────
            denial = _gate_blocks(fc.name, gate)
            if denial:
                _append(trace, StepType.GATE_VIOLATION,
                        f"BLOCKED: {fc.name}",
                        {
                            "tool": fc.name,
                            "args": args,
                            "denial_reason": denial,
                            "design_note": "Orchestrator-level enforcement; LLM cannot bypass",
                        })
                result = {"success": False, "blocked_by_gate": True, "error": denial}
                response_parts.append(
                    types.Part.from_function_response(name=fc.name, response=result)
                )
                continue

            # ── Tool dispatch ───────────────────────────────────
            _append(trace, StepType.TOOL_CALL,
                    f"Calling tool: {fc.name}",
                    {"args": args})

            t_tool = time.time()
            try:
                tool_fn = TOOL_DISPATCH[fc.name]
                # Fill in defaults the LLM might have omitted
                if fc.name == "issue_new_card" and "ship_address" not in args:
                    args["ship_address"] = customer["address"]
                result = tool_fn(**args)
            except KeyError:
                result = {"success": False, "error": f"Unknown tool: {fc.name}"}
            except TypeError as e:
                result = {"success": False, "error": f"Invalid args for {fc.name}: {e}"}
            except Exception as e:
                result = {"success": False, "error": str(e)}

            tool_duration = (time.time() - t_tool) * 1000
            _append(trace, StepType.TOOL_RESULT,
                    f"Result: {fc.name}",
                    {"result": result},
                    duration_ms=tool_duration)

            response_parts.append(
                types.Part.from_function_response(name=fc.name, response=result)
            )

        conversation.append(types.Content(role="user", parts=response_parts))

    # Hit max iterations
    _append(trace, StepType.ERROR,
            f"Hit MAX_ITERATIONS limit ({MAX_ITERATIONS})",
            {"design_note": "Safety: prevents runaway tool-calling loops"})
    return (
        "I wasn't able to complete the full flow in the time available. "
        "Please check your account for any actions taken and contact support if needed.",
        trace,
    )
