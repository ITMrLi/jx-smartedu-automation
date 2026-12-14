# -*- coding: utf-8 -*-
"""三类课程 · 自动学习

跳过已完成视频，对未完成视频按真实 60 秒间隔上报 study/progress 直至完成。
服务端校验请求到达的真实时间间隔：实测瞬间连发返回 progress:-1 且不计时，
间隔约 60 秒上报后 userHour 从 0.0 增至 0.15。

视频目录来自 course/public/course/lesson/{courseId}，
完成判据为 progress>=1.0 或 studyProgress>=duration。
所有会话凭证运行时获取，不落盘。
"""
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from login import UA, load_config
from auto_select import (CATEGORIES, PROJECT_ID, REFERRER, SEGMENT_ID,
                         SVC, TTCDW, sso_u_token)

ORG_ID = "1048741401845014528"
PLATFORM_ID = "13145854983311"
INTERVAL = 62                       # 实测成功的上报间隔（约 60 秒）
STEP = 60                           # 每次 study 事件推进的播放秒数
RETRY_TIMES = 3                     # 3003 重试次数
RETRY_INTERVAL = 3                  # 3003 重试间隔（秒）
SVC_PROGRESS = ("https://www.ttcdw.cn/p/course/services/member/study/progress?orgId=" + ORG_ID)
SVC_COURSE = "https://www.ttcdw.cn/p/course/services"


class SlotBusy(Exception):
    """服务端 3003：同一时间只支持一门课程学习和计时，当前课程被其他会话占用。"""


