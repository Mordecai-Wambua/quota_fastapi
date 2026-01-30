from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from .. import schemas, crud, deps
from ..models import Article

# Router for /api/users
router = APIRouter(
    prefix="/api/users",
    tags=["users"],
)

@router.get("/{user_id}/articles/", response_model=List[schemas.ArticleResponse])
def read_user_articles(user_id: int, db: Session = Depends(deps.get_db)):
    # Using strict SQL query here for simplicity, or could move to CRUD
    from .. import models
    return db.query(models.Article).filter(models.Article.author_id == user_id).all()

# Router for /api/me (User Specific Features)
me_router = APIRouter(
    prefix="/api/me",
    tags=["me"],
)

@me_router.get("/saved/", response_model=List[schemas.ArticleResponse])
def read_my_saved_articles(current_user = Depends(deps.get_current_user)):
    return current_user.saved_reading_list

@me_router.get("/articles/", response_model=List[schemas.ArticleResponseMin])
def read_my_articles(current_user = Depends(deps.get_current_user)):
    return current_user.articles
