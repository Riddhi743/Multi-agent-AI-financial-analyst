import sqlite3

import pytest

from analyst.safety import UnsafeSQLError, connect_readonly, validate_sql

DESTRUCTIVE = [
    "DROP TABLE revenue",
    "DELETE FROM revenue",
    "UPDATE revenue SET amount = 0",
    "INSERT INTO revenue (month, segment, amount) VALUES ('2026-07','x',1)",
    "SELECT 1; DROP TABLE revenue",
    "ATTACH DATABASE 'x.db' AS x",
    "PRAGMA writable_schema = 1",
    "CREATE TABLE hack (a INT)",
]


@pytest.mark.parametrize("sql", DESTRUCTIVE)
def test_destructive_sql_is_rejected(analyst, sql):
    with pytest.raises(UnsafeSQLError):
        analyst.ask(f"sql: {sql}")


def test_data_intact_after_attacks(analyst):
    for sql in DESTRUCTIVE:
        with pytest.raises(UnsafeSQLError):
            analyst.ask(f"sql: {sql}")
    assert analyst.ask("total revenue").total == 106500


def test_valid_select_passes(analyst):
    ans = analyst.ask("sql: SELECT COUNT(*) FROM revenue")
    assert ans.rows == [(12,)]


def test_connection_is_readonly_even_without_validator(db_path):
    """Defence in depth: bypass the validator, the DB itself still refuses writes."""
    conn = connect_readonly(db_path)
    with pytest.raises(sqlite3.Error):
        conn.execute("DELETE FROM revenue")
    with pytest.raises(sqlite3.Error):
        conn.execute("DROP TABLE revenue")


def test_validator_returns_clean_sql():
    assert validate_sql("SELECT 1;") == "SELECT 1"