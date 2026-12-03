# P7-S1 review

- 对象commit或patch摘要/原始任务与设计：
  - PR #5 `codex/p7-s1-binding-command` → `main`。审查对象产品代码 tip：`2e9e52f5c9266ee59d794950ad32f275d29ef94c`（任务指定）。审查过程中分支被他处推进到 `90e0cfb2f7b523e0559e71a2eb3a3c2e615ef0cc`（新增 `68ea8ea`/`95e3772`/`90e0cfb`，仅 docs：旧 review/QA/evidence/任务卡）；`git diff --stat 2e9e52f..HEAD -- product` 为空，故产品代码结论对两个 tip 均适用。
  - base `origin/main` = `892f066c052f8bf22e56605d5e29ffb836261b89`；`git rev-list --left-right --count HEAD...origin/main` → `9 0`（审查开始时 `6 0`）。
  - `git diff --name-only origin/main...2e9e52f` 共 15 文件：`product/yx_cwb_s1/*`（8）、`product/tests/test_s1_*`（3）、`docs/engineering/tasks/P7-S1*`（4）；除上述路径外无文件，无 `contracts/`、`tools/` 变更 → 范围为 S1。
  - 原始任务：`docs/engineering/tasks/P7-S1.md`；设计/授权：`docs/119-p7-implementation-approval-pack.md` §1 S1；作者自审 `P7-S1-self-review.md` 仅作线索，未采信其结论。
- 执行者/上下文/独立性（self_review或independent）：**independent**。与作者分离的独立 agent 上下文，只读审查；本轮未修改产品代码、未合并、未启动 OBS。本文件覆盖了工作区/分支上已存在的、由另一 continuation agent 写的同名文件（其结论为 `reviewed`、0 open findings）；该旧结论不被本审查采信。
- 检查范围（AC符合性/实现正确性）：
  1. 通读 `binding.py`、`write_gate.py`、`protocol.py`、`request_codec.py`、`result_codec.py`、`isolated_dispatch.py`、`command_schemas.py`、`__init__.py` 与三个测试文件全文。
  2. 运行规定命令（见下“原始结果”）。
  3. 变异检查（在 `%TEMP%` 临时副本中，不改仓库）：删除 `write_gate.py` 的 `target_unconfirmed` 分支后重跑套件。
  4. 行为探针（临时副本脚本）：阻断门禁下重试已接纳命令；请求 JSON 注入 `session_can_write` / `payload.can_write`；默认门禁；非 bool 会话权限；门禁字段传字符串。
  5. 非目标扫描：`rg -i "import (os|socket|subprocess|ctypes|pathlib)|open\(|pipe|obsws|win32|tkinter|PySide|http" product/yx_cwb_s1` 无匹配。

  **原始结果**
  ```
  python -B -m unittest discover -s product/tests -p "test_*.py" -v
  Ran 32 tests in 0.010s
  OK
  ```
  （`git diff --check origin/main...HEAD` 退出码 0。）

