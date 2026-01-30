# Quota Blog Backend

FastAPI backend for Quota Blog, built with SQLAlchemy and Pydantic.

## Quick Start

1. **Install Dependencies**
   Ensure you have Python 3.13+ installed.
   ```bash
   pip install fastapi[standard] sqlalchemy passlib[bcrypt] python-jose[cryptography] python-multipart
   ```
   *Note: usage of a virtual environment is recommended.*

2. **Run the Server**
   ```bash
   fastapi dev app/main.py
   ```

3. **Explore the API**
   Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) to see the interactive Swagger UI.

## Structure

- `app/models.py`: Database models
- `app/schemas.py`: API request/response schemas
- `app/routers/`: API endpoints grouped by feature
- `quota_blog.db`: SQLite database (created on first run)
