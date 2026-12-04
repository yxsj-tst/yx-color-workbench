# P7-A3 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-a3-engineering-ready-export`，tip `15f3396ffe8125769f1d03ea33ff73e57d399030`（`git rev-parse HEAD`，短号 `15f3396`）。与 PR #17 head 一致。相对 `origin/main...HEAD` 2 个提交：`a2e9536c1f2937790393ddac281deb40cfca9709` feat（`product/yx_cwb_a3`、测试、任务卡、审查包、作者日志、README），`15f3396ffe8125769f1d03ea33ff73e57d399030` docs（PR 链接与作者验证计数）。提交作者是 `1997deng-alt`（Co-authored-by Cursor）。
  - 变更文件（10）：`product/yx_cwb_a3/{__init__,__main__,export,packages,protocol}.py`、`product/tests/test_a3_export.py`、`docs/engineering/tasks/P7-A3.md`、`P7-A3-review-package.md`、`P7-A3-verification.txt`、README。`git diff --name-only origin/main...HEAD` **无 `contracts/`**。
  - 原始任务/设计：`docs/engineering/tasks/P7-A3.md`（AC-01..AC-04）、`P7-A3-review-package.md`、docs/119 §2.2、A1/A2、README 客户安装另授权。PR：https://github.com/yxsj-tst/yx-color-workbench/pull/17
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查上下文 `cursor-review.p7-a3-engineering-ready-export.r17`；作者上下文 `cursor-author.p7-a3-engineering-ready-export`。审查者非作者；只读源码与测试。检出在独立 worktree `yx-color-workbench-p7-a3-review`（detached @ `15f3396`）。变异与探针在仓库外临时副本（`%TEMP%\a3mut-review`，每项从干净的 `product/` 副本重做）执行。结束时仓库内 `product/yx_cwb_a3` 五个文件与 `product/tests/test_a3_export.py` 的 SHA-256 与开始时一致：

  | 文件 | SHA-256 |
  |---|---|
  | `product/yx_cwb_a3/__init__.py` | `990905B62F5AA6DC935EEDA3FA434D195E5C069CEE592802E35808B2E73AD085` |
  | `product/yx_cwb_a3/__main__.py` | `37C35BF4B01F12A99604A888ADF59A68BAFC85262DA5E720E4B054AE9C35F3E7` |
  | `product/yx_cwb_a3/export.py` | `76378BF3384F320D40410B81AC10AB313F5677AAF93EBEBE08C78BA963119D6C` |
  | `product/yx_cwb_a3/packages.py` | `8F46F2EBC7647F2CF63C60815BB239C05152365440F58C7D62E57A3F8D38EA29` |
  | `product/yx_cwb_a3/protocol.py` | `19F0EAD31D31FEA017022630C143BF8E1C71F589F9E3671E6BB83A9307472339` |
  | `product/tests/test_a3_export.py` | `280A3ED8D65BE2FB11432EFBC1D749C40034510A454C1063096398A2DA953EAA` |

  未改仓库产品代码；未启动 OBS/GPU/UI；未合并、未写 QA/授权。本审查只新增审查记录与 evidence JSON。
- 检查范围（AC符合性/实现正确性）：
  - AC-01..AC-04 与测试的对应及变异存活情况；
  - 未变异副本上的：`windows_ci_ok=False` 阻挡导出、`write_*` 拒绝 `customer_install_authorized=True`；
  - 越界扫描：`product/yx_cwb_a3` 仅 `__main__.py` 用 `subprocess` 跑 `git ls-files`（CLI 清单），无 `socket`、无 OBS 启动或杀进程。diff 无 `contracts/`。README / 任务卡仍写客户安装另授权、无隔离 OBS 不得记 pass、G1。导出路径硬编码 `isolation_authorized=False` + A2 `mark_all_not_run`；报告与 `write_*` 均拒绝 `isolation_pass` / 客户安装为真。
  - 已执行：`python -B -m unittest discover -s product/tests -p "test_a3_*.py" -v` → **Ran 6 tests in 0.026s / OK**。临时副本基线同样 6 OK。与作者 `P7-A3-verification.txt` 的 6 OK 数字一致；该文件是作者日志，不是本审查证据。未跑全产品套件（本刀是新包，不改既有产品模块）。
- 发现：

### AC-01..AC-04 对照

