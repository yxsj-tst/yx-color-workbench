# P7-UI-S5 共享纹理门禁 + 本机 DXGI 预览（非 OBS 产端）

状态：merged

- 用户/问题与可观察目标：在 UI-S4 C 区会话之上落地 S4T 句柄门禁，并在本机跑 DXGI 同进程 shared-handle 往返；C 区可见纹理态与探针像素。OBS 滤镜产端不在本刀。
- 范围与非目标：
  - 范围：`product/yx_cwb_s4t/`、`product/yx_cwb_ui/texture_path.py`、bridge/window C 区、DXGI 探针工具、UI/S4T 单测、任务卡/README、本机证据摘要。
  - 非目标：OBS 共享纹理产端、跨进程 OBS→UI、`shared_texture_wired=true`、`isolation_pass`、改 `contracts/`。
- 产品Gate/授权依据：ADR 0007；docs/113；负责人「共享纹理/真机预览」；Plan UI-S5。
- 风险：本机 DXGI pass ≠ OBS 通路；claims 必须拆分 gate / local_dxgi / wired。
- BA/交互/接口设计与异常、状态owner：
  - `SharedTextureGate` 单消费者；publish/bind/retire；稳定 unavailable reason。
  - Local DXGI 探针写入 gitignore 目录；摘要 JSON 入库。
  - C 区显示 tex status + 可选 QImage；失败 keep unavailable。
- AC-01：门禁单测覆盖 publish/bind/retire/负例；不依赖 GPU。
- AC-02：本机 DXGI 往返 exit 0 + pixel_match；摘要 `P7-UI-S5-dxgi-roundtrip-summary.json`。
- AC-03：C 区可见纹理态；claims `shared_texture_gate_wired=true`、`shared_texture_local_dxgi` 随探针、`shared_texture_wired=false`。
- AC-04：无 `contracts/`；产品测试绿。
- 依赖与待拍板项：下一刀 OBS 滤镜共享纹理产端（另授权）后才可标 `shared_texture_wired`。
- 分支/Issue/PR：`codex/p7-ui-s5-shared-texture-gate` · https://github.com/yxsj-tst/yx-color-workbench/pull/31
- 作者测试与原始输出：`docs/engineering/tasks/P7-UI-S5-verification.txt`（S4T **6** / UI **31** / 全产品 **171** OK；portable exit 0；本机 DXGI pass on RTX 5060 Ti）
- 独立review：reviewed（P7-UI-S5-independent-review.md；evidence P7-UI-S5-review.json；cursor-review.p7-ui-s5-shared-texture-gate.r31；tip `b496fa9`；open_findings=0）。
- QA记录/版本/结论：QA pass（P7-UI-S5-qa.md；evidence P7-UI-S5-qa.json；cursor-qa.p7-ui-s5-shared-texture-gate.q31；S4T **6** / UI **31** / 全产品 **171** OK；open_findings=0）。
- 合并/发布授权：已合并 PR #31 → `main`（`e0b6a09`，2026-12-04）；不构成 OBS 共享纹理产端 / shared_texture_wired / isolation_pass
- 未验证项与交接：无 OBS 产端；F01–F05 仍 not_run；`isolation_pass` 仍 false。
