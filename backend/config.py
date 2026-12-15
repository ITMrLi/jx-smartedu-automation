"""江西智慧教育平台 — Web 后端配置"""
import os
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# 数据库：SQLite（同步驱动，避免 aiosqlite 依赖）
DATABASE_URL = os.getenv("JX_DB_URL") or f"sqlite:///{DATA_DIR / 'jx_orders.db'}"

# 管理员账号
ADMIN_USERNAME = os.getenv("JX_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("JX_ADMIN_PASS", "admin123")

# 令牌有效期（分钟）
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

# 服务绑定
HOST = "0.0.0.0"
PORT = int(os.getenv("JX_PORT", "8867"))

# CORS
CORS_ORIGINS = ["*"]

# 订单并发上限（0=不限制）
MAX_RUNNING_SLOTS = int(os.getenv("JX_MAX_SLOTS", "0"))

