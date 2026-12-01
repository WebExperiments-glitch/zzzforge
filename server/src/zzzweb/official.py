"""米游社官方账号接口 + 毕业度诊断。

Cookie 只从请求体传入，**不落盘、不进日志、不写浏览器存储**。所有请求都从这里
直接发往米游社，服务端只在内存里短暂持有。这是本地/自托管功能，公开站点不应
提供「粘贴 cookie」表单。

诊断分两条轴，不混成一个数：

* **养成毕业度**（0-100）：套装 / 主词条 / 副词条有效率 / 等级技能 / 音擎
* **抽取进度**：`影画+专武`，例如 `0+0`、`1+1`

「毕业」基准取自数据集里的 `fairy_recommend`——它就是游戏内官方推荐配装，
含首选 4+2、备选方案和 4/5/6 号位主词条、副词条优先级。这不是数学最优解，
所以页面上会如实标注基准来源。
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any

from zzzforge.constants import ELEMENT_KEY, ELEMENT_ZH, SPECIALTY_KEY, SPECIALTY_ZH
from zzzforge.dataset import Dataset

from .assets import basename

BASE = "https://api-takumi.mihoyo.com"
ROLES_URL = f"{BASE}/binding/api/getUserGameRolesByCookie?game_biz=nap_cn"
BASIC_URL = f"{BASE}/event/nap_cultivate_tool/user/avatar_basic_list"
DETAIL_URL = f"{BASE}/event/nap_cultivate_tool/user/batch_avatar_detail_v2"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


class OfficialError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def _headers(cookie: str) -> dict[str, str]:
    # Keep to the documented header set. Extra x-rpc-app_version / client_type
    # values guessed from other miHoYo endpoints can trip risk control, and the
    # character endpoints in the official calculator do not send them.
    device = uuid.uuid5(uuid.NAMESPACE_DNS, cookie[:16]).hex.upper()
    return {
        "Cookie": cookie,
        "User-Agent": UA,
        "Referer": "https://act.mihoyo.com/",
        "x-rpc-device_fp": uuid.uuid5(uuid.NAMESPACE_DNS, device).hex,
        "x-rpc-device_id": device,
        "x-rpc-platform": "4",
        "x-rpc-lrsag": "",
        "x-rpc-mi_referrer": "https://act.mihoyo.com/",
        "Accept": "application/json, text/plain, */*",
    }


def _request(method: str, url: str, cookie: str, body: dict | None = None) -> dict:
    payload = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=payload, headers=_headers(cookie), method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            doc = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise OfficialError(f"米游社返回 HTTP {exc.code}", 502) from exc
    except Exception as exc:  # noqa: BLE001 - network failure
        raise OfficialError(f"无法连接米游社：{exc}", 502) from exc

    code = doc.get("retcode")
    if code != 0:
        message = doc.get("message") or "未知错误"
        if code == -100:
            raise OfficialError("登录态已失效，请重新获取 Cookie", 401)
        raise OfficialError(f"米游社返回 {code}：{message}", 502)
    return doc.get("data") or {}


def fetch_roles(cookie: str) -> list[dict]:
    data = _request("GET", ROLES_URL, cookie)
    roles = []
    for row in data.get("list") or []:
        if row.get("game_biz") != "nap_cn":
            continue
        roles.append({
            "uid": str(row.get("game_uid") or ""),
            "region": row.get("region"),
            "nickname": row.get("nickname"),
            "level": row.get("level"),
        })
    return roles


def fetch_basic(cookie: str, uid: str, region: str) -> list[dict]:
    url = f"{BASIC_URL}?uid={urllib.parse.quote(uid)}&region={urllib.parse.quote(region)}"
    data = _request("GET", url, cookie)
    return [row for row in (data.get("list") or []) if row.get("unlocked")]


def fetch_detail(cookie: str, uid: str, region: str, avatar_ids: list[int]) -> list[dict]:
    out: list[dict] = []
    for start in range(0, len(avatar_ids), 10):
        batch = avatar_ids[start:start + 10]
        body = {"avatar_list": [
            {"avatar_id": i, "is_teaser": False,
             "teaser_need_weapon": False, "teaser_sp_skill": False}
            for i in batch
        ]}
        url = f"{DETAIL_URL}?uid={urllib.parse.quote(uid)}&region={urllib.parse.quote(region)}"
        out.extend(_request("POST", url, cookie, body).get("list") or [])
    return out


# ------------------------------------------------------------------ parsing --
def _number(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return 0.0


def decode_official_prop(prop_id: Any, raw: Any) -> tuple[str, float] | None:
    """Official data sends ``base`` as a string.

    Ratio stats may arrive either fixed-point (480 == 4.8%) or already decimal
    (0.048). Normalise both to the decimal form used everywhere else.
    """
    from .profile import decode_property

    pid = int(prop_id) if str(prop_id).isdigit() else 0
    value = _number(raw)
    if not pid or not value:
        return None
    decoded = decode_property(pid, int(value) if value > 1 else int(round(value * 10000)))
    if not decoded:
        return None
    name, converted = decoded
    # Enka-style fixed point was divided by 10000 above; a decimal input was
    # multiplied first and then divided, so both land on the same value.
    return name, converted


def _set_key(ds: Dataset, set_id: Any) -> str | None:
    sid = str(set_id)
    for key, rule in ds.disc_sets().items():
        if str(rule.get("id")) == sid:
            return key
    return None


def normalise_disc(ds: Dataset, eq: dict) -> dict | None:
    if not eq:
        return None
    slot = int(eq.get("equipment_type") or 0)
    if not 1 <= slot <= 6:
        return None
    suit = eq.get("equip_suit") or {}
    set_id = str(suit.get("suit_id") or eq.get("suit_id") or "")
    key = _set_key(ds, set_id)
    rule = ds.disc_sets().get(key) or {}
    index_meta = ds.index("equipment").get(set_id) or {}

    main_prop = (eq.get("main_properties") or [{}])[0]
    main = decode_official_prop(main_prop.get("property_id"), main_prop.get("base"))
    subs = []
    for sub in eq.get("properties") or []:
        decoded = decode_official_prop(sub.get("property_id"), sub.get("base"))
        if not decoded:
            continue
        stat, value = decoded
        subs.append({
            "stat": stat,
            "value": value,
            "rolls": int(sub.get("add") or sub.get("property_level") or 1),
            "property_id": int(sub.get("property_id") or 0),
        })

    return {
        "slot": slot,
        "uid": eq.get("id"),
        "set_id": set_id,
        "set_key": key,
        "set_name": rule.get("name") or index_meta.get("zh"),
        "set_icon": basename(index_meta.get("icon")),
        "rarity": str(eq.get("rarity") or "S").upper()[:1],
        "level": int(eq.get("level") or 0),
        "main": ({"stat": main[0], "value": main[1], "property_id": int(main_prop.get("property_id") or 0)}
                 if main else None),
        "subs": subs,
    }


def normalise_agent(ds: Dataset, entry: dict) -> dict:
    av = entry.get("avatar") or {}
    aid = str(av.get("id") or "")
    try:
        char = ds.character(aid)
    except Exception:  # noqa: BLE001
        char = {}
    meta = ds.index("character").get(aid) or {}

    raw_element = next(iter((char.get("element_type") or {}).values()), "")
    raw_specialty = next(iter((char.get("weapon_type") or {}).values()), "")
    element = ELEMENT_KEY.get(raw_element)
    specialty = SPECIALTY_KEY.get(raw_specialty)

    weapon_raw = entry.get("weapon") or {}
    weapon = None
    if weapon_raw.get("id"):
        wid = str(weapon_raw["id"])
        wmeta = ds.index("weapon").get(wid) or {}
        try:
            wname = ds.weapon(wid).get("name") or wmeta.get("zh")
        except Exception:  # noqa: BLE001
            wname = wmeta.get("zh")
        weapon = {
            "id": wid,
            "name": wname,
            "level": int(weapon_raw.get("level") or weapon_raw.get("level_current") or 0),
            "refine": int(weapon_raw.get("star") or weapon_raw.get("upgrade_level") or 1),
            "image": basename(wmeta.get("icon")),
        }

    discs = [d for d in (normalise_disc(ds, e) for e in (entry.get("equip") or [])) if d]
    discs.sort(key=lambda d: d["slot"])
    counts: dict[str, int] = {}
    for d in discs:
        if d["set_key"]:
            counts[d["set_key"]] = counts.get(d["set_key"], 0) + 1

    sig_id = str(av.get("signature_weapon_id") or "")
    sig_name = None
    if sig_id:
        sig_meta = ds.index("weapon").get(sig_id) or {}
        try:
            sig_name = ds.weapon(sig_id).get("name") or sig_meta.get("zh")
        except Exception:  # noqa: BLE001
            sig_name = sig_meta.get("zh")

    skills = [{"type": s.get("skill_type"), "level": s.get("level")}
              for s in (av.get("skills") or [])]

    agent = {
        "id": aid,
        "name": char.get("name") or meta.get("zh"),
        "en": meta.get("en"),
        "rarity": char.get("rarity"),
        "element": element,
        "element_zh": ELEMENT_ZH.get(element) if element else None,
        "specialty": specialty,
        "specialty_zh": SPECIALTY_ZH.get(specialty) if specialty else None,
        "image": basename(char.get("icon") or meta.get("icon")),
        "level": int(av.get("level") or 0),
        "promotion": int(av.get("promotes") or 0),
        "cinema": int(av.get("rank") or 0),
        "core_level": next((s["level"] for s in skills if s["type"] == 5), 0),
        "skills": skills,
        "weapon": weapon,
        "signature_weapon_id": sig_id,
        "signature_weapon_name": sig_name,
        "discs": discs,
        "set_counts": counts,
        "fairy": char.get("fairy_recommend") or {},
    }
    agent["graduation"] = evaluate(ds, agent)
    return agent


# --------------------------------------------------------------- graduation --
ALL_PARTS = ("set", "main", "subs", "level", "weapon")


def evaluate(ds: Dataset, agent: dict, parts: tuple[str, ...] = ALL_PARTS) -> dict:
    """Score against the in-game Fairy recommendation.

    ``parts`` selects which dimensions to grade. The public UID lookup has no
    mindscape or signature-weapon data, so it asks for ``("set", "main", "subs")``
    and reports a build-match score rather than pretending the missing halves are
    zero. The grade is computed from the percentage of the *selected* maximum, so
    a subset reads on the same S/A/B/C/D scale.

    Deliberately transparent: every lost point has a named reason, so a low score
    can be explained as "4 件套不对 / 5 号位主词条错 / 有效副词条只有 31%".
    """
    fairy = agent.get("fairy") or {}
    gaps: dict[str, list[str]] = {key: [] for key in ALL_PARTS}
    out: dict[str, dict] = {}

    set_id_map = {}
    for key, rule in ds.disc_sets().items():
        set_id_map[str(rule.get("id"))] = key

    def set_pair_from_ids(ids: list) -> list[str]:
        keys = [set_id_map.get(str(i)) for i in ids]
        return [k for k in keys if k]

    counts = agent.get("set_counts") or {}
    primary = set_pair_from_ids([fairy.get("slot4"), fairy.get("slot2")])
    alternates = [set_pair_from_ids(a.get("suit_list") or [])
                  for a in (fairy.get("alt_build") or [])]
    alternates = [a for a in alternates if a]

    set_score = 0
    set_detail = "官方推荐基准缺失"
    if primary:
        four = next((k for k, n in counts.items() if n >= 4), None)
        twos = [k for k, n in counts.items() if 2 <= n < 4]
        if four == primary[0] and any(k == primary[1] for k in twos):
            set_score = 25
            set_detail = f"{four} 4 + {primary[1]} 2，与首选一致"
        elif four and any(sorted([four, t]) == sorted(primary) for t in twos):
            set_score = 25
            set_detail = f"{four} 4 + 推荐 2，与首选一致"
        elif four and any(sorted([four, t]) in [sorted(a) for a in alternates] for t in twos):
            set_score = 18
            set_detail = "符合备选方案"
            gaps["set"].append("套装符合备选方案，非首选")
        elif four:
            set_score = 10
            set_detail = f"当前 {four} 4，与推荐不符"
            gaps["set"].append(f"4 件套应为「{ds.disc_sets().get(primary[0], {}).get('name')}」")
        else:
            set_detail = "未凑齐 4 件套"
            gaps["set"].append("未凑齐 4 件套")
    out["set"] = {"score": set_score, "max": 25, "detail": set_detail}

    wanted_main = {}
    for slot in (4, 5, 6):
        part = fairy.get(f"part{slot}") or {}
        if part.get("prop"):
            wanted_main[slot] = int(part["prop"])
    main_hits = 0
    main_checked = 0
    for disc in agent.get("discs") or []:
        slot = disc["slot"]
        if slot not in wanted_main:
            continue
        main_checked += 1
        got = (disc.get("main") or {}).get("property_id")
        if got == wanted_main[slot]:
            main_hits += 1
        else:
            part = fairy.get(f"part{slot}") or {}
            gaps["main"].append(f"{slot} 号位主词条应为「{part.get('name') or '推荐属性'}」")
    main_score = round(25 * main_hits / max(1, main_checked)) if main_checked else 0
    out["main"] = {"score": main_score, "max": 25,
                   "detail": f"4/5/6 号位命中 {main_hits}/{main_checked}"}

    wanted_subs = {int(x) for x in (fairy.get("part_sub_list") or []) if str(x).isdigit()}
    total_rolls = effective = 0
    for disc in agent.get("discs") or []:
        for sub in disc.get("subs") or []:
            total_rolls += sub.get("rolls", 1)
            if sub.get("property_id") in wanted_subs:
                effective += sub.get("rolls", 1)
    ratio = effective / max(1, total_rolls)
    sub_score = round(30 * min(1.0, ratio / 0.8))
    out["subs"] = {"score": sub_score, "max": 30,
                   "detail": f"推荐副词条有效roll {effective}/{total_rolls}（{ratio * 100:.0f}%，80% 记满分）"}
    if ratio < 0.5 and total_rolls:
        gaps["subs"].append(f"有效副词条仅 {ratio * 100:.0f}%，优先洗 4/5/6 号位")

    level_score = 0
    level_score += 4 if agent.get("level", 0) >= 60 else 0
    level_score += 3 if agent.get("core_level", 0) >= 6 else 0
    active = [s["level"] for s in (agent.get("skills") or []) if s.get("type") in (0, 1, 2, 3, 6)]
    if active:
        level_score += round(3 * sum(min(12, lv) for lv in active) / (12 * len(active)))
    if agent.get("level", 0) < 60:
        gaps["level"].append("角色未满 60 级")
    if agent.get("core_level", 0) < 6:
        gaps["level"].append("核心技未满 A-F")
    out["level"] = {"score": level_score, "max": 10, "detail": "等级 / 核心技 / 战斗技能"}

    weapon = agent.get("weapon") or {}
    sig_id = agent.get("signature_weapon_id")
    has_sig = bool(sig_id and str(weapon.get("id")) == str(sig_id))
    weapon_score = 10 if has_sig else (3 if weapon else 0)
    if not has_sig:
        gaps["weapon"].append(f"未装备专武「{agent.get('signature_weapon_name') or '—'}」")
    out["weapon"] = {"score": weapon_score, "max": 10,
                     "detail": "已装备专武" if has_sig else f"当前「{weapon.get('name') or '无'}」"}

    selected = tuple(k for k in parts if k in out)
    total = sum(out[k]["score"] for k in selected)
    maximum = sum(out[k]["max"] for k in selected) or 1
    pct = total / maximum * 100

    if pct >= 90:
        grade = "S"
    elif pct >= 75:
        grade = "A"
    elif pct >= 55:
        grade = "B"
    elif pct >= 35:
        grade = "C"
    else:
        grade = "D"

    cinema = agent.get("cinema", 0)
    return {
        "score": total,
        "max": maximum,
        "percent": round(pct),
        "grade": grade,
        "parts": {k: out[k] for k in selected},
        "gaps": [g for k in selected for g in gaps[k]],
        # 影画+专武，社区通用的 0+0 / 1+1 记法
        "investment": {
            "cinema": cinema,
            "signature": has_sig,
            "notation": f"{cinema}+{1 if has_sig else 0}",
            "weapon_refine": weapon.get("refine", 1),
        },
        "baseline": "游戏内推荐配装（Fairy）",
    }


def full_profile(ds: Dataset, cookie: str, uid: str, region: str) -> dict:
    basic = fetch_basic(cookie, uid, region)
    ids = [int(a["avatar"]["id"]) for a in basic if str(a.get("avatar", {}).get("id", "")).isdigit()]
    details = fetch_detail(cookie, uid, region, ids)
    agents = [normalise_agent(ds, entry) for entry in details] if details else []
    return {
        "uid": uid,
        "region": region,
        "owned": len(basic),
        "agents": agents,
        "counts": {"owned": len(basic), "detailed": len(agents)},
    }
