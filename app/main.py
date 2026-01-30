from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from . import models
from .database import engine
from .routers import auth, articles, users, security

from app.core.config import settings

# Create database tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Quota Blog Backend")

# CORS (Adjust origins in production)
origins = settings.CORS_ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(articles.router)
app.include_router(users.router)
app.include_router(users.me_router)
app.include_router(security.router)

@app.get("/")
def root():
    return {"message": "Welcome to Quota Blog API"}
