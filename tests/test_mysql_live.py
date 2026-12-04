"""Checks the MySQL connector behaves the way the app relies on.

These talk to the real server named in .env, so they only run when
MEALKIT_LIVE_DB=1. They use literal SELECTs and touch no tables.
"""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from app import format_cell
from db import DatabaseError, DbSettings, MySqlDatabase

pytestmark = pytest.mark.skipif(
    os.environ.get("MEALKIT_LIVE_DB") != "1",
    reason="set MEALKIT_LIVE_DB=1 to run against the MySQL server in .env",
)


@pytest.fixture
def db():
    load_dotenv(Path(__file__).parent.parent / ".env")
    return MySqlDatabase(DbSettings.from_env(os.environ))


def test_status_ok(db):
    status = db.status()
    assert status.ok, status.message


def test_named_params_and_literal_percent(db):
    result = db.select(
        "SELECT %(x)s AS x, 'chicken' LIKE 'chick%' AS pct", {"x": "O'Brien"}, 10
    )
    assert result.rows == [("O'Brien", 1)]


def test_literal_percent_without_params(db):
    result = db.select("SELECT 'chicken' LIKE 'chick%' AS pct", {}, 10)
    assert result.rows == [(1,)]


def test_percent_outside_like_with_and_without_inputs(db):
    sql = "SELECT 'a%b' AS s, DATE_FORMAT('2026-12-03', '%Y-%m') AS m"
    assert db.select(sql, {}, 10).rows == [("a%b", "2026-12")]
    assert db.select(sql + ", %(x)s AS x", {"x": 1}, 10).rows == [("a%b", "2026-12", 1)]


def test_doubled_percent_reaches_mysql_unchanged(db):
    result = db.select("SELECT 'a%%b' AS s, %(x)s AS x", {"x": 1}, 10)
    assert result.rows == [("a%%b", 1)]


def test_sum_of_whole_numbers_displays_without_decimals(db):
    sql = "SELECT SUM(x) AS total FROM (SELECT 1200 AS x UNION ALL SELECT 1250) AS t"
    (total,), = db.select(sql, {}, 10).rows
    assert format_cell(total) == "2,450"


def test_partial_fetch_closes_cleanly(db):
    sql = (
        "WITH RECURSIVE n AS (SELECT 1 AS i UNION ALL SELECT i + 1 FROM n WHERE i < 1000) "
        "SELECT i FROM n"
    )
    result = db.select(sql, {}, 200)
    assert len(result.rows) == 200 and result.truncated


def test_bad_conversion_is_database_error(db):
    with pytest.raises(DatabaseError):
        db.select("SELECT %(x)d AS x", {"x": 1}, 10)


def test_unknown_column_is_database_error(db):
    with pytest.raises(DatabaseError, match="MySQL error 1054"):
        db.select("SELECT no_such_column", {}, 10)
