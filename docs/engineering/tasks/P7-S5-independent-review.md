# P7-S5 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-s5-delivery-backup`，tip `353b59b4e35904b0e865a1e4dc0a2da641bde631`（`git rev-parse HEAD`，短号 `353b59b`）。相对 `origin/main...HEAD` 2 个提交：`25a29a0` feat（产品、测试、任务卡与作者日志），`353b59b` docs（只改 `P7-S5.md` 的 PR #9 链接，1 行）。`25a29a0..HEAD` 的 diff 只有这一行。
  - 变更文件（12）：`product/yx_cwb_s5/{__init__,manifest,package,protocol,restore,verify}.py`、`product/tests/test_s5_backup.py`、`docs/engineering/tasks/P7-S5.md`、`P7-S5-review-package.md`、`P7-S5-verification.txt`、README 状态行、`P7-S4.md` 合并状态行。`git diff --name-only origin/main...HEAD` **无 `contracts/`**。
  - 原始任务/设计：`docs/engineering/tasks/P7-S5.md`（AC-01..AC-04）、`P7-S5-review-package.md`、docs/117、docs/116 §5、docs/119 §1 S5。PR：https://github.com/yxsj-tst/yx-color-workbench/pull/9
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查者非作者；只读源码与测试。变异与探针在仓库外临时副本（`%TEMP%\s5mut-base` 干净副本，`%TEMP%\s5mut-work` 逐项重做）执行。结束时仓库内 `product/yx_cwb_s5` 六个文件的 SHA-256 与开始时一致。未改仓库产品代码；未启动 OBS/GPU/UI；未 push、未合并、未写 evidence JSON、未 commit。本文件是本次唯一写入的审查记录。
- 检查范围（AC符合性/实现正确性）：
  - AC-01..AC-04 与测试的对应及变异存活情况；
  - 未变异副本上的布局、外置哈希、身份四元组、自证迁移、半写入回滚、资源内容哈希（独立探针，不是只看自环往返）；
  - 越界扫描：`product/yx_cwb_s5` 使用 `hashlib` / `io` / `json` / `zipfile` / `dataclasses` / `copy`，以及 `yx_cwb_s2.grade_state`（复用 S2 `grade_state.v0`）。无 UI toolkit、socket、OBS、GPU。diff 无 `contracts/`。README 仍写「客户安装另授权」，没有把本刀写成 G2 或客户机通过。
  - 已执行：`python -B -m unittest discover -s product/tests -p "test_s5_*.py" -v` → **Ran 9 tests / OK**。与作者 `P7-S5-verification.txt` 的 9 OK 一致；该文件仍是作者日志，不是本审查证据。未跑全产品套件（本刀是新包，不改既有产品模块）。
- 发现：

### AC-01..AC-04 对照

