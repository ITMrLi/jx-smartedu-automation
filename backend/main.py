"""FastAPI 后端入口"""
import asyncio
import sys
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

# Windows：SQLAlchemy 同步驱动在 SelectorEventLoop 下更稳
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from .config import CORS_ORIGINS, HOST, PORT
from .database import init_db, sync_session
from .models import Order, OrderLog
from .routers import auth, orders
from .services.order_scheduler import scheduler
from .services.remark import REMARK_PENDING


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    _reset_stale_running_orders()
    scheduler.start()
    yield
    scheduler.shutdown()


def _reset_stale_running_orders():
    """服务重启后，把残留 running 订单重置为 pending 自动重排队。"""
    try:
        with sync_session() as db:
            rows = db.execute(select(Order).where(Order.status == "running")).scalars().all()
            if rows:
                now = datetime.utcnow()
                for o in rows:
                    o.status = "pending"
                    o.remark = REMARK_PENDING
                    o.updated_at = now
                    db.add(OrderLog(order_id=o.id, level="WARN",
                                    message="服务器重启，订单自动重新排队"))
                db.commit()
                print(f"[启动] 已将 {len(rows)} 个残留 running 订单重置为 pending")
    except Exception as e:
        print(f"[启动] 重置残留订单出错: {e}")


app = FastAPI(title="江西智慧教育平台 · 学习订单管理系统", version="1.0.0",
              lifespan=lifespan)

app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

app.include_router(auth.router)
app.include_router(orders.router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "jx-learning-orders"}


static_dir = Path(__file__).parent.parent / "frontend" / "dist"
if (static_dir / "index.html").exists():
    # 静态资源单独托管；SPA 路由（/orders、/config 等）由兜底路由返回 index.html
    app.mount("/assets", StaticFiles(directory=str(static_dir / "assets")), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        from fastapi.responses import FileResponse
        candidate = static_dir / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(static_dir / "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=HOST, port=PORT, reload=False)
