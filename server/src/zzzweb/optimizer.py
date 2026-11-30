"""Drive-disc optimiser.

Approach
--------
1. Build the base panel (agent + W-engine, no discs).
2. Enumerate *set assignments*: which slots carry the 4-piece set, which carry
   the 2-piece set (≤15 assignments for 4+2).
3. For every (slot, required set) pool keep only the ``per_slot`` discs that
   score best on their own (standard top-K pruning; the set bonus is constant
   within an assignment so it does not change the ranking).
4. Enumerate the product with a lean damage kernel, folding cached set bonuses
   per set-count signature. Sets whose 4pc reads the wearer's panel are
   re-evaluated on the shortlist only.
5. Re-score the shortlist with the full engine to produce zone breakdowns.
"""

from __future__ import annotations

import copy
import heapq
import itertools
import time
from collections import Counter
from dataclasses import dataclass, field

from zzzforge.damage import calc_damage, level_factor
from zzzforge.dataset import Dataset
from zzzforge.discs import DiscContext, evaluate_set
from zzzforge.panel import Panel
from .build import BuildResult, BuildSpec, build_panel, damage_json, panel_json
from .discstats import apply_additions, disc_additions
from .enemies import resolve_element_res

_PANEL_FIELDS = tuple(
    f.name for f in Panel.__dataclass_fields__.values() if f.name != "extra"
)  # type: ignore[attr-defined]


def fixed_point_sets(rules: dict[str, dict]) -> set[str]:
    out: set[str] = set()
    for key, src in rules.items():
        block = src.get("set4") or {}
        conds = list(block.get("conditions") or [])
        for eff in block.get("effects") or []:
            sub = eff.get("subTrigger")
            if sub:
                conds.append(sub)
        if any(c.get("kind") in ("selfPanel", "selfPanelTier") for c in conds):
            out.add(key)
    return out


def clone_panel(panel: Panel) -> Panel:
    p = copy.copy(panel)
    p.extra = dict(panel.extra)
    return p


def fast_damage(panel: Panel, mv_pct: float, enemy: dict, crit_mode: str,
                extra_bonus: float, element_key: str | None,
                factor: int | None = None) -> float:
    dmg_bonus = panel.dmg_bonus + extra_bonus
    if element_key:
        dmg_bonus += panel.extra.get(element_key, 0.0)
    atk = panel.base_atk * (1.0 + panel.atk_pct) + panel.atk_flat
    base = atk * (mv_pct / 100.0)
    cr = panel.crit if panel.crit < 1.0 else 1.0
    if cr < 0.0:
        cr = 0.0
    cd = panel.crit_dmg if panel.crit_dmg < 5.0 else 5.0
    if cd < 0.0:
        cd = 0.0
    if crit_mode == "nonCrit":
        crit = 1.0
    elif crit_mode in ("crit", "doubleCrit"):
        crit = 1.0 + cd
    else:
        crit = 1.0 + cr * cd
    if factor is None:
        factor = level_factor(int(enemy["level"]))
    eff = enemy["defence"] * (1.0 - panel.def_ign) * (1.0 - panel.pen_rate) - panel.pen
    if eff < 0.0:
        eff = 0.0
    res = enemy["res"] - panel.res_ign
    sheer = 1.0 + panel.sheer_dmg if panel.sheer_dmg > 0 else 1.0
    stun = enemy["stun"] if enemy["stunned"] else 1.0
    return base * (1.0 + dmg_bonus) * crit * (factor / (eff + factor)) * (1.0 - res) * stun * sheer


def set_additions(base: Panel, key: str, count: int, rules: dict, ctx: DiscContext) -> dict[str, float]:
    """Static bonus of one set as ``target -> delta`` (no panel-dependent sets)."""
    scratch = clone_panel(base)
    evaluate_set(scratch, key, count, rules, ctx)
    out: dict[str, float] = {}
    for name in _PANEL_FIELDS:
        delta = getattr(scratch, name) - getattr(base, name)
        if delta:
            out[name] = delta
    for k, v in scratch.extra.items():
        delta = v - base.extra.get(k, 0.0)
        if delta and isinstance(delta, (int, float)):
            out[f"extra:{k}"] = delta
    return out


@dataclass
class Candidate:
    discs: tuple  # 6 DiscSpec | None
    counts: Counter
    damage: float


@dataclass
class OptimizeSpec:
    build: BuildSpec
    target_sets: list[str] = field(default_factory=list)
    locked: dict[int, str] = field(default_factory=dict)
    top_n: int = 10
    per_slot: int = 5
    inventory: list = field(default_factory=list)


