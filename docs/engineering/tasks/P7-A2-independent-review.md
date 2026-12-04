# P7-A2 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-a2-isolation-run-pack`，tip `39e8b2171094253cbe3b60e1d39b1293b55183c4`（`git rev-parse HEAD`，短号 `39e8b21`）。相对 `origin/main...HEAD` 1 个提交：`39e8b2171094253cbe3b60e1d39b1293b55183c4` feat（`product/yx_cwb_a2`、测试、任务卡、审查包、作者日志、README）。提交作者是 `1997deng-alt`（Co-authored-by Cursor）。
  - 变更文件（9）：`product/yx_cwb_a2/{__init__,procedures,protocol,runbook}.py`、`product/tests/test_a2_runbook.py`、`docs/engineering/tasks/P7-A2.md`、`P7-A2-review-package.md`、`P7-A2-verification.txt`、README。`git diff --name-only origin/main...HEAD` **无 `contracts/`**。
  - 原始任务/设计：`docs/engineering/tasks/P7-A2.md`（AC-01..AC-04）、`P7-A2-review-package.md`、docs/119 §2.1、A1 `FUNCTIONAL_IDS` / `AcceptanceSession`。PR：https://github.com/yxsj-tst/yx-color-workbench/pull/15
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查上下文 `cursor-review.p7-a2-isolation-run-pack.r15`；作者上下文 `cursor-author.p7-a2-isolation-run-pack`。审查者非作者；只读源码与测试。变异与探针在仓库外临时副本（`%TEMP%\a2mut-review`，每项从干净的 `product/` 副本重做）执行。结束时仓库内 `product/yx_cwb_a2` 四个文件与 `product/tests/test_a2_runbook.py` 的 SHA-256 与开始时一致：

  | 文件 | SHA-256 |
  |---|---|
  | `product/yx_cwb_a2/__init__.py` | `375217B4E1A5D22080C7518B4629E013531592915E3FC110892D1FDBFED8C5ED` |
  | `product/yx_cwb_a2/procedures.py` | `3887B2B4C5B497A26DA354EBE9C117944373E02390143573240BB3F67F30E552` |
  | `product/yx_cwb_a2/protocol.py` | `D1ECE74E68B245E10A5E5C5E9C1F1D810A6A869F034BB5BCDC64DB21C13B512C` |
  | `product/yx_cwb_a2/runbook.py` | `9AEC29BD461F22FAC283A7BA54B958122726C6A21636A20BD587B3BFC3195736` |
  | `product/tests/test_a2_runbook.py` | `5B0C8F970D4BA1096825C4A197FAFDA532A2EB5DCDF37E4FCE5787EEEAEB611A` |

  未改仓库产品代码；未启动 OBS/GPU/UI；未合并、未写 QA/授权。本审查只新增审查记录与 evidence JSON。
- 检查范围（AC符合性/实现正确性）：
  - AC-01..AC-04 与测试的对应及变异存活情况；
  - 未变异副本上的：F01 缺 `binding_id`、无 `begin` 仍塞满 `results` 后导出、空 `negative_codes`、title 漂移；
  - 越界扫描：`product/yx_cwb_a2` 无 `subprocess`/`socket`、无 OBS 启动或杀进程。diff 无 `contracts/`。README 仍写「真实隔离 OBS 填 pass 与签名/客户安装仍另授权」。任务卡自己写明 G1、未跑隔离 OBS、未签客户安装。
  - 已执行：`python -B -m unittest discover -s product/tests -p "test_a2_*.py" -v` → **Ran 6 tests in 0.006s / OK**。临时副本基线同样 6 OK。与作者 `P7-A2-verification.txt` 的 6 OK 数字一致；该文件是作者日志，不是本审查证据。未跑全产品套件（本刀是新包，不改既有产品模块）。
- 发现：

### AC-01..AC-04 对照

