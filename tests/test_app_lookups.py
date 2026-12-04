from db import DatabaseError, QueryResult
from tests.conftest import FakeDatabase


def page_text(response):
    return response.get_data(as_text=True)


def test_plan_dropdown_from_lookup(make_client):
    db = FakeDatabase(result=QueryResult(["name"], [("Family Plan",), ("Solo",)], False, 1.0))
    client = make_client(db, {"q10": "SELECT %(plan_name)s", "lookup_plans": "SELECT name"})
    page = page_text(client.get("/?q=10"))
    assert '<select name="plan_name"' in page and "Family Plan" in page
    assert db.calls[-1] == ("select", "SELECT name", {}, 100)


def test_plan_text_box_without_lookup(make_client):
    page = page_text(make_client(FakeDatabase(), {"q10": "SELECT %(plan_name)s"}).get("/?q=10"))
    assert 'name="plan_name"' in page and '<select name="plan_name"' not in page


def test_plan_text_box_when_lookup_fails(make_client):
    db = FakeDatabase(error=DatabaseError("MySQL error 1146: Table doesn't exist"))
    client = make_client(db, {"q10": "SELECT %(plan_name)s", "lookup_plans": "SELECT name"})
    page = page_text(client.get("/?q=10"))
    assert 'name="plan_name"' in page and '<select name="plan_name"' not in page


def test_find_user_by_name(make_client):
    db = FakeDatabase(result=QueryResult(["userID", "name"], [("U7", "Ada Lovelace")], False, 1.0))
    client = make_client(db, {"q3": "SELECT %(user_id)s", "lookup_users": "SELECT %(search)s"})
    page = page_text(client.get("/?q=3&find_user=ada"))
    assert db.calls[-1][1:] == ("SELECT %(search)s", {"search": "ada"}, 20)
    assert "U7 — Ada Lovelace" in page and "user_id=U7" in page


def test_find_user_no_matches(make_client):
    db = FakeDatabase(result=QueryResult(["userID", "name"], [], False, 1.0))
    client = make_client(db, {"q3": "SELECT %(user_id)s", "lookup_users": "SELECT %(search)s"})
    assert "No matches" in page_text(client.get("/?q=3&find_user=zzz"))


def test_find_user_error_shown(make_client):
    db = FakeDatabase(error=DatabaseError("MySQL error 1054: Unknown column 'nme'"))
    client = make_client(db, {"q3": "SELECT %(user_id)s", "lookup_users": "SELECT %(search)s"})
    page = page_text(client.get("/?q=3&find_user=ada"))
    assert "Unknown column" in page and 'name="user_id"' in page


def test_no_search_box_without_lookup(make_client):
    page = page_text(make_client(FakeDatabase(), {"q3": "SELECT %(user_id)s"}).get("/?q=3"))
    assert 'name="find_user"' not in page


def test_find_recipe_on_order_page(make_client):
    db = FakeDatabase(result=QueryResult(["recipeID", "name"], [("R9", "Lemon chicken")], False, 1.0))
    client = make_client(db, {"insert_order": "INSERT ...", "lookup_recipes": "SELECT %(search)s"})
    page = page_text(client.get("/order?find_recipe=lemon&user_id=U1"))
    assert "R9 — Lemon chicken" in page
    assert "recipe_id=R9" in page and "user_id=U1" in page


def test_order_link_prefills_form(make_client):
    page = page_text(
        make_client(FakeDatabase(), {"insert_order": "INSERT ..."}).get("/order?recipe_id=R9")
    )
    assert 'value="R9"' in page
