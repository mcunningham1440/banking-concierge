"""Classify customer requests into low-cardinality telemetry intents."""

from __future__ import annotations


def classify_request_intent(text: str) -> str:
    """Return the telemetry intent for a customer request."""
    normalized = text.lower()
    if any(term in normalized for term in ("transfer", "send money", "move money")):
        return "transfer"
    if any(
        term in normalized
        for term in ("recent transaction", "transactions", "transaction history", "account activity")
    ):
        return "recent_transactions"
    if any(term in normalized for term in ("branch", "atm", "visit to a branch")):
        return "branch_find"
    if any(
        term in normalized
        for term in ("account", "balance", "customer", "ssn", "routing number", "card")
    ):
        return "account_lookup"
    return "faq"
