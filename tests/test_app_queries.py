from datetime import date, datetime
from decimal import Decimal

from app import create_app, format_cell
from db import ConnectionStatus, DatabaseError, QueryResult
from query_catalog import QUERIES
from tests.conftest import FakeDatabase


def page_text(response):
    return response.get_data(as_text=True)


def test_home_lists_all_queries_and_status(make_client):
    page = page_text(make_client(FakeDatabase(), {}).get("/"))
    assert "Meal-Kit Delivery" in page and "Connected to" in page
    assert all(q.title in page for q in QUERIES)


def test_bad_status_still_renders(make_client):
    db = FakeDatabase(
        status=ConnectionStatus(False, "MySQL rejected the user name or password in .env.")
    )
    response = make_client(db, {}).get("/")
    assert response.status_code == 200 and "rejected the user name" in page_text(response)


def test_empty_slot_shows_not_written(make_client):
    page = page_text(make_client(FakeDatabase(), {}).get("/?q=3"))
    assert "Not written yet" in page and "%(user_id)s" in page


def test_run_shows_table_and_passes_raw_params(make_client):
    db = FakeDatabase(
        result=QueryResult(
            ["Meal kit", "Calories"], [("Lemon chicken", Decimal("640.5"))], False, 12.0
        )
    )
    client = make_client(db, {"q3": "SELECT ... %(user_id)s"})
    page = page_text(
        client.get("/", query_string={"q": 3, "run": 1, "user_id": "O'Brien <b>"})
    )
    assert db.calls[-1] == ("select", "SELECT ... %(user_id)s", {"user_id": "O'Brien <b>"}, 200)
    assert "Lemon chicken" in page and "640.50" in page
    assert "O&#39;Brien &lt;b&gt;" in page


def test_missing_input_does_not_run(make_client):
    db = FakeDatabase()
    page = page_text(make_client(db, {"q3": "SELECT %(user_id)s"}).get("/?q=3&run=1"))
    assert "Enter a user ID." in page and db.calls == []


def test_unknown_placeholder_is_explained(make_client):
    db = FakeDatabase()
    page = page_text(
        make_client(db, {"q3": "SELECT %(userid)s"}).get("/?q=3&run=1&user_id=U1")
    )
    assert "%(userid)s" in page and "only provides: user_id" in page
    assert db.calls == []


def test_malformed_placeholder_is_explained(make_client):
    db = FakeDatabase()
    response = make_client(db, {"q3": "SELECT %(user_id)d"}).get("/?q=3&run=1&user_id=U1")
    page = page_text(response)
    assert response.status_code == 200
    assert "%(user_id)d" in page and "Write every input as %(name)s" in page
    assert db.calls == []


def test_truncated_note(make_client):
    db = FakeDatabase(result=QueryResult(["n"], [(1,)] * 200, True, 5.0))
    page = page_text(make_client(db, {"q7": "SELECT 1"}).get("/?q=7&run=1"))
    assert "Showing the first 200 rows" in page


def test_database_error_shown(make_client):
    db = FakeDatabase(error=DatabaseError("MySQL error 1054: Unknown column"))
    response = make_client(db, {"q7": "SELECT 1"}).get("/?q=7&run=1")
    assert response.status_code == 200 and "Unknown column" in page_text(response)


def test_month_defaults_to_current_month(make_client):
    db = FakeDatabase()
    make_client(db, {"q5": "SELECT %(month_start)s, %(month_end)s"}).get("/?q=5&run=1")
    assert db.calls[-1][2] == {"month_start": date(2026, 12, 1), "month_end": date(2027, 1, 1)}


def test_every_run_hits_db_and_rereads_sql(write_sql):
    db = FakeDatabase()
    path = write_sql({"q7": "SELECT 'old'"})
    client = create_app(db=db, sql_path=path, today=lambda: date(2026, 12, 3)).test_client()
    client.get("/?q=7&run=1")
    write_sql({"q7": "SELECT 'new'"})
    client.get("/?q=7&run=1")
    assert [call[1] for call in db.calls] == ["SELECT 'old'", "SELECT 'new'"]


def test_unreadable_sql_file_shows_message_on_both_pages(tmp_path):
    path = tmp_path / "queries.sql"
    path.write_bytes("-- name: q7\nSELECT “hi”;\n".encode("cp1252"))
    client = create_app(db=FakeDatabase(), sql_path=path).test_client()
    for url in ("/?q=7", "/order"):
        response = client.get(url)
        assert response.status_code == 200 and "UTF-8" in page_text(response)


def test_show_sql(make_client):
    page = page_text(make_client(FakeDatabase(), {"q7": "SELECT 'seven'"}).get("/?q=7"))
    assert "Show SQL" in page and "SELECT &#39;seven&#39;" in page


def test_bad_query_number_shows_list(make_client):
    client = make_client(FakeDatabase(), {})
    assert client.get("/?q=99").status_code == 200
    assert client.get("/?q=abc").status_code == 200


def test_format_cell():
    values = (None, Decimal("1234.5"), 7, date(2026, 1, 2), datetime(2026, 1, 2, 9, 5), "x")
    assert [format_cell(v) for v in values] == [
        "—", "1,234.50", "7", "2026-01-02", "2026-01-02 09:05", "x"
    ]


def test_whole_number_totals_have_no_decimals():
    # MySQL returns SUM() of INT columns as a Decimal with no fractional digits.
    assert format_cell(Decimal("2450")) == "2,450"
    assert format_cell(Decimal("2450.00")) == "2,450.00"
    assert format_cell(10234) == "10234"  # plain ints may be IDs: no separators
