# F05 当前机器复测（run `final8`）：T2 仍失败

2026-12-02。负责人确认当前环境已清理后，按 W1a 在当前机器只执行一轮 `final8`，覆盖 OBS 30.0.0 / 33.0.3 的 A、B、C 六档，每档 60 秒预热加 600 秒正式段。没有重跑失败档，也没有修改 `docs/93` v4 的任何阈值。

## 结论

`final8` **未通过**：OBS 33 的 B 档逐帧间隔掉帧率为 **0.1307%（47 帧）**，超过 T2 的 **0.10%** 绝对线；校验器退出码为 1，`failures=1`。因此 F05 保持 `blocked`，不能改为 `review`，本轮也不支持宣布 P4 通过。

实现侧其余指标仍在卡内：30/B、30/C、33/C 的 T2 均为 0；滤镜 p99 为 0.019–0.088 ms；C 档预览渲染 p99 为 0.609–0.693 ms，低于 1.5 ms；CPU p99 为 9.21–11.24%；产品档内存变化为 −9.9～+3.7 MB。`final8` 只证明这一次运行的结果，不把 33/B 的失败改写为环境通过。

## 环境与边界

- Windows 11 专业工作站版 10.0.26300（build 26300），本次开机时间 2026-12-02 11:27:47（America/New_York）。
- CPU：13th Gen Intel Core i7-13700KF，16 核 / 24 逻辑处理器。
- GPU：NVIDIA GeForce RTX 5060 Ti，驱动 32.0.16.1656；系统另有 GameViewer Virtual Display Adapter 15.6.5.199。
- 宿主：隔离便携 OBS 30.0.0 / 33.0.3；没有启动或附加客户 OBS。
- 开测前没有 `obs64.exe` 或 `f04-preview-window.exe` 残留。每档运行时只存在一个 `obs64.exe`，六档均 `obs_exit=0`、`obs_clean=true`、`probe_stopped=true`、`forced_close=false`，并各自保留 `obs.log`。
- 前检仍能看到 Codex/Edge WebView、DeepSeek Harness 等后台进程。因此本文只称“负责人指定的当前已清理环境”，不把它扩大为无后台负载的全新干净机器。
- 仍是合成 4K60 色源；真实 Sony HDMI → Magewell → OBS、HLG/S-Log、推流端到端、超过 10 分钟长稳、多机位和客户机器均未覆盖。

## 实际命令

```powershell
git switch -c codex/f05-clean-machine
./tools/build_f05_measure_probe.ps1
python tools/run_f05_performance.py --run final8 --versions 30,33 --profiles A,B,C --warmup 60 --measure 600 --preview-mode display
python tools/verify_f05_performance.py --run final8 --versions 30,33
```

构建后的探针 SHA-256 为 `37d89c27888e9130a2198e46002a713c83434f20252acb5dc6022b3eec58f359`，不同于 `final6` 的 `729bd3b0…`。六档 `meta.json` 均绑定本轮新探针；本文不沿用旧二进制结论。

## 校验器原始输出

