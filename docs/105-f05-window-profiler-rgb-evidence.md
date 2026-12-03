# W1：T4/T8 测量范围修复

2026-12-03，基线 b8994de，仍在 codex/f05-clean-machine。

## 开测前方案

T4 保持 OBS profiler `render_displays` p99 与 1.5ms 阈值，用两个累计直方图的桶计数相减得到正式段样本，不能相减两个 p99。保留边界前后 QPC；采样边界需位于预定边界后一个帧周期内，否则判证据不完整。直方图样本数与 tick 覆盖允许最多两条边界差；这两个限制属于计量完整性检查，不改变产品性能阈值。

T8 检查每个正式段 tick 对应的预览纹理。将场景渲染到640×360纹理，使用该纹理绘制 display，并通过三槽 staging 延迟读回。每帧记录实际 RGB 非零像素见证（RGB24 原始值及像素索引）；alpha 不参与黑帧判断。全黑帧记录零见证；缺帧/重复/映射失败判不完整，零见证判失败。此证据覆盖提交给预览绘制的纹理，不覆盖交换链、桌面合成和实体屏幕。检查成本包含在 render_displays 统计中，不能从成本中扣除。

新格式为 schema3，旧schema1/2保持原重放口径。场景源与4K画布不变，但 C 档新增中间预览纹理与检查读回，是新的测量构建，不能沿用旧 C 档性能结论。RGB见证只证明帧非黑，不证明颜色准确性或每个像素都正确。

本轮只做有明确目的的短时诊断：`windowdiag1`，OBS30/33，A/B/C，每档5秒预热+15秒采样；同一构建。负例 `windowblack1` 仅33/C，用显式 `--test-black-at 600` 将第600次display回调清黑，预期检测到至少一帧黑并失败。故障注入在meta披露。不作为新的正式final轮次，不重跑到通过。

验收：离线直方图差分/非法边界测试、黑帧正例/缺证据负例、原生RGB扫描测试、双宿主正常退出及原始证据。F05仍blocked；正式60+600秒验收和独立review/QA未覆盖。

## 实际命令

```powershell
python -B -m unittest discover -s tools -p test_f05_sample_metrics.py
./tools/build_f05_measure_probe.ps1 -Out (Resolve-Path review/runtime-private/f05-window-build)
python -B tools/run_f05_performance.py --run windowdiag1 --versions 30,33 --profiles A,B,C --warmup 5 --measure 15 --preview-mode display --probe review/runtime-private/f05-window-build/f05-measure-probe.dll
python -B tools/verify_f05_performance.py --run windowdiag1 --versions 30,33
python -B tools/run_f05_performance.py --run windowblack1 --versions 33 --profiles C --warmup 5 --measure 15 --preview-mode display --test-black-at 600 --probe review/runtime-private/f05-window-build/f05-measure-probe.dll
python -B tools/verify_f05_performance.py --run windowblack1 --versions 33
python -B tools/ci/run_checks.py --suite windows
python -B tools/ci/run_checks.py --suite portable
python -B tools/debug/diagnose_f05_offline.py
git diff --cached --check
```

构建目录先以 New-Item 创建。只用本地OBS30 SDK编译，两个实际宿主运行验证。vcvars64.bat 初始化后执行：

```text
cl /nologo /EHsc /std:c++17 tools\test_f05_sample_queue.cpp /Fo:review\runtime-private\f05-window-build\queue.obj /Fe:review\runtime-private\f05-window-build\queue-test.exe
review\runtime-private\f05-window-build\queue-test.exe
```

原生测试退出0：验证不把alpha255的黑色像素误当非黑、扫描到末像素的非零RGB，并运行此前队列满/跨线程序号测试。Python 9项针对性测试通过；Windows套件149项通过。历史24档T2复算匹配。均为作者测试，独立review/QA仍pending。

## 实测结果

windowdiag1六档均正常退出，probe-stopped齐全、forced_close=false，各有obs.log；队列最终清单无溢出或断序。windowblack1同样正常退出。每个档位只执行一次；负例修订只重放原始文件。

| 场景 | 正式段tick | display回调 | RGB见证 | 黑帧见证 | T4直方图样本 / p99 | 结论 |
|---|---:|---:|---:|---:|---|---|
| windowdiag1 30/C | 900 | 896 | 896 | 0 | 900 / 0.688ms | T4短段指标在阈值内，T8缺4帧证据 |
| windowdiag1 33/C | 900 | 900 | 900 | 0 | 900 / 0.678ms | T4/T8在本短段范围内有证据 |
| windowblack1 33/C | 900 | 897 | 897 | 1 | 900 / 0.744ms | 成功检出注入黑帧，同时缺3帧覆盖 |

