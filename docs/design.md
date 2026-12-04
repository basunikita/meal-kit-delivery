# Meal-Kit Delivery — Step 3 GUI design

Date: 2026-12-03 · Owner of this part: Nikita · Status: draft for approval

## Intent

Step 3, part C of the MPCS 53001 final project: a Python application with an
interactive GUI that lets a user pick one of the team's queries, give it any
inputs it needs, run it live against the team's MySQL database, and read the
results. Nikita owns the GUI; teammates own the schema (part A) and the data
loader (part B).

The app is a website that runs locally (`localhost`). It goes into a GitHub repo
that a teammate clones and points at her own MySQL, which holds the full dataset
(Orders will have 500K+ rows). It is demoed in class on the team's laptops and
used to take the output screenshots for the Step 3 PDF.

## Goals

Straight from the Step 3 handout (items 1–7 and the notes after them):

1. Show the application's name and a short welcome message describing the
   database's goal.
2. List the supported queries in plain English (no SQL, no relational algebra).
3. Let the user pick a query.
4. Ask for that query's inputs (a user, a plan name, a recipe, a month…).
5. Run it when the user presses a button.
6. Show the result in a readable, organized table.
7. Let the user pick another query and repeat.
8. Let the user insert a new record into at least one main table.
9. Hit the database on every run — never cache or reuse results.
10. Work on any teammate's machine by editing one config file.

## Non-goals

- Updating or deleting records (the handout allows leaving these out).
- Logins, accounts, or more than one person using it at once.
- Hosting it on the internet.
- Creating the schema (part A) or loading the data (part B).
- Writing the graded SQL (see the integrity constraint below).

## Anti-goals (failure even if it "works")

- **AI-written SQL in the graded work.** Step 3 allows generative AI only for
  generating data and designing the UI. The queries are graded ("quality of the
  queries") and pasted into the PDF, so every SQL statement the app runs is
  written by the team, in one file. The Python code contains no SQL at all.
  Nikita's reading, which this design follows: the whole web app — pages,
  forms, and the Python that passes inputs to the team's SQL and shows results
  — is the user interface, so it may be built with AI help. The schema, the
  data loader and every SQL statement stay the team's own work. The README
  says which parts were built with AI help, and Nikita may confirm this
  reading with a TA.
- Database credentials committed to GitHub.
- A query that returns hundreds of thousands of rows hanging or crashing the page.
- The user typing SQL into the GUI (the handout forbids it).

## Constraints

- **Python or Java** (handout, part C). Python, with `mysql-connector-python` —
  the connector the course's Python tutorial teaches.
- MySQL 26.10 runs on Nikita's Mac (official installer, `/usr/local/mysql`, not
  on PATH). Her database is currently empty; the teammate's has all the data.
- Python 3.14 on Nikita's Mac; the teammate's version is unknown → support
  Python 3.10+.
- Table and column names follow the Step 2 relational schema (Users, Orders,
  Payment, Plan, Subscription, Recipe, Food_Item, Distribution_Center, Employee,
  Dietary_Restriction, User_Restriction, Excludes, Contains, Available). The
  final names come from the team's CREATE TABLE script; the app doesn't depend
  on them because all SQL lives in the team's file.

## Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| **Flask** + server-rendered HTML templates | One Python app, two libraries, every piece easy to explain at the demo; a bit more code than Streamlit (HTML templates). | **Picked** |
| Streamlit | Least code and a decent default look, but re-runs the whole script on every click, gives little layout control, heavier install. | Rejected |
| Next.js front end + Python API | Richer UI, but two languages, two servers, Node and Python setup for the teammate. Next.js alone would break the "Python or Java" rule. | Rejected (raised by Nikita, discussed) |
| Desktop GUI (Tkinter, PySimpleGUI) | Allowed by the handout, but the team asked for a website. | Rejected |

## Design

### Pages

