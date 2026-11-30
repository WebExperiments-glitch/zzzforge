# zzzweb

FastAPI HTTP layer for [zzzforge](https://github.com/WebExperiments-glitch/zzzforge).
Everything user-facing in this repo sits on top of the engine — damage math,
panel growth and disc rules are **not** reimplemented here.

```
React client  --HTTP-->  zzzweb  --import-->  zzzforge
                             |
                             +-- data/nanoka (fetched, never committed)
```

## APIs

| Route | What it does |
|---|---|
| `GET /api/health` | version, data version, entry counts |
| `GET /api/meta` | stat tables, elements, enemies, conditions |
| `GET /api/characters`, `/api/weapons`, `/api/discs`, `/api/bangboo`, `/api/monsters` | catalogue + detail |
| `POST /api/calc` | damage with the full zone breakdown |
| `POST /api/optimize` | disc inventory search, reusing the same damage kernel |
| `GET /api/profile/{uid}` | Enka public showcase by UID |
| `POST /api/login/qr`, `/api/login/qr/status` | 米游社 QR login, cookie kept in memory only |
| `POST /api/official/roles`, `/api/official/profile` | full owned roster + graduation diagnosis |
| `GET /api/img/{name}?w=` | image proxy with disk cache and on-demand thumbnails |

## Run

```bash
pip install -e .
python -m zzzweb --port 8000 --data-dir /path/to/dataset --web-dist /path/to/web/dist
```

For the hosted build, the parent project's `deploy/` directory contains a
single-port entry point that bundles engine, server, client and dataset.

## Privacy

米游社 cookies arrive in request bodies only. They are never written to disk,
never logged, and QR sessions expire after five minutes. The public UID route
needs no credentials at all.

## Version

Semantic Versioning: `0.3.0-rc.1`. See the root project README for the release policy.

MIT — see [LICENSE](LICENSE).
