"""
Deterministic risk scoring.

DESIGN NOTE: This is the equivalent of the SRE agent's `blast_radius` tool —
the risk score is computed in code, not claimed by the LLM. The orchestrator
injects this result into the trace and feeds it to the gate. The LLM never
sees a chance to inflate or downplay it.

Production replacement: this rule-based scorer becomes an ML model
(XGBoost / Vertex AI custom model) trained on labeled fraud history.
The contract — Transaction in, RiskAssessment out — stays identical.
"""
from schemas.models import Transaction, RiskAssessment, Severity


_HIGH_RISK_CATEGORIES = {"electronics", "jewelry", "money_transfer", "crypto", "gaming"}


def compute_risk_score(
    transaction: Transaction,
    customer_home_location: str,
    customer_typical_amount: float,
) -> RiskAssessment:
    """
    Returns a deterministic risk assessment for the given transaction.

    Factors weighted:
      - Geographic mismatch (transaction not near customer home)
      - Amount anomaly vs customer's typical spend
      - High-risk merchant category
      - Absolute large-dollar threshold
    """
    factors: list[str] = []
    score = 0.0

    # ── Geographic mismatch ──────────────────────────────────────
    if (transaction.location.lower() != "online"
            and customer_home_location.lower() not in transaction.location.lower()):
        score += 0.35
        factors.append(
            f"Geographic mismatch: customer based in {customer_home_location}, "
            f"transaction in {transaction.location}"
        )

    # ── Amount anomaly ───────────────────────────────────────────
    if customer_typical_amount > 0:
        ratio = transaction.amount / customer_typical_amount
        if ratio >= 5:
            score += 0.30
            factors.append(
                f"Amount ${transaction.amount:,.2f} is {ratio:.1f}x customer's typical "
                f"(${customer_typical_amount:,.2f})"
            )
        elif ratio >= 3:
            score += 0.15
            factors.append(
                f"Amount ${transaction.amount:,.2f} is {ratio:.1f}x customer's typical"
            )

    # ── High-risk merchant category ──────────────────────────────
    if transaction.merchant_category.lower() in _HIGH_RISK_CATEGORIES:
        score += 0.20
        factors.append(f"High-risk merchant category: {transaction.merchant_category}")

    # ── Large-dollar floor ───────────────────────────────────────
    if transaction.amount >= 3000:
        score += 0.10
        factors.append(f"High absolute value: ${transaction.amount:,.2f}")

    score = min(score, 1.0)

    # ── Score → severity ─────────────────────────────────────────
    if score >= 0.8:
        severity = Severity.P1
    elif score >= 0.6:
        severity = Severity.P2
    elif score >= 0.4:
        severity = Severity.P3
    else:
        severity = Severity.P4

    return RiskAssessment(score=score, factors=factors, severity=severity)
