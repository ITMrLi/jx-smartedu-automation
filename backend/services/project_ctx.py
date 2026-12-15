"""账号级项目上下文解析 — 登录后向平台实时查询所属项目/学习段/课程类别

替代原先写死的 PROJECT_ID / SEGMENT_ID / CATEGORIES：
  1. GET https://www.ttcdw.com.cn/api/org/mem/v1/jx/project?u-token=...   取 projectId/classId
  2. GET SVC /member/project/myClassroom/listSegment                      取 segmentId/name
  3. GET SVC /member/project/myClassroom/segmentData/{pid}/segment/{sid} 取 itemList
  4. 课程类别 = itemList 中 type == "2" 的条目；目标学时 = assessNumTimes/convertNum*convertHour
"""
import gzip
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from login import UA

ORG_ID = "1048741401845014528"
PROJECT_API = "https://www.ttcdw.com.cn/api/org/mem/v1/jx/project"
SVC = "https://www.ttcdw.cn/p/uc/services"
COURSE_ITEM_TYPE = "2"


class ProjectResolveError(RuntimeError):
    """无法解析账号所属项目/学习段/课程类别。"""


@dataclass
class CategoryCtx:
    item_id: str
    title: str
    target_hours: float


@dataclass
class ProjectCtx:
    project_id: str
    class_id: str
    segment_id: str
    segment_name: str
    categories: list = field(default_factory=list)
    seg_data: dict = field(default_factory=dict)
    referrer: str = ""


def _get_json(opener, url, headers, timeout=30):
    req = urllib.request.Request(url, headers=headers)
    resp = opener.open(req, timeout=timeout)
    b = resp.read()
    if resp.headers.get("Content-Encoding") == "gzip":
        b = gzip.decompress(b)
    text = b.decode("utf-8", errors="replace").strip()
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find("("), text.rfind(")")
        if 0 <= start < end:
            try:
                return json.loads(text[start + 1:end])
            except ValueError:
                pass
        raise ProjectResolveError("未找到所属培训项目：接口返回非 JSON 原文=%s" % text[:300])


def resolve_project_ctx(utok: str, opener) -> ProjectCtx:
    """按登录后的 u-token 解析账号所属项目/学习段/课程类别；失败抛 ProjectResolveError（带平台原文）。"""
    common = {
        "accept": "application/json, text/javascript, */*; q=0.01",
        "user-agent": UA,
        "referer": "https://www.ttcdw.cn/",
        "Cookie": "u-token=" + utok,
        "X-Requested-With": "XMLHttpRequest",
    }

    # [1] 账号所属项目 + 班级
    url = PROJECT_API + "?" + urllib.parse.urlencode({"u-token": utok})
    d = _get_json(opener, url, common)
    info = d.get("data") if isinstance(d.get("data"), dict) else {}
    project_id = str(info.get("projectId") or "")
    class_id = str(info.get("classId") or "")
    if not d.get("success") or not project_id or info.get("jxStudent") is False:
        raise ProjectResolveError("未找到所属培训项目：%s" % json.dumps(d, ensure_ascii=False)[:300])

    # [2] 项目下的学习段
    url = (SVC + "/member/project/myClassroom/listSegment?" +
           urllib.parse.urlencode({"pageSize": 7, "pageNum": 1,
                                   "projectId": project_id, "classId": class_id}))
    d = _get_json(opener, url, common)
    segs = d.get("data") or []
    if not d.get("success") or not segs:
        raise ProjectResolveError("未找到所属培训项目学习段：%s" % json.dumps(d, ensure_ascii=False)[:300])
    seg = segs[0]
    segment_id = str(seg.get("id") or "")
    segment_name = str(seg.get("name") or "")
    if not segment_id:
        raise ProjectResolveError("未找到所属培训项目学习段：%s" % json.dumps(seg, ensure_ascii=False)[:300])

    # [3] 学习段考核要求与类别条目
    url = SVC + "/member/project/myClassroom/segmentData/" + project_id + "/segment/" + segment_id
    d = _get_json(opener, url, common)
    seg_data = ((d.get("data") or {}).get("data") or {}) if d.get("success") else {}
    items = seg_data.get("itemList") or []
    if not d.get("success") or not items:
        raise ProjectResolveError("未找到所属培训项目课程类别：%s" % json.dumps(d, ensure_ascii=False)[:300])

    categories = []
    for it in items:
        if str(it.get("type")) != COURSE_ITEM_TYPE:
            continue
        try:
            target = (float(it["assessNumTimes"]) / float(it["convertNum"]) *
                      float(it["convertHour"]))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
        categories.append(CategoryCtx(item_id=str(it["id"]), title=it.get("title", ""),
                                      target_hours=target))
    if not categories:
        raise ProjectResolveError("未找到所属培训项目课程类别：%s" % json.dumps(items, ensure_ascii=False)[:300])

    referrer = ("https://www.ttcdw.cn/p/uc/myClassroom/" + project_id +
                "/center/" + (class_id or project_id) + "?orgId=" + ORG_ID)
    return ProjectCtx(project_id=project_id, class_id=class_id, segment_id=segment_id,
                      segment_name=segment_name, categories=categories,
                      seg_data=seg_data, referrer=referrer)
