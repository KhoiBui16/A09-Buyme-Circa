"""Bài 3. Calculate checkout v2 using the eligible subtotal for discounts."""

from src.checkout import OrderResult, run_cli, solve_order


def solve(order: object) -> OrderResult:
    """Return the v2 checkout result or INVALID_INPUT for one JSON order."""
    return solve_order(order, use_eligible=True)


if __name__ == "__main__":
    raise SystemExit(run_cli(solve, "v2"))
