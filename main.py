from fastapi import FastAPI, HTTPException, Query
from database.db import SessionLocal, engine, Base
import database.models as models

from auth.schemas import UserRegister, UserLogin
from auth.auth import hash_password, verify_password, create_access_token
from fastapi.middleware.cors import CORSMiddleware
from services.recipe_service import get_recipes
from services.search_service import RecipeSearchEngine
from contextlib import asynccontextmanager
from typing import Optional, AsyncGenerator


app = FastAPI()
search_engine: RecipeSearchEngine = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global search_engine
    search_engine = RecipeSearchEngine()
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

@app.get("/recipes")
def fetch_recipes(page: int = 1, limit: int = 8):
    return get_recipes(page, limit)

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
    results = search_engine.search(query=q, top_k=top_k)
    return {"query": q, "total": len(results), "results": results}