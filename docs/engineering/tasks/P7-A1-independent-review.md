# P7-A1 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-a1-isolation-acceptance-pack`，tip `72dfd6069d4d78e0202b280de809982b717698e5`（`git rev-parse HEAD`，短号 `72dfd60`）。相对 `origin/main...HEAD` 2 个提交：`bcab53aec36dcf9b15b37e31608957ab927a96f7` feat（产品、测试、任务卡、审查包、作者日志、README），`72dfd6069d4d78e0202b280de809982b717698e5` docs（任务卡补上 PR #13 链接）。提交作者是 `1997deng-alt`。
  - 变更文件（10）：`product/yx_cwb_a1/{__init__,catalog,engineering,protocol,session}.py`、`product/tests/test_a1_acceptance.py`、`docs/engineering/tasks/P7-A1.md`、`P7-A1-review-package.md`、`P7-A1-verification.txt`、README 两处状态行。`git diff --name-only origin/main...HEAD` **无 `contracts/`**。
  - 原始任务/设计：`docs/engineering/tasks/P7-A1.md`（AC-01..AC-04）、`P7-A1-review-package.md`、docs/119 §2（含 §2.3 非验收）、docs/116 私有路径与发布绑定。PR：https://github.com/yxsj-tst/yx-color-workbench/pull/13
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查者非作者；只读源码与测试。变异与探针在仓库外临时副本（`%TEMP%\a1mut-review`，每项从干净的 `product/` 副本重做）执行。结束时仓库内 `product/yx_cwb_a1` 五个文件与 `product/tests/test_a1_acceptance.py` 的 SHA-256 与开始时一致：

  | 文件 | SHA-256 |
  |---|---|
  | `product/yx_cwb_a1/__init__.py` | `0acb11048c97bf98423c0315744982b78b3be20d26558e1eb2c5ee52e5760edc` |
  | `product/yx_cwb_a1/catalog.py` | `a6a504536b8c6d223801a107b657ef2365fe9d0e6d7cbbc1b4ee55b88d0e33fe` |
  | `product/yx_cwb_a1/engineering.py` | `6cd31b72b3d5144d499548ceca0b97a898d758e27874d19b211a7b1e03676b0d` |
  | `product/yx_cwb_a1/protocol.py` | `1aafd13ae96c9dba5bbef75aec67d33d383177890e5deeedaf4fcdb2d180970c` |
  | `product/yx_cwb_a1/session.py` | `313a73c61a39f07070df3414a38607d9a16086845861b913369382624fc30487` |
  | `product/tests/test_a1_acceptance.py` | `749a36dbff2702156369239c50c5a42c801d979f3c40a03bef0490599b85a7cc` |

  未改仓库产品代码；未启动 OBS/GPU/UI；未 push、未合并、未写 evidence JSON、未 commit。本文件是本次唯一写入的审查记录。
- 检查范围（AC符合性/实现正确性）：
  - AC-01..AC-04 与测试的对应及变异存活情况；
  - 未变异副本上的目录、禁路径、缺 `yx_cwb_s6`、portable CI、授权下的 `not_run` / 混合功能项、工程项 fail、失败与缺项旗标、N01（独立探针）；
  - 越界扫描：`product/yx_cwb_a1` 无 `subprocess`、`socket`、OBS 启动或杀进程。diff 无 `contracts/`。README 仍写「客户安装另授权」和「无 OBS 时不得宣称隔离验收通过」。任务卡自己写明 G1、未跑隔离 OBS、未签客户安装。
  - 已执行：`python -B -m unittest discover -s product/tests -p "test_a1_*.py" -v` → **Ran 10 tests in 0.016s / OK**。临时副本基线 **Ran 10 tests in 0.012s / OK**。与作者 `P7-A1-verification.txt` 的 10 OK 数字一致；该文件是作者日志，不是本审查证据。未跑全产品套件（本刀是新包，不改既有产品模块）。
- 发现：

### AC-01..AC-04 对照

