-- =====================================================================
-- STEP 3 - PART A: Create Database and Table
-- Meal-kit database: creates the mealkit database (if missing), all 14
-- tables and their indexes. The rows are inserted afterwards by
-- data_loader.py (Part B), which reads data/final/ and data/generated/.
--
-- Run from the repo root:
--
--   mysql -u root -p < sql/create_database.sql
--
-- The database name here must match DB_NAME in .env (default mealkit).
-- Drops and recreates every table, so any loaded rows are lost.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS mealkit CHARACTER SET utf8mb4;
USE mealkit;

SET foreign_key_checks = 0;   -- load in any order; turned back on at the end
SET unique_checks = 0;

DROP TABLE IF EXISTS Orders, Payment, Subscription, Available, User_Restriction, Users,
                     Employee, Excludes, Contains, Dietary_Restriction, Food_Item, Recipe,
                     Plan, Distribution_Center;

-- ---------------------------------------------------------------------
-- Tables
-- ---------------------------------------------------------------------

CREATE TABLE Distribution_Center (
    centerID  VARCHAR(4)   NOT NULL,            -- DC01
    name      VARCHAR(100) NOT NULL,
    state     CHAR(2)      NOT NULL,
    PRIMARY KEY (centerID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Employee (
    employeeID  VARCHAR(5)   NOT NULL,          -- E0001
    name        VARCHAR(100) NOT NULL,
    centerID    VARCHAR(4)   NOT NULL,
    PRIMARY KEY (employeeID),
    FOREIGN KEY (centerID) REFERENCES Distribution_Center (centerID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Plan (
    planID           VARCHAR(3)    NOT NULL,     -- P01
    name             VARCHAR(50)   NOT NULL,
    monthly_fee      DECIMAL(8,2)  NOT NULL,
    meals_per_month  INT           NOT NULL,
    PRIMARY KEY (planID),
    UNIQUE (name)                                -- query 10 looks a plan up by name
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Users (
    userID    VARCHAR(6)   NOT NULL,            -- U00001
    name      VARCHAR(100) NOT NULL,
    email     VARCHAR(150) NOT NULL,
    street    VARCHAR(150) NOT NULL,
    city      VARCHAR(100) NOT NULL,
    state     CHAR(2)      NOT NULL,
    zip       VARCHAR(10)  NOT NULL,            -- text: ZIP codes can start with 0
    centerID  VARCHAR(4)   NOT NULL,
    PRIMARY KEY (userID),
    UNIQUE (email),
    FOREIGN KEY (centerID) REFERENCES Distribution_Center (centerID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Dietary_Restriction (
    restrictionID  VARCHAR(4)  NOT NULL,        -- DR01
    name           VARCHAR(50) NOT NULL,
    PRIMARY KEY (restrictionID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE User_Restriction (
    userID         VARCHAR(6) NOT NULL,
    restrictionID  VARCHAR(4) NOT NULL,
    PRIMARY KEY (userID, restrictionID),
    FOREIGN KEY (userID)        REFERENCES Users (userID),
    FOREIGN KEY (restrictionID) REFERENCES Dietary_Restriction (restrictionID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Subscription (
    subscriptionID  VARCHAR(7)  NOT NULL,       -- S000001
    start_date      DATE        NOT NULL,
    end_date        DATE        NULL,           -- NULL while active; day paused/cancelled otherwise
    status          ENUM('active', 'paused', 'cancelled') NOT NULL,
    userID          VARCHAR(6)  NOT NULL,
    planID          VARCHAR(3)  NOT NULL,
    PRIMARY KEY (subscriptionID),
    FOREIGN KEY (userID) REFERENCES Users (userID),
    FOREIGN KEY (planID) REFERENCES Plan (planID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Payment (
    paymentID       VARCHAR(9)    NOT NULL,     -- PM0000001
    amount          DECIMAL(8,2)  NOT NULL,
    billing_date    DATE          NOT NULL,
    subscriptionID  VARCHAR(7)    NOT NULL,
    PRIMARY KEY (paymentID),
    FOREIGN KEY (subscriptionID) REFERENCES Subscription (subscriptionID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Recipe (
    recipeID  INT          NOT NULL,
    name      VARCHAR(400) NOT NULL,            -- longest is 310 characters
    steps     TEXT         NOT NULL,            -- numbered lines; longest is ~15 KB
    PRIMARY KEY (recipeID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Food_Item (
    itemID        INT           NOT NULL,
    name          VARCHAR(200)  NOT NULL,       -- USDA SR Legacy description
    portion_size  DECIMAL(6,1)  NOT NULL,       -- grams; always 100 (SR Legacy is per 100 g)
    cost          DECIMAL(6,2)  NOT NULL,       -- USD per portion (generated)
    calories      DECIMAL(7,2)  NULL,           -- per portion
    carbs         DECIMAL(7,2)  NULL,           -- g per portion
    fats          DECIMAL(7,2)  NULL,
    protein       DECIMAL(7,2)  NULL,
    fiber         DECIMAL(7,2)  NULL,           -- NULL where USDA has no value
    total_sugars  DECIMAL(7,2)  NULL,
    PRIMARY KEY (itemID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- grams is not in the Step 2 schema: the ingredient's weight, derived from
-- quantity + unit + USDA portion weights and stored on purpose (denormalized),
-- so nutrients are SUM(nutrient * grams / portion_size).
CREATE TABLE Contains (
    recipeID  INT            NOT NULL,
    itemID    INT            NOT NULL,
    quantity  DECIMAL(12,3)  NULL,              -- NULL if the recipe gives none ("salt to taste")
    unit      VARCHAR(16)    NULL,              -- cup, tbsp, tsp, oz, lb, g, each, can, to taste, ...
    grams     DECIMAL(9,3)   NULL,              -- NULL when the amount can't be weighed
    PRIMARY KEY (recipeID, itemID),
    FOREIGN KEY (recipeID) REFERENCES Recipe (recipeID),
    FOREIGN KEY (itemID)   REFERENCES Food_Item (itemID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Excludes (
    restrictionID  VARCHAR(4) NOT NULL,
    itemID         INT        NOT NULL,
    PRIMARY KEY (restrictionID, itemID),
    FOREIGN KEY (restrictionID) REFERENCES Dietary_Restriction (restrictionID),
    FOREIGN KEY (itemID)        REFERENCES Food_Item (itemID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Available (
    recipeID  INT        NOT NULL,
    centerID  VARCHAR(4) NOT NULL,
    PRIMARY KEY (recipeID, centerID),
    FOREIGN KEY (recipeID) REFERENCES Recipe (recipeID),
    FOREIGN KEY (centerID) REFERENCES Distribution_Center (centerID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE Orders (
    orderID        VARCHAR(16) NOT NULL,        -- O000000000001; the app's new orders use the same form
    date_ordered   DATE        NOT NULL,
    delivery_date  DATE        NOT NULL,
    userID         VARCHAR(6)  NOT NULL,
    recipeID       INT         NOT NULL,
    employeeID     VARCHAR(5)  NULL,            -- NULL until the order is packed
    PRIMARY KEY (orderID),
    FOREIGN KEY (userID)     REFERENCES Users (userID),
    FOREIGN KEY (recipeID)   REFERENCES Recipe (recipeID),
    FOREIGN KEY (employeeID) REFERENCES Employee (employeeID)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- ---------------------------------------------------------------------
-- Inserting the data: done by data_loader.py (Part B), not here.
-- The LOAD DATA statements below are kept, commented out, as a faster
-- alternative. To use them: SET GLOBAL local_infile = 1, then run this
-- file from the repo root with mysql --local-infile=1 (the paths are
-- relative to where the mysql client runs).
-- ---------------------------------------------------------------------
-- Real data (data/final/, lines end in \r\n; steps hold \n inside quotes)
-- ---------------------------------------------------------------------

-- LOAD DATA LOCAL INFILE 'data/final/recipe.csv' INTO TABLE Recipe
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\r\n' IGNORE 1 LINES
--     (recipeID, name, steps);

-- LOAD DATA LOCAL INFILE 'data/final/food_item.csv' INTO TABLE Food_Item
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\r\n' IGNORE 1 LINES
--     (itemID, name, portion_size, cost, @cal, @carbs, @fats, @protein, @fiber, @sugars)
--     SET calories = NULLIF(@cal, ''), carbs = NULLIF(@carbs, ''), fats = NULLIF(@fats, ''),
--         protein = NULLIF(@protein, ''), fiber = NULLIF(@fiber, ''), total_sugars = NULLIF(@sugars, '');

-- LOAD DATA LOCAL INFILE 'data/final/contains.csv' INTO TABLE Contains
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\r\n' IGNORE 1 LINES
--     (recipeID, itemID, @q, @u, @g)
--     SET quantity = NULLIF(@q, ''), unit = NULLIF(@u, ''), grams = NULLIF(@g, '');

-- LOAD DATA LOCAL INFILE 'data/final/dietary_restriction.csv' INTO TABLE Dietary_Restriction
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\r\n' IGNORE 1 LINES
--     (restrictionID, name);

-- LOAD DATA LOCAL INFILE 'data/final/excludes.csv' INTO TABLE Excludes
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\r\n' IGNORE 1 LINES
--     (restrictionID, itemID);

-- ---------------------------------------------------------------------
-- Generated data (data/generated/, lines end in \n)
-- ---------------------------------------------------------------------

-- LOAD DATA LOCAL INFILE 'data/generated/distribution_center.csv' INTO TABLE Distribution_Center
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (centerID, name, state);

-- LOAD DATA LOCAL INFILE 'data/generated/employee.csv' INTO TABLE Employee
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (employeeID, name, centerID);

-- LOAD DATA LOCAL INFILE 'data/generated/plan.csv' INTO TABLE Plan
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (planID, name, monthly_fee, meals_per_month);

-- LOAD DATA LOCAL INFILE 'data/generated/users.csv' INTO TABLE Users
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (userID, name, email, street, city, state, zip, centerID);

-- LOAD DATA LOCAL INFILE 'data/generated/user_restriction.csv' INTO TABLE User_Restriction
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (userID, restrictionID);

-- LOAD DATA LOCAL INFILE 'data/generated/subscription.csv' INTO TABLE Subscription
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (subscriptionID, start_date, @end, status, userID, planID)
--     SET end_date = NULLIF(@end, '');

-- LOAD DATA LOCAL INFILE 'data/generated/payment.csv' INTO TABLE Payment
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (paymentID, amount, billing_date, subscriptionID);

-- LOAD DATA LOCAL INFILE 'data/generated/available.csv' INTO TABLE Available
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (recipeID, centerID);

-- LOAD DATA LOCAL INFILE 'data/generated/orders.csv' INTO TABLE Orders
--     CHARACTER SET utf8mb4
--     FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
--     LINES TERMINATED BY '\n' IGNORE 1 LINES
--     (orderID, date_ordered, delivery_date, userID, recipeID, @emp)
--     SET employeeID = NULLIF(@emp, '');

-- ---------------------------------------------------------------------
-- Secondary indexes for the app's queries (built once, after loading)
-- ---------------------------------------------------------------------

CREATE INDEX idx_recipe_name      ON Recipe (name);                     -- find a recipe by name
CREATE INDEX idx_contains_item    ON Contains (itemID);                 -- q3: recipes with an excluded food
CREATE INDEX idx_excludes_item    ON Excludes (itemID);
CREATE INDEX idx_available_center ON Available (centerID, recipeID);    -- q4, q8: menu of a center
CREATE INDEX idx_users_state      ON Users (state);                     -- q1
CREATE INDEX idx_users_name       ON Users (name);                      -- find a user by name
CREATE INDEX idx_orders_user_date ON Orders (userID, date_ordered);     -- q2, q8, q12
CREATE INDEX idx_orders_recipe    ON Orders (recipeID);                 -- q1, q7
CREATE INDEX idx_payment_sub_date ON Payment (subscriptionID, billing_date);  -- q5, q9, q11

SET unique_checks = 1;
SET foreign_key_checks = 1;

-- ---------------------------------------------------------------------
-- Row counts: compare with data/final/MANIFEST.txt and the generator's output
-- Run by data_loader.py after it inserts the rows (the tables are still
-- empty at this point).
-- ---------------------------------------------------------------------
-- SELECT 'Distribution_Center' AS tbl, COUNT(*) AS n FROM Distribution_Center
-- UNION ALL SELECT 'Employee',            COUNT(*) FROM Employee
-- UNION ALL SELECT 'Plan',                COUNT(*) FROM Plan
-- UNION ALL SELECT 'Users',               COUNT(*) FROM Users
-- UNION ALL SELECT 'Dietary_Restriction', COUNT(*) FROM Dietary_Restriction
-- UNION ALL SELECT 'User_Restriction',    COUNT(*) FROM User_Restriction
-- UNION ALL SELECT 'Subscription',        COUNT(*) FROM Subscription
-- UNION ALL SELECT 'Payment',             COUNT(*) FROM Payment
-- UNION ALL SELECT 'Recipe',              COUNT(*) FROM Recipe
-- UNION ALL SELECT 'Food_Item',           COUNT(*) FROM Food_Item
-- UNION ALL SELECT 'Contains',            COUNT(*) FROM Contains
-- UNION ALL SELECT 'Excludes',            COUNT(*) FROM Excludes
-- UNION ALL SELECT 'Available',           COUNT(*) FROM Available
-- UNION ALL SELECT 'Orders',              COUNT(*) FROM Orders;
