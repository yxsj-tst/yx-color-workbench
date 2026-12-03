# W1：回调采样与完整性修复

2026-12-02，作者实现与测试；分支 `codex/f05-clean-machine`，起点 `3081a67fe41e4cbf89eefa3276c8fdcb0d8e4e26`。依据 docs/103 修复测量工具。本轮为 G2 隔离运行验证；F05 仍 blocked，独立 review/QA pending。未执行新的 60+600 秒正式轮次。

## 范围与验收条件

- T2 必须在视频线程逐帧回调取 OBS 纳秒时间；文件消费者延迟不能合并帧事件。
- 有界队列不阻塞渲染；事件序号、生产数、写入数、溢出数必须可检查。缺结束清单、断序、溢出、非法时间均保持证据不完整。
- T3 以相同 frame_ns 关联实际滤镜调用，不再复用最近一次原子值。每个正式段帧都必须有滤镜样本；同帧多次调用取最大 CPU 调用耗时，仍非 GPU 时间。
- T5 记录 display 回调入口的 QPC 与 OBS 时间差，并按正式段裁剪。
- T6 按一秒资源样本端点计算完整覆盖的尾随 10 秒滑动窗口，裁剪边界间隔；缺覆盖保持 pending。
- 保持 docs/93 全部阈值、旧 run 字节与历史 schema-1 重放行为；新增 schema-2 不能借短时运行得到正式通过。

## 实现

`f05_sample_queue.hpp` 是实际探针使用的预分配 SPSC 队列，8192 槽（可用8191），acquire/release 发布记录。唯一生产线程是 OBS 图形线程上的 tick/filter/display 回调；独立消费者批量写盘。事件含 kind、sequence、frame_ns、QPC、耗时与延迟。发生满队列只增加丢失计数，不等待；全局序号缺口与最终计数让证据失败关闭。

tick 的调用顺序依据本地官方 OBS 30 SDK `libobs/obs-video.c`：每轮 graphics loop 先 tick_sources，再 output_frames、render_displays。OBS 33 的运行兼容性由下述诊断验证；跨版本全部内部线程语义没有独立审查证明。

停止时先禁止新事件并移除 tick 回调，再通过图形锁等待在途渲染结束，排空队列、输出 integrity 清单。黑帧抽样线程改为持有并 join，正常卸载配对 timeEndPeriod。runner 新增 `--probe`，允许运行独立目录中的构建而不覆盖历史探针文件；部署只发生于隔离便携宿主。

`f05_sample_metrics.py` 校验清单/顺序/时间，按纳秒差重建帧，按 frame_ns 连接滤镜事件，并计算资源窗口。既有校验器按 schema 选择新口径；旧 schema 保留历史数值，不能将旧 `ok` 理解为采样完整性已证明。

## 实际命令

```powershell
python -B -m unittest discover -s tools -p test_f05_sample_metrics.py
./tools/build_f05_measure_probe.ps1 -Out (Resolve-Path review/runtime-private/f05-callback-build)
python -B tools/run_f05_performance.py --run callbackdiag1 --versions 30,33 --profiles A,B,C --warmup 5 --measure 15 --preview-mode display --probe review/runtime-private/f05-callback-build/f05-measure-probe.dll
python -B tools/verify_f05_performance.py --run callbackdiag1 --versions 30,33
./tools/build_f05_measure_probe.ps1 -Out (Resolve-Path review/runtime-private/f05-callback-build2)
python -B tools/run_f05_performance.py --run callbackdiag2 --versions 33 --profiles B --warmup 5 --measure 15 --preview-mode display --probe review/runtime-private/f05-callback-build2/f05-measure-probe.dll
python -B tools/verify_f05_performance.py --run callbackdiag2 --versions 33
python -B tools/debug/diagnose_f05_offline.py
python -B tools/ci/run_checks.py --suite windows
python -B tools/ci/run_checks.py --suite portable
git diff --cached --check
```

两个构建目录先以 New-Item 创建。本地编译只使用 OBS 30 SDK，未声称双 SDK 编译。原生队列测试在 vcvars64.bat 初始化的 cmd 环境执行：

```text
cl /nologo /EHsc /std:c++17 tools\test_f05_sample_queue.cpp /Fo:review\runtime-private\f05-callback-build\queue.obj /Fe:review\runtime-private\f05-callback-build\queue-test.exe
review\runtime-private\f05-callback-build\queue-test.exe
```

