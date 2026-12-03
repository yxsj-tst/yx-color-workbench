# P7-S3 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-s3-workbench-shell`，tip `6c2eebc0a86492c820fe44f347e30dadc666c3c5`（`git rev-parse HEAD`）；相对 `origin/main...HEAD` 2 个提交（`8b4f5ea` feat、`6c2eebc` docs）。
  - 变更文件（10）：`product/yx_cwb_s3/{__init__,layout,protocol,shell,stages}.py`、`product/tests/test_s3_shell.py`、`docs/engineering/tasks/P7-S3.md`、`P7-S3-verification.txt`、README / P7-S2 状态行。工作区另有未跟踪 `P7-S3-review-package.md`（不在 tip 内）。
  - 原始任务/设计：`docs/engineering/tasks/P7-S3.md`、`P7-S3-review-package.md`、docs/119 §1 S3、docs/110 §2–3。
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查者非作者；只读源码与测试，变异在仓库外临时副本（`%TEMP%\s3mut`）执行，未改仓库产品代码；未启动 OBS/UI；未 push、未合并、未写 evidence JSON。
- 检查范围（AC符合性/实现正确性）：
  - AC-01..AC-04 与测试的对应及变异存活情况；
  - 阶段切换不授写/不确认信号；断线清确认；信号确认前置条件；
  - 越界扫描：`product/yx_cwb_s3` 仅 import `copy/threading/dataclasses/__future__` 与包内模块（无 UI toolkit、socket、OBS I/O、文件 I/O）；`git diff --name-only origin/main...HEAD` 无 `contracts/`；`multi_node_graph` 恒 False，无图实现。
  - 已执行：`python -B -m unittest discover -s product/tests -p "test_s3_*.py" -v` → **10 tests OK**；全产品套件 `test_*.py` → **67 OK**（与作者声明一致）。
- 发现：

### AC-01..AC-04 对照

| AC | 实现是否符合 | 测试是否钉住（无假绿） | 结论 |
|---|---|---|---|
| AC-01 九阶段稳定、id/name/kind 与 docs/110 顺序一致 | 符合：`stages.py` 九阶段与 docs/110 §3 九行一一对应 | **部分**：仅断言 id 序列、`[0].name`、`[5]/[6]/[8].kind`、`get_stage(6).name`。变异 M15（stage 7 kind→`grade`）、M16（stage 1 name 改成“相机与机位”）**存活**；stage 1/2/3/4/7 的 name 与 stage 1/2/4/7 的 kind 未钉 | 未完全钉住（见 B-01） |
| AC-02 非调色阶段/信号未确认等 `can_write_obs=false` + 稳定 reason；仅调色全确认 true | 符合：`shell.py` 门禁顺序 disconnected→ambiguous→target→signal→stage | **部分**：`can_write_obs()` 路径 5 个 reason + ok 被钉住（删 `not_grading_stage`、删 ambiguous/target 分支均被杀死）。但 `snapshot()` 实际走的复制实现 `can_write_obs_unlocked` 的阶段门禁**无测试**：变异 M19（删该副本的 `not_grading_stage`）**存活** | 公共 `can_write_obs()` 已钉；snapshot 副本未钉（见 B-02） |
| AC-03 阶段切换更新当前阶段；不隐式改写 `signal_confirmed` / 连接态；右栏 panel kind 跟随阶段 | 符合：`select_stage` 只改 `_stage` | **部分**：`signal_confirmed` 不被授写已钉（M10 被杀）；**连接态**未断言——M11（`select_stage` 里强设 `connected=True`）**存活**；仅测 5→6 单向、且 target 已确认/signal 未确认；panel kind 仅抽样 3/6/8；`shows_grade_controls` 对非调色阶段为 False 未钉（M18 存活） | 未完全钉住（见 B-03） |
| AC-04 断线/无帧→`unavailable`+reason；恢复连接后可回 raw/graded | 符合（`preview()`）；但见 R-01 过期帧问题 | **部分**：`preview()` 的 disconnected / no_frame / 重连 live 被钉（M5、M6、M23 被杀）；`snapshot()["preview"]` 与 `layout.C_preview.status` 路径无断言——M20（snapshot 预览恒 live）**存活**；重连后只测 graded，未测回 raw | `preview()` 已钉；snapshot 未钉（见 B-02） |

### 变异检查汇总（临时副本，24 个）

