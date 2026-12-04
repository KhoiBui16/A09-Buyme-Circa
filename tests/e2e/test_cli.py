"""Exercise public Python commands and independently reconcile the order CSV."""

import csv
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def run_cli(module: str, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    """Invoke the optional repository EDA with UTF-8 text I/O."""
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", module, *args],
        input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=30,
    )


@pytest.fixture
def standalone(tmp_path: Path) -> Path:
    """Copy only starter.py to a folder outside the repository."""
    shutil.copyfile(ROOT / "starter.py", tmp_path / "starter.py")
    return tmp_path


def run_starter(
    directory: Path, *args: str, stdin: str | None = None, with_yaml: bool = False
) -> subprocess.CompletedProcess[str]:
    """Run the copied script in isolation, disabling installed packages by default."""
    flags = ("-I",) if with_yaml else ("-I", "-S")
    return subprocess.run(
        [sys.executable, "-X", "utf8", *flags, "starter.py", *args],
        input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=directory, timeout=30,
    )


@pytest.mark.parametrize("version", ["v1", "v2"])
@pytest.mark.parametrize("use_stdin", [False, True], ids=["file", "stdin"])
def test_standalone_payment_samples(standalone: Path, version: str, use_stdin: bool) -> None:
    sample = ROOT / "data" / f"sample_{version}.json"
    version_args = () if version == "v1" else ("--version", "v2")
    if use_stdin:
        result = run_starter(standalone, *version_args, stdin=sample.read_text(encoding="utf-8"))
    else:
        shutil.copyfile(sample, standalone / sample.name)
        result = run_starter(standalone, *version_args, sample.name)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert json.loads(result.stdout) == [
        {"id": order_id, "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": total}
        for order_id, total in [("S1", 30000), ("S2", 30001), ("S3", 609999)]
    ]


