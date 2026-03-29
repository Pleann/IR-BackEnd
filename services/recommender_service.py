import pandas as pd
from collections import Counter
import random

CSV_PATH = "resource/recipes_final_for_search.csv"

class RecommenderService:
    def __init__(self):
        print("📥 Loading recommender CSV...")
        self.df = pd.read_csv(CSV_PATH, usecols=[
            "recipe_id", "name", "images", "description",
            "category", "ingredient_parts", "instructions"
        ])
        self.df = self.df.dropna(subset=["name", "category"])
        self.df = self.df.sample(n=min(75_000, len(self.df)), random_state=7).reset_index(drop=True)
        self.categories = sorted(self.df["category"].dropna().unique().tolist())
        print(f"✅ Recommender ready — {len(self.df):,} recipes")

    def _serialize(self, row):
        return {
            "recipe_id": int(row["recipe_id"]) if pd.notna(row.get("recipe_id")) else None,
            "name": str(row.get("name", "") or ""),
            "images": str(row.get("images", "") or ""),
            "description": str(row.get("description", "") or ""),
            "category": str(row.get("category", "") or ""),
            "ingredient_parts": str(row.get("ingredient_parts", "") or ""),
            "instructions": str(row.get("instructions", "") or ""),
        }

    def get_random(self, limit=8, exclude_ids=None):
        df = self.df
        if exclude_ids:
            df = df[~df["recipe_id"].isin(exclude_ids)]
        sample = df.sample(min(limit, len(df)))
        return [self._serialize(row) for _, row in sample.iterrows()]

    def get_by_category(self, category: str, limit=8, exclude_ids=None):
        df = self.df[self.df["category"] == category]
        if exclude_ids:
            df = df[~df["recipe_id"].isin(exclude_ids)]
        if df.empty:
            return self.get_random(limit, exclude_ids)
        sample = df.sample(min(limit, len(df)))
        return [self._serialize(row) for _, row in sample.iterrows()]

    def get_top_category(self, recipe_ids: list) -> str | None:
        if not recipe_ids:
            return None
        matches = self.df[self.df["recipe_id"].isin(recipe_ids)]
        if matches.empty:
            return None
        categories = matches["category"].dropna().tolist()
        if not categories:
            return None
        return Counter(categories).most_common(1)[0][0]

    def recommend_from_ids(self, seed_recipe_ids: list, limit=8) -> list:
        if not seed_recipe_ids:
            return []
        bookmarked = self.df[self.df["recipe_id"].isin(seed_recipe_ids)]
        if bookmarked.empty:
            return []
        categories = bookmarked["category"].dropna().tolist()
        if not categories:
            return []
        category_counts = Counter(categories)
        exclude_ids = set(seed_recipe_ids)
        results = []
        for category, count in category_counts.most_common():
            n = max(1, round(limit * count / len(categories)))
            df_cat = self.df[
                (self.df["category"] == category) &
                (~self.df["recipe_id"].isin(exclude_ids))
            ]
            if df_cat.empty:
                continue
            sample = df_cat.sample(min(n, len(df_cat)))
            for _, row in sample.iterrows():
                results.append(self._serialize(row))
                exclude_ids.add(int(row["recipe_id"]))
            if len(results) >= limit:
                break
        return results[:limit]