| AC | 实现是否符合 | 测试是否钉住（无假绿） | 结论 |
|---|---|---|---|
| AC-01 合法绑定与 grade/资源 → `.yxcb` 与匹配的外置 sha256；根上有 manifest/grade/resources/integrity | 符合 docs/117 的 ZIP 根布局。探针：包长 1712 字节；外置文本等于 `{sha256}  backup.yxcb\n`；根上为 `manifest.json`、`grade/filter-1.json`、`resources/index.json`、`resources/<sha256>`、`integrity/files.sha256`；`format` 为 `yx-color-workbench.delivery-backup.v0`，`format_version` 为 0；构建结果无盘符路径。任务卡里的「128+」没有单独的 128 字节头；审查包把本条收成 ZIP 布局 + 外置 sha256 | **钉住外置哈希与根文件存在。** 跳过外置比较（M1）被 `test_external_hash_mismatch` 杀死。布局用例还要求 sidecar 含包哈希且 `verify` 为 ok | 已钉住 |
| AC-02 完整包通过；缺 required 资源（B01）、篡改 grade（B02）、未来 schema 无迁移（B05）→ 稳定诊断码 | B01/B02/B05 的空迁移路径符合。B01 为 `missing_required_resource`，B02 为 `integrity_mismatch`，B05 为 `future_schema`。资源内容与清单 sha256 不一致时，未变异代码返回 `resource_hash_mismatch`（外置哈希和包内 integrity 已按新字节重算）。**另外**：`schema_supported` 把包内 `compat.migrations` 当成批准表。`grade_state=9`、`binding=0`、迁移记录 `{from_grade_state:9,to_grade_state:0}` 时，校验为 ok，恢复门禁放行并 `commit` 到 revision 3。没有本地批准表，也没有迁移变换；正文仍用 S2 v0 校验。`binding=9` 或两者都是 9 时仍为 `future_schema` | **B01/B02/B05 的空迁移用例钉住。** 忽略缺 required（M2）被 B01 杀死；去掉逐文件 integrity 比较（M6）被 B02 杀死；`schema_supported` 恒真（M7）被 B05 杀死。收紧成「只接受 schema 0」（M8）仍全绿。去掉资源内容哈希（M10）仍全绿 | B01/B02/无迁移的 B05 已钉。自证迁移会放行并完成恢复（见 B-02）。资源内容哈希未钉（见 R-02） |
| AC-03 推流中或绑定不在本机清单（B03/B04）→ 阻止/拒绝，不进入写状态 | 符合当前实现。创建路径在推流或录制时抛 `ProtocolError`。恢复门禁先看校验失败，再看推流/录制，再比四元组 `(filter_instance_id, source_uuid, obs_context_id, install_id)`。不匹配则 `device_mismatch`，且 `restore_point` 仍为空。`display_name` 不参与匹配，与 docs/117「仅显示」一致。探针：只改 install、只改 context、只改 filter、只改 source，四种都是 `device_mismatch` 且不建恢复点。录制中恢复同样拒绝。坏 sidecar 走 `begin_restore` 时为 `external_hash_mismatch` 且不建恢复点。`device_summary.hostname_hash` 不参与门禁 | **推流恢复、创建时的推流/录制、缺 source、以及「先门禁后快照」钉住。** 推流仍允许恢复（M3）被 B03 杀死；整段清单检查删掉（M4）被 B04 杀死；创建不再看推流/录制（M12）被创建用例杀死；在门禁前写入恢复点（M11）被 B03 的 `restore_point is None` 杀死。只比 `source_uuid`（M4b）、去掉 `install_id`（M4c）、去掉 `obs_context_id`（M4d）、去掉 `filter_instance_id`（M4e）**全部存活**，并且未变异探针里会拒绝的跨设备/错绑定会变成 `restore_point_taken`。恢复路径忽略录制（M9）存活。校验失败分支改成永不进入（M13）存活 | 推流与缺 source 已钉。跨设备身份字段是假绿（见 B-01）。录制中恢复与坏包入口未钉（见 R-01、R-04） |
| AC-04 开始时先建恢复点；半写入中断（B06）后重开回到恢复点，不留半恢复 | 符合当前实现。`begin_restore` 在门禁通过后深拷贝当前 grade 为恢复点，pending 放备份 grade。`simulate_crash_during_apply` 只保持 `applying`，不改 `current_grades`。`reopen_after_crash` 在未提交时把 `current_grades` 拷回恢复点。探针：begin 之后把 current 换成 revision 99，或就地把 revision 改成 77，重开都回到 1，`applying` 为 false。M14 让崩溃模拟把 pending 写入 current 后，现有 B06 仍绿 | **「崩溃后留下新 grade」钉住。** 重开时改提交 pending（M5）被 B06 杀死（断言 3 != 1）。删掉「从恢复点拷回」那一行（M5b）仍全绿，因为官方模拟没有改 current，返回值里的 revision 1 来自从未写过的当前状态。测试读的是返回字典，没有读 `session.current_grades` | 公开模拟上的「不能留下 revision 3」已钉。恢复点拷贝本身未钉（见 R-03）。产品在 current 被弄脏时会回到恢复点 |

### 变异检查汇总（临时副本，19 个）

规定项是：跳过外置哈希、忽略缺 required、推流仍允许恢复、跨设备放行、崩溃不回滚。下表其余项是对照 AC 与 docs/116 §5 / docs/117 追加的。每一项都从干净副本重做，跑完即丢弃。