```
┌───────────────────────────────────────────────────────────────────────┐
│  Meal-Kit Delivery                        [ Run a query ] [ Place an order ] │
│  Welcome text: what the database tracks and who it's for.  ● Connected to   │
│                                                              mealkit@localhost│
├──────────────────────────────┬────────────────────────────────────────┤
│  Choose a query              │  3. Meals a user can order based on     │
│                              │     their dietary restrictions          │
│   1. Most ordered meal kit…  │                                         │
│   2. Meal kits a user has…   │  User ID  [ U00042        ]             │
│ ▸ 3. Meals a user can order… │                                         │
│   4. …                       │  [ Run query ]           [ Show SQL ]   │
│   …                          │                                         │
│  12. Nutrition a user…       │  ┌ recipe ─────────┬ calories ┬ … ┐     │
│                              │  │ Lemon chicken    │ 640      │   │     │
│                              │  └──────────────────┴──────────┴───┘     │
│                              │  42 rows · 31 ms                        │
└──────────────────────────────┴────────────────────────────────────────┘
```

- **Home / Run a query** (`/`): header with app name, welcome message, and a
  connection status line (database name and host, or the error with a hint —
  helps the teammate debug setup). Left: the numbered list of queries in plain
  English; the selected one is highlighted. Right: the selected query's title,
  its input fields, a Run button, and — after running — the results.
- **Place an order** (`/order`): the insert form (below).

