# -*- coding: utf-8 -*-
"""三类课程 · 自动选课

运行时自动完成 SSO 获取 u-token（不落盘），对每个类别随机挑选课程使
已选学时落入 [目标, 目标+1)，然后调用 course/add 直接提交；已达标的类别跳过。
目标学时由 segmentData 的 assessNumTimes/convertNum×convertHour 动态计算。
学时口径：duration(秒) / 2700（45 分钟 = 1 学时）。
"""
import gzip
import http.cookiejar
import json
import random
import ssl
import urllib.error
import urllib.parse
import urllib.request

from login import UA, encrypt_password, load_config

AUTH = "https://auth.jx.smartedu.cn:8880"
CLIENT = "26322003084693580667"
REDIRECT = "https://www.ttcdw.com.cn/p/passport/api/v2/third/oauth/jx/web"
SCOPE = "mobile,idcard,openid,userid,userinfo"
TTCDW = "https://www.ttcdw.cn"
CTX = ssl._create_unverified_context()

PROJECT_ID = "1135037506901745664"
SEGMENT_ID = "1188277400648990720"
SEC_PER_HOUR = 45 * 60                    # 2700 秒 = 1 学时

# 三个类别（itemId 与标题来自 segmentData 的 itemList）
CATEGORIES = [
    ("1188277400716099584", "人工智能课"),
    ("1188277400783208448", "其他通识课"),
    ("1188277400846123008", "专业课"),
]

REFERRER = ("https://www.ttcdw.cn/p/uc/myClassroom/" + PROJECT_ID +
            "/center/1135037696369778688?orgId=1048741401845014528")
SVC = TTCDW + "/p/uc/services"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def sso_u_token(cfg):
    """运行时走完整 SSO 链，返回 u-token；不写入任何文件。"""
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(cj), urllib.request.HTTPSHandler(context=CTX))
    no_redir = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(cj), urllib.request.HTTPSHandler(context=CTX), NoRedirect())

    def do(url, data=None, headers=None, follow=True):
        h = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
             "Accept-Encoding": "gzip, deflate"}
        if headers:
            h.update(headers)
        req = urllib.request.Request(url, data=data, headers=h)
        try:
            resp = (opener if follow else no_redir).open(req, timeout=30)
        except urllib.error.HTTPError as e:
            resp = e
        body = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            try:
                body = gzip.decompress(body)
            except Exception:
                pass
        return resp, body

    h = {"Content-Type": "application/json", "Accept": "application/json, text/plain, */*",
         "Origin": AUTH, "Referer": AUTH + "/login",
         "X-Device-Fingerprint": cfg["device_fingerprint"]}
    _, b = do(AUTH + "/api/oauth/anyTenant/getTianaiCaptcha", data=b"{}", headers=h)
    cid = json.loads(b)["data"]["id"]
    enc = encrypt_password(cfg["password"], cfg["sm4_key"], cfg["sm4_iv"])
    payload = {"key": "TIANAI_" + cid, "code": cid, "username": cfg["username"],
               "password": enc, "grantType": "PASSWORD"}
    _, b = do(AUTH + "/api/sso/sso/doLogin",
              data=json.dumps(payload, separators=(",", ":")).encode(), headers=h)
    login_resp = json.loads(b)
    if login_resp.get("code") != 200:
        raise RuntimeError("登录失败: %s" % login_resp.get("msg", b.decode(errors="replace")))

    boundary = "----WBBoundarySSO"
    def field(n, v):
        return ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                % (boundary, n, v)).encode()
    body = (field("response_type", "code") + field("client_id", CLIENT)
            + field("redirect_uri", urllib.parse.quote(REDIRECT, safe=""))
            + field("scope", SCOPE) + ("--%s--\r\n" % boundary).encode())
    h2 = {"Content-Type": "multipart/form-data; boundary=" + boundary, "Accept": "*/*",
          "Origin": AUTH, "Referer": AUTH + "/login",
          "X-Device-Fingerprint": cfg["device_fingerprint"], "X-XSRF-TOKEN": ""}
    _, b = do(AUTH + "/api/oauth/oauth2/getRedirectUri", data=body, headers=h2)
    redirect_resp = json.loads(b)
    redirect_uri = redirect_resp.get("redirect_uri")
    if not redirect_uri:
        raise RuntimeError("获取授权跳转失败: %s" % b.decode(errors="replace"))

    req = urllib.request.Request(redirect_uri, headers={"User-Agent": UA})
    try:
        resp = no_redir.open(req, timeout=30)
    except urllib.error.HTTPError as e:
        resp = e
    loc = resp.headers.get("Location")
    acct = urllib.parse.parse_qs(urllib.parse.urlparse(loc).query).get("account", [None])[0]
    post = urllib.parse.urlencode({"redirectType": "gateway", "account": acct,
                                   "url": "/api/v2/third/cas/login"}).encode()
    h4 = {"Content-Type": "application/x-www-form-urlencoded",
          "Accept": "application/json, text/plain, */*", "Origin": TTCDW,
          "Referer": loc, "User-Agent": UA}
    do(TTCDW + "/p/uc/userLogin/thirdLoginHandler", data=post, headers=h4)
    return [c.value for c in cj if c.name == "u-token"][0], opener, do