def optimize(ds: Dataset, spec: OptimizeSpec, enemy: dict) -> dict:
    t0 = time.perf_counter()
    build = spec.build
    base: BuildResult = build_panel(ds, BuildSpec(
        character=build.character, level=build.level, wengine=build.wengine,
        wengine_level=build.wengine_level, wengine_phase=build.wengine_phase,
    ))
    rules = ds.disc_sets()
    fp_sets = fixed_point_sets(rules)
    element = base.element
    element_key = (f"{element}_dmg_" if element and element not in (None,) else None)
    target_enemy = dict(enemy)
    target_enemy["res"] = resolve_element_res(enemy, element)
    mv = float(build.skill_mv)
    crit_mode = build.crit_mode or "avg"
    extra = float(build.extra_dmg_bonus or 0.0)

    discs = [d.normalise() for d in spec.inventory]
    by_id = {d.id: d for d in discs if d.id}
    by_slot: dict[int, list] = {s: [] for s in range(1, 7)}
    for d in discs:
        if 1 <= d.slot <= 6:
            by_slot[d.slot].append(d)
    additions = {id(d): disc_additions({"rarity": d.rarity, "level": d.level, "main": d.main, "subs": d.subs})
                 for d in discs}

    sets = [s for s in (spec.target_sets or []) if s]
    sets = list(dict.fromkeys(sets))
    for s in sets:
        if s not in rules:
            raise KeyError(f"unknown disc set key: {s}")
    A = sets[0] if sets else None
    B = sets[1] if len(sets) > 1 else None
    slots = list(range(1, 7))
    assignments: list[dict[int, str | None]] = []
    if A and B:
        for combo in itertools.combinations(slots, 2):
            assignments.append({s: (B if s in combo else A) for s in slots})
    elif A:
        for combo in itertools.combinations(slots, 4):
            assignments.append({s: (A if s in combo else None) for s in slots})
    else:
        assignments.append({s: None for s in slots})

    set_cache: dict[tuple, tuple[dict[str, float], tuple]] = {}
    flags = {f: True for f in (build.flags or [])}

    def ctx_for(key: str, stacks_default: int) -> DiscContext:
        return DiscContext(
            specialty=base.specialty, flags=flags,
            stacks=int(build.set_stacks.get(key, stacks_default or 1)),
        )

    def static_for(sets_tuple: tuple) -> tuple[dict[str, float], tuple]:
        """Cached per set-signature: (static additions, panel-dependent sets)."""
        cached = set_cache.get(sets_tuple)
        if cached is not None:
            return cached
        counts = Counter(s for s in sets_tuple if s)
        merged: dict[str, float] = {}
        dynamic: tuple = ()
        for key, count in counts.items():
            if count < 2 or key not in rules:
                continue
            if key in fp_sets and count >= 4:
                dynamic += ((key, count),)
                continue
            for t, v in set_additions(base.panel, key, count, rules, ctx_for(key, build.stacks)).items():
                merged[t] = merged.get(t, 0.0) + v
        set_cache[sets_tuple] = (merged, dynamic)
        return merged, dynamic

    shortlist_size = max(200, int(spec.top_n) * 20)
    heap: list[tuple[float, int, tuple, tuple]] = []
    counter = itertools.count()
    evaluated = 0
    valid_assignments = 0
    pool_sizes: dict[str, int] = {}
    incomplete = False
    factor = level_factor(int(target_enemy["level"]))
    base_panel = base.panel
    clone = clone_panel
    apply = apply_additions
    fast = fast_damage
    enemy_def = target_enemy["defence"]
    enemy_res = target_enemy["res"]
    enemy_stun = target_enemy["stun"] if target_enemy["stunned"] else 1.0
    push = heapq.heappush
    replace = heapq.heapreplace

    for assignment in assignments:
        pools: dict[int, list] = {}
        ok = True
        for s in slots:
            req = assignment[s]
            pool = by_slot[s]
            locked_id = spec.locked.get(s) or spec.locked.get(str(s))
            if locked_id:
                pool = [d for d in pool if d.id == locked_id]
                if not pool and locked_id in by_id:
                    pool = [by_id[locked_id]] if by_id[locked_id].slot == s else []
            if req:
                pool = [d for d in pool if d.set == req]
            if not pool:
                if locked_id:
                    ok = False
                    break
                pool = []
            if pool and len(pool) > spec.per_slot:
                if locked_id:
                    pool = pool[:1]
                else:
                    scored = sorted(
                        pool,
                        key=lambda d: fast(_with(base_panel, additions[id(d)]), mv, target_enemy,
                                           crit_mode, extra, element_key, factor),
                        reverse=True,
                    )
                    pool = scored[: spec.per_slot]
            if not pool:
                pool = [None]  # type: ignore[list-item]
                incomplete = True
            pools[s] = pool
            pool_sizes[f"{s}:{req or '*'}"] = len(pool)
        if not ok:
            continue
        valid_assignments += 1

        for combo in itertools.product(*(pools[s] for s in slots)):
            panel = clone(base_panel)
            for d in combo:
                if d is not None:
                    apply(panel, additions[id(d)])
            merged, dynamic = static_for(tuple(d.set if d is not None else None for d in combo))
            if merged:
                apply(panel, merged)
            for key, count in dynamic:
                evaluate_set(panel, key, count, rules, ctx_for(key, build.stacks))
            atk = panel.base_atk * (1.0 + panel.atk_pct) + panel.atk_flat
            dmg_bonus = panel.dmg_bonus + extra
            if element_key:
                dmg_bonus += panel.extra.get(element_key, 0.0)
            cr = panel.crit if panel.crit < 1.0 else 1.0
            cd = panel.crit_dmg if panel.crit_dmg < 5.0 else 5.0
            if crit_mode == "nonCrit":
                crit = 1.0
            elif crit_mode in ("crit", "doubleCrit"):
                crit = 1.0 + cd
            else:
                crit = 1.0 + (cr if cr > 0.0 else 0.0) * (cd if cd > 0.0 else 0.0)
            eff = enemy_def * (1.0 - panel.def_ign) * (1.0 - panel.pen_rate) - panel.pen
            if eff < 0.0:
                eff = 0.0
            sheer = 1.0 + panel.sheer_dmg if panel.sheer_dmg > 0 else 1.0
            dmg = (atk * (mv / 100.0) * (1.0 + dmg_bonus) * crit * (factor / (eff + factor))
                   * (1.0 - (enemy_res - panel.res_ign)) * enemy_stun * sheer)
            evaluated += 1
            item = (dmg, next(counter), combo, dynamic)
            if len(heap) < shortlist_size:
                push(heap, item)
            elif dmg > heap[0][0]:
                replace(heap, item)

    shortlist = sorted(heap, key=lambda x: x[0], reverse=True)[: int(spec.top_n)]

    results: list[dict] = []
    baseline_panel = clone(base_panel)
    baseline_dmg = fast(baseline_panel, mv, target_enemy, crit_mode, extra, element_key, factor)
    for rank, (dmg, _, combo, dynamic) in enumerate(shortlist, start=1):
        sets_tuple = tuple(d.set if d is not None else None for d in combo)
        counts = Counter(s for s in sets_tuple if s)
        panel = clone(base_panel)
        for d in combo:
            if d is not None:
                apply(panel, additions[id(d)])
        merged, dynamic = static_for(sets_tuple)
        if merged:
            apply(panel, merged)
        blocks = []
        scratch = clone(panel)
        for key, count in sorted(counts.items(), key=lambda kv: kv[0] in fp_sets):
            if count < 2 or key not in rules:
                continue
            if key in fp_sets and count >= 4:
                touched = evaluate_set(panel, key, count, rules, ctx_for(key, build.stacks))
            else:
                touched = evaluate_set(scratch, key, count, rules, ctx_for(key, build.stacks))
            rules_src = rules[key]
            blocks.append({
                "key": key, "name": rules_src.get("name"), "count": count, "touched": touched,
            })
        final, zones = calc_damage(panel, mv, target_enemy, crit_mode, extra, element_key)
        results.append({
            "rank": rank,
            "damage": round(final, 2),
            "delta": round(final - baseline_dmg, 2),
            "discs": [
                None if d is None else {
                    "id": d.id, "slot": d.slot, "set": d.set, "rarity": d.rarity,
                    "level": d.level, "main": d.main, "subs": d.subs,
                }
                for d in combo
            ],
            "set_counts": dict(counts),
            "sets": blocks,
            "panel": panel_json(panel),
            "zones": [{"name": z.name, "value": round(z.value, 6), "detail": z.detail} for z in zones],
        })

    elapsed = (time.perf_counter() - t0) * 1000
    return {
        "results": results,
        "baseline": {"damage": round(baseline_dmg, 2), "panel": panel_json(baseline_panel)},
        "target_sets": sets,
        "stats": {
            "elapsed_ms": round(elapsed, 1),
            "assignments": valid_assignments,
            "evaluated": evaluated,
            "shortlist": shortlist_size,
            "per_slot": spec.per_slot,
            "pool_sizes": pool_sizes,
            "inventory": len(discs),
            "incomplete": incomplete,
        },
    }


def _with(panel: Panel, additions: dict[str, float]) -> Panel:
    p = clone_panel(panel)
    apply_additions(p, additions)
    return p
