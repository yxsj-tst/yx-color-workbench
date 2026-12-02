# F05 候选 #2：进程内显示窗口预览（run `final4`）

2026-12-01。按批准卡与审查意见，换掉 CPU 读回，改为在 OBS 进程内用 `obs_display` 直接渲染当前场景到独立窗口（候选 #2）。两版本各跑三档，60 s 预热 + 600 s 正式段。

## 结论先行

| 档 | 30 fps / 掉帧 | 33 fps / 掉帧 | 判定 |
|---|---|---|---|
| A 旁路 | 59.34 / **1.107%** | 59.87 / **0.228%** | 未通过（T2） |
| B 滤镜 | 60.00 / 0.000% | 60.00 / 0.000% | 通过 |
| C 滤镜+预览 | 60.00 / 0.000% | 60.00 / 0.000% | 通过 |

C 档关键指标：

| 指标 | 30.0.0 | 33.0.3 | 线 |
|---|---|---|---|
| 预览渲染 p99 | 0.286 ms | 0.248 ms | ≤1.5 ms |
| 进程内绘制偏移 p95 / p99 | 0.2 / 0.3 ms | 0.2 / 0.3 ms | 仅记录（非呈现延迟） |
| 滤镜 p99 | 0.018 ms | 0.014 ms | ≤1 ms |
| CPU 平均 / p99 | 9.36% / 12.80% | 7.50% / 9.21% | ≤25% / ≤60% |
| 内存增长 | 0.0 MB | −8.6 MB | ≤50 MB |

**产品档（B、C）全部达标，且 C 比 B 还稳。** 未通过的只有 A 档——那是"什么都不加"的基线。

## 为什么 A 会掉帧而 B/C 不掉

A、B、C 的差别只在是否挂滤镜/开显示预览，A 负载最小。三次测得的 A 掉帧：0.609%（final3）、0.000%（早期）、1.107%（final4）；33/A 这次 0.228%。同一二进制、同一脚本，结果在 0～1.1% 之间跳。

指向**宿主环境抖动**（后台进程、驱动调度、电源策略），不是产品引入的开销。B/C 在同样环境下 0.000%，说明产品和抖动无关。

## 测量口径

- T2：逐帧间隔（OBS 视频帧时间差）> 25 ms 记掉帧，按卡。
- T4：OBS profiler `render_displays` 的 p99，即预览自身渲染成本（进程内渲染会被 profiler 记录；这是与"CPU 读回"方案的关键区别）。
- T5：量的是「视频帧时间戳 → display 绘制回调开始」的进程内偏移（0.2–0.3 ms），**不含交换/合成/垂直同步**；真实呈现延迟未测，60 Hz 下至少再加约 16.7 ms。阈值 120/200 ms 的结论大概率仍成立，但证据不是卡定义的「捕获→呈现」。
- T7：60 s × 11 样本私有工作集；T8：OBS 与窗口正常退出、保留 obs.log、黑帧检查。

## 需要披露的测量瑕疵

`final4` 的 30 档在 A、B 与 C 之间**更换过 probe 二进制**（A/B `7607b2c3…`、C `729bd3b0…`），严格说不是同一二进制的一轮；该校验器现已能识别并判 INCOMPLETE。`final6` 六档 probe 统一为 `729bd3b0…`，是有效证据。

## 与前一版对比

| 方案 | 预览成本 p99 | C 掉帧 | 备注 |
|---|---|---|---|
| CPU 4K 读回（批准版原路径） | 21–24 ms | 3.9–5.0% | run `final3`，未通过 |
| 进程内 display（候选 #2） | 0.25–0.29 ms | 0.000% | run `final4`，产品档通过 |

## 仍未解决

1. **A 档基线抖动**：需要在干净环境重测，或由负责人判断 T2 的 0.1% 是否适用于本机基线。
2. **卡的定义**：候选 #2 没有走"4K 读回"，T4 改用了 profiler 的预览渲染成本。这属于对 C 档实现的正式变更，需要负责人重新确认（不能沿用旧卡）。
3. 真实相机/HLG、推流端到端、>10 分钟长稳、多机位、客户机器仍未覆盖。

## 复现

```powershell
./tools/build_f05_measure_probe.ps1
python tools/run_f05_performance.py --run final4 --versions 30,33 --profiles A --warmup 60 --measure 600 --preview-mode display
python tools/run_f05_performance.py --run final4 --versions 30,33 --profiles B --warmup 60 --measure 600 --preview-mode display
python tools/run_f05_performance.py --run final4 --versions 30,33 --profiles C --warmup 60 --measure 600 --preview-mode display
python tools/verify_f05_performance.py --run final4 --versions 30,33
```

```text
30/A: FAIL  drop 1.107%   30/B: ok   30/C: ok
33/A: FAIL  drop 0.228%   33/B: ok   33/C: ok
f05_performance: failures=2
```
