"""认证路由。"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from ..database import get_db
from ..models.user import User, UserRole
from ..config import settings
from pydantic import BaseModel
import jwt
from passlib.context import CryptContext

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def create_token(user_id: int, username: str, role: str) -> str:
    """Create JWT token."""
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Get current user from JWT token."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id = int(payload["sub"])
    except jwt.PyJWTError:
        raise HTTPException(401, "无效的认证令牌")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(401, "用户不存在或已禁用")
    return user


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    """用户登录。"""
    user = db.query(User).filter(User.username == data.username).first()
    
    if not user or not pwd_context.verify(data.password, user.hashed_password):
        raise HTTPException(401, "用户名或密码错误")
    
    if not user.is_active:
        raise HTTPException(403, "账户已禁用")
    
    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()
    
    token = create_token(user.id, user.username, user.role.value)
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.value,
            "department": user.department,
        },
    }


@router.post("/register")
def register(data: LoginRequest, db: Session = Depends(get_db)):
    """注册新用户（仅管理员可用，这里简化为公开注册）。"""
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(400, "用户名已存在")
    
    user = User(
        username=data.username,
        email=data.username + "@freightflow.local",
        hashed_password=pwd_context.hash(data.password),
        role=UserRole.VIEWER,
    )
    db.add(user)
    db.commit()
    return {"id": user.id, "message": "注册成功"}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    """获取当前用户信息。"""
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role.value,
        "department": current_user.department,
    }
