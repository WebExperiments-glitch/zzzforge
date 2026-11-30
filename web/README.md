# zzzforge-web

React 18 + TypeScript + Tailwind + Framer Motion client for the ZZZ Forge
damage calculator. PWA-installable on Windows / macOS / Android / iOS.

## Pages

| Route | Page |
|---|---|
| `/` | home, library stats, recent calculations |
| `/calc` | damage calculator with the zone breakdown |
| `/optimize` | drive-disc inventory optimizer |
| `/codex` | agents / W-engines / disc sets / bangboo / enemies |
| `/profile` | public player lookup by UID (Enka) |
| `/official` | 米游社 QR login + full-roster graduation diagnosis |
| `/team`, `/gacha`, `/settings` | team builder, gacha log, preferences |

## Develop

```bash
pnpm install
pnpm dev          # Vite on 5173, /api proxied to the FastAPI service
pnpm typecheck
pnpm build
```

`vite.config.ts` allows the reverse-proxy host so a built client can be served
behind the hosted domain.

## Privacy

The account-checkup page logs in with a 米游社 QR code. The resulting cookie is
held in React state only — not localStorage, not sessionStorage, not sent to
any third party. Manual cookie entry is a collapsed fallback for when the QR
route changes.

## Version

Semantic Versioning: `0.3.0-rc.1`.

MIT — see [LICENSE](LICENSE).
