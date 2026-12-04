# P7-ADR-0008-ACCEPT QA

- 版本commit/产物hash、环境：作者 tip `29ab9ed1d3be63ec2fb530329877d7ce8700b09d`；`origin/main` = `ecea773c8220a21c642a14be2f4b334f684914f4`。PR #23 head/base 一致（OPEN，MERGEABLE）。Windows 10.0.26300；Python 3.12.10。无 `product/`、无 `contracts/`。`git diff --check origin/main...HEAD` 退出码 0。
- 执行者/独立性：独立 QA；`implementation_context` = `cursor-author.p7-adr-0008-accept`；本 QA `context` = `cursor-qa.p7-adr-0008-accept.q23`；同会话审查 `context` = `cursor-review.p7-adr-0008-accept.r23`。未改产品代码；未启动 OBS/UI；未把接受写成 UI 已交付。审查证据 `P7-ADR-0008-ACCEPT-review.json` 仍为 `decision=pass`、`open_findings=0`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | ADR `accepted` + 接受日期 + 非交付免责 | frontmatter `status: accepted`；Accepted 2026-12-04；正文含「接受 ≠ UI 已交付」 | pass |
| AC-02 | 与 P5/P6/0007/119 无硬冲突；否决表保留 | Electron 默认与 HTML 升交付仍否决；docs/119 链接改为 accepted | pass |
| AC-03 | 不宣称 UI 已交付或 `isolation_pass` | README「≠ UI 已交付」；下一优先仍写隔离实跑/签名/客户安装；portable 末行 `OBS_runtime_device_delivery=not_run` | pass |
| AC-04 | 无 product/contracts | `git diff --name-only` 仅文档路径 | pass |

- 必跑命令：
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 134 tests，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；末行 `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass。
- 未测：UI 实现、隔离 OBS 五条实跑、签名采购、客户安装。不在本刀声明内。
- 当前结论：**QA pass**。可进入负责人签收；不构成 UI 交付或 `isolation_pass`。
- 负责人验收/部署授权另行记录：pending。
