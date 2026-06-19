from datetime import datetime, timedelta
from typing import Optional
from jose import jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.enums import UserRole

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


async def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except jwt.JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


async def get_current_active_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user


def require_roles(allowed_roles: list):
    def role_dependency(current_user: User = Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=403, detail="Insufficient permissions"
            )
        return current_user

    return role_dependency


def init_default_users(db: Session):
    default_users = [
        {
            "username": "admin",
            "email": "admin@museum.com",
            "full_name": "系统管理员",
            "password": "admin123",
            "role": UserRole.ADMIN,
            "department": "信息部",
        },
        {
            "username": "system",
            "email": "system@museum.com",
            "full_name": "系统账号",
            "password": "system123",
            "role": UserRole.ADMIN,
            "department": "系统",
        },
        {
            "username": "curator",
            "email": "curator@museum.com",
            "full_name": "张馆长",
            "password": "curator123",
            "role": UserRole.CURATOR,
            "department": "藏品部",
        },
        {
            "username": "warehouse1",
            "email": "warehouse1@museum.com",
            "full_name": "李库管",
            "password": "warehouse123",
            "role": UserRole.WAREHOUSE_KEEPER,
            "department": "保管部",
        },
        {
            "username": "warehouse2",
            "email": "warehouse2@museum.com",
            "full_name": "王库管",
            "password": "warehouse123",
            "role": UserRole.WAREHOUSE_KEEPER,
            "department": "保管部",
        },
        {
            "username": "restorer",
            "email": "restorer@museum.com",
            "full_name": "赵修复师",
            "password": "restorer123",
            "role": UserRole.RESTORER,
            "department": "修复部",
        },
        {
            "username": "exhibition",
            "email": "exhibition@museum.com",
            "full_name": "陈展览",
            "password": "exhibition123",
            "role": UserRole.EXHIBITION_STAFF,
            "department": "展览部",
        },
        {
            "username": "security",
            "email": "security@museum.com",
            "full_name": "孙保安",
            "password": "security123",
            "role": UserRole.SECURITY,
            "department": "安保部",
        },
    ]

    for user_data in default_users:
        existing = (
            db.query(User).filter(User.username == user_data["username"]).first()
        )
        if not existing:
            user = User(
                username=user_data["username"],
                email=user_data["email"],
                full_name=user_data["full_name"],
                hashed_password=hash_password(user_data["password"]),
                role=user_data["role"],
                department=user_data["department"],
                is_active=True,
            )
            db.add(user)

    db.commit()
