"""Display the exercise rule and the exact values compared by a test."""

from collections.abc import Callable

import pytest


@pytest.fixture
def check_case() -> Callable[[str, object, object, object], None]:
    """Print one comparison before asserting so a mismatch remains visible."""
    def compare(rule: str, given: object, expected: object, actual: object) -> None:
        print(f"\n  {rule}")
        print(f"    Đầu vào   {given!r}")
        print(f"    Mong đợi  {expected!r}")
        print(f"    Thực tế   {actual!r}")
        assert actual == expected

    return compare
