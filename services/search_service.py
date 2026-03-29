import pickle
import re
import numpy as np
from rank_bm25 import BM25Okapi
from spellchecker import SpellChecker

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
        self.spell = SpellChecker()
        self._build_index()

    def _col_to_tokens(self, series):
        result = []
        for val in series:
            if isinstance(val, list):
                text = " ".join(val)
            else:
                text = str(val) if val else ""
            result.append(text.lower().split())
        return result

    def _build_index(self):
        print("🔨 Building BM25 index...")
        self.bm25s = {}
        for field in FIELD_WEIGHTS:
            col = self.df[field].fillna("")
            tokenized = self._col_to_tokens(col)
            self.bm25s[field] = BM25Okapi(tokenized)
        print(f"✅ Index ready — {len(self.df):,} recipes")

    def correct_query(self, query: str) -> tuple[str, str]:
        """Returns (corrected_query, original_query)"""
        tokens = query.lower().split()
        corrected_tokens = []
        for token in tokens:
            correction = self.spell.correction(token)
            # only replace if a correction was found and it's different
            corrected_tokens.append(correction if correction else token)
        corrected = " ".join(corrected_tokens)
        return corrected, query

    def search(self, query: str, top_k: int = 12) -> dict:
        if not query or not query.strip():
            return []

        clean_query = re.sub(r"[^a-z0-9\s]", " ", query.lower()).strip()
        corrected_query, original_query = self.correct_query(clean_query)

        # use corrected query for BM25
        tokens = corrected_query.split()
        combined_scores = np.zeros(len(self.df))

        for field, weight in FIELD_WEIGHTS.items():
            scores = self.bm25s[field].get_scores(tokens)
            combined_scores += weight * scores

        top_indices = np.argpartition(combined_scores, -top_k)[-top_k:]
        top_indices = top_indices[np.argsort(combined_scores[top_indices])[::-1]]
        top_indices = [i for i in top_indices if combined_scores[i] > 0]

        if not top_indices:
            return []

        max_score = combined_scores[top_indices[0]]

        # tell frontend if the query was corrected
        did_correct = corrected_query != original_query

        results = []
        for rank, idx in enumerate(top_indices, start=1):
            row = self.df.iloc[idx]
            ingredients = row.get("RecipeIngredientParts", [])
            ingredients_str = ", ".join(ingredients) if isinstance(ingredients, list) else str(ingredients)

            results.append({
                "Rank": int(rank),
                "Score": float(round(float(combined_scores[idx]) / max_score, 4)),
                "RecipeId": int(row.get("RecipeId")) if row.get("RecipeId") is not None else None,
                "Name": str(row.get("Name", "")),
                "TotalTime": str(row.get("TotalTime", "")),
                "RecipeCategory": str(row.get("RecipeCategory", "Uncategorized")),
                "Ingredients": ingredients_str,
                "Images": str(row.get("Images", "")),
                "Description": str(row.get("Description", "")),
                "AggregatedRating": float(row.get("AggregatedRating", 0) or 0),
                "ReviewCount": int(row.get("ReviewCount", 0) or 0),
                "Instructions": str(row.get("RecipeInstructions", "")),
            })

        return {
            "results": results,
            "corrected_query": corrected_query if did_correct else None,
            "original_query": original_query,
        }