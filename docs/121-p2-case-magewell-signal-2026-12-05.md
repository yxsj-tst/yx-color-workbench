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

## 复核更正（2026-12-05 接手复核）

- 上文 `YDIF=3.53972`、`UDIF=0.728219`、`VDIF=0.700203` 取自第三个 `signalstats` 样本；同一次 ffmpeg 原始输出记录 `frame=    2`，即 muxer 只写出两帧，第三个样本来自经过滤镜、但未写进 framemd5 的帧。按帧序，两个实际输出帧（第 0→1 帧）对应第二个样本：`YDIF=3.4851`、`UDIF=0.722087`、`VDIF=0.698012`。两帧不同的结论仍成立，但公开记录里的差分数值归属错误；历史摘要与哈希按原样保留，不覆盖。
- 探针已按独立 review/QA 意见加固：命令非零退出即失败；`select=lte(n,1)` 把滤镜图限制为写出的两帧；解析器要求每项统计恰好两个样本、且首帧差值必须为零；写公开摘要前先跑离线 verifier；verifier 改为字段白名单。负向单测见 `product/tests/test_p2_case_magewell_signal_evidence.py`。
- 修正版真机重采尚未执行：当前 `obs64` 正在运行，可能占用 `USB Capture HDMI 4K Pro`；按边界不启动、不操作该 OBS。新运行须使用新标签，不覆盖 `P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json`。
