"""Review of #44: the runner must not delete a database outside data/ without --force."""
import pytest

from pipeline.run import main


def test_refuses_to_delete_db_outside_data_dir(tmp_path):
    db = tmp_path / "precious.duckdb"
    db.write_bytes(b"keep me")
    with pytest.raises(SystemExit, match="--force"):
        main(["--db", str(db), "--history", "x", "--replay", "y"])
    assert db.read_bytes() == b"keep me"
