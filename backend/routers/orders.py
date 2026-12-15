"""订单路由 — 查课/提交/列表/详情/取消/补刷/日志/SSE"""
import asyncio
import json
import time
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select

from ..auth import verify_token
from ..database import sync_session
from ..models import Order, OrderCourse, OrderLog
from ..schemas import (ApiResp, CourseInfo, CourseOption, CourseProgressInfo,
                       OrderCourseResp, OrderDetailResp, OrderListResp, OrderLogResp,
                       OrderResp, QueryCoursesReq, QueryCoursesResp, QueryProgressReq,
                       QueryProgressResp, SubmitOrderReq, VerifyAccountReq,
                       VerifyAccountResp)
from ..services.order_scheduler import scheduler
from ..services.project_ctx import resolve_project_ctx
from ..services.remark import (REMARK_CANCELLED, REMARK_PENDING, REMARK_RETRYING)

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _split_account(account: str):
    parts = account.strip().split(maxsplit=1)
    if len(parts) != 2:
        return None, None, "格式错误，请使用: 账号 空格 密码"
    account_name, passwd = parts
    return account_name, passwd, ""


def _mask(phone: str) -> str:
    return phone[:3] + "****" + phone[-4:] if len(phone) == 11 else phone


# ── 查询课程 ──
@router.post("/query-courses", response_model=QueryCoursesResp)
async def query_courses(req: QueryCoursesReq, _t: str = Depends(verify_token)):
    phone, passwd, err = _split_account(req.account)
    if err:
        return QueryCoursesResp(success=False, message=err)
    loop = asyncio.get_event_loop()
    try:
        courses = await loop.run_in_executor(None, _fetch_courses, phone, passwd)
    except Exception as e:
        return QueryCoursesResp(success=False, message="查询失败: %s" % e, account=_mask(phone))
    return QueryCoursesResp(success=True, account=_mask(phone), courses=courses,
                            message="查询成功，共 %d 门课程" % len(courses))


def _fetch_courses(phone, passwd):
    from backend.services.jx_pipeline import Pipeline

    logs = []
    pipe = Pipeline(phone, passwd, lambda lv, msg, cid=None: logs.append(msg))
    pipe.login()
    ctx = pipe.ctx
    out = []
    for cat in ctx.categories:
        for c in pipe.selected_courses(cat.item_id):
            q = {"ddtab": "true", "itemId": cat.item_id, "segId": ctx.segment_id,
                 "projectId": ctx.project_id, "orgId": "1048741401845014528",
                 "type": "1", "courseType": "2", "courseId": c["id"]}
            try:
                lessons = pipe._get_json(
                    "https://www.ttcdw.cn/p/course/services/course/public/course/lesson/"
                    + c["id"] + "?" + __import__("urllib.parse").parse.urlencode(q)
                )["data"] or []
            except Exception:
                lessons = []
            vids = [v for v in lessons if v.get("videoId")]
            done = sum(1 for v in vids
                       if float(v.get("progress") or 0) >= 1.0
                       or int(v.get("studyProgress") or 0) >= int(v.get("duration") or 0))
            out.append(CourseInfo(
                course_id=c["id"], class_id=cat.item_id, course_name=c.get("name", ""),
                teacher_name="", category_name=cat.title, status="selected",
                video_done=done, video_total=len(vids), image_url=""))
    return out


# ── 查询进度 ──
@router.post("/query-progress", response_model=QueryProgressResp)
async def query_progress(req: QueryProgressReq, _t: str = Depends(verify_token)):
    phone, passwd, err = _split_account(req.account)
    if err:
        return QueryProgressResp(success=False, message=err)
    loop = asyncio.get_event_loop()
    try:
        out = await loop.run_in_executor(None, _fetch_progress, phone, passwd, req.courses)
    except Exception as e:
        return QueryProgressResp(success=False, message="查询失败: %s" % e)
    return QueryProgressResp(success=True, progresses=out)


def _fetch_progress(phone, passwd, courses):
    import urllib.parse
    from backend.services.jx_pipeline import Pipeline

    pipe = Pipeline(phone, passwd, lambda *a, **k: None)
    pipe.login()
    ctx = pipe.ctx
    out = []
    for c in courses:
        item_id = c.class_id or ctx.categories[0].item_id
        q = {"ddtab": "true", "itemId": item_id, "segId": ctx.segment_id,
             "projectId": ctx.project_id, "orgId": "1048741401845014528",
             "type": "1", "courseType": "2", "courseId": c.course_id}
        try:
            lessons = pipe._get_json(
                "https://www.ttcdw.cn/p/course/services/course/public/course/lesson/"
                + c.course_id + "?" + urllib.parse.urlencode(q))["data"] or []
        except Exception:
            lessons = []
        vids = [v for v in lessons if v.get("videoId")]
        done = sum(1 for v in vids
                   if float(v.get("progress") or 0) >= 1.0
                   or int(v.get("studyProgress") or 0) >= int(v.get("duration") or 0))
        out.append(CourseProgressInfo(course_id=c.course_id, class_id=c.class_id,
                                      video_done=done, video_total=len(vids)))
    return out


