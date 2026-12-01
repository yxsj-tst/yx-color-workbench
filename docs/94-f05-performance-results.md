# F05 性能结果：4K60 三档双版本

2026-11-30。按已批准的测量卡（`docs/93`）在隔离宿主上跑 OBS 30.0.0 与 33.0.3，三档全部通过阈值。证据 run `final1`，校验器 fail-closed，`failures=0`。

## 结论先行

| 档 | 版本 | fps | 掉帧 | 关键耗时 | CPU 平均 | 内存增长 |
|---|---|---|---|---|---|---|
| A 旁路 | 30 | 60.0 | 0.000% | — | 9.98% | 0.0 MB |
| A 旁路 | 33 | 60.0 | 0.000% | — | 6.09% | −8.3 MB |
| B 滤镜 | 30 | 60.0 | 0.000% | 滤镜 p99 0.025 ms | 8.85% | 0.6 MB |
| B 滤镜 | 33 | 60.0 | 0.000% | 滤镜 p99 0.096 ms | 1.90% | −7.8 MB |
| C 滤镜+预览 | 30 | 60.0 | 0.000% | 预览 p99 0.184 ms、延迟 63 ms | 13.36% | 1.5 MB |
| C 滤镜+预览 | 33 | 60.0 | 0.000% | 预览 p99 0.229 ms、延迟 63 ms | 13.32% | −3.4 MB |

对照线：掉帧 ≤0.1%、滤镜 p99 ≤1 ms、预览附加 ≤1.5 ms、延迟 p95 ≤120 / p99 ≤200 ms、CPU ≤25%（p99 ≤60%）、内存增长 ≤50 MB。

## 关键改进：预览不再做 4K 每帧读回

第一版 C 档（run `p5`）是每帧从 GPU staging surface 读回 4K 再降采样，实测：

| 指标 | 旧（每帧 4K 读回） | 新（raw video 回调） |
|---|---|---|
| fps | 52.47 | 60.0 |
| 掉帧 | 13.98% | 0.000% |
| 预览附加 p99 | 49.1 ms | 0.184 ms |
| CPU 平均 | 26.77% | 13.36% |
| 延迟 p95 / p99 | 32 / 47 ms | 63 / 63 ms |

实现方式：`obs_add_raw_video_callback2`，`fps_divisor=4`（60→15 fps），转换目标 640×360，直接使用 OBS 已转换的帧数据：

- 主渲染线程不再等待 GPU→CPU 读回，滤镜链与输出不受预览影响；
- 预览降到 15 fps，延迟固定约 63 ms，仍远低于卡里 200 ms 的 p99 线；
- 读回成本从 49 ms/帧 降到 0.18 ms/帧。

**这是取舍，不是免费优化**：预览帧率从 60 降到 15，延迟从 32 ms 升到 63 ms。是否可接受属于产品判断，本轮只按已批准的卡判定通过。

## 证据与复现

```powershell
./tools/build_f05_measure_probe.ps1
python tools/run_f05_performance.py --run final1 --versions 30,33 --profiles A --warmup 60 --measure 600
python tools/run_f05_performance.py --run final1 --versions 30,33 --profiles B --warmup 60 --measure 600
python tools/run_f05_performance.py --run final1 --versions 30,33 --profiles C --warmup 60 --measure 600
python tools/verify_f05_performance.py --run final1 --versions 30,33
```

```text
30/A: ok ... 33/A: ok ...
30/B: ok ... 33/B: ok ...
30/C: ok ... 33/C: ok ...
f05_performance: failures=0
thresholds=docs/93 approved 2026-11-30; evidence_gates=fail-closed
```

每档 60 s 预热 + 600 s 正式段，各 11 个内存样本（60 s 间隔、覆盖 600 s），OBS 干净退出，预览档含黑帧检查与窗口正常退出。

## 未覆盖

- 真实相机 / HLG / 采集卡链路（P2），本轮为 4K 合成 color source。
- 推流输出画面与编码开销；延迟是"捕获→窗口呈现"，不是端到端到平台。
- 长时间（>10 分钟）热降频与内存趋势；多机位、多窗口。
- 客户机器配置；本轮为本机 RTX 5060 Ti + 当前 CPU。
- 15 fps 预览是否为产品可接受的现场体验——需要负责人判断。
- 独立 review / QA 未执行。

## 开发期失败留档（不覆盖）

`f05-perf-p1-invalid-sampling`（计时器精度造成假掉帧）、`p2`/`p3`（并发运行异常终止）、`p5`（第一版 4K 读回，C 档未通过）、`f05finalp6`（内存采样只覆盖 540 s，校验器判 INCOMPLETE）。只有 `final1` 是最终证据。
