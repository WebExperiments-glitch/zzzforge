"""FastAPI application exposing the calculator, optimiser, dataset and assets."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from zzzforge import __version__
from zzzforge.constants import ELEMENT_KEY, ELEMENT_ZH, SPECIALTY_KEY, SPECIALTY_ZH
from zzzforge.dataset import Dataset, DatasetError
from zzzforge.armorer import EMBERMARK_RATES, EmberLedger, rotation_summary
from zzzforge.errors import ValidationError
from zzzforge.panel import character_panel
from . import gacha_analysis
from .assets import AssetCache, basename, character_image
from .profile import fetch as profile_fetch, load_disc_store, normalise as profile_normalise
from .official import OfficialError, fetch_roles as official_roles, full_profile as official_full
from .login import LoginError, create as qr_create, query as qr_query
from .build import (
    GROUP_ZH, build_panel, character_summary, compute, panel_json, resolve_enums,
    skill_table, weapon_summary,
)
from .discstats import tables as disc_tables
from .enemies import EnemyCatalog, presets as enemy_presets
from .optimizer import OptimizeSpec, optimize
from .schemas import ArmorerIn, CalcIn, GachaProxyIn, OptimizeIn
from .text import parse_rich, plain

PACKAGE_DIR = Path(__file__).resolve().parent          # <project>/server/src/zzzweb
PROJECT_DIR = PACKAGE_DIR.parents[2]                     # <project>
ENGINE_DIR = PROJECT_DIR / "zzzforge"                    # engine package checkout
DEFAULT_WEB_DIST = PROJECT_DIR / "web" / "dist"

ELEMENT_COLORS = {
    "electric": "#8B7CFF", "fire": "#FF6B4A", "ice": "#5CC8FF", "physical": "#C9CDD6",
    "ether": "#C48FFF", "wind": "#5EE6A8", "frost": "#8FE3FF", "lumiflux": "#FFD166",
}
SPECIALTY_COLORS = {
    "attack": "#FF6B6B", "stun": "#FFB524", "anomaly": "#B26BFF", "support": "#4CC9F0",
    "defense": "#5EE6A8", "armorer": "#F2C14E",
}
CONDITION_LABELS = {
    "skillUse": "施放招式时", "skillHit": "招式命中时", "skillCrit": "招式暴击时",
    "enemyState": "敌人处于对应状态", "teamEnemyState": "队友使敌人进入该状态",
    "selfTriggerAnomaly": "自身触发属性异常", "enterField": "入场时", "stance": "前台 / 后台",
    "teamSkillUse": "队友施放招式", "takeDamage": "受到伤害时", "teamEnterField": "队友入场",
    "notSelf": "非自身触发", "stacksAtLeast": "层数达标", "inEtherVeil": "处于以太帷幕",
    "enemyEnterStun": "敌人进入失衡", "selfPanel": "自身面板阈值（自动）",
    "selfElement": "属性限定（自动）", "specialty": "职业限定（自动）", "always": "常驻",
}
AUTO_CONDITIONS = {"always", "specialty", "selfElement", "selfPanel", "selfPanelTier"}

PROP_TO_STAT = {
    "暴击率": "crit_", "暴击伤害": "crit_dmg_", "攻击力": "atk_", "生命值": "hp_",
    "防御力": "def_", "冲击力": "impact_", "异常掌控": "anomMas_", "异常精通": "anomProf",
    "能量自动回复": "enerRegen_", "穿透率": "pen_",
    "电属性伤害加成": "electric_dmg_", "火属性伤害加成": "fire_dmg_",
    "冰属性伤害加成": "ice_dmg_", "物理伤害加成": "physical_dmg_",
    "以太伤害加成": "ether_dmg_", "风属性伤害加成": "wind_dmg_",
    "烈霜伤害加成": "frost_dmg_", "流明伤害加成": "lumiflux_dmg_",
}


# ------------------------------------------------------------------ context --
class Context:
    def __init__(self, data_dir: Path, web_dist: Path | None):
        self.data_dir = Path(data_dir)
        self.dataset = Dataset(data_dir)
        self.enemies = EnemyCatalog(data_dir)
        self.assets = AssetCache(data_dir.parent / "asset-cache")
        self._disc_store: dict | None = None
        self.web_dist = web_dist if web_dist and Path(web_dist).is_dir() else None
        self.started = time.time()
        self.data_version = self._read_version(data_dir)
        self._character_list: list[dict] | None = None
        self._weapon_list: list[dict] | None = None
        self._prop_names: dict[str, str] = {}

    @staticmethod
    def _read_version(data_dir: Path) -> str:
        # A VERSION marker written by the fetch tool is authoritative: it names the
        # build the files actually came from. The shared manifest can lag behind
        # (it still reported 3.3 while the directory held a 3.4 fetch).
        marker = data_dir / "VERSION"
        try:
            if marker.is_file():
                text = marker.read_text(encoding="utf-8").strip()
                if text:
                    return text
        except Exception:  # noqa: BLE001
            pass
        manifest = data_dir.parent / "nanoka-manifest.json"
        try:
            doc = json.loads(manifest.read_text(encoding="utf-8"))
            zzz = doc.get("zzz") or {}
            return str(zzz.get("live") or zzz.get("latest") or "unknown")
        except Exception:  # noqa: BLE001
            return "unknown"

    def disc_store(self) -> dict:
        """Enka's piece-id -> suit-id table, loaded once."""
        if self._disc_store is None:
            self._disc_store = load_disc_store(self.data_dir)
        return self._disc_store

    # -- lists -----------------------------------------------------------
    def characters(self) -> list[dict]:
        if self._character_list is None:
            ds = self.dataset
            index = ds.index("character")
            rows: list[dict] = []
            for cid, meta in index.items():
                try:
                    char = ds.detail("character", cid)
                except DatasetError:
                    continue
                summary = character_summary(ds, char, meta)
                summary["image"] = character_image(summary.get("icon") or meta.get("icon") or "")
                summary["camp"] = char.get("camp")
                rows.append(summary)
            rows.sort(key=lambda r: (-(r.get("rarity") or 0), r["id"]))
            self._character_list = rows
        return self._character_list

    def weapons(self) -> list[dict]:
        if self._weapon_list is None:
            ds = self.dataset
            index = ds.index("weapon")
            rows: list[dict] = []
            for wid, meta in index.items():
                try:
                    weapon = ds.detail("weapon", wid)
                except DatasetError:
                    continue
                summary = weapon_summary(weapon, meta)
                summary["image"] = basename(summary.get("icon") or "")
                summary["specialty_zh"] = next(iter((weapon.get("weapon_type") or {}).values()), None)
                summary["specialty"] = SPECIALTY_KEY.get(summary["specialty_zh"] or "")
                rows.append(summary)
            rows.sort(key=lambda r: (-(r.get("rarity") or 0), r["id"]))
            self._weapon_list = rows
        return self._weapon_list

    def prop_name(self, prop: str, fallback: str | None = None) -> str | None:
        if prop in self._prop_names:
            return self._prop_names[prop]
        return fallback


