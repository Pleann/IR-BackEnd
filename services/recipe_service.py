import pandas as pd
import os

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
CSV_PATH = os.path.join(BASE_DIR, "resource", "recipes_final_for_search.csv")
print("CWD:", os.getcwd())
print("CSV exists:", os.path.exists(CSV_PATH))

# ✅ cache total rows globally
TOTAL_ROWS = None

def get_total_rows():
    global TOTAL_ROWS
    if TOTAL_ROWS is None:
        with open(CSV_PATH, "r", encoding="utf-8") as f:
            TOTAL_ROWS = sum(1 for _ in f) - 1  # minus header
            print("running recipe")
    return TOTAL_ROWS


def get_recipes(page=1, limit=8):
    print("running recipe")
    start = (page - 1) * limit

    df = pd.read_csv(
        CSV_PATH,
        skiprows=list(range(1, start + 1)),
        nrows=limit,
        usecols=[
            "recipe_id",
            "name",
            "images",
            "description",
            "category",
            "ingredient_parts",
            "instructions"
        ]
    )

    total = get_total_rows()
    total_pages = (total + limit - 1) // limit

    return {
        "data": df.to_dict(orient="records"),
        "page": page,
        "total_pages": total_pages
    }