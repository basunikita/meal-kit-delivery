"""Load the meal-kit CSV files into MySQL with INSERT statements (Step 3 - Part B).

Run sql/create_database.sql first: it creates the 14 empty tables. This script
then connects to the database named in .env, reads every CSV, converts each
field to its column's type, and inserts the rows in batches.

    data/final/      the real data (made by the RecipeNLG + USDA pipeline):
                     recipe, food_item, contains, dietary_restriction, excludes
    data/generated/  python data_gen/generate_data.py: the other 9 tables

Connection settings come from .env (DB_HOST, DB_PORT, DB_USER, DB_PASSWORD,
DB_NAME), the same file the app uses.

Usage (from the repo root):
    python data_loader.py
    python data_loader.py --database mealkit_test     # another database than DB_NAME

Every table is emptied first, so the script can be run more than once.
The full data (~8.4M rows) takes several minutes.

References:
- Using Python to connect with MySQL Database (MPCS53001 slides)
- https://dev.mysql.com/doc/connector-python/en/connector-python-api-mysqlcursor-executemany.html
"""

import argparse
import csv
import os
import sys
import time
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Iterator, Optional

import mysql.connector
from dotenv import load_dotenv

from db import DbSettings, friendly_error

PROJECT_DIR = Path(__file__).resolve().parent
REAL_DIR = PROJECT_DIR / "data" / "final"
GENERATED_DIR = PROJECT_DIR / "data" / "generated"

#: Rows sent to MySQL per executemany() call (one multi-row INSERT).
BATCH_SIZE: int = 5000
#: Recipe rows carry the steps text (up to ~15 KB), so they go in smaller batches.
RECIPE_BATCH_SIZE: int = 500

SUBSCRIPTION_STATUSES = {"active", "paused", "cancelled"}


# ---------------------------------------------------------------------------
# Preprocessing helpers: CSV text -> Python values the connector sends as SQL
# ---------------------------------------------------------------------------
def empty_to_none(value: str) -> Optional[str]:
    """Return the stripped text, or None (stored as NULL) for an empty field."""
    value = value.strip()
    return value or None


def to_int(value: str) -> int:
    return int(value)


def to_decimal(value: str) -> Optional[Decimal]:
    """Exact decimal for DECIMAL columns; empty -> NULL."""
    value = value.strip()
    if not value:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        raise ValueError(f"not a number: {value!r}") from None


def to_date(value: str) -> Optional[date]:
    """YYYY-MM-DD text -> date (rejects impossible dates); empty -> NULL."""
    value = value.strip()
    return date.fromisoformat(value) if value else None


def to_status(value: str) -> str:
    value = value.strip().lower()
    if value not in SUBSCRIPTION_STATUSES:
        raise ValueError(f"unknown subscription status {value!r}")
    return value


# ---------------------------------------------------------------------------
# One converter per table: a CSV row (list of strings) -> a tuple in the
# column order of the table's INSERT statement
# ---------------------------------------------------------------------------
def convert_center(r):       return (r[0], r[1].strip(), r[2])
def convert_employee(r):     return (r[0], r[1].strip(), r[2])
def convert_plan(r):         return (r[0], r[1].strip(), to_decimal(r[2]), to_int(r[3]))
def convert_user(r):         return (r[0], r[1].strip(), r[2].strip(), r[3].strip(),
                                     r[4].strip(), r[5], r[6], r[7])   # zip stays text: may start with 0
def convert_restriction(r):  return (r[0], r[1].strip())
def convert_user_restr(r):   return (r[0], r[1])
def convert_subscription(r): return (r[0], to_date(r[1]), to_date(r[2]), to_status(r[3]), r[4], r[5])
def convert_payment(r):      return (r[0], to_decimal(r[1]), to_date(r[2]), r[3])
def convert_recipe(r):       return (to_int(r[0]), r[1].strip(), r[2])
def convert_food_item(r):    return (to_int(r[0]), r[1].strip(), to_decimal(r[2]), to_decimal(r[3]),
                                     *(to_decimal(v) for v in r[4:10]))
def convert_contains(r):     return (to_int(r[0]), to_int(r[1]), to_decimal(r[2]),
                                     empty_to_none(r[3]), to_decimal(r[4]))
def convert_excludes(r):     return (r[0], to_int(r[1]))
def convert_available(r):    return (to_int(r[0]), r[1])
def convert_order(r):        return (r[0], to_date(r[1]), to_date(r[2]), r[3], to_int(r[4]), empty_to_none(r[5]))


