"""Bài 2. Calculate checkout v1 using the full subtotal for discounts."""

from src.checkout import OrderResult, solve_order
from src.checkout_io import run_cli
from src.config import CheckoutRules, load_config


def solve(order: object, *, rules: CheckoutRules | None = None) -> OrderResult:
    """Return the v1 checkout result or INVALID_INPUT for one JSON order."""
    return solve_order(order, use_eligible=False, rules=rules or load_config().checkout)


if __name__ == "__main__":
    raise SystemExit(run_cli(use_eligible=False))
