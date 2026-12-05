# P2-CASE-MAGEWELL-SIGNAL-01 案例机 Magewell 活跃信号探针

状态：review（2026-12-05 第二轮独立 review 提出 6 项、其中 2 项阻塞；已全部修复并重采 `fix3`；等待第二轮重核；文档提交后推送）

- 用户/问题与可观察目标：设备接入案例机后，取得不启动 OBS 的最小可复现证据，确认 `USB Capture HDMI 4K Pro` 在线、DirectShow 可协商 4K59.94 NV12，并能读取非静止实时帧；严格保留相机型号、Picture Profile 与 HDMI InfoFrame 的未知状态。
- 范围与非目标：范围为 PnP/驱动/USB 父节点、DirectShow 能力、6 帧窗口内存读取与信号统计、脱敏摘要和离线 verifier。非目标为启动 OBS、保存原始帧、识别人脸/画面内容、确认 Sony 型号或菜单、推断 transfer/primaries、关闭 P2 Gate、`isolation_pass`、F05、安装或客户机操作。
- 产品Gate/授权依据：README 的“下一优先 P2 真机关单”；用户 2026-12-05 明确告知设备已连接。该授权仅覆盖案例机设备/信号探针，不扩大到 OBS 或客户设备。
- 风险G0/G1/G2及理由：G2。读取 UVC/DirectShow 真实设备输入并占用采集设备，按 [测试与QA](../testing.md)“G2覆盖输入来源/阶段”属受控验收；不写相机/采集卡设置、不启动 OBS、不保存帧。首轮误标 G1，已纠正。真实 Sony→Magewell→OBS 与色彩解释仍属未完成 G2。
- BA/交互/接口设计与异常、状态owner：探针 fail-closed；无目标设备、设备忙、协商失败、帧读取失败、窗口内所有帧完全相同或 metadata 不明确都保留原始状态，不补写推断。原始命令输出仅进 `review/runtime-private/`；Git 只接收脱敏摘要与验证器。
- 冻结契约/兼容/数据/回退影响：不改 `contracts/`，不改运行时产品状态；只新增工具、测试、摘要和诚实文档。删除新增文件即可回退。
- AC-01：PnP 摘要确认 VID/PID `2935:0015`、Camera 接口 `OK`、USB 父节点在线；序列号/完整 InstanceId 不进入 Git。
- AC-02：DirectShow 能力/实际流摘要确认 `3840x2160`、`60000/1001`、NV12、8-bit、tv/limited；颜色 metadata 原样标为 `bt470bg/bt709/unknown` 且 `interpretation_confirmed=false`。
- AC-03：读取 6 帧窗口但不落盘；记录帧数、单帧字节数、完全相同的连续帧对数、每一对 `YDIF/UDIF/VDIF` 与各通道最大值，至少一对差值大于零；不在 Git 记录帧哈希或像素内容。2026-12-05 在协商 59.94 的窗口内观察到成对重复帧，原“两帧”表述会随机误判冻结，故调整为本条；上游相机输出率与重复原因未确认，该 AC 修订待负责人确认。
- AC-04：摘要固定 `obs_started=false`、`camera_model_confirmed=false`、`picture_profile_confirmed=false`、`hdmi_infoframe_confirmed=false`、`p2_gate=false`、`isolation_pass=false`；离线 verifier 与单测通过。
- 依赖与待拍板项：Sony 型号、固件、Picture Profile、HDMI 输出菜单需负责人/现场显式记录；OBS 路径另开任务并需单独运行授权；AC-03 的两帧→六帧修订需负责人确认。
- 分支/Issue/PR：`codex/p2-case-magewell-signal-01`；Issue [#74](https://github.com/yxsj-tst/yx-color-workbench/issues/74)；PR [#73](https://github.com/yxsj-tst/yx-color-workbench/pull/73)；首版实施 tip `63e4182`，第二轮修复代码 tip `056a163`；任务卡随本 PR 的文档提交，PR head 以远端为准。
- 作者测试与原始输出：首版 `--run author` → `3840x2160@59.94 nv12 8-bit tv_limited`，`changing_frames=true`；公开摘要 `YDIF=3.53972` 取自未写出的第三个滤镜样本，两个实际输出帧为 `YDIF=3.4851`（[docs/121](../../121-p2-case-magewell-signal-2026-12-05.md)），legacy 摘要 SHA-256 `7629aff0f56fbc9b6567b85fecc338728a05b4f188a0fc5afa6139ce9bbc18f1`（schema v0，仅存历史）。加固后 `--run fix1` 两帧完全相同，fail-closed 未写摘要（原始输出保留）。六帧 `--run fix2` → 6 帧、2 对全零、`YDIF=2.3286`、`UDIF=0.67253`、`VDIF=0.699275`，SHA-256 `8d8472e457ec2636571807c15e519ced8f51cdd9e3786503366a655e8e30612e`（schema v1，仅存历史）。六帧 v2 `--run fix3` → 6 帧、2 对全零、`YDIF_max=2.32951`、`UDIF_max=0.671404`、`VDIF_max=0.698897`，公开逐对差值，SHA-256 `58033fe9a1d40dc0fd508a89140be34853e0f722d00b727150eb4bb8b20e7e06`（schema v2）。本地：定向 32 OK；全量 `python -B -m unittest discover -s product/tests -p test_*.py` → 348 OK；`python -B tools/ci/run_checks.py --suite portable` → pass；OBS 未启动。
- 独立review记录/版本/结论：2026-12-05 首轮 FAIL：standards 3 个硬违规 + 1 个判断项；spec 3 个阻塞。第二轮 review（`dsh-review.p2-case-magewell-signal-01.r1`，tip `18040b7`）changes_requested，6 项（高 1、中 1、低 4）：①把“α6400 30p”写成事实超出证据；②新 v0 摘要可绕过六帧规则；③公开摘要缺逐对值；④任务卡/审查包 tip 与推送状态过期；⑤默认 verifier 会验证未跟踪文件；⑥`main` 无单测且 `-O` 下 fail-open。已修复：撤回 30p 归因与未保留的 29.97 对照、v0/v1 按精确文件名+SHA-256 绑定、v2 公开 `pair_deltas` 与 `*_max`、改用 `git ls-files`、`-O` 拒绝运行、补 `main`/`collect_ffmpeg`/覆盖拒绝/验证失败单测；待第二轮重核。
- QA记录/版本/结论：2026-12-05 首轮 FAIL（独立 QA 复现 verifier 接受 `serial_number`、完整 `instance_id`、`frame_sha256` 等字段）。第二轮 QA（`dsh-qa.p2-case-magewell-signal-01.r1`，tip `18040b7`）AC-01..AC-04 全过、真机 `qa1` 得到 6 帧/2 对重复，但该结论基于随后被 review 指出问题的版本；修复后需重跑真机与复核。
- 合并/发布授权：pending；第二轮 review 尚未重核通过，不合并、不发布。不构成 OBS 运行、安装、P2 Gate 通过或 `isolation_pass`。
- 未验证项与交接：上游相机输出率与重复原因（30p 仅为假设，已从结论撤回）、相机型号（用户口头说明暂用 Sony α6400，设备侧未确认）、固件/菜单/Picture Profile、HDMI InfoFrame、transfer/primaries/matrix、10-bit、HLG/S-Log2/S-Log3、OBS source format/处理位置、完整 Sony→Magewell→OBS 链。历史两帧/只含最大值的摘要按原文保留（v0/v1 legacy），逐对与最大值以 [docs/121](../../121-p2-case-magewell-signal-2026-12-05.md) 与 `fix3` 摘要为准。
