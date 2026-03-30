import pytest
from unittest.mock import MagicMock, patch
import pandas as pd
import numpy as np

@pytest.fixture
def mock_search_engine():
    with patch("services.search_service.pickle.load") as mock_load, \
         patch("builtins.open"), \
         patch("services.search_service.BM25Okapi"), \
         patch("services.search_service.SpellChecker"):

        mock_df = pd.DataFrame({
            "RecipeId": [1, 2, 3],
            "Name": ["Chocolate Cake", "Vanilla Ice Cream", "Apple Pie"],
            "Name_clean": ["chocolate cake", "vanilla ice cream", "apple pie"],
            "RecipeIngredientParts": [["flour", "sugar"], ["cream", "vanilla"], ["apple", "sugar"]],
            "RecipeIngredientParts_clean": ["flour sugar", "cream vanilla", "apple sugar"],
            "RecipeInstructions": ["Mix and bake", "Freeze", "Bake"],
            "RecipeInstructions_clean": ["mix and bake", "freeze", "bake"],
            "RecipeCategory": ["Desserts", "Desserts", "Desserts"],
            "Images": ["http://img1.jpg", "http://img2.jpg", "http://img3.jpg"],
            "Description": ["Desc 1", "Desc 2", "Desc 3"],
            "AggregatedRating": [4.5, 4.0, 3.5],
            "ReviewCount": [10, 5, 8],
            "TotalTime": ["30 minutes", "60 minutes", "45 minutes"],
        })
        mock_load.return_value = mock_df

        mock_df = pd.concat([mock_df] * 5, ignore_index=True)

        from services.search_service import RecipeSearchEngine
        engine = RecipeSearchEngine.__new__(RecipeSearchEngine)
        engine.df = mock_df
        engine.spell = MagicMock()
        engine.spell.correction.side_effect = lambda x: x
        engine.bm25s = {
            "Name_clean": MagicMock(),
            "RecipeIngredientParts_clean": MagicMock(),
            "RecipeInstructions_clean": MagicMock(),
        }
        for bm25 in engine.bm25s.values():
            bm25.get_scores.return_value = np.array([1.0, 0.5, 0.2])
        yield engine

class TestSearchEngine:
    def test_search_returns_dict(self, mock_search_engine):
        result = mock_search_engine.search("chocolate")
        assert isinstance(result, dict)
        assert "results" in result

    def test_search_empty_query(self, mock_search_engine):
        result = mock_search_engine.search("")
        assert result == []

    def test_search_returns_results(self, mock_search_engine):
        result = mock_search_engine.search("cake")
        assert len(result["results"]) > 0

    def test_search_result_fields(self, mock_search_engine):
        result = mock_search_engine.search("cake")
        if result["results"]:
            r = result["results"][0]
            assert "RecipeId" in r
            assert "Name" in r
            assert "Score" in r
            assert "Rank" in r

    def test_correct_query_no_change(self, mock_search_engine):
        mock_search_engine.spell.correction.side_effect = lambda x: x
        corrected, original = mock_search_engine.correct_query("cake")
        assert original == "cake"

    def test_correct_query_fixes_typo(self, mock_search_engine):
        mock_search_engine.spell.correction.side_effect = lambda x: "cake" if x == "cak" else x
        corrected, original = mock_search_engine.correct_query("cak")
        assert corrected == "cake"
        assert original == "cak"