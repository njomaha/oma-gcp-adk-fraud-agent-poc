"""
Streamlit UI for the fraud-response agent.

Two-pane layout:
  Left  — customer chat
  Right — live agent execution trace (this is the star of the demo)
"""
from dotenv import load_dotenv
import os
load_dotenv(override=True)  # .env beats stale shell env vars


import streamlit as st

from agent.orchestrator import run_fraud_flow
from data.mock_db import get_customer
from schemas.models import StepType


# ─────────────────────────────────────────────────────────────────
# Page config & styling
# ─────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Fraud Response Agent · GCP Vertex AI",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    .block-container { padding-top: 2rem; padding-bottom: 2rem; }
    .trace-pane { font-family: 'SF Mono', 'Monaco', 'Menlo', monospace; font-size: 0.85rem; }
    .step-badge {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 4px;
        font-weight: 600;
        font-size: 0.75rem;
        letter-spacing: 0.5px;
    }
</style>
""", unsafe_allow_html=True)


STEP_ICONS = {
    StepType.USER_INPUT: "👤",
    StepType.CLASSIFY: "🔍",
    StepType.RISK_ASSESSMENT: "📊",
    StepType.GATE_DECISION: "🛂",
    StepType.LLM_REASONING: "🧠",
    StepType.TOOL_CALL: "🔧",
    StepType.TOOL_RESULT: "✅",
    StepType.GATE_VIOLATION: "🚫",
    StepType.FINAL_RESPONSE: "📤",
    StepType.ERROR: "❌",
}

STEP_COLORS = {
    StepType.USER_INPUT: "#6c757d",
    StepType.CLASSIFY: "#0d6efd",
    StepType.RISK_ASSESSMENT: "#fd7e14",
    StepType.GATE_DECISION: "#dc3545",
    StepType.LLM_REASONING: "#6610f2",
    StepType.TOOL_CALL: "#198754",
    StepType.TOOL_RESULT: "#20c997",
    StepType.GATE_VIOLATION: "#dc3545",
    StepType.FINAL_RESPONSE: "#6f42c1",
    StepType.ERROR: "#dc3545",
}

# Steps that should auto-expand because they're the key talking points
AUTO_EXPAND = {
    StepType.RISK_ASSESSMENT,
    StepType.GATE_DECISION,
    StepType.GATE_VIOLATION,
    StepType.ERROR,
}


# ─────────────────────────────────────────────────────────────────
# Header
# ─────────────────────────────────────────────────────────────────
st.title("🛡️ Fraud Response Agent")
st.caption(
    "Vertex AI Gemini · Deterministic policy gates · Full execution trace · "
    "Pattern adapted from agentic SRE design"
)

# ─────────────────────────────────────────────────────────────────
# Layout
# ─────────────────────────────────────────────────────────────────
chat_col, trace_col = st.columns([3, 2], gap="large")


# ─── Initialize session state ────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "traces" not in st.session_state:
    st.session_state.traces = []
if "pending_input" not in st.session_state:
    st.session_state.pending_input = None


# ─────────────────────────────────────────────────────────────────
# LEFT PANE — Customer chat
# ─────────────────────────────────────────────────────────────────
with chat_col:
    st.subheader("Customer Chat")

    customer = get_customer()
    with st.expander("📇 Customer profile", expanded=False):
        st.markdown(f"""
        - **Name:** {customer['name']}
        - **Customer ID:** `{customer['id']}`
        - **Tier:** {customer['tier']}
        - **Home location:** {customer['home_location']}
        - **Typical transaction:** ${customer['typical_amount']:.2f}
        - **Cards on file:** {', '.join(customer['cards'])}
        """)

    # Display chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Quick-start buttons (only show if no messages yet)
    if not st.session_state.messages:
        st.markdown("**Try one of these:**")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("🚨 Big-ticket Best Buy fraud", use_container_width=True):
                st.session_state.pending_input = (
                    "I just got an alert about a $4,247 charge from Best Buy in Orlando. "
                    "I'm in Omaha and I didn't make that purchase."
                )
                st.rerun()
        with c2:
            if st.button("❓ Vague suspicion", use_container_width=True):
                st.session_state.pending_input = (
                    "I think there might be something weird on my card recently. "
                    "Can you check?"
                )
                st.rerun()

    # Chat input
    user_input = st.chat_input("Describe the suspicious activity...")
    if user_input:
        st.session_state.pending_input = user_input
        st.rerun()

    # Process pending input
    if st.session_state.pending_input:
        msg = st.session_state.pending_input
        st.session_state.pending_input = None
        st.session_state.messages.append({"role": "user", "content": msg})

        with st.chat_message("user"):
            st.markdown(msg)

        with st.chat_message("assistant"):
            with st.spinner("Running fraud-response agent..."):
                response, trace = run_fraud_flow(msg)
            st.markdown(response)

        st.session_state.messages.append({"role": "assistant", "content": response})
        st.session_state.traces.append(trace)
        st.rerun()

    # Reset button
    if st.session_state.messages:
        if st.button("🔄 Reset conversation"):
            st.session_state.messages = []
            st.session_state.traces = []
            st.rerun()


# ─────────────────────────────────────────────────────────────────
# RIGHT PANE — Execution trace
# ─────────────────────────────────────────────────────────────────
with trace_col:
    st.subheader("Agent Execution Trace")
    st.caption("Auditable step-by-step record of the agent's reasoning and actions")

    if not st.session_state.traces:
        st.info(
            "Send a message to see the agent's full execution trace, including:\n\n"
            "- 📊 Deterministic risk scoring (tool-injected, not LLM-claimed)\n"
            "- 🛂 Gate policy decision (deterministic, not LLM-decided)\n"
            "- 🧠 Gemini reasoning + function calls\n"
            "- 🔧 Tool dispatch and results\n"
            "- 🚫 Gate violations if the LLM tries to bypass policy"
        )
    else:
        trace = st.session_state.traces[-1]
        st.caption(f"Showing trace for most recent message · {len(trace)} steps")

        for i, step in enumerate(trace, start=1):
            icon = STEP_ICONS.get(step.step_type, "•")
            color = STEP_COLORS.get(step.step_type, "#6c757d")
            duration_str = f" · {step.duration_ms:.0f}ms" if step.duration_ms > 0 else ""

            header = f"{icon} **{i}.** `{step.step_type.value}` — {step.title}{duration_str}"
            expanded = step.step_type in AUTO_EXPAND

            with st.expander(header, expanded=expanded):
                st.json(step.detail)