# ── 验证账号并返回培训项目 ──
def _verify_account(phone, passwd):
    """用输入账号密码走一次 SSO 登录并动态解析所属项目；失败抛异常，成功返回 (u-token, ctx)。"""
    import gzip
    import urllib.error
    import urllib.request
    from auto_select import SVC, sso_u_token
    from login import UA, load_config
    cfg = dict(load_config())
    cfg["username"] = phone
    cfg["password"] = passwd
    utok, opener, _ = sso_u_token(cfg)
    ctx = resolve_project_ctx(utok, opener)
    headers = {"accept": "application/json, text/javascript, */*; q=0.01",
               "user-agent": UA, "referer": ctx.referrer,
               "Cookie": "u-token=" + utok,
               "u-platformId": "13145854983311",
               "X-Requested-With": "XMLHttpRequest"}
    url = SVC + "/member/project/V3/" + ctx.project_id + "/indexhandle"
    req = urllib.request.Request(url, headers=headers)
    try:
        resp = opener.open(req, timeout=30)
        b = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            msg = json.loads(raw).get("message") or raw
        except ValueError:
            msg = raw
        raise RuntimeError(msg)
    data = json.loads(b)
    if not data.get("success"):
        raise RuntimeError(data.get("message") or "项目学员校验失败")
    return utok, ctx


@router.post("/verify-account", response_model=VerifyAccountResp)
async def verify_account(req: VerifyAccountReq, _t: str = Depends(verify_token)):
    phone, passwd, err = _split_account(req.account)
    if err:
        return VerifyAccountResp(success=False, message=err)
    loop = asyncio.get_event_loop()
    try:
        _utok, ctx = await loop.run_in_executor(None, _verify_account, phone, passwd)
    except Exception as e:
        return VerifyAccountResp(success=False, message=str(e))
    return VerifyAccountResp(
        success=True, message="账号验证成功", account=_mask(phone),
        course=CourseOption(course_id=ctx.project_id, course_name=ctx.segment_name))


# ── 提交订单 ──
@router.post("/submit", response_model=ApiResp)
async def submit(req: SubmitOrderReq, _t: str = Depends(verify_token)):
    phone, passwd, err = _split_account(req.account)
    if err:
        return ApiResp(success=False, message=err)
    try:
        from login import encrypt_password, load_config
        cfg = load_config()
        enc = encrypt_password(passwd, cfg["sm4_key"], cfg["sm4_iv"])
    except Exception:
        enc = passwd
    with sync_session() as db:
        exists = db.execute(select(Order.id).where(Order.account == phone,
                                                   Order.password == enc)).first()
        if exists:
            return ApiResp(success=False, message="该账号密码已在订单列表中")
        order = Order(account=phone, password=enc, status="pending",
                      task_type=req.task_type, total_courses=len(req.courses),
                      enable_quiz=1 if req.enable_quiz else 0,
                      video_speed=str(req.video_speed), report_rate=req.report_rate,
                      remark=REMARK_PENDING)
        db.add(order)
        db.flush()
        for c in req.courses:
            db.add(OrderCourse(order_id=order.id, course_id=c.course_id,
                               class_id=c.class_id, course_name=c.course_name,
                               teacher_name=c.teacher_name, cpi=c.cpi,
                               category_name=c.category_name, status="pending"))
        db.add(OrderLog(order_id=order.id, level="INFO",
                        message="订单已创建，等待调度（程序将自动检测学时并补选/学习）"))
        db.commit()
        oid = order.id
    scheduler.notify_new_order()
    return ApiResp(success=True, message="已创建订单 #%d" % oid, data={"id": oid})


# ── 列表 ──
def _parse_ymd(s: str, field: str) -> datetime:
    try:
        return datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="%s 日期格式应为 YYYY-MM-DD" % field)


