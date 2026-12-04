# P7-ADR-0008 QA

- 版本commit/产物hash、环境：QA 前 tip `8d846e4aa2b348ecac8234b84572ab00b5201f8e`（`git rev-parse HEAD`；与 `gh pr view 21` `headRefOid` / `origin/codex/p7-adr-0008-workbench-ui-stack` 一致）。`origin/main`=`20f71741d0ecd2cba47e54305dcd39ef8ed446c8`。作者 tip（已审查）`fb05d06dcf518b94e5fecc6f2e16341bf047d667` 是 HEAD 祖先；`8d846e4` 为独立审查文档提交。Windows 10.0.26300；Python 3.12.10。worktree `yx-color-workbench-p7-adr-0008-review`。
- 执行者/独立性：独立 QA；上下文 `cursor-qa.p7-adr-0008-workbench-ui-stack.q21`；不是作者 `cursor-author.p7-adr-0008-workbench-ui-stack`，也不是独立 reviewer `cursor-review.p7-adr-0008-workbench-ui-stack.r21`。未改 ADR/README/docs/119 作者正文，未启动 OBS/UI，未购证/装客户机，未合并，未发 attestations，未把 ADR 标为 accepted。审查证据 `P7-ADR-0008-review.json` 仍为 `decision=pass`、`open_findings=0`；本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | ADR 0008 存在且 frontmatter `status: proposed`；写明 Qt/PySide6 与原生预览宿主动机；未写成 accepted | `docs/adr/0008-workbench-ui-toolkit.md` 第 2 行 `status: proposed`；决策条写明 Qt 6 + PySide6；「尚未负责人接受」；预览窗写原生顶层窗口动机且不启动 OBS | pass |
| AC-02 | 与 P5/P6/0007/119 无硬冲突；否决表含 Electron 默认与 HTML 升交付 | 否决表否决 Electron/纯 Web 默认壳与走查 HTML 升交付；相容性段保留 P5 IA、P6 分发分离、0007 原生预览宿主候选；履行 docs/119 §5.5 提案义务 | pass |
| AC-03 | README/任务卡不写 accepted、不写 UI 已交付、不写 isolation_pass；无客户安装/供应商已选定假宣称 | README 明确 ADR 0008 `proposed`、未接受≠已交付；隔离 OBS/签名采购/客户安装另授权；未授权不得记 `isolation_pass`。任务卡写未接受、无 UI 实现。portable 末行 `OBS_runtime_device_delivery=not_run` | pass |
| AC-04 | diff 无 `product/`、无 `contracts/` | `git diff --name-only origin/main...HEAD`：8 个路径，仅 `README.md` + `docs/**`；`product/`/`contracts/` 空。全产品 **134** OK；portable CI pass | pass |

- 必跑命令：
  - `git fetch` + `gh pr view 21`：pass；headOid=`8d846e4aa2b348ecac8234b84572ab00b5201f8e`；base=`main`；OPEN；title docs ADR 0008 proposed。
  - `git rev-parse HEAD`（QA 前）：`8d846e4aa2b348ecac8234b84572ab00b5201f8e`。
  - `git rev-parse origin/main`：`20f71741d0ecd2cba47e54305dcd39ef8ed446c8`。
  - `git diff --name-status origin/main...HEAD`：`README.md`、`docs/119-...`（一行链接）、`docs/adr/0008-...`、任务卡/审查包/verification/独立审查/review evidence。**无 `product/`、无 `contracts/`**。
  - docs/119：相对 `origin/main` 仅 §8 一行增加 `[UI 栈 ADR 0008（proposed）](...)`；行尾两空格与邻行 markdown hard-break 一致（`git diff --check` 报 trailing whitespace，不升 finding）。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -q`：Ran 134 tests / OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；仓库卫生 726 文件、frozen pins 7；CI 单测 29 OK。末行 `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本刀为 docs/README 提案；回归覆盖全产品 134 与 portable CI，确认无产品/契约旁路改动。假宣称扫描覆盖 ADR/README/任务卡：无 isolation_pass / UI 已交付 / 客户安装通过 / 供应商已选定 / ADR accepted。
- 未测及原因/缺陷关联：按约束未实现/未测 UI；未启动 OBS；未跑隔离填证；未签客户安装；未选型供应商；未代替负责人接受 ADR；未查询远端 CI 合并门；不代替合并/发布授权。`P7-ADR-0008-verification.txt` 仍是作者自述；本 QA 自行复跑 134 + portable。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认 docs/119 §5.5 的 ADR 0008 **提案文档**质量。ADR 保持 `status: proposed`；不构成 UI 已交付、isolation_pass、客户安装、供应商选定或 ADR 接受；不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
