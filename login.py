# -*- coding: utf-8 -*-
"""江西智慧教育平台登录：纯标准库，零第三方依赖。

流程：SM4 加密密码 -> getTianaiCaptcha 取 id -> doLogin -> 原样打印响应。
"""
import base64
import json
import ssl
import urllib.request
import urllib.error
import urllib.parse

# ---------------- SM4-CBC 纯 Python 实现 ----------------
S_BOX = [
    0xd6,0x90,0xe9,0xfe,0xcc,0xe1,0x3d,0xb7,0x16,0xb6,0x14,0xc2,0x28,0xfb,0x2c,0x05,
    0x2b,0x67,0x9a,0x76,0x2a,0xbe,0x04,0xc3,0xaa,0x44,0x13,0x26,0x49,0x86,0x06,0x99,
    0x9c,0x42,0x50,0xf4,0x91,0xef,0x98,0x7a,0x33,0x54,0x0b,0x43,0xed,0xcf,0xac,0x62,
    0xe4,0xb3,0x1c,0xa9,0xc9,0x08,0xe8,0x95,0x80,0xdf,0x94,0xfa,0x75,0x8f,0x3f,0xa6,
    0x47,0x07,0xa7,0xfc,0xf3,0x73,0x17,0xba,0x83,0x59,0x3c,0x19,0xe6,0x85,0x4f,0xa8,
    0x68,0x6b,0x81,0xb2,0x71,0x64,0xda,0x8b,0xf8,0xeb,0x0f,0x4b,0x70,0x56,0x9d,0x35,
    0x1e,0x24,0x0e,0x5e,0x63,0x58,0xd1,0xa2,0x25,0x22,0x7c,0x3b,0x01,0x21,0x78,0x87,
    0xd4,0x00,0x46,0x57,0x9f,0xd3,0x27,0x52,0x4c,0x36,0x02,0xe7,0xa0,0xc4,0xc8,0x9e,
    0xea,0xbf,0x8a,0xd2,0x40,0xc7,0x38,0xb5,0xa3,0xf7,0xf2,0xce,0xf9,0x61,0x15,0xa1,
    0xe0,0xae,0x5d,0xa4,0x9b,0x34,0x1a,0x55,0xad,0x93,0x32,0x30,0xf5,0x8c,0xb1,0xe3,
    0x1d,0xf6,0xe2,0x2e,0x82,0x66,0xca,0x60,0xc0,0x29,0x23,0xab,0x0d,0x53,0x4e,0x6f,
    0xd5,0xdb,0x37,0x45,0xde,0xfd,0x8e,0x2f,0x03,0xff,0x6a,0x72,0x6d,0x6c,0x5b,0x51,
    0x8d,0x1b,0xaf,0x92,0xbb,0xdd,0xbc,0x7f,0x11,0xd9,0x5c,0x41,0x1f,0x10,0x5a,0xd8,
    0x0a,0xc1,0x31,0x88,0xa5,0xcd,0x7b,0xbd,0x2d,0x74,0xd0,0x12,0xb8,0xe5,0xb4,0xb0,
    0x89,0x69,0x97,0x4a,0x0c,0x96,0x77,0x7e,0x65,0xb9,0xf1,0x09,0xc5,0x6e,0xc6,0x84,
    0x18,0xf0,0x7d,0xec,0x3a,0xdc,0x4d,0x20,0x79,0xee,0x5f,0x3e,0xd7,0xcb,0x39,0x48,
]
CK = [
    0x00070e15,0x1c232a31,0x383f464d,0x545b6269,0x70777e85,0x8c939aa1,0xa8afb6bd,0xc4cbd2d9,
    0xe0e7eef5,0xfc030a11,0x181f262d,0x343b4249,0x50575e65,0x6c737a81,0x888f969d,0xa4abb2b9,
    0xc0c7ced5,0xdce3eaf1,0xf8ff060d,0x141b2229,0x30373e45,0x4c535a61,0x686f767d,0x848b9299,
    0xa0a7aeb5,0xbcc3cad1,0xd8dfe6ed,0xf4fb0209,0x10171e25,0x2c333a41,0x484f565d,0x646b7279,
]

def _rol(x, n):
    return ((x << n) | (x >> (32 - n))) & 0xffffffff

def _tau(a):
    return (S_BOX[(a >> 24) & 0xff] << 24) | (S_BOX[(a >> 16) & 0xff] << 16) | \
           (S_BOX[(a >> 8) & 0xff] << 8) | S_BOX[a & 0xff]

def _t0(x):
    y = _tau(x)
    return y ^ _rol(y, 2) ^ _rol(y, 10) ^ _rol(y, 18) ^ _rol(y, 24)

def _t1(x):
    y = _tau(x)
    return y ^ _rol(y, 13) ^ _rol(y, 23)

