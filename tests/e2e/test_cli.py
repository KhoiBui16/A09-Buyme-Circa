"""Exercise public Python commands and independently reconcile the order CSV."""

import csv
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def run_cli(module: str, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    """Invoke the documented module entry point with UTF-8 text I/O."""
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", module, *args],
        input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=30,
    )


@pytest.mark.parametrize(("module", "version"), [("src.starter", "v1"), ("src.checkout_v2", "v2")])
@pytest.mark.parametrize("use_stdin", [False, True], ids=["file", "stdin"])
def test_checkout_samples(module: str, version: str, use_stdin: bool) -> None:
    sample = ROOT / "data" / f"sample_{version}.json"
    result = run_cli(module, stdin=sample.read_text(encoding="utf-8")) if use_stdin else run_cli(module, str(sample))
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert json.loads(result.stdout) == [
        {"id": order_id, "automatic_discount": 0, "voucher_discount": 0, "shipping": 30_000, "total": total}
        for order_id, total in [("S1", 30_000), ("S2", 30_001), ("S3", 609_999)]
    ]


def test_v2_stdin_with_mixed_orders() -> None:
    result = run_cli(
        "src.checkout_v2",
        stdin='[{"id":"bad","subtotal":1,"shipping":false,"eligible":0},'
        '{"id":"good","subtotal":1170000,"shipping":30000,"eligible":580001}]',
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [
        {"id": "bad", "error": "INVALID_INPUT"},
        {"id": "good", "automatic_discount": 69_600, "voucher_discount": 0, "shipping": 0, "total": 1_100_400},
    ]


def test_malformed_top_level_gets_stderr_and_nonzero_exit() -> None:
    result = run_cli("src.starter", stdin='{"id":"A"}')
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr.startswith("INVALID_JSON_INPUT:")


def test_csv_export_matches_independent_sqlite_audit(tmp_path: Path) -> None:
    source = ROOT / "data" / "orders.csv"
    figure = tmp_path / "eda.png"
    result = run_cli("src.eda_orders", str(source), "--output-dir", str(tmp_path), "--figure", str(figure))
    assert result.returncode == 0, result.stderr
    profile = json.loads(result.stdout)
    assert (profile["raw_rows"], profile["raw_columns"]) == (50, 5)
    assert figure.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    with source.open(encoding="utf-8-sig", newline="") as stream:
        source_rows = [
            (index, order_id, customer, status, int(amount) if amount else None, currency)
            for index, (order_id, customer, status, amount, currency) in enumerate(list(csv.reader(stream))[1:], 2)
        ]
    database = sqlite3.connect(":memory:")
    try:
        database.execute("CREATE TABLE raw (row INTEGER, id TEXT, customer TEXT, status TEXT, amount INTEGER, currency TEXT)")
        database.executemany("INSERT INTO raw VALUES (?, ?, ?, ?, ?, ?)", source_rows)
        database.executescript("""
            CREATE VIEW audited AS
                SELECT *, CASE
                    WHEN ROW_NUMBER() OVER (PARTITION BY id ORDER BY row) > 1 THEN 'DUPLICATE'
                    WHEN status <> 'COMPLETED' THEN 'STATUS'
                    WHEN amount IS NULL THEN 'MISSING_AMOUNT'
                    WHEN amount < 0 THEN 'NEGATIVE_AMOUNT'
                    WHEN currency NOT IN ('VND', 'USD') THEN 'CURRENCY'
                END AS reason
                FROM raw;
            CREATE VIEW valid AS
                SELECT row, id, customer, CASE currency WHEN 'USD' THEN amount * 24900 ELSE amount END AS revenue
                FROM audited WHERE reason IS NULL;
        """)
        clean_from_sql = database.execute("SELECT id, customer, revenue FROM valid ORDER BY row").fetchall()
        excluded_from_sql = database.execute("SELECT row, id, reason FROM audited WHERE reason IS NOT NULL ORDER BY row").fetchall()
        by_customer = dict(database.execute("SELECT customer, SUM(revenue) FROM valid GROUP BY customer"))
        summary_from_sql = database.execute("SELECT COUNT(*), SUM(revenue) FROM valid").fetchone()
    finally:
        database.close()

    with (tmp_path / "clean.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        assert next(reader) == ["order_id", "customer_id", "revenue_vnd"]
        assert [(order_id, customer, int(revenue)) for order_id, customer, revenue in reader] == clean_from_sql
    with (tmp_path / "excluded.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        assert next(reader) == ["row", "order_id", "reason"]
        assert [(int(row), order_id, reason) for row, order_id, reason in reader] == excluded_from_sql
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary == {
        "valid_orders": summary_from_sql[0],
        "revenue_vnd": summary_from_sql[1],
        "revenue_by_customer": by_customer,
    }
    assert summary_from_sql == (20, 9_822_100)
    assert len(clean_from_sql) + len(excluded_from_sql) == len(source_rows)
    for name in ("clean.csv", "excluded.csv", "summary.json"):
        committed = (ROOT / "outputs" / name).read_text(encoding="utf-8")
        assert (tmp_path / name).read_text(encoding="utf-8") == committed
