from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import update, delete, insert, and_
from sqlalchemy.orm import selectinload
from . import models, schemas, auth
import re


async def get_user(db: AsyncSession, user_id: int):
    result = await db.execute(select(models.User).filter(models.User.id == user_id))
    return result.scalars().first()


async def get_user_by_email(db: AsyncSession, email: str):
    result = await db.execute(select(models.User).filter(models.User.email == email))
    return result.scalars().first()


async def create_user(db: AsyncSession, user: schemas.UserCreate):
    hashed_password = auth.get_password_hash(user.password)
    db_user = models.User(
        email=user.email,
        hashed_password=hashed_password,
        first_name=user.first_name,
        last_name=user.last_name
    )
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)
    return db_user


async def create_social_user(db: AsyncSession, email: str, first_name: str, last_name: str):
    db_user = models.User(
        email=email,
        hashed_password=None,
        first_name=first_name,
        last_name=last_name
    )
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)
    return db_user


async def update_user(db: AsyncSession, user: models.User, updates: schemas.UserUpdate):
    for key, value in updates.model_dump(exclude_unset=True).items():
        setattr(user, key, value)
    await db.commit()
    await db.refresh(user)
    return user


from sqlalchemy import update, delete, insert, and_, func  # Added func


async def get_articles(db: AsyncSession, category: str = None, skip: int = 0, limit: int = 100, user_id: int = None):
    # 1. Base query for articles
    query = select(models.Article).options(selectinload(models.Article.author)).order_by(
        models.Article.created_at.desc())

    # 2. Count query for total items
    count_query = select(func.count(models.Article.id))

    if category:
        query = query.filter(models.Article.category == category)
        count_query = count_query.filter(models.Article.category == category)

    # 3. Execute total count
    count_result = await db.execute(count_query)
    total_count = count_result.scalar()

    # 4. Handle is_saved logic
    if user_id:
        is_saved_subq = select(models.saved_articles.c.article_id).where(
            and_(
                models.saved_articles.c.user_id == user_id,
                models.saved_articles.c.article_id == models.Article.id
            )
        ).exists()

        query = select(models.Article, is_saved_subq.label("is_saved")).options(
            selectinload(models.Article.author)).order_by(models.Article.created_at.desc())

        if category:
            query = query.filter(models.Article.category == category)

        result = await db.execute(query.offset(skip).limit(limit))
        articles = []
        for article, is_saved in result.all():
            article.is_saved = is_saved
            articles.append(article)
    else:
        result = await db.execute(query.offset(skip).limit(limit))
        articles = result.scalars().all()
        for article in articles:
            article.is_saved = False

    return articles, total_count

# async def get_articles(db: AsyncSession, category: str = None, skip: int = 0, limit: int = 100, user_id: int = None):
#     # If a user is logged in, attach the is_saved subquery
#     if user_id:
#         is_saved_subq = select(models.saved_articles.c.article_id).where(
#             and_(
#                 models.saved_articles.c.user_id == user_id,
#                 models.saved_articles.c.article_id == models.Article.id
#             )
#         ).exists()
#
#         query = select(models.Article, is_saved_subq.label("is_saved")).options(
#             selectinload(models.Article.author)).order_by(models.Article.created_at.desc())
#
#         if category:
#             query = query.filter(models.Article.category == category)
#
#         result = await db.execute(query.offset(skip).limit(limit))
#
#         articles = []
#         for article, is_saved in result.all():
#             article.is_saved = is_saved
#             articles.append(article)
#         return articles
#
#     # If guest, fetch normally and default is_saved to False
#     else:
#         query = select(models.Article).options(selectinload(models.Article.author)).order_by(
#             models.Article.created_at.desc())
#
#         if category:
#             query = query.filter(models.Article.category == category)
#
#         result = await db.execute(query.offset(skip).limit(limit))
#         articles = result.scalars().all()
#         for article in articles:
#             article.is_saved = False
#         return articles


async def get_article_by_slug(db: AsyncSession, slug: str):
    result = await db.execute(
        select(models.Article).options(selectinload(models.Article.author)).filter(models.Article.slug == slug))
    return result.scalars().first()


async def get_unique_slug(db: AsyncSession, title: str) -> str:
    # Basic slugify
    slug = title.lower().strip()
    slug = re.sub(r'[^a-z0-9\-]+', '-', slug)
    slug = slug.strip('-')

    if not slug:
        slug = "article"

    original_slug = slug
    counter = 1

    # Async check loop
    while True:
        result = await db.execute(select(models.Article).filter(models.Article.slug == slug))
        if not result.scalars().first():
            break
        slug = f"{original_slug}-{counter}"
        counter += 1
    return slug


async def create_article(db: AsyncSession, article: schemas.ArticleCreate, user_id: int):
    slug = await get_unique_slug(db, article.title)

    article_data = article.model_dump()
    if not isinstance(article_data["content"], str):
        import json
        article_data["content"] = json.dumps(article_data["content"])

    db_article = models.Article(
        **article_data,
        slug=slug,
        author_id=user_id
    )
    db.add(db_article)
    await db.commit()
    await db.refresh(db_article)
    # Eager load author for response
    result = await db.execute(
        select(models.Article).options(selectinload(models.Article.author)).filter(models.Article.id == db_article.id))
    return result.scalars().first()


async def update_article(db: AsyncSession, article: models.Article, updates: schemas.ArticleUpdate):
    update_data = updates.model_dump(exclude_unset=True)

    # Handle content serialization
    if "content" in update_data and not isinstance(update_data["content"], str):
        import json
        update_data["content"] = json.dumps(update_data["content"])

    for key, value in update_data.items():
        setattr(article, key, value)

    await db.commit()
    await db.refresh(article)
    # Eager load author for response
    result = await db.execute(
        select(models.Article).options(selectinload(models.Article.author)).filter(models.Article.id == article.id))
    return result.scalars().first()


async def delete_article(db: AsyncSession, article: models.Article):
    await db.delete(article)
    await db.commit()


# --- Save / Unsave Article Logic ---

async def check_article_saved(db: AsyncSession, article_id: int, user_id: int) -> bool:
    stmt = select(models.saved_articles).where(
        and_(
            models.saved_articles.c.user_id == user_id,
            models.saved_articles.c.article_id == article_id
        )
    )
    result = await db.execute(stmt)
    return result.first() is not None


async def save_article(db: AsyncSession, article_id: int, user_id: int):
    stmt = insert(models.saved_articles).values(user_id=user_id, article_id=article_id)
    await db.execute(stmt)
    await db.commit()


async def unsave_article(db: AsyncSession, article_id: int, user_id: int):
    stmt = delete(models.saved_articles).where(
        and_(
            models.saved_articles.c.user_id == user_id,
            models.saved_articles.c.article_id == article_id
        )
    )
    await db.execute(stmt)
    await db.commit()