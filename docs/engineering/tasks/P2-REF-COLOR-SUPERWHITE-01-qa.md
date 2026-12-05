# P2-REF-COLOR-SUPERWHITE-01 QA

- 版本：QA 对象 tip `483870a54f072e0f3f024e9a23069aa38daf11a1`（`483870a`；含独立 review 提交）；PR [#51](https://github.com/yxsj-tst/yx-color-workbench/pull/51) 分支 `codex/p2-ref-color-superwhite-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-color-superwhite-01`（与审查包一致）；review `cursor-review.p2-ref-color-superwhite-01.r51`；本 QA `cursor-qa.p2-ref-color-superwhite-01.q51`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-COLOR-SUPERWHITE-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `83237588e5a74be7b454d6d53082e0890585d535f84306e5b296fc00e53baad3`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 中性等亮 `HLG>1` 峰值→白；彩色 `HLG>1` mapped-Y 中性轴去饱和或收成白；`HLG∈[0,1]` 与 `gamut-hard/v0` 一致 | 走读 `tools/color_superwhite.py` L94-102（`colored_superwhite` vs `neutral_or_in_range_gamut_hard_v0`）与 `tools/verify_color_superwhite.py` in-range 对齐；独立 `python -B tools/verify_color_superwhite.py` → 6/6、`colored_superwhite_vectors=2`（`P2-REF-COLOR-SUPERWHITE-01-qa-verify-run.txt`） | pass |
| AC-02 | 记录 `policy` / `chroma_reduced`；拒绝非有限/负 HLG | `validate_hlg_rgb` L23-26 与输出 L105-108 走读；向量 JSON `invalid_hlg_vectors`；verifier `invalid_hlg_rejections=1`（同上日志） | pass |
| AC-03 | 固定向量 JSON + verifier（中性 SW、饱和红/蓝 SW、范围内彩色、黑、峰值） | `tests/reference/color-superwhite-v0.json` 6 向量；verifier `max_abs_error=0`；`product/tests/test_color_superwhite.py` 经 unittest 套件覆盖 | pass |
| AC-04 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/08`/`docs/10`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_color_superwhite.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-COLOR-SUPERWHITE-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；`python -B -m unittest discover -s product/tests -p test_*.py -q` → **194** OK（`P2-REF-COLOR-SUPERWHITE-01-qa-unittest-run.txt`）；README/`docs/04` L25/`docs/08`/`docs/10` 不声称 P2 Gate/`isolation_pass`/HLG 硬件；`git diff origin/main...HEAD -- contracts/` 空 | pass |

- 必跑命令：
  - `git pull` tip `483870a54f072e0f3f024e9a23069aa38daf11a1`。
  - `python -B tools/verify_color_superwhite.py`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：194 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01..02 做实现走读（不另造宽松阈值）。未声称 OBS/GPU HLG、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；真实 HLG 采集链；审定 PNG 彩色输入域仍为 `[0,1]`；GPU；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-COLOR-SUPERWHITE-01-qa.json` 仅含 `merge_policy.py` 规定的 assessment 键集合（无附加元数据）；运行日志见本页 `P2-REF-COLOR-SUPERWHITE-01-qa-*-run.txt`。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU `color-superwhite/v0` 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、外观 Gate、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。