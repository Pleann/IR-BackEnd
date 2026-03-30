import pytest
import pandas as pd
from unittest.mock import patch, MagicMock

@pytest.fixture
def mock_recommender():
    mock_df = pd.DataFrame({
        "recipe_id": [1, 2, 3, 4, 5],
        "name": ["Cake", "Pie", "Soup", "Salad", "Pasta"],
        "images": ["http://img1.jpg"] * 5,
        "description": ["Desc"] * 5,
        "category": ["Desserts", "Desserts", "Soups", "Salads", "Italian"],
        "ingredient_parts": ["flour, sugar"] * 5,
        "instructions": ["Mix well"] * 5,
    })

    with patch("services.recommender_service.pd.read_csv", return_value=mock_df):
        from services.recommender_service import RecommenderService
        service = RecommenderService.__new__(RecommenderService)
        service.df = mock_df
        yield service

class TestRecommenderService:
    def test_get_random_returns_list(self, mock_recommender):
        result = mock_recommender.get_random(limit=3)
        assert isinstance(result, list)
        assert len(result) <= 3

    def test_get_random_excludes_ids(self, mock_recommender):
        result = mock_recommender.get_random(limit=5, exclude_ids={1, 2, 3})
        ids = [r["recipe_id"] for r in result]
        assert 1 not in ids
        assert 2 not in ids

    def test_get_by_category(self, mock_recommender):
        result = mock_recommender.get_by_category("Desserts", limit=5)
        assert all(r["category"] == "Desserts" for r in result)

    def test_get_by_category_not_found(self, mock_recommender):
        result = mock_recommender.get_by_category("NonExistent", limit=3)
        assert isinstance(result, list)

    def test_get_top_category(self, mock_recommender):
        top = mock_recommender.get_top_category([1, 2])
        assert top == "Desserts"

    def test_get_top_category_empty(self, mock_recommender):
        top = mock_recommender.get_top_category([])
        assert top is None

    def test_recommend_from_ids_returns_list(self, mock_recommender):
        result = mock_recommender.recommend_from_ids([1, 2], limit=3)
        assert isinstance(result, list)

    def test_recommend_from_ids_excludes_seeds(self, mock_recommender):
        result = mock_recommender.recommend_from_ids([1, 2], limit=5)
        ids = [r["recipe_id"] for r in result]
        assert 1 not in ids
        assert 2 not in ids

    def test_recommend_from_ids_empty(self, mock_recommender):
        result = mock_recommender.recommend_from_ids([])
        assert result == []

    def test_serialize_fields(self, mock_recommender):
        row = mock_recommender.df.iloc[0]
        result = mock_recommender._serialize(row)
        assert "recipe_id" in result
        assert "name" in result
        assert "images" in result
        assert "category" in result
        assert "ingredient_parts" in result
        assert "instructions" in result