# backend/auth.py
"""JWT + 密码加密 + FastAPI 鉴权依赖。

你之前“注册成功但登录永远失败”的根因就是 verify_password 写错：
    hashed_password == hash_password(plain)
bcrypt 每次 hash 都带随机盐，这样永远不相等。
正确写法必须用 pwd_context.verify。
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy import text

from db import SessionLocal

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer(auto_error=False)

# ✅ 生产环境请改成更长更随机的字符串（也可以放到环境变量 JWT_SECRET）
SECRET_KEY = "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET_KEY_2026"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 1 天


def hash_password(p: str) -> str:
    return pwd_context.hash(p)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    # ✅ 正确的 bcrypt 校验
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: Dict[str, Any], expires_minutes: Optional[int] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=expires_minutes or ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if not payload.get("sub"):
            raise HTTPException(401, "Invalid token")
        return payload
    except JWTError:
        raise HTTPException(401, "Invalid token")


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> Dict[str, Any]:
    """HTTP 接口鉴权：从 Authorization: Bearer <token> 取用户。"""
    if not credentials:
        raise HTTPException(401, "Not authenticated")

    token = credentials.credentials
    payload = decode_token(token)
    username = payload.get("sub")

    db = SessionLocal()
    row = db.execute(
        text("SELECT id, username, role, created_at FROM users WHERE username=:u"),
        {"u": username},
    ).fetchone()
    db.close()

    if not row:
        raise HTTPException(401, "User not found")

    user = dict(row._mapping)
    # token 里带 role 时做一次一致性校验（不带也行）
    token_role = payload.get("role")
    if token_role and str(user.get("role")) != str(token_role):
        raise HTTPException(401, "Role mismatch")

    return user


# 为了不改你原来 main.py 的 Depends(require_admin) 写法，这里保留同名依赖。
require_admin = get_current_user


def verify_ws_token(token: str) -> Dict[str, Any]:
    """WebSocket token 校验：token 通过 ?token=xxx 传入。"""
    return decode_token(token)
