# P7-S6 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-s6-install-pack`，tip `bca50b631bfe59f577d5b938d8355a21dbda6696`（`git rev-parse HEAD`，短号 `bca50b6`）。相对 `origin/main...HEAD` 2 个提交：`3006775` feat（产品、测试、任务卡与作者日志），`bca50b6` docs（任务卡补上 PR #10 链接）。
  - 变更文件（11）：`product/yx_cwb_s6/{__init__,artifacts,matrix,planner,protocol}.py`、`product/tests/test_s6_install.py`、`docs/engineering/tasks/P7-S6.md`、`P7-S6-review-package.md`、`P7-S6-verification.txt`、README 两处状态行、`P7-S5.md` 合并状态。`git diff --name-only origin/main...HEAD` **无 `contracts/`**。
  - 原始任务/设计：`docs/engineering/tasks/P7-S6.md`（AC-01..AC-04）、`P7-S6-review-package.md`、docs/116 §6–§8、docs/119 §1 S6。PR：https://github.com/yxsj-tst/yx-color-workbench/pull/10
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查者非作者；只读源码与测试。变异与探针在仓库外临时副本（`%TEMP%\s6mut-review`，每项从干净副本重做）执行。结束时仓库内 `product/yx_cwb_s6` 五个文件与 `product/tests/test_s6_install.py` 的 SHA-256 与开始时一致。未改仓库产品代码；未启动 OBS/GPU/UI；未 push、未合并、未写 evidence JSON、未 commit。本文件是本次唯一写入的审查记录。
- 检查范围（AC符合性/实现正确性）：
  - AC-01..AC-04 与测试的对应及变异存活情况；
  - 未变异副本上的 major 判定、OBS 运行拒绝、`force_kill_obs`、升级恢复点、回滚哈希、插件大版本是否与设备 major 一致（独立探针）；
  - 越界扫描：`product/yx_cwb_s6` 使用 `dataclasses` / `re`，以及本包内的 `protocol` 助手。无 UI toolkit、socket、subprocess、文件安装、杀进程。diff 无 `contracts/`。README 仍写「客户安装另授权」，没有把本刀写成 G2 或客户机通过。任务卡自己写明 G1、无真实安装/签名。
  - 已执行：`python -B -m unittest discover -s product/tests -p "test_s6_*.py" -v` → **Ran 8 tests / OK**。与作者 `P7-S6-verification.txt` 的 8 OK 一致；该文件是作者日志，不是本审查证据。未跑全产品套件（本刀是新包，不改既有产品模块）。
- 发现：

### AC-01..AC-04 对照

