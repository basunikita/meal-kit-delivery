# Real data

This folder holds the three tables that come from our real datasets, USDA
FoodData Central and RecipeNLG.

**For now these are stand-ins** (see [`STAND-IN.txt`](STAND-IN.txt)), so the
team can build and test everything before the final files are ready. To swap
in the final files, replace the three CSVs, delete `STAND-IN.txt`, and run
`python data_gen/generate_data.py` again.

| File | Columns | The data generator reads |
|---|---|---|
| `recipe.csv` | `recipeID`, `name`, `steps` | `recipeID` |
| `food_item.csv` | `itemID`, `name`, `portion_size`, `cost`, `calories`, `carbs`, `fats`, `protein`, `fiber`, `total_sugars` | `itemID`, `name` (the USDA food name, e.g. "Chicken, broilers or fryers, breast, raw") |
| `contains.csv` | `recipeID`, `itemID`, `quantity`, `unit` | `recipeID`, `itemID` |

Each file needs a header row. The final files can have other columns too; the
generator only reads the ones listed above.
