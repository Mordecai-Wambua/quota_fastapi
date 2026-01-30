from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from jose import jwt
from .. import schemas, deps, models, auth

router = APIRouter(
    prefix="/api/security",
    tags=["security"],
)

@router.get("/sessions/", response_model=List[schemas.SessionResponse])
def get_sessions(current_user: schemas.UserResponse = Depends(deps.get_current_user), db: Session = Depends(deps.get_db), token: str = Depends(deps.oauth2_scheme)):
    # Query sessions for the current user
    sessions = db.query(models.Session).filter(models.Session.user_id == current_user.id).all()
    
    # Identify current session from token
    # Identify current session from token
    try:
        payload = jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])
        current_session_id = payload.get("session_id")
    except:
        current_session_id = None
        
    for session in sessions:
        if current_session_id and session.id == current_session_id:
            session.is_current = True
        else:
            session.is_current = False
            
    return sessions

@router.delete("/sessions/{session_id}/")
def terminate_session(session_id: int, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: Session = Depends(deps.get_db)):
    session = db.query(models.Session).filter(models.Session.id == session_id, models.Session.user_id == current_user.id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    db.delete(session)
    db.commit()
    return {"message": "Session terminated"}

@router.get("/social/", response_model=List[schemas.SocialAccountResponse])
def get_social_accounts(current_user: schemas.UserResponse = Depends(deps.get_current_user), db: Session = Depends(deps.get_db)):
    accounts = db.query(models.SocialAccount).filter(models.SocialAccount.user_id == current_user.id).all()
    return accounts

@router.delete("/social/{id}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_social_account(id: int, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: Session = Depends(deps.get_db)):
    account = db.query(models.SocialAccount).filter(models.SocialAccount.id == id, models.SocialAccount.user_id == current_user.id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Social account not found")
    
    # Safety Check: Prevent lockout
    # If user has NO password, they must have at least one social account linked.
    if not current_user.hashed_password:
        count = db.query(models.SocialAccount).filter(models.SocialAccount.user_id == current_user.id).count()
        if count <= 1:
            raise HTTPException(status_code=400, detail="Cannot unlink last social account without a password set.")
            
    db.delete(account)
    db.commit()
    return None

@router.post("/social/google/")
def link_google_account(req: schemas.SocialLoginRequest, current_user: schemas.UserResponse = Depends(deps.get_current_user), db: Session = Depends(deps.get_db)):
    # 1. Exchange Code
    google_data = auth.exchange_google_code(req.code)
    if not google_data:
        raise HTTPException(status_code=400, detail="Invalid Google Code")
        
    google_id = google_data.get("sub")
    
    # 2. Check Conflict
    existing = db.query(models.SocialAccount).filter(
        models.SocialAccount.provider == "google",
        models.SocialAccount.provider_id == google_id
    ).first()
    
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
    db.commit()
    
    return {"message": "Google account linked successfully"}
