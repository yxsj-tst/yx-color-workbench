# P2-REF-SCINETONE-LOOK-01 QA

- 版本：QA 对象 tip `cf939a0c01200d4cb8e68ba92eb4917dfc14b8c5`（`cf939a0`；含独立 review 提交）；PR [#57](https://github.com/yxsj-tst/yx-color-workbench/pull/57) 分支 `codex/p2-ref-scinetone-look-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-scinetone-look-01`（与审查包一致）；review `cursor-review.p2-ref-scinetone-look-01.r57`；本 QA `cursor-qa.p2-ref-scinetone-look-01.q57`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-SCINETONE-LOOK-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `5fa7ca2ba2dadba7d8ab11ecca83409818016e20cb709e4ebcaf22294d3a198c`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `scinetone-look/v0.1` 归一化 look RGB；finite/非负 → `invalid_scinetone_signal`；`>1` clip+`clipped_flag`；identity `look_rgb`；`scene_linear_decode=false`；无逆 OETF | 走读 `tools/scinetone_look.py` L12-14 policy/working_domain、L17-22 validate 负/非有限、L25-34 `>1` clip+flag、L37-48 identity 与 `scene_linear_decode=false`；QA `python -B tools/verify_scinetone_look.py` → 4/4、`clip_vectors=1`、`invalid_scinetone_rejections=1`、`max_abs_error=0`（`P2-REF-SCINETONE-LOOK-01-qa-verify-run.txt`） | pass |
| AC-02 | 固定向量 JSON + verifier；黑/中灰/白、`>1` clip、非法负值；`transfer=CAMERA_RENDERED_LOOK`；`working_domain_chain=not_applicable_no_published_inverse` | `tests/reference/scinetone-look-v0.1.json` 4 向量 + 1 `invalid_scinetone_vectors`；QA verifier `count=4 passed=4`、`working_domain=not_applicable_no_published_inverse`（同上日志）；`product/tests/test_scinetone_look.py` 随 236 OK unittest 覆盖 identity、非法、clip、向量重放 | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_scinetone_look.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-SCINETONE-LOOK-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；`python -m unittest discover -s product/tests -p test_*.py` → **236** OK（`P2-REF-SCINETONE-LOOK-01-qa-unittest-run.txt`）；README/`docs/04`/`docs/05` 不声称 P2 Gate/`isolation_pass`/相机 HDMI/OBS 硬件；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON 声明 Sony help look、**无 published inverse**；未来实测须新 policy；verifier 末行诚实 `stage_status`；`bt709-oetf` `s_cinetone` 指向本阶段 | 走读 `scinetone-look-v0.1.json` `transfer`/`future_measured_transform`/`not_bt709_oetf_inverse`；`bt709-oetf-v0.1.json` `s_cinetone` 指针与 `not_s_cinetone_inverse`；QA verify 末行 `stage_status=synthetic_cpu_reference_scinetone_look_identity_no_published_inverse_not_camera_hdmi_not_p2_gate`（`P2-REF-SCINETONE-LOOK-01-qa-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `cf939a0c01200d4cb8e68ba92eb4917dfc14b8c5`。
  - `python -B tools/verify_scinetone_look.py`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**236** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读（不另造宽松阈值）。未声称相机→Magewell→OBS、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；HDMI/legal 标签；相机/OBS 真链；S-Cinetone 实测逆曲线；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-SCINETONE-LOOK-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-SCINETONE-LOOK-01-qa-*-run.txt`（UTF-8）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU S-Cinetone look identity 输入路径在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。