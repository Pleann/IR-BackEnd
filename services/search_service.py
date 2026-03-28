import pickle
import re
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ---- mirrors your ES field weights: Name^5, Ingredients^2, Instructions^1 ----
FIELD_WEIGHTS = {
    "Name_clean": 5,
    "RecipeIngredientParts_clean": 2,
    "RecipeInstructions_clean": 1,
}

class RecipeSearchEngine:
    def __init__(self, pkl_path: str = "resource/cleaned_ready_for_es.pkl"):
        print("📥 Loading pkl...")
        with open(pkl_path, "rb") as f:
            self.df = pickle.load(f)
            self.df = self.df.sample(n=150_000, random_state=42).reset_index(drop=True)
        self._build_index()

    def _build_index(self):
        print("🔨 Building TF-IDF index...")
        self.vectorizers = {}
        self.matrices = {}

        for field in FIELD_WEIGHTS:
            col = self.df[field]

            # If the column contains lists (e.g. RecipeIngredientParts), join them
            if col.apply(lambda x: isinstance(x, list)).any():
                col = col.apply(lambda x: " ".join(x) if isinstance(x, list) else str(x) if x else "")
            else:
                col = col.fillna("").astype(str)

            vec = TfidfVectorizer(
                analyzer="word",
                ngram_range=(1, 1),
                min_df=2,
                sublinear_tf=True,
            )
            self.matrices[field] = vec.fit_transform(col)
            self.vectorizers[field] = vec

        print(f"✅ Index ready — {len(self.df):,} recipes")

    def search(self, query: str, top_k: int = 12) -> list[dict]:
        if not query or not query.strip():
            return []

        clean_query = re.sub(r"[^a-z0-9\s]", " ", query.lower()).strip()

        # Compute weighted score across fields
        combined_scores = np.zeros(len(self.df))
        for field, weight in FIELD_WEIGHTS.items():
            q_vec = self.vectorizers[field].transform([clean_query])
            sims = cosine_similarity(q_vec, self.matrices[field]).flatten()
            combined_scores += weight * sims

        # Get top_k hits
        top_indices = np.argpartition(combined_scores, -top_k)[-top_k:]
        top_indices = top_indices[np.argsort(combined_scores[top_indices])[::-1]]
        top_indices = [i for i in top_indices if combined_scores[i] > 0]

        max_score = combined_scores[top_indices[0]] if top_indices else 1.0

        results = []
        for rank, idx in enumerate(top_indices, start=1):
            row = self.df.iloc[idx]
            ingredients = row.get("RecipeIngredientParts", [])
            if isinstance(ingredients, list):
                ingredients_str = ", ".join(ingredients)
            else:
                ingredients_str = str(ingredients)

            results.append({
                "Rank": rank,
                "Score": round(float(combined_scores[idx]) / max_score, 4),
                "RecipeId": row.get("RecipeId"),
                "Name": row.get("Name"),
                "TotalTime": row.get("TotalTime"),
                "RecipeCategory": row.get("RecipeCategory", "Uncategorized"),
                "Ingredients": ingredients_str,
                "Images": row.get("Images", ""),
                "Description": row.get("Description", ""),
                "AggregatedRating": row.get("AggregatedRating", 0),
                "ReviewCount": row.get("ReviewCount", 0),
            })

        return results