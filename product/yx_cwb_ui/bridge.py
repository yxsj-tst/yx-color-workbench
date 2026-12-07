"""UI bridge over WorkbenchShell + S2 + S1 write path + S4 preview + S4T texture."""

from __future__ import annotations

import copy

from yx_cwb_s1.write_gate import WriteGateInput
from yx_cwb_s2.grade_state import (
    content_hash,
    neutral_grade_state_v1,
    neutral_grade_state_v2,
    neutral_grade_state_v3,
    neutral_grade_state_v4,
    neutral_grade_state_v5,
    neutral_grade_state_v6,
    neutral_grade_state_v7,
    neutral_grade_state_v8,
    neutral_grade_state_v9,
    neutral_grade_state_v10,
    neutral_grade_state_v11,
    neutral_grade_state_v12,
    neutral_grade_state_v13,
    neutral_grade_state_v14,
    neutral_grade_state_v15,
    neutral_grade_state_v16,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_s3.shell import WorkbenchShell

from .protocol import ProtocolError, as_bool, require
from .preview_session import UiPreviewSession
from .runtime_path import RuntimeWritePath, gate_rejected_grade_submit
from .s1_path import UiWritePath
from .texture_path import UiTexturePath

_PRIMARY_KEYS = frozenset(
    {"exposure_ev", "wb_temp_offset", "contrast", "saturation"}
)
_INPUT_KEYS = frozenset({"black", "white", "gamma", "gain"})
_OUTPUT_KEYS = frozenset({"black", "white", "softclip"})
_CDL_VECTOR_KEYS = frozenset({"slope", "offset", "power"})


class WorkbenchUiBridge:
    """Thin adapter so widgets never own grade/bind/preview rules."""

    def __init__(
        self,
        shell: WorkbenchShell | None = None,
        grade_state: dict | None = None,
        write_path: UiWritePath | RuntimeWritePath | None = None,
        preview_session: UiPreviewSession | None = None,
        texture_path: UiTexturePath | None = None,
    ) -> None:
        self._shell = shell if shell is not None else WorkbenchShell()
        raw = neutral_grade_state_v16() if grade_state is None else grade_state
        self._grade = validate_grade_state(raw)
        self._path = write_path if write_path is not None else UiWritePath()
        self._preview = (
            preview_session if preview_session is not None else UiPreviewSession()
        )
        self._texture = texture_path if texture_path is not None else UiTexturePath()
        self._last_commit: dict | None = None
        self._history: list[dict] = []
        self._future: list[dict] = []
        self._preview_clock_ms: int = 0

    @property
    def shell(self) -> WorkbenchShell:
        return self._shell

    @property
    def preview_session(self) -> UiPreviewSession:
        return self._preview

    @property
    def texture_path(self) -> UiTexturePath:
        return self._texture

    def snapshot(self) -> dict:
        return self._shell.snapshot()

    def select_stage(self, stage_id: int) -> dict:
        require(type(stage_id) is int, "stage_id must be int")
        self._shell.select_stage(stage_id)
        return self.snapshot()

    def set_connection(self, *, connected: bool) -> dict:
        self._shell.set_connection(connected=as_bool(connected, label="connected"))
        self._sync_shell_frame_flag()
        return self.snapshot()

    def set_target(self, *, confirmed: bool, ambiguous: bool = False) -> dict:
        self._shell.set_target(
            confirmed=as_bool(confirmed, label="confirmed"),
            ambiguous=as_bool(ambiguous, label="ambiguous"),
        )
        return self.snapshot()

    def set_signal_confirmed(self, confirmed: bool) -> dict:
        self._shell.set_signal_confirmed(as_bool(confirmed, label="confirmed"))
        return self.snapshot()

    def set_preview_mode(self, mode: str) -> dict:
        require(mode in ("raw", "graded"), "preview_mode must be raw|graded")
        self._shell.set_preview_mode(mode)
        self._preview.apply_mode(mode)
        return self.snapshot()

    def set_has_frame(self, has_frame: bool) -> dict:
        """Legacy shell flag; prefer open_preview_session for C-region truth."""
        self._shell.set_has_frame(as_bool(has_frame, label="has_frame"))
        return self.snapshot()

    def _preview_mode(self) -> str:
        return str(self.snapshot()["preview"]["mode"])

    def _advance_clock(self, now_ms: int | None) -> int:
        if now_ms is None:
            self._preview_clock_ms += 1
            return self._preview_clock_ms
        self._preview_clock_ms = int(now_ms)
        return self._preview_clock_ms

    def _apply_shell_frame(self, *, connected: bool, want_live: bool) -> None:
        if not connected:
            return
        snap = self.snapshot()
        have_live = snap["preview"]["status"] == "live"
        if have_live == want_live:
            return
        try:
            self._shell.set_has_frame(want_live)
        except ProtocolError:
            pass

    def _sync_shell_frame_flag(self) -> None:
        snap = self.snapshot()
        preview = self._preview.snapshot(
            now_ms=self._preview_clock_ms, mode=self._preview_mode()
        )
        self._apply_shell_frame(
            connected=bool(snap["connected"]),
            want_live=preview["status"] == "live",
        )

    def preview_snapshot(self, *, now_ms: int | None = None) -> dict:
        tick = self._advance_clock(now_ms) if now_ms is not None else self._preview_clock_ms
        mode = self._preview_mode()
        shell = self.snapshot()
        s4 = self._preview.snapshot(now_ms=tick, mode=mode)
        if not shell["connected"]:
            out = {
                **s4,
                "mode": mode,
                "status": "unavailable",
                "reason": "disconnected",
                "has_frame": False,
                "shell_preview": shell["preview"],
                "source": "s4_session",
            }
            self._apply_shell_frame(connected=False, want_live=False)
            return out
        self._apply_shell_frame(connected=True, want_live=s4["status"] == "live")
        shell = self.snapshot()
        return {**s4, "mode": mode, "shell_preview": shell["preview"], "source": "s4_session"}

    def open_preview_session(
        self,
        *,
        now_ms: int | None = None,
        with_frame: bool = True,
    ) -> dict:
        tick = self._advance_clock(now_ms)
        out = self._preview.open(
            mode=self._preview_mode(),
            now_ms=tick,
            with_frame=with_frame,
        )
        self._sync_shell_frame_flag()
        return self.preview_snapshot(now_ms=tick)

    def reconnect_preview_session(
        self,
        *,
        now_ms: int | None = None,
        with_frame: bool = True,
    ) -> dict:
        tick = self._advance_clock(now_ms)
        self._preview.reconnect(
            mode=self._preview_mode(),
            now_ms=tick,
            with_frame=with_frame,
        )
        self._sync_shell_frame_flag()
        return self.preview_snapshot(now_ms=tick)

    def tick_preview_heartbeat(
        self,
        *,
        now_ms: int | None = None,
        producer_alive: bool = True,
        bump_frame: bool = False,
    ) -> dict:
        if now_ms is None:
            tick = self._preview_clock_ms + max(
                1, int(self._preview.heartbeat_timeout_ms // 4)
            )
            self._preview_clock_ms = tick
        else:
            tick = self._advance_clock(now_ms)
        self._preview.tick_heartbeat(
            now_ms=tick,
            producer_alive=producer_alive,
            bump_frame=bump_frame,
        )
        self._sync_shell_frame_flag()
        return self.preview_snapshot(now_ms=tick)

    def close_preview_session(self) -> dict:
        self._texture.clear()
        self._preview.close()
        self._sync_shell_frame_flag()
        return self.preview_snapshot()

    def texture_snapshot(self) -> dict:
        return self._texture.snapshot()

    def bind_mock_texture(self) -> dict:
        preview = self.preview_snapshot()
        token = preview.get("session_token")
        if not isinstance(token, int) or preview.get("status") != "live":
            raise ProtocolError("mock texture requires live S4 session")
        self._texture.publish_mock(session_token=token)
        return self.texture_snapshot()

    def run_local_dxgi_probe(self, *, width: int = 64, height: int = 36) -> dict:
        preview = self.preview_snapshot()
        token = preview.get("session_token")
        if not isinstance(token, int) or not preview.get("session_open"):
            raise ProtocolError("DXGI probe requires open S4 session")
        # Prefer connected+live for display path; still allow probe while session open.
        return self._texture.run_local_dxgi_probe(
            session_token=token, width=width, height=height
        )

    def run_crossproc_consume(
        self,
        *,
        width: int = 64,
        height: int = 36,
        start_standin_producer: bool = True,
        require_marker: bool | None = None,
        mark_obs_live: bool = False,
    ) -> dict:
        preview = self.preview_snapshot()
        token = preview.get("session_token")
        if not isinstance(token, int) or not preview.get("session_open"):
            raise ProtocolError("crossproc consume requires open S4 session")
        return self._texture.run_crossproc_consume(
            session_token=token,
            width=width,
            height=height,
            start_standin_producer=start_standin_producer,
            require_marker=require_marker,
            mark_obs_live=mark_obs_live,
        )

    def run_obs_mapping_consume(self) -> dict:
        """Consume already-published OBS CWBP mapping (no stand-in producer)."""
        return self.run_crossproc_consume(
            start_standin_producer=False,
            require_marker=False,
            mark_obs_live=True,
        )

    def texture_pixels_bgra8(self) -> tuple[bytes, int, int] | None:
        return self._texture.pixels_bgra8

    def _grade_editable(self) -> bool:
        return bool(self.snapshot()["panel"]["shows_grade_controls"])

    def _write_gate_input(self) -> WriteGateInput:
        snap = self.snapshot()
        return WriteGateInput(
            connected=bool(snap["connected"]),
            target_confirmed=bool(snap["target_confirmed"]),
            signal_confirmed=bool(snap["signal_confirmed"]),
            grading_stage_active=bool(
                snap["current_stage_id"] == 6 and snap["panel"]["kind"] == "grade"
            ),
            ambiguous_target=bool(snap["ambiguous_target"]),
        )

    def _require_grade_editable(self) -> None:
        if not self._grade_editable():
            raise ProtocolError("grade edits require OBS 调色 stage")

    def grade_snapshot(self) -> dict:
        state = validate_grade_state(self._grade)
        write = self.snapshot()["can_write_obs"]
        last = copy.deepcopy(self._last_commit)
        committed = bool(last is not None and last.get("outcome") == "accepted")
        reason = (
            last["reason"]
            if last is not None and isinstance(last.get("reason"), str)
            else ("obs_commit_not_attempted" if write["allowed"] else write["reason"])
        )
        return {
            "state": copy.deepcopy(state),
            "content_hash": content_hash(state),
            "editable": self._grade_editable(),
            "obs_commit_allowed": bool(write["allowed"]),
            "obs_committed": committed,
            "obs_commit_reason": reason,
            "last_commit": last,
            "can_undo": bool(self._history),
            "can_redo": bool(self._future),
        }

    def reset_grade(self) -> dict:
        self._require_grade_editable()
        return self._commit(neutral_grade_state_v16(revision=0))

    def update_primary_wheel(self, x: float, y: float) -> dict:
        self._require_grade_editable()
        require(-1.0 <= float(x) <= 1.0 and -1.0 <= float(y) <= 1.0, "wheel out of range")
        draft = copy.deepcopy(self._grade)
        draft["primary"]["wb_temp_offset"] = max(-1.0, min(1.0, float(x) * 0.5))
        draft["primary"]["exposure_ev"] = max(-8.0, min(8.0, float(y) * 2.0))
        return self._commit(draft)

    def update_primary(self, **fields: float) -> dict:
        self._require_grade_editable()
        require(len(fields) > 0, "primary fields required")
        require(set(fields) <= _PRIMARY_KEYS, "unknown primary field")
        draft = copy.deepcopy(self._grade)
        for key, value in fields.items():
            require(isinstance(value, (int, float)) and type(value) is not bool, f"{key} must be number")
            draft["primary"][key] = float(value)
        return self._commit(draft)

    def update_cdl_saturation(self, value: float) -> dict:
        self._require_grade_editable()
        require(type(value) is float, "cdl.saturation must be float")
        draft = copy.deepcopy(self._grade)
        draft["cdl"]["saturation"] = value
        return self._commit(draft)

    def _default_node_secondary(self) -> dict:
        return {
            "enabled": False,
            "name": "节点二级",
            "qualifier": {
                "hue_center": 0.0,
                "hue_width": 180.0,
                "sat_range": [0.0, 1.0],
                "luma_range": [0.0, 1.0],
                "softness": 0.2,
            },
            "window": {
                "enabled": True,
                "left": 0.25,
                "right": 0.75,
                "top": 0.25,
                "bottom": 0.75,
                "feather": 0.2,
            },
            "adjust": {"exposure_ev": 0.0, "saturation": 1.0, "hue_shift": 0.0},
        }

    def set_graph_node_secondary_layer(self, node_id: int, layer: dict) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        node = next((item for item in draft["graph"]["nodes"] if item["id"] == node_id), None)
        if node is None or node["type"] != 1:
            raise ProtocolError("node is not a grade node")
        node["grade"]["secondary"] = copy.deepcopy(layer)
        return self._commit(draft)

    def set_graph_node_secondary(self, node_id: int, enabled: bool) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        node = next((item for item in draft["graph"]["nodes"] if item["id"] == node_id), None)
        if node is None or node["type"] != 1:
            raise ProtocolError("node is not a grade node")
        layer = node["grade"].get("secondary")
        if layer is None:
            if not enabled:
                return self.grade_snapshot()
            layer = self._default_node_secondary()
            node["grade"]["secondary"] = layer
        layer["enabled"] = as_bool(enabled, label="enabled")
        return self._commit(draft)

    def update_graph_node_secondary(self, node_id: int, field: str, value: float) -> dict:
        self._require_grade_editable()
        require(field in ("exposure_ev", "saturation"), "unknown node secondary field")
        draft = copy.deepcopy(self._grade)
        node = next((item for item in draft["graph"]["nodes"] if item["id"] == node_id), None)
        if node is None or node["type"] != 1:
            raise ProtocolError("node is not a grade node")
        layer = node["grade"].get("secondary")
        if layer is None:
            raise ProtocolError("node has no secondary layer")
        layer["adjust"][field] = float(value)
        return self._commit(draft)

    def update_color_warper_enabled(self, enabled: bool) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        draft["color_warper"]["enabled"] = as_bool(enabled, label="enabled")
        return self._commit(draft)

    def update_color_warper_amount(self, amount: float) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        draft["color_warper"]["amount"] = float(amount)
        return self._commit(draft)

    def update_color_warper_anchor(
        self, ring_index: int, anchor_index: int, field: str, value: float
    ) -> dict:
        self._require_grade_editable()
        require(type(ring_index) is int and 0 <= ring_index < 3, "warper ring out of range")
        require(type(anchor_index) is int and 0 <= anchor_index < 6, "warper anchor out of range")
        require(field in ("hue_shift", "sat_scale"), "unknown warper field")
        draft = copy.deepcopy(self._grade)
        draft["color_warper"]["rings"][ring_index][field][anchor_index] = float(value)
        return self._commit(draft)

    def update_chroma_luma_enabled(self, enabled: bool) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        draft["chroma_luma"]["enabled"] = as_bool(enabled, label="enabled")
        return self._commit(draft)

    def update_chroma_luma_value(self, component: str, index: int, value: float) -> dict:
        self._require_grade_editable()
        require(component in ("cb", "cr", "luma"), "unknown chroma-luma component")
        require(type(index) is int and 0 <= index < 16, "chroma-luma index out of range")
        draft = copy.deepcopy(self._grade)
        draft["chroma_luma"][component][index] = float(value)
        return self._commit(draft)

    def update_hue_curve_enabled(self, enabled: bool) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        draft["hue_curve"]["enabled"] = as_bool(enabled, label="enabled")
        return self._commit(draft)

    def update_hue_curve_shift(self, index: int, value: float) -> dict:
        self._require_grade_editable()
        require(type(index) is int and 0 <= index < 5, "hue curve index out of range")
        draft = copy.deepcopy(self._grade)
        draft["hue_curve"]["shifts"][index] = float(value)
        return self._commit(draft)

    def update_hdr_zones(self, *, enabled=None, peak_nits=None, protect=None) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        if enabled is not None:
            draft["hdr_zones"]["enabled"] = as_bool(enabled, label="enabled")
        if peak_nits is not None:
            draft["hdr_zones"]["peak_nits"] = float(peak_nits)
        if protect is not None:
            draft["hdr_zones"]["protect"] = as_bool(protect, label="protect")
        return self._commit(draft)

    def update_hdr_zone(self, index: int, field: str, value: float) -> dict:
        self._require_grade_editable()
        require(type(index) is int and 0 <= index < 6, "hdr zone index out of range")
        require(field in ("exposure", "saturation"), "unknown hdr zone field")
        draft = copy.deepcopy(self._grade)
        draft["hdr_zones"][field][index] = float(value)
        return self._commit(draft)

    def update_graph_enabled(self, enabled: bool) -> dict:
        self._require_grade_editable()
        require(type(enabled) is bool, "enabled must be bool")
        draft = copy.deepcopy(self._grade)
        draft["graph"]["enabled"] = enabled
        return self._commit(draft)

    def add_graph_grade_node(self, name: str = "调色", branch: int | None = None) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        graph = draft["graph"]
        if len(graph["nodes"]) >= 9:
            raise ProtocolError("graph supports at most 9 nodes")
        graph["enabled"] = True
        new_id = max(node["id"] for node in graph["nodes"]) + 1
        node = {
            "id": new_id,
            "type": 1,
            "name": str(name)[:32] or "调色",
            "enabled": True,
            "mix": 1.0,
            "grade": {},
        }
        mixes = [item for item in graph["nodes"] if item["type"] == 2]
        if mixes:
            require(branch in (0, 1), "parallel graph needs branch 0 or 1")
            mix = mixes[0]
            incoming = next(
                edge
                for edge in graph["edges"]
                if edge["to"] == mix["id"] and edge["toPort"] == branch
            )
            previous = incoming["from"]
            graph["edges"] = [edge for edge in graph["edges"] if edge is not incoming]
            graph["edges"].append({"from": previous, "to": new_id, "fromPort": 0, "toPort": 0})
            graph["edges"].append({"from": new_id, "to": mix["id"], "fromPort": 0, "toPort": branch})
        else:
            output = next(item for item in graph["nodes"] if item["type"] == 5)
            previous_edge = next(edge for edge in graph["edges"] if edge["to"] == output["id"])
            graph["edges"] = [edge for edge in graph["edges"] if edge is not previous_edge]
            graph["edges"].append({"from": previous_edge["from"], "to": new_id, "fromPort": 0, "toPort": 0})
            graph["edges"].append({"from": new_id, "to": output["id"], "fromPort": 0, "toPort": 0})
        graph["nodes"].append(node)
        return self._commit(draft)

    def remove_graph_grade_node(self, node_id: int) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        graph = draft["graph"]
        target = next((node for node in graph["nodes"] if node["id"] == node_id), None)
        if target is None or target["type"] != 1:
            raise ProtocolError("node is not a grade node")
        incoming = next(edge for edge in graph["edges"] if edge["to"] == node_id)
        outgoing = next(edge for edge in graph["edges"] if edge["from"] == node_id)
        graph["edges"] = [
            edge for edge in graph["edges"] if edge not in (incoming, outgoing)
        ]
        graph["edges"].append(
            {
                "from": incoming["from"],
                "to": outgoing["to"],
                "fromPort": 0,
                "toPort": outgoing["toPort"],
            }
        )
        graph["nodes"] = [node for node in graph["nodes"] if node["id"] != node_id]
        if not any(node["type"] == 1 for node in graph["nodes"]):
            graph["enabled"] = False
        return self._commit(draft)

    def make_parallel_graph(self) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        graph = draft["graph"]
        if any(node["type"] == 2 for node in graph["nodes"]):
            return self.grade_snapshot()
        input_node = next(node for node in graph["nodes"] if node["type"] == 0)
        output_node = next(node for node in graph["nodes"] if node["type"] == 5)
        by_id = {node["id"]: node for node in graph["nodes"]}
        outgoing = {edge["from"]: edge["to"] for edge in graph["edges"]}
        chain = []
        current = input_node["id"]
        while current in outgoing:
            current = outgoing[current]
            if current == output_node["id"]:
                break
            chain.append(by_id[current])
        grades = [node for node in chain if node["type"] == 1]
        next_id = max(node["id"] for node in graph["nodes"]) + 1
        mix_id = next_id
        next_id += 1
        if not grades:
            branch_a = [
                {"id": next_id, "type": 1, "name": "支路 A", "enabled": True, "mix": 1.0, "grade": {}}
            ]
            next_id += 1
            branch_b = [
                {"id": next_id, "type": 1, "name": "支路 B", "enabled": True, "mix": 1.0, "grade": {}}
            ]
            next_id += 1
        else:
            branch_a = grades
            branch_b = [
                {"id": next_id, "type": 1, "name": "支路 B", "enabled": True, "mix": 1.0, "grade": {}}
            ]
            next_id += 1
        mix = {
            "id": mix_id,
            "type": 2,
            "name": "并行混合",
            "enabled": True,
            "mix": 0.5,
            "grade": {},
            "inputCount": 2,
        }
        nodes = [input_node] + branch_a + branch_b + [mix, output_node]
        if len(nodes) > 9:
            raise ProtocolError("graph supports at most 9 nodes")
        edges = []
        previous = input_node["id"]
        for node in branch_a:
            edges.append({"from": previous, "to": node["id"], "fromPort": 0, "toPort": 0})
            previous = node["id"]
        edges.append({"from": previous, "to": mix_id, "fromPort": 0, "toPort": 0})
        previous = input_node["id"]
        for node in branch_b:
            edges.append({"from": previous, "to": node["id"], "fromPort": 0, "toPort": 0})
            previous = node["id"]
        edges.append({"from": previous, "to": mix_id, "fromPort": 0, "toPort": 1})
        edges.append({"from": mix_id, "to": output_node["id"], "fromPort": 0, "toPort": 0})
        draft["graph"] = {"enabled": True, "nodes": nodes, "edges": edges}
        return self._commit(draft)

    def update_graph_node(self, node_id: int, field: str, value) -> dict:
        self._require_grade_editable()
        require(
            field
            in (
                "name",
                "enabled",
                "mix",
                "exposure_ev",
                "contrast",
                "saturation",
                "wb_temp_offset",
                "lut_enabled",
                "lut_slot",
                "lut_intensity",
            ),
            "unknown graph field",
        )
        draft = copy.deepcopy(self._grade)
        node = next((item for item in draft["graph"]["nodes"] if item["id"] == node_id), None)
        if node is None:
            raise ProtocolError("unknown graph node")
        if field in ("exposure_ev", "contrast", "saturation", "wb_temp_offset"):
            if node["type"] != 1:
                raise ProtocolError("node is not a grade node")
            node["grade"][field] = value
        elif field.startswith("lut_"):
            if node["type"] != 1:
                raise ProtocolError("node is not a grade node")
            spec = node["grade"].setdefault(
                "lut", {"enabled": False, "slot": 0, "intensity": 1.0}
            )
            spec[field[4:]] = value
        else:
            node[field] = value
        return self._commit(draft)

    def update_lut_domain(self, which: str, domain_min: list, domain_max: list) -> dict:
        self._require_grade_editable()
        require(which in ("personal", "style"), "unknown LUT slot")
        key = "lut" if which == "personal" else "style_lut"
        draft = copy.deepcopy(self._grade)
        draft[key]["domain_min"] = [float(value) for value in domain_min]
        draft[key]["domain_max"] = [float(value) for value in domain_max]
        return self._commit(draft)

    def update_style_lut(self, *, enabled: bool, intensity: float) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        draft["style_lut"]["enabled"] = as_bool(enabled, label="enabled")
        draft["style_lut"]["intensity"] = float(intensity)
        return self._commit(draft)

    def set_style_lut_reference(self, *, name: str, sha256: str, size: int) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        intensity = float(draft["style_lut"]["intensity"])
        draft["style_lut"].update(
            {
                "enabled": True,
                "intensity": intensity if intensity > 0.0 else 1.0,
                "name": str(name),
                "sha256": str(sha256),
                "size": int(size),
            }
        )
        return self._commit(draft)

    def update_lut(self, *, enabled: bool, intensity: float) -> dict:
        self._require_grade_editable()
        require(type(intensity) is float, "lut.intensity must be float")
        draft = copy.deepcopy(self._grade)
        draft["lut"]["enabled"] = as_bool(enabled, label="lut.enabled")
        draft["lut"]["intensity"] = intensity
        return self._commit(draft)

    def update_input(self, **fields: float) -> dict:
        self._require_grade_editable()
        require(len(fields) > 0, "input fields required")
        require(set(fields) <= _INPUT_KEYS, "unknown input field")
        draft = copy.deepcopy(self._grade)
        for key, value in fields.items():
            require(
                isinstance(value, (int, float)) and type(value) is not bool,
                f"{key} must be number",
            )
            draft["input"][key] = float(value)
        return self._commit(draft)

    def update_output(self, **fields: float) -> dict:
        self._require_grade_editable()
        require(len(fields) > 0, "output fields required")
        require(set(fields) <= _OUTPUT_KEYS, "unknown output field")
        draft = copy.deepcopy(self._grade)
        for key, value in fields.items():
            require(
                isinstance(value, (int, float)) and type(value) is not bool,
                f"{key} must be number",
            )
            draft["output"][key] = float(value)
        return self._commit(draft)

    def update_cdl_vector(self, key: str, channel: int, value: float) -> dict:
        self._require_grade_editable()
        require(key in _CDL_VECTOR_KEYS, "unknown cdl vector")
        require(type(channel) is int and 0 <= channel <= 2, "invalid cdl channel")
        require(isinstance(value, (int, float)) and type(value) is not bool, "cdl value must be number")
        draft = copy.deepcopy(self._grade)
        draft["cdl"][key][channel] = float(value)
        return self._commit(draft)
    def set_secondaries(self, layers: list) -> dict:
        self._require_grade_editable()
        require(type(layers) is list, "secondary layers must be a list")
        draft = copy.deepcopy(self._grade)
        draft["secondaries"] = copy.deepcopy(layers)
        try:
            return self._commit(draft)
        except Exception as error:
            raise ProtocolError(str(error)) from error

    def update_secondary(self, layer: dict) -> dict:
        self._require_grade_editable()
        require(type(layer) is dict, "secondary layer must be an object")
        draft = copy.deepcopy(self._grade)
        draft["secondaries"] = [copy.deepcopy(layer)]
        return self._commit(draft)

    def update_hue_sectors_enabled(self, enabled: bool) -> dict:
        self._require_grade_editable()
        require(type(enabled) is bool, "enabled must be bool")
        draft = copy.deepcopy(self._grade)
        draft["hue_sectors"]["enabled"] = enabled
        return self._commit(draft)

    def update_hue_sector(self, field: str, index: int, value: float) -> dict:
        self._require_grade_editable()
        require(field in ("hue_shift", "saturation", "luma"), "unknown hue sector field")
        require(type(index) is int and 0 <= index < 18, "hue sector index out of range")
        draft = copy.deepcopy(self._grade)
        draft["hue_sectors"][field][index] = float(value)
        return self._commit(draft)

    def update_levels(self, channel: str, field: str, value: float) -> dict:
        self._require_grade_editable()
        require(channel in ("r", "g", "b"), "unknown levels channel")
        require(field in ("in", "gamma", "out"), "unknown levels field")
        draft = copy.deepcopy(self._grade)
        draft["levels"][channel][field] = float(value)
        return self._commit(draft)

    def update_split_tone(self, field: str, value) -> dict:
        self._require_grade_editable()
        require(
            field
            in (
                "enabled",
                "shadow_hue",
                "shadow_strength",
                "highlight_hue",
                "highlight_strength",
                "balance",
            ),
            "unknown split tone field",
        )
        draft = copy.deepcopy(self._grade)
        draft["split_tone"][field] = value
        return self._commit(draft)

    def update_monochrome(self, field: str, value) -> dict:
        self._require_grade_editable()
        require(field in ("enabled", "amount"), "unknown monochrome field")
        draft = copy.deepcopy(self._grade)
        draft["monochrome"][field] = value
        return self._commit(draft)

    def update_input_range(self, range_value: str) -> dict:
        self._require_grade_editable()
        require(range_value in ("full", "limited"), "invalid input range")
        draft = copy.deepcopy(self._grade)
        draft["input"]["range"] = range_value
        return self._commit(draft)

    def update_input_profile(self, profile: str) -> dict:
        self._require_grade_editable()
        require(type(profile) is str, "profile must be a string")
        draft = copy.deepcopy(self._grade)
        draft["input"]["profile"] = profile
        return self._commit(draft)

    def update_curve(self, channel: str, points) -> dict:
        self._require_grade_editable()
        require(channel in ("master", "r", "g", "b"), "unknown curve channel")
        require(type(points) is list and 2 <= len(points) <= 17, "invalid curve points")
        draft = copy.deepcopy(self._grade)
        draft["curve"][channel] = points
        return self._commit(draft)

    def set_lut_reference(self, *, name: str, sha256: str, size: int) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        intensity = float(draft["lut"]["intensity"])
        draft["lut"].update(
            {
                "enabled": True,
                "intensity": intensity if intensity > 0.0 else 1.0,
                "name": str(name),
                "sha256": str(sha256),
                "size": int(size),
            }
        )
        return self._commit(draft)

    def clear_lut_reference(self) -> dict:
        self._require_grade_editable()
        draft = copy.deepcopy(self._grade)
        draft["lut"] = {"enabled": False, "intensity": 0.0, "name": "", "sha256": "", "size": 0}
        return self._commit(draft)

    def _commit(self, draft: dict) -> dict:
        draft = copy.deepcopy(draft)
        draft["revision"] = int(self._grade["revision"]) + 1
        new_state = validate_grade_state(draft)
        self._history.append(copy.deepcopy(self._grade))
        if len(self._history) > 200:
            del self._history[0]
        self._future.clear()
        self._grade = new_state
        return self.grade_snapshot()

    def undo_grade(self) -> dict:
        self._require_grade_editable()
        if not self._history:
            raise ProtocolError("nothing to undo")
        previous = self._history.pop()
        self._future.append(copy.deepcopy(self._grade))
        previous = copy.deepcopy(previous)
        previous["revision"] = int(self._grade["revision"]) + 1
        self._grade = validate_grade_state(previous)
        return self.grade_snapshot()

    def redo_grade(self) -> dict:
        self._require_grade_editable()
        if not self._future:
            raise ProtocolError("nothing to redo")
        nxt = self._future.pop()
        self._history.append(copy.deepcopy(self._grade))
        nxt = copy.deepcopy(nxt)
        nxt["revision"] = int(self._grade["revision"]) + 1
        self._grade = validate_grade_state(nxt)
        return self.grade_snapshot()

    def export_grade_state(self) -> dict:
        return copy.deepcopy(validate_grade_state(self._grade))

    def load_grade_state(self, state: dict) -> dict:
        self._require_grade_editable()
        try:
            upgraded = upgrade_grade_state(state)
        except Exception as error:
            raise ProtocolError(str(error)) from error
        self._last_commit = None
        return self._commit(upgraded)

    def commit_grade_to_obs(self) -> dict:
        self._path.sync_gate(self._write_gate_input())
        write = self.snapshot()["can_write_obs"]
        if not write["allowed"]:
            self._last_commit = gate_rejected_grade_submit(
                binding=self._path.binding,
                gate_reason=str(write["reason"]),
            )
            return copy.deepcopy(self._last_commit)
        state = validate_grade_state(self._grade)
        self._last_commit = self._path.submit_grade_state_hash(
            grade_state_sha256=content_hash(state),
            expected_revision=int(state["revision"]),
        )
        return copy.deepcopy(self._last_commit)

    def view_model(self) -> dict:
        """Flattened labels for A–E regions; grade from S2; preview from S4."""
        snap = self.snapshot()
        write = snap["can_write_obs"]
        panel = snap["panel"]
        stage = next(
            item for item in snap["stages"] if item["id"] == snap["current_stage_id"]
        )
        grade = self.grade_snapshot()
        preview = self.preview_snapshot()
        texture = self.texture_snapshot()
        token = preview.get("session_token")
        token_text = f"0x{token:016x}" if isinstance(token, int) else "none"
        tex_key = texture.get("handle_key")
        return {
            "window_title": "YX Color Workbench",
            "regions": list(snap["layout"]["regions"]),
            "A_top": {
                "connected": snap["connected"],
                "target_confirmed": snap["target_confirmed"],
                "signal_confirmed": snap["signal_confirmed"],
                "ambiguous_target": snap["ambiguous_target"],
                "summary": (
                    f"connected={snap['connected']} "
                    f"target={snap['target_confirmed']} "
                    f"signal={snap['signal_confirmed']} "
                    f"ambiguous={snap['ambiguous_target']}"
                ),
            },
            "B_stages": {
                "stages": list(snap["stages"]),
                "current_stage_id": snap["current_stage_id"],
            },
            "C_preview": {
                "mode": preview["mode"],
                "status": preview["status"],
                "reason": preview["reason"],
                "has_frame": bool(preview["has_frame"]),
                "session_open": bool(preview["session_open"]),
                "session_token": token,
                "session_token_text": token_text,
                "frame_seq": int(preview["frame_seq"]),
                "width": int(preview["width"]),
                "height": int(preview["height"]),
                "short_edge": int(preview["short_edge"]),
                "producer_alive": bool(preview["producer_alive"]),
                "source": "s4_session",
                "placeholder": (
                    "S4 session + S4T gate + crossproc/OBS texture path"
                    if texture.get("obs_producer")
                    else "S4 session + S4T gate + crossproc DXGI (OBS live optional)"
                ),
                "texture": {
                    "status": texture.get("status"),
                    "reason": texture.get("reason"),
                    "handle_key": tex_key,
                    "source": texture.get("source"),
                    "local_dxgi_ok": bool(texture.get("local_dxgi_ok")),
                    "crossproc_ok": bool(texture.get("crossproc_ok")),
                    "has_pixels": bool(texture.get("has_pixels")),
                    "obs_producer": bool(texture.get("obs_producer")),
                    "shared_texture_wired": bool(texture.get("shared_texture_wired")),
                },
            },
            "D_task": {
                "title": panel["title"],
                "kind": panel["kind"],
                "stage_name": stage["name"],
                "shows_grade_controls": panel["shows_grade_controls"],
                "grade": grade,
            },
            "E_footer": {
                "can_write_obs": write["allowed"],
                "write_reason": write["reason"],
                "grade_hash": grade["content_hash"][:12],
                "summary": (
                    f"write_obs={write['allowed']} reason={write['reason']} "
                    f"| stage={stage['name']} "
                    f"| grade={grade['content_hash'][:12]} "
                    f"| preview={preview['status']}/{preview['reason']} "
                    f"| tex={texture.get('status')}/{texture.get('reason')}"
                ),
            },
            "claims": {
                "obs_connected_runtime": isinstance(self._path, RuntimeWritePath)
                and bool(getattr(self._path, "connected", False)),
                "shared_texture_wired": bool(texture.get("shared_texture_wired")),
                "shared_texture_gate_wired": True,
                "shared_texture_local_dxgi": bool(texture.get("local_dxgi_ok")),
                "shared_texture_crossproc": bool(texture.get("crossproc_ok")),
                "shared_texture_obs_producer": bool(texture.get("obs_producer")),
                "preview_session_wired": True,
                "isolation_pass": False,
                "customer_install_authorized": False,
                "obs_grade_commit_wired": True,
            },
        }


__all__ = ["WorkbenchUiBridge", "ProtocolError"]
