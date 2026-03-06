from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool  # Added to prevent event loop blocking
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func  # Added for optimized counting
from typing import List
from jose import jwt
from .. import schemas, deps, models, auth

router = APIRouter(
    prefix="/api/security",
    tags=["security"],
)


@router.get("/sessions/", response_model=List[schemas.SessionResponse])
async def get_sessions(
        current_user: schemas.UserResponse = Depends(deps.get_current_user),
        db: AsyncSession = Depends(deps.get_db),
        token: str = Depends(deps.get_token_from_cookie)  # FIX: Use cookie dependency instead of oauth2_scheme
):
    # Query sessions for the current user
    result = await db.execute(select(models.Session).filter(models.Session.user_id == current_user.id))
    sessions = result.scalars().all()

    # Identify current session from token
    try:
        payload = jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        current_session_id = payload.get("session_id")
    except Exception:
        current_session_id = None

    for session in sessions:
        # Simplify boolean assignment
        session.is_current = bool(current_session_id and session.id == current_session_id)

    return sessions


@router.delete("/sessions/{session_id}/")
async def terminate_session(
        session_id: int,
        current_user: schemas.UserResponse = Depends(deps.get_current_user),
        db: AsyncSession = Depends(deps.get_db)
):
    result = await db.execute(select(models.Session).filter(
        models.Session.id == session_id,
        models.Session.user_id == current_user.id
    ))
    session = result.scalars().first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    await db.delete(session)
    await db.commit()
    return {"message": "Session terminated"}


@router.get("/social/", response_model=List[schemas.SocialAccountResponse])
async def get_social_accounts(
        current_user: schemas.UserResponse = Depends(deps.get_current_user),
        db: AsyncSession = Depends(deps.get_db)
):
    result = await db.execute(select(models.SocialAccount).filter(models.SocialAccount.user_id == current_user.id))
    accounts = result.scalars().all()
    return accounts


@router.delete("/social/{id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_social_account(
        id: int,
        current_user: schemas.UserResponse = Depends(deps.get_current_user),
        db: AsyncSession = Depends(deps.get_db)
):
    result = await db.execute(select(models.SocialAccount).filter(
        models.SocialAccount.id == id,
        models.SocialAccount.user_id == current_user.id
    ))
    account = result.scalars().first()
    if not account:
        raise HTTPException(status_code=404, detail="Social account not found")

    # Safety Check: Prevent lockout
    # If user has NO password, they must have at least one social account linked.
    if not current_user.hashed_password:
        # Optimization: Use SQL COUNT instead of loading all records into Python memory
        count_query = select(func.count()).select_from(models.SocialAccount).filter(
            models.SocialAccount.user_id == current_user.id
        )
        count_result = await db.execute(count_query)
        count = count_result.scalar()

        if count <= 1:
            raise HTTPException(status_code=400, detail="Cannot unlink last social account without a password set.")

    await db.delete(account)
    await db.commit()
    return None


@router.post("/social/google/")
async def link_google_account(
        req: schemas.SocialLoginRequest,
        current_user: schemas.UserResponse = Depends(deps.get_current_user),
        db: AsyncSession = Depends(deps.get_db)
):
    # 1. Exchange Code (FIX: Run synchronous network call in threadpool)
    google_data = await run_in_threadpool(auth.exchange_google_code, req.code)

    if not google_data:
        raise HTTPException(status_code=400, detail="Invalid Google Code")

    google_id = google_data.get("sub")

    # 2. Check Conflict
    result = await db.execute(select(models.SocialAccount).filter(
        models.SocialAccount.provider == "google",
        models.SocialAccount.provider_id == google_id
    ))
    existing = result.scalars().first()

    if existing:
        if existing.user_id == current_user.id:
            return {"message": "Account already linked"}
        else:
            raise HTTPException(status_code=409, detail="This Google account is already linked to another user.")

    # 3. Link
    new_account = models.SocialAccount(
        user_id=current_user.id,
        provider="google",
        provider_id=google_id
    )
    db.add(new_account)
    await db.commit()

    return {"message": "Google account linked successfully"}

