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

def get_current_user(token: str = Header(..., alias="Authorization")):
    try:
        payload = decode_token(token.replace("Bearer ", ""))
        return payload["user_id"]
    except:
        raise HTTPException(status_code=401, detail="Invalid token")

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
    result = search_engine.search(query=q, top_k=top_k)
    return {"query": q, "total": len(result["results"]), **result}

@app.get("/folders")
def get_folders(user_id: int = Depends(get_current_user)):
    print("user_id from token:", user_id)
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