# Real data (still to be added)

This folder is for the three tables that come from our real datasets,
USDA FoodData Central and RecipeNLG. They're being prepared separately and
haven't been added yet.

| File | Columns the data generator needs |
|---|---|
| `recipe.csv` | `recipeID` |
| `food_item.csv` | `itemID`, `name` (the USDA food name, e.g. "Chicken, broilers or fryers, breast, raw") |
| `contains.csv` | `recipeID`, `itemID` |

Each file needs a header row. Other columns (steps, nutrients, quantity,
unit, ...) can be there too; the generator ignores them.

Until these files are here, `python data_gen/generate_data.py` makes 8 of
the 11 generated tables and skips Orders, Available and Excludes, because
those point at real recipe and food item IDs. Once the files are added, run
it again to make all 11.
