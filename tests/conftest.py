from datetime import date

import pytest

from app import create_app
from db import ConnectionStatus, QueryResult


class FakeDatabase:
    """Stands in for MySQL: returns a fixed result and records every call."""

    def __init__(
        self,
        status=ConnectionStatus(True, "Connected to mealkit on 127.0.0.1:3306"),
        result=QueryResult([], [], False, 0.0),
        error=None,
        insert_rows=1,
    ):
        self._status = status
        self.result = result
        self.error = error
        self.insert_rows = insert_rows
        self.calls = []

    def status(self):
        return self._status

    def select(self, sql, params, limit):
        self.calls.append(("select", sql, params, limit))
        if self.error:
            raise self.error
        return self.result

    def insert(self, sql, params):
        self.calls.append(("insert", sql, params, None))
        if self.error:
            raise self.error
        return self.insert_rows


@pytest.fixture
def write_sql(tmp_path):
    path = tmp_path / "queries.sql"

    def write(slots):
        text = "".join(f"-- name: {name}\n{sql}\n" for name, sql in slots.items())
        path.write_text(text, encoding="utf-8")
        return path

    return write


@pytest.fixture
def make_client(write_sql):
    def make(db, slots):
        app = create_app(
            db=db,
            sql_path=write_sql(slots),
            today=lambda: date(2026, 12, 3),
            make_order_id=lambda: "O000000000001",
        )
        return app.test_client()

    return make