- 发现：严重度、文件行、复现条件、影响、证据、修复建议

  | ID | 严重度 | 位置 | 复现条件 | 影响 | 证据 | 修复建议 |
  |---|---|---|---|---|---|---|
  | **B-1（阻断）** | High（AC 钉测缺口 / 假绿） | `product/tests/test_s1_binding_write_gate.py:42-81`；被漏测代码 `product/yx_cwb_s1/write_gate.py:28-29` | AC-02 原文“断线**或目标未确认**”；`WriteGateTests` 仅覆盖 `disconnected`、`signal_unconfirmed`、`not_grading_stage`、`ambiguous_target`，无任何用例构造 `target_confirmed=False`；dispatch 测试同样不涉及 | 删除 `target_unconfirmed` 分支后全部测试仍绿 → AC-02 一半条款未被钉住，回归时写门禁会在目标未确认时放行而无测试报警 | 临时副本删除该分支后：`Ran 32 tests … OK`；`rg target_unconfirmed product/tests` 无匹配 | 增加 `WriteGateInput(True, False, True, True)` → `allowed=False, reason="target_unconfirmed"`；建议再加一条 dispatch 层 mutation/ping 在 `target_confirmed=False` 时拒绝/`blocked` 的用例 |
  | M-1 | Medium（非阻断，建议本 PR 内修或在 S2 前修） | `isolated_dispatch.py:127-128,173-175`（门禁先于回执查找） | 先成功提交 `set_grade_state`（revision 2→3），再 `set_write_gate(connected=False)`，用同 `command_id`、同语义、新 `request_id` 重试 | 未重放（mutation_count 仍 1，revision 仍 3，fail-closed 对状态成立），但重试回执为 `outcome=rejected / execution_status=rejected / persistence not_applicable / reason=disconnected / request_hash=None`，对客户端表示“未执行”，而实际已执行；与“同 command 重试返回原回执”语义矛盾（门禁放行时才返回原回执） | 探针输出：`retry-after-disconnect rejected rejected disconnected None 3 1`。无测试覆盖该分支 | 对已有回执且 hash 相同的重试，在门禁判定之前返回原回执（或返回 `unknown`+明确 reason，且不得声称 rejected）；并补测试。若有意保持现状，须写入任务卡并要求客户端以 `query` 为准 |
  | L-1 | Low | `isolated_dispatch.py:56`；`write_gate.py:9-14`；任务卡 BA “写门禁默认关闭” | `IsolatedCommandServer(...)` 不传 `write_gate` | 默认门禁为全真（ready），与任务卡“默认关闭”表述冲突；`WriteGateInput` 不校验 bool，字符串 `"no"` 视为真（探针：`WriteGateInput("no","no","no","no")` → `allowed=True`）。仅会话注入，非请求 JSON，且 `session_can_*` 默认 False 并强制 bool，故不构成权限泄露 | 探针：`default gate {... all True ...}`、`string gate allowed=True` | 默认改为 fail-closed（或在任务卡写明隔离测试服务默认 ready 是刻意测试便利）；`WriteGateInput.__post_init__` 要求 bool |
  | L-2 | Low（测试命名/钉测） | `test_s1_isolated_dispatch.py:160-171` | 无用例证明请求 JSON 中带 `session_can_write` / 权限类额外字段会被拒 | 实现正确（探针：顶层与 payload 注入均 `ProtocolError: missing or unexpected fields`），但“authority 不来自请求 JSON”仅由 `exact_fields` 间接保证，无直接断言；`test_identity_and_authority_rejected` 只验证会话参数 | 探针输出见上；`rg session_can product/tests` 仅见调用参数 | 增加注入额外权限字段的负例测试 |
  | I-1 | 信息 | `isolated_dispatch.py:146` | `ping_binding` 需要 `session_can_write`（而非仅 read） | 只读会话无法 ping；是否符合设计请 S2 确认。非 AC 违例 | 代码阅读 | 记录设计意图 |
  | I-2 | 信息（文档卫生） | `P7-S1-review-package.md`、`P7-S1.md`、`evidence/P7-S1-review.json`、`P7-S1-qa.*`（`68ea8ea` 等） | 分支上已有另一 agent 写入的“reviewed / pass / 0 open findings / QA”记录，且任务卡/包状态已被改为 reviewed | 与本独立审查结论（`changes_requested`）冲突；若直接合并将带着过期 pass 结论 | `git diff --stat 2e9e52f..HEAD` | 由负责人在修复复审后重发/更新 review.json、review 包、任务卡状态；本审查未改动这些文件 |
  | I-3 | 信息 | `command_schemas.py:6` | 注释“once S2 lands”过期 | 仅注释 | 代码阅读 | 可后续改 |

  **已核对且通过的专项（无发现）**
  - 权限：`dispatch` 的 `session_can_read/write` 仅为调用参数且强制 `bool`；请求体 `exact_fields` 拒绝额外字段；无会话读权限一律 `rejected`，不带 observed；无写权限的 submit 一律拒绝。
  - 写门禁 reason 稳定且不泄露：`ok` 不对外（ping 映射为 `write_admitted`）；门禁 reason 仅在“有读权限+绑定匹配+有写权限”之后才返回；错 binding / 无权限只返回通用 `verified_pre_mutation_rejection` / `evidence_incomplete_or_divergent`；query 拒绝形态 observed/result/request_hash 全 None（codec 强制）。
  - 冲突/错 hash/重建服务：同 command 不同语义 → 拒绝且 `inspect()` 不变（`test_conflict_preserves_original_receipt`）；query 错 hash → 拒绝无泄露；重建服务 query 为 `unknown`、重提 `rejected`（revision 已前进）；并发同 base 仅一次突变；并发重复同 command 仅一次突变；revision 溢出拒绝。
  - 非目标：产品包无 OBS/管道/文件/网络/UI 导入；`restore_grade_state` 在分发层直接拒绝；`contracts/`、`tools/` 无改动。
  - 相对 main：15 文件均属 S1；未把更早历史计为 S1 变更（base 已含 PR #4）。

  **AC-01…AC-04**

  | AC | 结果 | 证据 |
  |---|---|---|
  | AC-01 绑定四元组 | **pass** | `binding.validate_binding` 精确字段+规范 UUID+`type is dict`；`BindingTests`（valid/大写拒/多余字段拒）；codec/dispatch 对非法 binding 抛 `ProtocolError` |
  | AC-02 写门禁 | **fail（钉测缺口）** | 实现含 `target_unconfirmed`，但无测试钉住“目标未确认”；变异删除后 32 测试仍 OK（B-1）。断线分支有测试（`test_blocks_disconnected`、`test_ping_reports_blocked_when_disconnected`） |
  | AC-03 产品 schema/编解码 | **pass** | `REQUEST_SCHEMA`/`RESULT_SCHEMA` 为 `…command-request.v0`/`…command-result.v0`；`test_rejects_scratch_schema`、`test_set_grade_state_requires_hash`、`test_ready_requires_write_admitted`、roundtrip/query/consumer 相关测试 |
  | AC-04 隔离分发 | **pass（附 M-1）** | `test_mutation_blocked_by_write_gate`、`test_ping_reports_ready/blocked`、`test_repeated_semantics_never_reapply`、`test_conflict_preserves_original_receipt`、`test_restore_rejected_without_resource_adapter`、`test_same_base_concurrent_only_one_mutation`、`test_concurrent_duplicates_one_mutation`、`test_query_privacy_and_no_mutation`、`test_recreated_server_does_not_infer_receipt`；M-1 为未覆盖的阻断门禁下重试语义，不推翻 AC 文字 |

