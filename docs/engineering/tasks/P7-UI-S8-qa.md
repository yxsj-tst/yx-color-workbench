# P7-UI-S8 QA

- 版本：QA 对象 tip `9af2b0788061faafd9b03004add0ee55f2a30152`（`9af2b07`）。含独立 review 文档提交；实现 tip `e12be8bef46a565d01d8786d7ac1a596db05703c`（`e12be8b`）。PR #37 OPEN。base `origin/main` `c275e92e3a0b20f7c28b7c0e43d882a57338dd4e`（`c275e92`）。
- 环境：本机 Windows；GPU `NVIDIA GeForce RTX 5060 Ti`；portable OBS 30 与 33.0.3；2026-12-05。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-ui-s8-dual-obs-e2e`；review `cursor-review.p7-ui-s8-dual-obs-e2e.r37`；本 QA `cursor-qa.p7-ui-s8-dual-obs-e2e.q37`；independence=`independent`。不是作者，也不是独立 reviewer。未改 `product/` / `tools/` 代码，未 merge，未发 PR 签收评论。审查证据 `P7-UI-S8-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `0fca56980258c1e88fab7270d3b369ef63cba103680244dc4ede839746ff6964`），本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | OBS 30 producer + UI live pass；claims `shared_texture_obs_producer`/`shared_texture_wired` true；`isolation_pass` false | `python tools/run_s4p_obs_dual_e2e.py` exit 0：`results.30.producer_ok`/`ui_live_ok`/`pass` true；producer `module_ready=true`、`frame_count=1`、`obs_producer=true`；ui_live `claims.shared_texture_obs_producer`/`shared_texture_wired` true，`claims.isolation_pass` 与顶层 `isolation_pass` false。输出 `P7-UI-S8-qa-dual-e2e-run.txt`。runner 改写摘要与会话字段；已自备份还原入库 `P7-UI-S8-dual-e2e-summary.json`。 | pass |
| AC-02 | OBS 33 producer + UI live pass；同上 claims | 同上 dual run：`results.33` 全 pass；33 部署路径 `obs-33.0.3/plugins/s4p-obs-shared-producer/`；claims 与 `isolation_pass` 约束同 AC-01。 | pass |
| AC-03 | 双端编排摘要诚实；任一侧 fail 则总 status 不为 pass | dual runner exit 0；摘要 `status=pass`，`versions` 含 30/33，`results.*.pass` 均为 true；顶层 `isolation_pass=false`、`customer_install_authorized=false`；note 排除 F01–F05/签名/客户安装。 | pass |
| AC-04 | 无 `contracts/`；单测绿；stand-in crossproc 回归 pass | `git diff c275e92..9af2b07 --name-only` 无 `contracts/`。`python -B -m unittest discover -s product/tests -q` → `Ran 176 tests in 1.115s` / `OK`（`P7-UI-S8-qa-unittest-run.txt`）。`python tools/run_s4p_crossproc_dxgi.py` exit 0：`marker_ok=true`，`cwbp_decode_ok=true`，`flags=1`，`short_edge=0`，`obs_producer=false`（`P7-UI-S8-qa-crossproc-run.txt`）；`P7-UI-S6-crossproc-dxgi-summary.json` 复跑后已还原作者版。子脚本触及的 S7 摘要 JSON 已 `git checkout` 还原。 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：stand-in crossproc 仍 pass 且要求 `marker_ok`；OBS live 路径 `marker_ok=false` 不阻断 consume/producer pass。双端 ui_live 与摘要根均保持 `isolation_pass=false`。collection_unchanged 在复跑中为 true。
- 未测及原因/缺陷关联：未跑 F01–F05、客户安装/签名、GitHub Actions。未逐字段 diff QA 复跑 JSON 与作者 JSON（work_dir/session 预期不同；pass 谓词一致）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。不构成 `isolation_pass`、F01–F05 或合并/发布授权。
- 负责人验收/部署授权另行记录：未授权。