| AC | 实现是否符合 | 测试是否钉住（无假绿） | 结论 |
|---|---|---|---|
| AC-01 支持矩阵里 major 命中为 supported，否则 unsupported | 符合当前实现。`SUPPORTED_OBS_MAJORS` 为 `{30, 33}`。探针：`30.0.0` / `30.2.1` / `33.0.3` / `33.1.0` 为 supported；`29.0.0` / `31.0.0` / `31.1.0` / `32.0.0` / `34.0.0` 为 `obs_major_unsupported`。`"30"` 抛 `ProtocolError`。与 docs/116 §8「最低 30.0；P4 证据 30.0.0 / 33.0.3 ≠ 客户认证」以及审查包「major 30/33」一致 | **31 被钉住。** 把 31 放进集合（M5）同时被集合相等和 `test_install_refuses_unsupported_obs` 杀死。把判定改成只认字符串 `"30.0.0"` 与 `"33.0.3"`（M10）仍全绿；此时 `30.2.1` 与 `33.1.0` 变成 unsupported | 31 已钉。major 命中本身是假绿（见 B-01） |
| AC-02 完整产物、OBS 未运行且版本支持 → 有序步骤；OBS 运行中拒绝，且不杀进程 | 符合当前实现。运行中返回 `allowed=false`、`reason=obs_running`、`guidance=exit_obs_and_retry`、`force_kill_obs=false`，且没有 `steps`。空闲且 major 30 时步骤为三次 `stage_artifact`（backup_entry、obs_plugin、workbench）然后 `verify_hashes`、`register_entries`。插件 `obs_major` 与设备 major 不一致时抛 `plugin obs_major mismatch`。缺 `backup_entry` 时抛「release must include…」。三种 role 用集合比较，所以两件不同哈希的 workbench 会同时进入 stage | **运行中拒绝与安装/升级成功路径的 `force_kill_obs=false` 已钉。** 去掉 `plan_install` 的运行中返回（M1）被杀死。四处 `force_kill_obs` 改成 true（M2）有 5 个失败。去掉升级的运行中返回（M11）被杀死。删掉 `verify_hashes` 与 `register_entries`（M6）、删掉插件 major 相等（M9）、删掉「三种 role 必须齐」（M12）仍全绿 | 运行中安装与「把强杀旗标全部改成 true」已钉。步骤后半、插件分列、缺件清单未钉（见 B-03、R-01、R-03）。回滚成功路径的强杀旗标未钉（见 R-02） |
| AC-03 升级先记录当前已装哈希为恢复点，再替换；OBS 运行中拒绝 | 符合当前实现。`steps[0]` 为 `record_restore_point`，`restore_point` 带上当前已装哈希，`force_kill_obs=false`。空的 `installed` 抛 `nothing installed to upgrade`。恢复点只出现在计划里，不会写入 `verified_artifact_sha256`；未标记验证的已装哈希再交给 `plan_rollback` 时为 `unverified_rollback_target` | **恢复点字段与升级运行中拒绝已钉。** 去掉恢复点字段和 `record_restore_point`（M4）被 `KeyError: restore_point` 杀死。M11 被 `reason` 从 `ok` 变成比较失败而杀死 | 已钉住。恢复点不自动变成可回滚哈希，见 R-05 |
| AC-04 回滚目标曾在本机验证过才允许；未知哈希或 OBS 运行中拒绝 | 符合当前实现。逐个哈希检查 `verified_artifact_sha256`。探针：只含未知哈希会拒绝；一条已验证加一条未知也会拒绝，且不生成 steps。运行中即使哈希已验证也是 `allowed=false` / `obs_running` / `force_kill_obs=false` | **「请求里唯一的哈希未知」和「运行中回滚」已钉。** 删掉成员检查（M3）被 `test_rollback_only_verified_hashes` 杀死（`allowed` 变成 true）。改成「只要有一条已验证就放行其余」（M8）仍全绿；混合目标变成 `allowed=true`，steps 里含有未验证的 `f`×64 | 单条未知哈希已钉。混合目标是假绿（见 B-02） |

### 变异检查汇总（临时副本，12 个）

规定项是：OBS 运行仍允许安装、`force_kill` 变成 true、回滚放过未验证哈希、升级不写恢复点、把 31 标成 supported。下表其余项是对照 AC 与 docs/116 §6 / docs/119 §1 S6 追加的。每一项都从干净副本重做。临时副本基线与仓库内命令都是 8 OK。

| 状态 | 变异 |
|---|---|
| 被杀死 | **M1** `plan_install` 不再因 OBS 运行返回（`test_install_refuses_when_obs_running`，`allowed` 变成 true）；**M2** 四处 `"force_kill_obs": False` 改成 true（5 个失败：安装成功、安装运行中、升级成功、升级运行中、回滚运行中）；**M3** 删掉「哈希必须在 verified 集合」（单条未知哈希的 `allowed` 变成 true）；**M4** 升级计划去掉 `restore_point` 与 `record_restore_point`（`KeyError: restore_point`）；**M5** `SUPPORTED_OBS_MAJORS` 加上 31（集合断言多出 31，且 `31.1.0` 的安装变成 `allowed=true`）；**M11** `plan_upgrade` 不再因 OBS 运行返回（`reason` 变成 `ok`） |
| **存活** | **M6** 安装步骤删掉 `verify_hashes` 与 `register_entries`；**M7** 只把回滚成功返回里的 `force_kill_obs` 改成 true；**M8** 回滚改成「至少一条哈希已验证就全部放行」；**M9** 删掉 `plugin obs_major` 必须等于设备 major；**M10** `classify_obs_support` 只认 `"30.0.0"` 与 `"33.0.3"`，不再读 major 集合；**M12** 删掉「三种 role 必须齐」 |

