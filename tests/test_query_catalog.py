import re
from datetime import date

import pytest

from query_catalog import (
    QUERIES,
    build_order_params,
    build_params,
    get_query,
    month_bounds,
    new_order_id,
    param_names,
)

TODAY = date(2026, 12, 3)


def test_nineteen_queries_numbered_in_order():
    assert [q.number for q in QUERIES] == list(range(1, 20))
    assert get_query(10).inputs == ("plan_name",)
    assert get_query(20) is None


@pytest.mark.parametrize(
    "number, title",
    [
        (13, "The list of all users"),
        (14, "The list of all plans"),
        (15, "The list of all employees"),
        (16, "The list of all dietary restrictions"),
        (17, "The list of all recipes"),
        (18, "The list of 100 food items"),
        (19, "The list of the last 100 orders"),
    ],
)
def test_list_queries_take_no_inputs(number, title):
    query = get_query(number)
    assert (query.slot, query.title, query.inputs) == (f"q{number}", title, ())


def test_param_names_expand_month_and_state():
    assert param_names(get_query(12)) == ["user_id", "month_start", "month_end"]
    assert param_names(get_query(1)) == ["state", "state_name"]


def test_month_bounds():
    assert month_bounds("", TODAY) == (date(2026, 12, 1), date(2027, 1, 1))
    assert month_bounds("2026-02", TODAY) == (date(2026, 2, 1), date(2026, 3, 1))
    with pytest.raises(ValueError):
        month_bounds("Feb", TODAY)


def test_build_params_state_defaults_to_illinois():
    params, errors = build_params(get_query(1), {}, TODAY)
    assert params == {"state": "IL", "state_name": "Illinois"} and errors == []


def test_build_params_requires_user_and_keeps_raw_text():
    assert build_params(get_query(3), {"user_id": "  "}, TODAY)[1] == ["Enter a user ID."]
    assert build_params(get_query(3), {"user_id": "O'Brien <b>"}, TODAY)[0] == {
        "user_id": "O'Brien <b>"
    }


def test_build_params_bad_month_and_state():
    assert build_params(get_query(5), {"month": "13-2026"}, TODAY)[1] == ["Choose a month."]
    assert build_params(get_query(1), {"state": "ZZ"}, TODAY)[1] == ["Choose a state."]


def test_build_order_params():
    params, errors = build_order_params(
        {"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-10"},
        TODAY,
        lambda: "O000000000001",
    )
    assert errors == []
    assert params == {
        "order_id": "O000000000001",
        "user_id": "U1",
        "recipe_id": "R9",
        "date_ordered": TODAY,
        "delivery_date": date(2026, 12, 10),
    }


def test_order_delivery_must_be_after_today():
    form = {"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-03"}
    assert build_order_params(form, TODAY, new_order_id)[1] == [
        "The delivery date must be after today."
    ]


def test_new_order_id_shape():
    assert re.fullmatch(r"O\d{12}", new_order_id())
