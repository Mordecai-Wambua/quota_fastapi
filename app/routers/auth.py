from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import timedelta, datetime, timezone
from user_agents import parse
from .. import schemas, crud, auth, deps, models
from jose import jwt, JWTError

router = APIRouter(
    prefix="/api/auth",
    tags=["auth"],
)


async def finalize_login_response(
        user: models.User,
        request: Request,
        response: Response,
        db: AsyncSession,
        success_message: str = "Login successful"
):
    """
    Helper function to handle the boilerplate of creating a session,
    generating tokens, and setting HttpOnly cookies after a successful login.
    """
    # 1. Parse User-Agent and IP
    ua_string = request.headers.get("user-agent", "")
    user_agent = parse(ua_string)
    device_name = f"{user_agent.os.family} {user_agent.os.version_string}".strip() or "Unknown Device"
    browser_name = f"{user_agent.browser.family} {user_agent.browser.version_string}".strip() or "Unknown Browser"
    ip_address = request.client.host if request.client else "Unknown"

    # 2. Create Refresh Token
    refresh_token = auth.create_token(data={"sub": user.email}, token_type="refresh")

    # 3. Create Session Record in DB
    new_session = models.Session(
        user_id=user.id,
        session_token=refresh_token,
        ip=ip_address,
        device=device_name,
        browser=browser_name
    )
    db.add(new_session)
    await db.commit()
    await db.refresh(new_session)

    # 4. Create Access Token (injecting the new session_id)
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_token(
        data={"sub": user.email, "session_id": new_session.id},
        token_type="access",
        expires_delta=access_token_expires
    )

    # 5. Set HttpOnly Cookies
    is_production = auth.ENV == "production"
    cookie_samesite = "none" if is_production else "lax"

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=is_production,
        samesite=cookie_samesite,
        max_age=auth.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=is_production,
        samesite=cookie_samesite,
        max_age=auth.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    )

    # 6. Return standard response payload
    return {
        "message": success_message
    }

@router.post("/login/", response_model=schemas.LoginResponse)
async def login_for_access_token(
        request: Request,
        response: Response,
        form_data: OAuth2PasswordRequestForm = Depends(),
        db: AsyncSession = Depends(deps.get_db)
):
    # 1. Verify Identity
    user = await crud.get_user_by_email(db, email=form_data.username)
    # verify_password is CPU bound (bcrypt), run in threadpool
    if not user or not await run_in_threadpool(auth.verify_password, form_data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
            )

    # 2. Issue tokens and set cookies via helper
    return await finalize_login_response(user, request, response, db)

@router.post("/google/", response_model=schemas.LoginResponse)
async def google_login(
        request: Request,
        response: Response,
        login_req: schemas.SocialLoginRequest,
        db: AsyncSession = Depends(deps.get_db)
):
    # 1. Verify Identity with Google
    # Exchange Google Code for User Data (Network call, run in threadpool)
    google_user_data = await run_in_threadpool(auth.exchange_google_code, login_req.code)
    if not google_user_data:
        raise HTTPException(status_code=400, detail="Invalid Google Code")
    
    email = google_user_data.get("email")
    if not email:
        raise HTTPException(status_code=400, detail="Google token missing email")
        
    # 2. Get or Create User
    user = await crud.get_user_by_email(db, email=email)
    if not user:
        # Create a new user WITHOUT a password
        user = await crud.create_social_user(
            db=db, 
            email=email, 
            first_name=google_user_data.get("given_name", ""),
            last_name=google_user_data.get("family_name", "")
        )
        
    # 3. Ensure SocialAccount link exists
    # Check if this provider link exists
    result = await db.execute(select(models.SocialAccount).filter(
        models.SocialAccount.user_id == user.id, 
        models.SocialAccount.provider == "google"
    ))
    social = result.scalars().first()
    
    if not social:
        new_social = models.SocialAccount(
            user_id=user.id,
            provider="google",
            provider_id=google_user_data.get("sub")
        )
        db.add(new_social)
        await db.commit()

    # 4. Issue tokens and set cookies via helper
    return await finalize_login_response(
        user, request, response, db, success_message="Google login successful"
    )


@router.post("/register/", response_model=schemas.UserResponse)
async def register(user: schemas.UserCreate, db: AsyncSession = Depends(deps.get_db)):
    # db_user = await crud.get_user_by_email(db, email=user.email)
    db_user = await crud.get_user_by_email(db, email=str(user.email))
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    return await crud.create_user(db=db, user=user)