| AC | 实现是否符合 | 测试是否钉住（无假绿） | 结论 |
|---|---|---|---|
| AC-01 五条 procedure 与 A1 `FUNCTIONAL_IDS` 完全对齐，且均 `requires_obs=true` | 符合当前实现。`PROCEDURE_IDS == FUNCTIONAL_IDS`；五条 title 与 A1 `FUNCTIONAL_ITEMS` 一致；每条 `requires_obs=True`；`IsolationRunBook.__post_init__` 调用 `require_catalog_alignment()` | **ID 集合与 `requires_obs` 已钉。** 从 `PROCEDURES` 删掉 F05（M3）被目录用例与对齐 ValueError 杀死。把 F03 的 `requires_obs` 改成 `False`（M6）被杀死 | 常量已钉。title 字符串未钉，见 R-02 |
| AC-02 无授权不能记 pass；缺证据字段不能 pass | 未变异代码符合。`result=="pass"` 且未授权抛 `ProtocolError`。pass 时按该条 `required_evidence` 逐键检查；字符串走 `as_str`；list/tuple 要求 `len>=1` | **未授权 pass 已钉（M1）。** 「只有 notes」的残缺证据会失败。但只从 F01 去掉 `binding_id`（M2）后 6 个测试仍全绿；探针可在缺 `binding_id` 时记 F01 pass | 未授权已钉。单字段证据门禁是假绿，见 B-01。空 list 见 R-01 |
| AC-03 `mark_all_not_run` + 工程 all_pass → `engineering_ready`，`isolation_pass=false` | 未变异代码符合。导出走 A1 `AcceptanceSession`；未授权全 `not_run` 时 status 为 `engineering_ready`，两旗标 false | **未授权全 not_run 路径已钉。** 导出时强制 `isolation_authorized=True` 且改写为 pass（M4）被 `test_mark_all_not_run_exports_engineering_ready` 杀死 | 核心语义已钉。`begin()` 门禁假绿见 B-02 |
| AC-04 授权且五条 pass + 工程 all_pass → `isolation_pass`；`customer_install_authorized` 仍 false | 未变异代码符合。授权全 pass 导出后 A1 裁决 `isolation_pass`；`customer_install_authorized` 为 false | **成功路径与客户安装旗标已钉。** M4 在 not_run 路径上会被杀死，说明导出不能偷偷抬成 isolation_pass | 已钉 |

### 变异检查汇总（临时副本）

规定项是：去掉 pass 的 `isolation_authorized` 检查、允许缺 `binding_id` 仍 F01 pass、`PROCEDURE_IDS` 少一条、`mark_all_not_run` 后仍导出 isolation_pass、未 begin 仍允许 export。下表其余项是对照 AC 追加的。每一项都从干净副本重做。临时副本基线与仓库内命令都是 6 OK。

| 状态 | 变异 |
|---|---|
| 被杀死 | **M1** 删掉 pass 的授权检查（`test_unauthorized_pass_rejected`，`ProtocolError` 不再抛出）；**M3** 从 `PROCEDURES` 删掉 F05（目录用例 FAIL + 构造时 `ValueError`）；**M4** `to_acceptance_session` 强制授权并改写为 pass（`engineering_ready` 变成 `isolation_pass`）；**M6** F03 `requires_obs=False`；**M7** 删掉「五条都必须已记录」导出检查（`test_export_requires_begin_and_all_items`） |
| **存活** | **M2** F01 `required_evidence` 去掉 `binding_id`；**M5** 删掉 `require(self.release_sha, "begin() required before export")`；**M8** 删掉 list/tuple 的 `len(value) >= 1`；**M10** 把 F01 title 改成 `wrong_title` |

存活变异的探针（同一类输入；未变异列是干净副本）：

| 输入 | 未变异 | 存活变异 |
|---|---|---|
| 授权 true，F01 pass，证据只有 `notes`+`obs_version`（无 `binding_id`） | `ProtocolError: missing evidence field binding_id` | M2：写入成功，`results["F01"]["result"]=="pass"` |
| 未调用 `begin`，直接填满五条 `results` 后 `to_acceptance_session()` | `ProtocolError: begin() required before export` | M5：导出成功，`release_sha==""`，functional 含 F01–F05 |
| 授权 true，F04 pass，`negative_codes=[]` | `ProtocolError`（empty） | M8：写入成功 |
| F01 title 改为 `wrong_title`（ID 仍为 F01） | 目录仍对齐 ID | M10：6 测试仍全绿 |

