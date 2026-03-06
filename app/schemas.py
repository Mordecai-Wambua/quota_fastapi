from pydantic import BaseModel, EmailStr
from typing import Optional, List, Any
from datetime import datetime

class UserBase(BaseModel):
    email: EmailStr
    first_name: Optional[str] = None
    last_name: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    bio: Optional[str] = None
    image: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None

class PasswordChange(BaseModel):
    current_password: Optional[str] = None
    new_password: str

class UserDeleteRequest(BaseModel):
    password: Optional[str] = None

class UserResponse(UserBase):
    id: int
    bio: Optional[str] = None
    image: Optional[str] = None
    has_password: bool = False
    # ... any other fields
    class Config:
        from_attributes = True


class Token(BaseModel):
    """Used for the /refresh/ endpoint response"""
    message: str


class SocialLoginRequest(BaseModel):
    """Used for the /google/ endpoint request body"""
    code: str


class UserOut(BaseModel):
    """Stripped-down user model for the login response"""
    id: int
    email: EmailStr

    class Config:
        from_attributes = True


class LoginResponse(BaseModel):
    """The new response model for /login/ and /google/"""
    message: str


class TokenData(BaseModel):
    email: Optional[str] = None

class SessionResponse(BaseModel):
    id: int
    ip: Optional[str] = None
    device: Optional[str] = None
    browser: Optional[str] = None
    last_active: datetime
    is_current: bool = False
    class Config:
        from_attributes = True

class SocialAccountResponse(BaseModel):
    id: int
    provider: str
    class Config:
        from_attributes = True



class ArticleCreate(BaseModel):
    title: str
    description: str
    content: Any # Accept string or JSON object (TipTap)
    category: str # Pass category name
    featured: bool = False

class ArticleUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    content: Optional[Any] = None
    category: Optional[str] = None
    featured: Optional[bool] = None

class ArticleResponseMin(BaseModel):
    slug: str
    title: str
    description: str
    category: str
    featured: bool
    created_at: datetime
    is_saved: bool = False
    class Config:
        from_attributes = True

class LoggedInArticleResponse(BaseModel):
    slug: str
    title: str
    description: str
    category: str
    created_at: datetime
    class Config:
        from_attributes = True

class AuthorResponse(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    image: Optional[str] = None
    class Config:
        from_attributes = True

class ArticlePreview(ArticleResponseMin):
    author: AuthorResponse
    class Config:
        from_attributes = True

class ArticleResponse(ArticlePreview):
    content: str
    class Config:
        from_attributes = True

class ArticlePagination(BaseModel):
    count: int
    next: Optional[str] = None
    previous: Optional[str] = None
    results: List[ArticlePreview]