def test_v2_stdin_with_mixed_orders(standalone: Path) -> None:
    result = run_starter(
        standalone, "--version", "v2",
        stdin='[{"id":"bad","subtotal":1,"shipping":false,"eligible":0},'
        '{"id":"good","subtotal":1170000,"shipping":30000,"eligible":580001}]',
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [
        {"id": "bad", "error": "INVALID_INPUT"},
        {"id": "good", "automatic_discount": 69600, "voucher_discount": 0, "shipping": 0, "total": 1100400},
    ]


def test_malformed_top_level_gets_stderr_and_nonzero_exit(standalone: Path) -> None:
    result = run_starter(standalone, stdin='{"id":"A"}')
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr.startswith("INVALID_JSON_INPUT:")


def test_standalone_payment_accepts_optional_yaml_and_txt(standalone: Path) -> None:
    config = standalone / "config.yaml"
    document = (ROOT / "config.yaml").read_text(encoding="utf-8")
    config.write_text(document.replace("discount_cap: 110000", "discount_cap: 90000"), encoding="utf-8")
    shutil.copyfile(ROOT / "data" / "smoke" / "v2.txt", standalone / "v2.txt")
    args = ("--version", "v2", "v2.txt")

    defaults = run_starter(standalone, *args)
    assert defaults.returncode == 0, defaults.stderr
    assert next(row for row in json.loads(defaults.stdout) if row["id"] == "V2-CAP")["total"] == 1089999
    unavailable = run_starter(standalone, *args, "--config", config.name)
    assert unavailable.returncode == 2
    assert "PyYAML" in unavailable.stderr
    assert unavailable.stdout == ""

    result = run_starter(standalone, *args, "--config", config.name, with_yaml=True)
    assert result.returncode == 0, result.stderr
    assert next(row for row in json.loads(result.stdout) if row["id"] == "V2-CAP")["total"] == 1109999

    config.write_text(document.replace("110000", "110_000"), encoding="utf-8")
    rejected = run_starter(standalone, *args, "--config", config.name, with_yaml=True)
    assert rejected.returncode == 2
    assert rejected.stdout == ""
    assert rejected.stderr.startswith("INVALID_CONFIG:")


def test_standalone_exports_all_three_audit_files(standalone: Path) -> None:
    shutil.copyfile(ROOT / "data" / "orders.csv", standalone / "orders.csv")
    result = run_starter(standalone, "--audit", "orders.csv")
    assert result.returncode == 0, result.stderr
    summary = json.loads(result.stdout)
    assert (summary["valid_orders"], summary["revenue_vnd"]) == (20, 9822100)
    assert {path.name for path in (standalone / "outputs").iterdir()} == {
        "clean.csv", "excluded.csv", "summary.json",
    }
    for name in ("clean.csv", "excluded.csv", "summary.json"):
        expected = (ROOT / "outputs" / name).read_text(encoding="utf-8")
        assert (standalone / "outputs" / name).read_text(encoding="utf-8") == expected


def test_standalone_audit_only_replaces_files_when_requested(standalone: Path) -> None:
    shutil.copyfile(ROOT / "data" / "smoke" / "orders.csv", standalone / "smoke.csv")
    args = ("--audit", "smoke.csv", "--output-dir", "trial")
    preview = run_starter(standalone, *args, "--preview")
    assert preview.returncode == 0, preview.stderr
    assert json.loads(preview.stdout)["revenue_vnd"] == 1088800
    output = standalone / "trial"
    assert not output.exists()
    output.mkdir()
    prior = output / "summary.json"
    prior.write_text("prior result", encoding="utf-8")

    rejected = run_starter(standalone, *args)
    assert rejected.returncode == 2
    assert rejected.stderr.startswith("OUTPUT_ERROR:")
    assert prior.read_text(encoding="utf-8") == "prior result"
    assert set(output.iterdir()) == {prior}

    approved = run_starter(standalone, *args, "--overwrite")
    assert approved.returncode == 0, approved.stderr
    assert json.loads(prior.read_text(encoding="utf-8"))["revenue_vnd"] == 1088800


def test_standalone_audit_uses_explicit_yaml_rate(standalone: Path) -> None:
    shutil.copyfile(ROOT / "data" / "smoke" / "orders.csv", standalone / "smoke.csv")
    config = standalone / "rates.yaml"
    document = (ROOT / "config.yaml").read_text(encoding="utf-8")
    config.write_text(document.replace("USD: 24900", "USD: 25000"), encoding="utf-8")

    result = run_starter(standalone, "--audit", "smoke.csv", "--config", config.name, with_yaml=True)
    assert result.returncode == 0, result.stderr
    summary = json.loads(result.stdout)
    assert summary["revenue_vnd"] == 1089000
    assert "T03,C02,50000" in (standalone / "outputs" / "clean.csv").read_text(encoding="utf-8")


def test_eda_temp_export_preview_and_explicit_overwrite(tmp_path: Path) -> None:
    config = tmp_path / "rules.yaml"
    document = (ROOT / "config.yaml").read_text(encoding="utf-8")
    config.write_text(document.replace("USD: 24900", "USD: 25000"), encoding="utf-8")
    source = ROOT / "data" / "smoke" / "orders.csv"
    output = tmp_path / "trial"
    args = (str(source), "--config", str(config), "--output-dir", str(output))

    preview = run_cli("src.eda_orders", *args, "--preview")
    assert preview.returncode == 0, preview.stderr
    assert json.loads(preview.stdout)["revenue_summary"]["revenue_vnd"] == 1089000
    assert not output.exists()

    output.mkdir()
    preserved = output / "summary.json"
    preserved.write_text("prior result", encoding="utf-8")
    blocked = run_cli("src.eda_orders", *args)
    assert blocked.returncode == 2
    assert "OUTPUT_ERROR:" in blocked.stderr
    assert preserved.read_text(encoding="utf-8") == "prior result"
    assert set(output.iterdir()) == {preserved}

    overwritten = run_cli("src.eda_orders", *args, "--overwrite")
    assert overwritten.returncode == 0, overwritten.stderr
    assert json.loads(preserved.read_text(encoding="utf-8"))["revenue_vnd"] == 1089000
    assert {path.name for path in output.iterdir()} == {
        "clean.csv", "excluded.csv", "summary.json", "orders_eda.png",
    }


def test_eda_refuses_to_overwrite_its_input_even_with_overwrite_flag(tmp_path: Path) -> None:
    source = tmp_path / "input.csv"
    original = (ROOT / "data" / "smoke" / "orders.csv").read_bytes()
    source.write_bytes(original)
    output = tmp_path / "trial"
    result = run_cli("src.eda_orders", str(source), "--output-dir", str(output), "--figure", str(source), "--overwrite")
    assert result.returncode == 2
    assert "OUTPUT_ERROR:" in result.stderr
    assert source.read_bytes() == original
    assert not output.exists()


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
    assert summary_from_sql == (20, 9822100)
    assert len(clean_from_sql) + len(excluded_from_sql) == len(source_rows)
    for name in ("clean.csv", "excluded.csv", "summary.json"):
        committed = (ROOT / "outputs" / name).read_text(encoding="utf-8")
        assert (tmp_path / name).read_text(encoding="utf-8") == committed