| 状态 | 变异 |
|---|---|
| 被杀死 | **M1** 跳过外置哈希（`test_external_hash_mismatch`，reason 变成 `ok`）；**M2** 忽略缺 required（B01，`ok` 变成 true）；**M3** 推流仍允许恢复（B03，`allowed` 变成 true）；**M4** 删掉整段设备清单循环（B04，`allowed` 变成 true）；**M5** 崩溃后把 pending 写成当前 grade 并仍报 `rolled_back`（B06，revision 3 != 1）；**M6** 去掉逐文件 integrity 比较（B02）；**M7** `schema_supported` 恒为 true（B05）；**M11** `begin_restore` 在门禁前写入恢复点（B03，`restore_point` 非空）；**M12** 创建不再拒绝推流/录制 |
| **存活** | **M4b** 只比较 `source_uuid`，reason 仍写 `device_mismatch`；**M4c** 两边都去掉 `install_id`；**M4d** 两边都去掉 `obs_context_id`；**M4e** 两边都去掉 `filter_instance_id`；**M5b** 重开时不从恢复点拷回 current；**M9** 恢复门禁只看 `streaming`、不看 `recording`；**M10** 去掉资源内容与清单 sha256 的比较；**M13** 校验失败分支改成永不进入 |
| 存活（收紧，用来证明缺口没有用例） | **M8** `schema_supported` 只接受 schema 0，不再阅读包内 `migrations`。9 个测试仍绿 |
| 存活（对照，说明半写入落地后现有断言有效） | **M14** `simulate_crash_during_apply` 把 pending 写入 current，回滚代码保留。B06 仍绿 |

M4b/M4c/M4d/M4e 的变异副本探针（source 仍是包里的 `source-1` 时）：

| 变异 | install 不同 | context 不同 | filter 不同 | source 不同 |
|---|---|---|---|---|
| 未变异 | 拒绝，无恢复点 | 拒绝，无恢复点 | 拒绝，无恢复点 | 拒绝，无恢复点 |
| M4b 只比 source | 放行并建恢复点 | 放行并建恢复点 | 放行并建恢复点 | 拒绝 |
| M4c 去掉 install | 放行并建恢复点 | 拒绝 | 拒绝 | 拒绝 |
| M4d 去掉 context | 拒绝 | 放行并建恢复点 | 拒绝 | 拒绝 |
| M4e 去掉 filter | 拒绝 | 拒绝 | 放行并建恢复点 | 拒绝 |

### Blocker（须修后再复核）

- **B-01（AC-03 跨设备 / 绑定身份是假绿；产品四元组是对的）**
  - 文件：`product/yx_cwb_s5/restore.py:43-62`；`product/tests/test_s5_backup.py:162-175`。
  - 复现：M4b、M4c、M4d、M4e 下 9 个测试仍全绿。B04 只把清单里的 source 换成 `other-source`，filter / context / install 与包一致，所以「整段删掉」会被杀死，「只改身份字段的一部分」不会。
  - 未变异代码上的对照：同一 `source_uuid`，只改 `install_id`、只改 `obs_context_id`、或只改 `filter_instance_id`，都是 `device_mismatch`，`restore_point` 为空。M4b 把这三例都放行，并且 `reason` 为 `restore_point_taken`。
  - 影响：docs/116 §5.5 要求 A 客户包到 B 设备默认拒绝；docs/117 的匹配键是 UUID / install / context，`display_name` 仅显示。AC-03 要求绑定不在本机清单时拒绝且不进入写状态。现有用例钉住的是「source 不存在」。跨设备（source 还在、install 或 context 不同）以及错滤镜实例可以进入写恢复点，测试仍然全绿。
  - 建议：只改测试。source 保持 `source-1`，分别断言另一种 `install_id`、另一种 `obs_context_id`、另一种 `filter_instance_id`：`allowed` 为 false，`reason` 为 `device_mismatch`，`restore_point` 为 None。三条一起才能同时杀死 M4b/M4c/M4d/M4e。不要改四元组实现。

