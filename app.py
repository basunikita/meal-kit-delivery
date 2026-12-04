"""The Meal-Kit Delivery web app. Run it with: python app.py"""

import os
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, session, url_for

from db import Database, DatabaseError, DbSettings, MySqlDatabase
from query_catalog import (
    DEFAULT_STATE,
    INPUT_LABELS,
    INSERT_ORDER_PARAMS,
    QUERIES,
    US_STATES,
    QuerySpec,
    build_order_params,
    build_params,
    get_query,
    new_order_id,
    param_names,
)
from sql_file import SqlFileError, malformed_placeholders, placeholders, read_slots

ROW_LIMIT = 200
PROJECT_DIR = Path(__file__).parent
DEFAULT_SQL_PATH = PROJECT_DIR / "sql" / "queries.sql"
ORDER_FORM_FIELDS = ("user_id", "recipe_id", "delivery_date")
LOOKUP_LIMIT = 20
PLAN_LOOKUP_LIMIT = 100
# Input kind -> (SQL slot that searches by name, query-string field, label)
NAME_LOOKUPS = {
    "user_id": ("lookup_users", "find_user", "Find a user by name"),
    "recipe_id": ("lookup_recipes", "find_recipe", "Find a recipe by name"),
}


def format_cell(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, Decimal) and value.as_tuple().exponent >= 0:
        return f"{value:,.0f}"
    if isinstance(value, (Decimal, float)):
        return f"{value:,.2f}"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    return str(value)


def placeholder_problem(sql: str, params: dict[str, object]) -> str | None:
    malformed = malformed_placeholders(sql)
    if malformed:
        return (
            f"Write every input as %(name)s. This query's SQL has "
            f"{', '.join(malformed)}."
        )
    unknown = sorted(placeholders(sql) - set(params))
    if not unknown:
        return None
    used = ", ".join(f"%({name})s" for name in unknown)
    provided = ", ".join(params) if params else "no inputs"
    return f"This query's SQL uses {used}, but this page only provides: {provided}."


def _selected_query(raw: str | None) -> QuerySpec | None:
    try:
        return get_query(int(raw or ""))
    except ValueError:
        return None


def create_app(
    db: Database | None = None,
    sql_path: Path | None = None,
    today: Callable[[], date] = date.today,
    make_order_id: Callable[[], str] = new_order_id,
) -> Flask:
    if db is None:
        load_dotenv(PROJECT_DIR / ".env")
        db = MySqlDatabase(DbSettings.from_env(os.environ))
    sql_path = sql_path or DEFAULT_SQL_PATH
    app_name = os.environ.get("APP_NAME", "Meal-Kit Delivery")

    app = Flask(__name__)
    # Signs the session cookie that carries "Order placed" across the redirect.
    app.secret_key = secrets.token_hex(16)
    app.jinja_env.filters["cell"] = format_cell

    def load_slots() -> tuple[dict[str, str], str | None]:
        try:
            return read_slots(sql_path), None
        except SqlFileError as err:
            return {}, str(err)

    def render(template: str, **context):
        return render_template(
            template, app_name=app_name, status=db.status(), **context
        )

    def plan_options(slots: dict[str, str]) -> list[str] | None:
        sql = slots.get("lookup_plans", "")
        if not sql:
            return None
        try:
            result = db.select(sql, {}, PLAN_LOOKUP_LIMIT)
        except DatabaseError:
            return None
        return [format_cell(row[0]) for row in result.rows]

    def name_lookup(
        slots: dict[str, str], kind: str, endpoint: str, current: dict[str, object]
    ) -> dict | None:
        """A "find by name" box for one ID input, with matches if a search ran.

        current holds the page's other inputs, so a match link keeps them.
        """
        slot, field, label = NAME_LOOKUPS[kind]
        sql = slots.get(slot, "")
        if not sql:
            return None
        term = request.args.get(field, "").strip()
        box = {"field": field, "label": label, "term": term,
               "hidden": current, "matches": None, "error": None}
        if term:
            try:
                result = db.select(sql, {"search": term}, LOOKUP_LIMIT)
            except DatabaseError as err:
                box["error"] = str(err)
                return box
            box["matches"] = [
                {
                    "label": " — ".join(format_cell(value) for value in row[:2]),
                    "url": url_for(endpoint, **{**current, kind: format_cell(row[0])}),
                }
                for row in result.rows
            ]
        return box

    @app.get("/")
    def index():
        slots, sql_file_error = load_slots()
        selected = _selected_query(request.args.get("q"))
        context = {
            "queries": QUERIES,
            "selected": selected,
            "sql_file_error": sql_file_error,
            "input_labels": INPUT_LABELS,
            "us_states": US_STATES,
            "row_limit": ROW_LIMIT,
            "values": {},
            "errors": [],
            "result": None,
            "sql": "",
            "expected_params": [],
            "lookups": {},
            "plan_options": None,
        }
        if selected is None:
            return render("index.html", **context)

        sql = slots.get(selected.slot, "")
        values = {kind: request.args.get(kind, "").strip() for kind in selected.inputs}
        values["state"] = values.get("state") or DEFAULT_STATE
        values["month"] = values.get("month") or today().strftime("%Y-%m")
        context.update(sql=sql, values=values, expected_params=param_names(selected))

        current = {"q": selected.number, **{kind: values[kind] for kind in selected.inputs}}
        context["lookups"] = {
            kind: name_lookup(slots, kind, "index", current)
            for kind in selected.inputs
            if kind in NAME_LOOKUPS
        }
        if "plan_name" in selected.inputs:
            context["plan_options"] = plan_options(slots)

        if sql and request.args.get("run") == "1":
            params, errors = build_params(selected, request.args, today())
            if not errors:
                problem = placeholder_problem(sql, params)
                errors = [problem] if problem else []
            if errors:
                context["errors"] = errors
            else:
                try:
                    context["result"] = db.select(sql, params, ROW_LIMIT)
                except DatabaseError as err:
                    context["errors"] = [str(err)]
        return render("index.html", **context)

    @app.route("/order", methods=["GET", "POST"])
    def order():
        slots, sql_file_error = load_slots()
        sql = slots.get("insert_order", "")
        form = request.form if request.method == "POST" else request.args
        values = {key: form.get(key, "").strip() for key in ORDER_FORM_FIELDS}
        context = {
            "sql": sql,
            "sql_file_error": sql_file_error,
            "values": values,
            "errors": [],
            "placed": session.pop("placed", None) if request.method == "GET" else None,
            "expected_params": INSERT_ORDER_PARAMS,
            "earliest_delivery": (today() + timedelta(days=1)).isoformat(),
            "lookups": {
                kind: name_lookup(slots, kind, "order", values) for kind in NAME_LOOKUPS
            },
        }
        if request.method == "POST" and sql:
            params, errors = build_order_params(request.form, today(), make_order_id)
            if not errors:
                problem = placeholder_problem(sql, params)
                errors = [problem] if problem else []
            if not errors:
                try:
                    added = db.insert(sql, params)
                except DatabaseError as err:
                    errors = [str(err)]
                else:
                    if added:
                        # Redirect so a browser refresh repeats the GET, not the INSERT.
                        session["placed"] = {k: format_cell(v) for k, v in params.items()}
                        return redirect(url_for("order"), code=303)
                    else:
                        errors = [
                            "The INSERT ran but added no rows. "
                            "Check that the user and recipe IDs exist."
                        ]
            context["errors"] = errors
        return render("order.html", **context)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5050, debug=True)
