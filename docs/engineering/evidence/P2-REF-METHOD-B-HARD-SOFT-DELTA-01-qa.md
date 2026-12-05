# P2-REF-METHOD-B-HARD-SOFT-DELTA-01 QA

- 版本commit/产物hash、环境：QA tip `40b89b457bf8c2bad9c6918d1ec4a467c20e5009`（短号 `40b89b4`）；`origin/main` = `8a927f417502fcd14b6f2892fe59075ee69f850e`。Windows 10，`Python 3.12`；合成 CPU；无 OBS/GPU/设备。
- 执行者/独立性：**independent** QA（非作者、非 reviewer）· `cursor-qa.p2-ref-method-b-hard-soft-delta-01.q69`；`implementation_context` = `cursor-author.p2-ref-method-b-hard-soft-delta-01`。机器证据：`P2-REF-METHOD-B-HARD-SOFT-DELTA-01-qa.json`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `method-b-hard-soft-delta/v0.1`：`run_method_b_hard_soft_delta_v01` 只调只读 hard/soft `pipeline` + 可选 `pack_limited_rgb`；`appearance_gate=false` | 代码抽查 `tools/method_b_hard_soft_delta.py` L58-93（`appearance_gate`/`obs_encode`/`platform_delivery` false）；QA 未改实现 | pass |
| AC-02 | 固定 JSON 7 向量 + 非法 HLG 拒绝；可选并列 limited RGB | `python -B tools/verify_method_b_hard_soft_delta.py` → 7/7，`invalid_hlg_rejections=1`，`max_abs_error=0`（`P2-REF-METHOD-B-HARD-SOFT-DELTA-01-qa-verify-run.txt`，UTF-8 无 BOM） | pass |
| AC-03 | portable validator；`product/tests` 绿；stage-trace；诚实文档；无 `contracts/` | portable CI pass（`...-qa-portable-ci-run.txt`）；unittest **308** OK（`...-qa-unittest-run.txt`）；stage-trace 24 stages / 17 edges / 18 paths（`...-qa-stage-trace-verify-run.txt`）；`git diff origin/main...40b89b4` 无 `contracts/` | pass |
| AC-04 | verifier 末行 `stage_status=synthetic_cpu_method_b_hard_soft_delta_not_appearance_gate_not_obs_not_p2_gate` | QA verifier 末行匹配（`...-qa-verify-run.txt`） | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：独立重跑任务卡四命令；核对 review tip `4d43e5e` 与当前 tip `40b89b4`（仅追加 review 记录，无实现漂移）；`P2-REF-METHOD-B-HARD-SOFT-DELTA-01-review.json` SHA256 未改。
- 未测及原因/缺陷关联：未跑 `windows`/native CI suite；无 OBS 实测、无外观审定、无 GPU/设备链。open findings = 0。
- 当前结论与允许推进范围：**QA pass**（`decision=pass`）。不关闭 P2 Gate、外观 Gate、`isolation_pass`；不声称 OBS/平台交付或 F05；不授权合并/发布。
- 负责人验收/部署授权另行记录：pending。