@router.get("/me/", response_model=schemas.UserResponse)
async def read_users_me(current_user: schemas.UserResponse = Depends(deps.get_current_user)):
    return current_user

@router.patch("/me/", response_model=schemas.UserResponse)
async def update_user_me(user_update: schemas.UserUpdate, current_user: models.User = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
    # Assuming crud.update_user handles the update correctly.
    # Note: current_user is a detached instance or bound to another session if not carefully handled?
    # Actually, deps.get_current_user returns a user object from a session which is now closed (if we used sync generator in the past).
    # But in Async, we yield 'session' in 'get_db'. 'get_current_user' awaits 'get_user_by_email(db)'.
    # Because 'db' is a dependency injected into 'get_current_user', that session is still open during this request.
    # Yes, Fastapi Dependency Injection handles scope.
    # So 'current_user' is attached to the 'db' session if we reuse the same session dependency?
    # Yes, usually.
    return await crud.update_user(db=db, user=current_user, updates=user_update)

@router.post("/password/")
async def change_password(password_change: schemas.PasswordChange, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
    # If a user has a password, verify it
    if current_user.hashed_password:
        if not password_change.current_password:
             raise HTTPException(status_code=400, detail="Current password required")
        if not await run_in_threadpool(auth.verify_password, password_change.current_password, current_user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incorrect current password"
            )
    # Else: User is setting password for the first time (OAuth user), allow it without current_password
    
    new_hashed_password = auth.get_password_hash(password_change.new_password)
    current_user.hashed_password = new_hashed_password
    await db.commit()
    return {"message": "Password updated successfully"}

@router.delete("/me/")
async def delete_account(
    req: schemas.UserDeleteRequest,
    current_user: schemas.UserResponse = Depends(deps.get_current_user),
    db: AsyncSession = Depends(deps.get_db)
):
    # 1. If a user has a password, verify it
    if current_user.hashed_password:
        if not req.password:
             raise HTTPException(status_code=400, detail="Password required to delete account")
        if not await run_in_threadpool(auth.verify_password, req.password, current_user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect password"
            )
            
    # 2. Delete User
    await db.delete(current_user)
    await db.commit()
    return {"message": "Account deleted successfully"}


@router.post("/logout/")
async def logout(
        request: Request,
        response: Response,  # Need Response to delete cookies
        db: AsyncSession = Depends(deps.get_db)
):
    # Read the refresh token from the cookie, not from the request body
    refresh_token = request.cookies.get("refresh_token")

    if refresh_token:
        # Invalidate session in DB
        result = await db.execute(select(models.Session).filter(models.Session.session_token == refresh_token))
        session = result.scalars().first()
        if session:
            await db.delete(session)
            await db.commit()

    is_production = auth.ENV == "production"
    cookie_samesite = "none" if is_production else "lax"

    # Instruct browser to delete cookies
    response.delete_cookie(
        "access_token",
        samesite=cookie_samesite,
        secure=is_production,
        httponly=True
    )
    response.delete_cookie(
        "refresh_token",
        samesite=cookie_samesite,
        secure=is_production,
        httponly=True
    )

    return {"message": "Logged out successfully"}


@router.post("/refresh/", response_model=schemas.Token)
async def process_token_refresh(
        request: Request,
        response: Response,  # Need Response to set new access cookie
        db: AsyncSession = Depends(deps.get_db)
):
    # Read from a cookie
    refresh_token = request.cookies.get("refresh_token")

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )

    if not refresh_token:
        raise credentials_exception

    try:
        payload = jwt.decode(refresh_token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        email: str = payload.get("sub")
        token_type: str = payload.get("type")
        if email is None or token_type != "refresh":
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    result = await db.execute(select(models.Session).filter(models.Session.session_token == refresh_token))
    session = result.scalars().first()
    if not session:
        raise credentials_exception

    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_token(
        data={"sub": email, "session_id": session.id}, token_type="access", expires_delta=access_token_expires
    )

    session.last_active = datetime.now(timezone.utc)
    await db.commit()

    # Set the newly generated access token in the cookies
    is_production = auth.ENV == "production"
    cookie_samesite = "none" if is_production else "lax"

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=is_production,
        samesite=cookie_samesite,  # <-- Updated
        max_age=auth.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

    return {"message": "Token refreshed successfully"}