"""鉴权 — 内存态 Bearer 令牌（不引入 jose/passlib）"""
import secrets
import time

from fastapi import Depends, Header, HTTPException

from .config import ACCESS_TOKEN_EXPIRE_MINUTES, ADMIN_PASSWORD, ADMIN_USERNAME

# token → 过期时间戳
_TOKENS: dict[str, float] = {}


def create_token(username: str, password: str) -> str | None:
    if username != ADMIN_USERNAME or password != ADMIN_PASSWORD:
        return None
    token = secrets.token_urlsafe(32)
    _TOKENS[token] = time.time() + ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return token


def _cleanup():
    now = time.time()
    for t in [k for k, exp in _TOKENS.items() if exp < now]:
        _TOKENS.pop(t, None)


def verify_token(authorization: str = Header(default="")) -> str:
    _cleanup()
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录或令牌缺失")
    token = authorization[7:].strip()
    exp = _TOKENS.get(token)
    if exp is None or exp < time.time():
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    return token


CurrentUser = Depends(verify_token)
