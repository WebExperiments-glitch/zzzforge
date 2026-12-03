"""Load-time checks for the data files the engine ships.

The rules are data, not code, so a typo in `disc-sets.json` used to surface much
later as a `KeyError` in the middle of a damage calculation. These checks run once
at load and name the file, the entry and the field, so the failure points at the
line that is actually wrong.

Deliberately shallow: structure and units only. Whether a number is *correct* is
what the raw text and the conformance fixtures are for.
"""

from __future__ import annotations

from .dataset import DatasetError

UNITS = {"pct", "points", "flat"}
CONDITION_KINDS = {"always", "stacks", "flag"}


def _fail(path: str, entry: str, problem: str) -> None:
    raise DatasetError(f"{path}: {entry}: {problem}")


def _check_effects(path: str, entry: str, effects, where: str) -> None:
    if effects is None:
        return
    if not isinstance(effects, list):
        _fail(path, entry, f"{where}.effects must be a list")
    for index, effect in enumerate(effects):
        if not isinstance(effect, dict):
            _fail(path, entry, f"{where}.effects[{index}] must be an object")
        if not effect.get("stat"):
            _fail(path, entry, f"{where}.effects[{index}] missing stat")
        if "value" not in effect and "values" not in effect:
            _fail(path, entry, f"{where}.effects[{index}] missing value/values")
        if effect.get("unit") not in UNITS:
            _fail(path, entry, f"{where}.effects[{index}].unit {effect.get('unit')!r} not in {sorted(UNITS)}")


def validate_disc_sets(doc: dict, path: str = "disc-sets.json") -> dict[str, dict]:
    """Return key -> rule, after checking structure."""
    sets = doc.get("sets")
    if not isinstance(sets, list) or not sets:
        raise DatasetError(f"{path}: no 'sets' array")
    out: dict[str, dict] = {}
    for rule in sets:
        if not isinstance(rule, dict) or not rule.get("key"):
            _fail(path, repr(rule)[:40], "missing key")
        key = rule["key"]
        if key in out:
            _fail(path, key, "duplicate key")
        if "id" not in rule:
            _fail(path, key, "missing id")
        for part in ("set2", "set4"):
            block = rule.get(part)
            if block is None:
                continue
            if not isinstance(block.get("conditions", []), list):
                _fail(path, key, f"{part}.conditions must be a list")
            for cond in block.get("conditions", []):
                if not isinstance(cond, dict) or not cond.get("kind"):
                    _fail(path, key, f"{part} has a condition without kind")
            _check_effects(path, key, block.get("effects"), part)
        out[key] = rule
    return out


def validate_wengine_talents(doc: dict, path: str = "wengine-talents.json") -> dict[str, dict]:
    """Return id -> entry, after checking structure."""
    items = doc.get("items")
    if not isinstance(items, dict) or not items:
        raise DatasetError(f"{path}: no 'items' object")
    for weapon_id, entry in items.items():
        if not isinstance(entry, dict):
            _fail(path, weapon_id, "entry must be an object")
        if not entry.get("name"):
            _fail(path, weapon_id, "missing name")
        _check_effects(path, weapon_id, entry.get("effects"), "effects")
        for index, block in enumerate(entry.get("conditional") or []):
            when = str(block.get("when") or "")
            if not (when in CONDITION_KINDS
                    or when.startswith("stack_at:")
                    or when.startswith("flag:")):
                _fail(path, weapon_id, f"conditional[{index}].when {when!r} is not a known form")
            if when.startswith("stack_at:") and not when.split(":", 1)[1].isdigit():
                _fail(path, weapon_id, f"conditional[{index}].when {when!r} needs a number")
            effects = block.get("effects")
            _check_effects(path, weapon_id, effects, f"conditional[{index}]")
            for effect in effects or []:
                values = effect.get("values")
                if not isinstance(values, list) or len(values) != 5:
                    _fail(path, weapon_id,
                          f"conditional[{index}].{effect.get('stat')} needs 5 refinement values")
    return items
