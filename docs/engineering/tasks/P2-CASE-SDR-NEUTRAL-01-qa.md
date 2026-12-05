# P2-CASE-SDR-NEUTRAL-01 QA

- 版本：QA 对象 tip `2e284cca48348280b3ecd71e442b065a9543a1c0`（`2e284cc`；含独立 review 提交）；PR [#49](https://github.com/yxsj-tst/yx-color-workbench/pull/49) 分支 `codex/p2-case-sdr-neutral-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12；portable OBS **30.0.0** 位于 `review/runtime-private`（私有路径，不上 Git）。QA 开始前无非测试 `obs64` 进程。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-case-sdr-neutral-01`；review `cursor-review.p2-case-sdr-neutral-01.r49`；本 QA `cursor-qa.p2-case-sdr-neutral-01.q49`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 代码，未 merge，未发 GitHub 评论，未改 `P2-CASE-SDR-NEUTRAL-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `858ec288efade97e95bcfbe9b25cb44ec3bcdd0bdfd5eac74f8e26309b5a6217`）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 设备摸底 JSON + `docs/120-p2-case-machine-device-inventory-2026-12-05.md` 记录 capture/camera absent；Sony→Magewell→OBS=`not_run` | `P2-CASE-SDR-NEUTRAL-01-device-inventory.json`：`capture_absent=true`、`camera_absent=true`、`sony_magewell_obs_chain=not_run`、`hlg_log_hardware=false`。`P2-CASE-SDR-NEUTRAL-01-q49a1/device-inventory.json` 与上同（`captured_at_utc` 为 QA run 时点）。设备文档与 review 走读一致。 | pass |
| AC-02 | 已有非测试 portable `obs64` 则拒绝；OBS 30 一次运行：`signal_confirmed`、中性 `rec709_sdr`、commit 接受且 pipe+scene 读回一致 | QA 前无 `obs64`。`python tools/run_p2_case_sdr_neutral_obs30.py --run q49a1` exit 0（`P2-CASE-SDR-NEUTRAL-01-qa-obs-run.txt`）。`P2-CASE-SDR-NEUTRAL-01-q49a1/summary.json`：`obs_version=30.0.0`、`obs_exit_code=0`、`signal_confirmed=true`、`input_profile=rec709_sdr`、`commit.outcome=accepted`、`readback.pipe_ok=true`/`scene_ok=true`/`matches_commit=true`；`neutral_grade_state_sha256=38579b7f…` 与作者 run 一致（独立 `binding_id`/`run_id`）。 | pass |
| AC-03 | 摘要 `p2_gate=false`、`hlg_log_hardware=false`、`sdr_obs_case_evidence=true`、`isolation_pass=false`；`fixture_id=p2-case-sdr-neutral-01-v0` | `q49a1/summary.json` 旗标与合成源字段满足；`docs/04-evidence-and-open-questions.md` L29 与 README L20 仍不声称 P2 Gate/HLG/采集真链已关。 | pass |
| AC-04 | `verify_p2_case_sdr_neutral_evidence.py` 通过；portable CI + `product/tests` 绿；无 `contracts/`；README Gate 不标 P2 已关 | `python tools/verify_p2_case_sdr_neutral_evidence.py docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-q49a1/summary.json` pass（`P2-CASE-SDR-NEUTRAL-01-qa-verify-run.txt`，`summary_sha256=8c906aab…`）。作者 `summary.json` 仍 pass（未覆盖）。`python -B -m unittest discover -s product/tests -p test_*.py -q` → **186** OK（`P2-CASE-SDR-NEUTRAL-01-qa-unittest-run.txt`）。`python -B tools/ci/run_checks.py --suite portable` pass（`P2-CASE-SDR-NEUTRAL-01-qa-portable-ci-run.txt`，UTF-8）。`git diff origin/main...HEAD -- contracts/` 空。 | pass |

- 必跑命令：
  - `git pull` tip `2e284cca48348280b3ecd71e442b065a9543a1c0`。
  - `python tools/run_p2_case_sdr_neutral_obs30.py --run q49a1`：独立案例机 OBS 复跑（非仅读作者 `author` summary）。
  - `python tools/verify_p2_case_sdr_neutral_evidence.py docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-q49a1/summary.json`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：186 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** OBS 30 portable SDR 合成源中性写读路径（`run_id=q49a1`）。未改作者 `P2-CASE-SDR-NEUTRAL-01-author/summary.json`。未声称 `isolation_pass`、`p2_gate` 或 HLG/Log 硬件。
- 未测及原因/缺陷关联：Sony→Magewell→OBS 真链；raw HLG/Log；`--suite windows` CI；OBS 33；P7 F05；量化 CPU 链；外观 Gate 授权文件。合成 GPU 源非相机/采集。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-qa.json` 仅含 `merge_policy.py` 规定的 assessment 键集合（无附加元数据）；OBS `q49a1` 证据见本页与 `P2-CASE-SDR-NEUTRAL-01-q49a1/`。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。案例机 SDR 中性 OBS 写读在本机复现通过；**不**构成 P2 Gate 关闭、HLG/Log 硬件签收、`isolation_pass`、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。