"""Independent review at 847ae4a: an empty database must not report ok with every check skipped."""
import duckdb

from monitors.checks import evaluate
from monitors.cli import report


def test_missing_required_tables_breach(tmp_path):
    con = duckdb.connect(str(tmp_path / "empty.duckdb"))
    results = {r.name: r for r in evaluate(con)}
    assert results["required_tables_missing"].value == 2
    assert results["required_tables_missing"].status == "breach"


def test_report_on_empty_db_is_not_ok(tmp_path):
    db = tmp_path / "empty.duckdb"
    duckdb.connect(str(db)).close()
    rep = report(str(db), __import__("monitors.checks", fromlist=["Thresholds"]).Thresholds())
    assert rep["status"] == "breach"
    assert "required_tables_missing" in rep["breaches"]
