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

## Quick start

You need **Python 3.10–3.14** (not 3.15) and **MySQL** running on your computer.
If `python3 --version` says 3.15, use `python3.14` in step 1 instead.

**1. Install (once)**

```bash
cd meal-kit-delivery
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

**2. Add your MySQL login.** Open `.env` and set `DB_PASSWORD` (and `DB_USER` if
it isn't `root`). `.env` never goes to GitHub.

**3. Get the real data and generate the rest**

Download the real data (Recipe, Food_Item, Contains, Dietary_Restriction, Excludes and
the menu list) from
[OneDrive](https://1drv.ms/f/c/8d4f2225aa19f45d/IgBPEbpShK47QLo88WC6utsOAdyXZQQeFqxWoATcw6dW0l8)
into `data/final/`. Then generate the other tables:

```bash
python data_gen/generate_data.py
```

Should take a couple minutes. The CSVs appear in `data/generated/`.

**4. Create Local Database and Tables**
```bash
mysql -u root -p < sql/create_database.sql
```
If MySQL isn't on the default port, add `-h 127.0.0.1 -P <port>` (the same port as in `.env`).

**5. Load the CSVs** into the database named in `.env` (`DB_NAME`, default `mealkit`):

```bash
python data_loader.py
```

It inserts around 8.5 million rows, then prints each table's row
count. It empties the tables first, so it's safe to run again.
Could take around 10 mins.

**6. Run the app**
```bash
python app.py
```

Open <http://127.0.0.1:5050>. Stop it with Ctrl+C.
After running step 1-5 once, next time just run `source .venv/bin/activate` and do step 6.

## About the data

- **Real data** (`data/final/`, from OneDrive, not in git): Recipe, Food_Item and
  Contains from RecipeNLG and USDA SR Legacy, plus Dietary_Restriction and Excludes.
  Recipe holds only the menu-ready recipes: every ingredient matched to a food and
  weighed. `data/real/` has small stand-ins that are used only when `data/final/` is missing.
- **Generated data** (`data/generated/`): the other tables, made by step 3.
  Everyone gets the same files (fixed seed). Don't commit them; just rerun step 3.

| Table | Rows | Notes |
|---|---|---|
| Contains | ~4,158,000 | Real data: the ingredients of each recipe |
| Available | ~3,086,000 | Each recipe is at ~70% of centers |
| Orders | **~588,000** | Our 500K+ table |
| Recipe | ~551,000 | Real data: menu-ready recipes only |
| Payment | ~56,000 | Monthly, amount = plan fee; ~7% of active users haven't paid this month |
| Subscription | ~8,500 | One plan at a time |
| Users | 6,000 | ~20% in Illinois |
| User_Restriction | ~2,400 | Most users have none |
| Employee | ~150 | |
| Food_Item | 2,219 | Real data: USDA foods, nutrients per 100 g |
| Excludes | 2,884 | Real data: e.g. beef is excluded for Vegetarian |
| Distribution_Center, Plan, Dietary_Restriction | 8, 4, 8 | |

Things to know when writing the schema:

- IDs are strings: `U00001`, `E0001`, `DC01`, `P01`, `DR01`, `S000001`, `PM0000001`, `O000000000001`.
- Empty cells mean NULL: `Orders.employeeID` (orders from the last 2 days aren't
  packed yet) and `Subscription.end_date` (still active). A paused subscription's
  `end_date` is the day it was paused.
- Data runs from 2024-12-01 to 2026-12-03.
- Without any files in `data/real/`, step 3 still makes 8 tables and skips Orders,
  Available and Excludes.
- More options: `python data_gen/generate_data.py --help`.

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
| Database 'mealkit' doesn't exist yet. | Run `sql/create_database.sql` (step 4), or set `DB_NAME` to the database it created. |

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
