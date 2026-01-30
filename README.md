# Quota Blog Backend

A robust backend API for the Quota Blog platform, built with **FastAPI**, **SQLAlchemy**, and **PostgreSQL/SQLite**.

## Features

- **Authentication & Security**:
  - JWT (JSON Web Token) based authentication (Access & Refresh tokens).
  - Secure password hashing with bcrypt.
  - Google OAuth2 integration.
  - Session management (tracking active sessions by device/IP).
  - **Account Deletion**: Users can delete their accounts (Password verification required for standard accounts).

- **User Management**:
  - User registration and profile management.
  - Social account linking (Google).
  - Avatar, Bio, and social link updates.

- **Content Management**:
  - CRUD operations for Articles.
  - Categories and Tagging (via schemas).
  - "Reading List" functionality (Save/Bookmark articles).

- **Advanced Features**:
  - **Cascade Delete**: Deleting a user automatically cleans up their articles, sessions, and social links.
  - **Environment Configuration**: Fully configurable via `.env` file using `pydantic-settings`.
  - **Database Agnostic**: Supports both SQLite (dev) and PostgreSQL (production).

## Tech Stack

- **Framework**: FastAPI
- **Database**: SQLAlchemy ORM (SQLite / PostgreSQL)
- **Validation**: Pydantic
- **Auth**: Python-Jose (JWT), Passlib (Bcrypt), Google Authentication
- **Package Manager**: UV / Pip

## Getting Started

### 1. Prerequisites
- Python 3.13+
- PostgreSQL (optional, defaults to SQLite)

### 2. Installation
Clone the repository and install dependencies:

```bash
# Using pip
pip install -r requirements.txt

# OR using uv (recommended)
uv sync
```

### 3. Configuration
Create a `.env` file in the root directory. You can use the example provided:

```bash
cp .env.example .env
```

Edit `.env` to configure your database and secrets:

```ini
# Database (SQLite by default, uncomment for Postgres)
# SQLALCHEMY_DATABASE_URL=sqlite:///./quota_blog.db
SQLALCHEMY_DATABASE_URL=postgresql://user:password@localhost/dbname

# Security
SECRET_KEY=your_super_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Google OAuth (Optional)
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/callback/google
```

### 4. Running the Application

Start the development server:

```bash
fastapi dev app/main.py
```
OR
```bash
uv run fastapi dev app/main.py
```

The API will be available at [http://127.0.0.1:8000](http://127.0.0.1:8000).

### 5. API Documentation
Interactive API docs are automatically generated and available at:
- **Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

## Project Structure

```
app/
├── core/           # Core configuration (config.py)
├── routers/        # API Routes (auth, users, articles, etc.)
├── models.py       # SQLAlchemy Database Models
├── schemas.py      # Pydantic Schemas (Request/Response)
├── crud.py         # Database CRUD operations
├── auth.py         # Authentication logic (JWT, Hashing)
├── database.py     # Database connection & session
├── deps.py         # Dependency injection (get_db, get_current_user)
└── main.py         # App entry point
```

## Database Migrations
Currently, tables are created automatically on startup via `models.Base.metadata.create_all(bind=engine)`.
For production schema changes, consider setting up Alembic.
