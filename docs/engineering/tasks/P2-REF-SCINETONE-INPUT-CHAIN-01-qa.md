# P2-REF-SCINETONE-INPUT-CHAIN-01 QA

- 版本：QA 对象 tip `854e1869ed292a832a18b8f3dc143d50ca80906c`（`854e186`；含本 QA 提交；实现 tip `70e2839`、review `32ddbbf`）；PR [#72](https://github.com/yxsj-tst/yx-color-workbench/pull/72) 分支 `codex/p2-ref-scinetone-input-chain-01`；`origin/main...70e2839` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-scinetone-input-chain-01`（与审查包一致）；review `cursor-review.p2-ref-scinetone-input-chain-01.r72`（审查 tip `70e2839`）；本 QA `cursor-qa.p2-ref-scinetone-input-chain-01.q72`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未发 GitHub PR 评论，未改 `P2-REF-SCINETONE-INPUT-CHAIN-01-review.json`（SHA256 `6b61184486271820e720384a6272de01a4dd84c5cd6577dba74c24e96508af0e`，与本 QA 开始前一致）。审查证据仍为 `decision=pass`、`open_findings=0`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `scinetone-input-chain/v0.1`；`run_scinetone_input_chain_v01` 只调 range-expand + scinetone-look；`scene_linear_decode=false`；`working_domain=not_applicable_no_published_inverse` | 走读 `tools/scinetone_input_chain.py` L14 `POLICY_ID`、L23-24 仅 `expand_range_v01` + `apply_scinetone_look_v01`；L36-37 `scene_linear_decode=False` 与 `WORKING_DOMAIN_STATUS`；**无**工作域/scene-linear API；`product/tests/test_scinetone_input_chain.py` 经 unittest 覆盖 | pass |
| AC-02 | 固定 JSON 6 向量 + 1 非法码拒绝；传播 narrow 超白标志与 look clip | `tests/reference/scinetone-input-chain-v0.1.json` 6 向量 + `invalid_vectors`（码 256）；QA `python -B tools/verify_scinetone_input_chain.py` → 6/6、`invalid_chain_input_rejections=1`、`max_abs_error=0`（`P2-REF-SCINETONE-INPUT-CHAIN-01-qa-verify-run.txt`） | pass |
| AC-03 | portable validator；`product/tests` 绿；docs/README 诚实；stage-trace 登记 executable path；无 `contracts/` | `tools/ci/checks.json` 含 `verify_scinetone_input_chain.py`；作者四份 `author-*-run.txt` 首字节 ASCII（无 UTF-8 BOM、无 UTF-16 `FF FE`）；`python -m unittest discover -s product/tests -p test_*.py` → **316** OK（`P2-REF-SCINETONE-INPUT-CHAIN-01-qa-unittest-run.txt`）；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-SCINETONE-INPUT-CHAIN-01-qa-portable-ci-run.txt`，`ci_suite=portable: passed`，`OBS_runtime_device_delivery=not_run`）；`python -B tools/verify_stage_trace.py` → **26** stages、**17** edges、**20** paths（`P2-REF-SCINETONE-INPUT-CHAIN-01-qa-stage-trace-verify-run.txt`）；README/`docs/04`/`docs/05` 不声称 P2 Gate/`isolation_pass`/硬件/F05；`git diff origin/main...70e2839 -- contracts/` 空 | pass |
| AC-04 | verifier 末行 `stage_status=synthetic_cpu_scinetone_input_chain_look_terminal_not_working_domain_not_p2_gate`；JSON `status` 同语义 | 走读 `scinetone-input-chain-v0.1.json` `status` 与 `honesty`（`p2_gate`/`isolation_pass`/`hardware_chain`/`scene_linear_decode` false）；QA verify 末行 `stage_status=synthetic_cpu_scinetone_input_chain_look_terminal_not_working_domain_not_p2_gate`；stage-trace 含 `scinetone_input_chain` / `scinetone_input_chain_executable` | pass |

- 必跑命令（均由 Python `subprocess` 捕获为 UTF-8 证据，非 Tee/UTF-16）：
  - `git pull` 基线 `32ddbbf`（review 记录提交；实现 `70e2839`）。
  - `python -B tools/verify_scinetone_input_chain.py` → 6/6，`invalid_chain_input_rejections=1`，`max_abs_error=0`。
  - `python -m unittest discover -s product/tests -p test_*.py` → **316** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py` → 26 stages，17 edges，20 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI、`product/tests` 与 stage-trace；并对 AC-01/AC-04 做实现与 JSON 走读。未声称相机/HDMI/OBS 真链、`isolation_pass`、P2 Gate 全项或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；GitHub Actions 单独核对；相机/HDMI/OBS 硬件；无已发布 S-Cinetone 逆 OETF 实测（本链终点为 look RGB）。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-SCINETONE-INPUT-CHAIN-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-SCINETONE-INPUT-CHAIN-01-qa-*-run.txt`（UTF-8，非 UTF-16）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU range-expand→S-Cinetone look 可执行输入链 reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。