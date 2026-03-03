from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, Text, DateTime, Table
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base

# Join Table for Saved Articles
saved_articles = Table(
    "saved_articles",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE")),
    Column("article_id", Integer, ForeignKey("articles.id", ondelete="CASCADE")),
    Column("saved_at", DateTime(timezone=True), server_default=func.now())
)

# Join Table for Followers
followers = Table(
    "followers",
    Base.metadata,
    Column("follower_id", Integer, ForeignKey("users.id", ondelete="CASCADE")),
    Column("followed_id", Integer, ForeignKey("users.id", ondelete="CASCADE")),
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

    @property
    def has_password(self):
        return self.hashed_password is not None

    # Relations
    articles = relationship("Article", back_populates="author", cascade="all, delete-orphan", passive_deletes=True)
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    accounts = relationship("SocialAccount", back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    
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

class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String, unique=True, index=True)
    title = Column(String)
    description = Column(Text)
    content = Column(Text) # HTML or JSON
    category = Column(String, index=True) # Changed from ForeignKey to String
    featured = Column(Boolean, default=False)
    read_time = Column(String, default="5 min")
    view_count = Column(Integer, default=0)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Foreign Keys
    author_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))

    # Relations
    author = relationship("User", back_populates="articles")
    saved_by_users = relationship("User", secondary=saved_articles, back_populates="saved_reading_list")

class Session(Base):
    __tablename__ = "sessions"
    id = Column(Integer, primary_key=True, index=True)
    session_token = Column(String, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    
    ip = Column(String, nullable=True)
    device = Column(String, nullable=True)
    browser = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    last_active = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="sessions")

class SocialAccount(Base):
    __tablename__ = "social_accounts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    provider = Column(String) # "google", "github"
    provider_id = Column(String) # unique ID from provider
    
    user = relationship("User", back_populates="accounts")
