"""Rich-text helpers for the in-game markup found in the dataset.

Descriptions embed ``<color=#RRGGBB>text</color>``, ``<IconMap:Icon_Normal>``
tags and ``[招式名]`` brackets. The frontend wants a list of segments so it can
colour them itself, so we parse into ``{type, text}`` runs and keep a plain
string alongside for search.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_COLOR = re.compile(r"<color=(#[0-9A-Fa-f]{6,8})>(.*?)</color>", re.S)
_ICON = re.compile(r"<IconMap:([A-Za-z0-9_]+)>")
_ANY_TAG = re.compile(r"<[^>]+>")

ICON_LABELS: dict[str, str] = {
    "Icon_Normal": "普通攻击",
    "Icon_Special": "特殊技",
    "Icon_SpecialReady": "强化特殊技",
    "Icon_Evade": "闪避",
    "Icon_EvadeEx": "极限闪避",
    "Icon_QTE": "连携技",
    "Icon_UltimateReady": "终结技",
    "Icon_Switch": "切换",
    "Icon_Item": "道具",
    "Icon_Attack": "攻击",
}


@dataclass
class Segment:
    type: str  # text | color | icon | skill
    text: str
    color: str | None = None


def strip_markup(text: str | None) -> str:
    if not text:
        return ""

    def _icon(m: re.Match) -> str:
        return ICON_LABELS.get(m.group(1), "")

    text = _COLOR.sub(lambda m: m.group(2), text or "")
    text = _ICON.sub(_icon, text)
    text = _ANY_TAG.sub("", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def parse_rich(text: str | None) -> list[Segment]:
    """Split a description into typed segments."""
    if not text:
        return []
    segs: list[Segment] = []
    pos = 0
    token = re.compile(r"<color=(#[0-9A-Fa-f]{6,8})>(.*?)</color>|<IconMap:([A-Za-z0-9_]+)>|<([^>]+)>", re.S)
    for m in token.finditer(text):
        if m.start() > pos:
            segs.extend(_plain(text[pos:m.start()]))
        if m.group(1):
            inner = strip_markup(m.group(2))
            if inner:
                segs.append(Segment("color", inner, m.group(1)))
        elif m.group(3):
            label = ICON_LABELS.get(m.group(3), m.group(3))
            segs.append(Segment("icon", label))
        else:
            # Unknown tag: drop, but keep its position
            pass
        pos = m.end()
    if pos < len(text):
        segs.extend(_plain(text[pos:]))
    return segs


def _plain(text: str) -> list[Segment]:
    out: list[Segment] = []
    for part in re.split(r"(\[[^\]]+\])", text):
        if not part:
            continue
        if part.startswith("[") and part.endswith("]"):
            out.append(Segment("skill", part[1:-1]))
        else:
            out.append(Segment("text", part))
    return out


def plain(text: str | None) -> str:
    return strip_markup(text)
