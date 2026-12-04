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

## The final real data (`data/final/`, not in git)

The full files are too big for GitHub (~1.6 GB), so they live in `data/final/`,
which `.gitignore` leaves out. Get them from the team's OneDrive folder (or make
them with the pipeline in the `db-mpcs53001` repo: `recipenlg/handoff.py`). When
`data/final/recipe.csv` exists, `generate_data.py` uses `data/final/` instead of
this folder.

| File | Columns | Rows |
|---|---|---|
| `recipe.csv` | `recipeID`, `name`, `steps` | ~2.08M |
| `food_item.csv` | `itemID`, `name`, `portion_size`, `cost`, `calories`, `carbs`, `fats`, `protein`, `fiber`, `total_sugars` | ~2,200 |
| `contains.csv` | `recipeID`, `itemID`, `quantity`, `unit`, **`grams`** | ~16.8M |
| `dietary_restriction.csv` | `restrictionID` (DR01-DR08), `name` | 8 |
| `excludes.csv` | `restrictionID`, `itemID` | ~2,900 |
| `menu.csv` | `recipeID` | ~551K |
| `MANIFEST.txt` | row counts and the pipeline version | |

- `recipeID` and `itemID` are integers.
- `grams` is the ingredient's weight. Nutrition totals (queries 6 and 12) are
  `SUM(f.calories * c.grams / f.portion_size)`. It is empty (NULL) when the amount
  can't be weighed ("1 can", "salt to taste").
- `menu.csv` lists the recipes whose every ingredient matched a USDA food and has a
  weight, so their nutrition and dietary checks are complete. The generator puts
  only these on the menu (Available, and so Orders).
- `excludes.csv` replaces the generator's keyword rules: it was checked food by
  food and catches things the keywords miss (gelatin, broth, candy bars with milk).
- `sql/real_data_tables.sql` creates and loads Recipe, Food_Item, Contains,
  Dietary_Restriction and Excludes from these files.