| AC | 实现是否符合 | 测试是否钉住（无假绿） | 结论 |
|---|---|---|---|
| AC-01 目录固定覆盖 §2.1 五条、§2.2 三条、§2.3 三条；S1–S6 包名清单齐全 | 符合当前实现。`F01`–`F05`、`E01`–`E03`、`N01`–`N03` 与 docs/119 §2.1–§2.3 的五条、三条、三条对应。`REQUIRED_PRODUCT_PACKAGES` 为 `yx_cwb_s1`…`yx_cwb_s6` | **ID 与包名元组已钉。** 从元组删掉 `yx_cwb_s6`（K5）被 `test_catalog_covers_section_two` 杀死 | 常量已钉。求值器仍可跳过 s6，见 B-02 |
| AC-02 禁路径命中、缺包或 CI 未绿时 fail；健康树且 CI 输入为真时可 all_pass | 未变异代码符合。`e01_ok = portable and windows`。禁路径四条前缀与 `tools/ci/repo_checks.py` 的 `PRIVATE` 相同，另加「路径恰好等于去掉斜杠的前缀」。缺任一包目录会 `ProtocolError`，E03 fail。本仓库 663 个已跟踪路径扫描命中为空；注入 CI 双真时工程报告 `all_pass` | **windows 未绿、三条夹具路径、整个 `product/` 为空，已钉。** 只把 portable 当作未绿（S5）、只缺 `yx_cwb_s6`（S4）、把扫描收成三条夹具全路径（S6）、删掉 `.ci-output/`（S7）仍全绿 | 假绿见 B-02、B-03、B-04。大小写变体是当前产品缺口，见 B-07 |
| AC-03 无隔离授权时功能 pass 被拒；全 not_run + 工程 pass → `engineering_ready` 且 `isolation_pass=false` | 未变异代码符合。`record_functional` 在 `result=="pass"` 且未授权时抛 `ProtocolError`。未授权、工程全 pass、功能全 `not_run` 时 status 为 `engineering_ready`，`isolation_pass` 为 false，`customer_install_authorized` 为 false | **未授权这条已钉。** 删掉授权检查（K1）被杀死。把 `engineering_ready` 的 `isolation_pass` 改成字面量 `True`（K2）被杀死。授权打开后仍把该旗标设成 `self.isolation_authorized`（S1）全绿 | 未授权已钉。授权打开后的 `engineering_ready` 仍可 `isolation_pass=true`，见 B-01 |
| AC-04 仅当隔离授权且功能与工程全 pass → `isolation_pass`；非验收项冒充 pass 被拒；客户安装授权仍为 false | 未变异代码符合。`isolation_pass` 分支同时要求 `e_all`、`f_all_pass`、`isolation_authorized`。五处返回的 `customer_install_authorized` 都是 false。`record_functional("N01")`、`record_engineering("N01")`、`reject_non_acceptance_as_pass` 都抛 `ProtocolError`。E01 记为 fail 时裁决 `status=fail` 且 `isolation_pass=false` | **成功路径的 `isolation_pass=true` 与 `customer_install_authorized=false` 已钉（K7）。** `record_functional("N01")` 已钉（K3）。去掉「功能必须全 pass」（S2、S3）、失败/缺项两处把两个旗标设为 true（S8）、`record_engineering` 一律存成 pass（S9）仍全绿 | 假绿见 B-01、B-05、B-06。N01 的工程入口见 R-01 |

### 变异检查汇总（临时副本）

规定项是：去掉「功能 pass 需 isolation_authorized」、`engineering_ready` 仍 `isolation_pass=true`、允许 N01 记功能 pass、缺 `yx_cwb_s6` 仍 E03 pass、禁路径扫描不认 `runtime-private`。下表其余项是对照 AC 追加的。每一项都从干净副本重做。临时副本基线与仓库内命令都是 10 OK。

| 状态 | 变异 |
|---|---|
| 被杀死 | **K1** 删掉功能 pass 的授权检查（`test_functional_pass_requires_isolation_auth`，`ProtocolError` 不再抛出）；**K2** `engineering_ready` 的 `isolation_pass` 改成字面量 `True`（`test_verdict_engineering_ready_without_obs`，`True is not false`）；**K3** `record_functional` 接受 N01（`test_non_acceptance_cannot_count_as_pass`）；**K4** 从 `FORBIDDEN_TREE_PREFIXES` 删掉 `review/runtime-private/`（`test_forbidden_paths_detected`）；**K5** 从包名元组删掉 `yx_cwb_s6`（`test_catalog_covers_section_two`）；**K6** `e01_ok = portable`，不再看 windows（E01 从 fail 变成 pass）；**K7** 成功路径的 `customer_install_authorized` 改成 `True`（`test_verdict_isolation_pass_only_when_authorized_and_all_pass`） |
| **存活** | **S1** `engineering_ready` 的 `isolation_pass` 改成 `self.isolation_authorized`；**S2** 删掉 `f_all_pass` 条件；**S3** 任一功能项为 pass 就进入 `isolation_pass` 分支；**S4** 清单循环直接 `continue` 掉 `yx_cwb_s6`；**S5** `e01_ok = windows`，不再看 portable；**S6** 扫描只认三条夹具全路径；**S7** 删掉 `.ci-output/`；**S8** 缺项与失败两处返回把 `isolation_pass` 和 `customer_install_authorized` 都改成 `True`；**S9** `record_engineering` 忽略入参，一律存 `"pass"`；**S10** `record_engineering` 接受 N01 |