| AC | 实现是否符合 | 测试是否钉住（无假绿） | 结论 |
|---|---|---|---|
| AC-01 健康树 + CI 真值 → `engineering_ready`，功能全 `not_run`，两旗标 false | 符合当前实现。`IsolationRunBook(isolation_authorized=False)` + `mark_all_not_run`；报告字面量三旗标 false；裁决要求 `engineering_ready` / `isolation_pass=false` / `customer_install_authorized=false` / `isolation_authorized=false` | **健康路径与旗标已钉。** M1 硬编码 `isolation_authorized=True` 被 `isolation must stay unauthorized` 杀死。M2 跳过 `mark_all_not_run` 被 A2「五条必须记录」杀死 | 已钉 |
| AC-02 CI 假或禁路径命中 → 导出失败 | 未变异代码符合。CI/禁路径经 A1 `evaluate_engineering` 后裁决非 `engineering_ready`，被 `require(status == engineering_ready)` 拦住。探针：`windows_ci_ok=False` 同样阻挡 | **portable CI 假与禁路径已钉。** M3 去掉 `engineering_ready` 校验后，`test_ci_fail_blocks_export` 与 `test_forbidden_path_blocks_export` 均变为「ProtocolError not raised」 | 已钉（windows 仅探针，未单独成测，不升 blocker） |
| AC-03 缺 a1/a2/a3 包 → 导出失败 | 未变异代码：`ACCEPTANCE_PACKAGES = (a1, a2, a3)`；缺目录 / 空包抛 `ProtocolError`。当前常量含 a2 | **包集合未钉住。** M5 从 `ACCEPTANCE_PACKAGES` 去掉 `yx_cwb_a2` 后 6 测仍全绿；导出成功且 inventory 无 a2。`test_missing_acceptance_package_blocks_export` 只造空 `product/`，杀不死「少列 a2」 | 假绿见 B-01 |
| AC-04 写入路径拒绝篡改后的 `isolation_pass=true` | 未变异代码拒绝 `isolation_pass` 与 `customer_install_authorized` 为真。`test_write_refuses_isolation_pass_flag` 钉住前者 | **`isolation_pass` 写入已钉（M4 被杀）。** 去掉 `customer_install_authorized` 写入检查（M6）后仍全绿；探针可写出 `customer_install_authorized=True` | `isolation_pass` 已钉；客户安装见 R-01 |

### 变异检查汇总（临时副本）

规定项是：导出时硬编码 `isolation_authorized=True`、跳过 `mark_all_not_run`、去掉 CI fail 时的 `engineering_ready` 校验、允许 `write_*` 写入 `isolation_pass=True`、`ACCEPTANCE_PACKAGES` 去掉 `yx_cwb_a2`。M6 为对照 BA「两旗标写入拒绝」追加。每一项都从干净副本重做。临时副本基线与仓库内命令都是 6 OK。

| 状态 | 变异 |
|---|---|
| 被杀死 | **M1** `IsolationRunBook(isolation_authorized=True)`（健康路径 `ProtocolError: isolation must stay unauthorized`）；**M2** 删掉 `mark_all_not_run`（A2 `all procedures must be recorded`）；**M3** 删掉 `require(... engineering_ready ...)`（CI 假 / 禁路径不再抛 `ProtocolError`）；**M4** 删掉 `write_*` 的 `isolation_pass` 拒绝（`test_write_refuses_isolation_pass_flag`） |
| **存活** | **M5** `ACCEPTANCE_PACKAGES` 去掉 `yx_cwb_a2`；**M6** 删掉 `write_*` 的 `customer_install_authorized` 拒绝 |

存活变异的探针（同一类输入；未变异列是干净副本）：

| 输入 | 未变异 | 存活变异 |
|---|---|---|
| M5：常量去掉 a2，a2 目录仍在盘上 | 报告 `acceptance_packages` 含 a1/a2/a3；inventory 有 a2 文件哈希 | 6 测仍 OK；`acceptance_packages=['yx_cwb_a1','yx_cwb_a3']`；`a2_inventory_count=0`；status 仍 `engineering_ready`，`isolation_pass=false` |
| M6：`write_*` 写入 `customer_install_authorized=True` | `ProtocolError: refusing to write customer install auth` | 写入成功，文件内旗标为 true |

### Blocker（须修后再复核）

- **B-01（AC-03 的 a1/a2/a3 包清单是假绿；产品当前常量含 a2）**
  - 文件：`product/yx_cwb_a3/packages.py`（`ACCEPTANCE_PACKAGES`）；`product/tests/test_a3_export.py`（`test_healthy_repo_exports_engineering_ready` 按常量循环；`test_missing_acceptance_package_blocks_export` 空 `product/`）。
  - 复现：M5 只从 `ACCEPTANCE_PACKAGES` 去掉 `"yx_cwb_a2"` 后 6 个测试仍全绿。健康用例只断言「常量里列出的包」出现在 inventory；缺包用例在第一个缺失包（a1）就失败，杀不死「少列 a2」。
  - 未变异代码上的对照：常量是 `(yx_cwb_a1, yx_cwb_a2, yx_cwb_a3)`；缺 a2 目录时 `build_acceptance_inventory` 抛 `missing acceptance package yx_cwb_a2`（在能 import 的前提下）。M5 下同仓库可导出 `engineering_ready` 且 inventory 不含 a2。
  - 影响：AC-03 与任务范围要求验收包清单含 a1/a2/a3。审查包建议变异「`ACCEPTANCE_PACKAGES` 去掉 `yx_cwb_a2`」当前存活。交接报告可以在测试全绿时漏掉 a2 内容哈希。
  - 建议：只改测试。① 断言 `ACCEPTANCE_PACKAGES == ("yx_cwb_a1", "yx_cwb_a2", "yx_cwb_a3")`；② 健康导出断言 inventory 键同时覆盖三个包前缀（不要只跟常量循环）。可选：临时树保留 a1+a3、去掉 a2 目录并用 import stub/夹具证明缺 a2 失败——但①+②已足以杀死 M5。不要从常量删掉 a2。