M8 / M9 / M10 的探针（同一输入）：

| 输入 | 未变异 | 存活变异 |
|---|---|---|
| `30.2.1` / `33.1.0` | supported | M10：两者都是 `obs_major_unsupported`，安装 `30.2.1` 没有 steps |
| 已验证 `a`×64 + 未验证 `f`×64 | `unverified_rollback_target`，无 steps | M8：`allowed=true`，steps 含 `f`×64 |
| 设备 major 30、插件 `obs_major=33` | `ProtocolError: plugin obs_major mismatch` | M9：`allowed=true`，`obs_major=30`，步骤里 stage 了这份插件 |
| 缺 `backup_entry` | `ProtocolError: release must include…` | M12：`allowed=true`，只 stage workbench 与插件 |

### Blocker（须修后再复核）

- **B-01（AC-01 的 major 命中是假绿；产品按 major 判定是对的）**
  - 文件：`product/yx_cwb_s6/matrix.py:10`、`matrix.py:26-30`；`product/tests/test_s6_install.py:27-35`。
  - 复现：M10 下 8 个测试仍全绿。`SUPPORTED_OBS_MAJORS` 仍是 `{30, 33}`，正例只调用了 `"30.0.0"` 与 `"33.0.3"`，反例只钉了 31。
  - 未变异代码上的对照：`classify_obs_support("30.2.1")` 与 `"33.1.0"` 都是 `supported`。M10 把这两条打成 `obs_major_unsupported`。
  - 影响：AC-01 与审查包写的是 major 30/33 命中即 supported。docs/116 §8 的 30.0.0 / 33.0.3 是已有隔离证据，不是「只有这两个补丁号」。判定函数可以不再阅读集合，测试仍然全绿。
  - 建议：只改测试。断言 `30.2.1` 与 `33.1.0` 为 supported，并断言 `29.0.0` 与 `32.0.0` 为 unsupported、reason 为 `obs_major_unsupported`。不要把矩阵收成两条写死的版本字符串。

- **B-02（AC-04 混合回滚目标是假绿；产品逐哈希拒绝是对的）**
  - 文件：`product/yx_cwb_s6/planner.py:93-97`；`product/tests/test_s6_install.py:90-101`。
  - 复现：M8 下 8 个测试仍全绿。现有反例的 `target_sha256_by_role` 只有一条 `f`×64，所以「整段删掉」会被 M3 杀死，「有一条已验证就放行其余」不会。
  - 未变异代码上的对照：`workbench=a`×64 已验证、`backup_entry=f`×64 未验证时，`allowed=false`，`reason=unverified_rollback_target`，没有 steps。M8 放行，并且 steps 里包含这条 `f`×64。
  - 影响：AC-04 要求未知哈希拒绝。docs/116 §6.3 只允许回滚到该设备曾验证过的产物哈希。现有用例钉住的是「请求中没有已验证哈希」。混进一个已验证哈希后，未知哈希可以进入回滚步骤，测试仍然全绿。
  - 建议：只改测试。同一状态下同时给出一条已验证哈希和一条未知哈希，断言 `allowed` 为 false、`reason` 为 `unverified_rollback_target`，并且返回值里没有 steps。不要放宽逐哈希检查。

