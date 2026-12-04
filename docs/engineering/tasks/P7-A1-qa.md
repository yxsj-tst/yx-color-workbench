# P7-A1 QA

- 版本commit/产物hash、环境：`31d76ca3d6634c15c37e87dadf46454931a268c3`；基线 `origin/main`=`bdc79b68a4c7acd5dcdb553338748d851ccfd668`；PR #13 head/base 与上述 SHA 一致（head `codex/p7-a1-isolation-acceptance-pack`，OPEN）。`31d76ca` 是审查文档提交，父提交是已审查产品 tip `1f20f92e770550b227d51edf5e2b6b9aa3cd1bbf`；`git diff --exit-code 1f20f92 HEAD -- product/` 为 0，产品树无差异。Windows 10.0.26300；Python 3.12.10。抽查 SHA-256 与独立复核记录一致：`__init__.py` `0acb11048c97bf98423c0315744982b78b3be20d26558e1eb2c5ee52e5760edc`，`catalog.py` `a6a504536b8c6d223801a107b657ef2365fe9d0e6d7cbbc1b4ee55b88d0e33fe`，`engineering.py` `9880b96ef0bdcd4da9e483fc5879b90a06f537d4faf6235d0df31ce232437d08`，`protocol.py` `1aafd13ae96c9dba5bbef75aec67d33d383177890e5deeedaf4fcdb2d180970c`，`session.py` `313a73c61a39f07070df3414a38607d9a16086845861b913369382624fc30487`，`test_a1_acceptance.py` `80f521b2298e856aa4ccc624cb77999f990e5b556a61427ef057129efab81d41`。
- 执行者/独立性：独立 QA；不是作者，也不是独立 reviewer `c12681c2`。未修改产品代码或测试，未启动 OBS/GPU/UI，未提交，未推送，未合并。审查证据 `P7-A1-review.json` 仍为 `decision=pass`、`open_findings=0`，本记录不改该文件。仓库外探针在 `%TEMP%\p7a1-qa-probe.py`，只读导入 `product/yx_cwb_a1`；缺包夹具写在临时目录。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 目录固定覆盖 §2.1 五条、§2.2 三条、§2.3 三条；S1–S6 包名清单齐全 | 探针：`FUNCTIONAL_ITEMS` 为 F01–F05（`target_signal_grade_save_survive_kill`、`disconnect_switch_reconnect_gate`、`preview_f04_semantics`、`backup_restore_b01_b06`、`install_upgrade_rollback_isolation`），与 docs/119 §2.1 五条对应。`ENGINEERING_ITEMS` 为 E01–E03，`NON_ACCEPTANCE_ITEMS` 为 N01–N03，与 §2.2 / §2.3 三条对应。`REQUIRED_PRODUCT_PACKAGES` 为 `yx_cwb_s1`…`yx_cwb_s6`，六个目录都在。健康仓库清单 33 个 `.py`，六个包前缀都出现。`test_catalog_covers_section_two` 通过 | pass |
| AC-02 | 禁路径命中、缺包或 CI 未绿时 fail；健康树且 CI 输入为真时可 all_pass | 探针：只缺 `yx_cwb_s6`（s1–s5 各有一个 `.py`）时 E03 `fail`，reason `missing package yx_cwb_s6`，`inventory_count=0`，`all_pass=false`。`portable_ci_ok=false` 且 `windows_ci_ok=true` 时 E01 `fail` / `ci_not_green`，`all_pass=false`；只把 windows 设为 false 时同样 E01 `fail`。大小写变体 `Review/runtime-private/secret.json`、`review/Intake/Private/x.png`、`.CI-DEPS/a.h`、`.CI-OUTPUT/a.obj`，以及 `review/runtime-private/other.bin`、裸目录 `review/runtime-private`、`.ci-output/build/a.obj`、`.ci-deps/other.h` 都是 hit；`product/ok.py` 不是 hit。`git ls-files` 665 条，禁路径命中为空。同一索引加上两个 CI 输入为真时工程 `all_pass=true`。本地 `run_checks.py --suite portable` 通过，末行 `OBS_runtime_device_delivery=not_run` | pass |
| AC-03 | 无隔离授权时功能 pass 被拒；全 not_run + 工程 pass → `engineering_ready` 且 `isolation_pass=false` | 探针：`isolation_authorized=false` 时 `record_functional("F01", result="pass")` 抛 `ProtocolError: functional pass requires isolation_authorized`，且未写入 F01。同一会话可以记 `not_run`。工程 E01–E03 全 pass、功能 F01–F05 全 `not_run` 时 status 为 `engineering_ready`，reason `functional_not_run`，`isolation_pass=false`，`customer_install_authorized=false`。`test_functional_pass_requires_isolation_auth` 与 `test_verdict_engineering_ready_without_obs` 通过 | pass |
| AC-04 | 仅当隔离授权且功能与工程全 pass → `isolation_pass`；非验收项冒充 pass 被拒；客户安装授权仍为 false | 探针：授权打开且功能全 `not_run`、工程全 pass 时仍是 `engineering_ready`，`isolation_pass=false`。F01 为 `not_run`、F02–F05 为 pass 时 status 不是 `isolation_pass`，旗标为 false。授权打开、E01 记 fail、E02/E03 与功能全 pass 时库存 E01 仍是 fail，裁决 `fail`，`failed_engineering=["E01"]`，两个旗标为 false。N01–N03 的 `record_functional` / `record_engineering` 都抛 `ProtocolError`，`reject_non_acceptance_as_pass` 抛 `non-acceptance item cannot count as pass evidence`。调用方自行填入的授权且全 pass 会话会得到 `isolation_pass=true`，同时 `customer_install_authorized=false`。这是内存门禁，不是隔离 OBS 或客户安装通过 | pass |

