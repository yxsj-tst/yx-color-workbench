# W1：display 缺回调诊断（2026-12-03）

本轮仍在 `codex/f05-clean-machine`，以 `2e0d0ad` 为起点。目标是解释 `windowdiag1` 的 OBS 30/C 在 900 个视频 tick 中只有 896 次 display 回调，不改 `docs/93` 的阈值，也不把缺失帧算为非黑。

## 运行前固定的诊断方案

1. 只在隔离便携 OBS 30.0.0 和 33.0.3 的 C 档执行短时诊断：5 秒预热、30 秒采样、`display` 模式；单一新探针构建，run tag `displaygap1`。不将这两档与旧 A/B 档拼成正式轮次。
2. 视频 tick 的同一事件记录窗口创建、HWND 有效、窗口可见、最小化四个状态位。所有事件继续走有界队列；逐 tick 与 display 回调按 OBS 视频时间戳一一对应，并记录缺回调前后是否有回调、视频间隔。
3. 预期的可区分情形：缺回调时窗口尚未创建、已销毁或最小化，可直接解释该层缺口；若状态正常，现有回调层仍无法区分交换链 `gs_is_present_ready` 为 false、宿主绕过 `render_display`、回调自身未记录等，必须如实标记为未定位。OBS 30 源码表明 `render_display_begin` 的 `gs_is_present_ready()` 失败会跳过 draw callback，但运行时没有直接事件证据。
4. 对同一新构建运行只读 verifier；只要仍有覆盖缺口就保持 INCOMPLETE，不启动正式 60+600 秒测量。诊断模式本身有额外 Win32 状态查询，校验器固定标记 diagnostic pending。

旧数据的快速反馈命令：

```powershell
python -B tools/debug/diagnose_f05_display_gaps.py --run windowdiag1 --versions 30,33
```

原始输出要点：30/C `tick_count=900, matched_draws=896`，缺失发生在正式段第 3.092505、6.592503、10.659171、12.859170 秒；33/C `900/900`。旧 run 没有状态字段，`tick_state=null`。

## 诊断结果

实际命令（仓库根目录）：

```powershell
New-Item -ItemType Directory -Force 'review/runtime-private/f05-displaygap-build'
./tools/build_f05_measure_probe.ps1 -Out (Resolve-Path 'review/runtime-private/f05-displaygap-build')
python -B tools/run_f05_performance.py --run displaygap1 --versions 30,33 --profiles C --warmup 5 --measure 30 --preview-mode display --diagnose-display-state --probe review/runtime-private/f05-displaygap-build/f05-measure-probe.dll
python -B tools/debug/diagnose_f05_display_gaps.py --run displaygap1 --versions 30,33
python -B tools/verify_f05_performance.py --run displaygap1 --versions 30,33
```

| 宿主 | 视频 tick | 匹配的 display 回调 / RGB | 状态位 | profiler 样本 / p99 | 退出 |
|---|---:|---:|---|---|---|
| OBS 30/C | 1800 | 1800/1800 | 1800 次均为 7（已创建、有效、可见、未最小化） | 1800 / 0.602 ms | 正常，无强杀 |
| OBS 33/C | 1800 | 1800/1800 | 1800 次均为 7 | 1801 / 0.487 ms | 正常，无强杀 |

两档队列清单分别为 `integrity,10499,10499,0` 和 `integrity,10574,10574,0`；`obs_exit=0`、`obs_clean=true`，各保留 `obs.log`。原始输出关键行：

```text
30/C: 36s -> .../review/runtime-private/f05-perf-displaygap1/30/C
33/C: 36s -> .../review/runtime-private/f05-perf-displaygap1/33/C
30/C: INCOMPLETE ... "display_p99": "0.602ms", "display_samples": "1800", "black_frames": "0", "rgb_checked": "1800"
33/C: INCOMPLETE ... "display_p99": "0.487ms", "display_samples": "1801", "black_frames": "0", "rgb_checked": "1800"
f05_performance: failures=12
```

校验器的 `INCOMPLETE` 属预期：诊断模式有额外窗口状态查询、时长不足、没有分钟级内存样本和同轮 A 基线。T2 两档观测均为 0，但不能外推为 600 秒结果。

旧 `windowdiag1` 的 4 次缺口未在新 30 秒窗口复现；旧记录没有窗口状态。窗口创建和可见性在这次运行正常，**不等于**已证明旧缺口来自或不来自窗口状态。源码路径 `obs-video.c:90–104` 逐轮访问 display；`obs-display.c:240–278` 在 display 不存在、被禁用或 `gs_is_present_ready()` 返回 false 时可能跳过 draw 回调。现有公开回调无法在其内部观察就绪返回值。无逐次事件证据，不能把可能机制写成根因。

这次短时覆盖完整，仍不满足“定位旧缺回调原因”的目标，也没有同一构建的正式 60+600 秒六档证据。下一步是设计隔离宿主内对 `render_display_begin` 就绪分支的直接观察办法（或承认该不可观测限制并由负责人决定是否接受限定），在此之前不进行新的正式六档测量，也不修改 T8 全覆盖规则。F05 和 F06 均保持 blocked，P4 未签收。

## 证据绑定

原始 run `review/runtime-private/f05-perf-displaygap1/` 与分析输出均在 Git 忽略目录：

| 文件 | SHA-256 |
|---|---|
| `review/runtime-private/f05-displaygap-build/f05-measure-probe.dll` | `71434a9fe09c6057d9ad4dafeb0ef8bd4b22570c5e3fcbf3298a8e6f85202567` |
| `review/runtime-private/f05-displaygap1-analysis.json` | `d47e423136f8a73ddf8253a890c214b05d7cb06f8b926355a614bdefa2244748` |
| `review/runtime-private/f05-displaygap1-verification.txt` | `fd51703f88c512dcf0424b48899ea73e8ef8bc44e8e258b45592a9aa9f438034` |
| `review/runtime-private/f05-perf-displaygap1/30/C/stats.csv` | `d4d5ecb289e7340e4391c74b65583d10578d82ff5e4c5036fbbb523ce21b32ea` |
| `review/runtime-private/f05-perf-displaygap1/33/C/stats.csv` | `844d64f048e2e891b4bdebcfb1b4f7d2495045b63b963fec65ec5a146cc210ce` |

未覆盖：旧 4 次缺口对应的内部就绪状态、正式时长/资源增长、A/B 档、真实相机/采集、独立 review/QA。提交定位：`git log -1 -- docs/106-f05-display-gap-diagnosis.md`。
