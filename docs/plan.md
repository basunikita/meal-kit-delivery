# Meal-Kit Delivery GUI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A locally run Flask website that lists the team's 12 meal-kit queries in plain English, collects each query's inputs, runs the team-written SQL live against MySQL, shows the results as a table, and places new orders.

**Architecture:** One Flask app built by a `create_app()` factory. All SQL comes from the team-written `sql/queries.sql`, split into named slots and re-read on every request; the Python holds only the English catalog, input validation, and display. A small `Database` interface (real: `MySqlDatabase`; tests: `FakeDatabase`) opens one connection per call.

**Tech Stack:** Python 3.10+, Flask, mysql-connector-python, python-dotenv, pytest. Server-rendered Jinja templates, plain CSS, no JavaScript.

**Spec:** `docs/design.md`

## Global Constraints

- Python 3.10+: no 3.11+ syntax (no `except*`, no PEP 695 generics, no `typing.Self`).
- Runtime dependencies only: `flask`, `mysql-connector-python`, `python-dotenv`. Dev: `pytest`.
- **No SQL in the app's Python.** Every statement the app runs comes from `sql/queries.sql`. Live connector tests (Task 3) may use literal-only SELECTs that touch no tables.
- Parameters go to the connector as a dict, written `%(name)s` in SQL. Exact names: `user_id`, `recipe_id`, `plan_name`, `state`, `state_name`, `month_start`, `month_end`, `order_id`, `date_ordered`, `delivery_date`, `search`.
- Slots: `q1`…`q12`, `insert_order`, `lookup_users`, `lookup_recipes`, `lookup_plans`.
- Never cache results or SQL: re-read `sql/queries.sql` and hit the database on every request.
- `ROW_LIMIT = 200` rows shown; note "Showing the first 200 rows" when cut.
- Display: NULL → `—`; Decimal/float → 2 places with thousands separators; `date` → `YYYY-MM-DD`; `datetime` → `YYYY-MM-DD HH:MM`.
- `.env` is git-ignored. The builder never reads, prints, or commits it; Nikita fills in the password.
- `APP_NAME` defaults to `Meal-Kit Delivery`.
- Run with `python app.py` on `127.0.0.1:5050` (port 5000 is taken by AirPlay on macOS).
- Run tests with `.venv/bin/pytest -q` from `meal-kit-delivery/`.

## Review Focus