- **B-03（OBS 大版本分列的插件匹配是假绿；产品会拒绝错 major）**
  - 文件：`product/yx_cwb_s6/artifacts.py:35-37`；`product/tests/test_s6_install.py:18-23` 的夹具始终让插件 major 等于设备 major。
  - 复现：M9 删掉 `plugins[0].obs_major == obs_major` 后 8 个测试仍全绿。
  - 未变异代码上的对照：设备 `30.0.0`、插件 `obs_major=33` 时 `plan_install` 抛 `ProtocolError: plugin obs_major mismatch`。M9 返回 `allowed=true`、`obs_major=30`，并 stage 这份 33 插件。
  - 影响：docs/119 §1 S6 与任务范围要求插件按 OBS 大版本分列。错列插件可以排进 OBS 30 的安装计划，测试仍然全绿。
  - 建议：只改测试。设备 major 30、插件 `obs_major=33` 必须拒绝（保持现有 `ProtocolError` 即可）。不要删掉 major 相等检查。

### 非阻断（Major / Minor）

- **R-01（Major，建议与 blocker 同批补测）** 审查包要求安装计划步骤完整。未变异的空闲安装步骤是 `stage_artifact` ×3、`verify_hashes`、`register_entries`。`test_install_plan_when_idle` 只比较 stage 的 role 顺序。M6 删掉后两个动作后仍全绿，计划变成只 stage。补一条完整 `action` 序列即可。产品步骤可以不动。docs/116 §6.1 里的插件加载与只读探测属于隔离机安装核对，本刀非目标没有写进计划。
- **R-02（Major，建议同批补测）** 任务要求安装不强杀 OBS。M2 把四处旗标改成 true 会被杀死。只改 `plan_rollback` 成功返回（`planner.py:103-108`）的 M7 仍全绿，`force_kill_obs` 变成 true。运行中的回滚路径已被 `test_rollback_refuses_when_obs_running` 钉住。补一条：已验证哈希的成功回滚也要 `force_kill_obs` 为 false。
- **R-03（Major，建议同批补测）** 未变异代码在缺少任一种 role 时拒绝。M12 删掉 `roles == ROLES` 后仍全绿，缺 `backup_entry` 的清单变成 `allowed=true`。AC-02 的正例用的是三件齐全的夹具。补一条缺 role 必须拒绝。
- **R-04（Minor，产品缺口）** `artifacts.py:33-36` 用 role 集合比较，只有 `obs_plugin` 限制为 1 件。未变异探针放入两件不同哈希的 workbench 时，两件都会 `stage_artifact`。建议三种 role 都恰好一件。这不放行 OBS 运行中的安装，也不放行未知哈希。
- **R-05（Minor）** `plan_upgrade` 把已装哈希抄进 `restore_point`，不调用 `mark_verified`。探针：未标记验证时，把该恢复点交给 `plan_rollback` 得到 `unverified_rollback_target`。这与 AC-04 的 fail-closed 一致。调用方要在安装验证之后自行 `mark_verified`，失败回滚才走得通。不要为了把恢复点自动变成已验证而放宽回滚门禁。
- **R-06（Minor，文档卫生）** README 与 `P7-S5.md` 只更新了 S5 已合并、S6 为下一刀，仍写客户安装另授权。没有宣称 OBS/G2 或客户安装已通过。`P7-S6-verification.txt` 与本次 8 OK 一致，但是作者自述。