### 非阻断（Major / Minor）

- **R-01（Major，建议与 blocker 同批补测）** 任务 BA 写明 `write_*` 拒绝客户安装授权为真。M6 删掉该检查后仍全绿；探针可写出 `customer_install_authorized=True`。AC-04 正文只点名 `isolation_pass`（已由 M4 钉住）。补一条：篡改 `customer_install_authorized=True` 必须 `ProtocolError`。不要放宽写入门禁。
- **R-02（Minor，文档）** README / 任务卡仍写客户安装另授权、无隔离授权不得记 pass、G1。没有把本刀写成隔离 OBS 已通过或客户安装已通过。`P7-A3-verification.txt` 与本次 6 OK 一致，仍是作者自述。

- 修复复核与版本：**无**（首次独立审查，tip `15f3396`）。B-01 修复后需对新 tip 复审；至少重跑 M5，确认去掉 a2 后测试失败。M6 建议同批补上，不作为本次关闭的硬条件。
- 未检查/未测及原因：
  - 未启动 OBS、GPU、独立窗口、客户安装（任务非目标，也按本次约束）；
  - 未跑 `product/tests` 全套件；
  - 未查询远端 CI；工程报告中的 CI 布尔值由测试注入，不构成本审查的 CI 绿证；
  - 未改 A1/A2 裁决语义；A3 只编排 A1 工程门禁 + A2 `not_run` 导出。
- 结论：**changes_requested**（1 个 Blocker。B-01 是 AC-03 验收包清单假绿；产品未变异时常量含 a2。规定变异里，硬编码 isolation 授权、跳过 `mark_all_not_run`、去掉 `engineering_ready` 校验、允许写入 `isolation_pass=True`，都已被杀死。去掉 a2 包清单一项存活）。本 review 为独立审查记录，**不代替 QA 与合并/发布授权**。未跑隔离 OBS，未签客户安装。

## 修复复核

- 对象：`git rev-parse HEAD` / PR #17 head = `eb5e695b42e78430be58848085876f43ea9e1d7c`（`eb5e695`，晚于首次审查 tip `15f3396`，含审查提交 `6c5bfc2` + 钉测 `eb5e695`）。分支 `codex/p7-a3-engineering-ready-export`。钉测提交只改 `product/tests/test_a3_export.py`、任务卡与作者日志；**未改** `product/yx_cwb_a3`。`product/yx_cwb_a3` 五文件 SHA-256 与首次审查相同。`test_a3_export.py` 现为 `01FA0F7D7C32F96FCE2D55694272CE1996C6F03641F6D090953DDB182A85BBBC`。相对 tip 无 `contracts/` 产品改动。审查上下文仍为 `cursor-review.p7-a3-engineering-ready-export.r17`；作者上下文 `cursor-author.p7-a3-engineering-ready-export`。审查者非作者；变异在 `%TEMP%\a3mut-rereview`（复制 `product/`，每项从干净副本重做）。未改产品代码；未做 QA/合并授权。
- 命令：`python -B -m unittest discover -s product/tests -p "test_a3_*.py" -v` → **Ran 8 tests in 0.034s / OK**（仓库内与临时副本基线一致）。作者日志亦为 8 OK；该日志不是本复核证据。未跑全产品套件。
- 新测试钉的是上次缺口：
  1. `test_acceptance_packages_exact_tuple`：`ACCEPTANCE_PACKAGES == ("yx_cwb_a1", "yx_cwb_a2", "yx_cwb_a3")`。
  2. `test_healthy_repo_exports_engineering_ready`：报告 `acceptance_packages` 与 inventory 前缀均硬编码覆盖 a1/a2/a3（不跟可变常量循环）。
  3. `test_write_refuses_customer_install_flag`：篡改 `customer_install_authorized=True` 必须 `ProtocolError`。

### 变异（临时副本，改完即还原）

| 状态 | 变异 | 测试结果 |
|---|---|---|
| 被杀死 | **M5** `ACCEPTANCE_PACKAGES` 去掉 `yx_cwb_a2` | `test_acceptance_packages_exact_tuple` + `test_healthy_repo_exports_engineering_ready`（2 FAIL） |
| 被杀死 | **M6** 删掉 `write_*` 的 `customer_install_authorized` 拒绝 | `test_write_refuses_customer_install_flag`（ProtocolError not raised） |

- **B-01 关闭。** M5 被杀死。a1/a2/a3 精确元组与 inventory 覆盖已钉。
- **R-01 关闭。** M6 被杀死。客户安装写入拒绝已钉。
- **R-02 仍在，不阻断。** README/任务卡仍写客户安装另授权；作者日志仍是作者自述。
- 无新增 blocker。未发明新审查范围。
- 结论：**reviewed**（B-01 与 R-01 关闭；`open_findings=0`）。本段是对 `eb5e695` 的独立修复复核，**不代替 QA，也不构成合并或发布授权**。未跑隔离 OBS，未签客户安装。
