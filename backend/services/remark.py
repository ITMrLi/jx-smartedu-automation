"""订单备注 — 程序生成的日志/状态总结（固定文案 + 失败归类 + 历史回填）

备注不是人工填写，规则：
  - 与订单状态联动，在状态写入处同步写 orders.remark
  - 失败原因按日志原文关键字归类为固定短句
  - 历史订单（remark 为空）由 backfill_remarks 按其日志/课程状态一次性回填
"""
from sqlalchemy import select

from ..models import Order, OrderCourse, OrderLog

REMARK_PENDING = "等待调度"
REMARK_RETRYING = "补刷排队中"
REMARK_RUNNING = "正在学习"
REMARK_COMPLETED = "全部课程已完成"
REMARK_CANCELLED = "已取消（用户停止）"
REMARK_PARTIAL_FAILED = "部分课程失败，已停止"
REMARK_ALL_FAILED = "全部课程失败"
REMARK_ERROR_FALLBACK = "订单执行异常（具体见日志）"

CHAPTER_MAX_LEN = 40

# 失败原文关键字 → 固定短句；按顺序匹配，先命中先用
_ERROR_RULES = [
    (("未找到所属培训项目",), "未找到所属培训项目"),
    (("用户名或密码错误",), "账号密码错误"),
    (("短信验证码登录",), "登录失败次数过多，需短信验证码登录"),
    (("不是该项目下学员", "没有权限"), "非项目学员，无权限"),
    (("redirect_uri",), "登录响应异常（缺少 redirect_uri）"),
]

# 仅由状态即可确定的备注（running/failed 需结合日志或课程）
_STATUS_REMARK = {
    "pending": REMARK_PENDING,
    "retrying": REMARK_RETRYING,
    "completed": REMARK_COMPLETED,
    "cancelled": REMARK_CANCELLED,
}


def running_remark(chapter: str) -> str:
    chapter = (chapter or "").strip()
    if not chapter:
        return REMARK_RUNNING
    chapter = chapter[:CHAPTER_MAX_LEN]
    # 章节名自带书名号时不再外包一层《》，避免出现《《…》…》式嵌套
    if "《" in chapter or "》" in chapter:
        return "正在学习" + chapter
    return "正在学习《%s》" % chapter


def classify_error(text) -> str:
    s = str(text or "")
    for keys, remark in _ERROR_RULES:
        if any(k in s for k in keys):
            return remark
    return REMARK_ERROR_FALLBACK


def _remark_from_history(db, order: Order) -> str:
    """按订单现有日志/课程状态推导备注（仅用于 remark 为空的历史订单）。"""
    status = order.status
    if status == "failed":
        # 只取本轮执行的 ERROR 日志：晚于最近一次“订单开始执行/重新加入队列”
        boundary = 0
        for msg, lid in db.execute(
            select(OrderLog.message, OrderLog.id)
            .where(OrderLog.order_id == order.id)
            .order_by(OrderLog.id.desc())
        ).all():
            if msg.startswith("订单开始执行") or msg == "订单已重新加入队列":
                boundary = lid
                break
        err = db.execute(
            select(OrderLog.message)
            .where(OrderLog.order_id == order.id, OrderLog.level == "ERROR",
                   OrderLog.id > boundary)
            .order_by(OrderLog.id.desc()).limit(1)
        ).scalar_one_or_none()
        return classify_error(err) if err else REMARK_PARTIAL_FAILED
    if status == "running":
        chapter = db.execute(
            select(OrderCourse.current_chapter)
            .where(OrderCourse.order_id == order.id,
                   OrderCourse.status == "running",
                   OrderCourse.current_chapter != "")
            .order_by(OrderCourse.id).limit(1)
        ).scalar_one_or_none()
        if chapter:
            return running_remark(chapter)
        msg = db.execute(
            select(OrderLog.message)
            .where(OrderLog.order_id == order.id, OrderLog.message.like("[学习]%"))
            .order_by(OrderLog.id.desc()).limit(1)
        ).scalar_one_or_none()
        if msg:
            part = msg[len("[学习]"):].strip()
            if " 从 " in part:
                part = part.rsplit(" 从 ", 1)[0].strip()
            return running_remark(part)
        return REMARK_RUNNING
    if status == "abnormal":
        return REMARK_ALL_FAILED
    return _STATUS_REMARK.get(status, "")


def backfill_remarks(db) -> int:
    """给 remark 为空的历史订单回填备注；幂等，返回回填条数。"""
    rows = db.execute(
        select(Order).where((Order.remark.is_(None)) | (Order.remark == ""))
    ).scalars().all()
    n = 0
    for o in rows:
        remark = _remark_from_history(db, o)
        if remark:
            o.remark = remark
            n += 1
    return n
