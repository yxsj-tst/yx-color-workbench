# F05 卡 v4 下的确认复测（run `final6`，原 v3 记录）

2026-12-01 首轮，2026-12-02 按独立审查改为卡 v4 口径复核：**B、C 的绝对掉帧线恢复为 0.1%**，同轮 A 基线只作诊断。

`final6` 六档在 v4 口径下仍然通过：B、C 实测掉帧均为 0.0000%，低于 0.1%；T3（滤镜 0.014–0.032 ms）、T4（预览渲染 0.213–0.239 ms）、T6（CPU ≤13.27%）、T7（内存 −7.9～+0.1 MB）均达标。

本结论是**作者单轮测试**，不是稳定性证明：final5 的 33 档在同一二进制下测得 1.14%/3.67% 掉帧（v4 判为失败），说明单轮结果受宿主噪声影响。T5（进程内绘制偏移，非呈现延迟）与 T8（黑帧只抽查一次 scene 帧）为弱证据，见 `docs/97`。独立 review 与 QA 仍待执行，F05 未达到 Done 或合并条件。

## 六档结果

| 版本/档位 | fps | 掉帧率 | A 基线 / 相对差值（诊断） | T2 绝对判定 | 滤镜 p99 | 预览 p99 | 延迟 p95/p99 | CPU 平均/p99 | 内存增长 |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 30/A | 60.00 | 0.0000%（0） | 0.0000% / +0.0000pp | 不适用 | — | — | — | 6.42% / 8.74% | 0.0 MB |
| 30/B | 60.00 | 0.0000%（0） | 0.0000% / +0.0000pp | 通过（0% ≤ 0.1%） | 0.032 ms | — | — | 8.22% / 12.49% | +0.1 MB |
| 30/C | 60.00 | 0.0000%（0） | 0.0000% / +0.0000pp | 通过（0% ≤ 0.1%） | 0.019 ms | 0.239 ms | 0.2/0.3 ms | 9.94% / 13.27% | 0.0 MB |
| 33/A | 58.98 | 1.7324%（613） | 1.7324% / +0.0000pp | 不适用 | — | — | — | 7.35% / 12.33% | −7.9 MB |
| 33/B | 60.00 | 0.0000%（0） | 1.7324% / −1.7324pp | 通过（0% ≤ 0.1%） | 0.016 ms | — | — | 7.92% / 9.21% | −6.4 MB |
| 33/C | 60.00 | 0.0000%（0） | 1.7324% / −1.7324pp | 通过（0% ≤ 0.1%） | 0.014 ms | 0.213 ms | 0.2/0.2 ms | 7.49% / 9.83% | −6.9 MB |

每档均覆盖 60 秒预热和 600 秒正式测量，OBS 干净退出；逐帧 CSV、汇总元数据、OBS 日志和稳定性证据保存在忽略目录 `review/runtime-private/f05-perf-final6/`。

## 校验器原始输出

命令：`python tools/verify_f05_performance.py --run final6 --versions 30,33`

```text
30/A: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "cpu_avg": "6.42%", "cpu_p99": "8.74%", "mem_growth": "0.0MB", "baseline": "0.0000%", "relative_delta": "+0.0000pp", "relative_result": "baseline_only", "guardrail": "not_applicable"}
30/B: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.032ms", "cpu_avg": "8.22%", "cpu_p99": "12.49%", "mem_growth": "0.1MB", "baseline": "0.0000%", "relative_delta": "+0.0000pp", "relative_result": "pass", "absolute_result": "pass"}
30/C: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.019ms", "display_p99": "0.239ms", "latency_p95": "0.2ms", "latency_p99": "0.3ms", "cpu_avg": "9.94%", "cpu_p99": "13.27%", "mem_growth": "0.0MB", "baseline": "0.0000%", "relative_delta": "+0.0000pp", "relative_result": "pass", "absolute_result": "pass"}
33/A: ok {"span_s": "600.0", "fps": "58.98", "drop_rate": "1.7324%(613)", "cpu_avg": "7.35%", "cpu_p99": "12.33%", "mem_growth": "-7.9MB", "baseline": "1.7324%", "relative_delta": "+0.0000pp", "relative_result": "baseline_only", "guardrail": "not_applicable"}
33/B: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.016ms", "cpu_avg": "7.92%", "cpu_p99": "9.21%", "mem_growth": "-6.4MB", "baseline": "1.7324%", "relative_delta": "-1.7324pp", "relative_result": "pass", "absolute_result": "pass"}
33/C: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.014ms", "display_p99": "0.213ms", "latency_p95": "0.2ms", "latency_p99": "0.2ms", "cpu_avg": "7.49%", "cpu_p99": "9.83%", "mem_growth": "-6.9MB", "baseline": "1.7324%", "relative_delta": "-1.7324pp", "relative_result": "pass", "absolute_result": "pass"}
f05_performance: failures=0
thresholds=docs/93 v4 approved; T2 absolute 0.1% with same-round A diagnostic; T4 preview render p99
```

## 与 `final4` / `final5` 对比

| 轮次 | 30 A/B/C 掉帧率 | 33 A/B/C 掉帧率 | v3 T2 结果 |
|---|---|---|---|
| `final4` | 1.1067% / 0 / 0 | 0.2283% / 0 / 0 | v4 下 30 档因混二进制判 INCOMPLETE，33 通过 |
| `final5` | 4.1319% / 0 / 0 | 0 / 1.1410% / 3.6724% | 33/B、33/C 相对与护栏均失败 |
| `final6` | 0 / 0 / 0 | 1.7324% / 0 / 0 | B、C 全通过 |

`final6` 再次显示抖动可落在 A 基线，而产品档保持 60 fps。v3 没有把 `final5` 的整体产品档劣化放过：33/B 与 33/C 都超过同轮 A + 0.1pp，也分别超过 1.0% 护栏。

## 仍未覆盖

- 真实相机、HLG 与 Magewell 采集链路（P2）。
- 推流编码和端到端直播延迟。
- 超过 10 分钟的长时间稳定性、多机位和客户机器。
- 独立 review 与独立 QA；本次只有作者实现与作者测试。
