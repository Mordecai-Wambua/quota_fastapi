from sqlalchemy.orm import Session
from . import models, schemas, auth

def get_user(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = auth.get_password_hash(user.password)
    db_user = models.User(
        email=user.email,
        hashed_password=hashed_password,
        first_name=user.first_name,
        last_name=user.last_name
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def create_social_user(db: Session, email: str, first_name: str, last_name: str):
    db_user = models.User(
        email=email,
        hashed_password=None,
        first_name=first_name,
        last_name=last_name
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def update_user(db: Session, user: models.User, updates: schemas.UserUpdate):
    for key, value in updates.model_dump(exclude_unset=True).items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user

def get_articles(db: Session, category: str = None, skip: int = 0, limit: int = 100):
    query = db.query(models.Article)
    if category:
        query = query.filter(models.Article.category == category)
    return query.offset(skip).limit(limit).all()

def get_article_by_slug(db: Session, slug: str):
    return db.query(models.Article).filter(models.Article.slug == slug).first()

def create_article(db: Session, article: schemas.ArticleCreate, user_id: int):
    # Determine slug (simple implementation)
    slug = article.title.lower().replace(" ", "-")
    # Check uniqueness of slug logic omitted for brevity
    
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
    db.commit()
    db.refresh(db_article)
    return db_article

def update_article(db: Session, article: models.Article, updates: schemas.ArticleUpdate):
    update_data = updates.model_dump(exclude_unset=True)
    
    # Handle content serialization
    if "content" in update_data and not isinstance(update_data["content"], str):
        import json
        update_data["content"] = json.dumps(update_data["content"])

    for key, value in update_data.items():
        setattr(article, key, value)
    
    db.commit()
    db.refresh(article)
    return article

def delete_article(db: Session, article: models.Article):
    db.delete(article)
    db.commit()