```text
30/A: ok {"span_s": "600.0", "fps": "57.65", "drop_rate": "4.0103%(1387)", "cpu_avg": "4.50%", "cpu_p99": "9.37%", "mem_growth": "8.8MB", "baseline": "4.0103%", "relative_delta": "+0.0000pp", "relative_result": "baseline_only", "guardrail": "not_applicable"}
30/B: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.088ms", "cpu_avg": "8.03%", "cpu_p99": "10.15%", "mem_growth": "0.1MB", "baseline": "4.0103%", "relative_delta": "-4.0103pp", "relative_result": "pass", "absolute_result": "pass"}
30/C: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.019ms", "display_p99": "0.693ms", "latency_p95": "0.6ms", "latency_p99": "1.1ms", "cpu_avg": "8.08%", "cpu_p99": "11.24%", "mem_growth": "0.3MB", "baseline": "4.0103%", "relative_delta": "-4.0103pp", "relative_result": "pass", "absolute_result": "pass"}
33/A: ok {"span_s": "600.0", "fps": "59.68", "drop_rate": "0.5166%(185)", "cpu_avg": "6.03%", "cpu_p99": "7.81%", "mem_growth": "-17.2MB", "baseline": "0.5166%", "relative_delta": "+0.0000pp", "relative_result": "baseline_only", "guardrail": "not_applicable"}
33/B: FAIL {"span_s": "600.0", "fps": "59.92", "drop_rate": "0.1307%(47)", "filter_p99": "0.057ms", "cpu_avg": "7.04%", "cpu_p99": "9.21%", "mem_growth": "3.7MB", "baseline": "0.5166%", "relative_delta": "-0.3859pp", "relative_result": "pass", "absolute_result": "fail"}
  - T2 absolute exceeded: B 0.131% > 0.10%
33/C: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.021ms", "display_p99": "0.609ms", "latency_p95": "0.3ms", "latency_p99": "0.6ms", "cpu_avg": "7.43%", "cpu_p99": "9.52%", "mem_growth": "-9.9MB", "baseline": "0.5166%", "relative_delta": "-0.5166pp", "relative_result": "pass", "absolute_result": "pass"}
f05_performance: failures=1
thresholds=docs/93 v4 approved; T2 absolute 0.1% with same-round A diagnostic; T4 preview render p99
```

## 与 `final6` 对比

| 轮次 | 30 A/B/C 掉帧率 | 33 A/B/C 掉帧率 | T2 结论 |
|---|---|---|---|
| `final6` | 0 / 0 / 0 | 1.7324% / 0 / 0 | B/C 六档通过；作者单轮 |
| `final8` | 4.0103% / 0 / 0 | 0.5166% / 0.1307% / 0 | 33/B 超过 0.1%，全轮失败 |

`final8` 的失败档再次与 `final5`、`final7` 不同；A 档仍有明显抖动，而更重的 C 档双版本均为 0。这个形态继续支持“环境读数迁移”的解释，但按卡 v4 的绝对线，解释不能代替 T2 通过证据。

## 证据路径与哈希

- 原始目录：`review/runtime-private/f05-perf-final8/`（Git 忽略，不提交）。
- 校验原文：`review/runtime-private/f05-perf-final8/verification.txt`，SHA-256 `8a5c5513592ee62c4f99ecb8496911fd821582a2c4a7d679accf8261cbdfb597`。
- 目录快照：39 个文件，14,403,617 字节。把每个文件写成 `relative/path|lowercase-file-sha256`，按相对路径排序、UTF-8 编码、LF 结尾后再做 SHA-256，聚合值为 `21d8ead71207f9fb34100d52ff2885ec75eacd796daaaf71b9568d34f4326c2d`。
- 源码：`tools/f05_measure_probe.cpp` SHA-256 `518d956aa738c16b0f94080e556a74da0316d3a6fba465443dd1b467d1d56e1d`。
- 运行器：`tools/run_f05_performance.py` SHA-256 `331c34c666a4e8875b08575d88ade9d39db6f76bfedac47dfece3d9690fe08bf`。
- 校验器：`tools/verify_f05_performance.py` SHA-256 `3496a44457790ad62434272e18065355aceabc7475cc745c9d23c8a09cb28830`。
- 卡 v4：`docs/93-f05-measurement-card-proposal.md` SHA-256 `fcf4645072708755a68969a3fb4c02fa683605cff3aff4043da4e49e1d8ee27b`。
- OBS 30.0.0 `obs64.exe`：SHA-256 `c061f9ec41422e763017a58fc7080883049411dca19690909315ba3f4899ab8f`。
- OBS 33.0.3 `obs64.exe`：SHA-256 `800924d5a9300ff6f0de227cd870bbac86790af5e93899d6740928e2013a359b`。

## 状态

- F05：`blocked`，T2 未通过。
- W1a：已按负责人指定环境执行一次并如实留档，**结论为失败**。
- W2/F06：未开始；签收栏保持空白。
