# P2-CASE-SDR-NEUTRAL-01 review

- 对象commit或patch摘要/原始任务与设计：PR #49（https://github.com/yxsj-tst/yx-color-workbench/pull/49），分支 `codex/p2-case-sdr-neutral-01`。审查 tip `103e770d80602711219651d1fea899001a3d09f1`（短号 `103e770`）。提交历史：`99ca582`（runner/verifier/证据/单测）、`103e770`（任务卡 PR 链接）。`origin/main` = `0ba2a923e860e86556b571a51bfdd378b5cecf1e`。`git diff origin/main...103e770`：11 路径（README、`docs/04-evidence-and-open-questions.md`、设备摸底文档、证据 JSON、`product/tests/test_p2_case_sdr_neutral_evidence.py`、`tools/run_p2_case_sdr_neutral_obs30.py`、`tools/verify_p2_case_sdr_neutral_evidence.py`、任务卡与审查包）。**无 `contracts/`。**
- 执行者/上下文/独立性：**independent** · reviewer（非作者、非 QA）。
  - `implementation_context` = `cursor-author.p2-case-sdr-neutral-01`（与 `P2-CASE-SDR-NEUTRAL-01-review-package.md` 一致）
  - 本审查 `context` = `cursor-review.p2-case-sdr-neutral-01.r49`
  - 证据：`docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-review.json`
- 检查范围（AC符合性/实现正确性）：
  - **AC-01**：`collect_device_inventory`（`run_p2_case_sdr_neutral_obs30.py` L66-91）PnP 查询 `Magewell|Sony|HDMI|Capture|UVC`；`P2-CASE-SDR-NEUTRAL-01-device-inventory.json`：`capture_absent=true`、`camera_absent=true`、`sony_magewell_obs_chain=not_run`、`hlg_log_hardware=false`。`docs/120-p2-case-machine-device-inventory-2026-12-05.md` 与 JSON 一致，未声称采集/相机已接。
  - **AC-02**：`_obs_running_from_host`（L94-109、L185-186）已有同 portable `obs64` 则拒绝。作者证据 `summary.json`：`obs_version=30.0.0`、`obs_exit_code=0`、`signal_confirmed=true`、`input_profile=rec709_sdr`、`commit.outcome=accepted`、`readback.pipe_ok=true`/`scene_ok=true`/`matches_commit=true`、`neutral_grade_state_sha256` 等于工厂中性哈希。`_workbench_neutral_commit`（L120-160）经 `WorkbenchUiBridge` 确认 target/signal/frame 后提交中性 `rec709_sdr` grade_state。
  - **AC-03**：summary 硬编码 `p2_gate=false`、`hlg_log_hardware=false`、`sdr_obs_case_evidence=true`、`isolation_pass=false`（runner L485-488；证据文件同值）。`synthetic_source.fixture_id=p2-case-sdr-neutral-01-v0`、`color_space=sdr_rec709`、`capture_hardware=camera_hardware=absent`（`SYNTHETIC_SDR_REC709_SOURCE_V0` L36-51）。`notes` 与 `docs/04-evidence-and-open-questions.md` L29 明确不关闭 P2 Gate、不证明 HLG/Log/采集真链。
  - **AC-04**：审查者本地 `python tools/verify_p2_case_sdr_neutral_evidence.py` → pass（旗标与中性哈希核对）。`python -m unittest discover -s product/tests -p test_*.py` → **186** OK（含 `test_p2_case_sdr_neutral_evidence.py` 拒绝 `p2_gate=true`）。`python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）。README L5/L20 仍写 P2 Gate 未关、HLG/真链未关。
- 发现：无。open findings = 0。
- 修复复核与版本：无待修复阻塞项。结论针对 tip `103e770`。
- 未检查/未测及原因：未重跑案例机 `run_p2_case_sdr_neutral_obs30.py`（依赖私有 `review/runtime-private` OBS/GPU；作者 standing 证据已入库）。未验证 `windows` CI suite。未执行 QA、未发 GitHub PR 评论、未授权合并/发布。
- 结论：**reviewed**（assessment `decision=pass`）。不代替 QA，也不构成 P2 Gate 关闭、HLG/Log 硬件签收、`isolation_pass` 或合并授权。