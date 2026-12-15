"""数据模型 — orders / order_courses / order_logs"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base

_BJ_TZ = timezone(timedelta(hours=8))


def _bj_now():
    return datetime.now(_BJ_TZ).replace(tzinfo=None)


class Order(Base):
    """学习订单（一个账号一条订单，程序自动检测学时并补选/学习）"""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    account = Column(String(50), nullable=False, index=True, comment="平台账号(手机号)")
    password = Column(String(300), nullable=False, comment="SM4 加密后的密码")
    status = Column(String(20), default="pending", index=True,
                    comment="pending/retrying/running/completed/failed/cancelled/abnormal")
    total_courses = Column(Integer, default=0, comment="总课程数")
    done_courses = Column(Integer, default=0, comment="已完成课程数")
    failed_courses = Column(Integer, default=0, comment="失败课程数")
    proxy_addr = Column(String(50), comment="代理地址（当前直连）")
    task_type = Column(String(20), default="full", comment="任务类型: full(检测学时+补选+学习)")
    enable_quiz = Column(Integer, default=0, comment="是否刷题（本平台无测验）")
    video_speed = Column(String(10), default="1.0", comment="播放倍速（真实间隔固定）")
    report_rate = Column(Integer, default=60, comment="进度上报间隔(秒)")
    remark = Column(String(200), default="", comment="程序生成的订单备注")
    created_at = Column(DateTime, default=_bj_now, comment="创建时间")
    updated_at = Column(DateTime, default=_bj_now, comment="更新时间")

    courses = relationship("OrderCourse", back_populates="order", lazy="selectin",
                           order_by="OrderCourse.id")


class OrderCourse(Base):
    """订单-课程关联（一门课程 = 一个 item 下的已选课程）"""
    __tablename__ = "order_courses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True, comment="订单ID")
    order = relationship("Order", back_populates="courses")
    course_id = Column(String(40), nullable=False, comment="课程ID")
    class_id = Column(String(40), default="", comment="类别/班级ID（本平台为空）")
    course_name = Column(String(200), nullable=False, comment="课程名")
    teacher_name = Column(String(100), default="", comment="教师名")
    cpi = Column(Integer, default=0, comment="课程参数（保留字段）")
    category_name = Column(String(50), default="", comment="类别名：人工智能课/其他通识课/专业课")
    status = Column(String(20), default="pending", comment="pending/running/completed/failed/skipped")
    video_done = Column(Integer, default=0, comment="已完成视频数")
    video_total = Column(Integer, default=0, comment="视频总数")
    quiz_done = Column(Integer, default=0, comment="测验已完成（本平台为0）")
    quiz_total = Column(Integer, default=0, comment="测验总数（本平台为0）")
    current_chapter = Column(String(200), default="", comment="当前处理的视频名")
    total_points = Column(Integer, default=0, comment="总任务点数")
    done_points = Column(Integer, default=0, comment="已完成任务点数")
    current_percent = Column(Integer, default=0, comment="当前任务点内进度 0-100")
    current_second = Column(Integer, default=0, comment="当前视频已上报秒数")
    current_duration = Column(Integer, default=0, comment="当前视频总秒数")
    error_msg = Column(Text, comment="错误信息")
    started_at = Column(DateTime, comment="开始时间")
    finished_at = Column(DateTime, comment="完成时间")


class OrderLog(Base):
    """订单执行日志"""
    __tablename__ = "order_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, nullable=False, index=True, comment="订单ID")
    course_id = Column(String(40), comment="课程ID(可选)")
    level = Column(String(10), default="INFO", comment="INFO/WARN/ERROR")
    message = Column(Text, nullable=False, comment="日志内容")
    created_at = Column(DateTime, default=_bj_now, comment="创建时间")