def find_dataset_root(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env = os.environ.get("ZZZFORGE_DATA")
    if env:
        candidates.append(Path(env).expanduser())
    for base in (Path.cwd(), PROJECT_DIR, ENGINE_DIR, PACKAGE_DIR):
        cur = base
        for _ in range(6):
            candidates.append(cur / "data" / "nanoka")
            candidates.append(cur / "nanoka")
            if cur == cur.parent:
                break
            cur = cur.parent
    candidates.append(Path.home() / ".zzzforge" / "dataset")
    seen: set[Path] = set()
    for c in candidates:
        if c in seen:
            continue
        seen.add(c)
        if (c / "character.json").is_file() and (c / "detail").is_dir():
            return c.resolve()
    tried = "\n".join(f"  - {c}" for c in candidates)
    raise DatasetError(
        "no dataset found. Tried:\n" + tried +
        "\n\nFetch one with:  python tools/fetch_dataset.py --out <dir>"
    )


def create_app(data_dir: str | None = None, web_dist: str | None = None) -> FastAPI:
    root = find_dataset_root(data_dir)
    ctx = Context(root, Path(web_dist) if web_dist else Path(os.environ.get("ZZZFORGE_WEB_DIST", DEFAULT_WEB_DIST)))

    app = FastAPI(title="ZZZ Forge API", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")


    @app.exception_handler(ValidationError)
    async def _validation_error_handler(_request, exc: ValidationError):
        """Bad input is the caller's problem, not a server fault: 422, not 500."""
        return JSONResponse(
            status_code=422,
            content={"detail": str(exc), "field": exc.field, "hint": exc.hint},
        )
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
    )
    app.state.ctx = ctx

    # ---------------------------------------------------------------- meta --
    @app.get("/api/health")
    def health() -> dict:
        ds = ctx.dataset
        return {
            "ok": True, "version": __version__, "data_version": ctx.data_version,
            "data_dir": str(root),
            "counts": _counts(ds),
            "uptime": round(time.time() - ctx.started, 1),
        }

    @app.get("/api/meta")
    def meta() -> dict:
        ds = ctx.dataset
        return {
            "version": __version__,
            "data_version": ctx.data_version,
            "counts": _counts(ds),
            "elements": [
                {"key": k, "zh": v, "en": k.capitalize(), "color": ELEMENT_COLORS.get(k, "#C9CDD6")}
                for k, v in ELEMENT_ZH.items()
            ],
            "specialties": [
                {"key": k, "zh": v, "en": k.capitalize(), "color": SPECIALTY_COLORS.get(k, "#C9CDD6")}
                for k, v in SPECIALTY_ZH.items()
            ],
            "enemy_presets": [
                {"key": k, "label": v["note"], **{kk: vv for kk, vv in v.items() if kk != "note"}}
                for k, v in enemy_presets().items()
            ],
            "disc_tables": disc_tables(),
            "condition_labels": CONDITION_LABELS,
            "auto_conditions": sorted(AUTO_CONDITIONS),
            "skill_groups": GROUP_ZH,
            "gacha": {
                "types": [
                    {"type": 2001, "name": "独家频段", "key": "exclusive"},
                    {"type": 3001, "name": "音擎频段", "key": "wengine"},
                    {"type": 5001, "name": "邦布频段", "key": "bangboo"},
                    {"type": 1001, "name": "常驻频段", "key": "standard"},
                ]
            },
        }

    # ---------------------------------------------------------- characters --
    @app.get("/api/characters")
    def characters() -> list[dict]:
        return ctx.characters()

    @app.get("/api/characters/{cid}")
    def character_detail(cid: str) -> dict:
        ds = ctx.dataset
        try:
            char = ds.character(cid)
        except DatasetError as exc:
            raise HTTPException(404, str(exc)) from exc
        summary = next((c for c in ctx.characters() if c["id"] == str(char.get("id"))), None) \
            or character_summary(ds, char)
        if summary.get("image") is None:
            summary["image"] = character_image(summary.get("icon") or "")
        # Growth-only panel. The core-skill bonus is returned separately below so
        # the codex can show "584 + 75" instead of one opaque 659.
        p1 = character_panel(char, 1, core=False)
        p60 = character_panel(char, 60, core=False)
        index_meta = ds.index("character").get(str(char.get("id")), {})
        return {
            **summary,
            "desc": (index_meta.get("desc") if isinstance(index_meta, dict) else "") or "",
            "stats": {"lv1": _base_stats(p1), "lv60": _base_stats(p60)},
            "promotion": _promotion_rows(char),
            "core_bonus": _core_bonus(char),
            "skills": _skills(char),
            "skill_params": skill_table(char),
            "cinema": _cinema(char),
            "core": _core_passives(char),
            "fairy_recommend": _fairy_recommend(ds, char),
            "profile": _profile(char),
            "skins": _skins(char),
        }

    # ------------------------------------------------------------ weapons --
    @app.get("/api/weapons")
    def weapons() -> list[dict]:
        return ctx.weapons()

    @app.get("/api/weapons/{wid}")
    def weapon_detail(wid: str) -> dict:
        ds = ctx.dataset
        try:
            weapon = ds.weapon(wid)
        except DatasetError as exc:
            raise HTTPException(404, str(exc)) from exc
        meta = ds.index("weapon").get(str(weapon.get("id")), {})
        summary = weapon_summary(weapon, meta)
        summary["image"] = basename(summary.get("icon") or "")
        summary["specialty_zh"] = next(iter((weapon.get("weapon_type") or {}).values()), None)
        summary["specialty"] = SPECIALTY_KEY.get(summary["specialty_zh"] or "")
        return {**summary, "desc": plain(weapon.get("desc")), "desc2": plain(weapon.get("desc2")),
                "desc3": plain(weapon.get("desc3")), "passives": _weapon_passives(weapon)}

    # -------------------------------------------------------------- discs --
    def _disc_rows() -> list[dict]:
        ds = ctx.dataset
        equip_index = ds.index("equipment")
        by_id = {str(k): v for k, v in equip_index.items()} if isinstance(equip_index, dict) else {}
        rows = []
        for key, src in ds.disc_sets().items():
            meta = by_id.get(str(src.get("id")), {})
            zh = (meta.get("zh") or {}) if isinstance(meta, dict) else {}
            set4 = src.get("set4") or {}
            rows.append({
                "key": key, "id": src.get("id"), "name": src.get("name") or zh.get("name"),
                "en": ((meta.get("en") or {}).get("name") if isinstance(meta, dict) else None),
                "icon": basename(meta.get("icon") if isinstance(meta, dict) else None),
                "set2": {"raw": strip_safe((src.get("set2") or {}).get("raw")), "text": plain((src.get("set2") or {}).get("raw"))},
                "set4": {
                    "raw": strip_safe(set4.get("raw")), "text": plain(set4.get("raw")),
                    "conditions": set4.get("conditions", []), "effects": set4.get("effects", []),
                    "scope": set4.get("scope"), "duration": set4.get("duration"),
                    "max_stacks": set4.get("maxStacks", 1), "per_stack": any(e.get("perStack") for e in set4.get("effects", [])),
                    "requires_fixed_point": bool(src.get("requiresFixedPoint")),
                },
                "scope2": (src.get("set2") or {}).get("scope", "self"),
                "confidence": src.get("confidence"),
            })
        return rows

    @app.get("/api/discs")
    def discs() -> list[dict]:
        return _disc_rows()

    @app.get("/api/discs/{key}")
    def disc_detail(key: str) -> dict:
        row = next((r for r in _disc_rows() if r["key"].lower() == key.lower() or str(r["id"]) == key), None)
        if not row:
            raise HTTPException(404, f"unknown disc set: {key}")
        return row

    # ------------------------------------------------------------ bangboo --
    @app.get("/api/bangboo")
    def bangboo() -> list[dict]:
        ds = ctx.dataset
        rows = []
        for bid, meta in ds.index("bangboo").items():
            try:
                b = ds.detail("bangboo", bid)
            except DatasetError:
                continue
            rows.append({
                "id": str(bid), "zh": meta.get("zh") or b.get("name"), "en": meta.get("en"),
                "name": b.get("name"), "rarity": b.get("rarity"), "image": basename(b.get("icon")),
                "desc": plain(meta.get("desc") if isinstance(meta, dict) else "") or plain(b.get("desc")),
            })
        rows.sort(key=lambda r: (-(r["rarity"] or 0), r["id"]))
        return rows

    @app.get("/api/bangboo/{bid}")
    def bangboo_detail(bid: str) -> dict:
        ds = ctx.dataset
        try:
            b = ds.detail("bangboo", bid) if Path(ds.detail_dir / "bangboo" / f"{bid}.json").is_file() \
                else ds.find("bangboo", bid)
        except DatasetError as exc:
            raise HTTPException(404, str(exc)) from exc
        meta = ds.index("bangboo").get(str(b.get("id")), {})
        skills = []
        for slot, block in (b.get("skill") or {}).items():
            levels = block.get("level") if isinstance(block, dict) else None
            if not isinstance(levels, dict) or not levels:
                continue
            top = levels[max(levels, key=lambda k: int(k))]
            skills.append({
                "slot": slot, "name": plain(top.get("name")), "text": plain(top.get("desc")),
                "segments": parse_rich(top.get("desc")), "param": top.get("param"),
                "levels": len(levels),
            })
        return {
            "id": str(b.get("id")), "zh": meta.get("zh") or b.get("name"), "en": meta.get("en"),
            "name": b.get("name"), "rarity": b.get("rarity"), "image": basename(b.get("icon")),
            "desc": plain(meta.get("desc") if isinstance(meta, dict) else "") or plain(b.get("desc")),
            "stats": b.get("stats"), "skills": skills,
        }

    # ----------------------------------------------------------- monsters --
    @app.get("/api/monsters")
    def monsters(limit: int | None = Query(default=None, ge=1, le=1000)) -> list[dict]:
        rows = ctx.enemies.list(limit)
        return [{**r, "image": r.get("icon", "")} for r in rows]

    @app.get("/api/monsters/{mid}")
    def monster_detail(mid: str, instance: str | None = None, level: int = Query(default=60, ge=1, le=100)) -> dict:
        detail = ctx.enemies.detail(mid, instance, level)
        if not detail:
            raise HTTPException(404, f"unknown monster: {mid}")
        row = next((r for r in ctx.enemies.list() if r["id"] == mid), {})
        return {
            "id": mid, "zh": row.get("zh"), "en": row.get("en"), "image": row.get("icon"),
            "rarity": row.get("rarity"), "tags": row.get("tags"),
            "instances": row.get("instances", []),
            "enemy": detail["enemy"],
            "desc": plain((detail["detail"].get("desc") or "")[:2000]),
        }

    @app.get("/api/enemies")
    def enemies(level: int = Query(default=60, ge=1, le=100)) -> dict:
        out = []
        for r in ctx.enemies.list():
            if int(r.get("rarity") or 0) < 2:
                continue
            detail = ctx.enemies.detail(r["id"], None, level)
            if not detail:
                continue
            out.append({
                "id": r["id"], "zh": r["zh"], "en": r["en"], "image": r.get("icon"),
                "rarity": r.get("rarity"), "tags": r.get("tags"), "instances": r["instances"],
                "enemy": detail["enemy"],
            })
        return {"presets": [
            {"key": k, "label": v["note"], **{kk: vv for kk, vv in v.items() if kk != "note"}}
            for k, v in enemy_presets().items()
        ], "monsters": out}

    # --------------------------------------------------------------- calc --
    def _resolve_enemy(spec_enemy: dict) -> dict:
        preset = spec_enemy.get("preset")
        monster = spec_enemy.get("monster")
        explicit = {k: spec_enemy[k] for k in ("level", "defence", "res", "stun", "stunned") if spec_enemy.get(k) is not None}
        if monster:
            detail = ctx.enemies.detail(str(monster), spec_enemy.get("instance"), int(spec_enemy.get("level") or 60))
            if not detail:
                raise HTTPException(404, f"unknown monster: {monster}")
            enemy = dict(detail["enemy"])
            enemy.update(explicit)
            enemy["monster"] = str(monster)
            return enemy
        if preset:
            base = dict(enemy_presets().get(preset) or {})
            if not base:
                raise HTTPException(400, f"unknown enemy preset: {preset}")
            base.pop("note", None)
            base["res"] = base.pop("res_default", base.get("res", 0.0))
            base.update(explicit)
            base["preset"] = preset
            return base
        if explicit:
            enemy = {"level": 60, "defence": 952.8, "res": 0.0, "stun": 1.5, "stunned": True}
            enemy.update(explicit)
            return enemy
        return {"level": 60, "defence": 952.8, "res": -0.2, "stun": 1.5, "stunned": True, "preset": "boss60weak"}

    @app.post("/api/calc")
    def calc(body: CalcIn) -> dict:
        try:
            spec = body.to_spec()
            enemy = _resolve_enemy(spec.enemy)
            return compute(ctx.dataset, spec, enemy)
        except DatasetError as exc:
            raise HTTPException(400, str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(400, f"unknown key: {exc}") from exc

    @app.post("/api/armorer")
    def armorer(body: ArmorerIn) -> dict:
        """锋御资源账本：愿火 -> 聚锋 -> 烬痕 -> 烬灭。"""
        try:
            summary = rotation_summary(
                maim_count=body.maims,
                key_damage=body.key_damage,
                maim_damage=body.maim_damage,
                other_damage=body.other_damage,
                team_bonus=body.team_bonus,
                entry_wishfire=body.entry_wishfire,
            )
            ledger = EmberLedger()
            for kind, damage in (("key", body.key_damage), ("maim", body.maim_damage),
                                 ("other", body.other_damage)):
                if damage:
                    ledger.add(kind, damage, body.team_bonus)
            summary["burst"] = ledger.burst(followup_of=body.followup_of)
            summary["rates"] = EMBERMARK_RATES
            return summary
        except ValidationError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/optimize")
    def optimize_builds(body: OptimizeIn) -> dict:
        try:
            build = body.build.to_spec()
            enemy = _resolve_enemy(build.enemy)
            locked = {int(k): v for k, v in body.locked.items()}
            spec = OptimizeSpec(
                build=build, target_sets=body.target_sets, locked=locked, top_n=body.top_n,
                per_slot=body.per_slot, inventory=[d.to_spec() for d in body.inventory],
            )
            result = optimize(ctx.dataset, spec, enemy)
            result["character"] = character_summary(
                ctx.dataset, ctx.dataset.character(build.character),
                ctx.dataset.index("character").get(str(build.character)))
            result["enemy"] = enemy
            return result
        except DatasetError as exc:
            raise HTTPException(400, str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(400, f"unknown key: {exc}") from exc

    # ------------------------------------------------------------- profile --
    @app.get("/api/profile/{uid}")
    def profile(uid: str, refresh: bool = False) -> dict:
        """Look a player up by UID via Enka.Network, then resolve everything
        user-facing against our own dataset."""
        try:
            result = profile_fetch(uid, force=refresh)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise HTTPException(404, "玩家不存在，或该玩家未在游戏中开启「展示详细角色信息」") from exc
            if exc.code == 429:
                raise HTTPException(429, "Enka 限流，请稍后再试") from exc
            raise HTTPException(502, f"Enka 返回 {exc.code}") from exc
        except Exception as exc:  # noqa: BLE001 - network failures are 502s
            raise HTTPException(502, f"无法获取 UID 数据：{exc}") from exc

        data = profile_normalise(ctx.dataset, result.payload, ctx.disc_store())
        data["fetched_at"] = int(result.fetched_at)
        return data

    # Account features proxy 米游社 credentials, so they are opt-in and off by
    # default. A public deployment has no reason to expose an endpoint that
    # forwards somebody's account cookie.
    if os.environ.get("ZZZFORGE_ALLOW_ACCOUNT") == "1":
        # --------------------------------------------------------------- login --
        @app.post("/api/login/qr")
        def login_qr_create() -> dict:
            """Generate a 米游社 QR code; the user scans it with the miHoYo app."""
            try:
                return qr_create()
            except LoginError as exc:
                raise HTTPException(exc.status, str(exc)) from exc

        @app.post("/api/login/qr/status")
        def login_qr_status(body: dict) -> dict:
            """Poll until the user confirms. Returns the cookie on ``Confirmed``."""
            ticket = str(body.get("ticket") or "").strip()
            if not ticket:
                raise HTTPException(400, "缺少 ticket")
            try:
                return qr_query(ticket)
            except LoginError as exc:
                raise HTTPException(exc.status, str(exc)) from exc

        # ------------------------------------------------------------ official --
        @app.post("/api/official/roles")
        def official_role_list(body: dict) -> dict:
            """List ZZZ accounts bound to a 米游社 cookie.

            The cookie arrives in the JSON body and is never written to disk.
            """
            cookie = str(body.get("cookie") or "").strip()
            if not cookie:
                raise HTTPException(400, "请先填入米游社 Cookie")
            try:
                return {"roles": official_roles(cookie)}
            except OfficialError as exc:
                raise HTTPException(exc.status, str(exc)) from exc

        @app.post("/api/official/profile")
        def official_profile(body: dict) -> dict:
            """Full owned roster plus graduation diagnosis from 米游社."""
            cookie = str(body.get("cookie") or "").strip()
            uid = str(body.get("uid") or "").strip()
            region = str(body.get("region") or "").strip()
            if not cookie:
                raise HTTPException(400, "请先填入米游社 Cookie")
            if not uid or not region:
                raise HTTPException(400, "缺少 uid 或 region，请先获取账号列表")
            try:
                return official_full(ctx.dataset, cookie, uid, region)
            except OfficialError as exc:
                raise HTTPException(exc.status, str(exc)) from exc

    # -------------------------------------------------------------- assets --
    @app.get("/api/img/{name}")
    def image(name: str, w: int | None = None) -> Response:
        data = ctx.assets.get_thumb(name, w) if w else ctx.assets.get(name)
        if data is None:
            raise HTTPException(404, "asset not found")
        return Response(content=data, media_type="image/webp",
                        headers={"Cache-Control": "public, max-age=2592000"})

    # --------------------------------------------------------------- gacha --
    @app.post("/api/gacha")
    def gacha(body: GachaProxyIn) -> dict:
        """抓取抽卡记录，并附上保底/间隔统计。"""
        raw = _gacha_fetch(body)
        if body.analyze:
            raw["analysis"] = gacha_analysis.analyze(raw.get("banners") or [])
        return raw

    # --------------------------------------------------------------- static --
    if ctx.web_dist is not None:
        assets_dir = ctx.web_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str) -> Response:
            if full_path.startswith("api/"):
                raise HTTPException(404, "not found")
            candidate = (ctx.web_dist / full_path).resolve()
            try:
                candidate.relative_to(ctx.web_dist.resolve())
            except ValueError:
                raise HTTPException(404, "not found")
            if candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(ctx.web_dist / "index.html"))

    return app


# --------------------------------------------------------------- helpers --
def _counts(ds: Dataset) -> dict:
    return {kind: len(ds.index(kind)) if kind != "monster" else len(list((ds.detail_dir / "monster").glob("*.json")))
            for kind in ("character", "weapon", "equipment", "bangboo", "monster")}


def _base_stats(panel) -> dict:
    return {
        "hp": round(panel.hp_base, 1), "atk": round(panel.char_base_atk, 1),
        "def": round(panel.def_base, 1), "impact": round(panel.impact_base, 1),
        "crit": round(panel.crit, 4), "crit_dmg": round(panel.crit_dmg, 4),
        "anom_mas": round(panel.anom_mas_base, 1), "anom_prof": round(panel.anom_prof_base, 1),
        "ener_regen": round(panel.ener_regen_base, 2),
    }


def _promotion_rows(char: dict) -> list[dict]:
    rows = char.get("level") or {}
    out = []
    for key in sorted(rows, key=lambda k: int(k)):
        r = rows[key]
        out.append({"tier": int(key), "level_min": r.get("level_min"), "level_max": r.get("level_max"),
                    "hp": r.get("hp_max"), "atk": r.get("attack"), "def": r.get("defence")})
    return out


def _core_bonus(char: dict) -> list[dict]:
    tiers = char.get("extra_level") or {}
    out = []
    for key in sorted(tiers, key=lambda k: int(k)):
        t = tiers[key]
        extras = []
        for prop, p in (t.get("extra") or {}).items():
            if isinstance(p, dict):
                extras.append({"prop": str(prop), "name": p.get("name"), "value": p.get("value"),
                               "format": p.get("format")})
        out.append({"tier": int(key), "max_level": int(t.get("max_level") or 0), "extras": extras})
    return out


def _skills(char: dict) -> list[dict]:
    out = []
    for group, block in (char.get("skill") or {}).items():
        items_out = []
        lists = list(block.values()) if isinstance(block, dict) else [block]
        for lst in lists:
            if not isinstance(lst, list):
                continue
            for item in lst:
                if not isinstance(item, dict):
                    continue
                plist = item.get("param")
                if isinstance(plist, list) and plist:
                    params = []
                    for p in plist:
                        pd = p.get("param") if isinstance(p, dict) else None
                        if not isinstance(pd, dict):
                            continue
                        for sid, v in pd.items():
                            if not isinstance(v, dict) or "damage_percentage" not in v:
                                continue
                            params.append({
                                "label": plain(p.get("name")), "skill_id": str(sid),
                                "mv": v.get("damage_percentage", 0) / 100.0,
                                "growth": v.get("damage_percentage_growth", 0) / 100.0,
                                "daze_mv": v.get("stun_ratio", 0) / 100.0,
                                "daze_growth": v.get("stun_ratio_growth", 0) / 100.0,
                                "sp_consume": v.get("sp_consume"), "sp_recovery": v.get("sp_recovery"),
                            })
                    if params:
                        items_out.append({"kind": "params", "name": plain(item.get("name")), "params": params})
                elif item.get("desc"):
                    desc = item.get("desc") or ""
                    items_out.append({"kind": "text", "name": plain(item.get("name")),
                                      "text": plain(desc), "segments": parse_rich(desc)})
        if items_out:
            out.append({"group": group, "group_zh": GROUP_ZH.get(group, group), "items": items_out})
    return out


def _cinema(char: dict) -> list[dict]:
    talent = char.get("talent") or {}
    out = []
    for key in sorted(talent, key=lambda k: int(k)):
        t = talent[key] or {}
        out.append({"level": int(key), "name": plain(t.get("name")),
                    "text": plain(t.get("desc")), "segments": parse_rich(t.get("desc")),
                    "flavor": plain(t.get("desc2"))})
    return out


def _core_passives(char: dict) -> list[dict]:
    levels = ((char.get("passive") or {}).get("level")) or {}
    out = []
    for key in sorted(levels, key=lambda k: int(k) if str(k).isdigit() else 0):
        p = levels[key] or {}
        names = p.get("name") if isinstance(p.get("name"), list) else [p.get("name")]
        descs = p.get("desc") if isinstance(p.get("desc"), list) else [p.get("desc")]
        for name, desc in zip(names, descs):
            if not desc:
                continue
            out.append({"level": int(key), "name": plain(name), "text": plain(desc),
                        "segments": parse_rich(desc)})
    return out


def _fairy_recommend(ds: Dataset, char: dict) -> dict | None:
    rec = char.get("fairy_recommend")
    if not isinstance(rec, dict):
        return None
    rules = ds.disc_sets()
    id_to_key = {str(v.get("id")): k for k, v in rules.items()}
    equip_index = ds.index("equipment")

    def set_name(set_id: str | None) -> dict | None:
        if not set_id:
            return None
        key = id_to_key.get(str(set_id))
        meta = equip_index.get(str(set_id)) if isinstance(equip_index, dict) else None
        zh = (meta or {}).get("zh", {}).get("name") if isinstance(meta, dict) else None
        return {"id": str(set_id), "key": key, "name": zh or (rules.get(key, {}).get("name") if key else None)}

    def part(p: dict | None) -> dict | None:
        if not isinstance(p, dict):
            return None
        name = p.get("name")
        return {"prop": str(p.get("prop")), "name": name, "stat": PROP_TO_STAT.get(name)}

    def props(ids: list | None) -> list[dict]:
        out = []
        for pid in ids or []:
            ctx_prop = None
            for k in ("part4", "part5", "part6", "part_sub"):
                if str((rec.get(k) or {}).get("prop")) == str(pid):
                    ctx_prop = rec.get(k)
            name = (ctx_prop or {}).get("name")
            out.append({"prop": str(pid), "name": name, "stat": PROP_TO_STAT.get(name)})
        return out

    alts = []
    for alt in rec.get("alt_build") or []:
        alts.append({"suits": [set_name(s) for s in alt.get("suit_list") or []],
                     "subs": props(alt.get("part_sub_list"))})

    return {
        "set4": set_name(rec.get("slot4")),
        "set2": set_name(rec.get("slot2")),
        "set2_alt": set_name(rec.get("slot_sub")),
        "slot4": part(rec.get("part4")), "slot5": part(rec.get("part5")), "slot6": part(rec.get("part6")),
        "sub_first": part(rec.get("part_sub")),
        "sub_priority": props(rec.get("part_sub_list")),
        "alt_build": alts,
    }


def _profile(char: dict) -> dict:
    info = char.get("partner_info") or {}
    if not isinstance(info, dict):
        return {}
    keys = ("full_name", "gender", "birthday", "stature", "impression_f", "impression_m",
            "impressions", "profile_desc", "unlock_condition")
    return {k: info.get(k) for k in keys if info.get(k) not in (None, "", [])}


def _skins(char: dict) -> list[dict]:
    skins = char.get("skin") or {}
    out = []
    for sid, s in (skins.items() if isinstance(skins, dict) else []):
        if isinstance(s, dict):
            out.append({"id": str(sid), "name": s.get("name"), "desc": s.get("desc"),
                        "image": basename(s.get("image") or s.get("icon"))})
    return out


def _weapon_passives(weapon: dict) -> list[dict]:
    talents = weapon.get("talents") or {}
    out = []
    for key in sorted(talents, key=lambda k: int(k) if str(k).isdigit() else 0):
        t = talents[key] or {}
        desc = t.get("desc") or ""
        out.append({"phase": int(key), "name": plain(t.get("name")), "text": plain(desc),
                    "segments": parse_rich(desc)})
    return out


def strip_safe(text: str | None) -> str:
    """Keep the raw description but neutralise tags for display."""
    return plain(text)


# ------------------------------------------------------------------ gacha --
GACHA_ENDPOINTS = {
    "cn": "https://public-operation-nap.mihoyo.com/gacha_info/api/getGachaLog",
    "os": "https://sg-public-api.hoyoverse.com/event/getGachaLog",
}


def _gacha_fetch(body: GachaProxyIn) -> dict:
    parsed = urllib.parse.urlparse(body.url)
    qs = urllib.parse.parse_qs(parsed.query)
    authkey = (qs.get("authkey") or [""])[0]
    if not authkey:
        # allow raw authkey pastes
        authkey = body.url.strip() if "authkey=" not in body.url else authkey
    if not authkey or len(authkey) < 32:
        raise HTTPException(400, "链接中没有 authkey")
    game_biz = (qs.get("game_biz") or ["nap_cn"])[0]
    region = (qs.get("region") or [""])[0]
    endpoint = GACHA_ENDPOINTS["os"] if "global" in game_biz or "os" in game_biz else GACHA_ENDPOINTS["cn"]
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://act.mihoyo.com/",
               "x-rpc-language": body.lang}
    results = []
    for gacha_type in body.gacha_types:
        page = 1
        end_id = ""
        items: list[dict] = []
        for _ in range(body.max_pages):
            params = {
                "authkey": authkey, "gacha_type": str(gacha_type), "page": str(page),
                "size": str(body.size), "end_id": end_id, "lang": body.lang,
            }
            if region:
                params["region"] = region
            url = f"{endpoint}?{urllib.parse.urlencode(params)}"
            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(502, f"抽卡记录接口请求失败：{exc}") from exc
            data = payload.get("data") or {}
            if payload.get("retcode") not in (0, None) and not data:
                raise HTTPException(502, f"接口返回错误：{payload.get('message') or payload}")
            batch = data.get("list") or []
            if not batch:
                break
            for it in batch:
                items.append({
                    "gacha_type": it.get("gacha_type", gacha_type),
                    "gacha_id": it.get("gacha_id"),
                    "name": it.get("name"), "item_type": it.get("item_type"),
                    "rarity": it.get("rank_type"), "time": it.get("time"),
                    "id": it.get("id"),
                })
            end_id = batch[-1].get("id", "")
            if len(batch) < body.size:
                break
            page += 1
        results.append({"gacha_type": gacha_type, "count": len(items), "items": items})
    return {"endpoint": endpoint, "banners": results}
