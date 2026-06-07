"""
Standalone smoke test. Run before configuring GCP credentials to verify
the deterministic triage + gate logic works on your machine.

    python smoke_test.py

Does NOT call Gemini, does NOT need GCP_PROJECT_ID.
"""
from dotenv import load_dotenv
load_dotenv()  # picks up DRY_RUN_ONLY if set

from data.mock_db import get_customer, get_recent_transactions_for_customer
from tools.risk import compute_risk_score
from gate.policy import decide as gate_decide


def main():
    print("=" * 70)
    print(" FRAUD AGENT — DETERMINISTIC PATH SMOKE TEST")
    print("=" * 70)

    customer = get_customer()
    print(f"\nCustomer: {customer['name']} (tier: {customer['tier']}, "
          f"home: {customer['home_location']})")

    txns = get_recent_transactions_for_customer(customer['id'])
    print(f"Loaded {len(txns)} recent transactions.\n")

    print("Risk scoring all transactions:")
    print("-" * 70)
    scored = []
    for t in txns:
        risk = compute_risk_score(
            transaction=t,
            customer_home_location=customer['home_location'],
            customer_typical_amount=customer['typical_amount'],
        )
        scored.append((t, risk))
        marker = "  ⚠️" if risk.score >= 0.7 else "    "
        print(f"{marker} {t.id} | ${t.amount:>9,.2f} | {t.merchant:<14} "
              f"| {t.location:<14} | risk={risk.score:.2f} ({risk.severity.value})")

    top_txn, top_risk = max(scored, key=lambda p: p[1].score)
    print("-" * 70)
    print(f"\n🎯 Suspicious transaction identified: {top_txn.id}")
    print(f"   Risk score: {top_risk.score:.2f} ({top_risk.severity.value})")
    print(f"   Risk factors:")
    for f in top_risk.factors:
        print(f"     • {f}")

    gate = gate_decide(top_risk, top_txn, customer['tier'])
    print(f"\n🛂 Gate decision:")
    print(f"   auto_freeze:            {gate.auto_freeze}")
    print(f"   auto_issue_new:         {gate.auto_issue_new}")
    print(f"   require_analyst_review: {gate.require_analyst_review}")
    print(f"   severity:               {gate.severity.value}")
    print(f"   reason:                 {gate.reason}")

    print("\n" + "=" * 70)
    print(" ✅ Deterministic path works. Ready to wire up Gemini.")
    print("=" * 70)
    print("""
Next steps:
  1. pip install -r requirements.txt
  2. gcloud auth application-default login
  3. export GCP_PROJECT_ID=your-project-id
  4. streamlit run app.py
""")


if __name__ == "__main__":
    main()
