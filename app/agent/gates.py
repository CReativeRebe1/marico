"""The safety gates. Read-back, stock and credit gates live in domain/order.py."""
ORDER_TOOLS = {"update_cart", "get_recommendations", "read_back_order", "confirm_order"}
NO_ORDER_AFTER = {"DECLINED", "DNC", "WRONG_PARTY", "ALREADY_ORDERED_OFFLINE"}


def check(session, tool: str) -> str | None:
    if tool not in ORDER_TOOLS:
        return None
    if session.outcome in NO_ORDER_AFTER:
        return f"terminal_{session.outcome.lower()}"
    if not session.verified:
        return "identity_not_verified"
    return None
