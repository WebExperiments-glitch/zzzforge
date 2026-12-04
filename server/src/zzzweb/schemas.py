"""Request / response models for the HTTP API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .build import BuildSpec, DiscSpec


class SubStatIn(BaseModel):
    stat: str
    rolls: int = Field(default=1, ge=1, le=6)


class DiscIn(BaseModel):
    id: str | None = None
    slot: int = Field(ge=1, le=6)
    set: str | None = None
    rarity: Literal["S", "A", "B"] = "S"
    level: int = 15
    main: str | None = None
    subs: list[SubStatIn] = Field(default_factory=list)

    def to_spec(self) -> DiscSpec:
        return DiscSpec(id=self.id, slot=self.slot, set=self.set, rarity=self.rarity,
                        level=self.level, main=self.main,
                        subs=[{"stat": s.stat, "rolls": s.rolls} for s in self.subs])


class WEngineIn(BaseModel):
    id: str
    level: int = Field(default=60, ge=1, le=60)
    phase: int = Field(default=1, ge=1, le=5)


class EnemyIn(BaseModel):
    preset: str | None = None
    monster: str | None = None
    instance: str | None = None
    level: int | None = Field(default=None, ge=1, le=100)
    defence: float | None = None
    res: float | None = None
    stun: float | None = None
    stunned: bool | None = None


class BuildIn(BaseModel):
    character: str
    level: int = Field(default=60, ge=1, le=60)
    wengine: WEngineIn | None = None
    discs: list[DiscIn] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    stacks: int = Field(default=1, ge=1, le=10)
    set_stacks: dict[str, int] = Field(default_factory=dict)
    enemy: EnemyIn = Field(default_factory=lambda: EnemyIn(preset="boss60weak"))
    skill_mv: float = Field(default=100.0, ge=0)
    crit_mode: Literal["avg", "crit", "nonCrit", "doubleCrit"] = "avg"
    extra_dmg_bonus: float = Field(default=0.0, description="fraction, 0.1 == +10%")
    skill_level: int | None = None
    skill_ref: str | None = None
    core_bonus: bool = True
    skill_type: str | None = Field(default=None, max_length=16)
    stun_ratio: float | None = Field(default=None, ge=0)
    anomaly_element: str | None = Field(default=None, max_length=16)
    disorder_element: str | None = Field(default=None, max_length=16)
    anom_seconds: float = Field(default=0.0, ge=0, le=30)

    def to_spec(self) -> BuildSpec:
        return BuildSpec(
            character=self.character, level=self.level,
            wengine=self.wengine.id if self.wengine else None,
            wengine_level=self.wengine.level if self.wengine else 60,
            wengine_phase=self.wengine.phase if self.wengine else 1,
            discs=[d.to_spec() for d in self.discs],
            flags=list(self.flags), stacks=self.stacks, set_stacks=dict(self.set_stacks),
            enemy=self.enemy.model_dump(exclude_none=True),
            skill_mv=self.skill_mv, crit_mode=self.crit_mode,
            extra_dmg_bonus=self.extra_dmg_bonus,
            skill_level=self.skill_level, skill_ref=self.skill_ref,
            core_bonus=self.core_bonus, skill_type=self.skill_type,
            stun_ratio=self.stun_ratio, anomaly_element=self.anomaly_element,
            disorder_element=self.disorder_element, anom_seconds=self.anom_seconds,
        )


class CalcIn(BuildIn):
    pass


class OptimizeIn(BaseModel):
    build: BuildIn
    target_sets: list[str] = Field(default_factory=list, max_length=2)
    locked: dict[str, str] = Field(default_factory=dict)
    top_n: int = Field(default=10, ge=1, le=50)
    per_slot: int = Field(default=5, ge=1, le=8)
    inventory: list[DiscIn] = Field(default_factory=list)


class GachaProxyIn(BaseModel):
    url: str
    gacha_types: list[int] = Field(default_factory=lambda: [2001, 3001, 5001, 1001])
    lang: str = "zh-cn"
    max_pages: int = Field(default=200, ge=1, le=2000)
    size: int = Field(default=20, ge=1, le=20)
    analyze: bool = True


class ArmorerIn(BaseModel):
    """锋御资源账本入参。毁伤次数同时决定愿火与烬痕里毁伤那一份。"""

    maims: int = Field(default=3, ge=0, le=99)
    key_damage: float = Field(default=0.0, ge=0)
    maim_damage: float = Field(default=0.0, ge=0)
    other_damage: float = Field(default=0.0, ge=0)
    team_bonus: bool = True
    entry_wishfire: bool = True
    followup_of: float | None = Field(default=None, ge=0)


class GachaAnalyzeIn(BaseModel):
    """已合并到本地的抽卡记录，按频段分组。只做统计，不触网。"""

    banners: dict[str, list[dict]] = Field(default_factory=dict)
