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
SELECT r.recipeID, r.name AS meal_kit, COUNT(*) AS order_count
FROM Orders o
JOIN Users u ON u.userID = o.userID
JOIN Recipe r ON r.recipeID = o.recipeID
WHERE u.state = %(state)s
GROUP BY r.recipeID, r.name
ORDER BY order_count DESC, r.recipeID
LIMIT 1;

-- name: q2
-- The number of meal kits a user has left to order this month. Inputs: %(user_id)s, %(month_start)s, %(month_end)s
SELECT p.meals_per_month - COUNT(o.orderID) AS meal_kits_left
FROM Subscription s
JOIN Plan p ON p.planID = s.planID
LEFT JOIN Orders o ON o.userID = s.userID
WHERE s.userID = %(user_id)s
AND MONTH(o.date_ordered) = MONTH(%(month_start)s)
AND s.end_date IS NULL
GROUP BY s.subscriptionID, p.meals_per_month;

-- name: q3
-- The meals a user can order based on their dietary restrictions. Inputs: %(user_id)s
SELECT r.recipeID, r.name
FROM Recipe r
EXCEPT
SELECT DISTINCT r.recipeID, r.name
FROM Recipe r
JOIN Contains c ON c.recipeID = r.recipeID
JOIN Excludes e ON e.itemID = c.itemID
JOIN User_Restriction ur ON ur.restrictionID = e.restrictionID
WHERE ur.userID = %(user_id)s;

-- name: q4
-- The meals a user can order based on their distribution center. Inputs: %(user_id)s
SELECT r.recipeID, r.name
FROM Recipe r
JOIN Available a ON a.recipeID = r.recipeID
JOIN Distribution_Center dc ON dc.centerID = a.centerID
JOIN Users u ON u.centerID = dc.centerID
WHERE u.userID = %(user_id)s;

-- name: q5
-- The users who have not paid for this month. Inputs: %(month_start)s, %(month_end)s
SELECT u.userID, u.name 
FROM Users u
EXCEPT
SELECT u.userID, u.name
FROM Users u
JOIN Subscription s ON s.userID = u.userID
JOIN Payment p ON p.subscriptionID = s.subscriptionID
WHERE p.billing_date >= %(month_start)s
AND p.billing_date < %(month_end)s;

-- name: q6
-- The total carbs, fats, protein, sugars, and fiber in a recipe. Inputs: %(recipe_id)s
SELECT
    SUM(f.carbs        * (c.quantity / f.portion_size)) AS total_carbs,
    SUM(f.fats         * (c.quantity / f.portion_size)) AS total_fats,
    SUM(f.protein      * (c.quantity / f.portion_size)) AS total_protein,
    SUM(f.total_sugars * (c.quantity / f.portion_size)) AS total_sugars,
    SUM(f.fiber        * (c.quantity / f.portion_size)) AS total_fiber
FROM Contains c
JOIN Food_Item f ON f.itemID = c.itemID
WHERE c.recipeID = %(recipe_id)s;

-- name: q7
-- The number of each meal each employee has packed, most first. No inputs.
SELECT e.employeeID, e.name, r.name, COUNT(*) as num_packed
FROM Orders o
JOIN Employee e ON e.employeeID = o.employeeID
JOIN Recipe r ON r.recipeID = o.recipeID
GROUP BY e.employeeID, e.name, r.name
ORDER BY num_packed DESC;

-- name: q8
-- The meals a user has not tried yet. Inputs: %(user_id)s
SELECT r.name
FROM Recipe r
EXCEPT
SELECT r.name
FROM Recipe r
JOIN Orders o ON o.recipeID = r.recipeID
WHERE o.userID = %(user_id)s;

-- name: q9
-- The total amount each distribution center made this month. Inputs: %(month_start)s, %(month_end)s
SELECT dc.name, SUM(p.monthly_fee) as revenue
FROM Subscription s
JOIN Plan p ON p.planID = s.planID
JOIN Users u ON u.userID = s.userID
JOIN Distribution_Center dc ON dc.centerID = u.centerID
WHERE s.start_date <= %(month_start)s
AND (s.end_date = NULL OR s.end_date >= %(month_end)s)
GROUP BY dc.name;

