# -*- coding: utf-8 -*-
"""江西平台学习管道

一个账号 = 一个订单。管道流程（对应 B 方案）：
  1. SSO 登录取 u-token（运行时，不落盘）
  2. 逐类别读取考核要求与当前学时
  3. 学时不足 → 随机补选课程；学时已足 → 直接进入学习
  4. 逐课程读视频目录，跳过已完成，未完成按真实 60 秒间隔上报进度

复用根目录已验证逻辑：login.encrypt_password / auto_select.sso_u_token /
study_video 的 enter_course 与 3003 槽位占用处理。
"""
import gzip
import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request

from login import UA, load_config
from auto_select import SEC_PER_HOUR, SVC, TTCDW, sso_u_token
from .project_ctx import resolve_project_ctx

ORG_ID = "1048741401845014528"
PLATFORM_ID = "13145854983311"
INTERVAL = 62                 # 实测成功的上报间隔
STEP = 60                     # 每次 study 推进秒数
RETRY_TIMES = 3
RETRY_INTERVAL = 3
NET_RETRY_TIMES = 3           # 网络层超时重试次数
NET_RETRY_INTERVAL = 5        # 网络层超时重试间隔（秒）
NET_READ_TIMEOUT = 30         # socket 读取超时（秒）
SVC_PROGRESS = "https://www.ttcdw.cn/p/course/services/member/study/progress?orgId=" + ORG_ID
SVC_COURSE = "https://www.ttcdw.cn/p/course/services"


class SlotBusy(Exception):
    """3003：同一账号同一时间只支持一门课程计时，槽位被其他会话占用。"""


class NetTimeout(Exception):
    """网络层读取超时/连接异常，区别于业务码 3003 的 SlotBusy。"""


class OrderCancelled(Exception):
    """订单被用户取消。"""


