# P7-S1 QA

- 版本commit/产物hash、环境：分支 `codex/p7-s1-binding-command`；QA 时 HEAD/docs tip `bcb8dde8385b745815d8cd162c7d938a30361493`；受测产品 tip `7c6174a81ae2aa441ac2573bafa8fc61f2d7edb4`；base `origin/main`；Windows 10.0.26300、CPython 3.12。
- 执行者/独立性：独立 QA；不是作者，也不是上一位独立 reviewer（agent 610d8fb0）。本轮自行执行命令并检查结果；未启动 OBS、未接触客户机、未写 evidence JSON、未推送、未合并。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 合法绑定四元组通过；非法 UUID 以 `ProtocolError` 拒绝 | `test_valid_binding`、`test_rejects_non_canonical`、`test_rejects_extra_field` 均通过；另以 request codec 探针注入 `obs_source_uuid="not-a-uuid"`，得到 `ProtocolError: obs_source_uuid invalid UUID`（退出码 0） | pass |
| AC-02 | 断线或目标未确认时 `allowed=false` 且 reason 稳定 | `test_blocks_disconnected` → `disconnected`；`test_blocks_unconfirmed_target` 及 dispatch 层 `test_mutation_blocked_when_target_unconfirmed` → `target_unconfirmed`，且状态不突变、ping 为 `blocked` | pass |
| AC-03 | 产品 request/result schema；ping/checkpoint/set/restore；结果写门为 blocked/ready | schema 名测试、请求/结果 codec 往返、scratch schema 拒绝、set hash 必填及 ready reason 约束均通过 | pass |
| AC-04 | mutation 门禁+revision；ping；幂等/冲突；restore 拒绝；并发单突变 | 对应 dispatch 测试全部通过：门禁、revision/input、重复不重放、冲突保留回执、无适配器 restore 拒绝、并发同 base 仅一次突变 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：
  - 规定命令原始结果：

    ```text
    git fetch origin main
    From https://github.com/yxsj-tst/yx-color-workbench
     * branch            main       -> FETCH_HEAD

    git rev-parse HEAD
    bcb8dde8385b745815d8cd162c7d938a30361493

    git diff --name-only origin/main...HEAD
    docs/engineering/tasks/P7-S1-independent-review.md
    docs/engineering/tasks/P7-S1-review-package.md
    docs/engineering/tasks/P7-S1-self-review.md
    docs/engineering/tasks/P7-S1-verification.txt
    docs/engineering/tasks/P7-S1.md
    product/tests/test_s1_binding_write_gate.py
    product/tests/test_s1_command_codecs.py
    product/tests/test_s1_isolated_dispatch.py
    product/yx_cwb_s1/__init__.py
    product/yx_cwb_s1/binding.py
    product/yx_cwb_s1/command_schemas.py
    product/yx_cwb_s1/isolated_dispatch.py
    product/yx_cwb_s1/protocol.py
    product/yx_cwb_s1/request_codec.py
    product/yx_cwb_s1/result_codec.py
    product/yx_cwb_s1/write_gate.py

    python -B -m unittest discover -s product/tests -p "test_*.py" -v
    Ran 38 tests in 0.011s
    OK

    python -B tools/ci/run_checks.py --suite portable
    repository_hygiene: files=581, frozen_pins=7, passed
    Ran 29 tests in 0.029s
    OK
    working_domain_vectors: count=9, passed=9, failed=0
    hlg_display_eotf_vectors: count=6, passed=6, failed=0
    method_b_anchor_vectors: count=6, passed=6, failed=0
    method_b_soft_a5_vectors: count=13, passed=13, failed=0
    ci_suite=portable: passed; OBS_runtime_device_delivery=not_run
    ```

  - 专项回归均在上述 38 测试中实际通过：`target_unconfirmed`；默认门禁 fail-closed；门禁关闭后同 command 重试返回原 accepted receipt 且 `mutation_count==1`；请求 JSON 顶层或 payload 注入 `session_can_write` / `session_can_read` / `can_write` 均抛 `ProtocolError` 且无突变。
  - 可选 Windows suite 原始结果：`Ran 149 tests in 0.535s`、`OK`、`negative_response_variants=27`、`ci_suite=windows: passed; OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD` 退出码 0（`DIFF_CHECK_OK`）。
  - diff 路径仅为 S1 文档、产品包和产品测试；无 `review/runtime-private`、密钥/凭据路径或 OBS/runtime 接入文件。产品代码仅声明 “No OBS I/O”，未实现或启动 OBS。
  - `git ls-tree -r --name-only HEAD docs/engineering/evidence` 仅列出 `PR4-qa.json`、`PR4-review.json`；提前落地的 `68ea8ea` P7-S1 evidence JSON/QA 在本次 QA 文件创建前不存在。本轮不创建 evidence JSON。
  - `merge_preflight.py --pr 5` 退出码 2，返回 `status: blocked`；包含 CI/`ci-gate` 状态及 review、QA、authorization attestation 缺失，`merge_executed: false`。这是合并前置状态，不判为本 S1 隔离模块产品失败，也不构成合并授权。
- 未测及原因/缺陷关联：
  - OBS 宿主、GPU、真实滤镜/预览、设备、安装、客户机：`not_run`；均非 S1 隔离模块范围，且本 QA 明确不得启动 OBS 或触碰客户机。
  - 资源型 restore 适配器：`not_run`；S1 明确为非目标，当前隔离分发按 AC 拒绝 restore。
  - 云端 native/`ci-gate` 与负责人 attestations：`blocked`（见 preflight）；不冒充 pass。
  - 本轮未发现 in-scope 产品缺陷。
- 当前结论与允许推进范围：**QA pass，仅限 PR #5 的 P7-S1 隔离绑定/命令模块。** AC-01～AC-04 与指定专项均通过，diff 卫生干净。受测产品 tip 为 `7c6174a`；当前 docs tip 为较新的 `bcb8dde`。此结论不涵盖 OBS/GPU/设备/安装，不授权合并。
- 负责人验收/部署授权另行记录：待负责人和流程 attestations；本 QA 不提供合并、部署或客户机操作授权。
