"""API smoke tests (need the dataset, discover via the same lookup as the server)."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from zzzweb.app import create_app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


def test_health_and_meta(client):
    body = client.get("/api/health").json()
    assert body["ok"] and body["counts"]["character"] >= 60
    meta = client.get("/api/meta").json()
    assert meta["disc_tables"]["slot_mains"]["1"] == ["hp"]
    assert any(e["key"] == "electric" for e in meta["elements"])


def test_character_detail_has_skill_params(client):
    body = client.get("/api/characters/1011").json()
    assert body["element"] == "electric" and body["specialty"] == "stun"
    first_hit = next(p for p in body["skill_params"] if p["label"] == "一段伤害倍率")
    assert first_hit["mv"] == pytest.approx(31.2)  # official wiki: 31.2%
    assert body["stats"]["lv60"]["atk"] == pytest.approx(584.0, abs=0.01)
    assert any(e["name"] == "基础攻击力" and float(e["value"]) == 75 for e in body["core_bonus"][-1]["extras"])


def test_calc_matches_hand_computed_reference(client):
    body = {
        "character": "安比", "level": 60,
        "wengine": {"id": "霰落星殿", "level": 60, "phase": 1},
        "discs": [], "core_bonus": False,
        "enemy": {"preset": "boss60weak"}, "skill_mv": 2500, "crit_mode": "avg",
    }
    out = client.post("/api/calc", json=body).json()
    assert out["panel"]["base_atk"] == pytest.approx(1327.5, abs=0.1)
    # 5% base + 24% from 霰落星殿 R1 sub-stat (9.6% x (1 + 0.3 x 5))
    assert out["panel"]["crit"] == pytest.approx(0.29, abs=1e-6)
    assert out["zones"][3]["value"] == pytest.approx(0.454545, abs=1e-5)


def test_calc_with_discs_applies_set_and_substats(client):
    body = {
        "character": "安比", "level": 60,
        "wengine": {"id": "霰落星殿", "level": 60, "phase": 1},
        "discs": [
            {"slot": 1, "set": "WoodpeckerElectro", "main": "hp", "subs": [{"stat": "atk_", "rolls": 2}]},
            {"slot": 2, "set": "WoodpeckerElectro", "main": "atk", "subs": [{"stat": "crit_", "rolls": 3}]},
            {"slot": 3, "set": "WoodpeckerElectro", "main": "def", "subs": [{"stat": "crit_dmg_", "rolls": 2}]},
            {"slot": 4, "set": "WoodpeckerElectro", "main": "crit_", "subs": [{"stat": "atk_", "rolls": 1}]},
            {"slot": 5, "set": "SwingJazz", "main": "electric_dmg_", "subs": [{"stat": "atk_", "rolls": 2}]},
            {"slot": 6, "set": "SwingJazz", "main": "atk_", "subs": [{"stat": "crit_dmg_", "rolls": 1}]},
        ],
        "flags": ["skillCrit"], "stacks": 3,
        "enemy": {"preset": "boss60weak"}, "skill_mv": 328.6,
    }
    out = client.post("/api/calc", json=body).json()
    assert out["set_counts"] == {"WoodpeckerElectro": 4, "SwingJazz": 2}
    # crit: 5% base + 24% wengine + 8% (2pc) + 3*2.4% + 24% (slot 4 main) = 68.2%
    assert out["panel"]["crit"] == pytest.approx(0.682, abs=1e-6)
    # atk%: 9% * 3 stacks (4pc, flag on) + 6% (slot1) + 3% (slot4) + 6% (slot5) + 30% (slot6 main) = 72%
    assert out["panel"]["atk_pct"] == pytest.approx(0.72, abs=1e-6)
    assert out["panel"]["elemental_dmg"]["electric_dmg_"] == pytest.approx(0.30)
    assert out["damage"] > 0


def test_optimizer_returns_ranked_results(client):
    import random

    rng = random.Random(7)
    sets = ["WoodpeckerElectro", "SwingJazz", "ShockstarDisco", "ThunderMetal", "PufferElectro"]
    inv = []
    for slot in range(1, 7):
        for i in range(7):
            subs = rng.sample(["atk_", "crit_", "crit_dmg_", "hp_", "def", "pen"], k=4)
            inv.append({
                "id": f"d{slot}{i}", "slot": slot, "set": rng.choice(sets),
                "rarity": "S", "level": 15,
                "main": {1: "hp", 2: "atk", 3: "def", 4: "crit_", 5: "atk_", 6: "atk_"}[slot],
                "subs": [{"stat": s, "rolls": rng.randint(1, 3)} for s in subs],
            })
    body = {
        "build": {"character": "安比", "level": 60, "wengine": {"id": "霰落星殿", "level": 60, "phase": 1},
                  "enemy": {"preset": "boss60weak"}, "skill_mv": 328.6},
        "target_sets": ["WoodpeckerElectro", "SwingJazz"],
        "inventory": inv, "top_n": 5, "per_slot": 4,
    }
    t0 = time.perf_counter()
    out = client.post("/api/optimize", json=body).json()
    elapsed = time.perf_counter() - t0
    assert len(out["results"]) == 5
    damages = [r["damage"] for r in out["results"]]
    assert damages == sorted(damages, reverse=True)
    top = out["results"][0]
    assert top["set_counts"] == {"WoodpeckerElectro": 4, "SwingJazz": 2}
    assert all(d is not None for d in top["discs"])
    assert elapsed < 30, f"optimizer too slow: {elapsed:.1f}s"
    # Phase 2 must agree with the single-build calculator for the same discs.
    top = out["results"][0]
    same = client.post("/api/calc", json={**body["build"], "discs": [d for d in top["discs"]]}).json()
    assert same["damage"] == pytest.approx(top["damage"], rel=1e-9)
    assert same["panel"]["atk_pct"] == pytest.approx(top["panel"]["atk_pct"], abs=1e-6)
    print(f"\noptimizer: {out['stats']['evaluated']} combos in {out['stats']['elapsed_ms']} ms, "
          f"best {top['damage']:,.0f} vs baseline {out['baseline']['damage']:,.0f}")


def test_image_proxy_and_spa_fallback(client):
    r = client.get("/api/img/IconRoleSelect01")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/webp")

    # Traversal must be tested in percent-encoded form. A literal "/api/img/../../etc"
    # is normalised by the HTTP layer to "/etc" before it ever reaches the route,
    # so it exercises the SPA fallback rather than the image proxy — which is why
    # the previous assertion here was checking the wrong thing.
    for evil in ("/api/img/..%2F..%2Fetc", "/api/img/%2e%2e%2f%2e%2e%2fetc"):
        bad = client.get(evil)
        assert bad.status_code == 404, evil
        assert bad.headers["content-type"].startswith("application/json"), (
            f"{evil} must return a JSON error, not the SPA shell"
        )

    # Unknown API routes are JSON 404s too, never HTML — a frontend that gets
    # index.html back for a typo'd endpoint fails with a parse error instead of
    # a readable one.
    unknown = client.get("/api/nope")
    assert unknown.status_code == 404
    assert unknown.headers["content-type"].startswith("application/json")


def test_thumbnail_is_smaller_than_the_source(client):
    full = client.get("/api/img/IconRole01")
    thumb = client.get("/api/img/IconRole01?w=240")
    assert full.status_code == thumb.status_code == 200
    assert thumb.headers["content-type"].startswith("image/webp")
    # A codex page renders 62 portraits; serving the 200-700 KB originals for
    # every card is what made first paint take seconds.
    assert len(thumb.content) < len(full.content) / 3


# -- gacha analysis ----------------------------------------------------

def test_gacha_pity_counts_from_the_previous_five_star():
    from zzzweb.gacha_analysis import analyze

    banners = [{"gacha_type": "2001", "items": [
        {"name": "鲨鱼", "rarity": "5", "time": "2026-01-01 01:00:00"},
        {"name": "A", "rarity": "3", "time": "2026-01-01 00:59:00"},
        {"name": "B", "rarity": "4", "time": "2026-01-01 00:58:00"},
        {"name": "安比", "rarity": "5", "time": "2026-01-01 00:57:00"},
        {"name": "C", "rarity": "3", "time": "2026-01-01 00:56:00"},
    ]}]
    banner = analyze(banners)["banners"][0]

    assert banner["total"] == 5
    assert banner["five_star_count"] == 2
    assert banner["four_star_count"] == 1
    # Sorted ascending: 安比 lands on draw 2, 鲨鱼 3 draws later.
    assert [f["pity"] for f in banner["five_stars"]] == [2, 3]
    assert banner["best_pity"] == 2 and banner["worst_pity"] == 3
    assert banner["current_pity"] == 0


def test_gacha_current_pity_counts_draws_since_last_five_star():
    from zzzweb.gacha_analysis import analyze

    banners = [{"gacha_type": "3001", "items": [
        {"name": "x", "rarity": "3", "time": f"2026-01-01 00:0{i}:00"} for i in range(3)
    ]}]
    banner = analyze(banners)["banners"][0]
    assert banner["five_star_count"] == 0
    assert banner["current_pity"] == 3
    assert banner["pity_cap"] == 80
    assert banner["pity_to_cap"] == 77


def test_gacha_analysis_never_invents_a_soft_pity_curve():
    from zzzweb.gacha_analysis import analyze

    result = analyze([{"gacha_type": "2001", "items": []}])
    assert "软保底" in result["note"]
    assert result["banners"][0]["avg_pity"] is None


# -- gacha: 歪 / UP ----------------------------------------------------

def _banner(*rows):
    return [{"gacha_type": "2001", "items": [
        {"name": n, "rarity": r, "time": t, "item_type": it} for n, r, t, it in rows
    ]}]


def test_standard_pool_decides_wai_versus_up():
    from zzzweb.gacha_analysis import analyze

    rows = _banner(
        ("猫又", "5", "2026-01-01 00:01:00", "代理人"),
        ("雨果", "5", "2026-01-01 00:02:00", "代理人"),
    )
    stars = analyze(rows)["banners"][0]["five_stars"]
    assert stars[0]["standard"] is True      # 常驻 -> 歪
    assert stars[1]["standard"] is False     # 限定 -> UP


def test_standard_name_matching_ignores_brackets():
    """「11号」 in the record must match the pool entry 11号."""
    from zzzweb.gacha_analysis import analyze

    rows = _banner(("「11号」", "5", "2026-01-01 00:01:00", "代理人"))
    assert analyze(rows)["banners"][0]["five_stars"][0]["standard"] is True


def test_up_rate_and_cost_per_up():
    from zzzweb.gacha_analysis import analyze

    rows = _banner(
        ("猫又", "5", "2026-01-01 00:01:00", "代理人"),       # 歪
        ("雨果", "5", "2026-01-01 00:02:00", "代理人"),       # UP
        ("A", "3", "2026-01-01 00:03:00", "音擎"),
        ("A", "3", "2026-01-01 00:04:00", "音擎"),
    )
    banner = analyze(rows)["banners"][0]
    assert banner["limited_count"] == 1 and banner["standard_count"] == 1
    assert banner["up_rate"] == pytest.approx(0.5)
    # 4 draws total, 1 limited -> 4.0 per UP
    assert banner["draws_per_up"] == pytest.approx(4.0)


def test_streaks_count_only_decidable_pulls():
    from zzzweb.gacha_analysis import analyze

    rows = _banner(
        ("猫又", "5", "2026-01-01 00:01:00", "代理人"),   # 歪 1
        ("猫又", "5", "2026-01-01 00:02:00", "代理人"),   # 歪 2
        ("雨果", "5", "2026-01-01 00:03:00", "代理人"),   # UP 1
        ("雨果", "5", "2026-01-01 00:04:00", "代理人"),   # UP 2
        ("雨果", "5", "2026-01-01 00:05:00", "代理人"),   # UP 3
    )
    banner = analyze(rows)["banners"][0]
    assert banner["streak_miss"] == 2
    assert banner["streak_up"] == 3


def test_permanent_banner_has_no_wai_concept():
    from zzzweb.gacha_analysis import analyze

    rows = [{"gacha_type": "1001", "items": [
        {"name": "猫又", "rarity": "5", "time": "2026-01-01 00:01:00", "item_type": "代理人"},
    ]}]
    banner = analyze(rows)["banners"][0]
    assert banner["five_stars"][0]["standard"] is None
    assert banner["up_rate"] is None
    assert banner["limited_count"] is None


def test_analyze_endpoint_accepts_local_records(client):
    body = {"banners": {"2001": [
        {"name": "猫又", "rarity": "5", "time": "2026-01-01 00:01:00", "item_type": "代理人"},
        {"name": "雨果", "rarity": "5", "time": "2026-01-01 00:02:00", "item_type": "代理人"},
    ]}}
    res = client.post("/api/gacha/analyze", json=body)
    assert res.status_code == 200
    banner = res.json()["banners"][0]
    assert banner["up_rate"] == pytest.approx(0.5)