# from fastapi import APIRouter, Depends, HTTPException, status
# from sqlalchemy.ext.asyncio import AsyncSession
# from sqlalchemy.future import select
# from typing import List
# from jose import jwt
# from .. import schemas, deps, models, auth
#
# router = APIRouter(
#     prefix="/api/security",
#     tags=["security"],
# )
#
# @router.get("/sessions/", response_model=List[schemas.SessionResponse])
# async def get_sessions(current_user: schemas.UserResponse = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db), token: str = Depends(deps.oauth2_scheme)):
#     # Query sessions for the current user
#     result = await db.execute(select(models.Session).filter(models.Session.user_id == current_user.id))
#     sessions = result.scalars().all()
#
#     # Identify current session from token
#     try:
#         payload = jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
#         current_session_id = payload.get("session_id")
#     except:
#         current_session_id = None
#
#     for session in sessions:
#         if current_session_id and session.id == current_session_id:
#             session.is_current = True
#         else:
#             session.is_current = False
#
#     return sessions
#
# @router.delete("/sessions/{session_id}/")
# async def terminate_session(session_id: int, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
#     result = await db.execute(select(models.Session).filter(models.Session.id == session_id, models.Session.user_id == current_user.id))
#     session = result.scalars().first()
#     if not session:
#         raise HTTPException(status_code=404, detail="Session not found")
#
#     await db.delete(session)
#     await db.commit()
#     return {"message": "Session terminated"}
#
# @router.get("/social/", response_model=List[schemas.SocialAccountResponse])
# async def get_social_accounts(current_user: schemas.UserResponse = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
#     result = await db.execute(select(models.SocialAccount).filter(models.SocialAccount.user_id == current_user.id))
#     accounts = result.scalars().all()
#     return accounts
#
# @router.delete("/social/{id}/", status_code=status.HTTP_204_NO_CONTENT)
# async def delete_social_account(id: int, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
#     result = await db.execute(select(models.SocialAccount).filter(models.SocialAccount.id == id, models.SocialAccount.user_id == current_user.id))
#     account = result.scalars().first()
#     if not account:
#         raise HTTPException(status_code=404, detail="Social account not found")
#
#     # Safety Check: Prevent lockout
#     # If user has NO password, they must have at least one social account linked.
#     if not current_user.hashed_password:
#         result = await db.execute(select(models.SocialAccount).filter(models.SocialAccount.user_id == current_user.id))
#         count = len(result.scalars().all()) # Efficient count in async? db.scalar(select(func.count)...) is better but len works for small sets.
#         if count <= 1:
#             raise HTTPException(status_code=400, detail="Cannot unlink last social account without a password set.")
#
#     await db.delete(account)
#     await db.commit()
#     return None
#
# @router.post("/social/google/")
# async def link_google_account(req: schemas.SocialLoginRequest, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
#     # 1. Exchange Code
#     google_data = auth.exchange_google_code(req.code)
#     if not google_data:
#         raise HTTPException(status_code=400, detail="Invalid Google Code")
#
#     google_id = google_data.get("sub")
#
#     # 2. Check Conflict
#     result = await db.execute(select(models.SocialAccount).filter(
#         models.SocialAccount.provider == "google",
#         models.SocialAccount.provider_id == google_id
#     ))
#     existing = result.scalars().first()
#
#     if existing:
#         if existing.user_id == current_user.id:
#             return {"message": "Account already linked"}
#         else:
#             raise HTTPException(status_code=409, detail="This Google account is already linked to another user.")
#
#     # 3. Link
#     new_account = models.SocialAccount(
#         user_id=current_user.id,
#         provider="google",
#         provider_id=google_id
#     )
#     db.add(new_account)
#     await db.commit()
#
#     return {"message": "Google account linked successfully"}