class Pipeline:
    """单账号学习管道。日志与进度通过回调写入数据库。"""

    def __init__(self, account, password, log, on_course=None, should_cancel=None):
        self.account = account
        self.password = password
        self.log = log                      # log(level, message, course_id=None)
        self.on_course = on_course or (lambda **kw: None)
        self.should_cancel = should_cancel or (lambda: False)
        self.utok = ""
        self.opener = None
        self.mem_id = ""
        self.common = {}
        self.ctx = None

    # ---------- 基础请求 ----------
    def _check_cancel(self):
        if self.should_cancel():
            raise OrderCancelled()

    def _get_json(self, url, headers=None):
        req = urllib.request.Request(url, headers=headers or self.common)
        for attempt in range(1, NET_RETRY_TIMES + 1):
            t0 = time.monotonic()
            try:
                resp = self.opener.open(req, timeout=NET_READ_TIMEOUT)
                b = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return json.loads(b)
            except urllib.error.HTTPError:
                raise
            except (TimeoutError, urllib.error.URLError) as e:
                elapsed = time.monotonic() - t0
                self.log("WARN", "[网络重试 %d/%d] GET %s 耗时 %.1fs 原文: %r" %
                         (attempt, NET_RETRY_TIMES, url, elapsed, e))
                if attempt == NET_RETRY_TIMES:
                    raise NetTimeout("GET %s 耗时 %.1fs 网络异常: %s" % (url, elapsed, e))
                time.sleep(NET_RETRY_INTERVAL)

    def _post_quiet(self, url, form):
        h = dict(self.common)
        h.update({"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                  "Origin": TTCDW})
        req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(),
                                     headers=h, method="POST")
        for attempt in range(1, NET_RETRY_TIMES + 1):
            t0 = time.monotonic()
            try:
                resp = self.opener.open(req, timeout=NET_READ_TIMEOUT)
                b = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return b
            except urllib.error.HTTPError:
                return b""
            except (TimeoutError, urllib.error.URLError) as e:
                elapsed = time.monotonic() - t0
                self.log("WARN", "[网络重试 %d/%d] POST %s 耗时 %.1fs 原文: %r" %
                         (attempt, NET_RETRY_TIMES, url, elapsed, e))
                if attempt == NET_RETRY_TIMES:
                    raise NetTimeout("POST %s 耗时 %.1fs 网络异常: %s" % (url, elapsed, e))
                time.sleep(NET_RETRY_INTERVAL)

    # ---------- 登录 ----------
    def login(self):
        cfg = dict(load_config())
        cfg["username"] = self.account
        cfg["password"] = self.password
        self.log("INFO", "正在登录平台（SSO）...")
        self.utok, self.opener, _ = sso_u_token(cfg)
        self.common = {"accept": "application/json, text/javascript, */*; q=0.01",
                       "user-agent": UA, "referer": "https://www.ttcdw.cn/",
                       "Cookie": "u-token=" + self.utok,
                       "u-platformId": PLATFORM_ID,
                       "X-Requested-With": "XMLHttpRequest"}
        info = self._get_json(SVC_COURSE + "/org/mem/orgstudent/info?orgId=" + ORG_ID)
        self.mem_id = info["data"]["student"]["memId"]
        self.log("INFO", "登录成功，memId=%s" % self.mem_id)
        self.ctx = resolve_project_ctx(self.utok, self.opener)
        self.common["referer"] = self.ctx.referrer
        self.log("INFO", "已解析项目 projectId=%s classId=%s segmentId=%s 类别=%d 个" %
                 (self.ctx.project_id, self.ctx.class_id, self.ctx.segment_id,
                  len(self.ctx.categories)))

    # ---------- 学时 ----------
    def user_hour(self):
        url = (SVC + "/member/project/myClassroom/segmentData/" + self.ctx.project_id +
               "/segment/" + self.ctx.segment_id)
        return self._get_json(url)["data"]["data"].get("userHour")

    def selected_courses(self, item_id):
        params = {"pageSize": 100, "pageNum": 1, "itemId": item_id,
                  "segmentId": self.ctx.segment_id, "projectId": self.ctx.project_id,
                  "types": "-1"}
        url = (SVC + "/member/project/memberCourse/optional/course/list?" +
               urllib.parse.urlencode(params))
        return self._get_json(url)["data"] or []

    # ---------- 补选 ----------
    def fill_hours(self, item_id, title, target_hours):
        """学时不足时随机补选，使总学时落入 [target, target+1)。"""
        selected = self.selected_courses(item_id)
        chosen_sec = sum(int(c.get("duration", 0)) for c in selected)
        chosen_hour = chosen_sec / SEC_PER_HOUR
        if chosen_sec >= target_hours * SEC_PER_HOUR:
            self.log("INFO", "[%s] 学时已达标 %.2f/%.0f，跳过补选" %
                     (title, chosen_hour, target_hours))
            return
        need_sec = target_hours * SEC_PER_HOUR - chosen_sec
        cap_sec = (target_hours + 1) * SEC_PER_HOUR - chosen_sec
        self.log("INFO", "[%s] 学时不足 %.2f/%.0f，需补 %.2f 学时" %
                 (title, chosen_hour, target_hours, need_sec / SEC_PER_HOUR))

        params = {"pageSize": 100, "pageNum": 1, "itemId": item_id,
                  "segmentId": self.ctx.segment_id, "projectId": self.ctx.project_id}
        url = SVC + "/org/mem/optional/course/list?" + urllib.parse.urlencode(params)
        pool_all = []
        page = 1
        while True:
            p = dict(params)
            p["pageNum"] = page
            d = self._get_json(SVC + "/org/mem/optional/course/list?" +
                               urllib.parse.urlencode(p))
            data = d.get("data") or []
            pool_all.extend(data)
            total = int(d["page"]["totalCount"])
            if len(pool_all) >= total or not data:
                break
            page += 1

        selected_ids = {c["id"] for c in selected}
        pool = [c for c in pool_all
                if c["id"] not in selected_ids and int(c.get("duration", 0)) > 0]
        random.shuffle(pool)
        picked, acc = [], 0
        for c in pool:
            self._check_cancel()
            dur = int(c["duration"])
            if acc + dur <= cap_sec:
                picked.append(c)
                acc += dur
            if acc >= need_sec:
                break
        if not (need_sec <= acc < cap_sec):
            self.log("WARN", "[%s] 未能凑出目标区间，本次补 %.2f 学时，跳过补选" %
                     (title, acc / SEC_PER_HOUR))
            return

        ids = ",".join(c["id"] for c in picked)
        form = urllib.parse.urlencode({"projectId": self.ctx.project_id, "courseIds": ids,
                                       "segmentId": self.ctx.segment_id,
                                       "itemId": item_id}).encode()
        h = {"accept": "application/json, text/plain, */*",
             "content-type": "application/x-www-form-urlencoded",
             "origin": TTCDW, "referer": self.ctx.referrer, "user-agent": UA,
             "Cookie": "u-token=" + self.utok}
        req = urllib.request.Request(SVC + "/org/mem/optional/course/add",
                                     data=form, headers=h, method="POST")
        try:
            resp = self.opener.open(req, timeout=30)
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            self.log("ERROR", "[%s] 补选提交失败 HTTP %s，服务端原文: %s" %
                     (title, e.code, raw))
            raise RuntimeError("补选提交失败 HTTP %s: %s" % (e.code, raw))
        b = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
        self.log("INFO", "[%s] 补选 %d 门（+%.2f 学时）→ %s" %
                 (title, len(picked), acc / SEC_PER_HOUR, b.decode(errors="replace")))

    # ---------- 学习 ----------
    def enter_course(self, course_id, item_id):
        """切换学习槽位：复刻进入课程页的初始化序列（缺此序列 studyBegin 会 3003）。"""
        ts = str(int(time.time() * 1000))
        q = {"ddtab": "true", "itemId": item_id, "segId": self.ctx.segment_id,
             "projectId": self.ctx.project_id, "orgId": ORG_ID, "type": "1",
             "courseType": "2", "courseId": course_id, "id": course_id,
             "isContent": "false"}
        self._get_json(SVC_COURSE + "/course/public/course/entrance/" + course_id +
                       "?" + urllib.parse.urlencode(q))
        self._get_json(SVC_COURSE + "/org/member/study/project/course/param?projectId=" +
                       self.ctx.project_id + "&courseId=" + course_id + "&_=" + ts +
                       "&orgId=" + ORG_ID)
        q2 = dict(q)
        q2["sourceType"] = "1"
        self._get_json(SVC_COURSE + "/course/public/course/lesson/" + course_id +
                       "?" + urllib.parse.urlencode(q2))
        self._get_json(SVC_COURSE + "/member/study/restriction/period?projectId=" +
                       self.ctx.project_id + "&_=" + ts + "&orgId=" + ORG_ID)
        self._post_quiet(SVC_COURSE + "/org/mem/coursewareMemTime/addCoursewareMemTime?orgId=" + ORG_ID,
                         {"memberId": self.mem_id, "courseId": course_id, "videoId": "-1",
                          "opType": "1", "opTime": ts, "sourse": "0"})
        self._post_quiet(SVC_COURSE + "/course/public/course/course_hits/" + course_id +
                         "?orgId=" + ORG_ID, {"visitType": "1", "schemaType": "1"})

    def _report(self, course_id, item_id, video_id, play_progress, is_finish, event_type):
        body = {"courseId": course_id, "itemId": item_id, "videoId": video_id,
                "playProgress": str(play_progress), "segId": self.ctx.segment_id,
                "isFinish": "true" if is_finish else "false", "type": "1", "tjzj": "1",
                "clockInDot": str(play_progress), "sourceId": self.ctx.project_id,
                "clockInRule": "0", "timeLimit": "6", "eventType": event_type}
        h = dict(self.common)
        h.update({"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                  "Origin": TTCDW, "encryptionValue": course_id, "isEncryption": "true"})
        req = urllib.request.Request(SVC_PROGRESS, data=urllib.parse.urlencode(body).encode(),
                                     headers=h, method="POST")
        t0 = time.monotonic()
        try:
            resp = self.opener.open(req, timeout=NET_READ_TIMEOUT)
            b = resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            try:
                rc = json.loads(raw).get("resultCode")
            except ValueError:
                rc = None
            if rc == 3003:
                raise SlotBusy(raw)
            raise
        except (TimeoutError, urllib.error.URLError) as e:
            raise NetTimeout("POST %s 耗时 %.1fs 网络异常: %s" %
                             (SVC_PROGRESS, time.monotonic() - t0, e))
        if resp.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
        return b.decode(errors="replace")

    def report_retry(self, *args):
        busy_attempt = 0
        net_attempt = 0
        while busy_attempt < RETRY_TIMES and net_attempt < NET_RETRY_TIMES:
            self._check_cancel()
            try:
                return self._report(*args)
            except SlotBusy:
                busy_attempt += 1
                if busy_attempt >= RETRY_TIMES:
                    raise
                self.log("WARN", "上报被 3003 拒绝，%d 秒后重试 (%d/%d)" %
                         (RETRY_INTERVAL, busy_attempt, RETRY_TIMES))
                time.sleep(RETRY_INTERVAL)
            except NetTimeout as e:
                net_attempt += 1
                if net_attempt >= NET_RETRY_TIMES:
                    raise
                self.log("WARN", "上报网络超时，%d 秒后重试 (%d/%d): %s" %
                         (NET_RETRY_INTERVAL, net_attempt, NET_RETRY_TIMES, e))
                time.sleep(NET_RETRY_INTERVAL)

    def study_category(self, item_id, title):
        courses = self.selected_courses(item_id)
        self.log("INFO", "[%s] 已选课程 %d 门，开始学习" % (title, len(courses)))
        for course in courses:
            self._check_cancel()
            course_id = course["id"]
            name = course.get("name", "")
            q = {"ddtab": "true", "itemId": item_id, "segId": self.ctx.segment_id,
                 "projectId": self.ctx.project_id, "orgId": ORG_ID, "type": "1",
                 "courseType": "2", "courseId": course_id}
            lesson_url = (SVC_COURSE + "/course/public/course/lesson/" + course_id +
                          "?" + urllib.parse.urlencode(q))
            lessons = self._get_json(lesson_url)["data"] or []
            videos = [v for v in lessons if v.get("videoId")]
            total = len(videos)
            done_cnt = sum(1 for v in videos
                           if float(v.get("progress") or 0) >= 1.0
                           or int(v.get("studyProgress") or 0) >= int(v.get("duration") or 0))
            self.on_course(course_id=course_id, course_name=name,
                           category_name=title, video_done=done_cnt, video_total=total,
                           status="running", current_chapter="")
            self.log("INFO", "课程《%s》视频 %d 个，已完成 %d" % (name[:30], total, done_cnt),
                     course_id)

            try:
                for v in videos:
                    self._check_cancel()
                    duration = int(v.get("duration") or 0)
                    done = (float(v.get("progress") or 0) >= 1.0 or
                            int(v.get("studyProgress") or 0) >= duration)
                    if done:
                        continue
                    if duration <= 0:
                        continue
                    cur = int(v.get("studyProgress") or 0)
                    self.on_course(course_id=course_id, current_chapter=v.get("name", ""),
                                   current_second=cur, current_duration=duration,
                                   current_percent=int(cur * 100 / duration) if duration else 0)
                    self.log("INFO", "[学习] %s 从 %ds/%ds" %
                             (v.get("name", "")[:28], cur, duration), course_id)
                    self.enter_course(course_id, item_id)
                    self.report_retry(course_id, item_id, v["videoId"], cur, False, "studyBegin")
                    while cur < duration:
                        self._check_cancel()
                        time.sleep(INTERVAL)
                        cur = min(cur + STEP, duration)
                        finished = cur >= duration
                        self.report_retry(course_id, item_id, v["videoId"], cur,
                                          finished, "study")
                        self.on_course(course_id=course_id,
                                       current_percent=int(cur * 100 / duration),
                                       current_second=cur, current_duration=duration)
                    self.report_retry(course_id, item_id, v["videoId"], duration, True, "studyEnd")
                    done_cnt += 1
                    self.on_course(course_id=course_id, video_done=done_cnt)
            except SlotBusy:
                self.log("WARN", "课程《%s》连续被 3003 拒绝，判定槽位被其他会话占用，跳过" %
                         name[:30], course_id)
                self.on_course(course_id=course_id, status="failed",
                               error_msg="学习槽位被其他会话占用(3003)")
                continue
            except NetTimeout as e:
                self.log("WARN", "课程《%s》网络超时，跳过：%s" % (name[:30], e), course_id)
                self.on_course(course_id=course_id, status="failed",
                               error_msg="网络超时: %s" % e)
                continue

            self.on_course(course_id=course_id, status="completed", video_done=done_cnt)
            self.log("INFO", "课程《%s》完成" % name[:30], course_id)

    # ---------- 主流程 ----------
    def run(self):
        self.login()
        for cat in self.ctx.categories:
            self._check_cancel()
            self.log("INFO", "[%s] 考核要求 %.0f 学时" % (cat.title, cat.target_hours))
            self.fill_hours(cat.item_id, cat.title, cat.target_hours)
            self.study_category(cat.item_id, cat.title)
        self.log("INFO", "全部类别处理完毕，当前总学时 %s" % self.user_hour())
