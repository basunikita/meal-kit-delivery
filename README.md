# Meal-Kit Delivery

The web interface for our MPCS 53001 final project (Step 3, part C). It lists the
questions our meal-kit database can answer in plain English, lets you pick one and
fill in its inputs, runs it live against MySQL, and shows the results as a table.
It can also place a new order.

Team: Nikita Basu, Claudea Jennefer, Enrique Zepeda.

## How it was built

The syllabus rule on generative AI:

> You may use generative AI tools only to:
> - Generate the data (or to help write a data-generation script) for fields/attributes that your real dataset does not cover
> - Design your user interface (web-based or desktop based)

The web app (the pages, the forms, and the Python that runs the team's queries and
shows their results) was built with AI assistance. So was the data-generation
script, `data_gen/generate_data.py`, which makes the random data for the tables our
real datasets don't cover.

## What you need

- Python 3.10 to 3.14 (not 3.15 yet: the MySQL connector we use crashes on it)
- MySQL running on your computer, with our database created and loaded

## Set up (once)

macOS / Linux:

```bash
cd meal-kit-delivery
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Windows (PowerShell):

```powershell
cd meal-kit-delivery
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Then open `.env` and fill in your own MySQL details:

| Setting | What to put |
|---|---|
| `DB_HOST`, `DB_PORT` | Leave as `127.0.0.1` and `3306` unless you changed MySQL's defaults |
| `DB_USER`, `DB_PASSWORD` | Your MySQL login (often `root` and the password you chose when installing MySQL) |
| `DB_NAME` | The database our CREATE TABLE script made |
| `APP_NAME` | The name shown at the top of every page |

`.env` is ignored by git, so your password never ends up on GitHub.

## Generating the data

One script makes all the random data: `data_gen/generate_data.py`. It writes one
CSV per table to `data/generated/`.

