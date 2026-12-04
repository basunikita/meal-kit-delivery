"""The queries the GUI offers, in plain English, and the inputs each one takes.

The SQL itself lives in sql/queries.sql, written by the team.
"""

import re
import secrets
from dataclasses import dataclass
from datetime import date
from typing import Callable, Literal, Mapping

InputKind = Literal["user_id", "recipe_id", "plan_name", "state", "month"]


@dataclass(frozen=True)
class QuerySpec:
    number: int
    slot: str
    title: str
    inputs: tuple[InputKind, ...]


def _query(number: int, title: str, *inputs: InputKind) -> QuerySpec:
    return QuerySpec(number, f"q{number}", title, inputs)


QUERIES: tuple[QuerySpec, ...] = (
    _query(1, "The most ordered meal kit from users in a state", "state"),
    _query(2, "The number of meal kits a user has left to order this month", "user_id", "month"),
    _query(3, "The meals a user can order based on their dietary restrictions", "user_id"),
    _query(4, "The meals a user can order based on their distribution center", "user_id"),
    _query(5, "The users who have not paid for this month", "month"),
    _query(6, "The total carbs, fats, protein, sugars, and fiber in a recipe", "recipe_id"),
    _query(7, "The number of each meal each employee has packed, most first"),
    _query(8, "The meals a user has not tried yet", "user_id"),
    _query(9, "The total amount each distribution center made this month", "month"),
    _query(10, "The names of the users on a plan", "plan_name"),
    _query(11, "The revenue each plan brings in each month and in total"),
    _query(12, "The calories, carbs, fats, protein, sugars, and fiber a user consumed this month", "user_id", "month"),
    _query(13, "The list of all users"),
    _query(14, "The list of all plans"),
    _query(15, "The list of all employees"),
    _query(16, "The list of all dietary restrictions"),
    _query(17, "The list of all recipes"),
    _query(18, "The list of 100 food items"),
    _query(19, "The list of the last 100 orders"),
)

INPUT_LABELS: dict[InputKind, str] = {
    "user_id": "User ID",
    "recipe_id": "Recipe ID",
    "plan_name": "Plan",
    "state": "State",
    "month": "Month",
}

US_STATES: tuple[tuple[str, str], ...] = (
    ("AL", "Alabama"), ("AK", "Alaska"), ("AZ", "Arizona"), ("AR", "Arkansas"),
    ("CA", "California"), ("CO", "Colorado"), ("CT", "Connecticut"), ("DE", "Delaware"),
    ("DC", "District of Columbia"), ("FL", "Florida"), ("GA", "Georgia"), ("HI", "Hawaii"),
    ("ID", "Idaho"), ("IL", "Illinois"), ("IN", "Indiana"), ("IA", "Iowa"),
    ("KS", "Kansas"), ("KY", "Kentucky"), ("LA", "Louisiana"), ("ME", "Maine"),
    ("MD", "Maryland"), ("MA", "Massachusetts"), ("MI", "Michigan"), ("MN", "Minnesota"),
    ("MS", "Mississippi"), ("MO", "Missouri"), ("MT", "Montana"), ("NE", "Nebraska"),
    ("NV", "Nevada"), ("NH", "New Hampshire"), ("NJ", "New Jersey"), ("NM", "New Mexico"),
    ("NY", "New York"), ("NC", "North Carolina"), ("ND", "North Dakota"), ("OH", "Ohio"),
    ("OK", "Oklahoma"), ("OR", "Oregon"), ("PA", "Pennsylvania"), ("RI", "Rhode Island"),
    ("SC", "South Carolina"), ("SD", "South Dakota"), ("TN", "Tennessee"), ("TX", "Texas"),
    ("UT", "Utah"), ("VT", "Vermont"), ("VA", "Virginia"), ("WA", "Washington"),
    ("WV", "West Virginia"), ("WI", "Wisconsin"), ("WY", "Wyoming"),
)
DEFAULT_STATE = "IL"
_STATE_NAMES = dict(US_STATES)

_EXPANDED_PARAMS: dict[str, list[str]] = {
    "month": ["month_start", "month_end"],
    "state": ["state", "state_name"],
}

INSERT_ORDER_PARAMS = ("order_id", "user_id", "recipe_id", "date_ordered", "delivery_date")

_REQUIRED_TEXT_ERRORS = {
    "user_id": "Enter a user ID.",
    "recipe_id": "Enter a recipe ID.",
    "plan_name": "Choose a plan.",
}


def get_query(number: int) -> QuerySpec | None:
    return next((q for q in QUERIES if q.number == number), None)


def param_names(spec: QuerySpec) -> list[str]:
    names: list[str] = []
    for kind in spec.inputs:
        names.extend(_EXPANDED_PARAMS.get(kind, [kind]))
    return names


def month_bounds(month: str, today: date) -> tuple[date, date]:
    if month == "":
        year, month_number = today.year, today.month
    else:
        match = re.fullmatch(r"(\d{4})-(\d{2})", month)
        if not match:
            raise ValueError(f"Not a YYYY-MM month: {month!r}")
        year, month_number = int(match.group(1)), int(match.group(2))
    start = date(year, month_number, 1)
    end = date(year + 1, 1, 1) if month_number == 12 else date(year, month_number + 1, 1)
    return start, end


def build_params(
    spec: QuerySpec, form: Mapping[str, str], today: date
) -> tuple[dict[str, object], list[str]]:
    params: dict[str, object] = {}
    errors: list[str] = []
    for kind in spec.inputs:
        value = form.get(kind, "").strip()
        if kind == "state":
            code = value or DEFAULT_STATE
            if code in _STATE_NAMES:
                params["state"], params["state_name"] = code, _STATE_NAMES[code]
            else:
                errors.append("Choose a state.")
        elif kind == "month":
            try:
                params["month_start"], params["month_end"] = month_bounds(value, today)
            except ValueError:
                errors.append("Choose a month.")
        elif value:
            params[kind] = value
        else:
            errors.append(_REQUIRED_TEXT_ERRORS[kind])
    return params, errors


def new_order_id() -> str:
    return "O" + "".join(str(secrets.randbelow(10)) for _ in range(12))


def build_order_params(
    form: Mapping[str, str], today: date, make_id: Callable[[], str]
) -> tuple[dict[str, object], list[str]]:
    errors: list[str] = []
    user_id = form.get("user_id", "").strip()
    recipe_id = form.get("recipe_id", "").strip()
    if not user_id:
        errors.append("Enter a user ID.")
    if not recipe_id:
        errors.append("Enter a recipe ID.")

    delivery_date = None
    try:
        delivery_date = date.fromisoformat(form.get("delivery_date", "").strip())
    except ValueError:
        errors.append("Choose a delivery date.")
    if delivery_date is not None and delivery_date <= today:
        errors.append("The delivery date must be after today.")

    if errors:
        return {}, errors
    params: dict[str, object] = {
        "order_id": make_id(),
        "user_id": user_id,
        "recipe_id": recipe_id,
        "date_ordered": today,
        "delivery_date": delivery_date,
    }
    return params, errors
