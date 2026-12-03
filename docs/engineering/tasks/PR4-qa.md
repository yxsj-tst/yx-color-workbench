# PR4 QA

- 版本commit/产物hash、环境：
  - PR #4 tip：`4157521c66c9fb698366c8dafb8e273b0e9290d0`（分支 `codex/f05-clean-machine`）；base：`origin/main` = `9c1ff21eb526d6a631bb7c22bb0802d7cd58b2f5`（2026-12-03 执行 `git fetch origin main` 后）。
  - 开始 QA 时 `git status --short` 无输出；Windows `10.0.26300.0`，Python `3.12.10`。
  - 范围仅为 PR #4 的 G0/G1 Gate/文档卫生；无发布产物，不涉及客户机。
- 执行者/独立性：
  - 2026-12-03，由独立 QA agent 上下文执行；不是作者，也不是 `PR4-independent-review.md` 的先前独立审查 agent。
  - 本次未启动 OBS、未接触客户机器、未读取 `review/runtime-private/`，未执行合并或推送。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01（docs/115 #1） | 手工检查 README、docs/95 §5/§7 及相关 Gate 文档；不得宣称 P4 无条件通过或正式 T2 通过。 | README 将 P4 标为“有条件通过”；docs/95 保留 `final8` 33/B 超线及“正式 T2 未验证/未通过”，§7 仅 W1b 有条件签收。关键词复核未发现无条件 P4 或正式 T2 通过断言。 | pass |
| AC-02（docs/115 #2） | 手工检查 README、docs/95、docs/110、docs/116、docs/119；不得宣称 P2 已关闭或客户安装已授权。 | README 明示“客户安装另授权；P2 真机未关”；docs/110 §0、docs/116 §0/§11、docs/119 §0/§7 保持同一边界。 | pass |
| AC-03（docs/115 #3） | `git diff --name-only origin/main...HEAD`；PR diff 不得包含 `review/runtime-private/` 或 `product/yx_cwb_s1/`。 | 命令列出 103 个 changed files；独立路径断言输出 `restricted_path_matches=0`，`git ls-files` 断言输出 `tracked_private_or_product_files=0`。 | pass |
| AC-04（docs/115 #4） | 检查明显密钥路径、客户/私有素材、二进制和新增凭据形态；portable hygiene 必须通过。 | `obvious_secret_path_matches=0`、`binary_diff_entries=0`、`credential_like_added_lines=0`；`repository_hygiene: files=562, frozen_pins=7, passed`。这是路径/内容启发式及仓库卫生检查，不是对 Git 外私有目录的读取。 | pass |
| AC-05（docs/115 #5） | 手工检查 F04/F05 源码、README 与文档；必须标为隔离原型、非客户交付物。 | `tools/f04_native_preview.cpp` 标注 `Isolated prototype only` 并由 `YX_F04_ISOLATED=1` 门禁；`tools/f05_measure_probe.cpp` 标注 `Isolated prototype` 并由 `YX_F05_ISOLATED=1` 门禁；README 阶段行明确 F04/F05 是隔离原型证据、不是客户交付物。 | pass |
| AC-06（docs/115 #6） | 运行 `python -B tools/ci/merge_preflight.py --pr 4`；不得跳过合并门禁，缺签收时预期 blocked 且不得合并。 | exit 2；`status=blocked`；blockers=`review_attestation_missing, qa_attestation_missing, authorization_attestation_missing`；`head_sha=4157521...`；`merge_executed=false`。这是预期合并门禁状态，不是本 Gate/docs QA 缺陷。 | blocked |
| AC-07（docs/115 #7） | 对照 README 阶段行、docs/95、docs/110 §0/§11、docs/116 §0/§11、docs/119 §7；P5/P6/P7 状态须与 tip 一致。 | README：P5 有条件通过、P6 通过、P7 批准；docs/110 §0/§11、docs/116 §0/§11、docs/119 §7 与之相符，并均保留无真实 OBS/P2 未关闭/客户安装另授权等适用限定。 | pass |
| AC-08（docs/115 #8） | 运行 `python -B -m unittest discover -s tools -p test_preview_frame_model.py -v`。 | exit 0；15 项逐项 `ok`；`Ran 15 tests in 0.000s`；`OK`。覆盖正常帧及 close、stale、重复/旧序列、generation/capture/input/shape/format/stage 不匹配等异常门禁。 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：
  - 正常与异常：AC-08 的 15 项模型测试覆盖正常交付、关闭后不写 OBS、无帧、陈旧帧、重连、序列与身份不匹配；AC-06 实际观察缺签收时的失败关闭路径。
  - 回归：`python -B tools/ci/run_checks.py --suite portable` exit 0，`ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`；29 个 CI 单测、领域/契约向量和仓库卫生均通过。
  - Windows 兼容补充：`python -B tools/ci/run_checks.py --suite windows` exit 0；`Ran 149 tests in 0.542s`、`OK`、`negative_response_variants=27`、`ci_suite=windows: passed; OBS_runtime_device_delivery=not_run`。
  - 隐私：检查 PR 文件清单、受限目录、明显秘密路径、二进制 diff 和常见凭据形态；未发现入库命中。未读取 Git 忽略的私有运行数据。
- 未测及原因/缺陷关联：
  - OBS、GPU、设备、客户机、安装/升级/回滚：`not_run`；本 QA 限定 G0/G1，且明确不得启动 OBS 或触碰客户机器。
  - F05 数值及 `final8`、schema3、F04/F05 原始 runtime evidence：`not_run`；证据位于 runtime-private 范围，本次不读取，也不把历史数字标为本 QA 通过。
  - 真实相机、HLG/S-Log、采集卡、推流链路和 P2 关闭：`not_run`；不在 PR #4 Gate/docs 卫生范围。
  - 无 QA 缺陷。AC-06 为预期 `blocked`，表示合并签收尚不完整。
- 当前结论与允许推进范围：
  - **QA pass：仅限 PR #4 tip `4157521c66c9fb698366c8dafb8e273b0e9290d0` 的 G0/G1 Gate/docs hygiene 范围。** AC-01–05、AC-07–08 通过；AC-06 按设计 blocked；未发现卫生失败。
  - 允许将该精确 tip 的 QA 记录提交给负责人，补齐结构化 attestations 后重新运行 merge-preflight。任何后续 tip 变更均须判断是否重跑本 QA。
  - 本结论不覆盖 OBS/GPU/F05 数值、P2 真机、安装或客户交付，不授权合并。
- 负责人验收/部署授权另行记录：
  - Owner merge authorization 与本 QA 分离；本文件不表示负责人已授权合并。merge-preflight 当前仍需结构化 review、QA 与 authorization attestations。
  - 客户安装、部署、发布和客户机操作均须另行明确授权。
