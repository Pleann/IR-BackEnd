from fastapi import FastAPI, HTTPException, Query, Depends, Header
from database.db import SessionLocal, engine, Base
import database.models as models

from auth.schemas import UserRegister, UserLogin
from auth.auth import hash_password, verify_password, create_access_token
from fastapi.middleware.cors import CORSMiddleware
from services.recipe_service import get_recipes
from services.search_service import RecipeSearchEngine
from contextlib import asynccontextmanager
from typing import Optional, AsyncGenerator
from auth.auth import decode_token
from services.recommender_service import RecommenderService


search_engine: RecipeSearchEngine = None
recommender: RecommenderService = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global search_engine
    search_engine = RecipeSearchEngine()
    yield

@asynccontextmanager
async def lifespan(app: FastAPI):
    global search_engine, recommender
    search_engine = RecipeSearchEngine()
    recommender = RecommenderService()
    yield

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

origins = [
    "http://localhost:5173",
]

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(token: str = Header(..., alias="Authorization")):
    try:
        payload = decode_token(token.replace("Bearer ", ""))
        return payload["user_id"]
    except:
        raise HTTPException(status_code=401, detail="Invalid token")

@app.get("/recipes")
def fetch_recipes(page: int = 1, limit: int = 8):
    return get_recipes(page, limit)

@app.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: int):
    if search_engine is None:
        raise HTTPException(status_code=503, detail="Search engine not ready")
    # search by RecipeId in the 150k sample
    match = search_engine.df[search_engine.df["RecipeId"] == recipe_id]
    if match.empty:
        # return a placeholder instead of 404 so frontend doesn't break
        return {
            "RecipeId": recipe_id,
            "Name": f"Recipe #{recipe_id}",
            "Images": "",
            "Description": "This recipe is not available in the current index.",
            "RecipeCategory": "",
            "Ingredients": "",
            "TotalTime": "",
            "AggregatedRating": 0.0,
        }
    row = match.iloc[0]
    ingredients = row.get("RecipeIngredientParts", [])
    return {
        "RecipeId": int(row["RecipeId"]),
        "Name": str(row.get("Name", "")),
        "Images": str(row.get("Images", "")),
        "Description": str(row.get("Description", "")),
        "RecipeCategory": str(row.get("RecipeCategory", "")),
        "Ingredients": ", ".join(ingredients) if isinstance(ingredients, list) else str(ingredients),
        "Instructions": str(row.get("RecipeInstructions", "")),
        "TotalTime": str(row.get("TotalTime", "")),
        "AggregatedRating": float(row.get("AggregatedRating", 0) or 0),
    }

@app.post("/register")
def register(user: UserRegister):
    db = SessionLocal()

    # check existing user
    existing = db.query(models.User).filter(
        (models.User.email == user.email) |
        (models.User.username == user.username)
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="User already exists")

    new_user = models.User(
        username=user.username,
        email=user.email,
        password_hash=hash_password(user.password)
    )

    db.add(new_user)
    db.commit()

    return {"message": "User created successfully"}

@app.post("/login")
def login(user: UserLogin):
    db = SessionLocal()

    db_user = db.query(models.User).filter(
        models.User.email == user.email
    ).first()

    if not db_user or not verify_password(user.password, db_user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"user_id": db_user.user_id})

    return {"access_token": token, "token_type": "bearer"}

@app.get("/search")
def search(q: str = Query(..., min_length=1), top_k: int = 12):
    if search_engine is None:
        raise HTTPException(status_code=503, detail="Search engine not ready")
    result = search_engine.search(query=q, top_k=top_k)
    return {"query": q, "total": len(result["results"]), **result}

@app.get("/folders")
def get_folders(user_id: int = Depends(get_current_user)):
    # print("user_id from token:", user_id)
    db = SessionLocal()
    folders = db.query(models.Folder).filter(models.Folder.user_id == user_id).all()
    return [{"folder_id": f.folder_id, "folder_name": f.folder_name, "created_at": str(f.created_at)} for f in folders]

