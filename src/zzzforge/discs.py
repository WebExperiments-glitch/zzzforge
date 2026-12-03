"""Drive-disc set rule engine.

Rules live in ``data/disc-sets.json``: 30 sets transcribed from the in-game
Chinese descriptions into declarative conditions + effects. The transcription
is ours; the underlying game text is quoted verbatim in each set's ``raw``
field purely so the numbers stay auditable.

Two structural notes that matter for the optimizer:

1. Six sets read the wearer's *own* panel to decide whether a bonus applies
   (marked ``requiresFixedPoint``). Because the bonus itself changes that
   panel, evaluation iterates: apply whichever effects currently qualify,
   remember what has already been applied, re-check, stop when stable.
   Effects are never applied twice, so no rollback is needed.
2. Stacking sets expose ``maxStacks`` / ``decaysPerLayer``. The optimiser only
   needs steady state, so stacks default to 1 and are supplied by the caller.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import ValidationError
from .panel import Panel

# Sets whose 4-piece bonus depends on the wearer's own final panel.
FIXED_POINT_SETS = frozenset({"BranchBladeSong", "KingOfTheSummit", "ThornedRose"})


@dataclass
class DiscContext:
    """Everything a rule needs beyond the panel itself."""

    specialty: str | None = None
    flags: dict = field(default_factory=dict)
    stacks: int = 1
    set_key: str | None = None

    def has(self, kind: str) -> bool:
        if self.flags.get(kind):
            return True
        return bool(self.set_key and self.flags.get(f"{self.set_key}:{kind}"))


# Set rules address stats with the upstream tag naming (``anomMas``, ``crit_``).
# Map them onto Panel attributes so threshold conditions can read the live panel.
_PANEL_ATTRS: dict[str, str] = {
    "atk_": "atk",
    "hp_": "hp",
    "def_": "defence",
    "crit_": "crit",
    "crit_dmg_": "crit_dmg",
    "pen_": "pen_rate",
    "pen": "pen",
    "impact": "impact",
    "anomMas": "anom_mas",
    "anomMas_": "anom_mas",
    "anomProf": "anom_prof",
    "enerRegen": "ener_regen",
    "dazeInc_": "daze_inc",
    "sheer_dmg_": "sheer_dmg",
    "dmg_": "dmg_bonus",
}


def _panel_meets(panel: Panel, cond: dict) -> bool:
    stat = cond.get("stat")
    threshold = cond.get("value", 0)
    attr = _PANEL_ATTRS.get(stat) if stat else None
    if attr is not None:
        current = float(getattr(panel, attr))
    else:
        current = panel.extra.get(stat, 0.0)
    op = cond.get("op", ">=")
    if op == ">=":
        return current >= threshold
    if op == "<=":
        return current <= threshold
    if op == ">":
        return current > threshold
    if op == "<":
        return current < threshold
    return current == threshold


def _eval(node: dict | None, panel: Panel, ctx: DiscContext) -> bool:
    """Evaluate a condition or sub-trigger node."""
    if not node:
        return True
    kind = node.get("kind")
    if kind == "always":
        return True
    if kind == "selfPanel":
        return _panel_meets(panel, node)
    if kind == "specialty":
        return ctx.specialty == node.get("value")
    if kind == "and":
        return all(_eval(child, panel, ctx) for child in node.get("of", []))
    if kind == "or":
        return any(_eval(child, panel, ctx) for child in node.get("of", []))
    return ctx.has(kind)


def evaluate_set(
    panel: Panel,
    set_key: str,
    count: int,
    rules: dict[str, dict],
    ctx: DiscContext | None = None,
) -> list[str]:
    """Apply a set worn at ``count`` pieces; return the stat keys it touched.

    ``count >= 4`` also grants the 2-piece bonus, matching in-game behaviour.
    """
    src = rules.get(set_key)
    if src is None:
        raise ValidationError("disc_set", f"未知套装键 {set_key!r}",
                              "用 zzzforge sets 查看全部可用键")
    if count < 2:
        return []

    ctx = ctx or DiscContext()
    ctx.set_key = set_key

    blocks: list[dict] = [src["set2"]]
    if count >= 4:
        blocks.append(src["set4"])

    applied: set[tuple[int, int]] = set()
    touched: list[str] = []
    total_effects = sum(len(block.get("effects", [])) for block in blocks)
    # Every effect is applied at most once, so convergence cannot need more
    # passes than there are effects (+1 to observe the stable pass). A fixed cap
    # would silently drop effects for a set whose chain is longer than the cap.
    passes = total_effects + 1 if set_key in FIXED_POINT_SETS else 1

    for _ in range(passes):
        progressed = False
        for bi, block in enumerate(blocks):
            if not all(_eval(c, panel, ctx) for c in block.get("conditions", [])):
                continue
            for ei, effect in enumerate(block.get("effects", [])):
                slot = (bi, ei)
                if slot in applied:
                    continue
                if not _eval(effect.get("subTrigger"), panel, ctx):
                    continue
                multiplier = ctx.stacks if effect.get("perStack") else 1
                panel.add(
                    effect["stat"],
                    float(effect["value"]) * max(1, multiplier),
                    effect.get("unit", "pct"),
                )
                touched.append(effect["stat"])
                applied.add(slot)
                progressed = True
        if not progressed:
            break

    return touched