原生测试退出0：覆盖满队列拒收、排空、循环复用以及10万条跨线程有序传输。Python 6项针对性测试通过，含真实时间戳跨周期、漏清单/断序/溢出、帧身份不串用、非有限数、CPU 滑动边界，以及“零观测掉帧但缺清单仍不完整”的校验器集成测试。

## 运行证据与结论

callbackdiag1 为同一构建的双版本六档，每档5秒预热+15秒采样，六档均正常退出且保留日志。清单原文：

```text
30/A integrity,1213,1213,0 clean=True forced=False
30/B integrity,2401,2401,0 clean=True forced=False
30/C integrity,4729,4729,0 clean=True forced=False
33/A integrity,1201,1201,0 clean=True forced=False
33/B integrity,2423,2423,0 clean=True forced=False
33/C integrity,4797,4797,0 clean=True forced=False
f05_performance: failures=17
```

六档 tick 数据短段观测异常数均为0，T3 没有缺帧关联；这仅证明诊断窗口内事件链工作。整轮结论 **INCOMPLETE**：时长不足、内存采样不足，C 档 T4/T8 范围仍未关闭；33/B 的 CPU 窗口覆盖也不足。

33/B 的资源问题来自旧输出精度：wall 保留一位小数而 interval 三位小数，截断误差导致严格覆盖检查拒绝。已把资源字段改为六位小数（没有改变CPU阈值或覆盖容差）；callbackdiag2 用新构建单独验证这一处修复，原数据保留，不与 callbackdiag1 拼成一轮。

```text
33/A: MISSING
33/B: INCOMPLETE {"span_s": "15.0", "fps": "60.07", "drop_rate": "0.0000%(0)", "filter_p99": "0.084ms", "cpu_avg": "5.44%", "cpu_p99": "5.90%", "baseline": "missing", "relative_delta": "unknown", "relative_result": "unknown", "guardrail": "unknown"}
33/C: MISSING
f05_performance: failures=5
```

第二次只用于诊断精度修复，未运行同轮 A/C、时长/内存也不满足正式卡；因此仍应不完整。第一构建的六档证据不能扩大为第二构建的六档证明。

## 哈希与历史保持

- `review/runtime-private/f05-callback-build/f05-measure-probe.dll`：`b2e94f683cc1be4d45ee45baa34ca8ef727b7efeee887cc9c696311d7e9f5221`。
- `review/runtime-private/f05-callback-build2/f05-measure-probe.dll`：`2144da6a522facc670f917f44a26113285ed680277fb9e04ca770078bd14170f`。
- `review/runtime-private/f05-perf-callbackdiag1/verification.txt`：`f805e040cb26c6e14e2a8f5c44f2852c6e4a34605ea8be0d8ba45bcb96df43a0`。
- `review/runtime-private/f05-perf-callbackdiag2/verification.txt`：`a8aa3a6b920c336892f76b6d357459ea0f0f33c48ad09c790622f66b44ad2525`。
- `docs/93` SHA-256 仍为 `fcf4645072708755a68969a3fb4c02fa683605cff3aff4043da4e49e1d8ee27b`。
- final5–final8 的24档 T2 重放逐项断言仍通过；未改旧原始目录和旧失败结论。全部运行证据位于 Git 忽略目录。

## 未关闭与下一步

T4 profiler 仍覆盖整个宿主生命周期，T8 仍只抽启动 scene 帧；新版对 C 档明确给出 pending。不能把二者默默删去，也不能用这次短时0异常宣布 F05/P4 通过。T5 是进程内回调偏移，非呈现延迟；缺少真实调度/GPU因果证明。图形线程回调本身的扰动预算、长期队列压力、OBS 33 SDK 编译、独立 review/QA、真实相机链路仍未验证。

下一步先关闭 T4 正式段统计范围与 T8 连续黑帧证据方案，或由负责人明确接受限制；固定最终构建后才能预注册新的正式单轮。当前不安排重复 final8，也不进入 W2。

提交定位：`git log -1 -- docs/104-f05-callback-sampler-repair.md`。

## 2026-12-03 交付复核

最终版本 `python -B tools/ci/run_checks.py --suite windows` 输出 `Ran 146 tests`、`OK`、`ci_suite=windows: passed; OBS_runtime_device_delivery=not_run`。历史离线重放 `historical_replay: 24/24 matched`；两次短时校验输出、最终DLL及 docs/93 的哈希与上表一致。进程核对无 obs64/f04-preview-window 残留。上述 CI 不替代前述真实宿主诊断，也不构成正式卡通过。
