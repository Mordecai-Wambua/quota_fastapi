from typing import Generator, Optional, AsyncGenerator
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from .database import AsyncSessionLocal
from . import auth, crud, models, schemas

# Strict scheme for protected endpoints (raises 401 if missing/invalid)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

# Optional scheme for public endpoints (returns None if missing)
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="api/auth/login", auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)):
    """
    Strict dependency: Requires a valid token. Raises 401 if missing or invalid.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        email: str = payload.get("sub")
        token_type: str = payload.get("type")
        if email is None or token_type != "access":
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    token_data = schemas.TokenData(email=email)
    user = await crud.get_user_by_email(db, email=token_data.email)

    if user is None:
        raise credentials_exception

    return user


async def get_optional_current_user(token: str = Depends(oauth2_scheme_optional), db: AsyncSession = Depends(get_db)):
    """
    Optional dependency: Attempts to resolve a user from a token if provided.
    Returns None if the token is missing, invalid, expired, or the user is not found.
    """
    if not token:
        return None

    try:
        payload = jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        email: str = payload.get("sub")
        token_type: str = payload.get("type")

        # If token exists but is invalid/not an access token, we treat them as a guest
        if email is None or token_type != "access":
            return None

        token_data = schemas.TokenData(email=email)
        user = await crud.get_user_by_email(db, email=token_data.email)

        return user

    except JWTError:
        # If the token is expired or malformed, gracefully degrade to guest
        return None