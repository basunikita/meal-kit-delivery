-- =====================================================================
-- Meal-Kit Delivery: the SQL behind every query in the web app.
--
-- This file is the team's own work. The app reads it on every request,
-- so edits show up as soon as you re-run a query (no restart needed).
--
-- How to write a slot:
--   * Put exactly one SQL statement under each "-- name:" line.
--   * A slot that holds only comments counts as "not written yet".
--   * Inputs from the page arrive as named placeholders, written
--     %(user_id)s, %(month_start)s, and so on. The connector fills them
--     in safely; never paste values into the SQL yourself.
--   * To try a query in MySQL Workbench, replace each %(name)s with a
--     value, e.g. %(user_id)s -> 'U00042'.
--   * Column aliases become the table headers in the app:
--       SELECT r.name AS "Meal kit", COUNT(*) AS "Times ordered"
--   * Write % exactly as you would in Workbench, e.g. LIKE 'chick%' or
--     DATE_FORMAT(d, '%Y-%m'). Never double it: %% reaches MySQL as two
--     percent signs, so DATE_FORMAT(d, '%%Y') would print the text "%Y".
--
-- month_start / month_end are DATEs: the first day of the chosen month
-- and the first day of the month after it, e.g. 2026-12-01 and 2027-01-01.
-- state is a two-letter code ('IL'); state_name is the full name ('Illinois').
-- =====================================================================

-- name: q1
-- The most ordered meal kit from users in a state. Inputs: %(state)s, %(state_name)s

-- name: q2
-- The number of meal kits a user has left to order this month. Inputs: %(user_id)s, %(month_start)s, %(month_end)s

-- name: q3
-- The meals a user can order based on their dietary restrictions. Inputs: %(user_id)s

-- name: q4
-- The meals a user can order based on their distribution center. Inputs: %(user_id)s

-- name: q5
-- The users who have not paid for this month. Inputs: %(month_start)s, %(month_end)s

-- name: q6
-- The total carbs, fats, protein, sugars, and fiber in a recipe. Inputs: %(recipe_id)s

-- name: q7
-- The number of each meal each employee has packed, most first. No inputs.

-- name: q8
-- The meals a user has not tried yet. Inputs: %(user_id)s

-- name: q9
-- The total amount each distribution center made this month. Inputs: %(month_start)s, %(month_end)s

-- name: q10
-- The names of the users on a plan. Inputs: %(plan_name)s

-- name: q11
-- The revenue each plan brings in each month and in total. No inputs.

-- name: q12
-- The calories, carbs, fats, protein, sugars, and fiber a user consumed this month. Inputs: %(user_id)s, %(month_start)s, %(month_end)s

-- name: insert_order
-- Adds one row to Orders from the "Place an order" page.
-- Inputs: %(order_id)s, %(user_id)s, %(recipe_id)s, %(date_ordered)s, %(delivery_date)s
-- order_id is a fresh unique ID like 'O123456789012'; ignore it if Orders uses AUTO_INCREMENT.

-- name: lookup_plans
-- Optional. Fills the plan dropdown for query 10. No inputs; the first column is the plan name.

-- name: lookup_users
-- Optional. "Find a user by name". Input: %(search)s; first column = user ID, second = name.

-- name: lookup_recipes
-- Optional. "Find a recipe by name". Input: %(search)s; first column = recipe ID, second = name.
