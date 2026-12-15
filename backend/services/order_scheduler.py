"""订单调度器 — asyncio 并发 + 账号级互斥（照 CxKitty）

多账号互不影响：每个订单一个独立 asyncio.Task 并发执行。
同一账号同时只允许一个订单运行（平台单账号单学习槽位，多会话会互相踢线/3003）。
"""
import asyncio

from sqlalchemy import select

from ..config import MAX_RUNNING_SLOTS
from ..database import sync_session
from ..models import Order
from .order_runner import process_order


class OrderScheduler:
    _running: bool = False
    _task = None
    _poll_interval: float = 5
    _max_running_slots: int = 0
    _running_tasks: dict

    def __init__(self, poll_interval: float = 5):
        self._poll_interval = poll_interval
        self._max_running_slots = MAX_RUNNING_SLOTS
        self._running_tasks = {}
        self._new_order_event = asyncio.Event()

    def notify_new_order(self):
        self._new_order_event.set()

    def cancel_order(self, order_id: int):
        task = self._running_tasks.get(order_id)
        if task and not task.done():
            task.cancel()
            print(f"[调度器] 已请求取消订单 {order_id}")

    def start(self):
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._async_loop(), name="JxOrderScheduler")

    def shutdown(self):
        self._running = False
        self._new_order_event.set()
        if self._task and not self._task.done():
            self._task.cancel()

    async def _async_loop(self):
        while self._running:
            try:
                await self._scan_and_dispatch()
            except asyncio.CancelledError:
                raise
            except Exception:
                import traceback
                traceback.print_exc()
            try:
                await asyncio.wait_for(self._new_order_event.wait(),
                                       timeout=self._poll_interval)
            except asyncio.TimeoutError:
                pass
            self._new_order_event.clear()

    async def _scan_and_dispatch(self):
        """派发条件：槽位未满 + 账号级互斥（同账号只跑一个订单）。"""
        if self._max_running_slots > 0 and len(self._running_tasks) >= self._max_running_slots:
            return

        with sync_session() as db:
            running_ids = list(self._running_tasks.keys()) if self._running_tasks else [-1]
            running_accounts = set(
                db.execute(select(Order.account).where(Order.id.in_(running_ids))).scalars().all()
            )
            conditions = [
                Order.status.in_(["pending", "retrying"]),
                Order.id.notin_(running_ids),
            ]
            if running_accounts:
                conditions.append(Order.account.notin_(running_accounts))
            order = db.execute(
                select(Order).where(*conditions).order_by(Order.id).limit(1)
            ).scalar_one_or_none()
            if order is None:
                return
            order_id = order.id

        task = asyncio.create_task(self._execute_order(order_id))
        self._running_tasks[order_id] = task

    async def _execute_order(self, order_id: int):
        try:
            await process_order(order_id)
        finally:
            self._running_tasks.pop(order_id, None)


scheduler = OrderScheduler()
