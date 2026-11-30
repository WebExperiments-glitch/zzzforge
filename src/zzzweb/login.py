"""米游社扫码登录 —— 用户不用再按 F12 抠 Cookie。

协议（实测 2026-11-30，匿名可用、不需要 DS）：

1. ``createQRLogin`` → ``{url, ticket}``，服务端记住本次的 device id
2. 前端把 url 画成二维码；用户用米游社 App 扫
3. 前端轮询 ``queryQRLoginStatus``；状态从 Created → Scanned → Confirmed
4. Confirmed 的响应头里带 ``Set-Cookie``，拼成 Cookie 字符串给官方角色接口用

Cookie 只在内存里短暂持有，不落盘、不进日志。二维码会话 5 分钟过期。
"""

from __future__ import annotations

import base64
import io
import json
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass

CREATE_URL = "https://passport-api.miyoushe.com/account/ma-cn-passport/web/createQRLogin"
QUERY_URL = "https://passport-api.miyoushe.com/account/ma-cn-passport/web/queryQRLoginStatus"
APP_ID = "bll8iq97cem8"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
TTL = 300


class LoginError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


@dataclass
class QrSession:
    device: str
    created_at: float


_SESSIONS: dict[str, QrSession] = {}


def _headers(device: str) -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "User-Agent": UA,
        "Referer": "https://www.miyoushe.com/",
        "Origin": "https://www.miyoushe.com",
        "x-rpc-app_id": APP_ID,
        "x-rpc-device_id": device,
        "x-rpc-client_type": "4",
    }


def _post(url: str, body: dict, device: str):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers=_headers(device), method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8")), resp.headers
    except urllib.error.HTTPError as exc:  # pragma: no cover - network
        raise LoginError(f"米游社返回 HTTP {exc.code}", 502) from exc
    except Exception as exc:  # noqa: BLE001 - network
        raise LoginError(f"无法连接米游社：{exc}", 502) from exc


def _qr_png(url: str) -> str:
    import qrcode

    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=5, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#15151B", back_color="#FFFFFF")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def create() -> dict:
    device = uuid.uuid4().hex.upper()
    doc, _ = _post(CREATE_URL, {}, device)
    if doc.get("retcode") != 0:
        raise LoginError(doc.get("message") or "生成二维码失败")
    data = doc.get("data") or {}
    ticket, url = data.get("ticket"), data.get("url")
    if not ticket or not url:
        raise LoginError("二维码响应缺少 ticket 或 url")

    # Drop expired sessions opportunistically
    now = time.time()
    for key, session in list(_SESSIONS.items()):
        if now - session.created_at > TTL:
            _SESSIONS.pop(key, None)
    _SESSIONS[ticket] = QrSession(device=device, created_at=now)

    return {"ticket": ticket, "url": url, "qr": _qr_png(url), "expires_in": TTL}


def _cookie_from_headers(headers) -> str:
    pairs: list[str] = []
    for raw in headers.get_all("Set-Cookie") or []:
        first = raw.split(";", 1)[0].strip()
        if not first or "=" not in first:
            continue
        key = first.split("=", 1)[0]
        # Tracking cookie, useless for the game APIs
        if key.startswith("aliyungf_") or key in ("acw_tc",):
            continue
        pairs.append(first)
    # de-dupe, keep order
    seen: set[str] = set()
    return "; ".join(p for p in pairs if not (p.split("=", 1)[0] in seen or seen.add(p.split("=", 1)[0])))


def query(ticket: str) -> dict:
    session = _SESSIONS.get(ticket)
    if not session:
        raise LoginError("二维码已失效，请重新生成", 410)
    if time.time() - session.created_at > TTL:
        _SESSIONS.pop(ticket, None)
        raise LoginError("二维码已过期，请重新生成", 410)

    doc, headers = _post(QUERY_URL, {"ticket": ticket}, session.device)
    code = doc.get("retcode")
    if code in (-3501, -106):
        _SESSIONS.pop(ticket, None)
        return {"status": "Expired"}
    if code == -3505:
        _SESSIONS.pop(ticket, None)
        return {"status": "Cancelled"}
    if code != 0:
        raise LoginError(doc.get("message") or f"查询失败（{code}）")

    data = doc.get("data") or {}
    status = data.get("status") or "Unknown"
    result: dict = {"status": status}
    if status == "Confirmed":
        cookie = _cookie_from_headers(headers)
        if not cookie:
            raise LoginError("已确认登录，但响应中没有拿到 Cookie（米游社可能改版）")
        result["cookie"] = cookie
        result["user_info"] = data.get("user_info")
        _SESSIONS.pop(ticket, None)
    return result