存活变异的探针（同一类输入；未变异列是干净副本）：

| 输入 | 未变异 | 存活变异 |
|---|---|---|
| 授权 true，E01–E03 pass，F01–F05 全 `not_run` | `engineering_ready`，`isolation_pass=false` | S1：status 仍是 `engineering_ready`，`isolation_pass=true`。S2：status 变成 `isolation_pass`，旗标 true |
| 授权 true，E 全 pass，F01 `not_run`，F02–F05 pass | `engineering_ready`，`isolation_pass=false` | S1 / S3：`isolation_pass=true`（S1 的 status 仍是 `engineering_ready`，S3 的 status 是 `isolation_pass`）。S2：status `isolation_pass` |
| 删掉 `yx_cwb_s6` 目录，其余包仍在（s1–s5 共 28 个 `.py`） | E03 `fail`，reason `missing package yx_cwb_s6`，`all_pass=false`，count 0 | S4：E03 `pass`，reason `ok`，`all_pass=true`，count 28 |
| `portable_ci_ok=false`，`windows_ci_ok=true` | E01 `fail`，`ci_not_green`，`all_pass=false` | S5：E01 `pass`，`all_pass=true`，portable 仍打印为 false |
| `review/runtime-private/other.bin`、裸目录 `review/runtime-private`、`.ci-deps/other.h`、`.ci-output/build/a.obj` | 四条都是 hit | S6：命中列表为空。S7：`.ci-output/build/a.obj` 消失，另外三条仍在 |
| 空会话；以及 E 全 pass、F01 fail、其余功能 pass | `incomplete` / `fail`，两个旗标都是 false | S8：两条的 `isolation_pass` 与 `customer_install_authorized` 都是 true |
| 授权 true，E01 记 fail，E02/E03 pass，功能全 pass | 库存结果仍是 fail；裁决 `fail`，`isolation_pass=false` | S9：库存变成 pass；裁决 `isolation_pass`，旗标 true |
| `record_engineering("N01", result="pass")` | `ProtocolError: unknown engineering item` | S10：写入 `engineering["N01"]`，result 为 pass。`record_functional("N01")` 仍拒绝 |

未变异扫描还确认：`Review/runtime-private/secret.json`、`review/Intake/Private/x.png`、`.CI-DEPS/a.h`、`.CI-OUTPUT/a.obj` **不是** hit。`nested/review/runtime-private/secret.json` 也不是 hit（与 `repo_checks` 一样只认前缀开头）。`product/ok.py` 不是 hit。s1–s6 下没有非 `.py` 文件；健康清单 33 个 `.py`（s6 占 5 个）。`git ls-files` 663 条，禁路径命中为空。`release_sha="abc"` 抛 `ProtocolError: release_sha too short`。

### Blocker（须修后再复核）

- **B-01（AC-04 的「功能必须全 pass」是假绿；未授权的 engineering_ready 旗标是钉住的）**
  - 文件：`product/yx_cwb_a1/session.py:94`、`session.py:103-108`；`product/tests/test_a1_acceptance.py:125-132`、`134-147`。
  - 复现：K2（旗标改成字面量 `True`）被杀死，因为现有用例的会话是 `isolation_authorized=False`。S1 把同一旗标改成 `self.isolation_authorized` 后 10 个测试仍全绿。S2 删掉 `f_all_pass` 后仍全绿。S3 改成「任一功能项 pass 即可」后仍全绿。
  - 未变异代码上的对照：授权打开、工程全 pass、功能全 `not_run` 时 status 是 `engineering_ready`，`isolation_pass` 为 false。F01 为 `not_run` 且 F02–F05 为 pass 时同样是 `engineering_ready`，旗标 false。
  - 影响：AC-03 写的是全 `not_run` 时 `isolation_pass=false`。AC-04 写的是只有授权且功能与工程全 pass 才 `isolation_pass`。现有用例只钉住未授权的那一次 `engineering_ready`，以及「已经全 pass」的成功路径。授权打开之后，功能一项都没跑、或只跑了一部分，测试仍然可以给出 `isolation_pass=true`。
  - 建议：只改测试。加两条，都要工程全 pass：① 授权 true、F01–F05 全 `not_run`，断言 status 为 `engineering_ready`、`isolation_pass` 为 false、`customer_install_authorized` 为 false；② 授权 true、F01 为 `not_run`、F02–F05 为 pass，断言 status 不是 `isolation_pass` 且旗标为 false。只补第①条杀不死 S3。不要放宽 `f_all_pass`。

