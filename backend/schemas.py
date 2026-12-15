"""Pydantic 请求/响应模型"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Auth ──
class LoginReq(BaseModel):
    username: str = Field(..., description="管理员用户名")
    password: str = Field(..., description="管理员密码")


class TokenResp(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ── 课程查询 ──
class QueryCoursesReq(BaseModel):
    account: str = Field(..., description="账号密码，空格分隔: 13812345678 password123")


class VerifyAccountReq(BaseModel):
    account: str = Field(..., description="账号密码，空格分隔")


class CourseOption(BaseModel):
    course_id: str
    course_name: str


class VerifyAccountResp(BaseModel):
    success: bool
    message: str = ""
    account: str = ""
    course: Optional[CourseOption] = None


class CourseInfo(BaseModel):
    course_id: str
    class_id: str = ""
    course_name: str
    teacher_name: str = ""
    cpi: int = 0
    status: str = ""
    category_name: str = ""
    video_done: int = 0
    video_total: int = 0
    image_url: str = ""


class QueryCoursesResp(BaseModel):
    success: bool
    message: str = ""
    account: str = ""
    courses: list[CourseInfo] = []


# ── 订单提交 ──
class CourseSelect(BaseModel):
    course_id: str
    class_id: str = ""
    course_name: str
    teacher_name: str = ""
    cpi: int = 0
    category_name: str = ""


class SubmitOrderReq(BaseModel):
    account: str = Field(..., description="账号密码，空格分隔")
    courses: list[CourseSelect] = Field(default_factory=list,
                                        description="勾选的课程；留空表示全部类别自动处理")
    task_type: str = Field("full", description="任务类型: full")
    enable_quiz: bool = False
    video_speed: float = 1.0
    report_rate: int = 60
    use_proxy: bool = False


# ── 订单响应 ──
class OrderCourseResp(BaseModel):
    id: int
    course_id: str
    class_id: str = ""
    course_name: str
    teacher_name: Optional[str] = ""
    cpi: Optional[int] = 0
    category_name: str = ""
    status: str
    video_done: int
    video_total: int
    quiz_done: int
    quiz_total: int
    current_chapter: str = ""
    total_points: int = 0
    done_points: int = 0
    current_percent: int = 0
    current_second: int = 0
    current_duration: int = 0
    error_msg: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class OrderResp(BaseModel):
    id: int
    account: str
    password: str = ""
    course_name: str = ""
    status: str
    total_courses: int
    done_courses: int
    failed_courses: int
    proxy_addr: Optional[str] = None
    task_type: str = "full"
    enable_quiz: bool = False
    video_speed: str = "1.0"
    report_rate: int = 60
    remark: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    courses: list[OrderCourseResp] = []


class OrderDetailResp(OrderResp):
    pass


class OrderListResp(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[OrderResp]


class OrderLogResp(BaseModel):
    id: int
    order_id: int
    course_id: Optional[str] = None
    level: str
    message: str
    created_at: Optional[datetime] = None


class ApiResp(BaseModel):
    success: bool
    message: str = ""
    data: Optional[object] = None


# ── 任务点进度查询 ──
class ProgressCourseItem(BaseModel):
    course_id: str
    class_id: str = ""


class QueryProgressReq(BaseModel):
    account: str = Field(..., description="账号密码，空格分隔")
    courses: list[ProgressCourseItem] = Field(..., min_length=1)


class CourseProgressInfo(BaseModel):
    course_id: str
    class_id: str = ""
    video_done: int = 0
    video_total: int = 0


class QueryProgressResp(BaseModel):
    success: bool
    message: str = ""
    progresses: list[CourseProgressInfo] = []
