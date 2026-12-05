# P2-CASE-SDR-NEUTRAL-01 案例机 SDR 中性起点 OBS 路径

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：在本案例机上取得**最小诚实 P2 真机推进**：OBS 30 portable + **有文档的 SDR Rec.709 合成源** → 信号确认 → `input.profile=rec709_sdr` → **中性** `grade_state` → 受控运行时写/读回；设备摸底记录采集/相机缺失；**不**声称 P2 Gate 通过、HLG/Log 硬件或 `isolation_pass`。
- 范围与非目标：
  - 范围：`review/runtime-private` OBS 30；产品 `RuntimeWritePath` + `WorkbenchUiBridge`；证据 JSON + 设备摸底文档；`verify_p2_case_sdr_neutral_evidence.py`。
  - 非目标：P2 Gate 关闭；Sony→Magewell→OBS 真链；raw HLG / S-Log；`isolation_pass=true`；F05/签名/客户安装；改 `contracts/`。
- 产品Gate/授权依据：`docs/04-evidence-and-open-questions.md` 真实链路分层；README「下一优先 P2 真机关单」；负责人例行 implement→证据→PR 授权（不含独立 review/merge）。
- 风险：G1（OBS 运行时、GPU 适配器）；非 G2 全套 isolation。
- AC：
  - AC-01：案例机设备摸底 JSON + `docs/120-p2-case-machine-device-inventory-2026-12-05.md` 记录 **capture/camera absent**；Sony→Magewell→OBS=`not_run`。
  - AC-02：已有非测试 portable `obs64` 则拒绝；OBS 30 portable 一次运行：`signal_confirmed`、中性 `rec709_sdr`、commit 接受且 pipe+scene 读回一致。
  - AC-03：摘要必填 `p2_gate=false`、`hlg_log_hardware=false`、`sdr_obs_case_evidence=true`、`isolation_pass=false`；合成源 `fixture_id=p2-case-sdr-neutral-01-v0` 固定入 summary。
  - AC-04：`tools/verify_p2_case_sdr_neutral_evidence.py` 对作者 summary 通过；portable CI + `product/tests` 绿；无 `contracts/` 改动；README/规划 Gate **不**标 P2 已关。
- 分支/Issue/PR：`codex/p2-case-sdr-neutral-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/49 · tip `99ca582`
- 实施上下文：`cursor-author.p2-case-sdr-neutral-01`
- 作者测试：
  - 设备摸底：`python tools/run_p2_case_sdr_neutral_obs30.py --run author --write-inventory` → `capture_absent=True`；`docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-device-inventory.json`
  - 案例机 OBS：`python tools/run_p2_case_sdr_neutral_obs30.py --run author` exit 0 → `run=pass`，`readback=True`，`profile=rec709_sdr`；证据 `docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-author/summary.json`（`obs_version=30.0.0`，`neutral_grade_state_sha256=38579b7f…`）
  - 验证：`python tools/verify_p2_case_sdr_neutral_evidence.py` → pass；旗标 `p2_gate=false` `hlg_log_hardware=false` `sdr_obs_case_evidence=true` `isolation_pass=false`
  - 单测：`python -m unittest discover -s product/tests -p test_*.py` → **186** OK
  - portable：`python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 限制：合成 GPU 源非相机/采集；无 HLG/Log；不关闭 P2 Gate / isolation
- 独立review：`cursor-review.p2-case-sdr-neutral-01.r49`；reviewed tip `103e770`；`P2-CASE-SDR-NEUTRAL-01-independent-review.md`；evidence `P2-CASE-SDR-NEUTRAL-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-case-sdr-neutral-01.q49`；tip `2e284cc`；`P2-CASE-SDR-NEUTRAL-01-qa.md`；evidence `P2-CASE-SDR-NEUTRAL-01-qa.json`；decision=pass，`open_findings=0`；案例机独立复跑 `q49a1`（非仅读作者 `author`）；审查 `P2-CASE-SDR-NEUTRAL-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：P2 Gate 全项；HLG/Log/采集真链；量化输出 CPU 链；外观 Gate；`isolation_pass`；F05。