- **B-02（AC-02 缺 `yx_cwb_s6` 时 E03 失败是假绿；包名元组是钉住的）**
  - 文件：`product/yx_cwb_a1/engineering.py:33-36`、`engineering.py:68`；`product/yx_cwb_a1/catalog.py:43-50`；`product/tests/test_a1_acceptance.py:30-33`、`62`、`84-95`。
  - 复现：K5 从元组删掉 `yx_cwb_s6` 会被杀死。S4 让清单循环直接跳过 `yx_cwb_s6`，10 个测试仍全绿。空 `product/` 用例仍会在 `yx_cwb_s1` 上得到 `missing package`，所以 reason 子串还在。健康仓库用例只断言 `inventory_count >= 6`；s1–s5 单独就有 28 个 `.py`。
  - 未变异代码上的对照：只删 `yx_cwb_s6` 目录时 E03 为 fail，reason 为 `missing package yx_cwb_s6`，`all_pass` 为 false。S4 下 E03 为 pass，`all_pass` 为 true，count 28。
  - 影响：AC-02 要求缺包 fail。AC-01 把六个包名钉在常量上，求值器可以不再阅读 s6，测试仍然全绿。`len(inventory) >= len(REQUIRED_PRODUCT_PACKAGES)` 比的是文件个数，不是「每个包都出现」。
  - 建议：只改测试。构造 s1–s5 都在、s6 不在的目录，断言 E03 result 为 fail、reason 含 `yx_cwb_s6`、`all_pass` 为 false。只断言 result 为 fail 并且每个剩余包只有一个 `.py`（一共 5 个文件）杀不死 S4：跳过 s6 之后 `5 >= 6` 仍是 fail。不要从元组里删掉 s6，也不要把阈值改成「有文件即可」。

- **B-03（AC-02 的 portable CI 未绿是假绿；windows 未绿是钉住的）**
  - 文件：`product/yx_cwb_a1/engineering.py:58`；`product/tests/test_a1_acceptance.py:64-73`。
  - 复现：K6 改成只看 portable、不看 windows，被 E01 的 fail 断言杀死。S5 改成 `e01_ok = windows` 后 10 个测试仍全绿。失败用例把 `windows_ci_ok` 设为 false、`portable_ci_ok` 设为 true；通过用例两侧都是 true。没有任何用例把 portable 设为 false。
  - 未变异代码上的对照：portable false、windows true 时 E01 为 fail，reason 为 `ci_not_green`，`all_pass` 为 false。S5 下 E01 为 pass，`all_pass` 为 true，报告里的 `portable_ci_ok` 仍是 false。
  - 影响：docs/119 §2.2 与 AC-02 要求 portable 与适用 windows 都绿。只绿 windows 时工程评估可以 `all_pass`，测试仍然全绿。
  - 建议：只改测试。`portable_ci_ok=false`、`windows_ci_ok=true` 时断言 E01 为 fail、`all_pass` 为 false。不要改成「两侧有一侧绿即可」。

- **B-04（禁路径按目录前缀命中是假绿；删掉 runtime-private 这个前缀会被杀死）**
  - 文件：`product/yx_cwb_a1/engineering.py:16-25`；`product/yx_cwb_a1/catalog.py:35-40`；`product/tests/test_a1_acceptance.py:37-48`、`75-82`。
  - 复现：K4 删掉 `review/runtime-private/` 被 `test_forbidden_paths_detected` 杀死。S6 把扫描改成只认 `review/runtime-private/secret.json`、`review/intake/private/frame.png`、`.ci-deps/sdk/a.h` 这三条夹具全路径，10 个测试仍全绿。S7 只删 `.ci-output/`，10 个测试仍全绿。用例没有出现 `.ci-output`。
  - 未变异代码上的对照：`review/runtime-private/other.bin`、裸目录 `review/runtime-private`、`.ci-deps/other.h`、`.ci-output/build/a.obj` 都是 hit。S6 下这四条都不是 hit。S7 下只有 `.ci-output/build/a.obj` 消失。
  - 影响：AC-02 的禁路径是目录前缀，目录注释写明与 `tools/ci/repo_checks.py` 的四条 `PRIVATE` 对齐。测试钉住的是三个文件名。换一个 `runtime-private` 下的文件名，或去掉 `.ci-output`，E02 可以放过，测试仍然全绿。
  - 建议：只改测试。对四个前缀各断言一个**不是**当前夹具文件名的路径，至少包括 `review/runtime-private/other.bin` 与 `.ci-output/build/a.obj`，并断言裸目录 `review/runtime-private` 是 hit、`product/ok.py` 不是 hit。不要把扫描改成全路径相等。大小写另见 B-07。

