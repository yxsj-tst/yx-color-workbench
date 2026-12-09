"""Push a baked .cube into an OBS source's LUT filter over obs-websocket.

Protocol: obs-websocket v5 (OBS 28+).  The caller supplies an existing cube;
this module never starts OBS and never changes unrelated filters.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import json
from pathlib import Path

try:
    import websocket
except ImportError:  # pragma: no cover - packaging guard
    websocket = None

LUT_FILTER_KIND = "clut_filter"
LUT_FILTER_NAME = "YX 调色 LUT"
DEFAULT_TIMEOUT = 10.0


class ObsPushError(RuntimeError):
    """OBS is unreachable or the requested filter cannot be updated."""


class ObsAuthRequired(ObsPushError):
    """OBS answered the handshake but requires a WebSocket password."""


def obs_auth(password: str, salt: str, challenge: str) -> str:
    secret = base64.b64encode(
        hashlib.sha256((password + salt).encode("utf-8")).digest()
    ).decode("ascii")
    return base64.b64encode(
        hashlib.sha256((secret + challenge).encode("utf-8")).digest()
    ).decode("ascii")


def _default_connect(host: str, port: int, timeout: float):
    if websocket is None:  # pragma: no cover - packaging guard
        raise ObsPushError("缺少 websocket-client，无法连接 OBS")
    try:
        return websocket.create_connection(f"ws://{host}:{port}", timeout=timeout)
    except Exception as error:
        raise ObsPushError(f"无法连接 OBS WebSocket {host}:{port}：{error}") from error


class _Session:
    def __init__(self, ws, timeout: float) -> None:
        self._ws = ws
        self._timeout = timeout
        self._next_id = 0

    def request(self, request_type: str, data: dict | None = None) -> dict:
        self._next_id += 1
        request_id = str(self._next_id)
        payload = {
            "op": 6,
            "d": {"requestType": request_type, "requestId": request_id},
        }
        if data:
            payload["d"]["requestData"] = data
        self._ws.send(json.dumps(payload))
        while True:
            message = json.loads(self._ws.recv())
            if message.get("op") == 9:
                # RequestBatchResponse: this session never sends batches; skip it.
                continue
            event = message.get("d", {})
            if message.get("op") != 7 or event.get("requestId") != request_id:
                continue
            status = event.get("requestStatus")
            if isinstance(status, dict) and status.get("result") is False:
                comment = str(status.get("comment") or "OBS 请求失败")
                code = status.get("code")
                suffix = f"（code {code}）" if code is not None else ""
                raise ObsPushError(f"OBS 拒绝请求 {request_type}：{comment}{suffix}")
            return event

    def close(self) -> None:
        try:
            self._ws.close()
        except Exception:
            pass


def _identify(ws, password: str) -> dict:
    try:
        hello = json.loads(ws.recv())
    except Exception as error:
        raise ObsPushError(f"OBS WebSocket 握手失败：{error}") from error
    if hello.get("op") != 0:
        raise ObsPushError("OBS WebSocket 握手异常")
    authentication = hello.get("d", {}).get("authentication")
    identify = {"rpcVersion": 1}
    if authentication:
        if not password:
            raise ObsAuthRequired("OBS 启用了鉴权，请填写 WebSocket 密码")
        identify["authentication"] = obs_auth(
            password,
            str(authentication.get("salt", "")),
            str(authentication.get("challenge", "")),
        )
    ws.send(json.dumps({"op": 1, "d": identify}))
    try:
        identified = json.loads(ws.recv())
    except Exception as error:
        raise ObsPushError(f"OBS WebSocket 鉴权失败：{error}") from error
    if identified.get("op") != 2:
        raise ObsPushError("OBS WebSocket 鉴权失败")
    return hello.get("d", {})


def list_inputs(session: _Session) -> list[dict]:
    response = session.request("GetInputList")
    return list(response.get("responseData", {}).get("inputs", []))


def list_filters(session: _Session, source_name: str) -> list[dict]:
    response = session.request("GetSourceFilterList", {"sourceName": source_name})
    return list(response.get("responseData", {}).get("filters", []))


def choose_filter(filters: list[dict], wanted_name: str | None = None) -> dict | None:
    if wanted_name:
        for entry in filters:
            if entry.get("filterName") == wanted_name:
                return entry
        return None
    for entry in filters:
        if entry.get("filterKind") == LUT_FILTER_KIND:
            return entry
    return None


def list_lut_targets(
    *,
    host: str = "127.0.0.1",
    port: int = 4455,
    password: str = "",
    timeout: float = DEFAULT_TIMEOUT,
    connect=None,
) -> list[dict]:
    """List OBS inputs that already have a LUT filter, as source/filter pairs."""
    connector = connect or _default_connect
    ws = connector(host, int(port), float(timeout))
    session = _Session(ws, float(timeout))
    targets: list[dict] = []
    try:
        _identify(ws, password)
        for candidate in list_inputs(session):
            source = str(candidate.get("inputName", ""))
            if not source:
                continue
            for entry in list_filters(session, source):
                if entry.get("filterKind") == LUT_FILTER_KIND:
                    targets.append(
                        {
                            "source": source,
                            "filter": entry.get("filterName", ""),
                            "enabled": bool(entry.get("filterEnabled", True)),
                        }
                    )
    finally:
        session.close()
    return targets


def probe_obs(
    *,
    host: str = "127.0.0.1",
    port: int = 4455,
    password: str = "",
    timeout: float = DEFAULT_TIMEOUT,
    connect=None,
) -> dict:
    """Connect to OBS and return versions plus every source and LUT target."""
    connector = connect or _default_connect
    ws = connector(host, int(port), float(timeout))
    session = _Session(ws, float(timeout))
    targets: list[dict] = []
    sources: list[dict] = []
    try:
        hello = _identify(ws, password)
        version = session.request("GetVersion").get("responseData", {})
        for candidate in list_inputs(session):
            source = str(candidate.get("inputName", ""))
            if not source:
                continue
            clut: dict | None = None
            for entry in list_filters(session, source):
                if entry.get("filterKind") == LUT_FILTER_KIND:
                    if clut is None:
                        clut = entry
                    targets.append(
                        {
                            "source": source,
                            "filter": entry.get("filterName", ""),
                            "enabled": bool(entry.get("filterEnabled", True)),
                        }
                    )
            sources.append(
                {
                    "source": source,
                    "kind": str(candidate.get("inputKind", "")),
                    "filter": str(clut.get("filterName", "")) if clut else "",
                    "enabled": bool(clut.get("filterEnabled", True)) if clut else False,
                }
            )
    finally:
        session.close()
    return {
        "obs_version": str(version.get("obsVersion", "")),
        "websocket_version": str(
            version.get("obsWebSocketVersion", hello.get("obsWebSocketVersion", ""))
        ),
        "rpc_version": version.get("rpcVersion"),
        "targets": targets,
        "sources": sources,
    }


DEFAULT_SCAN_PORTS = tuple(range(4455, 4462))


def _config_ports(paths: list[Path] | None = None) -> list[int]:
    candidates = paths
    if candidates is None:
        appdata = os.environ.get("APPDATA", "")
        candidates = [
            Path(appdata) / "obs-studio" / "global.ini",
            Path(appdata) / "obs-studio" / "plugin_config" / "obs-websocket" / "config.json",
        ]
    ports: list[int] = []
    for path in candidates:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        match = re.search(r'"?server_port"?\s*[:=]\s*(\d{2,5})', text, re.IGNORECASE)
        if not match:
            match = re.search(r"ServerPort\s*=\s*(\d{2,5})", text)
        if match:
            port = int(match.group(1))
            if 1 <= port <= 65535:
                ports.append(port)
    return ports


def detect_obs_port(
    *,
    host: str = "127.0.0.1",
    password: str = "",
    ports: list[int] | None = None,
    timeout: float = 1.0,
    probe=None,
    config_paths: list[Path] | None = None,
) -> dict:
    """Find the OBS WebSocket port: config first, then 4455..4461."""
    prober = probe or probe_obs
    candidates = list(ports) if ports is not None else _config_ports(config_paths) + list(DEFAULT_SCAN_PORTS)
    seen: set[int] = set()
    for port in candidates:
        if port in seen:
            continue
        seen.add(port)
        try:
            result = prober(host=host, port=int(port), password=password, timeout=timeout)
        except ObsAuthRequired as error:
            return {"port": int(port), "probe": None, "requires_password": True, "error": str(error)}
        except ObsPushError:
            continue
        return {"port": int(port), "probe": result, "requires_password": False}
    raise ObsPushError("未检测到 OBS WebSocket，请确认 OBS 已启动且服务器已开启")


def push_lut_to_obs(
    cube_path: str | Path,
    *,
    host: str = "127.0.0.1",
    port: int = 4455,
    password: str = "",
    source_name: str | None = None,
    filter_name: str | None = None,
    create_filter: bool = True,
    timeout: float = DEFAULT_TIMEOUT,
    connect=None,
) -> dict:
    """Set an OBS LUT filter's image path to ``cube_path``; returns the target.

    When ``source_name`` names a source without an OBS "Apply LUT" filter and
    ``create_filter`` is true (the default), one is created first.  Calls that
    do not name a source keep the previous behaviour: pick an existing filter
    and never modify the scene.
    """
    cube = Path(cube_path)
    if not cube.is_file() or cube.stat().st_size <= 0:
        raise ObsPushError(f"LUT 文件不存在或为空：{cube}")
    connector = connect or _default_connect
    ws = connector(host, int(port), float(timeout))
    session = _Session(ws, float(timeout))
    try:
        hello = _identify(ws, password)
        candidates = (
            [{"inputName": source_name}] if source_name else list_inputs(session)
        )
        for candidate in candidates:
            name = str(candidate.get("inputName", ""))
            if not name:
                continue
            filters = list_filters(session, name)
            chosen = choose_filter(filters, filter_name)
            if chosen is None:
                # The caller named a filter that is gone: reuse any Apply LUT
                # filter already on this source instead of stacking a second.
                chosen = choose_filter(filters, None)
            if chosen is None:
                if not (source_name and create_filter):
                    continue
                wanted = filter_name or LUT_FILTER_NAME
                taken = {str(entry.get("filterName", "")) for entry in filters}
                new_name = wanted
                suffix = 2
                while new_name in taken:
                    new_name = f"{wanted} {suffix}"
                    suffix += 1
                session.request(
                    "CreateSourceFilter",
                    {
                        "sourceName": name,
                        "filterName": new_name,
                        "filterKind": LUT_FILTER_KIND,
                        "filterSettings": {
                            "image_path": str(cube),
                            "clut_amount": 1.0,
                        },
                    },
                )
                return {
                    "source": name,
                    "filter": new_name,
                    "filter_kind": LUT_FILTER_KIND,
                    "cube": str(cube),
                    "websocket_version": hello.get("obsWebSocketVersion", ""),
                    "created": True,
                }
            session.request(
                "SetSourceFilterSettings",
                {
                    "sourceName": name,
                    "filterName": chosen["filterName"],
                    "filterSettings": {
                        "image_path": str(cube),
                        "clut_amount": 1.0,
                    },
                },
            )
            return {
                "source": name,
                "filter": chosen["filterName"],
                "filter_kind": chosen.get("filterKind"),
                "cube": str(cube),
                "websocket_version": hello.get("obsWebSocketVersion", ""),
                "created": False,
            }
    finally:
        session.close()
    if source_name:
        if not create_filter:
            raise ObsPushError(
                f"源 {source_name} 上没有找到 LUT 滤镜（先给源添加『应用 LUT』）"
            )
        raise ObsPushError(f"源 {source_name} 上没有找到可写入的 LUT 滤镜")
    raise ObsPushError("OBS 里没有找到任何“应用 LUT”滤镜，请先给源添加")


__all__ = [
    "DEFAULT_TIMEOUT",
    "LUT_FILTER_KIND",
    "LUT_FILTER_NAME",
    "ObsAuthRequired",
    "ObsPushError",
    "detect_obs_port",
    "choose_filter",
    "list_filters",
    "list_inputs",
    "list_lut_targets",
    "obs_auth",
    "probe_obs",
    "push_lut_to_obs",
]
