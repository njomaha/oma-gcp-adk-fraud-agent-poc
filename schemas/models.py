"""
Shared dataclasses. Single source of truth for types across the agent.

Pattern borrowed from the SRE agent project: schemas live in one place
so the orchestrator, gates, tools, and UI all speak the same vocabulary.
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class StepType(str, Enum):
    """Every entry in the execution trace is one of these."""
    USER_INPUT = "USER_INPUT"
    CLASSIFY = "CLASSIFY"
    RISK_ASSESSMENT = "RISK_ASSESSMENT"   # tool-injected truth
    GATE_DECISION = "GATE_DECISION"        # deterministic policy
    LLM_REASONING = "LLM_REASONING"
    TOOL_CALL = "TOOL_CALL"
    TOOL_RESULT = "TOOL_RESULT"
    GATE_VIOLATION = "GATE_VIOLATION"
    FINAL_RESPONSE = "FINAL_RESPONSE"
    ERROR = "ERROR"


class Severity(str, Enum):
    """Mirrors the SRE agent priority taxonomy."""
    P1 = "P1"   # high value, high confidence fraud → auto-execute
    P2 = "P2"   # high value, likely fraud → execute with audit
    P3 = "P3"   # medium value, suspicious → analyst review only
    P4 = "P4"   # low value, low confidence → log only


@dataclass
class TraceStep:
    """One entry in the execution audit trail. Drives the UI trace pane."""
    step_type: StepType
    timestamp: datetime
    title: str
    detail: dict
    duration_ms: float = 0.0


@dataclass
class Transaction:
    id: str
    amount: float
    merchant: str
    merchant_category: str
    location: str
    timestamp: datetime
    card_id: str


@dataclass
class RiskAssessment:
    """
    Output of tools/risk.py. TOOL-INJECTED — never trusted from the LLM.
    Mirrors the SRE agent's blast_radius pattern.
    """
    score: float        # 0.0 - 1.0
    factors: list[str]
    severity: Severity


@dataclass
class GateDecision:
    """
    Output of gate/policy.py. DETERMINISTIC — never LLM-decided.
    The orchestrator enforces this against every destructive tool call.
    """
    auto_freeze: bool
    auto_issue_new: bool
    require_analyst_review: bool
    reason: str
    severity: Severity