-- name: q10
-- The names of the users on a plan. Inputs: %(plan_name)s
SELECT u.name 
FROM Users u
JOIN Subscription s ON s.userID = u.userID
JOIN Plan p ON s.planID = p.planID
WHERE s.end_date = NULL
AND p.name = %(plan_name)s;

-- name: q11
-- The revenue each plan brings in each month and in total. No inputs.
SELECT p.name, DATE_FORMAT(pay.billing_date, '%m-%Y') as month, SUM(pay.amount) as revenue, COUNT(*) as num_plans_active
FROM Plan p
JOIN Subscription s ON s.planID = p.planID
JOIN Payment pay ON pay.subscriptionID = s.subscriptionID
GROUP BY p.name, DATE_FORMAT(pay.billing_date, '%m-%Y')
ORDER BY 1 ASC, 2 ASC;

-- name: q12
-- The calories, carbs, fats, protein, sugars, and fiber a user consumed this month. Inputs: %(user_id)s, %(month_start)s, %(month_end)s
SELECT
    SUM(f.calories     * (c.quantity / f.portion_size)) AS total_calories,
    SUM(f.carbs        * (c.quantity / f.portion_size)) AS total_carbs,
    SUM(f.fats         * (c.quantity / f.portion_size)) AS total_fats,
    SUM(f.protein      * (c.quantity / f.portion_size)) AS total_protein,
    SUM(f.total_sugars * (c.quantity / f.portion_size)) AS total_sugars,
    SUM(f.fiber        * (c.quantity / f.portion_size)) AS total_fiber
FROM Orders o
JOIN Contains c ON c.recipeID = o.recipeID
JOIN Food_Item f ON f.itemID = c.itemID
WHERE o.userID = %(user_id)s
AND o.delivery_date >= %(month_start)s
AND o.delivery_date <  %(month_end)s;

-- name: q13
-- The list of all users. No inputs.
SELECT u.userID, u.name
FROM Users u

-- name: q14
-- The list of all plans. No inputs.
SELECT p.planID, p.name, p.monthly_fee
FROM Plan p

-- name: q15
-- The list of all employees. No inputs.
SELECT e.employeeID, e.name
FROM Employee e

-- name: q16
-- The list of all dietary restrictions. No inputs.
SELECT d.restrictionID, d.name
FROM Dietary_Restriction d

-- name: q17
-- The list of all recipes. No inputs.
SELECT r.recipeID, r.name
FROM Recipe r

-- name: q18
-- The list of 100 food items. No inputs.
SELECT f.itemID, f.name
FROM Food_Item f
LIMIT 100

-- name: q19
-- The list of the last 100 orders. No inputs.
SELECT o.orderID as order_id, o.date_ordered as date_ordered, o.delivery_date as delivery_date, u.name as customer, r.name as meal, e.name as employee
FROM Orders o
JOIN Users u ON o.userID = o.userID
JOIN Recipe r ON r.recipeID = o.recipeID
JOIN Employee e ON e.employeeID = o.employeeID
ORDER BY o.date_ordered DESC
LIMIT 100;

-- name: insert_order
-- Adds one row to Orders from the "Place an order" page.
-- Inputs: %(order_id)s, %(user_id)s, %(recipe_id)s, %(date_ordered)s, %(delivery_date)s
-- order_id is a fresh unique ID like 'O123456789012'; ignore it if Orders uses AUTO_INCREMENT.
INSERT INTO Orders (orderID, userID, recipeID, date_ordered, delivery_date, employeeID)
VALUES (
    %(order_id)s, 
    %(user_id)s, 
    %(recipe_id)s,
    %(date_ordered)s, 
    %(delivery_date)s, 
    NULL
);

-- name: lookup_plans
-- Optional. Fills the plan dropdown for query 10. No inputs; the first column is the plan name.

-- name: lookup_users
-- Optional. "Find a user by name". Input: %(search)s; first column = user ID, second = name.

-- name: lookup_recipes
-- Optional. "Find a recipe by name". Input: %(search)s; first column = recipe ID, second = name.
