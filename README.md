# Quota API (FastAPI Backend)

An asynchronous REST API powering the **Quota** publishing platform — built with **FastAPI**, **SQLAlchemy 2.0 (Async)**, **PostgreSQL (`asyncpg`)**, and **HttpOnly cookie JWT authentication** with per-device session tracking and Google OAuth.

> **Companion Frontend:** [`quota_revised`](https://github.com/Mordecai-Wambua/quota_revised) (Next.js 16 App Router, React 19, TypeScript, Tiptap v3, GCS)

---

## System Architecture

```mermaid
flowchart LR
    Client["Next.js 16 Client (quota_revised)"] -->|HttpOnly Cookies + JSON| API["FastAPI App (Async)"]
    API --> Deps["Auth Dependencies\nget_current_user / get_optional_current_user"]
    API --> AuthR["/api/auth\nLogin · Refresh · Google OAuth"]
    API --> ArtR["/api/articles\nCRUD · Bookmarks · Tags"]
    API --> UserR["/api/users & /me\nProfiles · Account Deletion"]
    API --> SecR["/api/security\nActive Sessions · Social Links"]
    AuthR --> Pool["run_in_threadpool\n(Bcrypt Hashing)"]
    AuthR --> Google["Google OAuth2"]
    AuthR & ArtR & UserR & SecR --> ORM["SQLAlchemy 2.0 AsyncSession"]
    ORM --> DB[("PostgreSQL (asyncpg)\nor SQLite (aiosqlite)")]
```

---

## Architecture & Tech Design Decisions

1. **Fully Async I/O Stack (`FastAPI` + `SQLAlchemy 2.0 Async` + `asyncpg`)**
   - Uses `create_async_engine` and `AsyncSession` across all routers so database queries never block the event loop.
   - Standard `DATABASE_URL` strings are parsed via `dj-database-url` and automatically mapped to `postgresql+asyncpg://` in production or `sqlite+aiosqlite:///` for zero-config local development.

2. **Non-Blocking Password Verification (`run_in_threadpool`)**
   - Bcrypt hashing is intentionally CPU-bound. Running it directly inside an `async def` route stalls the entire event loop under concurrent logins; offloading it via `fastapi.concurrency.run_in_threadpool` keeps request latency predictable.

3. **HttpOnly Cookie Auth + Graceful Guest Degradation**
   - Access and refresh JWTs are stored in **HttpOnly cookies** rather than `localStorage` to mitigate XSS token theft.
   - Exposes two composable dependencies in `app/deps.py`:
     - `get_current_user` — strict `401` guard for write/account routes.
     - `get_optional_current_user` — degrades cleanly to `None` for public reading routes so feeds and articles can still compute personalized state (e.g., saved/bookmarked status) for signed-in readers without blocking guests.

4. **Server-Tracked Device Sessions & Remote Revocation**
   - Pure stateless JWTs cannot be revoked before expiry. Each login records a `Session` row (device/IP via `user-agents`) and embeds `session_id` in the JWT payload, enabling `GET /api/security/sessions/` (marking `is_current`) and `DELETE /api/security/sessions/{session_id}/` for instant remote sign-out.

5. **Strict Environment Validation & Cascade Integrity**
   - Configuration is validated at startup via `pydantic-settings` (`app/core/config.py`), failing fast on missing secrets or CORS origins.
   - Deleting a user cascades cleanly across articles, active sessions, and linked social accounts.

---

## Tech Stack

- **Framework:** FastAPI (`>=0.128`), Python 3.13+, `uv`
- **Database & ORM:** SQLAlchemy 2.0 (Async), `asyncpg` (PostgreSQL), `aiosqlite` (SQLite)
- **Auth & Security:** `python-jose` (JWT), `passlib` / `bcrypt`, `google-auth`, `user-agents`
- **Config & Validation:** Pydantic v2, `pydantic-settings`

---

## Project Structure

```text
quota_fastapi/
├── app/
│   ├── core/
│   │   └── config.py         # Typed pydantic-settings environment config
│   ├── routers/
│   │   ├── auth.py           # Login, registration, refresh, Google OAuth
│   │   ├── articles.py       # Article CRUD, bookmarks / reading list
│   │   ├── users.py          # Public profiles & /me endpoints
│   │   └── security.py       # Active session listing/revocation & linked accounts
│   ├── auth.py               # JWT creation & password helpers
│   ├── crud.py               # Async database operations
│   ├── database.py           # Async engine & driver auto-mapping
│   ├── deps.py               # DB session & strict/optional cookie auth dependencies
│   ├── main.py               # FastAPI app, lifespan table init, CORS
│   ├── models.py             # SQLAlchemy ORM models
│   └── schemas.py            # Pydantic request/response schemas
├── .env.example
├── pyproject.toml
└── uv.lock
```

---

## Local Setup

### Prerequisites
- Python 3.13+
- [`uv`](https://docs.astral.sh/uv/)
- PostgreSQL (optional — SQLite works out of the box for local dev)

### 1. Clone & Install
```bash
git clone https://github.com/Mordecai-Wambua/quota_fastapi.git
cd quota_fastapi
uv sync
```

### 2. Configure Environment
```bash
cp .env.example .env
```

Key variables:
```env
SQLALCHEMY_DATABASE_URL=sqlite:///./quota_blog.db
SECRET_KEY=replace-with-secure-random-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/callback/google
CORS_ORIGINS=["http://localhost:3000"]
ENV=development
```

### 3. Run the Server
```bash
uv run fastapi dev app/main.py
```

- API Root: `http://127.0.0.1:8000`
- Interactive OpenAPI Docs (Swagger): `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

---

## What I Would Add Next (Production Scale)
- **Alembic migrations** instead of `Base.metadata.create_all` in lifespan for zero-downtime schema evolution.
- **Redis-backed rate limiting & token blacklist** for high-throughput auth protection.
- **Automated `pytest` + `httpx.AsyncClient` integration suite** wired into GitHub Actions CI.
