"""鉴权路由"""
from fastapi import APIRouter, HTTPException

from ..auth import create_token
from ..schemas import ApiResp, LoginReq, TokenResp

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/login", response_model=TokenResp)
def login(req: LoginReq):
    token = create_token(req.username, req.password)
    if not token:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return TokenResp(access_token=token)


@router.get("/status", response_model=ApiResp)
def status():
    return ApiResp(success=True, message="ok")