- 必跑命令：
  - `git fetch origin main`：pass。
  - `git rev-parse HEAD`：`31d76ca3d6634c15c37e87dadf46454931a268c3`。
  - `git rev-parse origin/main`：`bdc79b68a4c7acd5dcdb553338748d851ccfd668`。
  - `git diff --name-only origin/main...HEAD`：12 个文件；无 `contracts/` 路径。`product/` 相对 `1f20f92` 无差异。`product/yx_cwb_a1` 无 `subprocess`、`socket`、`Popen`、`taskkill`。
  - `python -B -m unittest discover -s product/tests -p "test_a1_*.py" -v`：Ran 12，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 115，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；仓库卫生 665 文件、frozen pins 7；CI 单测 29 OK。输出末行 `OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（exit 0，无输出）。
  - 可选 `python -B tools/ci/merge_preflight.py --pr 13`：exit 2，`status=blocked`，blocker 仅为 `review_attestation_missing`、`qa_attestation_missing`、`authorization_attestation_missing`；`merge_executed=false`；head/base 与本地一致；`CI_run_id=47388123550`。策略在 CI 未成功时会另报 CI blocker，本次没有。这是缺签收时的预期阻断，不是产品失败，也不构成合并授权。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖目录与六个包、未授权功能 pass、未授权与已授权的全 `not_run`、混合功能项、E01 fail、缺 `yx_cwb_s6`、portable/windows 各自未绿、大小写禁路径、N01–N03、客户安装旗标恒 false，以及全产品 115 与 portable CI。探针未写仓库、未启动 OBS。README 与任务卡仍写无 OBS 时不得宣称隔离验收通过，客户安装另授权。
- 未测及原因/缺陷关联：按约束未启动 OBS、GPU、独立窗口或客户安装。未在本地跑 `--suite windows`；preflight 对当前 head 没有报 CI blocker，本 QA 不把该结果写成亲自核对过 job 日志，也不把 E01 的调用方布尔值写成「该 SHA 的 CI 已由本探针拉取」。未重跑独立审查的变异矩阵；本记录只在未改产品的树上做行为探针。`P7-A1-verification.txt` 仍是作者自述；本 QA 自行看到 A1 12 OK、全产品 115 OK。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务的门禁/清单切片质量。内存里凑齐授权和全 pass 会把裁决标成 `isolation_pass`，同时 `customer_install_authorized` 仍为 false。这不代表隔离 OBS、G2 或客户安装通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。本次 QA 未提交这些文件；提交留给作者。
