# NOTICE

## Trademark and affiliation

"Zenless Zone Zero", "绝区零" and all related names, characters, artwork and
game data are trademarks and copyrights of miHoYo / HoYoverse.

zzzforge is an unofficial, non-commercial fan project. It is **not**
affiliated with, endorsed by, or sponsored by miHoYo / HoYoverse.

## Game data is not distributed here

This repository contains source code and one transcribed ruleset
(`src/zzzforge/data/disc-sets.json`). It does **not** contain character,
W-engine, drive-disc stat tables, or monster data.

`tools/fetch_dataset.py` downloads from a third-party mirror at the user's
request; the mirror is not operated by this project. Users are responsible for
complying with the game's terms of service and their local law when obtaining
data.

The `raw` string in each disc set is the in-game Chinese description, kept
solely so a reviewer can verify that the structured rule matches the source.
It is quoted for the purpose of verification and attribution.

## Upstream work this project relies on

| Project | License | What we take |
|---|---|---|
| [frzyc/genshin-optimizer](https://github.com/frzyc/genshin-optimizer) | MIT | Damage formula conventions (`data/common/dmg.ts`), W-engine growth model (`stats/src/wengine.ts`), stat tag naming |
| [nanoka.cc](https://zzz.nanoka.cc) | — | Public data mirror used by the fetch tool (data itself © miHoYo) |
| [Escartem/AnimeStudio](https://github.com/Escartem/AnimeStudio) | MIT | Reference for `mhy1` container descrambling, should a local dump be used |
| NGA《绝区零数据机制导论 2.0》(tid=44468012) | — | Community reference text for the anomaly / disorder zone layout |

## Upstream work consulted but not copied

Several ZZZ calculators publish useful **numbers** under GPL-3.0 or with no
license at all. Constants and mathematical relationships are facts and are not
protected by copyright, but their *code expression* is. Where those projects
were used, only factual values were read and independently re-expressed:

- `czy20010112/zzz-disc-optimizer` (no license) — defence-zone conventions
- `h-void/zzz-dmg-calculator` (GPL-3.0) — anomaly multipliers used as a cross-check target; nothing copied
- `ZSim-Dev/ZSim` (GPL-3.0) — combat-state modelling, read only
- `seriaati/hakushin-py` (GPL-3.0) — endpoint URL shape, which is a functional fact; client code not reused

If you believe something here is misattributed, open an issue and it will be
corrected or removed.

## Verification method

Two independent checks back the numbers:

1. **Formula parity** with `frzyc/genshin-optimizer`'s ZZZ module (MIT), read
   line by line; defence zone, penetration ordering and W-engine growth match
   term for term.
2. **Panel round-trip**: all 62 agents at Lv60 re-derive to an integer within
   ±0.5 from `base + growth × 59 + promotion`. Any missing term breaks this
   immediately, which makes it a meaningful regression gate rather than a
   cosmetic assertion.
