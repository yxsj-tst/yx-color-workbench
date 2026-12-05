# P7-UI-S7 review

状态：reviewed（open_findings=0）

- 对象：PR #35 https://github.com/yxsj-tst/yx-color-workbench/pull/35，作者 tip `ec885d69e93c73f1cae8bfbfa53996729fb0bf52`（`ec885d6`）。相对 `origin/main` 单提交 `ec885d6`（`fix(ui): load OBS S4P module and wire UI live consume`）。diff 17 个路径，无 `contracts/`。
- 独立性：`implementation_context`=`cursor-author.p7-ui-s7-obs-module-load`；审查 `cursor-review.p7-ui-s7-obs-module-load.r35`；**independent**。审查者非作者。未改产品代码；未覆盖作者摘要 JSON（复跑 OBS 前后备份并还原）；未记 `isolation_pass`、F01–F05、客户安装或 `contracts/` 变更。

## AC

| AC | 结论 | 依据 |
|---|---|---|
| AC-01 Qt scrub 后 OBS 加载 S4P 模块且 `module_ready` + ≥1 frame | pass | `tools/obs_launch_env.py` 剥离 `QT_`/`QML_`/`QSG_`/`YX_` 并设 `QT_QPA_PLATFORM=windows` 与 OBS `platforms`。`run_s4p_obs_producer.py` 用 scrub 启动 portable OBS 30。本机复跑 exit 0：`module_ready=true`，`frame_count=2`，`qt_qpa_platform=windows`（输出见 `P7-UI-S7-review-obs-producer-run.txt`，未改作者 JSON）。与作者证据一致。 |
| AC-02 consumer 打开 OBS 共享纹理且 bytes>0；摘要诚实 | pass | 本机 `consume.status=pass`，`bytes=230400`，`marker_ok=false`，附 `obs_scene_pixels` 说明。`s4p_crossproc_dxgi_consumer.cpp`：`status=pass` 以 staged 像素为准，`marker_ok` 仅 stand-in。producer 摘要 `obs_producer=true` 且 `shared_texture_wired=false`（UI wired 不在此 runner 宣称）。 |
| AC-03 UI/bridge 消费 live mapping；claims 诚实 | pass | 本机复跑 `run_s4p_obs_ui_live.py 30` exit 0：`shared_texture_obs_producer=true`，`shared_texture_wired=true`，`isolation_pass=false`，`source=obs`，320×180。`texture_path.py`：`shared_texture_wired` 仅 `obs_live ∧ has_pixels ∧ crossproc_ok`；`mark_obs_live` 显式。`bridge.py` claims 硬编码 `isolation_pass=false`。`test_obs_wired_claim_needs_live_pixels` 覆盖无像素不 wired。C 区按钮 `Consume OBS mapping` → `run_obs_mapping_consume`。 |
| AC-04 无 `contracts/`；单测绿；crossproc stand-in 回归 | pass | `git diff origin/main...HEAD --name-only` 无 `contracts/`。`python -B -m unittest discover -s product/tests -q` → **176 OK**（1.100s）。`python tools/run_s4p_crossproc_dxgi.py` → exit 0，`marker_ok=true`，`cwbp_decode_ok=true`，`flags=1`，`short_edge=0`，`obs_producer=false`。复跑后已还原 `P7-UI-S6-crossproc-dxgi-summary.json`。 |

## 复跑

- `python -B -m unittest discover -s product/tests -q` → **Ran 176 tests / OK**（1.100s）。
- `python tools/run_s4p_crossproc_dxgi.py` → exit 0；stand-in `marker_ok=true`；consumer SHA 与本次构建一致（`cb36308a…`）。
- `python tools/run_s4p_obs_producer.py 30` → exit 0（审查复跑；作者 JSON 已还原）。
- `python tools/run_s4p_obs_ui_live.py 30` → exit 0（审查复跑；作者 JSON 已还原）。
- 审查前 `obs64.exe` 未运行；portable `obs64.exe` 存在。

## 实现抽查

- **需求符合性**：范围限于 Qt 清洗、OBS 隔离 runner、consumer 语义、UI live 与 claims；未动 `contracts/` 或 isolation gate。
- **正确性**：`scrub_and_bind_obs_qt` 先清 `YX_*` 再由 runner 注入 `YX_S4P_*`；OBS 终止与 collection SHA 校验与 S6 模式一致。stand-in crossproc 仍要求 `marker_ok`（`texture_path.crossproc_ok`）；OBS live 路径 `require_marker=False`。`window._on_obs_mapping` 与同文件其它按钮一样吞异常后 `refresh`，非本刀新风险。

## 发现

无阻断或非阻断 open finding。

- 未检查/未测：
  - OBS **33** 未复跑（任务卡与作者仅 30）。
  - 未跑 F01–F05、客户安装/签名。
  - `run_s4p_obs_producer` 未像 stand-in runner 一样在脚本内 `decode_publish` OBS 映射；本刀 AC 以模块就绪与 consumer 打开为准，现场 consumer exit 0 且字节数匹配 320×180。
  - 审查复跑输出仅保留于本地 `P7-UI-S7-review-obs-*-run.txt`，未提交。
- 结论：**reviewed**（open_findings=0）；AC-01..04 均为 pass。不代替 QA，不构成合并或发布授权。