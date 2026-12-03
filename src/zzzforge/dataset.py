"""Dataset access layer.

The repository intentionally ships **no** game data. Game numbers are the
property of the publisher; everyone fetches their own copy with
``tools/fetch_dataset.py`` (or points ``--data-dir`` at an existing dump).

Expected layout, matching the public nanoka mirror::

    <root>/
        character.json          # index: {id: {zh, en, codename, ...}}
        weapon.json
        equipment.json
        bangboo.json
        monster.json
        detail/
            character/<id>.json # full record incl. stats / skills / promotions
            weapon/<id>.json
            ...

Any mirror with this shape works. Only ``detail/<kind>/<id>.json`` records are
read for computation; the top-level ``*.json`` files are used purely as a
name -> id index.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

KINDS = ("character", "weapon", "equipment", "bangboo", "monster")


from .errors import ZzzForgeError


class DatasetError(ZzzForgeError, RuntimeError):
    """Raised when the shipped data cannot satisfy the request."""


def resolve_data_dir(explicit: str | os.PathLike | None = None) -> Path:
    """Locate the dataset root.

    Order: explicit argument -> ``$ZZZFORGE_DATA`` -> ``./data/nanoka``
    -> ``~/.zzzforge/dataset``.
    """
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env = os.environ.get("ZZZFORGE_DATA")
    if env:
        candidates.append(Path(env).expanduser())
    candidates.append(Path.cwd() / "data" / "nanoka")
    candidates.append(Path.home() / ".zzzforge" / "dataset")

    for c in candidates:
        if (c / "character.json").is_file() and (c / "detail").is_dir():
            return c.resolve()

    tried = "\n".join(f"  - {c}" for c in candidates)
    raise DatasetError(
        "no dataset found. Tried:\n"
        f"{tried}\n\n"
        "Fetch one with:\n"
        "  python tools/fetch_dataset.py --out <dir>\n"
        "or point at an existing dump with --data-dir / $ZZZFORGE_DATA."
    )


_DISC_SETS: dict[str, dict] | None = None


def load_disc_sets() -> dict[str, dict]:
    """The 30 transcribed drive-disc rules that ship with the package.

    Independent of any external dataset, so it works before data is fetched.
    """
    global _DISC_SETS
    if _DISC_SETS is None:
        path = Path(__file__).parent / "data" / "disc-sets.json"
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        from .validate import validate_disc_sets
        _DISC_SETS = validate_disc_sets(doc, "disc-sets.json")
    return _DISC_SETS


class Dataset:
    """Lazy-loading, caching view over a dataset directory."""

    def __init__(self, root: str | os.PathLike):
        self.root = Path(root)
        self.detail_dir = self.root / "detail"
        self._cache: dict[Path, object] = {}

    # -- low level ---------------------------------------------------
    def _load(self, path: Path):
        if path not in self._cache:
            if not path.is_file():
                raise DatasetError(f"missing dataset file: {path}")
            with open(path, encoding="utf-8") as fh:
                self._cache[path] = json.load(fh)
        return self._cache[path]

    def index(self, kind: str) -> dict:
        return self._load(self.root / f"{kind}.json")

    def detail(self, kind: str, entity_id: str) -> dict:
        return self._load(self.detail_dir / kind / f"{entity_id}.json")

    # -- lookup ------------------------------------------------------
    def find(self, kind: str, key: str) -> dict:
        """Resolve an entity by numeric id, Chinese name, English name or codename."""
        index = self.index(kind)
        token = str(key).strip()
        if token in index:
            return self.detail(kind, token)

        low = token.lower()
        for entity_id, meta in index.items():
            names = (meta.get("zh") or "", meta.get("en") or "", meta.get("codename") or "")
            if any(n and n.lower() == low for n in names):
                return self.detail(kind, entity_id)

        sample = ", ".join(
            f"{k}:{v.get('zh') or v.get('en')}" for k, v in list(index.items())[:8]
        )
        raise DatasetError(f"{kind} not found: {key}\n  try: {sample}")

    def character(self, key: str) -> dict:
        return self.find("character", key)

    def weapon(self, key: str) -> dict:
        return self.find("weapon", key)

    def monster(self, key: str) -> dict:
        return self.find("monster", key)

    # -- bundled rules ----------------------------------------------
    def disc_sets(self) -> dict[str, dict]:
        """Drive-disc set rules shipped with the package (our own transcription)."""
        return load_disc_sets()

    # -- convenience -------------------------------------------------
    def names(self, kind: str) -> list[str]:
        return [m.get("zh") or m.get("en") or k for k, m in self.index(kind).items()]