- **B-02（未来 schema 可由包内 migrations 自证；产品会校验通过并提交恢复）**
  - 文件：`product/yx_cwb_s5/manifest.py:93-106`；`product/tests/test_s5_backup.py:132-141`。
  - 复现：未变异副本上构建 `schema_versions.grade_state=9`、`binding=0`、`migrations=[{from_grade_state:9,to_grade_state:0}]`。`verify_delivery_backup` 为 `ok/ok`。`begin_restore` 为 `restore_point_taken`。`commit_restore` 为 `committed`，grade revision 为 3。M8 把该函数收成只接受 schema 0 后，9 个测试仍绿。
  - 对照：同一构建但 `migrations` 为空时为 `future_schema`（B05，M7 已杀死）。`binding=9`，以及 grade 与 binding 都是 9 并带上述迁移记录时，也是 `future_schema`。洞只在「grade 超前、binding 仍是 0、包自己声明一条从该 grade 版本迁到 0」。
  - 影响：docs/116 §5.5 写的是只沿已批准迁移表升级，无迁移则拒绝。docs/117 §5 第 6 步是「可迁移或精确匹配」，指的是本读取器能迁移。v0 没有本地批准表，也没有把正文从 schema 9 变到 schema 0 的变换；放行之后仍用 `validate_grade_state` 把正文当 v0 读。因此一份把清单标成未来 schema、正文仍是 v0 的包可以绕过 B05 并写回 grade。正文若不是 v0，后面会落到 `invalid_package`，那条仍是拒绝，但诊断码不再是 `future_schema`。
  - 建议：批准表放在产品里，v0 用空表。`schema_supported` 在精确等于 0 时返回 true；否则只有本地表里的 `(from, to)` 才返回 true。不要用包内 `migrations` 授权自己。保留 `build_delivery_backup` 能造出 schema 9 包，这样 B05 夹具不用改。补一条：自证迁移的包 `reason` 为 `future_schema`，`begin_restore` 不建恢复点。

### 非阻断（Major / Minor）

- **R-01（Major，建议与 blocker 同批补测）** docs/116 §5.3/§5.4 要求推流或录制中都停止。创建路径两条都被 `test_blocks_create_while_streaming` 钉住（M12 被杀死）。恢复路径的实现也会拒绝录制（探针：`recording=True` → `streaming_or_recording`，无恢复点），但用例只设了 `streaming=True`。M9 存活。补一条 `recording=True` 的 `begin_restore` 即可。
- **R-02（Major，建议同批补测）** docs/117 §5 第 4 步要求 required 资源存在且哈希匹配。存在性被 B01 / M2 钉住。内容哈希在未变异代码上会返回 `resource_hash_mismatch`（探针把 `resources/<sha256>` 换成别的字节，并重写 integrity 与外置哈希，避免被 B02 那条先挡住）。M10 删掉该比较后仍全绿。
- **R-03（Major，建议同批补测）** AC-04 的产品行为是对的：current 被换成 revision 99，或就地改成 77，重开都回到 1。M5（崩溃后提交新 grade）被杀死。M14（模拟函数真的写入 pending）仍绿，说明现有 revision 断言在「半写入已经落到 current」时能保住回滚。M5b 删掉 `restore.py:85` 的拷贝后仍绿，因为 `simulate_crash_during_apply` 不改 current，而 B06 只断言返回字典。建议让崩溃模拟或测试在重开前把 current 写成半新 revision，并断言 `session.current_grades` 回到恢复点、`applying` 为 false。产品拷贝逻辑可以不动。
- **R-04（Major）** 未变异的 `begin_restore` 对坏 sidecar 返回 `external_hash_mismatch`，且不建恢复点。M13 把 `restore.py:39-40` 的失败返回改成永不进入后，9 个测试仍绿。按代码，此时 `manifest` 为空，后面读 `bindings` 会抛错，不会静默提交。校验函数本身被 AC-02 钉住；缺的是恢复入口。补一条坏 sidecar 的 `begin_restore` 即可。
- **R-05（Minor）** `restore.py:61-62` 的 `source_missing` 不可达：四元组已经包含 `source_uuid`，对不齐时先返回 `device_mismatch`。B04 锁定的诊断码就是 `device_mismatch`。与「拒绝」一致。不必为了走到这个分支而拆开四元组。
- **R-06（Minor）** 构建器把 `includes_service_notes` 写成 false，`customer_safe` 写成 true。探针：`includes_service_notes=true` 可以通过 `validate_manifest`；`customer_safe=false` 会拒绝。docs/116 §5.6 是默认不含服务笔记。构建器符合默认值。校验器没有拒绝 true。
- **R-07（Minor）** `commit_restore` 之后 `restore_point` 仍在。探针：提交后再 `abort_restore`，grade 回到 revision 1，`committed_grades` 被清掉。AC 没有要求成功后不可撤销。若提交必须粘住，需要在提交后拒绝 abort，或清掉恢复点。
- **R-08（Minor）** 校验器没有路径黑名单。构建器探针的成员名都是相对路径。docs/117 禁止绝对盘符、密钥、cookie；本刀构建器不写这些。读取侧只要求哈希自洽。与「纯逻辑、无客户安装」的范围一致，留给以后的包内容策略。
- **R-09（Minor）文档卫生。** README 与 `P7-S4.md` 只更新了 S4 已合并、S5 为下一刀，没有宣称 OBS/G2 或客户安装已通过。`P7-S5-verification.txt` 与本次 9 OK 一致，但是作者自述。B02 用例里算出的 `lines` 没有写入，真正写入的是旧 integrity；M6 已被这条旧 integrity 杀死，死变量不改变结论。

