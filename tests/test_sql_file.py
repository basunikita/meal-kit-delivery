from pathlib import Path

import pytest

from query_catalog import QUERIES
from sql_file import (
    SqlFileError,
    malformed_placeholders,
    parse_slots,
    placeholders,
    read_slots,
)


def test_parses_named_slots():
    text = "-- header\n-- name: q1\nSELECT 1;\n-- name: q2\nSELECT 2;\n"
    assert parse_slots(text) == {"q1": "SELECT 1;", "q2": "SELECT 2;"}


def test_comment_only_slot_is_empty():
    assert parse_slots("-- name: q1\n-- Inputs: %(user_id)s\n\n")["q1"] == ""


def test_comments_kept_when_sql_present():
    assert parse_slots("-- name: q1\n-- note\nSELECT 1;")["q1"] == "-- note\nSELECT 1;"


def test_duplicate_slot_raises():
    with pytest.raises(SqlFileError, match="q1 appears more than once"):
        parse_slots("-- name: q1\nSELECT 1;\n-- name: q1\nSELECT 2;")


def test_missing_file_raises(tmp_path):
    with pytest.raises(SqlFileError, match="was not found"):
        read_slots(tmp_path / "nope.sql")


def test_non_utf8_file_raises(tmp_path):
    path = tmp_path / "queries.sql"
    path.write_bytes("-- name: q1\nSELECT “hi”;\n".encode("cp1252"))
    with pytest.raises(SqlFileError, match="UTF-8"):
        read_slots(path)


def test_byte_order_mark_is_ignored(tmp_path):
    path = tmp_path / "queries.sql"
    path.write_bytes("-- name: q1\nSELECT 1;\n".encode("utf-8-sig"))
    assert read_slots(path) == {"q1": "SELECT 1;"}


def test_shipped_sql_file_has_every_slot():
    slots = read_slots(Path(__file__).parent.parent / "sql" / "queries.sql")
    expected = {query.slot for query in QUERIES} | {
        "insert_order", "lookup_plans", "lookup_users", "lookup_recipes"
    }
    assert set(slots) == expected


def test_malformed_placeholders():
    sql = "SELECT %(user_id)d, %(user-id)s, %(ok)s FROM t WHERE c LIKE 'x%'"
    assert malformed_placeholders(sql) == ["%(user_id)d", "%(user-id)s"]


def test_placeholders():
    sql = "WHERE a = %(user_id)s AND b >= %(month_start)s AND c LIKE 'x%'"
    assert placeholders(sql) == {"user_id", "month_start"}
