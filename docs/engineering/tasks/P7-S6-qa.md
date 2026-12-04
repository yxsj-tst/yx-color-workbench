# P7-S6 QA

- 版本commit/产物hash、环境：`2560a73c20e64bfdc769524ae2dd961050c363fd`；基线 `origin/main`=`57c745f1e13d37272a3c374cb5c4ea2f851f99fd`；PR #10 head/base 与上述 SHA 一致（head `codex/p7-s6-install-pack`，OPEN）。`2560a73` 的父提交是已审查产品 tip `84dde1bce3c9967480c131ac66cae44b2cb91596`；`git diff --exit-code 84dde1b HEAD -- product/` 为 0，产品树无差异。Windows 10.0.26300；Python 3.12.10。抽查 SHA-256：`__init__.py` `1e63e61f44d46472901ec3f43bb9b6fcffc9d33e5b2d5ec3a70da65f11dfb355`，`artifacts.py` `d2fd9fb5ab9a669d641fdc5124dab637e1f010332e7a3eca62651cfa07ca9454`，`matrix.py` `3c4c42fc4e5d4a3c08873392f2fad347c86a25f8a82f19c9d17a125988485179`，`planner.py` `84e41e5108cd91fec7f36f77d623b13dd3788a85135715c85d504686c1eddacd`，`protocol.py` `6a628549cb1859fd8c0b15bdb5a4068da6831160c53a97a647ebfbc7dd26c658`，`test_s6_install.py` `1e96aa40a8447707bee53cf8ff1bcc2ce620531a047d2c5febdbfe629e180bb3`。
- 执行者/独立性：独立 QA；不是作者，也不是独立 reviewer `92faf457`。未修改产品代码或测试，未启动 OBS/GPU/UI，未提交，未推送，未合并。审查证据 `P7-S6-review.json` 与已审查产品 tip 一致，`decision=pass`、`open_findings=0`，本记录不改该文件。仓库外探针在 `%TEMP%\p7s6-qa-probe.py`，只读导入 `product/yx_cwb_s6`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 给定支持矩阵与目标 OBS 版本，major 命中为 supported，否则 unsupported | `test_supported_majors_by_major_not_patch` 通过。`SUPPORTED_OBS_MAJORS` 为 `{30, 33}`。仓库外探针：`30.2.1` / `33.1.0` 为 `supported` / `ok`（major 30 / 33）；`29.0.0` / `31.0.0` / `31.1.0` / `32.0.0` 为 `unsupported` / `obs_major_unsupported`。`"30"` 抛 `ProtocolError: obs_version must be major.minor.patch` | pass |
| AC-02 | 完整产物、OBS 未运行且版本支持时得到有序步骤；OBS 运行中拒绝，且不杀进程 | `test_install_plan_when_idle`、`test_install_refuses_when_obs_running`、`test_install_refuses_unsupported_obs`、`test_install_rejects_plugin_major_mismatch`、`test_install_rejects_incomplete_release_set`、`test_install_rejects_duplicate_role` 通过。探针：`30.2.1` 且 `obs_running=true` 时 `allowed=false`、`reason=obs_running`、`guidance=exit_obs_and_retry`、`force_kill_obs=false`，返回值没有 `steps`。空闲 `30.2.1`：`allowed=true`、`obs_major=30`、`force_kill_obs=false`，action 为三次 `stage_artifact`（`backup_entry`、`obs_plugin`、`workbench`）然后 `verify_hashes`、`register_entries`。设备 `30.2.1`、插件 `obs_major=33` 抛 `plugin obs_major mismatch`。缺 `backup_entry` 抛 `release must include workbench, obs_plugin, backup_entry`。第二件 workbench 抛 `exactly one workbench per plan` | pass |
| AC-03 | 升级先记录当前已装哈希为恢复点，再给出替换步骤；OBS 运行中拒绝 | `test_upgrade_records_restore_point`、`test_upgrade_refuses_when_obs_running` 通过。探针：空闲 `33.1.0` 的 `restore_point` 等于已装三件哈希，`steps[0]` 为 `record_restore_point`（`installed` 同此哈希），随后三次 `replace_artifact` 与 `verify_hashes`，`force_kill_obs=false`。`30.2.1` 且 OBS 运行时 `reason=obs_running`、`force_kill_obs=false`，没有 `steps` | pass |
| AC-04 | 回滚目标曾在本机验证过才允许；未知哈希或 OBS 运行中拒绝 | `test_rollback_only_verified_hashes`、`test_rollback_refuses_when_obs_running` 通过。探针：已验证 `a`×64 与 `b`×64 的成功回滚 `allowed=true`、`force_kill_obs=false`，步骤为两次 `restore_artifact` 加 `verify_hashes`。同一状态再加未知 `f`×64 时 `allowed=false`、`reason=unverified_rollback_target`、`role=backup_entry`，返回值没有 `steps`。运行中回滚由上述测试钉住：`reason=obs_running`、`force_kill_obs=false` | pass |