- 修复复核与版本：**无**（首次独立审查，tip `353b59b`）。B-01、B-02 修复后需对新 tip 复审；至少重跑 M4b、M4c、M4d、M4e，并重跑「schema 9 + 包内 from 9 to 0」探针，确认恢复被拒绝且不建恢复点。M9/M10/M5b 建议同批补上，不作为本次关闭条件。
- 未检查/未测及原因：
  - 未启动 OBS、GPU、独立窗口、客户安装（任务非目标，也按本次约束）；
  - 未跑 `product/tests` 全套件；
  - 未把 compat 的 `min_product_version` / `max_product_version` 区间当成门禁（docs/117 的六步校验没有单独的版本号区间步；版本过新落在 schema 上）；
  - 并发未测（本模块没有锁）；
  - 没有签名。双层哈希是校验和，更新外置哈希和包内 integrity 后，改过的正文会变成另一个自洽包。这与 docs/117 的草案一致，不单列缺陷。
- 结论：**changes_requested**（2 个 Blocker：B-01 是跨设备身份未钉住的假绿，产品四元组与 AC 一致；B-02 是包内 migrations 自证导致未来 schema 被校验通过并提交）。规定变异里，外置哈希、缺 required、推流放行、整段删掉设备清单、崩溃后提交新 grade，都已被杀死。本 review 为独立审查记录，**不代替 QA 与合并/发布授权**。

## 修复复核