# ---------------------------------------------------------------------------
# Tables, in foreign-key order (a table comes after the tables it references)
# (table, folder, csv file, INSERT statement, converter, batch size)
# ---------------------------------------------------------------------------
TABLES: list[tuple[str, Path, str, str, Callable[[list[str]], tuple], int]] = [
    ("Distribution_Center", GENERATED_DIR, "distribution_center.csv",
     "INSERT INTO Distribution_Center (centerID, name, state) VALUES (%s, %s, %s)",
     convert_center, BATCH_SIZE),
    ("Employee", GENERATED_DIR, "employee.csv",
     "INSERT INTO Employee (employeeID, name, centerID) VALUES (%s, %s, %s)",
     convert_employee, BATCH_SIZE),
    ("Plan", GENERATED_DIR, "plan.csv",
     "INSERT INTO Plan (planID, name, monthly_fee, meals_per_month) VALUES (%s, %s, %s, %s)",
     convert_plan, BATCH_SIZE),
    ("Users", GENERATED_DIR, "users.csv",
     "INSERT INTO Users (userID, name, email, street, city, state, zip, centerID) "
     "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
     convert_user, BATCH_SIZE),
    ("Dietary_Restriction", REAL_DIR, "dietary_restriction.csv",
     "INSERT INTO Dietary_Restriction (restrictionID, name) VALUES (%s, %s)",
     convert_restriction, BATCH_SIZE),
    ("User_Restriction", GENERATED_DIR, "user_restriction.csv",
     "INSERT INTO User_Restriction (userID, restrictionID) VALUES (%s, %s)",
     convert_user_restr, BATCH_SIZE),
    ("Subscription", GENERATED_DIR, "subscription.csv",
     "INSERT INTO Subscription (subscriptionID, start_date, end_date, status, userID, planID) "
     "VALUES (%s, %s, %s, %s, %s, %s)",
     convert_subscription, BATCH_SIZE),
    ("Payment", GENERATED_DIR, "payment.csv",
     "INSERT INTO Payment (paymentID, amount, billing_date, subscriptionID) VALUES (%s, %s, %s, %s)",
     convert_payment, BATCH_SIZE),
    ("Recipe", REAL_DIR, "recipe.csv",
     "INSERT INTO Recipe (recipeID, name, steps) VALUES (%s, %s, %s)",
     convert_recipe, RECIPE_BATCH_SIZE),
    ("Food_Item", REAL_DIR, "food_item.csv",
     "INSERT INTO Food_Item (itemID, name, portion_size, cost, calories, carbs, fats, protein, fiber, "
     "total_sugars) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
     convert_food_item, BATCH_SIZE),
    ("Contains", REAL_DIR, "contains.csv",
     "INSERT INTO Contains (recipeID, itemID, quantity, unit, grams) VALUES (%s, %s, %s, %s, %s)",
     convert_contains, BATCH_SIZE),
    ("Excludes", REAL_DIR, "excludes.csv",
     "INSERT INTO Excludes (restrictionID, itemID) VALUES (%s, %s)",
     convert_excludes, BATCH_SIZE),
    ("Available", GENERATED_DIR, "available.csv",
     "INSERT INTO Available (recipeID, centerID) VALUES (%s, %s)",
     convert_available, BATCH_SIZE),
    ("Orders", GENERATED_DIR, "orders.csv",
     "INSERT INTO Orders (orderID, date_ordered, delivery_date, userID, recipeID, employeeID) "
     "VALUES (%s, %s, %s, %s, %s, %s)",
     convert_order, BATCH_SIZE),
]


#: Row count of every table, run after the load (moved here from create_database.sql).
ROW_COUNTS: str = """
SELECT 'Distribution_Center' AS tbl, COUNT(*) AS n FROM Distribution_Center
UNION ALL SELECT 'Employee',            COUNT(*) FROM Employee
UNION ALL SELECT 'Plan',                COUNT(*) FROM Plan
UNION ALL SELECT 'Users',               COUNT(*) FROM Users
UNION ALL SELECT 'Dietary_Restriction', COUNT(*) FROM Dietary_Restriction
UNION ALL SELECT 'User_Restriction',    COUNT(*) FROM User_Restriction
UNION ALL SELECT 'Subscription',        COUNT(*) FROM Subscription
UNION ALL SELECT 'Payment',             COUNT(*) FROM Payment
UNION ALL SELECT 'Recipe',              COUNT(*) FROM Recipe
UNION ALL SELECT 'Food_Item',           COUNT(*) FROM Food_Item
UNION ALL SELECT 'Contains',            COUNT(*) FROM Contains
UNION ALL SELECT 'Excludes',            COUNT(*) FROM Excludes
UNION ALL SELECT 'Available',           COUNT(*) FROM Available
UNION ALL SELECT 'Orders',              COUNT(*) FROM Orders
"""


