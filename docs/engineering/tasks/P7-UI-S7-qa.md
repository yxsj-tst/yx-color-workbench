# P7-UI-S7 QA

- 版本：QA 对象 tip `43d4ef194dd13dd71e86213035cd7964d5d45f15`（`43d4ef1`）。含独立 review 文档提交；实现 tip 为 `ec885d69e93c73f1cae8bfbfa53996729fb0bf52`（`ec885d6`）。PR #35 OPEN。base `origin/main` `cf650bbf60bf63003b5a970c63535ff00942724f`。
- 环境：本机 Windows；GPU `NVIDIA GeForce RTX 5060 Ti`；portable OBS 30；2026-12-05。QA 开始前 `obs64` 未运行。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-ui-s7-obs-module-load`；review `cursor-review.p7-ui-s7-obs-module-load.r35`；本 QA `cursor-qa.p7-ui-s7-obs-module-load.q35`；independence=`independent`。不是作者，也不是独立 reviewer。未改 `product/` / `tools/` 代码，未 merge，未发 PR 签收评论。审查证据 `P7-UI-S7-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `dd3e0f3b904b68f7eba63f851a3ebe1eb7bf88134098cbec6e2d05537e1486b6`），本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | scrub Qt 后 portable OBS 加载 S4P 模块，`module_ready` + ≥1 frame | `python tools/run_s4p_obs_producer.py 30` exit 0：`module_ready=true`，`frame_count=1`，`qt_scrub=true`，`qt_qpa_platform=windows`，`collection_unchanged=true`。原始输出 `P7-UI-S7-qa-obs-producer-run.txt`。runner 改写作者摘要 `work_dir` / `session_token`；已自备份还原入库 `P7-UI-S7-obs-producer-summary.json`。 | pass |
| AC-02 | consumer 打开 OBS 共享纹理，`bytes>0`；摘要诚实 | 同上 producer run：`consume.status=pass`，320×180，`bytes=230400`，`marker_ok=false`（`obs_scene_pixels` 说明），runner 级 `obs_producer=true`、`shared_texture_wired=false`。 | pass |
| AC-03 | UI/bridge 消费 live mapping；claims 诚实；`isolation_pass=false` | `python tools/run_s4p_obs_ui_live.py 30` exit 0：`shared_texture_obs_producer=true`，`shared_texture_wired=true`，`isolation_pass=false`，`ui_snapshot.source=obs`，320×180，`has_pixels=true`。输出 `P7-UI-S7-qa-obs-ui-live-run.txt`。作者 `P7-UI-S7-obs-ui-live-summary.json` 的 `work_dir` / token 因复跑变化，已还原。 | pass |
| AC-04 | 无 `contracts/`；单测绿；crossproc stand-in 回归 pass | `git diff cf650bb...43d4ef1 --name-only` 无 `contracts/`。`python -B -m unittest discover -s product/tests -q` → `Ran 176 tests in 1.097s` / `OK`。`python tools/run_s4p_crossproc_dxgi.py` exit 0：`marker_ok=true`，`cwbp_decode_ok=true`，`flags=1`，`short_edge=0`，`obs_producer=false`（`P7-UI-S7-qa-crossproc-run.txt`）；`P7-UI-S6-crossproc-dxgi-summary.json` 复跑后已还原作者版。 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：stand-in crossproc 仍 pass 且要求 `marker_ok`；OBS live 路径 `marker_ok=false` 不阻断 consume。`isolation_pass` 在 ui_live claims 与摘要中均为 false。OBS 30 隔离 runner 终止后 collection 未变。
- 未测及原因/缺陷关联：未跑 OBS **33**（任务与作者仅 30）。未跑 F01–F05、客户安装/签名。现场 OBS 输出不入库作者摘要 JSON（仅 QA 侧 `P7-UI-S7-qa-*-run.txt`）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。不构成 `isolation_pass`、F01–F05 或合并/发布授权。
- 负责人验收/部署授权另行记录：未授权。