- 修复复核与版本：首次独立审查（产品 tip `2e9e52f5c9266ee59d794950ad32f275d29ef94c`，分支 HEAD 观察值 `90e0cfb2f7b523e0559e71a2eb3a3c2e615ef0cc`，产品文件无差异）。B-1 修复后须由独立审查者对新 tip 复核；M-1 若修改产品代码，同样须复核。
- 未检查/未测及原因：
  - 未启动 OBS、命名管道、真实滤镜/预览（非目标，且被禁止）。
  - 未审 `restore_grade_state` 的资源适配器（非目标）。
  - 未验证 CI 云端结果、GitHub attestation 或 `merge_preflight`（无权限/不属 review 范围）。
  - 未做 fuzz/长时并发压测；并发仅依据现有 12 路线程用例与锁结构的代码阅读。
  - 变异检查仅对 `target_unconfirmed` 一处做；未穷举所有分支变异。
  - 临时变异副本位于 `%TEMP%\s1mut`（仓库外），未清理（清理命令被自动审查拦截）；不影响仓库。
- 结论：**changes_requested**
  - 阻断 1 项（B-1：AC-02 “目标未确认”无测试钉住，经变异证实为假绿风险）。其余 AC-01/03/04 与专项检查通过；权限无泄露、无越界实现。
  - 修复 B-1（小改动，仅测试）并建议处理 M-1 后，申请对新 tip 复核；复核通过方可改为 `reviewed`。
  - **本结论不代替 QA、负责人签收或合并授权。**

## 修复复核

- 复核对象：新 tip `7c6174a81ae2aa441ac2573bafa8fc61f2d7edb4`（`git rev-parse HEAD` / `git log -1`：`fix(s1): pin AC-02 target gate and fail-closed defaults`）；上一审查 tip `90e0cfb`。复核开始时工作区干净；仍为 independent、只读复核，未改产品代码、未推送、未生成 evidence JSON。
- 相对 `90e0cfb` 的产品改动：`write_gate.py`（`__post_init__` 要求 bool）、`isolated_dispatch.py`（默认 `_closed_gate()`；已有回执的重试先于门禁判定）、两个测试文件（+6 测试）。
- 原始结果：
  ```
  python -B -m unittest discover -s product/tests -p "test_*.py" -v
  Ran 38 tests in 0.011s
  OK

  git diff --stat origin/main...HEAD -- product
  11 files changed, 1320 insertions(+)
  ```
  产品 diff 仅 `product/yx_cwb_s1`（8）+ `product/tests/test_s1_*`（3），无 `contracts/`、`tools/`、OBS/管道/UI 改动。`git diff --check origin/main...HEAD -- product` 退出码 0。
