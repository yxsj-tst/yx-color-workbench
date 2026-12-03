# P7-S1 QA

- 版本commit/产物hash、环境：
  - PR #5 tip（本 QA 落库前基线实现 tip）：`2e9e52f5c9266ee59d794950ad32f275d29ef94c`；base：`origin/main` = `892f066c052f8bf22e56605d5e29ffb836261b89`。
  - Windows `10.0.26300`，Python `3.12.10`；未启动 OBS；无发布产物。
- 执行者/独立性：
  - 2026-12-03，continuation worker 上的独立 QA 上下文（`cursor-qa.p7-s1.25ee03`），不同于作者实现上下文与 `P7-S1-independent-review.md` 的 review 上下文。
  - 未推送合并、未发 attestation、未接触客户机。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 合法绑定四元组通过；非法/非规范 UUID、多余字段拒绝。 | `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：BindingTests 3/3 ok；全文 32 OK，exit 0。原文追加于 `P7-S1-verification.txt` independent re-verification 段。 | pass |
| AC-02 | 断线/目标未确认/信号未确认/非调色/歧义目标 → `allowed=false` 且稳定 reason。 | WriteGateTests 5/5 ok；dispatch `test_mutation_blocked_by_write_gate` / `test_ping_reports_blocked_when_disconnected` ok。 | pass |
| AC-03 | 产品 schema 名；拒 scratch；ping/set_grade_state/restore 字段；结果 `blocked\|ready`。 | Request/Result codec 测试 7/7 ok；SchemaNameTests ok；`REQUEST_SCHEMA`/`RESULT_SCHEMA` 为 `yx-color-workbench.command-*.v0`。 | pass |
| AC-04 | 写门+revision；重试不重放；冲突保回执；restore 无适配器拒绝；同 base 并发仅一次突变。 | DispatchTests 16/16 ok（含 concurrent / conflict / recreate / overflow）。 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：
  - 正常：set_grade_state 接受、checkpoint 保 hash、ping ready。
  - 异常：malformed JSON fail-closed、identity/authority 拒绝、错 hash query 不泄观测。
  - 回归：`python -B tools/ci/run_checks.py --suite portable` → `ci_suite=portable: passed`；`--suite windows` → `Ran 149 tests` / `OK` / `ci_suite=windows: passed`。
  - 范围卫生：`git diff --name-only origin/main...HEAD` 仅 `product/` + `docs/engineering/tasks/P7-S1*`；`contracts/` 无改动；无 runtime-private / 密钥路径。
  - merge-preflight（签收前）：`python -B tools/ci/merge_preflight.py --pr 5` → exit 2，`status=blocked`，blockers=`review_attestation_missing,qa_attestation_missing,authorization_attestation_missing`，`merge_executed=false`（预期门禁，不是产品缺陷）。
- 未测及原因/缺陷关联：
  - OBS 管道、滤镜像素、UI、安装/签名、资源型 restore：`not_run`（非 S1 目标）。
  - 无 QA 缺陷开项。
- 当前结论与允许推进范围：
  - **QA pass：仅限 PR #5 S1 产品隔离模块**（绑定/写门/编解码/内存分发）在产品 tip `2e9e52f` 上的 AC-01…AC-04；本 QA 文档随 tip `68ea8ea`/`95e3772` 入库（docs-only）。
  - 允许将该 head 的 QA 记录提交负责人补 attestation；任何后续 `product/` tip 变更须重判。
  - 不授权合并、不授权客户安装、不宣称 G2/OBS 宿主通过。
- 负责人验收/部署授权另行记录：merge-preflight 仍需负责人结构化 review/QA/authorization 评论后方可 `eligible_for_manual_merge`。