- 必跑命令：
  - `git fetch origin main`：pass。
  - `git rev-parse HEAD`：`2560a73c20e64bfdc769524ae2dd961050c363fd`。
  - `git rev-parse origin/main`：`57c745f1e13d37272a3c374cb5c4ea2f851f99fd`。
  - `git diff --name-only origin/main...HEAD`：13 个文件；无 `contracts/` 路径。`product/` 的 diff 无 `subprocess`、`taskkill`、`os.kill`、`Popen`、`ctypes`、`win32api`、`shutil` 或安装写盘接线。`yx_cwb_s6` 仅依赖 `dataclasses`、`re` 与本包 `protocol` 助手。
  - `python -B -m unittest discover -s product/tests -p "test_s6_*.py" -v`：Ran 11，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 103，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；仓库卫生 648 文件、frozen pins 7；CI 单测 29 OK，portable 向量与契约检查通过。输出末行 `OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（exit 0，无输出）。
  - 可选 `python -B tools/ci/merge_preflight.py --pr 10`：exit 2，`status=blocked`，blocker 仅为 `review_attestation_missing`、`qa_attestation_missing`、`authorization_attestation_missing`；`merge_executed=false`；head/base 与本地一致；`CI_run_id=47372697598`。策略在 CI 未成功时会另报 CI blocker，本次没有。这是缺签收时的预期阻断，不是产品失败。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖 major 30/33 与 29/31/32、OBS 运行中的安装/升级/回滚拒绝且 `force_kill_obs=false`、空闲安装的完整 action、插件 major 不一致、缺 role、重复 role、升级 `restore_point`、混合已验证与未知哈希的回滚拒绝，以及 S1–S6 产品回归和 portable CI。此切片只在内存中规划，探针未写盘、未杀进程。`84dde1b..HEAD` 的 `product/` 差异为空。
- 未测及原因/缺陷关联：按约束未启动 OBS、GPU、独立窗口或客户安装。签名供应商、真实打包与客户机执行不在本刀。独立审查留下的非阻断项仍在，不记入 open findings：升级 `restore_point` 仍不调用 `mark_verified`（探针中 `verified_artifact_sha256` 仍为空，把该哈希交给 `plan_rollback` 得到 `unverified_rollback_target` 且无 steps，与 AC-04 的 fail-closed 一致）；README 仍写客户安装另授权，没有把本刀写成 G2 或客户机通过；重复 role 的单测只构造了第二件 workbench，探针另见第二件 `backup_entry` 与第二件 `obs_plugin` 分别抛 `exactly one backup_entry per plan`、`exactly one obs_plugin per plan`，产品循环已覆盖三种 role，这是残余测试缺口。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务纯逻辑切片质量，不代表 OBS/G2/窗口/客户机通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。本次 QA 未提交这些文件；提交留给作者。