@app.post("/folders")
def create_folder(data: dict, user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    existing = db.query(models.Folder).filter(
        models.Folder.user_id == user_id,
        models.Folder.folder_name == data["folder_name"]
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Folder already exists")
    folder = models.Folder(user_id=user_id, folder_name=data["folder_name"])
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return {"folder_id": folder.folder_id, "folder_name": folder.folder_name}

@app.put("/folders/{folder_id}")
def rename_folder(folder_id: int, data: dict, user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    folder = db.query(models.Folder).filter(
        models.Folder.folder_id == folder_id,
        models.Folder.user_id == user_id
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    folder.folder_name = data["folder_name"]
    db.commit()
    return {"folder_id": folder.folder_id, "folder_name": folder.folder_name}

@app.delete("/folders/{folder_id}")
def delete_folder(folder_id: int, user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    folder = db.query(models.Folder).filter(
        models.Folder.folder_id == folder_id,
        models.Folder.user_id == user_id
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    # unfolder bookmarks instead of deleting them
    db.query(models.Bookmark).filter(
        models.Bookmark.folder_id == folder_id
    ).update({"folder_id": None})
    db.delete(folder)
    db.commit()
    return {"message": "Folder deleted"}

@app.get("/folders/{folder_id}/bookmarks")
def get_folder_bookmarks(folder_id: int, user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    bookmarks = db.query(models.Bookmark).filter(
        models.Bookmark.user_id == user_id,
        models.Bookmark.folder_id == folder_id
    ).all()
    return [
        {
            "bookmark_id": b.bookmark_id,
            "recipe_id": b.recipe_id,
            "folder_id": b.folder_id,
            "rating": b.rating,
            "recipe_name": b.recipe_name or "",
            "recipe_image": b.recipe_image or "",
            "recipe_category": b.recipe_category or "",
            "recipe_ingredients": b.recipe_ingredients or "",
            "recipe_instructions": b.recipe_instructions or "",
            "created_at": str(b.created_at),
        }
        for b in bookmarks
    ]

@app.get("/bookmarks")
def get_bookmarks(sort: str = "rating", user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    bookmarks = db.query(models.Bookmark).filter(
        models.Bookmark.user_id == user_id
    ).all()

    result = []
    for b in bookmarks:
        result.append({
            "bookmark_id": b.bookmark_id,
            "recipe_id": b.recipe_id,
            "folder_id": b.folder_id,
            "rating": b.rating,
            "created_at": str(b.created_at),
        })

    if sort == "rating":
        result.sort(key=lambda x: x["rating"] or 0, reverse=True)
    else:
        result.sort(key=lambda x: x["created_at"], reverse=True)

    return result

@app.post("/bookmarks")
def create_bookmark(data: dict, user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    existing = db.query(models.Bookmark).filter(
        models.Bookmark.user_id == user_id,
        models.Bookmark.recipe_id == data["recipe_id"]
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Already bookmarked")
    bookmark = models.Bookmark(
        user_id=user_id,
        recipe_id=data["recipe_id"],
        folder_id=data.get("folder_id"),
        rating=data.get("rating"),
        recipe_name = data.get("recipe_name", ""),
        recipe_image = data.get("recipe_image", ""),
        recipe_category=data.get("recipe_category", ""),
        recipe_ingredients=data.get("recipe_ingredients", ""),
        recipe_instructions=data.get("recipe_instructions", ""),
    )
    db.add(bookmark)
    db.commit()
    db.refresh(bookmark)
    return {"bookmark_id": bookmark.bookmark_id, "recipe_id": bookmark.recipe_id}

@app.put("/bookmarks/{bookmark_id}")
def update_bookmark(bookmark_id: int, data: dict, user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    bookmark = db.query(models.Bookmark).filter(
        models.Bookmark.bookmark_id == bookmark_id,
        models.Bookmark.user_id == user_id
    ).first()
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    if "folder_id" in data:
        bookmark.folder_id = data["folder_id"]
    if "rating" in data:
        bookmark.rating = data["rating"]
    db.commit()
    return {"bookmark_id": bookmark.bookmark_id}

@app.delete("/bookmarks/{bookmark_id}")
def delete_bookmark(bookmark_id: int, user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    bookmark = db.query(models.Bookmark).filter(
        models.Bookmark.bookmark_id == bookmark_id,
        models.Bookmark.user_id == user_id
    ).first()
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    db.delete(bookmark)
    db.commit()
    return {"message": "Bookmark deleted"}

@app.get("/recommendations")
def get_recommendations(
    category: str = None,
    user_id: int = Depends(get_current_user)
):
    db = SessionLocal()
    all_bookmarks = db.query(models.Bookmark).filter(
        models.Bookmark.user_id == user_id
    ).all()

    if not all_bookmarks:
        return {
            "all_folders": [],
            "category": [],
            "top_category": None,
            "random": [],
            "has_bookmarks": False
        }

    all_recipe_ids = [b.recipe_id for b in all_bookmarks]
    exclude = set(all_recipe_ids)
    top_category = category if category else recommender.get_top_category(all_recipe_ids)

    return {
        "all_folders": recommender.recommend_from_ids(all_recipe_ids, limit=8),
        "category": recommender.get_by_category(top_category, limit=8, exclude_ids=exclude) if top_category else [],
        "top_category": top_category,
        "random": recommender.get_random(limit=8, exclude_ids=exclude),
        "has_bookmarks": True
    }

@app.get("/folders/{folder_id}/suggestions")
def get_folder_suggestions(folder_id: int, user_id: int = Depends(get_current_user)):
    db = SessionLocal()
    folder_bookmarks = db.query(models.Bookmark).filter(
        models.Bookmark.user_id == user_id,
        models.Bookmark.folder_id == folder_id
    ).all()
    if not folder_bookmarks:
        return {"suggestions": [], "message": "No bookmarks in this folder"}
    recipe_ids = [b.recipe_id for b in folder_bookmarks]
    suggestions = recommender.recommend_from_ids(recipe_ids, limit=8)
    return {"suggestions": suggestions}

@app.get("/categories")
def get_categories(user_id: int = Depends(get_current_user)):
    categories = sorted(recommender.df["category"].dropna().unique().tolist())
    return {"categories": categories}