- **B-05（失败与缺项裁决的 `isolation_pass` / 客户安装旗标是假绿；成功路径的客户安装旗标是钉住的）**
  - 文件：`product/yx_cwb_a1/session.py:66-75`、`session.py:79-88`；`product/tests/test_a1_acceptance.py:149-156`。成功路径在 `session.py:95-101`，已被 K7 钉住。
  - 复现：S8 把「缺项」和「有失败项」两处返回的 `isolation_pass` 与 `customer_install_authorized` 都改成 true，10 个测试仍全绿。`test_verdict_fail_and_incomplete` 只断言 status 字符串。
  - 未变异代码上的对照：空会话为 `incomplete`，两个旗标都是 false。F01 fail、其余功能 pass、工程全 pass 时 status 为 `fail`，两个旗标都是 false。S8 下这两条的两个旗标都是 true。
  - 影响：AC-04 要求 `isolation_pass` 只在授权且全 pass 时出现，并要求 `customer_install_authorized` 恒为 false。失败裁决和未填完裁决可以把客户安装说成已授权，测试仍然全绿。
  - 建议：只改测试。缺项裁决和失败裁决都断言 `isolation_pass` 为 false、`customer_install_authorized` 为 false。不要在这两处返回 true。最后一处 `functional_incomplete`（`session.py:112-117`）本次没有改；补测时可以一并断言。

- **B-06（AC-04 的「工程全 pass」在裁决入口是假绿；`evaluate_engineering` 自己的 E01 fail 是钉住的）**
  - 文件：`product/yx_cwb_a1/session.py:38-44`、`session.py:77-90`；`product/tests/test_a1_acceptance.py:98-101`、`149-156`、`158-170`。
  - 复现：S9 让 `record_engineering` 忽略入参、一律写入 `"pass"`，10 个测试仍全绿。现有会话用例只用 `result="pass"` 填工程项。`test_import_engineering_report` 导入的是健康仓库报告，并只比较键集合。失败用例失败的是功能项 F01，不是工程项。
  - 未变异代码上的对照：E01 记为 fail、E02/E03 为 pass、功能全 pass、授权 true 时，库存里的 E01 仍是 fail，裁决 status 为 `fail`，`isolation_pass` 为 false。S9 把库存改成 pass，裁决变成 `isolation_pass`。
  - 影响：AC-04 要求工程项也全 pass。`import_engineering_report` 走的是 `record_engineering`。CI 或禁路径已经失败的报告可以被存成 pass，然后在功能项也 pass 时得到 `isolation_pass`，测试仍然全绿。E01/E02/E03 在 `evaluate_engineering` 返回值上的 fail 仍然有用例。
  - 建议：只改测试。授权 true，E01 记 fail、E02/E03 记 pass、功能全 pass，断言库存中的 E01 result 仍是 fail，裁决 status 为 `fail`，`isolation_pass` 为 false，`customer_install_authorized` 为 false。不要改成「工程项有失败也算 pass」。

- **B-07（E02 当前就不折叠大小写；小写前缀本身是钉住的）**
  - 文件：`product/yx_cwb_a1/engineering.py:21-23`；`product/yx_cwb_a1/catalog.py:34-40`；`tools/ci/repo_checks.py:12`、`repo_checks.py:28`。
  - 复现：这不是「删掉正确检查后测试仍绿」的那一类，未变异探针已经放过变体。`Review/runtime-private/secret.json`、`review/Intake/Private/x.png`、`.CI-DEPS/a.h`、`.CI-OUTPUT/a.obj` 都不是 hit。K4 说明小写的 `review/runtime-private/` 前缀删掉会被杀死，所以小写夹具本身不是假绿。
  - 未变异代码上的对照：同名小写路径 `review/runtime-private/other.bin` 与 `.ci-output/build/a.obj` 是 hit。`repo_checks.inspect_file` 使用 `name.lower().startswith(PRIVATE)`，会拒绝上述大小写变体。
  - 影响：目录注释写明与 CI 的四条私有前缀对齐。docs/119 §2.2 禁止 `review/runtime-private` 入库。调用方把大小写不同的同一前缀传进来时，E02 可以为 pass。本 tip 的 `git ls-files` 没有这种路径（663 条，命中为空），所以当前索引是干净的；缺口在扫描函数。
  - 建议：扫描前对路径和前缀做与 CI 相同的大小写折叠，保留「带斜杠的前缀」和「恰好等于去掉斜杠的目录名」两种比较。补一条变体断言，例如 `Review/runtime-private/secret.json` 必须是 hit。不要放宽小写前缀。

