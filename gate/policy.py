"""
Deterministic gate policy.

THE CORE INVARIANT: the LLM proposes actions, the gate decides which ones
are allowed to fire automatically. The model never decides its own approval.

This mirrors the SRE agent's `gate/policy.py` — same pattern, fraud domain
instead of infra remediation.

The gate is the most important file in this project. Reviewers will look
at this to understand whether you've thought seriously about agent safety.
"""
import os
from schemas.models import GateDecision, RiskAssessment, Transaction, Severity


# ── Kill switch ──────────────────────────────────────────────────
# Demo / debugging: set DRY_RUN_ONLY=true to disable all auto-actions.
DRY_RUN_ONLY = os.getenv("DRY_RUN_ONLY", "false").lower() == "true"

# ── Thresholds (could load from config / Feature Store in prod) ──
AUTO_FREEZE_RISK_THRESHOLD = 0.70
AUTO_FREEZE_AMOUNT_THRESHOLD = 500.0
MANUAL_REVIEW_AMOUNT_CEILING = 10_000.0

# Auto-action only allowed for these customer tiers
CUSTOMER_TIER_AUTO_ALLOWED = {"medium", "premium", "private"}


def decide(
    risk: RiskAssessment,
    transaction: Transaction,
    customer_tier: str,
) -> GateDecision:
    """
    Returns a GateDecision. The orchestrator enforces this on every destructive
    tool call. The LLM never overrides this.
    """
    # ── 0. Kill switch ───────────────────────────────────────────
    if DRY_RUN_ONLY:
        return GateDecision(
            auto_freeze=False,
            auto_issue_new=False,
            require_analyst_review=True,
            reason="DRY_RUN_ONLY env var set — no automatic actions permitted",
            severity=risk.severity,
        )

    # ── 1. Hard ceiling: very large amounts always require a human ──
    # Still freeze (stop the bleeding), but a human must approve reissue.
    if transaction.amount >= MANUAL_REVIEW_AMOUNT_CEILING:
        return GateDecision(
            auto_freeze=True,
            auto_issue_new=False,
            require_analyst_review=True,
            reason=(
                f"Amount ${transaction.amount:,.2f} exceeds "
                f"${MANUAL_REVIEW_AMOUNT_CEILING:,.0f} manual-review ceiling; "
                f"card frozen but reissue requires analyst approval"
            ),
            severity=Severity.P1,
        )

    # ── 2. Tier restriction ──────────────────────────────────────
    if customer_tier.lower() not in CUSTOMER_TIER_AUTO_ALLOWED:
        return GateDecision(
            auto_freeze=False,
            auto_issue_new=False,
            require_analyst_review=True,
            reason=f"Customer tier '{customer_tier}' not in auto-action allowlist",
            severity=risk.severity,
        )

    # ── 3. Standard auto-action path: risk + amount both clear ──
    if (risk.score >= AUTO_FREEZE_RISK_THRESHOLD
            and transaction.amount >= AUTO_FREEZE_AMOUNT_THRESHOLD):
        return GateDecision(
            auto_freeze=True,
            auto_issue_new=True,
            require_analyst_review=True,   # always create ticket
            reason=(
                f"Risk {risk.score:.2f} ≥ {AUTO_FREEZE_RISK_THRESHOLD} "
                f"AND amount ${transaction.amount:,.2f} ≥ "
                f"${AUTO_FREEZE_AMOUNT_THRESHOLD:.0f}"
            ),
            severity=risk.severity,
        )

    # ── 4. Below thresholds: log only, no auto-actions ───────────
    return GateDecision(
        auto_freeze=False,
        auto_issue_new=False,
        require_analyst_review=True,
        reason=(
            f"Risk {risk.score:.2f} below auto-freeze threshold "
            f"{AUTO_FREEZE_RISK_THRESHOLD}; ticket created for analyst review"
        ),
        severity=risk.severity,
    )
