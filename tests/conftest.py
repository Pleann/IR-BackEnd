import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from unittest.mock import MagicMock, patch
from database.db import Base
from database import models
from auth.auth import hash_password, create_access_token

# Use in-memory SQLite for tests
TEST_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=engine)

@pytest.fixture(scope="session", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()

@pytest.fixture
def client():
    # mock heavy services so tests don't load pkl/csv
    mock_search = MagicMock()
    mock_search.search.return_value = {
        "results": [
            {
                "Rank": 1, "Score": 1.0, "RecipeId": 1,
                "Name": "Test Recipe", "TotalTime": "30 minutes",
                "RecipeCategory": "Desserts", "Ingredients": "sugar, flour",
                "Images": "", "Description": "A test recipe",
                "AggregatedRating": 4.5, "ReviewCount": 10,
                "Instructions": "Mix and bake."
            }
        ],
        "corrected_query": None,
        "original_query": "test"
    }
    mock_search.df = MagicMock()

    mock_recommender = MagicMock()
    mock_recommender.recommend_from_ids.return_value = []
    mock_recommender.get_random.return_value = []
    mock_recommender.get_by_category.return_value = []
    mock_recommender.get_top_category.return_value = None
    mock_recommender.df = MagicMock()

    with patch("main.search_engine", mock_search), \
         patch("main.recommender", mock_recommender):
        from main import app
        from main import get_db, get_current_user

        def override_get_db():
            session = TestingSessionLocal()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db

        with TestClient(app) as c:
            yield c

        app.dependency_overrides.clear()

@pytest.fixture
def test_user(db):
    user = models.User(
        username="testuser",
        email="test@example.com",
        password_hash=hash_password("password123")
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    yield user
    db.delete(user)
    db.commit()

@pytest.fixture
def auth_token(test_user):
    return create_access_token({"user_id": test_user.user_id})

@pytest.fixture
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}"}