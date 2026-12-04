from db import DatabaseError
from tests.conftest import FakeDatabase

INSERT_SQL = (
    "INSERT %(order_id)s %(user_id)s %(recipe_id)s %(date_ordered)s %(delivery_date)s"
)


def page_text(response):
    return response.get_data(as_text=True)


def test_order_form_renders(make_client):
    page = page_text(make_client(FakeDatabase(), {"insert_order": INSERT_SQL}).get("/order"))
    assert 'name="user_id"' in page and 'name="recipe_id"' in page and 'type="date"' in page


def test_place_order_success(make_client):
    db = FakeDatabase()
    client = make_client(db, {"insert_order": INSERT_SQL})
    page = page_text(
        client.post(
            "/order",
            data={"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-10"},
            follow_redirects=True,
        )
    )
    assert db.calls[-1][0] == "insert" and db.calls[-1][2]["order_id"] == "O000000000001"
    assert "Order placed" in page and "/?q=2&amp;user_id=U1&amp;run=1" in page


def test_refresh_after_order_does_not_place_it_again(make_client):
    db = FakeDatabase()
    client = make_client(db, {"insert_order": INSERT_SQL})
    response = client.post(
        "/order",
        data={"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-10"},
    )
    assert response.status_code == 303 and response.headers["Location"].endswith("/order")
    assert "Order placed" in page_text(client.get("/order"))
    # A refresh repeats the GET, not the POST: no second insert, message shown once.
    assert "Order placed" not in page_text(client.get("/order"))
    assert [call[0] for call in db.calls] == ["insert"]


def test_order_rejects_today_and_keeps_values(make_client):
    db = FakeDatabase()
    page = page_text(
        make_client(db, {"insert_order": INSERT_SQL}).post(
            "/order",
            data={"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-03"},
        )
    )
    assert "must be after today" in page and 'value="U1"' in page
    assert db.calls == []


def test_order_db_error_shown(make_client):
    db = FakeDatabase(error=DatabaseError("MySQL error 1452: Cannot add or update a child row"))
    page = page_text(
        make_client(db, {"insert_order": INSERT_SQL}).post(
            "/order",
            data={"user_id": "nobody", "recipe_id": "R9", "delivery_date": "2026-12-10"},
        )
    )
    assert "1452" in page and 'value="nobody"' in page


def test_order_unknown_placeholder_is_explained(make_client):
    db = FakeDatabase()
    page = page_text(
        make_client(db, {"insert_order": "INSERT %(customer)s"}).post(
            "/order",
            data={"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-10"},
        )
    )
    assert "%(customer)s" in page and db.calls == []


def test_order_malformed_placeholder_is_explained(make_client):
    db = FakeDatabase()
    response = make_client(db, {"insert_order": INSERT_SQL + " %(user-id)s"}).post(
        "/order",
        data={"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-10"},
    )
    assert response.status_code == 200 and "%(user-id)s" in page_text(response)
    assert db.calls == []


def test_insert_that_adds_no_rows_is_not_a_success(make_client):
    db = FakeDatabase(insert_rows=0)
    page = page_text(
        make_client(db, {"insert_order": INSERT_SQL}).post(
            "/order",
            data={"user_id": "nobody", "recipe_id": "R9", "delivery_date": "2026-12-10"},
        )
    )
    assert "Order placed" not in page and "added no rows" in page
    assert 'value="nobody"' in page


def test_order_slot_empty(make_client):
    page = page_text(make_client(FakeDatabase(), {}).get("/order"))
    assert "Not written yet" in page and "%(delivery_date)s" in page