- 修复复核与版本：**无**（首次独立审查，tip `bca50b6`）。B-01、B-02、B-03 修复后需对新 tip 复审；至少重跑 M8、M9、M10，确认 `30.2.1` 仍为 supported、混合未知哈希被拒绝且无 steps、设备 30 + 插件 33 被拒绝。M6 / M7 / M12 建议同批补上，不作为本次关闭条件。
- 未检查/未测及原因：
  - 未启动 OBS、GPU、独立窗口、客户安装（任务非目标，也按本次约束）；
  - 未跑 `product/tests` 全套件；
  - 未把 docs/116 §6.2 的「同主版本原地升级 / 破坏性契约迁移」当成门禁（AC-03 只要求先写恢复点再替换）；
  - 未要求计划里出现插件加载或只读探测（§6.1 第 4 步是隔离机核对，本刀是 G1 规划）；
  - 签名供应商与未签名禁入客户机按任务非目标留给后续授权刀；本模块没有签名字段，也不能据此宣称未签名包已被挡住；
  - docs/116 §3.1 的 SBOM 不在本刀三类 role（工作台、插件、备份入口）里；
  - 并发未测（本模块没有锁）。
- 结论：**changes_requested**（3 个 Blocker：B-01 是 major 命中未钉住的假绿，产品按 `{30, 33}` 判定与 AC 一致；B-02 是混合回滚目标未钉住的假绿，产品逐哈希拒绝与 AC 一致；B-03 是插件大版本分列未钉住的假绿，产品会拒绝错 major）。规定变异里，OBS 运行仍安装、四处 `force_kill` 改成 true、回滚完全不查哈希、升级不写恢复点、把 31 标成 supported，都已被杀死。本 review 为独立审查记录，**不代替 QA 与合并/发布授权**。

## 修复复核

- 对象：`git rev-parse HEAD` = `84dde1bce3c9967480c131ac66cae44b2cb91596`（`84dde1b`，晚于首次审查 tip `bca50b6`）。分支 `codex/p7-s6-install-pack`。该提交改 `product/tests/test_s6_install.py`（major 补丁号、完整安装步骤、插件 major 不一致、缺 role、重复 workbench、混合回滚、成功回滚的 `force_kill_obs`）和 `product/yx_cwb_s6/artifacts.py`（每种 role 恰好一件）。`matrix.py` 与 `planner.py` 未改。相对 `origin/main...HEAD` 仍无 `contracts/`。审查者非作者；变异在 `%TEMP%\s6re-review`（复制 `product/yx_cwb_s6` 与 `test_s6_install.py`）。结束时上述产品文件与测试文件的 SHA-256 与开始时一致。未改产品代码，未 commit / push / merge，未写 evidence JSON。
- 命令：`python -B -m unittest discover -s product/tests -p "test_s6_*.py" -v` → **Ran 11 tests in 0.000s / OK**（仓库内与临时副本基线一致）。作者日志也是 11 OK，并自述 M6–M12 已杀死；该日志不是本复核证据。
- 新测试钉的是上次缺口：
  1. `test_supported_majors_by_major_not_patch` 断言 `30.0.0` / `30.2.1` / `33.0.3` / `33.1.0` 为 supported，`29.0.0` / `31.0.0` / `32.0.0` 为 `obs_major_unsupported`。
  2. `test_rollback_only_verified_hashes` 对「已验证 `a`×64 + 未知 `f`×64」要求 `allowed` 为 false、`reason` 为 `unverified_rollback_target`、返回值没有 `steps`。成功回滚同时要求 `force_kill_obs` 为 false。
  3. `test_install_rejects_plugin_major_mismatch` 在设备 `30.0.0` 上安装 `_release(33)`，要求 `ProtocolError`。
  4. `test_install_plan_when_idle` 要求 action 序列含三次 `stage_artifact` 之后的 `verify_hashes` 与 `register_entries`。
  5. `test_install_rejects_incomplete_release_set` 对缺 `backup_entry` 要求 `ProtocolError`。
  6. `test_install_rejects_duplicate_role` 对第二件 workbench 要求 `ProtocolError`。`validate_release_set` 对 `ROLES` 里每个 role 都 `count == 1`。