| 状态 | 变异 |
|---|---|
| 被杀死 | M1 删阶段门禁（两处同时替换）、M2/M3/M4 断线不清确认（全清/只清 signal/只清 target）、M5 预览恒 live、M6 忽略 no_frame、M8 确认信号忽略 target、M10 切阶段自动确认信号、M13/M14 删 ambiguous/target 门禁、M17 stage3 kind 改、M23 preview_mode 不生效 |
| **存活** | M7 确认信号不要求 connected；M9 确认信号不拒歧义目标；M11 `select_stage` 改连接态；M12 `set_target(ambiguous)` 不清 signal；M15/M16 阶段表 kind/name 改；M18 panel 恒显示调色控件；M19 snapshot 副本删阶段门禁；M20 snapshot 预览恒 live；M21 `get_stage(True)` 被接受；M22 `as_bool` 放宽 |
| 对照 | M24 断线时清 `has_frame`：测试**不失败**（说明“过期帧”行为完全未测，见 R-01） |

### Blocker（须修测试后再复核；产品逻辑本身在 AC 层面未发现错误）

- **B-01（AC-01 阶段表钉得不全）**
  - 文件：`product/tests/test_s3_shell.py:18-26`；`product/yx_cwb_s3/stages.py:19-29`。
  - 复现：stages.py 中把 stage 7 kind 改为 `grade`，或把 stage 1 name 改为“相机与机位”，10 个测试仍全绿。
  - 影响：AC-01 声称 id/name/kind 与 docs/110 一致，但仅抽样；其中 stage 7 kind 被改成 `grade` 还会被 `panel_for_stage` 当成可调色阶段（`shows_grade_controls`），而 `can_write_obs` 另有 `id==6` 兜底，所以仅 panel/提示层假阳性。
  - 建议：对 `STAGES` 做整表 golden 断言（九条 `(id,name,kind)`，title 可选），并断言 `kind=="grade"` 的阶段唯一且 id==`GRADE_STAGE_ID`。

- **B-02（snapshot 路径是未被钉住的第二份门禁/预览实现）**
  - 文件：`shell.py:115-177`（`snapshot` + `can_write_obs_unlocked` + `preview_unlocked`）与 `81-113` 重复一份逻辑。
  - 复现：删掉 `can_write_obs_unlocked` 中的 `not_grading_stage`（M19），或让 `preview_unlocked` 恒返回 live（M20），测试全绿。snapshot 是后续 UI/传输最可能消费的面，AC-02/AC-04 在该面上是假绿。
  - 影响：两份拷贝将来必然漂移；现在的测试只用 snapshot 验证了 `signal_unconfirmed` 一个 reason，以及 panel 字段。
  - 建议：（a）测试层：对同一状态矩阵断言 `snapshot()["can_write_obs"] == can_write_obs()`、`snapshot()["preview"] == preview()`、`snapshot()["layout"]["C_preview"]["status"/"mode"]` 一致，并覆盖 stage≠6 且其余全确认、disconnected、no_frame 三种；（b）建议（非强制）消除重复：`can_write_obs()`/`preview()` 内部直接调用 `*_unlocked`。

- **B-03（AC-03 连接态与信号确认前置条件未钉住）**
  - 文件：`test_s3_shell.py:76-92, 139-142`；`shell.py:58-63, 65-69, 49-56`。
  - 复现：`select_stage` 中加入 `self._connected = True`（M11）→ 全绿，而 AC-03 明文要求“不隐式改写…连接态”；`set_signal_confirmed` 去掉 `not self._connected`（M7）或 `self._ambiguous_target`（M9）→ 全绿，而 review 重点要求“确认信号需已连接且目标明确”；`set_target(confirmed=True, ambiguous=True)` 不再清 signal（M12）→ 全绿。
  - 现行为核对（手工，非测试）：断线下 `set_signal_confirmed(True)` 被拒；歧义目标下被拒；歧义/取消目标会清 signal——**实现正确，仅缺回归保护**。
  - 建议：补测（1）切阶段前后 `connected/target_confirmed/ambiguous_target/signal_confirmed` 整体不变，覆盖 6→2→6（全确认状态下往返不应因切换而新增或丢失确认，且往返后 `can_write_obs` 与切换前一致）与 5→6；（2）`target_confirmed=True` 但 disconnected 时 `set_signal_confirmed(True)` 抛 `ProtocolError`；（3）`ambiguous=True` 时抛错；（4）`set_target(ambiguous=True)` 与 `set_target(confirmed=False)` 清 signal。

### 非阻断（Major / Minor）

