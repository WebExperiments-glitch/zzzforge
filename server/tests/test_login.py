"""扫码登录协议测试，不打真实网络、不接触任何凭据。"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import zzzweb.login as login  # noqa: E402


class FakeHeaders:
    def __init__(self, cookies: list[str] | None = None):
        self._cookies = cookies or []

    def get_all(self, name: str):
        return self._cookies if name == "Set-Cookie" else None


def test_create_returns_qr_and_remembers_device(monkeypatch):
    seen = {}

    def fake_post(url, body, device):
        seen["url"] = url
        seen["device"] = device
        return ({"retcode": 0, "message": "OK",
                 "data": {"url": "https://user.mihoyo.com/qr?tk=abc", "ticket": "abc"}}, FakeHeaders())

    monkeypatch.setattr(login, "_post", fake_post)
    out = login.create()
    assert out["ticket"] == "abc"
    assert out["url"].startswith("https://user.mihoyo.com/")
    assert out["qr"].startswith("data:image/png;base64,")
    assert login._SESSIONS["abc"].device == seen["device"]
    assert seen["url"].endswith("createQRLogin")


def test_status_states_and_cookie_extraction(monkeypatch):
    login._SESSIONS.clear()
    login.create.__wrapped__ if hasattr(login.create, "__wrapped__") else None
    # Set up a session without another network call
    login._SESSIONS["t1"] = login.QrSession(device="d1", created_at=__import__("time").time())

    states = iter([
        ({"retcode": 0, "data": {"status": "Created"}}, FakeHeaders()),
        ({"retcode": 0, "data": {"status": "Scanned"}}, FakeHeaders()),
        ({"retcode": 0, "data": {"status": "Confirmed", "user_info": {"nickname": "x"}}},
         FakeHeaders([
             "ltoken_v2=TOKEN; Path=/; HttpOnly",
             "account_id_v2=123; Path=/; HttpOnly",
             "cookie_token_v2=CT; Path=/",
             "aliyungf_tc=TRACK; Path=/",
         ])),
    ])
    monkeypatch.setattr(login, "_post", lambda url, body, device: next(states))

    assert login.query("t1")["status"] == "Created"
    assert login.query("t1")["status"] == "Scanned"
    done = login.query("t1")
    assert done["status"] == "Confirmed"
    assert "ltoken_v2=TOKEN" in done["cookie"]
    assert "account_id_v2=123" in done["cookie"]
    assert "cookie_token_v2=CT" in done["cookie"]
    assert "aliyungf_tc" not in done["cookie"]
    assert "t1" not in login._SESSIONS, "a confirmed session must not be reusable"


def test_expired_and_unknown_tickets(monkeypatch):
    login._SESSIONS.clear()
    try:
        login.query("nope")
        raise AssertionError("unknown ticket should raise")
    except login.LoginError as exc:
        assert exc.status == 410

    login._SESSIONS["old"] = login.QrSession(device="d", created_at=0)
    try:
        login.query("old")
        raise AssertionError("expired ticket should raise")
    except login.LoginError as exc:
        assert "过期" in str(exc)


def test_cancelled_code_ends_the_session(monkeypatch):
    login._SESSIONS.clear()
    login._SESSIONS["c"] = login.QrSession(device="d", created_at=__import__("time").time())
    monkeypatch.setattr(login, "_post", lambda url, body, device: (
        {"retcode": -3505, "message": "用户取消"}, FakeHeaders()))
    assert login.query("c")["status"] == "Cancelled"
    assert "c" not in login._SESSIONS
