# P2-CASE-MAGEWELL-SIGNAL-01 案例机 Magewell 活跃信号探针

状态：review（作者实现与案例机探针完成；独立 review / QA pending）

- 用户/问题与可观察目标：设备接入案例机后，取得不启动 OBS 的最小可复现证据，确认 `USB Capture HDMI 4K Pro` 在线、DirectShow 可协商 4K59.94 NV12，并能读取非静止实时帧；严格保留相机型号、Picture Profile 与 HDMI InfoFrame 的未知状态。
- 范围与非目标：范围为 PnP/驱动/USB 父节点、DirectShow 能力、两帧内存读取与信号统计、脱敏摘要和离线 verifier。非目标为启动 OBS、保存原始帧、识别人脸/画面内容、确认 Sony 型号或菜单、推断 transfer/primaries、关闭 P2 Gate、`isolation_pass`、F05、安装或客户机操作。
- 产品Gate/授权依据：README 的“下一优先 P2 真机关单”；用户 2026-12-05 明确告知设备已连接。该授权仅覆盖案例机设备/信号探针，不扩大到 OBS 或客户设备。
- 风险G0/G1/G2及理由：G1；读取 UVC/DirectShow 活跃输入，可能占用采集设备，但不写相机/采集卡设置、不启动 OBS、不保存帧。真实 Sony→Magewell→OBS 与色彩解释仍属未完成 G2。
- BA/交互/接口设计与异常、状态owner：探针 fail-closed；无目标设备、设备忙、协商失败、帧读取失败、两帧完全相同或 metadata 不明确都保留原始状态，不补写推断。原始命令输出仅进 `review/runtime-private/`；Git 只接收脱敏摘要与验证器。
- 冻结契约/兼容/数据/回退影响：不改 `contracts/`，不改运行时产品状态；只新增工具、测试、摘要和诚实文档。删除新增文件即可回退。
- AC-01：PnP 摘要确认 VID/PID `2935:0015`、Camera 接口 `OK`、USB 父节点在线；序列号/完整 InstanceId 不进入 Git。
- AC-02：DirectShow 能力/实际流摘要确认 `3840x2160`、`60000/1001`、NV12、8-bit、tv/limited；颜色 metadata 原样标为 `bt470bg/bt709/unknown` 且 `interpretation_confirmed=false`。
- AC-03：读取两帧但不落盘；记录帧数、单帧字节数与 `YDIF/UDIF/VDIF`，至少一个差值大于零；不在 Git 记录帧哈希或像素内容。
- AC-04：摘要固定 `obs_started=false`、`camera_model_confirmed=false`、`picture_profile_confirmed=false`、`hdmi_infoframe_confirmed=false`、`p2_gate=false`、`isolation_pass=false`；离线 verifier 与单测通过。
- 依赖与待拍板项：Sony 型号、固件、Picture Profile、HDMI 输出菜单需负责人/现场显式记录；OBS 路径另开任务并需单独运行授权。
- 分支/Issue/PR：`codex/p2-case-magewell-signal-01`；PR [#73](https://github.com/yxsj-tst/yx-color-workbench/pull/73)；实施 tip `63e4182`。
- 作者测试与原始输出：`python -B tools/run_p2_case_magewell_signal_probe.py --run author` → `3840x2160@59.94 nv12 8-bit tv_limited`，`changing_frames=true`，`YDIF=3.53972`；`python -B tools/verify_p2_case_magewell_signal_evidence.py` → pass，摘要 SHA-256 `7629aff0f56fbc9b6567b85fecc338728a05b4f188a0fc5afa6139ce9bbc18f1`；`python -B -m unittest discover -s product/tests -p test_*.py` → 321 OK；`python -B tools/ci/run_checks.py --suite portable` → pass；OBS 未启动。
- 独立review记录/版本/结论：pending。
- QA记录/版本/结论：pending。
- 合并/发布授权：pending；不构成 OBS 运行、发布、安装或 P2 Gate 通过。
- 未验证项与交接：Sony 型号/菜单/信号语义、HDMI InfoFrame、10-bit、HLG/S-Log2/S-Log3、OBS source format/处理位置、完整 Sony→Magewell→OBS 链。
