# FastAPI Backend Design

This document outlines the **SQLAlchemy (ORM)** models and **API Endpoints** required to power the Quota blog.

## 1. Database Models (`models.py`)

We use **SQLAlchemy** for the database models. This assumes a PostgreSQL database, but works with SQLite too.

```python
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, Text, DateTime, Table
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base

# Join Table for Saved Articles
saved_articles = Table(
    "saved_articles",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id")),
    Column("article_id", Integer, ForeignKey("articles.id")),
    Column("saved_at", DateTime(timezone=True), server_default=func.now())
)

# Join Table for Followers
followers = Table(
    "followers",
    Base.metadata,
    Column("follower_id", Integer, ForeignKey("users.id")),
    Column("followed_id", Integer, ForeignKey("users.id")),
    Column("followed_at", DateTime(timezone=True), server_default=func.now())
)

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String, nullable=True) # Null for OAuth users
    
    first_name = Column(String)
    last_name = Column(String)
    bio = Column(Text, nullable=True)
    image = Column(String, nullable=True)
    location = Column(String, nullable=True)
    website = Column(String, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relations
    articles = relationship("Article", back_populates="author")
    sessions = relationship("Session", back_populates="user")
    accounts = relationship("SocialAccount", back_populates="user")
    
    # Many-to-Many
    saved_reading_list = relationship("Article", secondary=saved_articles, back_populates="saved_by_users")
    
    # Self-Referential Many-to-Many
    following = relationship(
        "User",
        secondary=followers,
        primaryjoin=(followers.c.follower_id == id),
        secondaryjoin=(followers.c.followed_id == id),
        backref="followers"
    )

class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True) # e.g. "Technology"
    slug = Column(String, unique=True, index=True) # e.g. "technology"
    
    articles = relationship("Article", back_populates="category")

class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String, unique=True, index=True)
    title = Column(String)
    description = Column(Text)
    content = Column(Text) # HTML or JSON
    featured = Column(Boolean, default=False)
    read_time = Column(String, default="5 min")
    view_count = Column(Integer, default=0)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Foreign Keys
    author_id = Column(Integer, ForeignKey("users.id"))
    category_id = Column(Integer, ForeignKey("categories.id"))

    # Relations
    author = relationship("User", back_populates="articles")
    category = relationship("Category", back_populates="articles")
    saved_by_users = relationship("User", secondary=saved_articles, back_populates="saved_reading_list")

class Session(Base):
    __tablename__ = "sessions"
    id = Column(Integer, primary_key=True, index=True)
    session_token = Column(String, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    
    ip = Column(String, nullable=True)
    device = Column(String, nullable=True)
    browser = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    last_active = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="sessions")

class SocialAccount(Base):
    __tablename__ = "social_accounts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    provider = Column(String) # "google", "github"
    provider_id = Column(String) # unique ID from provider
    
    user = relationship("User", back_populates="accounts")
```

---

## 2. API Endpoints

These endpoints exactly match the functionality required by your Next.js `lib/api.ts`.

### Authentication (`/api/auth`)

| Method | Endpoint | Description | Frontend Function |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/login` | Login with email/pass. Returns JWT access/refresh. | `login` |
| `POST` | `/api/auth/register` | Create new account. | `register` |
| `POST` | `/api/auth/logout` | Invalidate current session. | `logout` |
| `GET` | `/api/auth/me` | Get current user's profile. | `getCurrentUser`, `profile` |
| `PATCH` | `/api/auth/me` | Update profile (bio, name, image). | `updateProfile` |
| `DELETE` | `/api/auth/me` | Delete own account. | `deleteAccount` |
| `POST` | `/api/auth/password` | Change password. | `changePassword` |

### Articles (`/api/articles`)

| Method | Endpoint | Description | Frontend Function |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/articles` | List articles. Query params: `category`, `page`. | `getArticles` |
| `POST` | `/api/articles` | Create new article. | `createArticle` |
| `GET` | `/api/articles/{slug}` | Get single article details. | `getArticle` |
| `PATCH` | `/api/articles/{slug}` | Update article. | `updateArticle` |
| `DELETE` | `/api/articles/{slug}` | Delete article. | `deleteArticle` |

### User Features

| Method | Endpoint | Description | Frontend Function |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/users/{id}/articles` | Get articles written by a specific user. | `userArticles` |
| `GET` | `/api/me/saved` | Get current user's *Reading List* (Saved Articles). | `getSavedArticles` |
| `POST` | `/api/articles/{slug}/save` | Add article to reading list. | *(New)* |
| `DELETE` | `/api/articles/{slug}/save` | Remove article from reading list. | *(New)* |

### Sessions & Security (`/api/security`)

| Method | Endpoint | Description | Frontend Function |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/security/sessions` | List active device sessions. | `getSessions` |
| `DELETE` | `/api/security/sessions/{id}` | Revoke a specific session. | `terminateSession` |
| `GET` | `/api/security/social` | List linked social accounts. | `socialAccounts` |
| `POST` | `/api/security/social/{provider}`| Link a new provider (Google/GitHub). | `linkToGoogle` |
| `DELETE` | `/api/security/social/{id}` | Unlink a provider. | `unlinkSocial` |

---

## 3. Pydantic Schemas (`schemas.py`)

Minimal Pydantic models for validation.

```python
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime

class UserBase(BaseModel):
    email: EmailStr
    first_name: str
    last_name: str

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: int
    bio: Optional[str] = None
    image: Optional[str] = None
    # ... any other fields
    class Config:
        orm_mode = True

class ArticleCreate(BaseModel):
    title: str
    description: str
    content: str # Expects generated HTML or JSON string
    category: str # Pass category name, backend resolves to ID
    featured: bool = False

class ArticleResponse(BaseModel):
    slug: str
    title: str
    description: str
    content: str
    created_at: datetime
    author: UserResponse
    class Config:
        orm_mode = True
```
