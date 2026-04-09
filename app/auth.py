from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional
from google.oauth2 import id_token
from google.auth.transport import requests
from app.core.config import settings

# Google
GOOGLE_CLIENT_ID = settings.GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET = settings.GOOGLE_CLIENT_SECRET
GOOGLE_REDIRECT_URI = settings.GOOGLE_REDIRECT_URI


# Secret key for JWT encoding/decoding
SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_DAYS = settings.REFRESH_TOKEN_EXPIRE_DAYS
ENV = settings.ENV

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_token(data: dict, token_type: str, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        if token_type == "access":
            expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        elif token_type == "refresh":
            expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=15)
            
    to_encode.update({"exp": expire, "type": token_type})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def create_tokens(data: dict):
    access_token = create_token(data, "access")
    refresh_token = create_token(data, "refresh")
    return access_token, refresh_token


def exchange_google_code(code: str):
    import requests as req
    token_url = "https://oauth2.googleapis.com/token"

    payload = {
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": "postmessage",
        "grant_type": "authorization_code"
    }

    try:
        response = req.post(token_url, data=payload)

        if response.status_code != 200:
            print(f"GOOGLE REJECTION: {response.text}")
            return None

        tokens = response.json()

        id_token_str = tokens.get("id_token")
        if not id_token_str:
            print("GOOGLE REJECTION: No id_token in response")
            return None

        # Verify the signature and audience of the JWT
        id_info = id_token.verify_oauth2_token(
            id_token_str,
            requests.Request(),
            GOOGLE_CLIENT_ID
        )

        return id_info

    except Exception as e:
        print(f"Error exchanging Google code: {e}")
        return None
# def exchange_google_code(code: str):
#     import requests as req
#     token_url = "https://oauth2.googleapis.com/token"
#     payload = {
#         "code": code,
#         "client_id": GOOGLE_CLIENT_ID,
#         "client_secret": GOOGLE_CLIENT_SECRET,
#         "redirect_uri": GOOGLE_REDIRECT_URI,
#         "grant_type": "authorization_code"
#     }
#
#     try:
#         response = req.post(token_url, data=payload)
#         if response.status_code != 200:
#             # THIS LINE IS KEY: It will print the actual reason from Google
#             print(f"GOOGLE REJECTION: {response.text}")
#             return None
#
#         # response.raise_for_status()
#         tokens = response.json()
#
#         # Now we have id_token, verify it
#         id_token_str = tokens.get("id_token")
#         if not id_token_str:
#             return None
#
#         id_info = id_token.verify_oauth2_token(id_token_str, requests.Request(), GOOGLE_CLIENT_ID)
#         return id_info
#     except Exception as e:
#         print(f"Error exchanging Google code: {e}")
#         return None
