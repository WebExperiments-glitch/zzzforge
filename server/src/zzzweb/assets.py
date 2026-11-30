"""Game asset URLs and a small on-disk caching proxy.

nanoka serves every icon as WebP under one flat prefix::

    https://static.nanoka.cc/assets/zzz/<basename>.webp

where ``<basename>`` is the file name inside the dataset's ``icon`` path
(``UI/Sprite/.../IconRole01.png`` -> ``IconRole01``). Character records expose
three useful variants: ``IconRole01`` (portrait), ``IconRoleSelect01`` (select
icon) and ``IconRoleCrop01`` (cropped portrait).
"""

from __future__ import annotations

import hashlib
import re
import threading
import urllib.request
from pathlib import Path

ASSET_PREFIX = "https://static.nanoka.cc/assets/zzz"

_SAFE = re.compile(r"^[A-Za-z0-9_\-]+$")
_lock = threading.Lock()


def basename(icon: str | None) -> str:
    """``UI/Sprite/.../IconRole01.png`` -> ``IconRole01``."""
    if not icon:
        return ""
    name = icon.replace("\\", "/").rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0] if "." in name else name


def asset_url(name: str) -> str:
    return f"{ASSET_PREFIX}/{name}.webp"


def character_image(icon: str, variant: str = "portrait") -> str:
    base = basename(icon)
    if not base:
        return ""
    if variant == "select":
        return base.replace("Role", "RoleSelect")
    if variant == "crop":
        return base.replace("Role", "RoleCrop")
    return base


class AssetCache:
    """Fetch-through cache on disk. Unknown names return ``None`` (404)."""

    def __init__(self, cache_dir: Path | None, enabled: bool = True):
        self.dir = Path(cache_dir) if cache_dir else None
        self.enabled = enabled and self.dir is not None
        if self.enabled:
            self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, name: str) -> Path:
        digest = hashlib.sha1(name.encode()).hexdigest()[:12]
        return self.dir / f"{name[:60]}_{digest}.webp"

    def _thumb_path(self, name: str, width: int) -> Path:
        digest = hashlib.sha1(name.encode()).hexdigest()[:12]
        return self.dir / f"{name[:60]}_{digest}_w{width}.webp"

    def valid_name(self, name: str) -> bool:
        return bool(name) and bool(_SAFE.match(name)) and len(name) <= 120

    def get(self, name: str) -> bytes | None:
        if not self.valid_name(name):
            return None
        path = self._path(name) if self.enabled else None
        if path and path.is_file():
            return path.read_bytes()
        url = asset_url(name)
        req = urllib.request.Request(url, headers={"User-Agent": "zzzforge/0.1 (+local asset cache)"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
        except Exception:  # noqa: BLE001 - network/404 both mean "no asset"
            return None
        if path:
            with _lock:
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(path)
        return data

    def get_thumb(self, name: str, width: int) -> bytes | None:
        """Serve a downscaled WebP.

        The source portraits are 1268x1716 and 200-700 KB each; a codex page shows
        62 of them. Downscaling to ~240 px cuts roughly an order of magnitude off
        first load. Returns ``None`` when Pillow is unavailable so callers can
        fall back to the full image rather than fail.
        """
        width = max(32, min(1024, int(width)))
        if not self.valid_name(name):
            return None

        if self.enabled:
            cached = self._thumb_path(name, width)
            if cached.is_file():
                return cached.read_bytes()

        source = self.get(name)
        if source is None:
            return None
        try:
            from io import BytesIO

            from PIL import Image
        except Exception:  # noqa: BLE001 - optional dependency
            return source

        try:
            with Image.open(BytesIO(source)) as im:
                if im.width <= width:
                    return source
                height = max(1, round(im.height * width / im.width))
                resized = im.convert("RGBA").resize((width, height), Image.LANCZOS)
                buf = BytesIO()
                resized.save(buf, format="WEBP", quality=82, method=3)
                data = buf.getvalue()
        except Exception:  # noqa: BLE001 - never fail a page over a thumbnail
            return source

        if self.enabled:
            with _lock:
                tmp = self._thumb_path(name, width).with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(self._thumb_path(name, width))
        return data
