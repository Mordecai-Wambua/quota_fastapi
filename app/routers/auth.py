from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import timedelta, datetime
from user_agents import parse
from .. import schemas, crud, auth, deps, models
from jose import jwt

router = APIRouter(
    prefix="/api/auth",
    tags=["auth"],
)

@router.post("/login/", response_model=schemas.LoginResponse)
async def login_for_access_token(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(deps.get_db)):

    user = await crud.get_user_by_email(db, email=form_data.username)
    # verify_password is CPU bound (bcrypt), run in threadpool
    if not user or not await run_in_threadpool(auth.verify_password, form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,       
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # Create Session Record
    ua_string = request.headers.get("user-agent", "")
    user_agent = parse(ua_string)
    
    device_name = f"{user_agent.os.family} {user_agent.os.version_string}".strip()
    if not device_name:
        device_name = "Unknown Device"
        
    browser_name = f"{user_agent.browser.family} {user_agent.browser.version_string}".strip()
    if not browser_name:
        browser_name = "Unknown Browser"

    ip_address = request.client.host if request.client else "Unknown"
    

    # 1. Create Refresh Token
    refresh_token = auth.create_token(
        data={"sub": user.email}, token_type="refresh"
    )

    # 2. Create Session (needed to get ID)
    new_session = models.Session(
        user_id=user.id,
        session_token=refresh_token, # Store REFRESH token as session identifier
        ip=ip_address,
        device=device_name, 
        browser=browser_name
    )
    db.add(new_session)
    await db.commit()
    await db.refresh(new_session) # Get ID
    
    # 3. Create Access Token (with session_id)
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_token(
        data={"sub": user.email, "session_id": new_session.id}, token_type="access", expires_delta=access_token_expires
    )

    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer", "user": user} 

@router.post("/google/", response_model=schemas.LoginResponse)
async def google_login(request: Request, login_req: schemas.SocialLoginRequest, db: AsyncSession = Depends(deps.get_db)):
    # 1. Exchange Google Code for User Data (Network call, run in threadpool)
    google_user_data = await run_in_threadpool(auth.exchange_google_code, login_req.code)
    if not google_user_data:
        raise HTTPException(status_code=400, detail="Invalid Google Code")
    
    email = google_user_data.get("email")
    if not email:
        raise HTTPException(status_code=400, detail="Google token missing email")
        
    # 2. Check if user exists
    user = await crud.get_user_by_email(db, email=email)
    if not user:
        # Create new user WITHOUT password
        user = await crud.create_social_user(
            db=db, 
            email=email, 
            first_name=google_user_data.get("given_name", ""),
            last_name=google_user_data.get("family_name", "")
        )
        
    # 3. Ensure SocialAccount link exists (idempotent)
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

    # 4. Generate Tokens (Refresh only first, Access later)
    refresh_token = auth.create_token(data={"sub": user.email}, token_type="refresh")
    
    # 5. Create Session
    ua_string = request.headers.get("user-agent", "")
    user_agent = parse(ua_string)
    
    device_name = f"{user_agent.os.family} {user_agent.os.version_string}".strip()
    if not device_name:
        device_name = "Unknown Device"
        
    browser_name = f"{user_agent.browser.family} {user_agent.browser.version_string}".strip()
    if not browser_name:
        browser_name = "Unknown Browser"

    ip_address = request.client.host if request.client else "Unknown"
    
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
    
    # Inject session_id into access token
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_token(
        data={"sub": user.email, "session_id": new_session.id}, token_type="access", expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer", "user": user} 

@router.post("/register/", response_model=schemas.UserResponse)
async def register(user: schemas.UserCreate, db: AsyncSession = Depends(deps.get_db)):
    db_user = await crud.get_user_by_email(db, email=user.email)
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    return await crud.create_user(db=db, user=user)

@router.get("/me/", response_model=schemas.UserResponse)
async def read_users_me(current_user: schemas.UserResponse = Depends(deps.get_current_user)):
    return current_user

@router.patch("/me/", response_model=schemas.UserResponse)
async def update_user_me(user_update: schemas.UserUpdate, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
    # Assuming crud.update_user handles the update correctly.
    # Note: current_user is a detached instance or bound to another session if not carefully handled?
    # Actually, deps.get_current_user returns a user object from a session which is now closed (if we used sync generator in past).
    # But in Async, we yield 'session' in 'get_db'. 'get_current_user' awaits 'get_user_by_email(db)'.
    # Because 'db' is dependency injected into 'get_current_user', that session is still open during this request.
    # Yes, Fastapi Dependency Injection handles scope.
    # So 'current_user' is attached to the 'db' session if we reuse the same session dependency?
    # Yes, usually.
    return await crud.update_user(db=db, user=current_user, updates=user_update)

@router.post("/password/")
async def change_password(password_change: schemas.PasswordChange, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: AsyncSession = Depends(deps.get_db)):
    # If user has a password, verify it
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
    # 1. If user has a password, verify it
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
async def logout(req: schemas.RefreshTokenReq, db: AsyncSession = Depends(deps.get_db)):
    # Invalidate session by deleting it from the database
    result = await db.execute(select(models.Session).filter(models.Session.session_token == req.refresh_token))
    session = result.scalars().first()
    if session:
        await db.delete(session)
        await db.commit()
    return {"message": "Logged out successfully"}

@router.post("/refresh/", response_model=schemas.Token)
async def refresh_token(req: schemas.RefreshTokenReq, db: AsyncSession = Depends(deps.get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(req.refresh_token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        email: str = payload.get("sub")
        token_type: str = payload.get("type")
        if email is None or token_type != "refresh":
            raise credentials_exception
    except auth.JWTError:
        raise credentials_exception
    
    # Check if session exists and is active
    result = await db.execute(select(models.Session).filter(models.Session.session_token == req.refresh_token))
    session = result.scalars().first()
    if not session:
        raise credentials_exception
    
    # Issue new access token
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_token(
        data={"sub": email, "session_id": session.id}, token_type="access", expires_delta=access_token_expires
    )
    
    # Update session last_active
    session.last_active = datetime.utcnow()
    await db.commit()
    
    return {"access_token": access_token, "refresh_token": req.refresh_token, "token_type": "bearer"}
