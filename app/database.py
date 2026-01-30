from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
import dj_database_url
from app.core.config import settings

# Parse URL with dj_database_url
# settings.SQLALCHEMY_DATABASE_URL is expected to be a standard URL (e.g. postgres://...)
# or we can rely on DATABASE_URL env var if we pass None, but using settings is safer.

db_config = dj_database_url.parse(settings.SQLALCHEMY_DATABASE_URL)

# Construct Async URL
# dj_database_url returns 'django.db.backends.postgresql' for postgres
# We need 'postgresql+asyncpg' for SQLAlchemy Async

if db_config['ENGINE'] == 'django.db.backends.postgresql':
    # Reconstruct URL manually to ensure async driver
    user = db_config['USER']
    password = db_config['PASSWORD']
    host = db_config['HOST']
    port = db_config['PORT']
    name = db_config['NAME']
    
    # Handle optional parts
    creds = f"{user}:{password}" if password else user
    netloc = f"{creds}@{host}:{port}" if port else f"{creds}@{host}"
    
    SQLALCHEMY_DATABASE_URL = f"postgresql+asyncpg://{netloc}/{name}"
    connect_args = {}

elif db_config['ENGINE'] == 'django.db.backends.sqlite3':
    # SQLite
    # NAME is the path
    name = db_config['NAME']
    SQLALCHEMY_DATABASE_URL = f"sqlite+aiosqlite:///{name}"
    connect_args = {"check_same_thread": False}

else:
    # Fallback or unknown
    # Try to use the original URL and replace protocol if possible
    # But dj_database_url might have stripped protocol.
    raise ValueError(f"Unsupported database engine: {db_config['ENGINE']}")


engine = create_async_engine(
    SQLALCHEMY_DATABASE_URL, connect_args=connect_args
)
AsyncSessionLocal = sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False)

Base = declarative_base()