@router.get("/list", response_model=OrderListResp)
def order_list(page: int = 1, page_size: int = 20, status: str | None = None,
               account: str | None = None, order_id: int | None = None,
               course_name: str | None = None,
               date_from: str | None = None, date_to: str | None = None,
               _t: str = Depends(verify_token)):
    conds = []
    if status:
        conds.append(Order.status == status)
    if account and account.strip():
        conds.append(Order.account.contains(account.strip(), autoescape=True))
    if order_id is not None:
        conds.append(Order.id == order_id)
    if course_name and course_name.strip():
        sub = select(OrderCourse.id).where(
            OrderCourse.order_id == Order.id,
            OrderCourse.course_name.contains(course_name.strip(), autoescape=True),
        ).exists()
        conds.append(sub)
    if date_from:
        conds.append(Order.created_at >= _parse_ymd(date_from, "date_from"))
    if date_to:
        conds.append(Order.created_at < _parse_ymd(date_to, "date_to") + timedelta(days=1))

    with sync_session() as db:
        total = db.execute(select(func.count(Order.id)).where(*conds)).scalar() or 0
        rows = db.execute(
            select(Order).where(*conds).order_by(Order.id.desc())
            .offset((page - 1) * page_size).limit(page_size)
        ).scalars().all()
        items = [_to_order_resp(o) for o in rows]
    return OrderListResp(total=total, page=page, page_size=page_size, items=items)


def _to_order_resp(o: Order) -> OrderResp:
    courses = [OrderCourseResp(
        id=c.id, course_id=c.course_id, class_id=c.class_id or "",
        course_name=c.course_name, teacher_name=c.teacher_name or "",
        cpi=c.cpi or 0, category_name=c.category_name or "", status=c.status,
        video_done=c.video_done or 0, video_total=c.video_total or 0,
        quiz_done=c.quiz_done or 0, quiz_total=c.quiz_total or 0,
        current_chapter=c.current_chapter or "", total_points=c.total_points or 0,
        done_points=c.done_points or 0, current_percent=c.current_percent or 0,
        current_second=c.current_second or 0, current_duration=c.current_duration or 0,
        error_msg=c.error_msg, started_at=c.started_at, finished_at=c.finished_at
    ) for c in (o.courses or [])]
    first = courses[0].course_name if courses else ""
    return OrderResp(
        id=o.id, account=o.account, password="", course_name=first, status=o.status,
        total_courses=o.total_courses or 0, done_courses=o.done_courses or 0,
        failed_courses=o.failed_courses or 0, proxy_addr=o.proxy_addr,
        task_type=o.task_type or "full", enable_quiz=bool(o.enable_quiz),
        video_speed=o.video_speed or "1.0", report_rate=o.report_rate or 60,
        remark=o.remark or "",
        created_at=o.created_at, updated_at=o.updated_at, courses=courses)


# ── 详情 ──
@router.get("/{order_id}", response_model=OrderDetailResp)
def order_detail(order_id: int, _t: str = Depends(verify_token)):
    with sync_session() as db:
        o = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
        if not o:
            return OrderDetailResp(id=0, account="", status="", total_courses=0,
                                   done_courses=0, failed_courses=0)
        return _to_order_resp(o)


# ── 取消 ──
@router.post("/{order_id}/cancel", response_model=ApiResp)
def cancel(order_id: int, _t: str = Depends(verify_token)):
    scheduler.cancel_order(order_id)
    with sync_session() as db:
        o = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
        if not o:
            return ApiResp(success=False, message="订单不存在")
        if o.status in ("pending", "retrying"):
            o.status = "cancelled"
            o.remark = REMARK_CANCELLED
            o.updated_at = datetime.utcnow()
            db.add(OrderLog(order_id=order_id, level="INFO", message="订单已取消（尚未开始）"))
            db.commit()
    return ApiResp(success=True, message="已请求停止")


# ── 补刷 ──
@router.post("/{order_id}/retry", response_model=ApiResp)
def retry(order_id: int, _t: str = Depends(verify_token)):
    with sync_session() as db:
        o = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
        if not o:
            return ApiResp(success=False, message="订单不存在")
        if o.status == "running":
            return ApiResp(success=False, message="订单正在运行中")
        o.status = "retrying"
        o.remark = REMARK_RETRYING
        o.done_courses = 0
        o.failed_courses = 0
        o.updated_at = datetime.utcnow()
        for c in (o.courses or []):
            c.status = "pending"
            c.current_percent = 0
            c.current_second = 0
            c.current_duration = 0
            c.error_msg = None
            c.started_at = None
            c.finished_at = None
        db.add(OrderLog(order_id=order_id, level="INFO", message="订单已重新加入队列"))
        db.commit()
    scheduler.notify_new_order()
    return ApiResp(success=True, message="已重新加入队列")