**Step 1. Set up Python (once).** Follow [Set up (once)](#set-up-once) above, then
activate the virtualenv:

```bash
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
```

**Step 2. Add the real data (when it's ready).** Copy the three real CSVs into
`data/real/`, named exactly:

```
data/real/recipe.csv
data/real/food_item.csv
data/real/contains.csv
```

[`data/real/README.md`](data/real/README.md) lists the columns each file needs.
Skip this step if they're not ready yet. See the note below.

**Step 3. Run the generator.**

```bash
python data_gen/generate_data.py
```

It takes about 10 seconds and lists every file it wrote:

```
Writing to .../data/generated:
  distribution_center.csv            8 rows
  employee.csv                     158 rows
  ...
  orders.csv                   584,367 rows
```

That's it. Your CSVs are in `data/generated/`, ready to load into MySQL.

**Without the real data (Step 2 skipped):** the script still makes 8 of the 11
tables and prints `skipped: needs the real data` for `orders.csv`, `available.csv`
and `excludes.csv`, because they point at real recipe and food item IDs. Add the
real CSVs later and run Step 3 again to get all 11. The other 8 come out exactly
the same, so nothing else changes.

Good to know:

- **Everyone gets the same data.** The random seed is fixed, so running it on any
  computer gives identical files.
- **Rerun it any time.** It overwrites `data/generated/` each time.
- **Don't commit the output.** `data/generated/` is ignored by git; teammates run
  the script instead.
- **Options:** `python data_gen/generate_data.py --help` shows them (number of
  users, dates, seed).

### What it makes

| File | Rows (approx.) | Notes |
|---|---|---|
| `distribution_center.csv` | 8 | One in Illinois (Chicago) |
| `employee.csv` | ~150 | 14–24 per center |
| `plan.csv` | 4 | Solo, Couple, Family, Family Plus (8–30 meals a month) |
| `users.csv` | 6,000 | About 20% in Illinois; served by the center for their state |
| `dietary_restriction.csv` | 8 | Vegetarian, Vegan, Pescatarian, Gluten-, Dairy-, Nut-, Shellfish-, Egg-Free |
| `user_restriction.csv` | ~2,400 | Most users have none |
| `excludes.csv` * | depends on Food_Item | Keyword rules on food names, e.g. "beef" is excluded for Vegetarian |
| `available.csv` * | ~70% of recipes × centers | Every recipe is on at least one center's menu |
| `subscription.csv` | ~8,500 | One plan at a time; switching plans ends the old subscription |
| `payment.csv` | ~56,000 | Monthly, amount = the plan's fee |
| `orders.csv` * | **~580,000** | Our 500K+ table |

\* Only made once the real Recipe, Food_Item and Contains CSVs are in `data/real/`.

### How the data fits together

- Data runs from 2024-12-01 to "today", 2026-12-03 (change it with `--today`).
- Orders only use recipes that are on the user's center's menu and contain no food
  their restrictions exclude. Each month a user orders at most their plan's meal
  limit, and the order is packed by an employee at their center.
- `delivery_date` is 2–5 days after `date_ordered`.
- Orders from the last 2 days have no `employeeID` yet (not packed), so that column
  needs to allow NULL. Use `--unpacked-days 0` if every order should have one.
- Empty cells mean NULL: `employeeID` for unpacked orders and `end_date` for
  active subscriptions. For a paused subscription, `end_date` is the day it was paused.
- About 7% of active subscribers haven't paid for the current month yet.
- IDs are strings: `U00001`, `E0001`, `DC01`, `P01`, `DR01`, `S000001`,
  `PM0000001`, `O000000000001`. Recipe and food item IDs come from the real files.

## Run it

With the virtualenv active (`source .venv/bin/activate`, or `.venv\Scripts\Activate.ps1` on Windows):

```bash
python app.py
```

Open <http://127.0.0.1:5050>. Stop it with Ctrl+C. The line under the app name says
whether it reached your database.

## Writing the SQL

All SQL lives in [`sql/queries.sql`](sql/queries.sql), one statement per slot:

```sql
-- name: q3
SELECT ...
WHERE u.userID = %(user_id)s;
```

- A slot that holds only comments shows "Not written yet" in the app.
- The app re-reads the file every time you run a query, so there's no need to restart.
- Inputs from the page arrive as named placeholders. Write them exactly as below.
  The connector fills them in safely, so never paste values into the SQL yourself.
- To try a query in MySQL Workbench, replace each placeholder with a value, for
  example `%(user_id)s` becomes `'U00042'`.
- Column aliases become the table headers: `SELECT r.name AS "Meal kit"`.
- Write `%` exactly as you would in Workbench, for example `LIKE 'chick%'` or
  `DATE_FORMAT(d, '%Y-%m')`. Never double it: `%%` reaches MySQL as two percent
  signs, so `DATE_FORMAT(d, '%%Y')` would print the text `%Y`.
- The app shows at most 200 rows of any result.
- **Show SQL** under each query displays its SQL, so one screenshot holds both the
  SQL and its output for the report.

| Slot | Where it's used | Placeholders it receives |
|---|---|---|
| `q1` | Most ordered meal kit from users in a state | `%(state)s` (`'IL'`), `%(state_name)s` (`'Illinois'`) |
| `q2` | Meal kits a user has left this month | `%(user_id)s`, `%(month_start)s`, `%(month_end)s` |
| `q3` | Meals a user can order (dietary restrictions) | `%(user_id)s` |
| `q4` | Meals a user can order (distribution center) | `%(user_id)s` |
| `q5` | Users who have not paid this month | `%(month_start)s`, `%(month_end)s` |
| `q6` | Nutrition totals for a recipe | `%(recipe_id)s` |
| `q7` | Meals each employee packed | none |
| `q8` | Meals a user hasn't tried | `%(user_id)s` |
| `q9` | What each distribution center made this month | `%(month_start)s`, `%(month_end)s` |
| `q10` | Users on a plan | `%(plan_name)s` |
| `q11` | Revenue per plan per month and in total | none |
| `q12` | Nutrition a user consumed this month | `%(user_id)s`, `%(month_start)s`, `%(month_end)s` |
| `insert_order` | "Place an order" page | `%(order_id)s`, `%(user_id)s`, `%(recipe_id)s`, `%(date_ordered)s`, `%(delivery_date)s` |
| `lookup_plans` | Optional: plan dropdown for q10 | none; first column = plan name |
| `lookup_users` | Optional: "Find a user by name" | `%(search)s`; first column = user ID, second = name |
| `lookup_recipes` | Optional: "Find a recipe by name" | `%(search)s`; first column = recipe ID, second = name |

`month_start` and `month_end` are dates: the first day of the month picked on the
page and the first day of the month after it (for December 2026: `2026-12-01` and
`2027-01-01`). Use them as `date_column >= %(month_start)s AND date_column < %(month_end)s`,
or ignore them and use `CURDATE()` if you only ever want the current month.

`order_id` is a fresh ID like `O123456789012`. Ignore it if `Orders.orderID` is
`AUTO_INCREMENT`.

## Troubleshooting

| The status line says | What to do |
|---|---|
| Can't reach MySQL at 127.0.0.1:3306. Is the MySQL server running? | Start MySQL (macOS: System Settings → MySQL → Start). |
| MySQL rejected the user name or password in .env. | Fix `DB_USER` / `DB_PASSWORD` in `.env`. |
| Database 'mealkit' doesn't exist yet. | Run our CREATE TABLE script, or set `DB_NAME` to the database it created. |

A red box under a query shows MySQL's own message for that query, for example a
misspelled column name.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

The tests use a stand-in database. To also check the connection to your real MySQL
(with literal SELECTs that touch no tables):

```bash
MEALKIT_LIVE_DB=1 pytest -q tests/test_mysql_live.py
```