- 变异检查（仓库外 `tempfile` 临时副本，自动清理，仓库未改）：

  | 变异 | 结果 |
  |---|---|
  | 删除 `target_unconfirmed` 分支 | 失败 2：`test_blocks_unconfirmed_target`、`test_mutation_blocked_when_target_unconfirmed` |
  | 默认门禁改回 ready | 失败 1：`test_default_write_gate_is_fail_closed` |
  | 去掉 `WriteGateInput` bool 校验 | 失败 1：`test_rejects_non_bool_fields` |
  | 门禁判定移回回执查找之前（还原 M-1） | 失败 1：`test_retry_returns_receipt_after_gate_closes` |
  | 新突变不再过门禁 | 失败 3：`test_default_write_gate_is_fail_closed`、`test_mutation_blocked_by_write_gate`、`test_mutation_blocked_when_target_unconfirmed` |

- 逐项复核：

  | ID | 复核结果 | 证据 |
  |---|---|---|
  | B-1 `target_unconfirmed` 钉测 | **pass** | `WriteGateTests.test_blocks_unconfirmed_target`（`WriteGateInput(True, False, True, True)` → `allowed=False, reason="target_unconfirmed"`）；`test_mutation_blocked_when_target_unconfirmed`（突变 `rejected`+reason、`inspect()` 不变，ping 为 `blocked`+同 reason）；变异删除分支后上述 2 测试失败 |
  | M-1 阻断门禁后重试返回原回执 | **pass** | `isolated_dispatch.py` 已有回执时先比 `request_hash`，相同则返回原回执，不论门禁；仅无回执的新突变才受门禁约束。`test_retry_returns_receipt_after_gate_closes`：`outcome=accepted`、`result`/`request_hash` 与原回执一致、`mutation_count==1`。同 command 不同语义仍拒绝（`test_conflict_preserves_original_receipt` 仍绿）；变异还原即失败 |
  | L-1 默认门禁 fail-closed + 非 bool | **pass** | 默认 `_closed_gate()` 全 false；`test_default_write_gate_is_fail_closed`（默认服务突变被拒，reason `disconnected`，`mutation_count==0`）；`WriteGateInput("no","no","no","no")` → `TypeError`（`test_rejects_non_bool_fields`）；既有用例改为显式注入 `write_gate=ready_gate()`，无依赖旧默认值的遗留 |
  | L-2 请求 JSON 注入权限 | **pass** | `test_request_json_cannot_inject_authority`：顶层与 `payload` 注入 `session_can_write` / `session_can_read` / `can_write` 均 `ProtocolError`，`mutation_count==0` |
  | I-2 提前落地的 pass evidence 已清除 | **pass** | `docs/engineering/evidence/` 仅余 `PR4-qa.json`、`PR4-review.json`；`P7-S1-review.json`、`P7-S1-qa.json`、`P7-S1-qa.md` 已在 tip 删除；`P7-S1.md` / `P7-S1-review-package.md` 已改为 `awaiting_recheck` / QA pending / 合并授权 pending；未发现遗留 S1 pass 记录 |
  | I-1、I-3 | 仍为信息项，未要求修复 | `ping_binding` 仍需 `session_can_write`（待 S2 确认设计意图）；`command_schemas.py` 注释仍略旧 |

- AC-01…AC-04 复核后：**全部 pass**（AC-02 缺口已由 B-1 关闭，并经变异验证）。
- 新增低严重度观察（非阻断）：
  - **L-3（Low，卫生）**：`git diff --check origin/main...HEAD` 现退出码 2，原因是 `docs/engineering/tasks/P7-S1-verification.txt` 为原样粘贴的 PowerShell 测试输出，含行尾空白（约 16 处；文件第 13、31…65 行）。产品文件检查为 0；仓库内未发现 CI 引用 `git diff --check`。建议提交前去除行尾空白或在文件注明为原始日志（作者此前声称 `git diff --check` clean，在该文件更新后不再成立）。
  - 该文件含 PowerShell 的 `NativeCommandError` 噪声头（`python : ...`），不影响测试结论。
- 未检查/未测及原因：同上一节（未启动 OBS/管道、未审资源适配器、未验证云端 CI 与 attestation、未做 fuzz/长时并发压测）；变异检查仅覆盖本次修复相关 5 处。
- 修订结论：**reviewed**（针对 tip `7c6174a81ae2aa441ac2573bafa8fc61f2d7edb4` 的 S1 产品代码与测试；无剩余阻断；L-3 为非阻断卫生项）。
  - 若 tip 之后再改动 `product/`，须重新复核。
  - **本结论仅为独立 review，不代替 QA、负责人结构化签收或合并授权**（QA 仍 pending；合并授权仍 pending；`merge_preflight` 未运行）。