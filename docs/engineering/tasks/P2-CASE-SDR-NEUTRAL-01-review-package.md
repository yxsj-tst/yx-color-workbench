# P2-CASE-SDR-NEUTRAL-01 审查包

- 任务：`P2-CASE-SDR-NEUTRAL-01.md`
- 分支：`codex/p2-case-sdr-neutral-01`
- 实施上下文：`cursor-author.p2-case-sdr-neutral-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04 是否由案例机证据、设备 JSON 与 runner/verifier 共同满足。
2. 合成源元数据是否固定写入 `summary.json`（`p2-case-sdr-neutral-01-v0` / `sdr_rec709`）；不得暗示相机或采集卡已接。
3. 中性 `grade_state` content_hash 是否为工厂 `rec709_sdr` 中性值；读回是否证明最后提交。
4. 必填旗标：`p2_gate=false`、`hlg_log_hardware=false`、`sdr_obs_case_evidence=true`、`isolation_pass=false`。
5. 无 `contracts/` 改动；README/03-gates 未把 P2 标为通过。

## 证据入口

- `docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-device-inventory.json`
- `docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-author/summary.json`（作者 run）
- `docs/120-p2-case-machine-device-inventory-2026-12-05.md`