### Blocker（须修后再复核）

- **B-01（AC-02 的单字段 `required_evidence` 是假绿；产品会拒绝缺 `binding_id`）**
  - 文件：`product/yx_cwb_a2/procedures.py`（F01 `required_evidence`）；`product/yx_cwb_a2/runbook.py:51-54`；`product/tests/test_a2_runbook.py:69-75`。
  - 复现：M2 只从 F01 去掉 `binding_id` 后 6 个测试仍全绿。`test_pass_requires_evidence_fields` 的反例是 `evidence={"notes": "incomplete"}`，仍会因缺 `obs_version` 失败，所以杀不死「丢掉某一个具名字段」。
  - 未变异代码上的对照：缺 `binding_id` 时抛 `missing evidence field binding_id`。M2 下同输入被接受为 pass。
  - 影响：AC-02 要求缺必填证据字段不能 pass。审查包建议变异「允许缺 `binding_id` 仍 F01 pass」当前存活。F02–F05 的具名字段同样没有逐字段反例。
  - 建议：只改测试。对 F01 断言「有 `notes`+`obs_version`、无 `binding_id`」必须 `ProtocolError`；建议再各抽一条钉住 F02 `event_log_ref` / F03 `capture_id_or_reason`（或等价的一条非 notes 字段）。不要从 `required_evidence` 里删掉这些键。

- **B-02（导出前必须 `begin()` 是假绿；产品当前会拒绝）**
  - 文件：`product/yx_cwb_a2/runbook.py:79-81`；`product/tests/test_a2_runbook.py:114-121`。
  - 复现：M5 只删掉 `require(self.release_sha, "begin() required before export")` 后 6 个测试仍全绿。`test_export_requires_begin_and_all_items` 在未 begin 时 `results` 为空，仍会被「五条都必须记录」那条 `require` 挡住，所以 `assertRaises` 仍然通过。
  - 未变异代码上的对照：手工填满五条 `results` 但不调用 `begin` 时抛 `begin() required before export`。M5 下导出成功且 `release_sha==""`。
  - 影响：任务 BA 写明「导出前必须 begin 且五条都有结果」。审查包建议变异「未 begin 仍允许 export」当前存活。五条齐全检查已被 M7 钉住；begin 本身没有。
  - 建议：只改测试。构造「未 begin、但 `results` 已含 F01–F05」的对象，断言 `to_acceptance_session()` 抛 `ProtocolError`（消息含 begin 即可）。不要删掉 `release_sha` 检查。

### 非阻断（Major / Minor）

- **R-01（Major，建议与 blocker 同批补测）** 产品对 list/tuple 证据要求非空。M8 删掉 `len(value) >= 1` 后仍全绿；探针 F04 `negative_codes=[]` 被接受。补一条空 list 必须拒绝。不要放宽为空 list 也算齐证。
- **R-02（Minor）** AC-01 钉的是 ID 集合与 `requires_obs`。M10 改 F01 title 后仍全绿。title 与 A1 `FUNCTIONAL_ITEMS` 的对齐目前靠人工/实现，不是测试门禁。若要钉住，对每条 `id` 断言 title 等于 A1 目录。
- **R-03（Minor，文档）** README / 任务卡仍写客户安装另授权、无隔离授权不得记 pass。没有把本刀写成 G2、隔离 OBS 已通过或客户安装已通过。`P7-A2-verification.txt` 与本次 6 OK 一致，仍是作者自述。

- 修复复核与版本：**无**（首次独立审查，tip `39e8b21`）。B-01、B-02 修复后需对新 tip 复审；至少重跑 M2、M5，确认缺 `binding_id` 被拒、未 begin 但结果齐全仍被拒。M8 建议同批补上，不作为本次关闭条件。
- 未检查/未测及原因：
  - 未启动 OBS、GPU、独立窗口、客户安装（任务非目标，也按本次约束）；
  - 未跑 `product/tests` 全套件；
  - 未查询远端 CI；工程报告中的 CI 布尔值由测试注入，不构成本审查的 CI 绿证；
  - 未改 A1 裁决语义；A2 只导出到 `AcceptanceSession`。`customer_install_authorized` 恒 false 由 A1 返回，A2 测试在两条导出路径上已断言。
