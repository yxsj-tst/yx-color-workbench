# P2-REF-BT709-OETF-01 QA

- 版本：QA 对象 tip `f958358a0ee4f4f2d991039c19ad46768e412ac7`（`f958358`；含独立 review 提交）；PR [#55](https://github.com/yxsj-tst/yx-color-workbench/pull/55) 分支 `codex/p2-ref-bt709-oetf-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-bt709-oetf-01`（与审查包一致）；review `cursor-review.p2-ref-bt709-oetf-01.r55`；本 QA `cursor-qa.p2-ref-bt709-oetf-01.q55`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-BT709-OETF-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `5de99765e08680c2583eb21b3ab7a04e96537a03e74280177da17371792581f9`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | ITU-R BT.709-6 分段 OETF/逆 OETF；`L≥0.018` 幂支；`>1` clip+`clipped_flag`（INFERENCE）；负/非有限拒绝；逆 OETF 后线性超范围不 clamp | 走读 `tools/bt709_oetf.py` L10-16 published 常数、L51-55 forward `L>=LINEAR_BREAK` 幂支、L58-62 inverse `V>=V_CUT`、L19-24 非法拒绝、L27-48 clip+flag、L69-70 decode 不 clamp；独立 `python -B tools/verify_bt709_oetf.py` → 16/16（`P2-REF-BT709-OETF-01-qa-verify-run.txt`） | pass |
| AC-02 | 固定向量 JSON + verifier；黑/白/18% 灰、breakpoint ±1e-8、逆 OETF 向量、往返、非法与 clip；≥3 条 BT.709-D65→BT.2020 串联 | `tests/reference/bt709-oetf-v0.1.json` 向量集与 3 条 `working_chain`；QA verifier `decode_vectors=10`、`encode_vectors=6`、`working_domain_chained=3`、`encode_decode_round_trip_vectors=5`、`invalid_bt709_rejections=1`、`max_abs_error=0`（同上日志） | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_bt709_oetf.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-BT709-OETF-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；`python -m unittest discover -s product/tests -p test_*.py` → **219** OK（`P2-REF-BT709-OETF-01-qa-unittest-run.txt`）；README/`docs/04`/`docs/05` 不声称 P2 Gate/`isolation_pass`/相机 HDMI；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON 标注 published vs INFERENCE；`transfer.s_cinetone=camera_rendered_look_no_published_inverse_not_in_this_stage`；verifier 末行诚实 `stage_status` | 走读 `bt709-oetf-v0.1.json` `transfer`/`out_of_range_input`/`not_bt1886`/`not_s_cinetone_inverse`/`s_cinetone`；QA verify 末行 `stage_status=synthetic_cpu_reference_bt709_oetf_not_bt1886_not_cinetone_inverse_not_camera_hdmi_not_p2_gate`（`P2-REF-BT709-OETF-01-qa-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `f958358a0ee4f4f2d991039c19ad46768e412ac7`。
  - `python -B tools/verify_bt709_oetf.py`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**219** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读（不另造宽松阈值）。未声称相机→Magewell→OBS、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；HDMI/legal 标签；相机/OBS 真链；S-Cinetone 真链；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-BT709-OETF-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-BT709-OETF-01-qa-*-run.txt`（UTF-8）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU BT.709 OETF reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。