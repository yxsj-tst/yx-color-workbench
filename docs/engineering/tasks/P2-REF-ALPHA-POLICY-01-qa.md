# P2-REF-ALPHA-POLICY-01 QA

- 版本：QA 对象 tip `b9e18e09e265a27924c196cf4ace08232dfa1b8d`（`b9e18e0`；含独立 review 提交）；PR [#60](https://github.com/yxsj-tst/yx-color-workbench/pull/60) 分支 `codex/p2-ref-alpha-policy-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU alpha 通道策略 metadata/数值；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-alpha-policy-01`（与审查包一致）；review `cursor-review.p2-ref-alpha-policy-01.r60b`；本 QA `cursor-qa.p2-ref-alpha-policy-01.q60`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未发 GitHub PR 评论，未改 `P2-REF-ALPHA-POLICY-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `02c912e4e570bb18369495f2580bf7eb4e6b5cf9c8fcddc6d3c9ddc9e9b27795`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `alpha-policy/v0.1`：`validate_alpha`（有限 `[0,1]`、`<0`/非有限→`invalid_alpha`、`>1` clip+`clipped_flag`）；`apply_color_stage_passthrough_alpha`；`premultiply_rgb`；`unpremultiply_rgb`（`alpha==0`→rgb 0 + `zero_alpha`）；`describe_alpha_policy` | 走读 `tools/alpha_policy.py` L13 `POLICY_ID`、L19-33 `validate_alpha`、L36-52 正交直通、L55-93 premultiply/unpremultiply/`zero_alpha`、L96-103 `describe_alpha_policy`（`display_compositing=False`）；`product/tests/test_alpha_policy.py` 随 **265** OK unittest 覆盖直通、clip、拒绝、premultiply 往返与固定向量 | pass |
| AC-02 | 固定向量 JSON + verifier：straight 直通、clip `>1`、非法负值、premultiply 中灰×0.5、unpremultiply 往返、zero-alpha；非有限由单测 | 走读 `tests/reference/alpha-policy-v0.1.json` 6 向量 + `invalid_vectors`（负 alpha）；QA `python -B tools/verify_alpha_policy.py` → 6/6、`clip_vectors=2`、`zero_alpha_vectors=1`、`invalid_alpha_rejections=1`、`max_abs_error=1.11e-16`（`P2-REF-ALPHA-POLICY-01-qa-verify-run.txt`） | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/05`/`docs/08`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_alpha_policy.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-ALPHA-POLICY-01-qa-portable-ci-run.txt`，UTF-8 无 `FF FE`、`OBS_runtime_device_delivery=not_run`）；`python -m unittest discover -s product/tests -p test_*.py` → **265** OK（`P2-REF-ALPHA-POLICY-01-qa-unittest-run.txt`）；README L5/L142、`docs/04` L34、`docs/05` L45、`docs/08` L16 不声称 P2 Gate/`isolation_pass`/OBS 预乘交付/显示合成 over/F05；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON 诚实 `synthetic_cpu_alpha_policy_not_display_compositing_not_hardware`；verifier 末行 `stage_status`；stage-trace 登记 `alpha_policy` 与 `alpha_orthogonal` path | 走读 `alpha-policy-v0.1.json` L4 status、L7-13 `honesty`（`display_compositing=false`）；`stage-trace-v0.1.json` `alpha_policy` 阶段与 `alpha_orthogonal` path（仅 `stage_ids: ["alpha_policy"]`）；QA verify 末行 `stage_status=synthetic_cpu_alpha_policy_passthrough_not_compositing_not_p2_gate_not_hardware`；`python -B tools/verify_stage_trace.py` → **15** stages、**17** edges（`P2-REF-ALPHA-POLICY-01-qa-stage-trace-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `b9e18e09e265a27924c196cf4ace08232dfa1b8d`。
  - `python -B tools/verify_alpha_policy.py`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**265** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py`：15 stages、17 edges。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、stage-trace verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读。未声称 OBS 预览 over、预乘纹理交付、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；GitHub Actions workflow（审查记录 infrastructure 疑虑）；OBS RGBA 预览链与显示合成；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-ALPHA-POLICY-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-ALPHA-POLICY-01-qa-*-run.txt`（UTF-8，非 UTF-16）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU alpha 策略在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。