- 结论：**changes_requested**（2 个 Blocker。B-01 是 AC-02 具名证据字段假绿，产品未变异时会拒绝缺 `binding_id`。B-02 是 `begin()` 导出门禁假绿，产品未变异时会拒绝。规定变异里，去掉授权检查、少一条 procedure、导出抬成 isolation_pass，都已被杀死。缺 `binding_id` 与未 begin 导出两项存活）。本 review 为独立审查记录，**不代替 QA 与合并/发布授权**。未跑隔离 OBS，未签客户安装。

## 修复复核

- 对象：`git rev-parse HEAD` = `949b11ae5a6642fa57e719f57b9f688f92f759e5`（`949b11a`，晚于首次审查 tip `39e8b21`）。分支 `codex/p7-a2-isolation-run-pack`，与 PR #15 head 一致。钉测提交 `949b11a` 只改 `product/tests/test_a2_runbook.py`、任务卡与作者日志；另有 `43a1ad3` 并入 main/PR#14 文档。`product/yx_cwb_a2` 四文件 SHA-256 与首次审查相同。`test_a2_runbook.py` 现为 `594B8701D0660639BD0511C009AD0747B411F74116604A80A2AF287877448A1E`。相对 tip 无 `contracts/` 产品改动。审查者非作者；变异在 `%TEMP%\a2mut-rereview`（复制 `product/`，每项从干净副本重做）。未改产品代码；未做 QA/合并授权。
- 命令：`python -B -m unittest discover -s product/tests -p "test_a2_*.py" -v` → **Ran 7 tests in 0.006s / OK**（仓库内与临时副本基线一致）。作者日志亦为 7 OK；该日志不是本复核证据。未跑全产品套件。
- 新测试钉的是上次缺口：
  1. `test_pass_requires_evidence_fields`：F01 有 `notes`+`obs_version`、无 `binding_id` 必须 `ProtocolError`；F02 缺 `event_log_ref`、F03 缺 `capture_id_or_reason` 同样拒绝。
  2. 同用例：F04 `negative_codes=[]` 必须 `ProtocolError`（R-01）。
  3. `test_export_requires_begin_even_when_results_full`：未 `begin`、但 `results` 已含 F01–F05 时导出抛 `ProtocolError`，消息含 `begin`。
  4. `test_procedures_align_with_a1_functional_ids`：每条 title 等于 A1 `FUNCTIONAL_ITEMS`（R-02）。

### 变异（临时副本，改完即还原）

| 状态 | 变异 | 测试结果 |
|---|---|---|
| 被杀死 | **M2** F01 `required_evidence` 去掉 `binding_id` | `test_pass_requires_evidence_fields`（缺 `binding_id` 不再抛） |
| 被杀死 | **M5** 删掉 `begin() required before export` | `test_export_requires_begin_even_when_results_full` |
| 被杀死 | **M8** 删掉 list/tuple 的 `len(value) >= 1` | `test_pass_requires_evidence_fields`（空 `negative_codes`） |
| 被杀死 | **M10** F01 title 改为 `wrong_title` | `test_procedures_align_with_a1_functional_ids` |

- **B-01 关闭。** M2 被杀死。具名证据字段（至少 F01 `binding_id`，并附 F02/F03 各一字段）已钉。
- **B-02 关闭。** M5 被杀死。`begin()` 门禁不再被「五条齐全」检查掩盖。
- **R-01 关闭。** M8 被杀死。空 list 证据被拒。
- **R-02 关闭。** M10 被杀死。title 与 A1 目录对齐已钉。
- **R-03 仍在，不阻断。** README/任务卡仍写客户安装另授权；作者日志仍是作者自述。
- 无新增 blocker。未发明新审查范围。
- 结论：**reviewed**（B-01、B-02 与 R-01、R-02 关闭）。本段是对 `949b11a` 的独立修复复核，**不代替 QA，也不构成合并或发布授权**。未跑隔离 OBS，未签客户安装。
