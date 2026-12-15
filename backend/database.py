"""数据库 — SQLAlchemy 同步引擎 + SQLite"""
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DATABASE_URL

# check_same_thread=False：调度器线程池与主线程共享同一 SQLite 连接池
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

Base = declarative_base()


@contextmanager
def sync_session():
    """同步会话上下文：退出时自动 commit / rollback / close"""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    """建表 + 轻量迁移（SQLite 已有表追加列）+ 历史备注回填"""
    from sqlalchemy import inspect, text
    from . import models  # noqa: F401  确保模型已注册
    Base.metadata.create_all(bind=engine)
    cols = {c["name"] for c in inspect(engine).get_columns("orders")}
    if "remark" not in cols:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE orders ADD COLUMN remark VARCHAR(200) DEFAULT ''"))
    course_cols = {c["name"] for c in inspect(engine).get_columns("order_courses")}
    with engine.begin() as conn:
        if "current_second" not in course_cols:
            conn.execute(text("ALTER TABLE order_courses ADD COLUMN current_second INTEGER DEFAULT 0"))
        if "current_duration" not in course_cols:
            conn.execute(text("ALTER TABLE order_courses ADD COLUMN current_duration INTEGER DEFAULT 0"))
    from .services.remark import backfill_remarks
    with sync_session() as db:
        backfill_remarks(db)
