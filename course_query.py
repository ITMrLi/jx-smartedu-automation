# -*- coding: utf-8 -*-
"""我的课堂 · 课程查询

运行时自动完成 SSO 链：auth 登录 -> getRedirectUri -> oauth code -> casLogin
-> thirdLoginHandler -> 自动接住 u-token -> 查询课程。
所有会话凭证（token / u-token / 验证码 id）均在运行时获取，不写入任何文件。
静态参数与业务固定标识均作为脚本常量。
"""
import gzip
import http.cookiejar
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request

from login import UA, encrypt_password, load_config

AUTH = "https://auth.jx.smartedu.cn:8880"
TTCDW = "https://www.ttcdw.cn"
CLIENT = "26322003084693580667"
REDIRECT = "https://www.ttcdw.com.cn/p/passport/api/v2/third/oauth/jx/web"
SCOPE = "mobile,idcard,openid,userid,userinfo"

# 业务固定标识（非会话凭证）
PROJECT_ID = "1135037506901745664"
SEGMENT_ID = "1188277400648990720"
ITEM_ID = "1188277400783208448"
REFERER = ("https://www.ttcdw.cn/p/uc/myClassroom/1135037506901745664/"
           "center/1135037696369778688?orgId=1048741401845014528")
API_BASE = "https://www.ttcdw.cn/p/uc/services/member/project/memberCourse/optional/"

CTX = ssl._create_unverified_context()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    cfg = load_config()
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
        op = opener if follow else no_redir
        try:
            resp = op.open(req, timeout=30)
        except urllib.error.HTTPError as e:
            resp = e
        body = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            try:
                body = gzip.decompress(body)
            except Exception:
                pass
        return resp, body

    print("\n" + "=" * 60)
    print("  我的课堂 · 课程查询")
    print("=" * 60)

    # [1] auth 登录
    print("\n[1/5] auth 登录")
    h = {"Content-Type": "application/json", "Accept": "application/json, text/plain, */*",
         "Origin": AUTH, "Referer": AUTH + "/login",
         "X-Device-Fingerprint": cfg["device_fingerprint"]}
    _, b = do(AUTH + "/api/oauth/anyTenant/getTianaiCaptcha", data=b"{}", headers=h)
    cid = json.loads(b)["data"]["id"]
    encrypted = encrypt_password(cfg["password"], cfg["sm4_key"], cfg["sm4_iv"])
    payload = {"key": "TIANAI_" + cid, "code": cid, "username": cfg["username"],
               "password": encrypted, "grantType": "PASSWORD"}
    _, b = do(AUTH + "/api/sso/sso/doLogin",
              data=json.dumps(payload, separators=(",", ":")).encode(), headers=h)
    print("  响应体原文:", b.decode(errors="replace"))

    # [2] 换取 OAuth code
    print("\n[2/5] 换取 OAuth code")
    boundary = "----WBBoundarySSO"
    def field(name, value):
        return ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                % (boundary, name, value)).encode()
    body = (field("response_type", "code") + field("client_id", CLIENT)
            + field("redirect_uri", urllib.parse.quote(REDIRECT, safe=""))
            + field("scope", SCOPE) + ("--%s--\r\n" % boundary).encode())
    h2 = {"Content-Type": "multipart/form-data; boundary=" + boundary, "Accept": "*/*",
          "Origin": AUTH, "Referer": AUTH + "/login",
          "X-Device-Fingerprint": cfg["device_fingerprint"], "X-XSRF-TOKEN": ""}
    _, b = do(AUTH + "/api/oauth/oauth2/getRedirectUri", data=body, headers=h2)
    print("  响应体原文:", b.decode(errors="replace"))
    redirect_uri = json.loads(b)["redirect_uri"]

    # [3] 跟随跳转取 account
    print("\n[3/5] 跟随跳转取 account")
    req = urllib.request.Request(redirect_uri, headers={"User-Agent": UA})
    try:
        resp = no_redir.open(req, timeout=30)
    except urllib.error.HTTPError as e:
        resp = e
    loc = resp.headers.get("Location")
    account = urllib.parse.parse_qs(urllib.parse.urlparse(loc).query).get("account", [None])[0]
    print("  Location 原文:", loc)
    print("  account:", account)

    # [4] 换取 u-token（由 cookiejar 自动接住 Set-Cookie）
    print("\n[4/5] 换取 u-token")
    post = urllib.parse.urlencode({"redirectType": "gateway", "account": account,
                                   "url": "/api/v2/third/cas/login"}).encode()
    h4 = {"Content-Type": "application/x-www-form-urlencoded",
          "Accept": "application/json, text/plain, */*", "Origin": TTCDW,
          "Referer": loc, "User-Agent": UA}
    resp, b = do(TTCDW + "/p/uc/userLogin/thirdLoginHandler", data=post, headers=h4)
    print("  HTTP 状态码:", resp.status)
    print("  响应体原文:", b.decode(errors="replace")[:300])
    utoks = [c.value for c in cj if c.name == "u-token"]
    if not utoks:
        print("  未获取到 u-token，终止。")
        return
    print("  u-token: 运行时已获取，长度", len(utoks[0]), "（不落盘）")

    # [5] 查询课程
    print("\n[5/5] 查询课程")
    utok = utoks[0]
    uh = {"accept": "*/*", "user-agent": UA, "referer": REFERER,
          "Cookie": "u-token=" + utok}
    params_cat = {"projectId": PROJECT_ID, "itemId": ITEM_ID, "segmentId": SEGMENT_ID}
    url_cat = API_BASE + "category/list?" + urllib.parse.urlencode(params_cat)
    rc, bc = do(url_cat, headers=uh)
    print("  category/list  HTTP", rc.status)
    print("  响应体原文:", bc.decode(errors="replace"))
    params_course = {"pageSize": "10", "pageNum": "1", "itemId": ITEM_ID,
                     "segmentId": SEGMENT_ID, "projectId": PROJECT_ID, "types": "-1"}
    url_course = API_BASE + "course/list?" + urllib.parse.urlencode(params_course)
    rr, br = do(url_course, headers=uh)
    print("  course/list  HTTP", rr.status)
    print("  响应体原文:", br.decode(errors="replace"))

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