### 非阻断（Major / Minor）

- **R-01（Major，建议与 blocker 同批补测）** K3 已经钉住 `record_functional("N01")`。S10 让 `record_engineering` 接受 N01 后 10 个测试仍全绿，探针写入 `engineering["N01"] = pass`。未变异代码抛 `unknown engineering item`。`reject_non_acceptance_as_pass("N02")` 未变异时也会抛。这不把功能目录改成接受 N01。补一条：`record_engineering("N01")`（以及 N02、N03）必须 `ProtocolError`。不要把 N 项并进工程 ID。
- **R-02（Minor）** 产品对 `release_sha="abc"` 抛 `release_sha too short`。通过用例传入 `bdc79b6`，缺包用例传入 `deadbeef`，没有断言回显，也没有短 SHA 用例。本次没有把「删掉长度检查」做成变异。补断言即可，产品检查可以不动。
- **R-03（Minor，范围）** E02 只做四条路径前缀，不调用 `repo_checks` 的凭据正则、二进制后缀或 `.env`。AC-02 的失败条件写的是禁路径、缺包、CI 未绿。不要把 E02 pass 读成「文件正文里没有密钥」。
- **R-04（Minor）** `test_evaluate_engineering_pass_on_repo` 的 E02 用的是手写路径列表，不是 `git ls-files`。本审查另用真实索引探针：663 条，命中为空。这个探针只说明本 tip 的已跟踪树是干净的。
- **R-05（Minor）** `AcceptanceSession` 的字段是公开 dataclass。裁决信任字典里的 result，不再核对 pass 是否经过 `record_functional` 写入。公开 API 的授权检查已被 K1 钉住。不要为了封字段而放宽 pass 门禁。
- **R-06（文档）** README 与任务卡仍写客户安装另授权，并写明无 OBS 时不得宣称隔离验收通过。没有把本刀写成 G2、隔离 OBS 已通过或客户安装已通过。`P7-A1-verification.txt` 与本次 10 OK 的数字一致，仍是作者自述。

- 修复复核与版本：**无**（首次独立审查，tip `72dfd60`）。B-01..B-07 修复后需对新 tip 复审。至少重跑 S1、S2、S3、S4、S5、S6、S7、S8、S9，并重跑 B-07 的大小写探针。关闭时应对上：授权且功能全 `not_run` 仍是 `engineering_ready` 且 `isolation_pass=false`；F01 `not_run`、其余功能 pass 时旗标仍为 false；只缺 `yx_cwb_s6` 时 E03 fail 且 reason 含该包名；portable false / windows true 时 E01 fail；`review/runtime-private/other.bin` 与 `.ci-output/build/a.obj` 是 hit；失败与缺项裁决的两个旗标都是 false；E01 记 fail 时裁决为 fail；`Review/runtime-private/secret.json` 是 hit。K1–K7 应保持被杀死。S10 建议同批补上，不作为本次关闭条件。
- 未检查/未测及原因：
  - 未启动 OBS、GPU、独立窗口、客户安装（任务非目标，也按本次约束）；
  - 未跑 `product/tests` 全套件；
  - 未查询远端 CI。E01 信任调用方传入的两个布尔值和 `release_sha` 字符串。本审查不把注入的 `portable_ci_ok=true` 写成「该 SHA 的 CI 已经是绿的」；
  - 未把签名供应商对接或「未签名不得进客户机」的实装当成缺口（任务非目标）。未变异代码里 `customer_install_authorized` 在五处返回都是 false，但 B-05 说明失败/缺项两处没有被测试钉住；
  - 凭据正文、二进制后缀、`.env` 仍由 `tools/ci/repo_checks.py` 负责，见 R-03；
  - 并发未测（本模块没有锁）。
