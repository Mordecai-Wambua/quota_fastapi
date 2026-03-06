from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from .. import schemas, deps, models

# Router for /api/users
router = APIRouter(
    prefix="/api/users",
    tags=["users"],
)

@router.get("/{user_id}/articles/", response_model=List[schemas.ArticleResponseMin])
async def read_user_articles(user_id: int, db: AsyncSession = Depends(deps.get_db)):
    result = await db.execute(select(models.Article).options(selectinload(models.Article.author)).filter(models.Article.author_id == user_id))
    return result.scalars().all()

# Router for /api/me (User Specific Features)
me_router = APIRouter(
    prefix="/api/me",
    tags=["me"],
)

@me_router.get("/saved/", response_model=List[schemas.LoggedInArticleResponse])
async def read_my_saved_articles(current_user=Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
    stmt = (
        select(models.Article)
        .options(selectinload(models.Article.author))
        .join(models.saved_articles, models.Article.id == models.saved_articles.c.article_id)
        .filter(models.saved_articles.c.user_id == current_user.id)
        # Order by when the user saved it, newest first
        .order_by(models.saved_articles.c.saved_at.desc())
    )

    result = await db.execute(stmt)
    return result.scalars().all()

@me_router.get("/articles/", response_model=List[schemas.LoggedInArticleResponse])
async def read_my_articles(current_user=Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
    # Explicit query for own articles
    stmt = select(models.Article).filter(models.Article.author_id == current_user.id).order_by(
        models.Article.created_at.desc())

    result = await db.execute(stmt)
    return result.scalars().all()