30/C缺回调的时间为ready后8.092505、11.592503、15.659171、17.859170秒。OBS30本地源文件 `libobs/obs-display.c` 的 `render_display_begin` 在 `gs_is_present_ready()` 为false时不会进入draw回调；这是缺回调的可能机制，运行证据没有逐次记录该返回值，不能当作已证实原因。没有把缺失帧按非黑计数，未撤销开测前逐tick覆盖要求。

另有 **windowdiag1 33/B T2短段超线**：1/898 = 0.1114%，在ready后19.568194秒出现33.333332ms时间戳跳跃；关联滤镜样本0.0143ms，事件序号完整，队列未溢出。说明本次OBS视频时间确实跨了周期，不能用旧轮询漏采解释这一条；但没有证明CPU/GPU/调度根因，也不能外推成10分钟正式结果。其它五档短段T2观测为0。

校验原文摘要：

```text
30/C: INCOMPLETE ... "display_p99": "0.688ms", "display_samples": "900", "black_frames": "0"
  - pending: T8: RGB/display coverage incomplete or duplicated
33/B: FAIL ... "drop_rate": "0.1114%(1)"
  - T2 absolute exceeded: B 0.111% > 0.10%
33/C: INCOMPLETE ... "display_p99": "0.678ms", "display_samples": "900", "black_frames": "0", "rgb_checked": "900"
f05_performance: failures=14
```

以上省略号仅为摘要；完整原文在各verification文件。六档共同有T1短时和T7缺少分钟级内存样本的pending；33/C不是正式通过。

## 负例发现的校验缺陷与修复

首次校验因覆盖检查提前抛出异常，没有报告已采到的黑帧，只报INCOMPLETE。修复为先统计有效证据中已观察的黑帧，再独立校验全覆盖。补充的集成测试直接驱动evaluate：一个帧缺见证、另一个帧为黑色，必须同时有FAIL与pending。保留原校验输出，并保存修订后的重放输出，未重跑宿主。

```text
33/C: FAIL ... "black_frames": "1"
  - T8: 1 observed black preview texture frame(s)
  - pending: diagnostic black-frame injection enabled
  - pending: T8: RGB/display coverage incomplete or duplicated
f05_performance: failures=8
```

## 证据与哈希

原始目录 `review/runtime-private/f05-perf-windowdiag1/`、`review/runtime-private/f05-perf-windowblack1/`，均被Git忽略。起止CSV直方图、stats.csv逐事件数据、meta.json、done.json、obs.log保留在各版本/档位子目录。meta披露注入参数。

| 文件（相对仓库根） | SHA-256 |
|---|---|
| review/runtime-private/f05-window-build/f05-measure-probe.dll | 761091c53fcdce06aceec90c0efc1535ae3b9319fd29a74a503029ac01862102 |
| review/runtime-private/f05-perf-windowdiag1/verification.txt（首次） | ed9517ba461302946ec3906b666039c78474c78fcd68cf92e45dcd04d5e9f39b |
| review/runtime-private/f05-perf-windowdiag1/verification-revised.txt | 49373886e84f661bddc4c4c5edb2f77222828ebab89c78a8664f7836ce6e0473 |
| review/runtime-private/f05-perf-windowblack1/verification.txt（首次） | 1bd9c543e27fe1f9049c116ee494f925721f03d988282150ffc0317d57b6e9ac |
| review/runtime-private/f05-perf-windowblack1/verification-revised.txt | adf40903217b6e20652cf419ecf91b30a5f6e47fec806b884f3b1d00f6e6aca5 |
| docs/93-f05-measurement-card-proposal.md（未改） | fcf4645072708755a68969a3fb4c02fa683605cff3aff4043da4e49e1d8ee27b |

## 状态与下一步

T4分段统计和T8逐帧RGB检查实现完成、短时正反例已验证；T8全覆盖仍未在双版本成立，T2也有短段超线。F05保持blocked。下一步应定位display缺回调：保留逐tick序号、记录每次display是否就绪及窗口状态，区分“没有产生新预览帧”与“产生了黑帧”。修改覆盖判据或接受限定需要负责人明确决定，不能把缺帧静默归为通过。

未覆盖：10分钟正式轮次、连续呈现/桌面合成/实体显示、真实相机链路、颜色准确性、长稳、所有客户设备、OBS33 SDK编译、独立review/QA。未推送、未签字，未进入W2。

提交定位：`git log -1 -- docs/105-f05-window-profiler-rgb-evidence.md`。
