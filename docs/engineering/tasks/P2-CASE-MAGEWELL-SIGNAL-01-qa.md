# P2-CASE-MAGEWELL-SIGNAL-01 QA

- 版本commit/产物hash、环境：
  - 任务 [Issue #74](https://github.com/yxsj-tst/yx-color-workbench/issues/74)、PR [#73](https://github.com/yxsj-tst/yx-color-workbench/pull/73)；分支 `codex/p2-case-magewell-signal-01`；本轮被验 head `ce886c8e4b1879a2d148fd6715fd0aa43b82ff51`（`ce886c8`，2026-12-05；代码修复 `056a163`），`origin/main` 基线 `34c778cb47f7aa645900dfb3a0342fd408b657af`；`git diff --stat main...HEAD` 12 个路径、1288 insertions/2 deletions，无 `contracts/`。
  - 环境：Windows 11 专业工作站版 10.0.26300（64 位），主机 `PC-20260906CCKX`；Python 3.12.10；PowerShell 7.6.7；ffmpeg 9.0.2-full_build-www.gyan.dev；OBS 验收前后均未运行（`Get-Process -Name obs64` 为空）。
  - 设备：`USB Capture HDMI 4K Pro`，Camera 类，VID/PID `2935:0015`，驱动 Microsoft `10.0.26100.9711`。独立复核 Camera 与 USB 父节点均 `Status=OK`、`Present=True`（完整 InstanceId、序列号已脱敏，不写入 Git）。
  - 本轮证据：`docs/engineering/evidence/P2-CASE-MAGEWELL-SIGNAL-01-qa2-summary.json`（schema v2），SHA-256 `c4e2318155d55b207a1f13f9404670f2e54162519c20be291a1ca309697c61aa`；原始命令输出在 Git 忽略的 `review/runtime-private/p2-case-magewell-signal-qa2/`（`pnp.json`、`ffmpeg-probe.txt`、`console.txt`）。
  - 已提交证据未改：`author` v0 `7629aff0f56fbc9b6567b85fecc338728a05b4f188a0fc5afa6139ce9bbc18f1`、`fix2` v1 `8d8472e457ec2636571807c15e519ced8f51cdd9e3786503366a655e8e30612e`、`fix3` v2 `58033fe9a1d40dc0fd508a89140be34853e0f722d00b727150eb4bb8b20e7e06`。上一轮 QA 的未跟踪 `qa1` v1 摘要（SHA-256 `a5f3bab519fa7faabc59fdcbce2e126ff9ea00bcf491af02c9c24e4f7a219085`）未改动，但新 verifier 已按 legacy 绑定拒绝它，本轮结论不使用该文件。
  - 工作区注意：本轮开始时存在上一轮 QA 与独立 review 的未跟踪记录（`qa1` 摘要、`-qa.json`、`-qa.md`、review 文件）；本轮未改动其中历史摘要，只更新本任务 QA 两份记录并新增 `qa2` 摘要与私有原始输出。

- 执行者/独立性：
  - DeepSeek Harness 独立 QA 子代理（上下文保持 `dsh-qa.p2-case-magewell-signal-01.r1`），非作者、非 review 执行者，未参与实现或修复；本轮在新 head 上重新执行真机与全部负向检查，不沿用上一轮基于旧 head 的通过结论。
  - 写入范围仅限本记录、`P2-CASE-MAGEWELL-SIGNAL-01-qa.json`、`qa2` 摘要与 `qa2` 私有原始输出；未 commit、未 push、未发 GitHub 评论、未启动或操作 OBS、未写相机/采集卡设置、未保存图像或视频帧。

| AC | 前提/操作/预期 | 实际结果/证据 | 结论 |
|---|---|---|---|
| AC-01 | PnP 摘要确认 VID/PID `2935:0015`、Camera 接口 `OK`、USB 父节点在线；摘要不含序列号/完整 InstanceId。 | qa2 摘要 `device`：`status=OK`、`class=Camera`、`usb_vid=2935`、`usb_pid=0015`、`usb_parent_present=true`。独立 `Get-PnpDevice` 复核 Camera 与 USB 父节点均 `Status=OK`、`Present=True`（父节点为 USB Composite Device）。对 qa2 摘要做隐私扫描：无序列号、`instance_id`、完整 InstanceId、`frame_sha256` 或像素内容（仅合法字段 `pixel_format`）；含序列号的原始 PnP 文本只在 Git 忽略的 `review/runtime-private/p2-case-magewell-signal-qa2/pnp.json`。摘要的父节点证据为 `usb_parent_present`（存在性），父设备 Status 由本轮独立查询补足。 | pass |
| AC-02 | 摘要确认 `3840x2160`、`60000/1001`、NV12、8-bit、tv/limited；颜色 metadata 原样且 `color_interpretation_confirmed=false`。 | qa2 摘要 `stream`：`3840x2160`、`fps_requested_num/den=60000/1001`、`fps_reported=59.94`、`pixel_format=nv12`、`bit_depth=8`、`range=tv_limited`、`color_metadata_verbatim="tv, bt470bg/bt709/unknown"`、`color_interpretation_confirmed=false`。私有原始 ffmpeg 输入流同样为 `nv12(tv, bt470bg/bt709/unknown), 3840x2160, 59.94 fps`；6 个 `YBITDEPTH` 样本全部为 8。README、`docs/04`、`docs/121` 已撤回 30p 归因，未把该 metadata 升级为 transfer/primaries/matrix。 | pass |
| AC-03 | 读取 6 帧窗口、不落盘画面；记录帧数、单帧字节数、完全相同连续帧对数、每一对 `YDIF/UDIF/VDIF` 与各通道最大值；至少一对差值大于零。 | 真机 `--run qa2` exit 0：schema v2、`frames_read=6`、`frame_bytes=12441600`、`identical_consecutive_pairs=2`、`changing_frames=true`；公开 `pair_deltas` 5 对为 `2.32719/0/2.32718/0/2.32675`（YDIF），对应 `UDIF=0.67198/0/0.671405/0/0.672413`、`VDIF=0.698616/0/0.699193/0/0.698409`；`ydif_max=2.32719`、`udif_max=0.672413`、`vdif_max=0.699193`，与私有 raw 六帧样本完全一致；verifier 反推最大值为 2.32719/0.672413/0.699193 并反推全零对数为 2。摘要不含帧哈希/像素，`framemd5` 哈希只在 Git 忽略目录；qa2 私有目录无任何图像/视频/原始像素文件。 | pass |
| AC-04 | 摘要固定 `obs_started=false`、`camera_model_confirmed=false`、`picture_profile_confirmed=false`、`hdmi_infoframe_confirmed=false`、`p2_gate=false`、`isolation_pass=false`；verifier 与单测通过。 | qa2 摘要六个标记均为 `false`，`sony_magewell_obs_chain=not_run`。默认 verifier 只校验 `git ls-files` 的 3 份已提交摘要（author/fix2/fix3），exit 0；显式 qa2 路径 exit 0；定向 32 tests OK、全量 348 tests OK、portable 套件 passed；`python -O` 下 verifier 与探针均在导入时拒绝、未创建目录/摘要；新造 v0/v1 摘要、legacy 改字节/改文件名均被拒；v2 敏感字段与 `pair_deltas` 不一致篡改均被拒。AC-03 的“六帧 + 逐对”修订仍待负责人确认（见限制）。 | pass |

## 命令与结果

均在仓库根 `D:\Users\Administrator\Desktop\调色台\yx-color-workbench` 执行；原始输出另存于 `%TEMP%` 与 qa2 私有目录 `console.txt`。

1. 真机探针（本轮唯一一次运行；设备短暂占用，未重试）：

   ```text
   python -B tools/run_p2_case_magewell_signal_probe.py --run qa2
   p2_case_magewell_signal: summary=P2-CASE-MAGEWELL-SIGNAL-01-qa2-summary.json
   stream=3840x2160@59.94 nv12 8-bit tv_limited
   changing_frames=true identical_consecutive_pairs=2 ydif_max=2.32719 udif_max=0.672413 vdif_max=0.699193
   obs_started=false p2_gate=false isolation_pass=false
   EXIT_CODE=0
   ```

2. 全量单测：`python -B -m unittest discover -s product/tests -p "test_*.py"` → `Ran 348 tests in 1.219s`、`OK`、exit 0（仅 PySide6 字体目录警告；`main` 成功路径会打印所生成临时摘要的探针输出，属测试内临时目录，不写仓库）。

3. 定向单测：`python -B -m unittest discover -s product/tests -p "test_p2_case_magewell_signal_evidence.py" -v` → `Ran 32 tests`、`OK`、exit 0（含 `main`、`collect_ffmpeg`、覆盖拒绝、verifier 失败不写摘要、`-O` 拒绝、v0/v1 绑定、pair_deltas 一致性）。

4. portable CI：`python -B tools/ci/run_checks.py --suite portable` → `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`、exit 0。

5. 默认 verifier：`python -B tools/verify_p2_case_magewell_signal_evidence.py` → 只打印 author(v0)、fix2(v1)、fix3(v2) 三份已提交摘要，`QA2_ABSENT_IN_DEFAULT`、`QA1_ABSENT_IN_DEFAULT`，exit 0。

6. 显式 qa2：`python -B tools/verify_p2_case_magewell_signal_evidence.py docs/engineering/evidence/P2-CASE-MAGEWELL-SIGNAL-01-qa2-summary.json` → `verified summary=...qa2-summary.json`、schema v2、`summary_sha256=c4e2318155d55b207a1f13f9404670f2e54162519c20be291a1ca309697c61aa`，exit 0。

7. `python -O -B tools/verify_p2_case_magewell_signal_evidence.py` 与 `python -O -B tools/run_p2_case_magewell_signal_probe.py --run qa2opt` → 均在导入时抛 `RuntimeError: ... do not run with -O`，exit 1；未创建 `qa2opt` 私有目录或摘要。

## 负向检查

篡改副本全部在 `%TEMP%` 生成，仓库内已提交摘要与上一轮 `qa1` 摘要未改动。

| 检查 | 结果 |
|---|---|
| v2 未修改副本（对照） | exit 0，接受 |
| 新造 v0（`run_id=future2frame`） | 拒绝（legacy run_id 绑定） |
| 新造 v1（`run_id=future6frame`） | 拒绝（legacy run_id 绑定） |
| author 原始字节复制为新文件名 | 拒绝：`unrecognized legacy summary name` |
| author 原始字节末尾加换行、仍用固定文件名 | 拒绝：`legacy summary bytes changed` |
| fix2 原始字节复制为新文件名 | 拒绝：`unrecognized legacy summary name` |
| 新内容 v0 使用新文件名 | 拒绝：`unrecognized legacy summary name` |
| v2 `device.serial_number` / 完整 `device.instance_id` / `stream.frame_sha256` / 顶层额外字段 / pair 额外字段 | 均拒绝：`unexpected fields in ...` |
| 只改 `ydif_max` | 拒绝（与 pair 最大值不一致） |
| 改一对 pair 但不改 max | 拒绝（max 不一致） |
| 删除/新增 pair、改 `identical_consecutive_pairs`、改 `changing_frames` | 均拒绝 |
| pair 为负值 / bool / 缺键 | 拒绝（类型、范围或 KeyError） |
| pair 与 max 同时改成自洽新值 | 接受（verifier 非签名，见限制） |
| 默认 verifier | 不包含未跟踪 qa2/qa1，仅 3 份 tracked 摘要 |
| `--include-untracked` | 会纳入未跟踪文件；本工作区因上一轮未跟踪 qa1（v1、非固定 legacy 文件名）在 qa1 处拒绝并 exit 1，qa2 未被枚举到；显式 qa2 路径可正常校验 |
| 重复运行 `--run qa2` | 38 ms 内在 `private_dir.mkdir` 抛 `FileExistsError`，qa2 私有文件哈希/时间戳不变、摘要未覆盖、未重新采集 |
| `-O` 运行 verifier/探针 | 导入时拒绝，探针未接触设备、未创建目录或摘要 |

## 正常/异常/回归、兼容、恢复/隐私检查范围

- 正常：qa2 为活信号，6 帧中 2 对完全重复、3 对非零，重复节奏与已提交 `fix3` 及上一轮 `qa1` 一致；公开逐对值与私有 raw 六帧样本、最大值、全零对数三者互相一致。
- 异常/失败关闭：非零命令退出、统计样本数不匹配、首帧非零差值、帧尺寸/位深变化、静态窗口、未知/敏感字段、pair 最大值/计数不一致、新造 v0/v1、legacy 改字节/改文件名、`-O`、重复标签均被拒绝；生成期先跑 verifier 再写摘要。
- 回归：全量 348 tests OK（含本任务 32 项）、portable 套件通过；未改源码/测试/契约/其他文档。
- 兼容：v2 为当前 schema；v0/v1 仅按精确文件名+SHA-256+run_id 作为 legacy 接受；上一轮未跟踪 qa1 摘要被新规则正确拒绝，不作为本轮证据。
- 隐私：qa2 摘要无序列号、完整 InstanceId、帧哈希或像素；含序列号的 PnP 原文与帧哈希只在 Git 忽略目录；README/docs/04/docs/121 已撤回“α6400 30p”事实性表述，只保留“59.94 窗口内观察到成对重复帧、上游源率未确认”。
- OBS/设备边界：全程未启动 OBS、未操作 OBS、未保存帧、未写相机/采集卡设置；探针仅经 DirectShow 只读采集。

## 未测及原因/缺陷关联

- 上游相机输出率与重复原因未确认：没有保留 29.97 对照原始输出，30p 归因已撤回，不能把协商 59.94 当作真实 60fps 源；本轮只观察到 59.94 窗口内成对重复。
- 未取证相机型号/固件、Picture Profile、HDMI 输出菜单、HDMI InfoFrame、transfer/primaries/matrix；相机型号仅为用户口头说明，摘要 `camera_model_confirmed=false`。
- 未测 OBS source format/处理位置、完整 Sony→Magewell→OBS 链、10-bit、HLG/S-Log2/S-Log3、F05、安装/客户机；`p2_gate=false`、`isolation_pass=false`。
- AC-03 由“两帧”改为“六帧 + 逐对/最大值”属验收条件修订，技术上是收紧，但仍需负责人在签收前明确确认；本 QA 按修订后的 AC-03 判定。
- verifier 是结构白名单与一致性校验，不是签名：把 pair 与 max 同时改成自洽新值（或整体重写摘要）无法离线识别；若需防篡改，应另加签名或与保留的私有原始输出交叉核对。
- 非阻塞观察（不属于 AC 发现，未计入 `open_findings`）：探针模块 docstring 第 8 行仍写 “count that does not match the two muxed output frames”，与实际六帧窗口（`FRAMES_READ=6`）不符，属历史措辞未同步；不影响运行行为、AC-03 或本轮判定，建议作者顺手修正。
- 默认 verifier 的 tracked-only 行为正确；`--include-untracked` 在当前工作区会因上一轮未跟踪 qa1 摘要而失败，这是遗留 QA 文件与新 legacy 规则交互的结果，不是 tracked-only 门禁缺陷；正式提交前应由负责人清理或忽略遗留未跟踪证据。
- 摘要的“USB 父节点在线”在摘要中只以 `usb_parent_present` 表达存在性；本轮另行查询确认父设备 `Status=OK/Present=True`，但未把该查询写入摘要字段。
- 探针单次窗口会短暂占用采集设备；本记录只覆盖 qa2 一次真机运行，未使用 `qa2b`。若摘要已存在但私有目录被手工删除，探针会先采集再拒绝写摘要（不覆盖）；本轮未触发。

## 当前结论与允许推进范围

- AC-01、AC-02、AC-03、AC-04 全部 pass；无未解决阻塞发现；`open_findings=0`，`decision=pass`。
- 本结论只覆盖本任务 AC 与 qa2 真机证据；不关闭 P2 Gate，不构成 `isolation_pass`、F05、发布、安装或客户机证据，也不代替第二轮独立 review 重核。
- 允许推进：第二轮独立 review 对新 head `ce886c8` 重核通过后，由负责人决定是否合并及后续真机任务；commit/push/评论与合并均未由本 QA 执行。

- 负责人验收/部署授权另行记录。