# ---------------------------------------------------------------------------
# Reading and inserting
# ---------------------------------------------------------------------------
def read_rows(path: Path, convert: Callable[[list[str]], tuple]) -> Iterator[tuple]:
    """Yield the converted rows of a CSV one at a time (the big files don't fit in a list).

    The csv module handles the quoted, multi-line `steps` field of recipe.csv.
    A row that can't be converted stops the load with its line number.
    """
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        header = next(reader)
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"{path.name} line {reader.line_num}: "
                                 f"{len(row)} fields, expected {len(header)}")
            try:
                yield convert(row)
            except ValueError as err:
                raise ValueError(f"{path.name} line {reader.line_num}: {err}") from None


def insert_table(connection, table: str, path: Path, query: str,
                 convert: Callable[[list[str]], tuple], batch_size: int) -> int:
    """Insert a CSV's rows in batches, committing after each batch. Returns the row count."""
    cursor = connection.cursor()
    started = time.perf_counter()
    total = 0
    batch: list[tuple] = []
    for row in read_rows(path, convert):
        batch.append(row)
        if len(batch) == batch_size:
            cursor.executemany(query, batch)
            connection.commit()
            total += len(batch)
            batch.clear()
            if total % 500_000 < batch_size:
                print(f"    {table}: {total:,} rows...", flush=True)
    if batch:
        cursor.executemany(query, batch)
        connection.commit()
        total += len(batch)
    cursor.close()
    print(f"  {table:20} {total:>10,} rows  {time.perf_counter() - started:6.1f} s", flush=True)
    return total


def clear_tables(connection) -> None:
    """Empty every table so the load can be repeated (foreign key checks off while truncating)."""
    cursor = connection.cursor()
    cursor.execute("SET foreign_key_checks = 0")
    for table, *_ in reversed(TABLES):
        cursor.execute(f"TRUNCATE TABLE `{table}`")
    cursor.execute("SET foreign_key_checks = 1")
    cursor.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database", help="database to load (default: DB_NAME in .env)")
    args = parser.parse_args()

    # 1. Check that every CSV is there before touching the database
    missing = [str(folder / name) for _, folder, name, *_ in TABLES if not (folder / name).exists()]
    if missing:
        sys.exit("Missing CSV files:\n  " + "\n  ".join(missing) +
                 "\nPut the real data in data/final/ and run python data_gen/generate_data.py.")

    # 2. Connect with the settings in .env
    load_dotenv(PROJECT_DIR / ".env")
    settings = DbSettings.from_env(os.environ)
    if args.database:
        settings = DbSettings(settings.host, settings.port, settings.user, settings.password, args.database)
    try:
        connection = mysql.connector.connect(
            host=settings.host, port=settings.port, user=settings.user,
            password=settings.password, database=settings.database,
            autocommit=False, charset="utf8mb4")
    except mysql.connector.Error as err:
        sys.exit(friendly_error(err, settings))
    print(f"Connected to {settings.describe()}")

    # 3. Empty the tables, then insert parents before children
    current = "clearing tables"
    try:
        clear_tables(connection)
        print("Cleared all 14 tables. Inserting...")
        inserted = {}
        started = time.perf_counter()
        for table, folder, name, query, convert, batch_size in TABLES:
            current = table
            inserted[table] = insert_table(connection, table, folder / name, query, convert, batch_size)

        # 4. Row counts in the database, compared with the rows read from the CSVs
        current = "counting rows"
        cursor = connection.cursor()
        cursor.execute(ROW_COUNTS)
        counts = dict(cursor.fetchall())
        cursor.close()
        print(f"\n  {'Table':20} {'In MySQL':>10} {'In CSV':>10}")
        mismatched = []
        for table, count in inserted.items():
            flag = "" if counts[table] == count else "  <- differs"
            print(f"  {table:20} {counts[table]:>10,} {count:>10,}{flag}")
            if flag:
                mismatched.append(table)
        if mismatched:
            sys.exit(f"Row counts differ from the CSVs for: {', '.join(mismatched)}")
        print(f"Done: {sum(inserted.values()):,} rows in 14 tables, "
              f"{(time.perf_counter() - started) / 60:.1f} min. Row counts match the CSVs.")
    except (mysql.connector.Error, ValueError) as err:
        connection.rollback()
        sys.exit(f"\nStopped while loading {current}: {err}\n"
                 f"The current batch was rolled back; tables before {current} are loaded.")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
