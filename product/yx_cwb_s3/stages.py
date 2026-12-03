"""Frozen SOP stages for the workbench shell (docs/110 §3)."""

from __future__ import annotations

from dataclasses import dataclass

from .protocol import ProtocolError, require


@dataclass(frozen=True)
class Stage:
    id: int
    name: str
    title: str
    kind: str


# Order and kinds align with docs/110 and the P5 walkthrough prototype.
STAGES: tuple[Stage, ...] = (
    Stage(0, "接单对接", "确认负责人与调试范围", "record"),
    Stage(1, "设备摸底", "设备与能力说明", "device"),
    Stage(2, "相机与机位", "记录相机/构图（外部）", "record"),
    Stage(3, "灯光布局", "灯光检查与外部待办", "lights"),
    Stage(4, "联动复核", "相机与灯光联动", "record"),
    Stage(5, "OBS 信号", "确认输入解释与中性起点", "signal"),
    Stage(6, "OBS 调色", "一级校正与输出限幅", "grade"),
    Stage(7, "伴侣协同", "直播伴侣外部复核记录", "companion"),
    Stage(8, "验收交付", "客户验收与备份（备份 UI → P6）", "accept"),
)

_BY_ID = {stage.id: stage for stage in STAGES}
GRADE_STAGE_ID = 6


def get_stage(stage_id: int) -> Stage:
    require(type(stage_id) is int, "stage_id must be int")
    stage = _BY_ID.get(stage_id)
    if stage is None:
        raise ProtocolError("unknown stage_id")
    return stage


def stage_ids() -> tuple[int, ...]:
    return tuple(stage.id for stage in STAGES)
