#!/usr/bin/env python3
"""Extract a private SDR field-scenario board from user-recorded OBS outputs."""

from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "review" / "sdr-field-scenario-manifest.json"
OUTPUT = ROOT / "review" / "intake" / "private" / "sdr-field-scenario-board-v0"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_frame(source: Path, timestamp: float, output: Path) -> None:
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{timestamp:.3f}", "-i", str(source),
        "-frames:v", "1", "-vf", "scale=540:-2:flags=lanczos",
        "-compression_level", "4", str(output),
    ]
    completed = subprocess.run(command, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"ffmpeg_failed:{source.name}:{timestamp}")


def render_html(manifest: dict, assets: list[dict]) -> str:
    cards = []
    for asset in assets:
        coverage = " · ".join(html.escape(item) for item in asset["coverage"])
        cards.append(
            f'<article><img src="{html.escape(asset["path"])}" alt="{html.escape(asset["id"])}">'
            f'<h2>{html.escape(asset["id"])}</h2>'
            f'<p>{html.escape(asset["source"])} · {asset["timestamp_seconds"]:.3f}s</p>'
            f'<p class="coverage">{coverage}</p></article>'
        )
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>YX SDR 现场场景验证板 v0</title><style>
:root{color-scheme:dark;font-family:Segoe UI,Microsoft YaHei,sans-serif;background:#171717;color:#eee}
body{margin:0;padding:28px;max-width:1500px;margin-inline:auto}h1{font-size:26px;margin:0 0 8px}header p{color:#aaa;margin:6px 0}
.warning{color:#f2c879}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:18px;margin-top:24px}
article{background:#242424;border:1px solid #3a3a3a;border-radius:8px;overflow:hidden}img{display:block;width:100%;height:auto;background:#111}
h2{font-size:17px;margin:12px 14px 4px}article p{margin:4px 14px 12px;color:#bbb;font-size:13px}.coverage{color:#91b8d0}
</style></head><body><header><h1>YX SDR 现场场景验证板 v0</h1>
<p>来源：用户录制的 OBS SDR Rec.709 输出；用于检验中性起点、调整余量和伪影，不规定固定人物效果。</p>
<p class="warning">私有审定材料：不要提交、转发或用聊天软件二次压缩。</p></header><main class="grid">""" + "".join(cards) + "</main></body></html>"


def main() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    source_root = Path(manifest["source_directory"])
    OUTPUT.mkdir(parents=True, exist_ok=True)
    assets = []
    for frame in manifest["frames"]:
        source = source_root / frame["source"]
        if not source.is_file():
            raise FileNotFoundError(f"missing_source:{source}")
        output = OUTPUT / f"{frame['id']}.png"
        extract_frame(source, frame["timestamp_seconds"], output)
        assets.append({
            **frame,
            "path": output.name,
            "sha256": sha256(output),
        })
    private_manifest = {
        "schema": "yx-color-workbench.sdr-field-scenario-board-assets.v0",
        "privacy": "private_gitignored",
        "source_signal": manifest["signal_boundary"],
        "assets": assets,
    }
    (OUTPUT / "asset-manifest.json").write_text(json.dumps(private_manifest, indent=2) + "\n", encoding="utf-8")
    (OUTPUT / "index.html").write_text(render_html(manifest, assets), encoding="utf-8")
    print(f"sdr_field_scenario_board: frames={len(assets)}, sources={len({item['source'] for item in assets})}")
    print(f"output_directory={OUTPUT}")
    print(f"viewer={OUTPUT / 'index.html'}")
    print("board_status=private_generated_field_evaluation_pending")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

