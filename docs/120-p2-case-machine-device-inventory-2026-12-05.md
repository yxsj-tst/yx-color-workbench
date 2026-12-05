# P2 案例机设备摸底（2026-12-05）

本机角色：**案例机**（负责人 2026-12-05 确认；见 README / P7-SCOPE-CASE-MACHINE）。本记录服务 `P2-CASE-SDR-NEUTRAL-01`，不声称 Magewell/Sony/HLG/Log 已验证。

## 采集与相机

- **PnP 查询**（PresentOnly）：`Magewell|Sony|HDMI|Capture|UVC` → **无匹配设备**。
- **capture_absent**：是（运行时刻未接入采集卡）。
- **camera_absent**：是（运行时刻未接入相机/UVC 视频设备）。
- **Sony → Magewell → OBS 真机链**：`not_run`（无硬件，未做 HDMI/InfoFrame/SDK 取证）。

## OBS 与隔离资产

- Portable OBS 30：`review/runtime-private/`（与 P7 F01–F04 相同私有运行时）。
- 私有 SDR 现场素材板：`review/intake/private/sdr-field-scenario-board-v0/`（8-bit limited BT.709 OBS 输出帧；**不是**原始 HLG 输入）。

## 机器证据 JSON

权威结构化记录：`docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-device-inventory.json`（由 `tools/run_p2_case_sdr_neutral_obs30.py` 刷新 `captured_at_utc`）。

## 边界

- 本摸底**不**关闭 P2 Gate、**不**证明 HLG/S-Log 硬件路径、**不**构成 `isolation_pass`。
- 有采集/相机接入后的链路透传、菜单核对与信号测量须另任务记录（见 `docs/11-obs-recording-intake.md`、`docs/04-evidence-and-open-questions.md` §设备与系统待验证）。