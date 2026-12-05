# P7-UI-S7 OBS 模块实际加载 + UI live 消费

状态：ready_for_review

- 用户/问题与可观察目标：修 portable OBS 在 Cursor/agent 环境下无法启动（Qt platform）的问题，使 S4P 模块进入 `module_ready` 并发布 CWBP+DXGI；C 区可消费 OBS 映射像素。诚实升级 `shared_texture_obs_producer` / `shared_texture_wired`；`isolation_pass` 仍 false。
- 范围与非目标：
  - 范围：OBS 启动环境清洗（QT_*）、`run_s4p_obs_producer`、consumer 状态语义、UI texture/bridge claims、本机证据、单测、任务卡/README。
  - 非目标：F01–F05 isolation_pass、客户安装/签名、改 `contracts/`、改 docs/113 flag 语义。
- 产品Gate/授权依据：ADR 0007；UI-S6 交接；负责人「按你建议的来」。
- 风险：环境 QT_QPA_PLATFORM=offscreen 会阻断 OBS；OBS 场景像素无 stand-in marker；wired 仅当 OBS→UI 像素通路成立。
- AC-01：scrub Qt 后 portable OBS 加载 `s4p-obs-shared-producer.dll` 且 feed `module_ready` + ≥1 frame。
- AC-02：consumer 打开 OBS 共享纹理，bytes>0；摘要诚实记录。
- AC-03：UI/bridge 可消费 live mapping；`shared_texture_obs_producer=true` 仅在 live 路径；`shared_texture_wired` 仅当 obs_producer∧pixels；`isolation_pass=false`。
- AC-04：无 `contracts/`；产品单测绿；crossproc stand-in 回归仍 pass。
- 分支/Issue/PR：`codex/p7-ui-s7-obs-module-load`
- 作者测试与原始输出：
  - `python tools/run_s4p_obs_producer.py 30` → status=pass，module_ready=true，frame_count=1，consume.status=pass，bytes=230400，marker_ok=false，obs_producer=true；证据 `docs/engineering/evidence/P7-UI-S7-obs-producer-summary.json`
  - `python tools/run_s4p_obs_ui_live.py 30` → status=pass，shared_texture_wired=true，shared_texture_obs_producer=true，isolation_pass=false；证据 `docs/engineering/evidence/P7-UI-S7-obs-ui-live-summary.json`
  - `python tools/run_s4p_crossproc_dxgi.py` → stand-in status=pass，marker_ok=true
  - `python -m unittest discover -s product/tests -q` → 176 tests OK
- 独立review：`cursor-review.p7-ui-s7-obs-module-load.r35`；对象 tip `ec885d6`；结论 **reviewed** / **pass**（open_findings=0）；`docs/engineering/tasks/P7-UI-S7-independent-review.md`、`docs/engineering/evidence/P7-UI-S7-review.json`
- QA记录/版本/结论：独立 QA `cursor-qa.p7-ui-s7-obs-module-load.q35`；对象 tip 含 review 文档；结论 **pass**（open_findings=0）；`docs/engineering/tasks/P7-UI-S7-qa.md`、`docs/engineering/evidence/P7-UI-S7-qa.json`
- 合并/发布授权：未授权
- 未验证项与交接：F01–F05；客户安装；OBS 33 未在本刀复跑（仅 30）。