- **R-01（Major，建议修或在任务卡明确）过期帧导致重连后“伪实时”**：`set_connection(connected=False)` 不清 `_has_frame`。实测：全就绪 → 断线 → 重连，`preview()` 立即 `live/ok`，`has_frame` 沿用旧值。docs/110 §2 C 区要求“无帧/断连原因；不伪造实时”，S3 任务卡也写“断线/无帧时 unavailable”。若约定由传输层断线时调用 `set_has_frame(False)`，应在任务卡/docstring 写明并加测；否则断线应清帧（M24 说明现无测试约束该行为）。
- **R-02（Major，建议修）构造器可建立违反不变量的状态**：`WorkbenchShell(connected=False, target_confirmed=True, signal_confirmed=True, ...)` 被接受；随后 `set_connection(connected=True)` 即得 `can_write_obs=allowed/ok`，**未经显式重确认**（实测）。与 docs/110 §4“重连后显式确认再编辑”及 AC 精神冲突；该构造器预计是后续会话恢复/水合入口。建议构造器对 `signal_confirmed` 要求 connected∧target_confirmed∧¬ambiguous，或 `set_connection(True)` 不恢复确认；并补测。
- **R-03（Minor）`panel.shows_grade_controls` 仅看阶段，不看写门禁**：调色阶段但未确认信号时 `shows_grade_controls=True`（测试 `:91` 还把它当期望值）。与 docs/110 §3“确认前只读”不完全一致；若 UI 直接按此显示可编辑控件，可能出现“看似可写”。建议命名/文档区分 stage-level hint 与 `can_write_obs`，或增加 `controls_enabled`。M18 存活。
- **R-04（Minor）`set_target(confirmed=True)` 重复确认不清 signal**：同一目标重复确认无身份变更语义，当前无目标 id，故无法判断“目标变了”；后续接 S1 身份时需重审（目前只是交接风险）。
- **R-05（Minor）类型守卫未测**：`get_stage(True)`（M21）、`as_bool` 放宽（M22）存活；`protocol.py` 为 S3 提供的“严格 bool/int”契约无测试。
- **R-06（Minor）状态表达不足（超出 AC，仅提示）**：docs/110 §3 末“部分完成/等待外部/未知信号/开播暂缓必须可表达”在 S3 状态机中未建模；任务卡未声明为非目标，建议在交接中写明留给后续切片。
- **R-07（Minor）文档卫生**：`P7-S3-review-package.md` 目前为未跟踪文件；`P7-S3.md` 已把 PR #7 链接，`P7-S2.md` 标记 merged 引用的 `508244c` 在本地 `main` 上可达（已核）。验证文件与实测 10 OK 一致，但 `P7-S3-verification.txt` 为作者自述日志，非独立证据。

- 修复复核与版本：**无**（首次独立审查，tip `6c2eebc`）。B-01..B-03 修复后需对新 tip 复审；建议复审时重跑上述变异（至少 M7/M9/M11/M12/M15/M16/M19/M20）确认被杀死。
- 未检查/未测及原因：
  - 未启动 OBS/UI（按约束）；真实预览传输、S1/S2 接线、多线程并发压力（仅看到单把 `threading.Lock`，未做并发测试）未检查；
  - 未审 P6/S5 备份 UI（任务卡非目标）；
  - 未核对 docs/prototypes 原型 HTML 与阶段标题文案逐字一致（仅对照 docs/110 §3 的阶段顺序与可写性语义；name 文案为作者新定，docs/110 用的是描述性短语）。
- 结论：**changes_requested**（3 个 Blocker，均为测试钉住不足/重复实现导致的假绿风险；产品逻辑在已手工核对的路径上与 AC 一致；另有 2 个 Major 行为建议 R-01/R-02）。本 review 为独立审查记录，**不代替 QA 与合并/发布授权**。

## 修复复核

- 对象：分支 `codex/p7-s3-workbench-shell`，`git rev-parse HEAD` = `5fbe6f68c9f66778ba308fddd7d850301eafe55a`（`5fbe6f6`，相对首次审查 tip `6c2eebc`）。审查者非作者；只读 `shell.py` / `stages.py` / `layout.py` / `protocol.py` / `test_s3_shell.py` 与 `6c2eebc..5fbe6f6` diff。变异在 `%TEMP%\s3mut-recheck`（仅复制 `product/`）执行。未改产品代码，未 commit / push / merge，未写 evidence JSON。
- 命令：`python -B -m unittest discover -s product/tests -p "test_s3_*.py" -v` → **Ran 13 tests in 0.001s / OK**（仓库内与临时副本基线一致）。未重跑全产品套件；该 fix 的产品代码只动 `shell.py`。
- 修复本身：九阶段 `(id, name, title, kind)` 金值；`can_write_obs` / `preview` / `snapshot` 共用 `_can_write_obs` / `_preview`，并断言 snapshot 与公开返回值相等；断线清 `has_frame`；断开构造拒绝携带 target/signal/frame。这些与 B-01、B-02、R-01、R-02 的要求一致。

