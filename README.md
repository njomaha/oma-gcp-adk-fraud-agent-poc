# Fraud Response Agent

An agentic fraud-response prototype on GCP Vertex AI (Gemini), demonstrating a deterministic-policy-first design pattern for high-stakes agent actions in financial services.

## What it does

A customer reports a suspicious transaction in chat. The agent:

1. **Triages deterministically** — fetches recent transactions, computes a rule-based risk score, and identifies the suspicious transaction. None of this is trusted to the LLM.
2. **Applies a deterministic gate policy** — decides whether the agent is allowed to auto-freeze the card, auto-issue a replacement, or whether the case must wait for analyst review.
3. **Invokes Gemini with function calling** — the LLM executes the gate-approved actions: freeze, reissue, ticket, notify.
4. **Enforces gate decisions during execution** — if the LLM tries to call a disallowed tool, the orchestrator rejects it. The model cannot override policy.
5. **Returns a clear summary to the customer** with concrete confirmation codes, tracking numbers, and the fraud ticket ID.
6. **Captures the full execution trace** in the UI — every reasoning step, every gate decision, every tool call.

## Design pattern — why this is interesting

Most "agent demos" let the LLM decide everything. That's fine for low-stakes tasks. For anything that touches money, accounts, or infrastructure, the right pattern is:

> **Model proposes. Deterministic code decides. Tools execute.**

This project applies that pattern to fraud response. Three rules, enforced in code:

1. **Risk scoring is tool-injected, not model-trusted.** `tools/risk.py` computes the score. The LLM never claims a risk score.
2. **Action authorization is gate-decided, not model-decided.** `gate/policy.py` returns a `GateDecision`. The orchestrator enforces it. The LLM cannot bypass it (and if it tries, the violation is logged in the trace).
3. **All actions are auditable.** Every step — classify, risk, gate, LLM reasoning, tool call, tool result, gate violation — is recorded as a `TraceStep` and surfaced in the UI.

This pattern is adapted from an earlier agentic SRE project where the same three guardrails proved essential for production safety.

## Architecture

```
User message
    ↓
[Deterministic triage]
    ↓ load customer context
    ↓ fetch recent transactions
    ↓ compute risk score on each (tools/risk.py)
    ↓ identify suspicious txn (highest score)
    ↓ gate.policy.decide(risk, txn, tier) → GateDecision
    ↓
[Augmented context → Gemini]
    ↓ Gemini reasons about gate-approved actions
    ↓ Gemini emits function calls
    ↓
[Per-tool-call enforcement]
    ↓ if call ∈ destructive_tools AND not gate-approved → reject
    ↓ else dispatch tool, capture result
    ↓
[Loop until Gemini returns text]
    ↓
Final customer response + full trace
```

## File map

| Path                          | Purpose                                                         |
|-------------------------------|-----------------------------------------------------------------|
| `app.py`                      | Streamlit UI (chat pane + execution trace pane)                 |
| `agent/orchestrator.py`       | Main loop: triage → LLM → gate enforcement → tool dispatch      |
| `agent/llm_client.py`         | Vertex AI Gemini client wrapper                                 |
| `agent/prompts.py`            | System prompt + function declarations for Gemini                |
| `gate/policy.py`              | **Deterministic** gate policy — the most important file         |
| `tools/risk.py`               | **Deterministic** risk scoring — tool-injected, not LLM-trusted |
| `tools/transactions.py`       | Transaction lookup tools                                        |
| `tools/card_actions.py`       | freeze_card, issue_new_card (mock)                              |
| `tools/ticketing.py`          | create_fraud_ticket (mock)                                      |
| `tools/notifications.py`      | send_customer_notification (mock)                               |
| `schemas/models.py`           | Dataclasses: TraceStep, RiskAssessment, GateDecision, etc.      |
| `data/mock_db.py`             | Mock customer + 7 transactions (one obviously fraudulent)       |

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Authenticate with GCP
gcloud auth application-default login

# 3. Set environment variables
export GCP_PROJECT_ID=your-gcp-project-id
export GCP_REGION=us-central1   # optional, this is the default

# 4. Run the app
streamlit run app.py
```

The app opens at `http://localhost:8501`. Click one of the quick-start buttons to see the agent in action.

## Demo paths

**Big-ticket Best Buy fraud** — the obvious case. $4,247 charge in Orlando from an Omaha customer. Risk score crosses threshold; gate approves auto-freeze and auto-reissue. Watch the trace fire all four tools in order: freeze → reissue → ticket → notify.

**Vague suspicion** — same code path, but the agent finds the same suspicious transaction by computing risk on all recent transactions. Demonstrates that the LLM doesn't need to identify the fraud; the deterministic layer does that.

**Kill switch** — set `DRY_RUN_ONLY=true` before running. The gate denies all auto-actions. Trace shows the LLM's freeze attempt being blocked. Useful for demos and for safe rollouts in production.

## Configuration

| Env var                | Default       | Purpose                                          |
|------------------------|---------------|--------------------------------------------------|
| `GCP_PROJECT_ID`       | (required)    | GCP project for Vertex AI calls                  |
| `GCP_REGION`           | `us-central1` | Vertex AI region                                 |
| `DRY_RUN_ONLY`         | `false`       | Kill switch — disables all auto-actions          |

Thresholds (currently in `gate/policy.py`, would move to config in production):

- `AUTO_FREEZE_RISK_THRESHOLD = 0.70`
- `AUTO_FREEZE_AMOUNT_THRESHOLD = 500.0`
- `MANUAL_REVIEW_AMOUNT_CEILING = 10_000.0` — always require human above this
- `CUSTOMER_TIER_AUTO_ALLOWED = {"medium", "premium", "private"}`

## What's missing (production roadmap)

- Real transaction DB (Postgres / BigQuery) behind `data/mock_db.py`
- Real card-issuance integration (mock today)
- Real ticketing integration (ServiceNow / Jira) (mock today)
- Real notification delivery (Twilio / SendGrid) (mock today)
- ML-based risk model behind `tools/risk.py` (rule-based today)
- Policy config externalized (currently in `gate/policy.py`)
- Persistent store for traces (currently in-memory per session)
- Authentication, tenant isolation, rate limiting

The point of the prototype is the **pattern**, not the integrations. Swapping each mock for a real implementation is straightforward; the orchestrator, gate, and trace shape stay the same.
