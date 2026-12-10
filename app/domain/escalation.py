"""When a human takes over."""
RULES = {
    "human_requested": ("The retailer asks for a person", "normal"),
    "complaint": ("A complaint about an order, delivery or product", "high"),
    "discount_or_scheme": ("A discount, scheme or credit request", "normal"),
    "credit_hold": ("The retailer is on credit hold", "high"),
    "asr_failure": ("Speech was not understood twice", "normal"),
    "anger": ("The retailer is angry", "high"),
    "wrong_party": ("Wrong party or identity cannot be verified", "normal"),
    "large_order": ("Order above 3x the typical value (flagged, not blocked)", "low"),
    "out_of_scope": ("A question the agent cannot answer", "low"),
}


def priority(reason: str) -> str:
    return RULES.get(reason, ("", "normal"))[1]


def large_order(total: float, typical: float) -> bool:
    return typical > 0 and total > 3 * typical