### 变异（临时副本，改一行即还原）

| 状态 | 变异 | 测试结果 |
|---|---|---|
| 被杀死 | M9 确认信号不看 ambiguous | `test_signal_confirm_preconditions` |
| 被杀死 | M12 `set_target(ambiguous=True)` 不清 signal | 同上 |
| 被杀死 | M15 stage 7 kind→`grade`；M16 stage 1 name 改写 | `test_nine_stages_full_golden` |
| 被杀死 | M19 删掉唯一的 `not_grading_stage` | `test_blocks_with_stable_reasons` |
| 被杀死 | M20 `_preview` 恒 live | 3 个预览测试失败 |
| 被杀死 | R-01 断线保留 `has_frame` | `test_live_after_reconnect_requires_new_frame` |
| 被杀死 | R-02 去掉断开构造拒绝 | `test_disconnected_constructor_rejects_confirms_and_frames` |
| **存活** | **M7** 确认信号去掉 `not self._connected` | 13 OK |
| **存活** | **M11** `select_stage` 内 `self._connected = True` | 13 OK |
| 存活（残留，非本次 blocker 复现项） | M12b 仅 ambiguous 才清 signal；M18 `shows_grade_controls` 恒 True；切阶段强制清 signal；`layout` 把 `C_preview.status` 写死 live；M21 `get_stage` 改 `isinstance`（bool 可过） | 13 OK |

### 对照

- **B-01 关闭。** 金值覆盖九行 id/name/title/kind。M15/M16 被杀死。名称仍是作者表，不是 docs/110 §3 的描述性短语逐字拷贝；顺序与“仅调色阶段可写”和首次审查一致。
- **B-02 关闭。** 重复的 `*_unlocked` 已删除。删阶段门禁或让预览恒 live 都会红。`snapshot()["layout"]["C_preview"]["status"]` 仍无直接断言（见 R-08），但该字段由同一次 `_preview()` 的 status 传入，不再是第二份门禁。
- **B-03 未关闭。** M9、M12 已死；M7、M11 仍活。新增断言是空的：
  - `test_signal_confirm_preconditions` 的断线壳默认 `target_confirmed=False`。去掉连接检查后，`not self._target_confirmed` 仍会抛错，M7 全绿。能绕过的路径是断线后 `set_target(confirmed=True)` 再 `set_signal_confirmed(True)`。对**未变异**代码实测：该调用抛 `ProtocolError`。
  - `test_switch_does_not_grant_write_or_mutate_connection` 的壳一开始就是 `connected=True`。`select_stage` 里再写成 True，前后快照相等，M11 全绿。对未变异代码实测：断线壳 `select_stage(6)` 后仍 `connected=False`，reason 为 `disconnected`。
  - 同文件只在 signal 已经是 False 时断言“仍为 False”。切阶段把已有 signal 清掉的变异同样存活。未变异代码上 6→2→6 全确认往返后 `can_write_obs` 仍为 `allowed/ok`（手工，非测试）。
- **R-01 关闭。** 断线写 `self._has_frame = False`；重连后测试要求 `no_frame`，保留旧帧的变异被杀死。断线时 `set_has_frame(True)` 也会抛错。
- **R-02 关闭。** `connected=False` 且带 target、signal 或 frame 的构造被拒绝，对应变异被杀死。`set_connection(True)` 不会单独恢复写权限（测试断言 `target_unconfirmed`）。

### 残留 minor（可接受，不单独构成本次 blocker）