def process_category(item_id, title, seg_items, get_json, opener, utok):
    """处理单个类别：已达标则跳过，否则随机补足并提交。"""
    print("\n" + "-" * 60)
    print("  类别:", title, " itemId:", item_id)
    print("-" * 60)

    # [1] 目标学时（动态计算，不用 fixedHour）
    item = next((it for it in seg_items if it["id"] == item_id), None)
    if item is None:
        print("  未找到 item，跳过。")
        return
    convert_num = float(item["convertNum"])
    convert_hour = float(item["convertHour"])
    target_hours = float(item["assessNumTimes"]) / convert_num * convert_hour
    min_hours = target_hours
    max_hours = target_hours + 1
    print("  考核要求: %.2f 学时" % target_hours)

    # 权威口径：member 已选课程接口
    member_url = SVC + "/member/project/memberCourse/optional/course/list"
    mparams = {"pageSize": 100, "pageNum": 1, "itemId": item_id,
               "segmentId": SEGMENT_ID, "projectId": PROJECT_ID, "types": "-1"}
    selected = get_json(member_url + "?" + urllib.parse.urlencode(mparams))["data"] or []
    selected_ids = {c["id"] for c in selected}
    chosen_sec = sum(int(c.get("duration", 0)) for c in selected)
    print("  当前已选: %d 门, %.2f 学时" % (len(selected_ids), chosen_sec / SEC_PER_HOUR))

    # 提前退出：已达标直接返回（数据依赖审查）
    if chosen_sec >= min_hours * SEC_PER_HOUR:
        print("  已达目标区间（%.2f 学时），无需选课。" % (chosen_sec / SEC_PER_HOUR))
        return

    # [2] 拉取可选课程
    course_url = SVC + "/org/mem/optional/course/list"
    courses = []
    page = 1
    while True:
        params = {"pageSize": 100, "pageNum": page, "itemId": item_id,
                  "segmentId": SEGMENT_ID, "projectId": PROJECT_ID}
        d = get_json(course_url + "?" + urllib.parse.urlencode(params))
        data = d.get("data") or []
        courses.extend(data)
        total = int(d["page"]["totalCount"])
        if len(courses) >= total or not data:
            break
        page += 1
    candidates = [c for c in courses if c["id"] not in selected_ids
                  and int(c.get("duration", 0)) > 0]
    print("  课程总数: %d, 未选候选: %d" % (len(courses), len(candidates)))

    # [3] 随机挑选使总学时落入 [min, max)
    need_sec = min_hours * SEC_PER_HOUR - chosen_sec
    cap_sec = max_hours * SEC_PER_HOUR - chosen_sec
    pool = list(candidates)
    random.shuffle(pool)
    picked = []
    acc = 0
    for c in pool:
        dur = int(c["duration"])
        if acc + dur <= cap_sec:
            picked.append(c)
            acc += dur
        if acc >= need_sec:
            break
    if not (need_sec <= acc < cap_sec):
        print("  未能凑出目标区间: 本次累计 %.2f 学时, 需 [%.2f, %.2f)"
              % (acc / SEC_PER_HOUR, need_sec / SEC_PER_HOUR, cap_sec / SEC_PER_HOUR))
        print("  未提交。")
        return
    print("  已选 %d 门, 本次累计 %.2f 学时, 合计 %.2f 学时"
          % (len(picked), acc / SEC_PER_HOUR, (chosen_sec + acc) / SEC_PER_HOUR))
    for c in picked:
        print("   - %s  %s  %s" % (c["id"], c["durationTxt"], c["name"][:40]))

    # [4] 提交选课
    course_ids = ",".join(c["id"] for c in picked)
    form = urllib.parse.urlencode({"projectId": PROJECT_ID, "courseIds": course_ids,
                                   "segmentId": SEGMENT_ID, "itemId": item_id}).encode()
    h = {"accept": "application/json, text/plain, */*",
         "content-type": "application/x-www-form-urlencoded",
         "origin": TTCDW, "referer": REFERRER, "user-agent": UA,
         "Cookie": "u-token=" + utok}
    req = urllib.request.Request(SVC + "/org/mem/optional/course/add",
                                 data=form, headers=h, method="POST")
    resp = opener.open(req, timeout=30)
    body = resp.read()
    if resp.headers.get("Content-Encoding") == "gzip":
        body = gzip.decompress(body)
    print("  提交响应原文:", body.decode(errors="replace"))

    after = get_json(member_url + "?" + urllib.parse.urlencode(mparams))["data"] or []
    after_sec = sum(int(c.get("duration", 0)) for c in after)
    print("  提交后已选: %d 门, %.2f 学时" % (len(after), after_sec / SEC_PER_HOUR))


def main():
    cfg = load_config()
    utok, opener, do = sso_u_token(cfg)
    headers = {"accept": "*/*", "user-agent": UA, "referer": REFERRER,
               "Cookie": "u-token=" + utok}

    def get_json(url):
        req = urllib.request.Request(url, headers=headers)
        resp = opener.open(req, timeout=30)
        b = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
        return json.loads(b)

    print("\n" + "=" * 60)
    print("  三类课程 · 自动选课")
    print("=" * 60)

    seg_url = (SVC + "/member/project/myClassroom/segmentData/" + PROJECT_ID +
               "/segment/" + SEGMENT_ID)
    seg_items = get_json(seg_url)["data"]["data"]["itemList"]

    for item_id, title in CATEGORIES:
        process_category(item_id, title, seg_items, get_json, opener, utok)

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