1. **A literal `%` in team SQL** (`LIKE 'chick%'`) must behave as it does in Workbench → live test in Task 3; the header of `queries.sql` states the verified rule.
2. **Huge results** (Orders has 500K+ rows on the teammate's machine): the page shows 200 rows, and closing after a partial fetch must not raise "Unread result found" → live test in Task 3.
3. **MySQL down, wrong password, or missing database**: every page still loads, with a status line that says what to fix, never a stack trace → tests in Tasks 3 and 4.
4. **Inputs with quotes or HTML** (`O'Brien <b>`): passed raw as parameters, shown escaped → test in Task 4.
5. **Team SQL naming a parameter the query doesn't provide** (`%(userid)s`): a friendly message listing the available names, not a 500 → test in Task 4.

---

### Task 1: Project scaffold and SQL file reader

**Files:**
- Create: `requirements.txt`, `requirements-dev.txt`, `.gitignore`, `.env.example`, `sql_file.py`, `tests/__init__.py`, `tests/test_sql_file.py`

**Interfaces:**
- Produces:
  - `class SqlFileError(Exception)`
  - `parse_slots(text: str) -> dict[str, str]`: slot name → block text with surrounding whitespace stripped; `""` when the block has only blank lines and `--` comment lines. A slot header is a line matching `^--\s*name:\s*(\w+)\s*$`. Text before the first header is ignored. A repeated name raises `SqlFileError("Slot q3 appears more than once in sql/queries.sql")`.
  - `read_slots(path: Path) -> dict[str, str]`: reads UTF-8 and calls `parse_slots`; a missing file raises `SqlFileError(f"{path} was not found")`.
  - `placeholders(sql: str) -> set[str]`: every `name` in `%(name)s`.

- [ ] **Step 1: Create the scaffold**

`git init` in `meal-kit-delivery/`. `requirements.txt` lists `flask`, `mysql-connector-python`, `python-dotenv`. `requirements-dev.txt` is `-r requirements.txt` plus `pytest`. `.gitignore`: `.venv/`, `.env`, `__pycache__/`, `.pytest_cache/`, `.DS_Store`. `.env.example`:

```
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your-mysql-password
DB_NAME=mealkit
APP_NAME=Meal-Kit Delivery
```

Run: `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`
Expected: installs without errors. If pip returns HTTP 403, use the `imc-package-registries` skill.

- [ ] **Step 2: Write the failing tests**

```python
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

def test_placeholders():
    assert placeholders("WHERE a = %(user_id)s AND b >= %(month_start)s AND c LIKE 'x%'") == {"user_id", "month_start"}
```

- [ ] **Step 3: Run the tests to see them fail**

Run: `.venv/bin/pytest tests/test_sql_file.py -q`
Expected: FAIL (`ModuleNotFoundError: sql_file`)

- [ ] **Step 4: Implement `sql_file.py`** using the interfaces above.

- [ ] **Step 5: Run the tests to see them pass**

Run: `.venv/bin/pytest tests/test_sql_file.py -q`
Expected: 6 passed

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "Add project scaffold and SQL file reader"
```

---

### Task 2: Query catalog, input validation, and the empty SQL file

**Files:**
- Create: `query_catalog.py`, `sql/queries.sql`, `tests/test_query_catalog.py`

**Interfaces:**
- Produces:
  - `InputKind = Literal["user_id", "recipe_id", "plan_name", "state", "month"]`
  - `@dataclass(frozen=True) class QuerySpec: number: int; slot: str; title: str; inputs: tuple[InputKind, ...]`
  - `QUERIES: tuple[QuerySpec, ...]`: the 12 rows of the design's query table. Titles and inputs are copied exactly from it; `slot` is `f"q{number}"`.
  - `get_query(number: int) -> QuerySpec | None`
  - `US_STATES: tuple[tuple[str, str], ...]`: (code, name) for the 50 states plus DC, sorted by name. `DEFAULT_STATE = "IL"`.
  - `INPUT_LABELS: dict[InputKind, str]`: `{"user_id": "User ID", "recipe_id": "Recipe ID", "plan_name": "Plan", "state": "State", "month": "Month"}`
  - `param_names(spec: QuerySpec) -> list[str]`: `month` expands to `month_start, month_end`; `state` expands to `state, state_name`; the others map to themselves.
  - `month_bounds(month: str, today: date) -> tuple[date, date]`: `""` means today's month; `"YYYY-MM"` gives (first day, first day of the next month); anything else raises `ValueError`.
  - `build_params(spec: QuerySpec, form: Mapping[str, str], today: date) -> tuple[dict[str, object], list[str]]`: (params, error messages). Form keys are `user_id`, `recipe_id`, `plan_name`, `state`, `month`; values are stripped. Errors: `"Enter a user ID."`, `"Enter a recipe ID."`, `"Choose a plan."`, `"Choose a state."` (code not in `US_STATES`; a missing state uses `DEFAULT_STATE`), `"Choose a month."`
  - `INSERT_ORDER_PARAMS = ("order_id", "user_id", "recipe_id", "date_ordered", "delivery_date")`
  - `new_order_id() -> str`: `"O"` followed by 12 random digits (`secrets`).
  - `build_order_params(form: Mapping[str, str], today: date, make_id: Callable[[], str]) -> tuple[dict[str, object], list[str]]`. Errors: `"Enter a user ID."`, `"Enter a recipe ID."`, `"Choose a delivery date."` (missing or not ISO), `"The delivery date must be after today."`. Sets `date_ordered = today`.

- [ ] **Step 1: Write the failing tests**

```python
TODAY = date(2026, 12, 3)

def test_twelve_queries_numbered_in_order():
    assert [q.number for q in QUERIES] == list(range(1, 13))
    assert get_query(10).inputs == ("plan_name",)
    assert get_query(13) is None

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
    assert build_params(get_query(3), {"user_id": "O'Brien <b>"}, TODAY)[0] == {"user_id": "O'Brien <b>"}

def test_build_params_bad_month_and_state():
    assert build_params(get_query(5), {"month": "13-2026"}, TODAY)[1] == ["Choose a month."]
    assert build_params(get_query(1), {"state": "ZZ"}, TODAY)[1] == ["Choose a state."]

def test_build_order_params():
    params, errors = build_order_params(
        {"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-10"}, TODAY, lambda: "O000000000001")
    assert errors == []
    assert params == {"order_id": "O000000000001", "user_id": "U1", "recipe_id": "R9",
                      "date_ordered": TODAY, "delivery_date": date(2026, 12, 10)}

def test_order_delivery_must_be_after_today():
    form = {"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-03"}
    assert build_order_params(form, TODAY, new_order_id)[1] == ["The delivery date must be after today."]

def test_new_order_id_shape():
    assert re.fullmatch(r"O\d{12}", new_order_id())
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `.venv/bin/pytest tests/test_query_catalog.py -q`
Expected: FAIL (`ModuleNotFoundError: query_catalog`)

- [ ] **Step 3: Implement `query_catalog.py`** using the interfaces above.

- [ ] **Step 4: Write `sql/queries.sql` with empty slots only — no SQL**

A header comment that explains:
- one statement per slot, under its `-- name:` line
- inputs are written `%(name)s`, and to try a query in Workbench you replace each one with a value
- column aliases become the table headers (`AS "Meal kit"`)
- the `%` rule (filled in by Task 3 after the live check)

Then, for each slot in the order `q1`…`q12`, `insert_order`, `lookup_plans`, `lookup_users`, `lookup_recipes`, a `-- name:` line followed by one comment line. For `q1`–`q12`, that line is the query's title and its `param_names`. For the others:
- `insert_order`: `INSERT_ORDER_PARAMS`
- `lookup_plans`: "no inputs; first column = plan name"
- `lookup_users` / `lookup_recipes`: "input %(search)s; first column = ID, second = name"

- [ ] **Step 5: Run the tests to see them pass**

Run: `.venv/bin/pytest -q`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "Add query catalog, input validation, and empty SQL slots"
```

---

### Task 3: MySQL access layer

**Files:**
- Create: `db.py`, `tests/test_db.py`, `tests/test_mysql_live.py`
- Modify: `sql/queries.sql` (the `%` rule line in the header)

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class DbSettings: host: str; port: int; user: str; password: str; database: str`
    - `DbSettings.from_env(env: Mapping[str, str]) -> DbSettings`: reads `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`. Defaults: `127.0.0.1`, `3306`, `root`, `""`, `mealkit`.
    - `describe() -> str`: `"mealkit on 127.0.0.1:3306"`. Never includes the password.
  - `@dataclass(frozen=True) class QueryResult: columns: list[str]; rows: list[tuple]; truncated: bool; elapsed_ms: float`
  - `@dataclass(frozen=True) class ConnectionStatus: ok: bool; message: str`
  - `class DatabaseError(Exception)`: `str()` is a message a person can act on.
  - `class Database(Protocol)`:
    - `status() -> ConnectionStatus`
    - `select(sql: str, params: dict[str, object], limit: int) -> QueryResult`
    - `insert(sql: str, params: dict[str, object]) -> int` (rowcount)
  - `class MySqlDatabase(settings: DbSettings)` implements `Database`. Each call opens `mysql.connector.connect(..., connection_timeout=5, consume_results=True)` and closes it. `select` uses `fetchmany(limit + 1)` to set `truncated` and keeps `limit` rows. `insert` commits, and rolls back on error.
  - `friendly_error(err: mysql.connector.Error, settings: DbSettings) -> str`:
    - 2003 → `"Can't reach MySQL at {host}:{port}. Is the MySQL server running?"`
    - 1045 → `"MySQL rejected the user name or password in .env."`
    - 1049 → `"Database '{database}' doesn't exist yet. Create it, or fix DB_NAME in .env."`
    - otherwise → `f"MySQL error {err.errno}: {err.msg}"`
  - Status OK message: `f"Connected to {settings.describe()}"`.

- [ ] **Step 1: Write the failing unit tests** (`tests/test_db.py`, no server needed)

```python
def test_settings_defaults_and_describe():
    s = DbSettings.from_env({"DB_PASSWORD": "secret"})
    assert (s.host, s.port, s.user, s.database) == ("127.0.0.1", 3306, "root", "mealkit")
    assert "secret" not in s.describe()

def test_friendly_errors():
    s = DbSettings.from_env({})
    assert "Is the MySQL server running?" in friendly_error(mysql.connector.Error(errno=2003, msg="x"), s)
    assert "user name or password" in friendly_error(mysql.connector.Error(errno=1045, msg="x"), s)
    assert "'mealkit' doesn't exist yet" in friendly_error(mysql.connector.Error(errno=1049, msg="x"), s)

def test_status_when_server_unreachable():
    s = DbSettings("127.0.0.1", 1, "root", "", "mealkit")   # nothing listens on port 1
    status = MySqlDatabase(s).status()
    assert not status.ok and "Is the MySQL server running?" in status.message
```

- [ ] **Step 2: Run them to see them fail, then implement `db.py`, then run them to see them pass**

Run: `.venv/bin/pytest tests/test_db.py -q`
Expected: FAIL first (module missing), then 3 passed

- [ ] **Step 3: Write the live tests** (`tests/test_mysql_live.py`)

Skip the module unless `MEALKIT_LIVE_DB=1`. Settings come from `.env` through `load_dotenv` + `DbSettings.from_env(os.environ)`, so the test never sees the password as a literal. Use only literal SELECTs:

```python
def test_status_ok(db):
    assert db.status().ok

def test_named_params_and_literal_percent(db):
    r = db.select("SELECT %(x)s AS x, 'chicken' LIKE 'chick%' AS pct", {"x": "O'Brien"}, 10)
    assert r.rows == [("O'Brien", 1)]

def test_partial_fetch_closes_cleanly(db):
    sql = "WITH RECURSIVE n AS (SELECT 1 AS i UNION ALL SELECT i + 1 FROM n WHERE i < 1000) SELECT i FROM n"
    r = db.select(sql, {}, 200)
    assert len(r.rows) == 200 and r.truncated

def test_unknown_column_is_database_error(db):
    with pytest.raises(DatabaseError, match="MySQL error 1054"):
        db.select("SELECT no_such_column", {}, 10)
```

- [ ] **Step 4: Nikita creates `.env`**

Ask Nikita to copy `.env.example` to `.env` and fill in her MySQL password. If no database exists yet, she creates an empty one in Workbench, named to match `DB_NAME`. Don't open `.env`.

- [ ] **Step 5: Run the live tests**

Run: `MEALKIT_LIVE_DB=1 .venv/bin/pytest tests/test_mysql_live.py -q`
Expected: 4 passed.

If `test_named_params_and_literal_percent` fails, rerun it with `'chick%%'` and use the form that passes. If `test_partial_fetch_closes_cleanly` fails with "Unread result found", fix `MySqlDatabase.select` (for example, close the cursor inside `try` and always close the connection) until it passes.

- [ ] **Step 6: Write the verified `%` rule into the `queries.sql` header**

Either "write `%` as usual" or "write `%%`". If it differs from `docs/design.md`, update that line of the design too.

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "Add MySQL access layer with live connector checks"
```

---

### Task 4: Query page

**Files:**
- Create: `app.py`, `templates/base.html`, `templates/index.html`, `static/style.css`, `tests/conftest.py`, `tests/test_app_queries.py`

**Interfaces:**
- Consumes: `read_slots`, `placeholders`, `SqlFileError` (Task 1). `QUERIES`, `get_query`, `param_names`, `build_params`, `INPUT_LABELS`, `US_STATES`, `new_order_id` (Task 2). `Database`, `MySqlDatabase`, `DbSettings`, `QueryResult`, `ConnectionStatus`, `DatabaseError` (Task 3).
- Produces:
  - `ROW_LIMIT = 200`
  - `create_app(db: Database | None = None, sql_path: Path | None = None, today: Callable[[], date] = date.today, make_order_id: Callable[[], str] = new_order_id) -> Flask`. With no `db`, it calls `load_dotenv()` and builds `MySqlDatabase(DbSettings.from_env(os.environ))`. `sql_path` defaults to `sql/queries.sql` next to `app.py`. `APP_NAME` comes from the environment.
  - `format_cell(value: object) -> str`, registered as the Jinja filter `cell`.
  - `if __name__ == "__main__": create_app().run(host="127.0.0.1", port=5050, debug=True)`
  - Route `GET /`, endpoint `index`. Query string: `q`, inputs (`user_id`, `recipe_id`, `plan_name`, `state`, `month`), and `run=1` when Run was pressed.
  - `tests/conftest.py`:
    - `FakeDatabase(status=ConnectionStatus(True, "Connected to mealkit on 127.0.0.1:3306"), result=QueryResult([], [], False, 0.0), error=None)`.
      - `select` and `insert` raise `error` if it is set; otherwise `select` returns `result` and `insert` returns 1.
      - Each `select` / `insert` appends `(method, sql, params, limit)` to `.calls`, with `limit=None` for insert. `status()` is not recorded.
    - Fixture `write_sql` returns a function that writes a dict of slots to `tmp_path / "queries.sql"` (as `-- name:` blocks) and returns that path. Calling it again overwrites the same file.
    - Fixture `make_client` returns a function `(db, slots)` that builds `create_app(db=db, sql_path=write_sql(slots), today=lambda: date(2026, 12, 3), make_order_id=lambda: "O000000000001")` and returns its `test_client()`.

Page behavior (from the design's Pages and Results sections):
- **Header:** the app name, the "Run a query" and "Place an order" links, and the connection status line (green when OK, red with the message when not).
- **Welcome text:** a one-paragraph draft about tracking customers, plans, payments, recipes and ingredients, and the orders the distribution centers pack. The team will edit it.
- **Left side:** the numbered list of `QUERIES` as links `/?q=N`. The selected one is highlighted.
- **Right side:** the selected query's title and its inputs, in a GET form with a hidden `q` and a Run button `name="run" value="1"`.
  - `state` is a `<select>` over `US_STATES`.
  - `month` is `<input type="month">`, defaulting to the current month.
  - The others are text inputs, labelled with `INPUT_LABELS`.
- **Empty slot:** "Not written yet" plus that query's `param_names`, and no Run button.
- **Run, in this order:**
  1. `build_params` errors are listed and nothing runs.
  2. If `placeholders(sql) - set(params)` is not empty, show `"This query's SQL uses %(userid)s, but this page only provides: user_id."` and nothing runs.
  3. Otherwise call `db.select(sql, params, ROW_LIMIT)`.
  4. Show the result table, then `f"{len(rows)} rows · {elapsed_ms:.0f} ms"`, plus `"Showing the first 200 rows"` when `truncated`.
- **Errors:** a `DatabaseError` or `SqlFileError` appears in a red box, and the page still returns 200.
- **Show SQL:** a `<details><summary>Show SQL</summary><pre>` with the slot's SQL, whenever the slot is written.
- **Bad `q`:** `q` that isn't a number, or is out of range, shows the page with nothing selected.

- [ ] **Step 1: Write the failing tests**

```python
def test_home_lists_all_queries_and_status(make_client):
    page = make_client(FakeDatabase(), {}).get("/").get_data(as_text=True)
    assert "Meal-Kit Delivery" in page and "Connected to" in page
    assert all(q.title in page for q in QUERIES)

def test_bad_status_still_renders(make_client):
    db = FakeDatabase(status=ConnectionStatus(False, "MySQL rejected the user name or password in .env."))
    resp = make_client(db, {}).get("/")
    assert resp.status_code == 200 and "rejected the user name" in resp.get_data(as_text=True)

def test_empty_slot_shows_not_written(make_client):
    page = make_client(FakeDatabase(), {}).get("/?q=3").get_data(as_text=True)
    assert "Not written yet" in page and "user_id" in page

def test_run_shows_table_and_passes_raw_params(make_client):
    db = FakeDatabase(result=QueryResult(["Meal kit", "Calories"], [("Lemon chicken", Decimal("640.5"))], False, 12.0))
    page = make_client(db, {"q3": "SELECT ... %(user_id)s"}).get(
        "/", query_string={"q": 3, "run": 1, "user_id": "O'Brien <b>"}).get_data(as_text=True)
    assert db.calls[-1] == ("select", "SELECT ... %(user_id)s", {"user_id": "O'Brien <b>"}, 200)
    assert "Lemon chicken" in page and "640.50" in page and "O&#39;Brien &lt;b&gt;" in page

def test_missing_input_does_not_run(make_client):
    db = FakeDatabase()
    page = make_client(db, {"q3": "SELECT %(user_id)s"}).get("/?q=3&run=1").get_data(as_text=True)
    assert "Enter a user ID." in page and not [c for c in db.calls if c[0] == "select"]

def test_unknown_placeholder_is_explained(make_client):
    db = FakeDatabase()
    page = make_client(db, {"q3": "SELECT %(userid)s"}).get("/?q=3&run=1&user_id=U1").get_data(as_text=True)
    assert "%(userid)s" in page and "only provides: user_id" in page

def test_truncated_note_and_db_error(make_client):
    db = FakeDatabase(result=QueryResult(["n"], [(1,)] * 200, True, 5.0))
    assert "Showing the first 200 rows" in make_client(db, {"q7": "SELECT 1"}).get("/?q=7&run=1").get_data(as_text=True)
    db = FakeDatabase(error=DatabaseError("MySQL error 1054: Unknown column"))
    assert "Unknown column" in make_client(db, {"q7": "SELECT 1"}).get("/?q=7&run=1").get_data(as_text=True)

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
    assert [c[1] for c in db.calls] == ["SELECT 'old'", "SELECT 'new'"]

def test_show_sql_and_bad_q(make_client):
    client = make_client(FakeDatabase(), {"q7": "SELECT 'seven'"})
    assert "Show SQL" in client.get("/?q=7").get_data(as_text=True)
    assert client.get("/?q=99").status_code == 200 and client.get("/?q=abc").status_code == 200

def test_format_cell():
    assert [format_cell(v) for v in (None, Decimal("1234.5"), 7, date(2026, 1, 2), datetime(2026, 1, 2, 9, 5), "x")] == \
           ["—", "1,234.50", "7", "2026-01-02", "2026-01-02 09:05", "x"]
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `.venv/bin/pytest tests/test_app_queries.py -q`
Expected: FAIL (`ModuleNotFoundError: app`)

- [ ] **Step 3: Implement `app.py`, the templates, and `style.css`** as described above.

- [ ] **Step 4: Run all the tests to see them pass**

Run: `.venv/bin/pytest -q`
Expected: all pass (live tests skipped)

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "Add query page"
```

---

### Task 5: Place an order page

**Files:**
- Create: `templates/order.html`, `tests/test_app_order.py`
- Modify: `app.py` (add the route)

**Interfaces:**
- Consumes: `build_order_params`, `INSERT_ORDER_PARAMS` (Task 2); `Database.insert`, `DatabaseError` (Task 3); `create_app` and its `make_order_id` argument, `FakeDatabase` (Task 4).
- Produces: route `GET, POST /order`, endpoint `order`.

The page works like this:
- **Form:** user ID, recipe ID, and delivery date (`<input type="date">` with `min` set to tomorrow).
- **Empty `insert_order` slot:** "Not written yet" plus `INSERT_ORDER_PARAMS`, and no submit button.
- **On POST, in this order:**
  1. If `build_order_params` returns errors, list them, keep the typed values, and insert nothing.
  2. Apply the same placeholder check as Task 4.
  3. Call `db.insert`.
  4. On success, show "Order placed" with the order ID, user, recipe and delivery date, and a link to `url_for("index", q=2, user_id=..., run=1)`.
  5. On `DatabaseError`, show the message and keep the typed values.

- [ ] **Step 1: Write the failing tests**

```python
def test_order_form_renders(make_client):
    page = make_client(FakeDatabase(), {"insert_order": "INSERT ..."}).get("/order").get_data(as_text=True)
    assert 'name="user_id"' in page and 'name="recipe_id"' in page and 'type="date"' in page

def test_place_order_success(make_client):
    db = FakeDatabase()
    client = make_client(db, {"insert_order": "INSERT %(order_id)s %(user_id)s %(recipe_id)s %(date_ordered)s %(delivery_date)s"})
    page = client.post("/order", data={"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-10"}).get_data(as_text=True)
    assert db.calls[-1][0] == "insert" and db.calls[-1][2]["order_id"] == "O000000000001"
    assert "Order placed" in page and "/?q=2&amp;user_id=U1&amp;run=1" in page

def test_order_rejects_today_and_keeps_values(make_client):
    db = FakeDatabase()
    page = make_client(db, {"insert_order": "INSERT ..."}).post(
        "/order", data={"user_id": "U1", "recipe_id": "R9", "delivery_date": "2026-12-03"}).get_data(as_text=True)
    assert "must be after today" in page and 'value="U1"' in page and not [c for c in db.calls if c[0] == "insert"]

def test_order_db_error_shown(make_client):
    db = FakeDatabase(error=DatabaseError("MySQL error 1452: Cannot add or update a child row"))
    page = make_client(db, {"insert_order": "INSERT ..."}).post(
        "/order", data={"user_id": "nobody", "recipe_id": "R9", "delivery_date": "2026-12-10"}).get_data(as_text=True)
    assert "1452" in page

def test_order_slot_empty(make_client):
    assert "Not written yet" in make_client(FakeDatabase(), {}).get("/order").get_data(as_text=True)
```

- [ ] **Step 2: Run them to see them fail, implement, then run all the tests to see them pass**

Run: `.venv/bin/pytest -q`
Expected: FAIL first (404 on `/order`), then all pass

- [ ] **Step 3: Commit**

```bash
git add -A && git commit -m "Add place-an-order page"
```

---

### Task 6: Optional lookups (plan dropdown, find a user or recipe by name)

**Files:**
- Create: `tests/test_app_lookups.py`
- Modify: `app.py`, `templates/index.html`, `templates/order.html`

**Interfaces:**
- Consumes: `create_app`, `FakeDatabase` (Task 4); the order route (Task 5).
- Produces:
  - `LOOKUP_LIMIT = 20` (plans use 100).
  - Query-string fields `find_user` and `find_recipe`, read on both pages. On `/order` they are submitted with GET.

The lookups work like this:
- **Plan dropdown:** when `lookup_plans` is written and `plan_name` is one of the query's inputs, `plan_name` becomes a `<select>`. Its options are the first column of `db.select(lookup_plans, {}, 100)`. If the slot is empty or the lookup fails, it stays a text box.
- **Find by name:** when `lookup_users` (or `lookup_recipes`) is written and that ID is one of the inputs, a small "Find by name" search box appears next to the ID box.
  - A non-empty search runs `db.select(slot, {"search": term}, 20)`.
  - Each result is shown as a link that reloads the page with the ID filled in, keeping the other inputs. The link text is the first column, plus "— second column" when there is one.
  - "No matches" when the result is empty. A failed lookup shows its message and the ID box still works.

- [ ] **Step 1: Write the failing tests**

```python
def test_plan_dropdown_from_lookup(make_client):
    db = FakeDatabase(result=QueryResult(["name"], [("Family Plan",), ("Solo",)], False, 1.0))
    page = make_client(db, {"q10": "SELECT %(plan_name)s", "lookup_plans": "SELECT name"}).get("/?q=10").get_data(as_text=True)
    assert '<select name="plan_name"' in page and "Family Plan" in page

def test_plan_text_box_without_lookup(make_client):
    page = make_client(FakeDatabase(), {"q10": "SELECT %(plan_name)s"}).get("/?q=10").get_data(as_text=True)
    assert 'name="plan_name"' in page and '<select name="plan_name"' not in page

def test_find_user_by_name(make_client):
    db = FakeDatabase(result=QueryResult(["userID", "name"], [("U7", "Ada Lovelace")], False, 1.0))
    page = make_client(db, {"q3": "SELECT %(user_id)s", "lookup_users": "SELECT %(search)s"}).get(
        "/?q=3&find_user=ada").get_data(as_text=True)
    assert db.calls[-1][1:] == ("SELECT %(search)s", {"search": "ada"}, 20)
    assert "U7 — Ada Lovelace" in page and "user_id=U7" in page

def test_no_search_box_without_lookup(make_client):
    page = make_client(FakeDatabase(), {"q3": "SELECT %(user_id)s"}).get("/?q=3").get_data(as_text=True)
    assert 'name="find_user"' not in page

def test_find_recipe_on_order_page(make_client):
    db = FakeDatabase(result=QueryResult(["recipeID", "name"], [("R9", "Lemon chicken")], False, 1.0))
    page = make_client(db, {"insert_order": "INSERT ...", "lookup_recipes": "SELECT %(search)s"}).get(
        "/order?find_recipe=lemon").get_data(as_text=True)
    assert "R9 — Lemon chicken" in page
```

- [ ] **Step 2: Run them to see them fail, implement, then run all the tests to see them pass**

Run: `.venv/bin/pytest -q`
Expected: FAIL first, then all pass

- [ ] **Step 3: Commit**

```bash
git add -A && git commit -m "Add optional plan, user and recipe lookups"
```

---

### Task 7: README and end-to-end check

**Files:**
- Create: `README.md`
- Create, outside the repo: `/Users/nbasu/src/mpcs/53001/.claude/launch.json` (preview config: `.venv/bin/python app.py`, port 5050, `cwd` = `meal-kit-delivery`)

- [ ] **Step 1: Write `README.md`**

It covers:
- **What it is:** one paragraph.
- **AI disclosure:** "The web app (pages, forms, and the Python that runs the team's queries and shows results) was built with AI assistance, as Step 3 allows for the user interface. The schema, the data loader, and every SQL statement in `sql/queries.sql` are the team's own work."
- **Setup for macOS and Windows:**
  - Python 3.10+ and a running MySQL.
  - `python -m venv .venv`, activate it, and `pip install -r requirements.txt`.
  - Copy `.env.example` to `.env` and fill it in.
  - Run `python app.py` and open `http://127.0.0.1:5050`.
- **Writing the SQL:** the slot format, the parameter table (slot → parameter names), the verified `%` rule, aliases becoming headers, trying a query in Workbench, and that edits show up without a restart.
- **Troubleshooting:** the three status messages from Task 3 and what to do about each.
- **Running tests:** `pip install -r requirements-dev.txt`, `pytest -q`, and the `MEALKIT_LIVE_DB=1` live tests.

- [ ] **Step 2: Run the full test suite, including the live tests**

Run: `.venv/bin/pytest -q && MEALKIT_LIVE_DB=1 .venv/bin/pytest tests/test_mysql_live.py -q`
Expected: all pass

- [ ] **Step 3: Check it in the browser against Nikita's local MySQL**

Start the app with `preview_start`.
- Confirm the status line shows "Connected to …".
- Confirm all 12 queries are listed and each one shows "Not written yet" with its parameter names.
- Confirm `/order` shows "Not written yet".
- Take a screenshot.

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "Add README with setup, SQL guide and AI disclosure"
```
