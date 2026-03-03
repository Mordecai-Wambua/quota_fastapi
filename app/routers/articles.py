from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from .. import schemas, crud, deps

router = APIRouter(
    prefix="/api/articles",
    tags=["articles"],
)

@router.get("/", response_model=schemas.ArticlePagination, status_code=status.HTTP_200_OK)
async def read_articles(
        category: str = None,
        skip: int = 0,
        limit: int = 10, # Suggested smaller limit for infinite scroll
        db: AsyncSession = Depends(deps.get_db),
        current_user=Depends(deps.get_optional_current_user)
):
    user_id = current_user.id if current_user else None
    articles, total = await crud.get_articles(db, category=category, skip=skip, limit=limit, user_id=user_id)

    # Helper to build the next/previous URLs
    def build_page_url(new_skip: int):
        if new_skip < 0 or new_skip >= total:
            return None
        cat_query = f"&category={category}" if category else ""
        return f"/api/articles/?skip={new_skip}&limit={limit}{cat_query}"

    return {
        "count": total,
        "next": build_page_url(skip + limit),
        "previous": build_page_url(skip - limit),
        "results": articles
    }
# @router.get("/", response_model=List[schemas.ArticlePreview], status_code=status.HTTP_200_OK)
# async def read_articles(
#         category: str = None,
#         skip: int = 0,
#         limit: int = 100,
#         db: AsyncSession = Depends(deps.get_db),
#         current_user=Depends(deps.get_optional_current_user)
# ):
#     user_id = current_user.id if current_user else None
#     articles = await crud.get_articles(db, category=category, skip=skip, limit=limit, user_id=user_id)
#     return articles


@router.post("/", response_model=schemas.ArticleResponse, status_code=status.HTTP_201_CREATED)
async def create_article(article: schemas.ArticleCreate, db: AsyncSession = Depends(deps.get_db),
                         current_user=Depends(deps.get_current_user)):
    return await crud.create_article(db=db, article=article, user_id=current_user.id)


@router.get("/{slug}/", response_model=schemas.ArticleResponse)
async def read_article(slug: str, db: AsyncSession = Depends(deps.get_db)):
    article = await crud.get_article_by_slug(db, slug=slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return article


@router.patch("/{slug}/", response_model=schemas.ArticleResponse)
async def update_article(slug: str, article_update: schemas.ArticleUpdate, db: AsyncSession = Depends(deps.get_db),
                         current_user=Depends(deps.get_current_user)):
    article = await crud.get_article_by_slug(db, slug=slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")

    if article.author_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to update this article")

    return await crud.update_article(db=db, article=article, updates=article_update)


@router.delete("/{slug}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_article(slug: str, db: AsyncSession = Depends(deps.get_db),
                         current_user=Depends(deps.get_current_user)):
    article = await crud.get_article_by_slug(db, slug=slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")

    if article.author_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this article")

    await crud.delete_article(db=db, article=article)
    return None


@router.post("/{slug}/save", status_code=status.HTTP_200_OK)
async def save_article_route(slug: str, db: AsyncSession = Depends(deps.get_db),
                             current_user=Depends(deps.get_current_user)):
    article = await crud.get_article_by_slug(db, slug=slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")

    is_saved = await crud.check_article_saved(db, article_id=article.id, user_id=current_user.id)
    if is_saved:
        return {"message": "Article is already saved"}

    await crud.save_article(db, article_id=article.id, user_id=current_user.id)
    return {"message": "Article saved successfully"}


@router.delete("/{slug}/save", status_code=status.HTTP_200_OK)
async def unsave_article_route(slug: str, db: AsyncSession = Depends(deps.get_db),
                               current_user=Depends(deps.get_current_user)):
    article = await crud.get_article_by_slug(db, slug=slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")

    await crud.unsave_article(db, article_id=article.id, user_id=current_user.id)
    return {"message": "Article removed from saved list"}