def main():
    cfg = load_config()
    utok, opener, _ = sso_u_token(cfg)
    common = {"accept": "application/json, text/javascript, */*; q=0.01",
              "user-agent": UA, "referer": REFERRER,
              "Cookie": "u-token=" + utok, "u-platformId": PLATFORM_ID,
              "X-Requested-With": "XMLHttpRequest"}

    def get_json(url, headers=None):
        req = urllib.request.Request(url, headers=headers or common)
        resp = opener.open(req, timeout=30)
        b = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
        return json.loads(b)

    mem_id = get_json(SVC_COURSE + "/org/mem/orgstudent/info?orgId=" + ORG_ID)["data"]["student"]["memId"]

    def post_quiet(url, form):
        """静默 POST：仅用于进入课程序列，失败不中断。"""
        h = dict(common)
        h.update({"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                  "Origin": TTCDW})
        req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(),
                                     headers=h, method="POST")
        try:
            resp = opener.open(req, timeout=30)
            b = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                b = gzip.decompress(b)
            return b
        except urllib.error.HTTPError:
            return b""

    def enter_course(course_id, item_id):
        """切换学习槽位：复刻进入课程页的初始化序列。

        实测：缺少该序列时，新课程的 studyBegin 返回 resultCode=3003
        （同一时间只支持一门课程学习和计时）。序列为
        entrance -> course/param -> lesson -> restriction/period
        -> addCoursewareMemTime(opType=1, videoId=-1) -> course_hits。
        """
        ts = str(int(time.time() * 1000))
        q_entrance = {"ddtab": "true", "itemId": item_id, "segId": SEGMENT_ID,
                      "projectId": PROJECT_ID, "orgId": ORG_ID, "type": "1",
                      "courseType": "2", "courseId": course_id, "id": course_id,
                      "isContent": "false"}
        get_json(SVC_COURSE + "/course/public/course/entrance/" + course_id +
                 "?" + urllib.parse.urlencode(q_entrance))
        get_json(SVC_COURSE + "/org/member/study/project/course/param?projectId=" +
                 PROJECT_ID + "&courseId=" + course_id + "&_=" + ts + "&orgId=" + ORG_ID)
        q_lesson = {"ddtab": "true", "itemId": item_id, "segId": SEGMENT_ID,
                    "projectId": PROJECT_ID, "orgId": ORG_ID, "type": "1",
                    "courseType": "2", "courseId": course_id, "id": course_id,
                    "isContent": "false", "sourceType": "1"}
        get_json(SVC_COURSE + "/course/public/course/lesson/" + course_id +
                 "?" + urllib.parse.urlencode(q_lesson))
        get_json(SVC_COURSE + "/member/study/restriction/period?projectId=" +
                 PROJECT_ID + "&_=" + ts + "&orgId=" + ORG_ID)
        post_quiet(SVC_COURSE + "/org/mem/coursewareMemTime/addCoursewareMemTime?orgId=" + ORG_ID,
                   {"memberId": mem_id, "courseId": course_id, "videoId": "-1",
                    "opType": "1", "opTime": ts, "sourse": "0"})
        post_quiet(SVC_COURSE + "/course/public/course/course_hits/" + course_id +
                   "?orgId=" + ORG_ID, {"visitType": "1", "schemaType": "1"})

    def report(course_id, item_id, video_id, play_progress, is_finish, event_type):
        body = {"courseId": course_id, "itemId": item_id, "videoId": video_id,
                "playProgress": str(play_progress), "segId": SEGMENT_ID,
                "isFinish": "true" if is_finish else "false", "type": "1", "tjzj": "1",
                "clockInDot": str(play_progress), "sourceId": PROJECT_ID,
                "clockInRule": "0", "timeLimit": "6", "eventType": event_type}
        h = dict(common)
        h.update({"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                  "Origin": TTCDW, "encryptionValue": course_id, "isEncryption": "true"})
        req = urllib.request.Request(SVC_PROGRESS, data=urllib.parse.urlencode(body).encode(),
                                     headers=h, method="POST")
        try:
            resp = opener.open(req, timeout=30)
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            print("    %s progress=%s -> HTTP %s: %s" % (event_type, play_progress, e.code, raw))
            try:
                result_code = json.loads(raw).get("resultCode")
            except ValueError:
                result_code = None
            if result_code == 3003:
                raise SlotBusy(raw)
            raise
        b = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
        print("    %s progress=%s -> %s" % (event_type, play_progress, b.decode(errors="replace")))
        return b.decode(errors="replace")

    def report_retry(course_id, item_id, video_id, play_progress, is_finish, event_type):
        """上报一次；仅对 3003 重试 RETRY_TIMES 次，仍失败则抛出 SlotBusy。"""
        for attempt in range(1, RETRY_TIMES + 1):
            try:
                return report(course_id, item_id, video_id, play_progress, is_finish, event_type)
            except SlotBusy:
                if attempt == RETRY_TIMES:
                    raise
                print("    [重试 %d/%d] %s 被 3003 拒绝，%d 秒后重试" %
                      (attempt, RETRY_TIMES, event_type, RETRY_INTERVAL))
                time.sleep(RETRY_INTERVAL)

    def user_hour():
        url = (SVC + "/member/project/myClassroom/segmentData/" + PROJECT_ID +
               "/segment/" + SEGMENT_ID)
        return get_json(url)["data"]["data"]["userHour"]

    print("\n" + "=" * 60)
    print("  三类课程 · 自动学习")
    print("=" * 60)
    print("  初始 userHour:", user_hour())

    for item_id, title in CATEGORIES:
        mparams = {"pageSize": 100, "pageNum": 1, "itemId": item_id,
                   "segmentId": SEGMENT_ID, "projectId": PROJECT_ID, "types": "-1"}
        member_url = (SVC + "/member/project/memberCourse/optional/course/list?" +
                      urllib.parse.urlencode(mparams))
        courses = get_json(member_url)["data"] or []
        print("\n" + "-" * 60)
        print("  类别:", title, " itemId:", item_id, " 已选课程:", len(courses))
        print("-" * 60)

        for course in courses:
            course_id = course["id"]
            lparams = {"ddtab": "true", "itemId": item_id, "segId": SEGMENT_ID,
                       "projectId": PROJECT_ID, "orgId": ORG_ID, "type": "1",
                       "courseType": "2", "courseId": course_id}
            lesson_url = ("https://www.ttcdw.cn/p/course/services/course/public/course/lesson/" +
                          course_id + "?" + urllib.parse.urlencode(lparams))
            lessons = get_json(lesson_url)["data"] or []
            videos = [v for v in lessons if v.get("videoId")]
            print("  课程 %s %s -> %d 个视频" % (course_id, course["name"][:26], len(videos)))

            try:
                for v in videos:
                    duration = int(v.get("duration") or 0)
                    done = (float(v.get("progress") or 0) >= 1.0 or
                            int(v.get("studyProgress") or 0) >= duration)
                    if done:
                        print("    [跳过] %s %s (progress=%s)" %
                              (v["videoId"], v["name"][:26], v.get("progress")))
                        continue
                    if duration <= 0:
                        continue

                    # 数据依赖审查：已完成判断已在上面最早可用步骤完成，此处仅处理未完成视频
                    cur = int(v.get("studyProgress") or 0)
                    print("    [学习] %s %s 从 %ss / %ss" %
                          (v["videoId"], v["name"][:26], cur, duration))
                    enter_course(course_id, item_id)
                    report_retry(course_id, item_id, v["videoId"], cur, False, "studyBegin")
                    while cur < duration:
                        time.sleep(INTERVAL)
                        cur = min(cur + STEP, duration)
                        finished = cur >= duration
                        report_retry(course_id, item_id, v["videoId"], cur, finished, "study")
                    report_retry(course_id, item_id, v["videoId"], duration, True, "studyEnd")
            except SlotBusy:
                print("    [提示] 课程 %s %s 连续 %d 次被拒(resultCode=3003)，"
                      "判定有其他会话正在学习该账号，已跳过。若你正在浏览器学习，请关闭后再重跑。"
                      % (course_id, course["name"][:26], RETRY_TIMES))
                continue

    print("\n  结束 userHour:", user_hour())
    print("=" * 60)


if __name__ == "__main__":
    main()