def _expand_key(key):
    mk = [int.from_bytes(key[i*4:i*4+4], 'big') for i in range(4)]
    fk = [0xa3b1bac6, 0x56aa3350, 0x677d9197, 0xb27022dc]
    k = [mk[i] ^ fk[i] for i in range(4)]
    rk = []
    for i in range(32):
        t = k[i+1] ^ k[i+2] ^ k[i+3] ^ CK[i]
        k.append(k[i] ^ _t1(t))
        rk.append(k[i+4])
    return rk

def _block_encrypt(block, rk):
    x = [int.from_bytes(block[i*4:i*4+4], 'big') for i in range(4)]
    for i in range(32):
        x.append(x[i] ^ _t0(x[i+1] ^ x[i+2] ^ x[i+3] ^ rk[i]))
    return b''.join(x[35-i].to_bytes(4, 'big') for i in range(4))

def sm4_cbc_encrypt(plain, key, iv):
    rk = _expand_key(key)
    pad = 16 - (len(plain) % 16)
    data = plain + bytes([pad]) * pad
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        block = bytes(a ^ b for a, b in zip(data[i:i+16], prev))
        prev = _block_encrypt(block, rk)
        out.extend(prev)
    return bytes(out)

def encrypt_password(plain_text, key_text, iv_text):
    raw = sm4_cbc_encrypt(plain_text.encode('utf-8'), key_text.encode('utf-8'), iv_text.encode('utf-8'))
    return base64.b64encode(raw).decode('ascii')

# ---------------- 配置 ----------------
DEFAULTS = {
    "base_url": "https://auth.jx.smartedu.cn:8880",
    "redirect": "https://www.jx.smartedu.cn/home",
    "username": "15079999513",
    "password": "Xieaijuan0924!",
    "device_fingerprint": "024e3ca1-e617-4a77-8996-dd81fbf42612",
    "sm4_key": "jy#*@^$@^&*=6202",
    "sm4_iv": "t441atfefvb6j0cp",
}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 Edg/159.0.0.0"

def load_config():
    return dict(DEFAULTS)

def _omit_image_fields(body, fields=("backgroundImage", "templateImage", "templateImageTag")):
    """仅省略响应中的大图片 base64 字段显示值，并明确标注长度；其余字段保持原文。"""
    try:
        obj = json.loads(body)
        changed = False
        def walk(o):
            nonlocal changed
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in fields and isinstance(v, str) and len(v) > 200:
                        o[k] = "<已省略显示: %s, 共 %d 字符>" % (k, len(v))
                        changed = True
                    else:
                        walk(v)
            elif isinstance(o, list):
                for item in o:
                    walk(item)
        walk(obj)
        if changed:
            return json.dumps(obj, ensure_ascii=False)
    except Exception:
        pass
    return body

def request_json(url, obj, headers, timeout=30, brief=False):
    data = json.dumps(obj, separators=(',', ':')).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    ctx = ssl._create_unverified_context()
    try:
        resp = urllib.request.urlopen(req, timeout=timeout, context=ctx)
    except urllib.error.HTTPError as e:
        resp = e
    body = resp.read().decode('utf-8', errors='replace')
    print("  HTTP 状态码:", resp.status)
    cookies = resp.headers.get_all('Set-Cookie')
    print("  Set-Cookie 原文:", cookies if cookies else "无")
    shown = _omit_image_fields(body) if brief else body
    print("  响应体原文:", shown)
    return resp.status, body

def main():
    cfg = load_config()
    base = cfg["base_url"]
    common_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Origin": base,
        "Referer": base + "/login?auth_type=sso&redirect=" + urllib.parse.quote(cfg["redirect"], safe=''),
        "User-Agent": UA,
        "X-Device-Fingerprint": cfg["device_fingerprint"],
    }

    print("\n" + "=" * 60)
    print("  江西智慧教育平台 · 登录")
    print("=" * 60)

    print("\n[1/3] 获取验证码 id")
    status, body = request_json(base + "/api/oauth/anyTenant/getTianaiCaptcha", {}, common_headers, brief=True)
    captcha_id = json.loads(body)["data"]["id"]
    print("  验证码 id:", captcha_id)

    print("\n[2/3] SM4 加密密码")
    encrypted = encrypt_password(cfg["password"], cfg["sm4_key"], cfg["sm4_iv"])
    print("  密码密文:", encrypted)

    print("\n[3/3] 登录")
    login_headers = dict(common_headers)
    login_headers["X-XSRF-TOKEN"] = ""
    payload = {
        "key": "TIANAI_" + captcha_id,
        "code": captcha_id,
        "username": cfg["username"],
        "password": encrypted,
        "grantType": "PASSWORD",
    }
    request_json(base + "/api/sso/sso/doLogin", payload, login_headers)
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
