"""订单执行器 — 单订单跑一遍江西学习管道"""
import asyncio
from datetime import datetime

from sqlalchemy import select

from ..database import sync_session
from ..models import Order, OrderCourse, OrderLog
from .remark import (REMARK_ALL_FAILED, REMARK_CANCELLED, REMARK_COMPLETED,
                     REMARK_PARTIAL_FAILED, REMARK_RUNNING, classify_error,
                     running_remark)


def _log(db, order_id, level, message, course_id=None):
    db.add(OrderLog(order_id=order_id, level=level, message=message,
                    course_id=str(course_id) if course_id else None))
    db.commit()


async def process_order(order_id: int) -> None:
    """执行订单；被 cancel 时标记为已取消。"""
    try:
        await _run(order_id)
    except asyncio.CancelledError:
        _mark_cancelled(order_id)
        raise


def _mark_cancelled(order_id):
    try:
        with sync_session() as db:
            order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
            if order and order.status in ("running", "pending"):
                order.status = "cancelled"
                order.remark = REMARK_CANCELLED
                order.updated_at = datetime.utcnow()
                _log(db, order_id, "INFO", "订单已被用户取消")
    except Exception:
        pass


async def _run(order_id: int):
    from .jx_pipeline import OrderCancelled, Pipeline

    with sync_session() as db:
        order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
        if not order:
            return
        order.status = "running"
        order.remark = REMARK_RUNNING
        order.updated_at = datetime.utcnow()
        db.commit()
        account = order.account
        from ..crypto import safe_decrypt
        password = safe_decrypt(order.password)
        courses = db.execute(
            select(OrderCourse).where(OrderCourse.order_id == order_id)
            .order_by(OrderCourse.id)).scalars().all()
        total = len(courses)
        order.total_courses = total
        db.commit()

    _log_db(order_id, "INFO", "订单开始执行，账号 %s" % account)

    # 取消标志：调度器 cancel 时 asyncio.Task 被取消，同时置位供管道内轮询
    cancel_flag = {"cancelled": False}

    def log(level, message, course_id=None):
        _log_db(order_id, level, message, course_id)

    def on_course(**kw):
        _update_course(order_id, kw)

    pipe = Pipeline(account, password, log, on_course=on_course,
                    should_cancel=lambda: cancel_flag["cancelled"])

    loop = asyncio.get_event_loop()
    try:
        await loop.run_in_executor(None, pipe.run)
    except OrderCancelled:
        _log_db(order_id, "INFO", "收到取消信号，已停止")
    except Exception as e:
        import traceback
        _log_db(order_id, "ERROR", "订单执行异常: %s\n%s" %
                (e, traceback.format_exc()))
        with sync_session() as db:
            order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
            if order:
                order.status = "failed"
                order.remark = classify_error(e)
                order.updated_at = datetime.utcnow()
                db.commit()
        return

    # 汇总终态
    with sync_session() as db:
        order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
        if not order:
            return
        if order.status == "cancelled":
            pass
        else:
            rows = db.execute(select(OrderCourse).where(OrderCourse.order_id == order_id)
                              ).scalars().all()
            done = sum(1 for c in rows if c.status == "completed")
            failed = sum(1 for c in rows if c.status == "failed")
            order.done_courses = done
            order.failed_courses = failed
            order.total_courses = len(rows)
            if failed == 0 and done == len(rows) and len(rows) > 0:
                order.status = "completed"
                order.remark = REMARK_COMPLETED
            elif done > 0:
                order.status = "failed"
                order.remark = REMARK_PARTIAL_FAILED
            else:
                order.status = "abnormal"
                order.remark = REMARK_ALL_FAILED
            order.updated_at = datetime.utcnow()
            db.commit()
            _log(db, order_id, "INFO",
                 "订单执行完毕：完成 %d/%d，失败 %d，状态=%s" %
                 (done, len(rows), failed, order.status))


def _log_db(order_id, level, message, course_id=None):
    try:
        with sync_session() as db:
            _log(db, order_id, level, message, course_id)
    except Exception:
        pass


def _update_course(order_id, kw):
    """按 course_id 更新 OrderCourse 字段；若不存在则创建。"""
    try:
        with sync_session() as db:
            course_id = kw.get("course_id")
            if not course_id:
                return
            row = db.execute(
                select(OrderCourse).where(OrderCourse.order_id == order_id,
                                          OrderCourse.course_id == course_id)
            ).scalar_one_or_none()
            if row is None:
                row = OrderCourse(order_id=order_id, course_id=course_id,
                                  course_name=kw.get("course_name", ""),
                                  category_name=kw.get("category_name", ""),
                                  video_total=kw.get("video_total", 0))
                db.add(row)
                db.flush()
            for k in ("course_name", "category_name", "video_done", "video_total",
                      "status", "current_chapter", "current_percent",
                      "current_second", "current_duration", "error_msg"):
                if k in kw:
                    setattr(row, k, kw[k])
            if kw.get("status") == "running" and row.started_at is None:
                row.started_at = datetime.utcnow()
            if kw.get("status") in ("completed", "failed"):
                row.finished_at = datetime.utcnow()
            if kw.get("current_chapter"):
                order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
                if order and order.status == "running":
                    order.remark = running_remark(kw["current_chapter"])
            db.commit()
    except Exception:
        pass