Picking a query is a plain link (`/?q=3`). Running it submits a GET form
(`/?q=3&user_id=U00042`), so the back button works and the URL can be
bookmarked for the demo. No JavaScript is required. *(Builder's call: no JS.)*

### The query list (UI side, written in Python)

English titles come from the Step 2 PDF. Inputs are the GUI's proposal; the
team's SQL decides whether to use each one.

| # | Title shown to the user | Inputs the GUI collects → parameter names |
|---|---|---|
| 1 | The most ordered meal kit from users in a state | State, dropdown, default Illinois → `state` (code, `IL`) and `state_name` (`Illinois`) |
| 2 | The number of meal kits a user has left to order this month | User → `user_id`; Month → `month_start`, `month_end` |
| 3 | The meals a user can order based on their dietary restrictions | User → `user_id` |
| 4 | The meals a user can order based on their distribution center | User → `user_id` |
| 5 | The users who have not paid for this month | Month → `month_start`, `month_end` |
| 6 | The total carbs, fats, protein, sugars, and fiber in a recipe | Recipe → `recipe_id` |
| 7 | The number of each meal each employee has packed, most first | none |
| 8 | The meals a user has not tried yet | User → `user_id` |
| 9 | The total amount each distribution center made this month | Month → `month_start`, `month_end` |
| 10 | The names of the users on a plan | Plan, dropdown → `plan_name` |
| 11 | The revenue each plan brings in each month and in total | none |
| 12 | The calories, carbs, fats, protein, sugars, and fiber a user consumed this month | User → `user_id`; Month → `month_start`, `month_end` |

- **Month**: a month picker defaulting to the current month. Because generated
  data may not reach today's month, the GUI lets the user choose. It passes the
  first day of the month and the first day of the next month as DATEs, so SQL
  can filter `>= %(month_start)s AND < %(month_end)s`. *(Proposal: the team may
  ignore these and use `CURDATE()` instead.)*
- **State** for query 1: Step 2 says Illinois; the GUI offers a dropdown with
  Illinois preselected. US state list is hard-coded in Python (no SQL needed).
  *(Proposal: the team's SQL may hard-code Illinois and ignore `state`.)*
- **User**: a text box for the user ID, not a dropdown — there will be too many
  users to list. If the team writes the optional `lookup_users` SQL (below), the
  page also offers a "find a user by name" search that fills the box.
- **Recipe**: same pattern — ID text box, plus optional `lookup_recipes` search.
- **Plan**: a dropdown filled by the optional `lookup_plans` SQL; falls back to
  a text box if that SQL isn't written.

### The SQL file (team-written)

All SQL lives in `sql/queries.sql`, one block per named slot:

```sql
-- name: q3
SELECT ...
FROM Users u
...
WHERE u.userID = %(user_id)s;
```

- The app splits the file on `-- name:` lines. Anything after the name line,
  up to the next one, is the statement.
- Slots: `q1`…`q12`, `insert_order`, and the optional lookups `lookup_users`,
  `lookup_recipes`, `lookup_plans`.
- Inputs arrive as named parameters `%(user_id)s` — the dictionary form of the
  `%s` placeholders in the course tutorial. The connector fills them in safely.
- A literal `%` in SQL (`LIKE 'chick%'`, `DATE_FORMAT(d, '%Y-%m')`) is written
  as usual and never doubled: `%%` reaches MySQL unchanged. Checked against
  MySQL with the connector's C extension, with and without inputs. The file's
  header comment says so.
- To try a query in Workbench, replace each `%(name)s` with a value.
- Column aliases become the table headers in the GUI (`AS "Meal kit"`).
- **Empty or missing slot:** the GUI shows the query in the list as usual, and
  in place of results shows "Not written yet" plus the parameter names that
  slot will receive. The app runs from day one, before any SQL exists.
- The file is read on every run, so edits show up without restarting the app.
- The repo ships `sql/queries.sql` containing only the header comment and the
  empty named slots — no SQL.

### Insert: Place an order

Why Orders: a new order shows up straight away in queries 1, 2, 7, 8 and 12, so
the demo can place an order and then watch "meal kits left this month" drop.
*(Proposal: if the team prefers, Users — a sign-up form — is the fallback.)*

- Form fields: user ID, recipe ID (with the same optional search as above),
  delivery date (date picker, must be after today).
- Parameters passed to the team's `insert_order` SQL: `user_id`, `recipe_id`,
  `delivery_date`, `date_ordered` (today), and `order_id` — a fresh unique ID
  the app generates (e.g. `O` + 12 random digits) in case the schema uses
  string IDs without AUTO_INCREMENT. The team's SQL may ignore `order_id`.
- The form does not ask for the packing employee: a customer placing an order
  wouldn't know it. The team's SQL and schema decide (nullable until packed,
  or chosen in SQL).
- On success: commit, show "Order placed" with the values, and a link that
  runs query 2 for that user. On failure (e.g. unknown user ID → foreign-key
  error): show the database's message in plain words; nothing is committed.

### Results

- Headers come from the result's column names.
- At most 200 rows are shown (`fetchmany(201)` to know if there are more; the
  rest are never pulled into Python). Shows "Showing the first 200 rows" when
  cut. The limit lives in one setting.
- Under the table: row count and how long the query took.
- Decimals shown to 2 places; NULL shown as "—"; dates as YYYY-MM-DD.
- Errors (bad column name, syntax error, connection lost) appear in a red box
  under the query with MySQL's message — useful while the team writes SQL.
- **Show SQL** toggle: reveals the team's SQL for that query above the results,
  so one screenshot holds both the SQL and its output for the PDF.

### Configuration and running

- `.env` (git-ignored) holds `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`,
  `DB_NAME`, and `APP_NAME`; `.env.example` is committed with placeholders.
- One new connection per request, closed when done (as in the tutorial); no
  connection pool — one user at a time.
- Dependencies (`requirements.txt`): `flask`, `mysql-connector-python`,
  `python-dotenv`. Tests add `pytest`.
- README covers macOS and Windows: create a virtualenv, install, copy
  `.env.example` to `.env`, fill in the password, run `python app.py`,
  open `http://127.0.0.1:5050` (port 5000 is taken by AirPlay on macOS).

### Repo layout

```
meal-kit-delivery/
  app.py               Flask routes
  db.py                connection from .env, run a named query, insert
  query_catalog.py     the 12 queries' English titles and their inputs
  sql_file.py          reads and splits sql/queries.sql
  sql/queries.sql      TEAM-WRITTEN SQL (shipped as empty slots)
  templates/           base.html, index.html, order.html
  static/style.css
  tests/               pytest: SQL-file parsing, month bounds, routes with a fake DB
  .env.example  .gitignore  requirements.txt  README.md
  docs/design.md       this file
```

Teammates can add their own folders (e.g. `schema/`, `loader/`) beside it.

### Testing

- Automated: parsing of `queries.sql` (named slots, empty slots),
  month-bound calculation, and the pages rendered against a fake database
  (results, empty slot, DB error, row cap, insert success and failure).
- End to end on Nikita's Mac: connection status works against her empty
  database now. Full runs need the team's CREATE TABLE script on her MySQL;
  then a small generated sample dataset (an allowed AI use) can be loaded for
  local testing. That sample data is a follow-up, not part of this build.

## Left to the builder

The page styling, the exact welcome text (a draft the team will edit), names of
files and functions, and error-message wording.

## Open for the team

- The app's name (defaults to "Meal-Kit Delivery", set in `.env`).
- Whether queries 1, 2, 5, 9, 12 use the `state` / month parameters.
- How `insert_order` assigns the order ID and the packing employee.