未变异探针：`30.2.1` 与 `33.1.0` 为 supported；`29.0.0`、`32.0.0`、`31.1.0` 为 unsupported。混合回滚无 steps。设备 30 + 插件 33 为 `plugin obs_major mismatch`。缺 `backup_entry` 被拒绝。重复 workbench / backup_entry / obs_plugin 分别为 `exactly one workbench`、`exactly one backup_entry`、`exactly one obs_plugin`。空闲安装步骤以 `verify_hashes`、`register_entries` 结尾。成功回滚的 `force_kill_obs` 为 false。

### 变异（临时副本，改完即还原）

| 状态 | 变异 | 测试结果 |
|---|---|---|
| 被杀死 | **M6** 安装步骤删掉 `verify_hashes` 与 `register_entries` | `test_install_plan_when_idle`（action 列表缺这两步） |
| 被杀死 | **M7** 只把回滚成功返回的 `force_kill_obs` 改成 true | `test_rollback_only_verified_hashes` |
| 被杀死 | **M8** 至少一条哈希已验证就放行其余 | 同上，混合目标的 `allowed` 变成 true |
| 被杀死 | **M9** 删掉插件 `obs_major` 必须等于设备 major | `test_install_rejects_plugin_major_mismatch`（`ProtocolError` 未抛出） |
| 被杀死 | **M10** 只认 `"30.0.0"` 与 `"33.0.3"` | `test_supported_majors_by_major_not_patch`（`30.2.1` 变成 unsupported） |
| 被杀死 | **M12** 删掉集合相等，并删掉「每种 role 恰好一件」循环 | `test_install_rejects_incomplete_release_set` 与 `test_install_rejects_duplicate_role` |
| 存活（行为未放宽） | **M12-set-only** 只删 `set(roles) == ROLES` | 11 个测试仍绿。探针：缺 `backup_entry` 仍由 `exactly one backup_entry` 拒绝；三种重复 role 仍拒绝 |
| 存活（更窄，不作为新 blocker） | **只计数 workbench** | 11 个测试仍绿。探针：第二件 workbench 仍拒绝；第二件 `backup_entry` 或第二件 `obs_plugin` 变成 `allowed=true` 并进入 stage |

- **B-01 关闭。** M10 被杀死。未变异代码上 `30.2.1` 与 `33.1.0` 为 supported，`29.0.0` 与 `32.0.0` 为 unsupported。矩阵仍是 `{30, 33}`，判定函数未改。
- **B-02 关闭。** M8 被杀死。混合目标拒绝且没有 steps。逐哈希检查未改。
- **B-03 关闭。** M9 被杀死。设备 major 30、插件 `obs_major=33` 拒绝。
- **R-01 关闭。** M6 被杀死。空闲安装的 action 序列包含 `verify_hashes` 与 `register_entries`。
- **R-02 关闭。** M7 被杀死。成功回滚的 `force_kill_obs` 为 false。
- **R-03 关闭。** 放行缺 role 的 M12 被杀死。只删集合相等的那一行不再打开缺口，因为恰好一件的循环仍要求每个 role 出现一次。
- **R-04 关闭（产品）。** 未变异代码对三种 role 的重复件都拒绝。删掉整个恰好一件循环会被 `test_install_rejects_duplicate_role` 杀死。用例本身只构造了第二件 workbench；把循环收成只数 workbench 后测试仍绿，重复备份入口或第二份插件会放行。这是残余测试缺口，产品循环已经覆盖 `ROLES`。不新开 blocker。若以后补测，对 `backup_entry` 与 `obs_plugin` 各加一件不同哈希的重复件即可。
- **R-05、R-06 仍在，不阻断。** 升级恢复点仍不会自动 `mark_verified`。README 仍写客户安装另授权。作者日志与本次 11 OK 一致，仍是作者自述。
- 无新增 blocker。
- 结论：**reviewed**（B-01、B-02、B-03 关闭；R-01、R-02、R-03、R-04 关闭）。本段是对 `84dde1b` 的独立修复复核，**不代替 QA，也不构成合并或发布授权**。
