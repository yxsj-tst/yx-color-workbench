# P2 案例机 Magewell 活跃信号记录（2026-12-05）

任务：`P2-CASE-MAGEWELL-SIGNAL-01`。本记录追加在早先“设备缺席”的 `docs/120` 之后，不覆盖当时事实。

## 已验证事实

- Windows PnP：`USB Capture HDMI 4K Pro`，Camera 类，状态 `OK`，VID/PID `2935:0015`；USB 父节点存在。
- 未启动 OBS；DirectShow 实际协商并读取两帧：`3840×2160 @ 59.94`、NV12、8-bit、tv/limited。
- 两帧之间 `YDIF=3.53972`、`UDIF=0.728219`、`VDIF=0.700203`，因此不是相同静止帧。
- 脱敏摘要：`docs/engineering/evidence/P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json`；SHA-256 `7629aff0f56fbc9b6567b85fecc338728a05b4f188a0fc5afa6139ce9bbc18f1`。
- 原始 ffmpeg/PnP 输出位于 Git 忽略的 `review/runtime-private/p2-case-magewell-signal-author/`；未保存图像。

## 不能由本证据推出

- DirectShow 报告 `tv, bt470bg/bt709/unknown`，字段语义与上游 HDMI InfoFrame 未取证；不能把它升级为已确认 transfer、primaries 或 matrix。
- HDMI 上游是否为 Sony、具体机型/固件、Picture Profile、HDMI 输出范围/位深均未记录。
- 未启动 OBS，因此未验证 OBS source format、色彩空间/范围设置或处理位置。
- 本记录不关闭 P2 Gate，不构成 `isolation_pass`、F05、发布或客户安装证据。

## 复现与离线验证

```powershell
python -B tools/run_p2_case_magewell_signal_probe.py --run <新字母数字标签>
python -B tools/verify_p2_case_magewell_signal_evidence.py <对应摘要路径>
```

每次运行必须使用新标签；不得覆盖历史原始输出或摘要。探针只读两帧但会短暂占用采集设备，运行前应确认 OBS 和其他采集程序未占用。