# ── 删除订单 ──
@router.delete("/{order_id}", response_model=ApiResp)
def delete_order(order_id: int, _t: str = Depends(verify_token)):
    """任意状态均可删除：连同 order_courses / order_logs 物理删除。"""
    scheduler.cancel_order(order_id)
    with sync_session() as db:
        o = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
        if not o:
            return ApiResp(success=False, message="订单不存在")
        course_rows = db.execute(
            select(OrderCourse).where(OrderCourse.order_id == order_id)
        ).scalars().all()
        log_rows = db.execute(
            select(OrderLog).where(OrderLog.order_id == order_id)
        ).scalars().all()
        n_courses, n_logs = len(course_rows), len(log_rows)
        for c in course_rows:
            db.delete(c)
        for r in log_rows:
            db.delete(r)
        db.delete(o)
        db.commit()
    return ApiResp(success=True,
                   message="订单 #%d 已删除（课程 %d 门，日志 %d 条）" % (order_id, n_courses, n_logs))


# ── 日志 ──
@router.get("/{order_id}/logs", response_model=list[OrderLogResp])
def logs(order_id: int, limit: int = 100, _t: str = Depends(verify_token)):
    with sync_session() as db:
        rows = db.execute(
            select(OrderLog).where(OrderLog.order_id == order_id)
            .order_by(OrderLog.id.desc()).limit(limit)
        ).scalars().all()
        rows = list(reversed(rows))
        return [OrderLogResp(id=r.id, order_id=r.order_id, course_id=r.course_id,
                             level=r.level, message=r.message, created_at=r.created_at)
                for r in rows]


@router.delete("/{order_id}/logs", response_model=ApiResp)
def clear_logs(order_id: int, _t: str = Depends(verify_token)):
    with sync_session() as db:
        rows = db.execute(select(OrderLog).where(OrderLog.order_id == order_id)).scalars().all()
        n = len(rows)
        for r in rows:
            db.delete(r)
        db.commit()
    return ApiResp(success=True, message="已清除 %d 条日志" % n)


# ── SSE 实时日志 ──
def _progress_snapshot(db, order_id: int):
    """当前/最近视频进度快照：优先运行中课程，否则取最后完成且有秒数的课程；无数据返回 None。"""
    running = db.execute(
        select(OrderCourse).where(OrderCourse.order_id == order_id,
                                  OrderCourse.status == "running")
        .order_by(OrderCourse.id.desc()).limit(1)
    ).scalar_one_or_none()
    row = None
    if running is not None and (running.current_duration or 0) > 0 and running.current_chapter:
        row = running
    else:
        row = db.execute(
            select(OrderCourse).where(OrderCourse.order_id == order_id,
                                      OrderCourse.current_duration > 0,
                                      OrderCourse.current_chapter != "")
            .order_by(OrderCourse.finished_at.desc(), OrderCourse.id.desc()).limit(1)
        ).scalar_one_or_none()
    if row is None:
        return None
    duration = int(row.current_duration or 0)
    if duration <= 0 or not row.current_chapter:
        return None
    second = max(0, int(row.current_second or 0))
    percent = max(0, min(100, int(row.current_percent or 0)))
    return {"course_id": row.course_id, "chapter": row.current_chapter,
            "second": second, "duration": duration, "percent": percent}


@router.get("/{order_id}/logs/stream")
async def logs_stream(order_id: int, token: str = Query(default="")):
    """SSE 推流。EventSource 无法自定义 Header，故用 query 传 token。"""
    from ..auth import _TOKENS
    if not token or _TOKENS.get(token, 0) < time.time():
        return StreamingResponse(iter([b"data: {\"done\": true}\n\n"]),
                                 media_type="text/event-stream")

    async def gen():
        last_id = 0
        last_progress = None
        idle = 0
        while True:
            with sync_session() as db:
                rows = db.execute(
                    select(OrderLog).where(OrderLog.order_id == order_id,
                                           OrderLog.id > last_id)
                    .order_by(OrderLog.id).limit(100)
                ).scalars().all()
                for r in rows:
                    last_id = r.id
                    payload = {"level": r.level, "message": r.message,
                               "course_id": r.course_id,
                               "created_at": r.created_at.isoformat() if r.created_at else ""}
                    yield ("data: " + json.dumps(payload, ensure_ascii=False) + "\n\n").encode()
                progress = _progress_snapshot(db, order_id)
                o = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
                running = o and o.status in ("running", "pending", "retrying")
            if progress is not None and progress != last_progress:
                last_progress = progress
                yield ("event: progress\ndata: " +
                       json.dumps(progress, ensure_ascii=False) + "\n\n").encode()
            if not running and not rows:
                yield b'data: {"done": true}\n\n'
                return
            idle += 1
            await asyncio.sleep(0.5)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})
