from sqlalchemy import Column, Integer, String, Text, ForeignKey, TIMESTAMP, CheckConstraint, UniqueConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from database.db import Base


# =========================
# USERS
# =========================
class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now())

    # relationships
    folders = relationship("Folder", back_populates="user", cascade="all, delete")
    bookmarks = relationship("Bookmark", back_populates="user", cascade="all, delete")


# =========================
# FOLDERS
# =========================
class Folder(Base):
    __tablename__ = "folders"

    folder_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    folder_name = Column(String(255), nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now())

    # constraints
    __table_args__ = (
        UniqueConstraint("user_id", "folder_name", name="unique_user_folder"),
        Index("idx_folders_user", "user_id"),
    )

    # relationships
    user = relationship("User", back_populates="folders")
    bookmarks = relationship("Bookmark", back_populates="folder")


# =========================
# BOOKMARKS
# =========================
class Bookmark(Base):
    __tablename__ = "bookmarks"

    bookmark_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    recipe_id = Column(Integer, nullable=False)
    folder_id = Column(Integer, ForeignKey("folders.folder_id", ondelete="SET NULL"), nullable=True)
    rating = Column(Integer)
    recipe_name = Column(String(500), nullable=True)
    recipe_image = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    recipe_category = Column(String(255), nullable=True)
    recipe_ingredients = Column(Text, nullable=True)
    recipe_instructions = Column(Text, nullable=True)

    # constraints
    __table_args__ = (
        UniqueConstraint("user_id", "recipe_id", name="unique_user_recipe"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="rating_range"),
        Index("idx_bookmarks_user", "user_id"),
    )

    # relationships
    user = relationship("User", back_populates="bookmarks")
    folder = relationship("Folder", back_populates="bookmarks")