#!/usr/bin/env python3
"""Download a Zenless Zone Zero dataset for zzzforge.

zzzforge ships no game data. This script pulls a public mirror into the layout
described in ``zzzforge.dataset``. Nothing is written anywhere except ``--out``.

    python tools/fetch_dataset.py --out data/nanoka
    python tools/fetch_dataset.py --out data/nanoka --version 3.3 --lang zh

Rerunning is safe: existing detail files are skipped, so an interrupted run
resumes instead of restarting.

Data source
-----------
Default mirror is ``static.nanoka.cc``, which took over from ``hakush.in``
after it shut down in early 2026. The URL scheme was derived from the public
``seriaati/hakushin-py`` client (GPL-3.0) — only the *endpoint shape* is reused,
which is a fact, not an expressive work. Point ``--base`` at any mirror that
serves the same JSON layout.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

DEFAULT_BASE = "https://static.nanoka.cc"
KINDS = ("character", "weapon", "equipment", "bangboo", "monster")
USER_AGENT = "zzzforge-fetch/0.1 (+https://github.com/WebExperiments-glitch/zzzforge)"


def _get(url: str, retries: int = 3, timeout: int = 30) -> bytes:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as exc:  # noqa: PERF203
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last}") from last


def _get_json(url: str) -> object:
    return json.loads(_get(url).decode("utf-8"))


def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def resolve_version(base: str, requested: str | None) -> str:
    if requested:
        return requested
    try:
        manifest = _get_json(f"{base}/manifest.json")
        entry = manifest["zzz"]
        newest = entry.get("new")
        if isinstance(newest, dict):
            for value in newest.values():
                if isinstance(value, str) and value:
                    return value
        available = entry.get("available") or []
        if available:
            return available[-1]
    except Exception as exc:  # noqa: BLE001 - best effort, fall through
        print(f"  ! could not read manifest ({exc}); falling back to 3.3", file=sys.stderr)
    return "3.3"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="download a ZZZ dataset")
    parser.add_argument("--out", required=True, type=Path, help="dataset root to create")
    parser.add_argument("--base", default=DEFAULT_BASE, help="mirror base URL")
    parser.add_argument("--version", default=None, help="data version, e.g. 3.3")
    parser.add_argument("--lang", default="zh", help="detail language segment (zh / en)")
    parser.add_argument("--kinds", default=",".join(KINDS), help="comma separated subset")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args(argv)

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    version = resolve_version(args.base, args.version)
    print(f"mirror   {args.base}")
    print(f"version  {version}")
    print(f"language {args.lang}")
    print(f"target   {out.resolve()}")
    print()

    # Record what was fetched, so the service can report the real data version
    # instead of guessing from a manifest that may lag behind.
    (out / "VERSION").write_text(version + "
", encoding="utf-8")

    total_written = total_skipped = total_failed = 0

    for kind in [k.strip() for k in args.kinds.split(",") if k.strip()]:
        index_url = f"{args.base}/zzz/{version}/{kind}.json"
        try:
            index = _get_json(index_url)
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {kind}: index unavailable ({exc})")
            continue
        _write(out / f"{kind}.json", index)
        ids = list(index.keys())
        print(f"  {kind:<12} index {len(ids):>4} entries")

        jobs = []
        for entity_id in ids:
            dest = out / "detail" / kind / f"{entity_id}.json"
            if dest.is_file() and dest.stat().st_size > 0:
                total_skipped += 1
                continue
            jobs.append((entity_id, dest))

        if not jobs:
            continue

        written = failed = 0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                pool.submit(
                    _get_json,
                    f"{args.base}/zzz/{version}/{args.lang}/{kind}/{entity_id}.json",
                ): (entity_id, dest)
                for entity_id, dest in jobs
            }
            for future in as_completed(futures):
                entity_id, dest = futures[future]
                try:
                    _write(dest, future.result())
                    written += 1
                except Exception as exc:  # noqa: BLE001
                    failed += 1
                    print(f"  ! {kind}/{entity_id}: {exc}", file=sys.stderr)
        total_written += written
        total_failed += failed
        print(f"                downloaded {written}, failed {failed}")

    print()
    print(f"done: {total_written} new, {total_skipped} already present, {total_failed} failed")
    if total_failed:
        print("rerun the same command to retry only the missing files", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
