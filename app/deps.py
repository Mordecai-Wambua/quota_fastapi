from typing import AsyncGenerator
from fastapi import Depends, HTTPException, status, Request
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from .database import AsyncSessionLocal
from . import auth, crud

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session

async def get_token_from_cookie(request: Request) -> str:
    """Extracts the access token from the HttpOnly cookie for strict routes."""
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
    return token

async def get_optional_token_from_cookie(request: Request):
    """Extracts the access token for optional routes without throwing errors."""
    token = request.cookies.get("access_token")
    return token

async def get_current_user(token: str = Depends(get_token_from_cookie), db: AsyncSession = Depends(get_db)):
    """Strict dependency: Requires a valid token. Raises 401 if missing or invalid."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )
    try:
        payload = jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        email: str = payload.get("sub")
        token_type: str = payload.get("type")
        if email is None or token_type != "access":
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = await crud.get_user_by_email(db, email=email)
    if user is None:
        raise credentials_exception
    return user

async def get_optional_current_user(token: str = Depends(get_optional_token_from_cookie), db: AsyncSession = Depends(get_db)):
    """Optional dependency: Gracefully degrades to guest (None) if a token is missing/invalid."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        email: str = payload.get("sub")
        token_type: str = payload.get("type")

        if email is None or token_type != "access":
            return None

        user = await crud.get_user_by_email(db, email=email)
        return user
    except JWTError:
        return None