- **R-03** 仍在。M18 存活。`shows_grade_controls` 仍只看 `kind=="grade"`，测试只断言调色阶段为 True。
- **R-04** 仍在。重复 `set_target(confirmed=True)` 不清 signal。无目标身份，维持首次判断。
- **R-05** 收窄但仍在。`set_connection("yes")` 与 `set_has_frame(1)` 已钉；M21（`get_stage(True)` 被 `isinstance(..., int)` 放行）仍存活。
- **R-06** 仍在。部分完成/等待外部/未知信号/开播暂缓仍未建模，AC 未要求。
- **R-07** 基本处理。复核包已入库。`P7-S3-verification.txt` 仍是作者日志，不是本复核证据。
- **R-08** `C_preview.status` 写死为 `live` 的变异存活。与 B-02 的重复实现不是同一处。
- **R-09** 断线后 `set_target(confirmed=True)` 不被拒绝，随后 `set_connection(True)` 会留下 `target_confirmed=True`（实测 reason=`signal_unconfirmed`）。写 OBS 仍要在已连接时再确认信号。`ambiguous_target` 断线也不清，重连后 reason 仍是 `ambiguous_target`（fail closed）。不把 R-02 重新打开。
- **R-10** 构造器在“无目标或有歧义则把 signal 清掉”之后，紧跟着的 “cannot construct with confirmed signal” 不可达。`connected=True, target_confirmed=False, signal_confirmed=True` 被静默丢成未确认（实测），不是放行。

### 仍须补的测试（B-03）

1. 断线壳 `set_target(confirmed=True)` 后，`set_signal_confirmed(True)` 必须抛 `ProtocolError`（杀 M7）。
2. `WorkbenchShell(connected=False).select_stage(...)` 后 `connected` 仍为 False，预览 reason 仍为 `disconnected`（杀 M11）。
3. 全确认调色壳 `select_stage(2)` 再 `select_stage(6)`：`connected` / `target_confirmed` / `ambiguous_target` / `signal_confirmed` 不变，`can_write_obs` 仍为 `allowed/ok`。

- 结论：**changes_requested**（B-01、B-02、R-01、R-02 关闭；B-03 未关闭，M7 与 M11 仍存活）。本段是对 `5fbe6f6` 的独立修复复核，**不代替 QA，也不构成合并或发布授权**。

## 修复复核（B-03）

- 对象：`git rev-parse HEAD` = `61602f2ffb9283773670086019d4c22406a72423`（`61602f2`，相对上轮 `5fbe6f6`）。分支 `codex/p7-s3-workbench-shell`。该提交只改测试与文档，`shell.py` 未动。审查者非作者；变异在 `%TEMP%\s3mut-recheck`（复制 `product/`）。未改产品代码，未 commit / push / merge，未写 evidence JSON。
- 命令：`python -B -m unittest discover -s product/tests -p "test_s3_*.py" -v` → **Ran 13 tests in 0.001s / OK**（仓库内与临时副本基线一致）。
- 上轮三条补测都落在现有用例里，不是空断言：
  1. `test_signal_confirm_preconditions`：断线壳先 `set_target(confirmed=True)`，再 `set_signal_confirmed(True)` 必须抛 `ProtocolError`；signal 仍为 False，`can_write_obs` reason 仍为 `disconnected`。
  2. `test_switch_does_not_grant_write_or_mutate_connection`：`WorkbenchShell(connected=False).select_stage(6)` 后 `connected` 仍为 False，写门禁与预览 reason 仍为 `disconnected`。
  3. 同测后半：全确认调色壳 `select_stage(2)` 时 reason 为 `not_grading_stage`，且 connected / target / signal / ambiguous 保持；再 `select_stage(6)` 后这四项与往返前一致，`can_write_obs` 仍为 `allowed/ok`。未确认信号的 5→6 仍停在 `signal_unconfirmed`。
- 变异（同一临时副本，改完即还原）：
  - **M7 被杀死**：`test_signal_confirm_preconditions`（failures=1）。
  - **M11 被杀死**：`test_switch_does_not_grant_write_or_mutate_connection`（failures=1）。
  - 切阶段清掉已有 signal 的变异同样被该往返用例杀死。
- **B-03 关闭。** 无新增 blocker。
- 残留 minor 与上轮相同，仍可接受。其中 M12b（只在 ambiguous 时清 signal，`set_target(confirmed=False)` 不清）仍存活：新加的“取消目标也清 signal”断言写在 ambiguous 已经把 signal 清掉之后，只是再看一次 False。整段删除清 signal（M12）仍被 ambiguous 用例杀死。M18、layout status 写死 live、M21 也仍存活。
- 结论：**reviewed**（B-01、B-02、B-03、R-01、R-02 均已关闭）。本段是对 `61602f2` 的独立修复复核，**不代替 QA，也不构成合并或发布授权**。