- 对象：`git rev-parse HEAD` = `fc47e8e39d534905b62a39af133daeffd20c934b`（`fc47e8e`，晚于首次审查 tip `353b59b`）。分支 `codex/p7-s5-delivery-backup`。该提交改 `manifest.py`（本地空的 `APPROVED_MIGRATIONS`，不再读包内 `migrations`）、`restore.py`（`simulate_crash_during_apply(dirty_current=True)` 把 pending 写入 current）和 `test_s5_backup.py`。身份四元组的比较代码没有改。相对 `origin/main...HEAD` 仍无 `contracts/`。审查者非作者；变异在 `%TEMP%\s5re-base` / `%TEMP%\s5re-work`（复制 `product/`）。结束时仓库内 `product/yx_cwb_s5` 六个文件的 SHA-256 与开始时一致。未改产品代码，未 commit / push / merge，未写 evidence JSON。
- 命令：`python -B -m unittest discover -s product/tests -p "test_s5_*.py" -v` → **Ran 12 tests in 0.006s / OK**（仓库内与临时副本基线一致）。作者日志也是 12 OK，该日志不是本复核证据。
- 新测试钉的是上次缺口，不是空断言：
  1. `test_b04_identity_tuple_mismatches_rejected` 在 source 仍为 `source-1` 时分别换 `install_id`、`obs_context_id`、`filter_instance_id`，并保留原来的缺 source。每一例都要求 `device_mismatch` 且 `restore_point` 为空。
  2. `test_b05_package_migrations_cannot_self_authorize` 构建 schema 9 + 包内 `{from_grade_state:9,to_grade_state:0}`：`verify` 为 `future_schema`，`begin_restore` 不建恢复点。
  3. `test_b03_streaming_and_recording_block_restore` 对 `streaming=True` 与 `recording=True` 都要求拒绝且无恢复点。
  4. `test_required_resource_content_hash` 换掉 LUT 字节并重写 integrity 与外置哈希，要求 `resource_hash_mismatch`。
  5. `test_b06_crash_returns_to_restore_point` 用 `dirty_current=True`，先看到 current revision 3，重开后返回值和 `session.current_grades` 都回到 1。
  6. `test_begin_restore_rejects_bad_sidecar_without_restore_point` 要求 `external_hash_mismatch` 且无恢复点。

未变异副本探针：schema 9 + 包内自证迁移时 `verify` 为 `future_schema`，`begin_restore` 为 `allowed=False` / `future_schema` / `restore_point=None`。精确 schema 0 仍为 `ok`。

### 变异（临时副本，改完即还原）

| 状态 | 变异 | 测试结果 |
|---|---|---|
| 被杀死 | **M4b** 只比较 `source_uuid` | `test_b04_identity_tuple_mismatches_rejected`（`other-install` 被放行） |
| 被杀死 | **M4c** 去掉 `install_id` | 同上，`other-install` |
| 被杀死 | **M4d** 去掉 `obs_context_id` | 同上，`other-ctx` |
| 被杀死 | **M4e** 去掉 `filter_instance_id` | 同上，`other-filter` |
| 被杀死 | **M9** 恢复门禁不看录制 | `test_b03_streaming_and_recording_block_restore` |
| 被杀死 | **M10** 去掉资源内容哈希 | `test_required_resource_content_hash` |
| 被杀死 | **M5b** 重开时不从恢复点拷回 | `test_b06_crash_returns_to_restore_point`（revision 3 != 1） |
| 被杀死 | **M13** 校验失败分支永不进入 | 坏 sidecar 用例报错；自证迁移的 `begin_restore` 也不再干净拒绝 |
| 被杀死 | **Mself** 再次用包内 `migrations` 授权 schema 9 | `test_b05_package_migrations_cannot_self_authorize` |

- **B-01 关闭。** M4b、M4c、M4d、M4e 被杀死。source 不变时，install、context、filter 任一不在本机清单都会拒绝，并且不建恢复点。四元组实现未改。
- **B-02 关闭。** 未变异探针拒绝自证迁移且不建恢复点。把 `schema_supported` 改回信任包内 `migrations`（Mself）被新用例杀死。本地批准表是空的 `APPROVED_MIGRATIONS`。
- **R-01 关闭。** M9 被杀死。录制中恢复与推流中恢复一样被挡住。
- **R-02 关闭。** M10 被杀死。required 资源的内容哈希不再只靠「文件缺失」那一条。
- **R-03 关闭。** M5b 被杀死。半写入落到 current 之后，重开会回到恢复点，并且 `session.current_grades` 被断言。
- **R-04 关闭。** M13 被杀死。坏 sidecar 的恢复入口拒绝且不建恢复点。
- **R-05..R-09 仍在，不阻断。** `source_missing` 仍不可达；`includes_service_notes=true` 仍能通过清单校验；提交后 `abort_restore` 仍可撤销；读取侧仍无路径黑名单。这些不在本次关闭条件里。
- 无新增 blocker。
- 结论：**reviewed**（B-01、B-02 关闭；R-01、R-02、R-03、R-04 关闭）。本段是对 `fc47e8e` 的独立修复复核，**不代替 QA，也不构成合并或发布授权**。