- 结论：**changes_requested**（7 个 Blocker。B-01 是授权打开后功能未全 pass 仍可 `isolation_pass` 的假绿，产品在未变异代码上会保持 `engineering_ready` 且旗标 false。B-02 是只缺 `yx_cwb_s6` 仍可 E03 pass 的假绿，产品当前会 fail。B-03 是 portable 未绿仍可 E01 pass 的假绿，产品当前会 fail。B-04 是禁路径前缀被三条夹具文件名代替后仍全绿，产品当前按前缀命中。B-05 是失败/缺项裁决可把 `isolation_pass` 和客户安装旗标设为 true 的假绿，产品当前两处都是 false。B-06 是工程项 fail 被存成 pass 后仍可 `isolation_pass` 的假绿，产品当前裁决为 fail。B-07 是当前扫描不折叠大小写，未变异探针已经放过 `Review/runtime-private/...`）。规定变异里，去掉功能 pass 的授权检查、把 `engineering_ready` 的旗标改成字面量 true、`record_functional("N01")`、从元组删掉 s6、从常量删掉 `review/runtime-private/`，都已被杀死。本 review 为独立审查记录，**不代替 QA 与合并/发布授权**。

## 修复复核

- 对象：`git rev-parse HEAD` = `1f20f92e770550b227d51edf5e2b6b9aa3cd1bbf`（`1f20f92`，晚于首次审查 tip `72dfd60`）。分支 `codex/p7-a1-isolation-acceptance-pack`。该提交只改 `product/tests/test_a1_acceptance.py`（授权下的 not_run / 混合功能项、只缺 s6、portable 未绿、禁路径的其他文件名与大小写、失败与缺项旗标、E01 fail、N01–N03 的工程入口、短 SHA）、`product/yx_cwb_a1/engineering.py`（禁路径比较前 `lower()`）、任务卡与作者日志。`session.py` 未改。相对 `72dfd60...HEAD` 与 `origin/main...HEAD` 都无 `contracts/`。审查者非作者；变异在 `%TEMP%\a1re-review`（复制 `product/`，每项从干净副本重做）。结束时仓库内产品文件与测试文件的 SHA-256 与复核开始时一致。`__init__.py`、`catalog.py`、`protocol.py`、`session.py` 的哈希与首次审查记录相同。`engineering.py` 为 `9880b96ef0bdcd4da9e483fc5879b90a06f537d4faf6235d0df31ce232437d08`，`test_a1_acceptance.py` 为 `80f521b2298e856aa4ccc624cb77999f990e5b556a61427ef057129efab81d41`。未改产品代码，未 commit / push / merge，未写 evidence JSON。
- 命令：`python -B -m unittest discover -s product/tests -p "test_a1_*.py" -v` → **Ran 12 tests in 0.021s / OK**（仓库内与临时副本基线一致）。作者日志也是 12 OK，并自述全产品 115 OK；该日志不是本复核证据。未跑全产品套件。
- 新测试钉的是上次缺口：
  1. `test_verdict_authorized_not_run_is_not_isolation_pass`：授权且 F01–F05 全 `not_run` 时 status 为 `engineering_ready`，`isolation_pass` 与 `customer_install_authorized` 为 false；F01 为 `not_run`、其余功能 pass 时 status 不是 `isolation_pass`，旗标为 false。
  2. 只缺 `yx_cwb_s6`（s1–s5 各有一个 `.py`）时 E03 为 fail，reason 含 `yx_cwb_s6`，`all_pass` 为 false，`inventory_count` 为 0。健康仓库清单的键必须含每个 `product/yx_cwb_s*/`。
  3. `portable_ci_ok=false`、`windows_ci_ok=true` 时 E01 为 fail，reason 为 `ci_not_green`，`all_pass` 为 false。
  4. `review/runtime-private/other.bin`、裸目录 `review/runtime-private`、`.ci-output/build/a.obj`、`.ci-deps/other.h` 以及 `Review/runtime-private/secret.json`、`review/Intake/Private/x.png`、`.CI-DEPS/a.h`、`.CI-OUTPUT/a.obj` 都是 hit。`product/ok.py` 不是 hit。`FORBIDDEN_TREE_PREFIXES` 仍是四条。
  5. 空会话的 incomplete 与功能项 fail 的裁决都断言两个旗标为 false。
  6. `test_engineering_fail_blocks_isolation_pass`：E01 记 fail 后库存仍是 fail，裁决 status 为 fail，两个旗标为 false。
  7. `record_engineering("N01"/"N02"/"N03")` 必须 `ProtocolError`。
  8. `release_sha="abc"` 必须 `ProtocolError`（上次 R-02）。

