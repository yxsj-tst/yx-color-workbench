# P7-UI-S8 review

状态：reviewed（open_findings=0）

- 对象：PR #37 https://github.com/yxsj-tst/yx-color-workbench/pull/37，作者 tip `e12be8bef46a565d01d8786d7ac1a596db05703c`（`e12be8b`）。相对 `origin/main`（`c275e92`）单提交 `e12be8b`（`docs(ui): add P7-UI-S8 dual OBS 30/33 S4P to UI live E2E`）。diff 6 路径（`tools/run_s4p_obs_dual_e2e.py`、任务卡/README、证据），无 `contracts/`、无 `product/` 变更。
- 独立性：`implementation_context`=`cursor-author.p7-ui-s8-dual-obs-e2e`；审查 `cursor-review.p7-ui-s8-dual-obs-e2e.r37`；**independent**。审查者非作者。未改产品代码；复跑双端 E2E 前后备份并还原 `P7-UI-S8-dual-e2e-summary.json`；crossproc 复跑前后还原 `P7-UI-S6-crossproc-dxgi-summary.json`；子脚本触及的 S7 摘要 JSON 已 `git checkout` 还原。

## AC

| AC | 结论 | 依据 |
|---|---|---|
| AC-01 OBS 30 producer + UI live pass；claims `shared_texture_obs_producer`/`shared_texture_wired` true；`isolation_pass` false | pass | 审查复跑 `python tools/run_s4p_obs_dual_e2e.py` exit 0：`results.30.producer_ok`/`ui_live_ok`/`pass` 均为 true；producer `module_ready`、`frame_count>=1`、`obs_producer=true`；ui_live `claims.shared_texture_obs_producer`/`shared_texture_wired` true，`isolation_pass` false（顶层与 claims）。与作者 `P7-UI-S8-dual-e2e-summary.json` 语义一致（work_dir/handle 会话字段因复跑不同，未覆盖作者 JSON）。 |
| AC-02 OBS 33 同上 | pass | 同上：`results.33` 全 pass；33 插件路径 `obs-33.0.3/plugins/s4p-obs-shared-producer/` 与任务风险说明一致。 |
| AC-03 双端编排摘要诚实；任一侧 fail 则总 status 不为 pass | pass | `run_s4p_obs_dual_e2e.py`：`all_pass = all(row["pass"]…)`，`status` 为 `pass`/`fail`；`ok_producer`/`ok_ui_live` 与 UI-S7 摘要字段对齐；`isolation_pass`/`customer_install_authorized` 顶层硬编码 false；note 排除 F01–F05/签名/客户安装。 |
| AC-04 无 `contracts/`；单测绿；stand-in crossproc 回归 pass | pass | `git diff c275e92..e12be8b --name-only` 无 `contracts/`。`python -m unittest discover -s product/tests -q` → **176 OK**（~1.1s）。`python tools/run_s4p_crossproc_dxgi.py` → exit 0，`marker_ok=true`，`cwbp_decode_ok=true`，`obs_producer=false`。 |

## 复跑

- `python -m unittest discover -s product/tests -q` → **Ran 176 tests / OK**（1.099s）。
- `python tools/run_s4p_crossproc_dxgi.py` → exit 0（stand-in；已还原 S6 摘要 JSON）。
- `python tools/run_s4p_obs_dual_e2e.py` → exit 0（30/33 均 pass；已还原作者 `P7-UI-S8-dual-e2e-summary.json`）。
- 审查 stdout 摘录：`docs/engineering/evidence/P7-UI-S8-review-dual-e2e-run.txt`、`P7-UI-S8-review-crossproc-run.txt`（未提交）。

## 实现抽查

- **需求符合性**：范围限于双端编排 runner、证据与文档；沿用 UI-S7 producer/ui_live 脚本与 claims 语义；未宣称 `isolation_pass`、F01–F05、客户安装或 `contracts/` 变更。
- **正确性**：`run_one` 从子进程 stdout 解析 JSON 并附带 `exit`/`script`/`version`；解析失败记 `unavailable` 使 `pass` 为 false。`ok_ui_live` 显式要求 `claims.isolation_pass` 与顶层 `isolation_pass` 均为 False，与 AC 一致。子进程非零退出时若 JSON 仍满足谓词可能误判为 pass——与 UI-S7 同模式，本机复跑子项均为 exit 0。

## 发现

无阻断或非阻断 open finding。

- 未检查/未测：
  - F01–F05、客户安装/签名。
  - GitHub Actions / 非本机 OBS 部署路径。
  - 未逐字段 diff 审查复跑 JSON 与作者 JSON（会话/work_dir 预期不同；pass 谓词与 claims 形状一致）。
- 结论：**reviewed**（open_findings=0）；AC-01..04 均为 pass。不代替 QA，不构成合并或发布授权。