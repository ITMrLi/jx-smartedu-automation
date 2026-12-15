# -*- coding: utf-8 -*-
"""SM4 解密 — 与 login.py 的加密实现配对

订单表存的是 SM4 密文（与 login.encrypt_password 同算法），
执行订单时需要先解密出明文，再由 SSO 登录流程加密一次。
复用 login 的 S_BOX / CK / 轮函数，不修改原文件。
"""
import base64

from login import CK, S_BOX, _expand_key, _rol, _t0


def _block_decrypt(block: bytes, rk) -> bytes:
    """SM4 单块解密：轮密钥逆序，输出字逆序（与加密对称）。"""
    x = [int.from_bytes(block[i * 4:i * 4 + 4], "big") for i in range(4)]
    for i in range(32):
        x.append(x[i] ^ _t0(x[i + 1] ^ x[i + 2] ^ x[i + 3] ^ rk[31 - i]))
    return b"".join(x[35 - i].to_bytes(4, "big") for i in range(4))


def sm4_cbc_decrypt(cipher: bytes, key: bytes, iv: bytes) -> bytes:
    rk = _expand_key(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(cipher), 16):
        block = cipher[i:i + 16]
        dec = _block_decrypt(block, rk)
        out.extend(bytes(a ^ b for a, b in zip(dec, prev)))
        prev = block
    if out:
        pad = out[-1]
        if 1 <= pad <= 16:
            out = out[:-pad]
    return bytes(out)


def decrypt_password(cipher_b64: str, key_text: str, iv_text: str) -> str:
    raw = base64.b64decode(cipher_b64)
    plain = sm4_cbc_decrypt(raw, key_text.encode("utf-8"), iv_text.encode("utf-8"))
    return plain.decode("utf-8")


def safe_decrypt(cipher_b64: str) -> str:
    """解密失败则原样返回（兼容明文密码）。"""
    try:
        from login import load_config
        cfg = load_config()
        return decrypt_password(cipher_b64, cfg["sm4_key"], cfg["sm4_iv"])
    except Exception:
        return cipher_b64