产品侧唯一行为变化是 `engineering.py:21-24`：比较前把路径和前缀转成小写，命中列表仍保留调用方原来的大小写。`lower()` 与 `tools/ci/repo_checks.py` 的 `name.lower().startswith` 一致，并保留「恰好等于去掉斜杠的目录名」。

### 变异（临时副本，改完即还原）

| 状态 | 变异 | 测试结果 |
|---|---|---|
| 被杀死 | **S1** `engineering_ready` 的 `isolation_pass` 改为 `self.isolation_authorized` | `test_verdict_authorized_not_run_is_not_isolation_pass`（旗标变成 true） |
| 被杀死 | **S2** 删掉 `f_all_pass` | 同上（全 `not_run` 的 status 变成 `isolation_pass`） |
| 被杀死 | **S3** 任一功能 pass 即进入 `isolation_pass` 分支 | 同上（混合项的 status 变成 `isolation_pass`） |
| 被杀死 | **S4** 清单循环跳过 `yx_cwb_s6` | 缺包用例的 reason 变成 `incomplete_inventory`；健康清单不再含 `yx_cwb_s6` |
| 被杀死 | **S5** `e01_ok = windows` | portable false 时 E01 变成 pass |
| 被杀死 | **S6** 扫描只认原先三条夹具全路径 | `other.bin` 与 `.ci-output/build/a.obj` 不再是 hit |
| 被杀死 | **S7** 删掉 `.ci-output/` | 3 个失败：目录元组、禁路径用例、E02 hits |
| 被杀死 | **S8** 缺项与失败两处把两个旗标改成 true | `test_verdict_fail_and_incomplete` 与 `test_engineering_fail_blocks_isolation_pass` |
| 被杀死 | **S9** `record_engineering` 一律存 `"pass"` | 库存中的 E01 变成 pass |
| 被杀死 | **S10** `record_engineering` 接受 N01 | `test_non_acceptance_cannot_count_as_pass`（`ProtocolError` 未抛出） |
| 被杀死 | **B7** 去掉 `lower()`，恢复大小写敏感比较 | `Review/runtime-private/secret.json` 不再是 hit |

- **B-01 关闭。** S1、S2、S3 被杀死。`session.py` 仍要求 `e_all and f_all_pass and isolation_authorized`。授权且功能全 `not_run` 的用例得到 `engineering_ready`，`isolation_pass` 为 false。F01 `not_run`、其余 pass 时旗标为 false。
- **B-02 关闭。** S4 被杀死。只缺 `yx_cwb_s6` 时 reason 含该包名，且 `inventory_count` 为 0，所以「跳过 s6 后靠文件个数仍 fail」过不了这条断言。
- **B-03 关闭。** S5 被杀死。portable false / windows true 时 E01 为 fail。
- **B-04 关闭。** S6、S7 被杀死。`other.bin`、`.ci-output/build/a.obj` 和裸目录 `review/runtime-private` 是 hit。`product/ok.py` 不是 hit。
- **B-05 关闭。** S8 被杀死。incomplete 与 fail 两处的 `isolation_pass` 和 `customer_install_authorized` 都是 false。
- **B-06 关闭。** S9 被杀死。E01 记 fail 时库存仍是 fail，裁决为 fail。
- **B-07 关闭。** 去掉大小写折叠的 B7 被杀死。未改回的代码对 `Review/runtime-private/secret.json` 记为 hit。
- **R-01 关闭。** S10 被杀死。`record_engineering` 对 N01、N02、N03 抛 `ProtocolError`。
- **R-02 关闭。** 短 SHA `"abc"` 现在会让对应用例失败。产品的长度检查未改。
- **R-03、R-04、R-05、R-06 仍在，不阻断。** E02 仍不做凭据正文扫描。健康树用例仍不读取 `git ls-files`。会话字段仍是公开 dataclass。README 仍写客户安装另授权。作者日志仍是作者自述。
- 最终 `functional_incomplete` 返回（`session.py:112-117`）上次就没有单独改，这次提交也没改 `session.py`，新用例没有走到它。产品那里两个旗标仍是 false。不新开 blocker。
- 无新增 blocker。曾存活的 S1–S9 以及 B-07 的大小写回退全部被杀死。S10 一并被杀死。
- 结论：**reviewed**（B-01..B-07 与 R-01 关闭）。本段是对 `1f20f92` 的独立修复复核，**不代替 QA，也不构成合并或发布授权**。未跑隔离 OBS，未签客户安装。
