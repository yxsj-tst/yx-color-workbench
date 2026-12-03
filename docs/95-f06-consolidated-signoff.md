# F06 统一签收材料（P4 有限清单）

> **2026-12-03 签收后状态（以 §7 为准）**：P4 / F01–F05 已由 Dane **有条件签收**（W1b；正式 T2 未验证通过；≠ P2 关闭 ≠ 客户安装）。下文第 3 行原「不构成 P4 通过 / 签收栏留空」、§2/§3/§5「待 F06 签收」等措辞为**签收前历史**，保留不删。§7 当日写「不批准 P5–P7 产品编码」是该签收的当日范围；同日后续已由 [docs/119](119-p7-implementation-approval-pack.md) §7 批准 P7 切片实现。18 项正式命令用例状态在签收后仍记为 `planned`（有条件 Gate ≠ 18/18 正式用例关闭）。

2026-12-01。把 F01–F05 的证据、18 项命令用例和固定版本归并成一份可审定材料。**（历史措辞）本文件不构成 P4 通过**：18 项正式状态仍是 `planned`，签收栏留空，等负责人审定。 → 见上方签收后状态框与 §7。

## 1. 被固定的原型版本

| 项 | 值 |
|---|---|
| 分支 | 实现基线 `codex/f05-performance`；W1a `final8` 材料在 `codex/f05-clean-machine`（从 `b9f9a31` 切出） |
| 签收包提交 | 见文末「Git 记录」一节（本文件所在提交） |
| 代码提交 | `f47267e`（F05 卡 v3 + 校验器 v3）；卡 v4 与校验器 v4 在签收包提交内。`final6` 原始数据不入库，只能按 meta 里的二进制哈希绑定 |
| 历史来源 | F01–F03 证据产生于 `Documents` 检出（工具与 `9c1ff21` 同源）；F04 证据 `0ab67e6`；F05 证据 `f47267e`；F03 校验器放宽在 `6d67647` |
| 宿主 | OBS 30.0.0（`review/runtime-private`）、OBS 33.0.3（`review/runtime-private/obs-33.0.3`） |
| 机器 | 本机 RTX 5060 Ti / D3D11，Windows，非客户机 |

证据绑定的二进制：

| 二进制 | SHA-256 | 用于 |
|---|---|---|
| `review/runtime-private/f03-runtime-gpu.dll` | `4e4a41eb5058d7885a95036c5c3f38135abec716b09e72e5fb57ffbb38b60de1` | F01–F03 |
| `review/runtime-private/f04-native-preview.dll` | `1eebee0bb49a0a3b73282ef0d50802017a03b38088ff5c76345ab1e2408fe399` | F04 |
| `review/runtime-private/f04-preview-window.exe` | `63ce9076f327f0344c31c8b03113de5d4b3ee1ea14a0efa4d537e55c0ccc07fb` | F04 窗口侧（run `w7`） |
| `review/runtime-private/f04-preview-window.exe` | `7ba8a1cc2721d544f4a89523ac926167e076511043b0e79c75090827f5d569b8` | F04 真实帧（run `n7`） |
| `review/runtime-private/f04-preview-window.exe` | `a8294653a7cea161e5e18eceba6ec768dcee41708108feed93e2272beb34ab5c` | F05（run `final1`、`final2`） |
| `review/runtime-private/f05-measure-probe.dll` | `729bd3b07d68424853a0df2f604f7a56bbb966d7cf5ba4fd3bb205a14731167e` | F05（`final6`，display 预览） |
| `review/runtime-private/f05-measure-probe.dll` | `37d89c27888e9130a2198e46002a713c83434f20252acb5dc6022b3eec58f359` | F05（`final8`，当前源码重建，display 预览；与 `final6` 分开绑定） |
| `review/runtime-private/f05-displaygap-build/f05-measure-probe.dll` | `71434a9fe09c6057d9ad4dafeb0ef8bd4b22570c5e3fcbf3298a8e6f85202567` | W1 诊断 `displaygap1`（OBS 30/33 C；记录窗口状态；非正式性能构建） |

窗口 EXE 实际有**三个**构建：`w7` 用 `63ce9076…`、`n7` 用 `7ba8a1cc…`（加了 `latency_ms`）、F05 用 `a8294653…`。当前磁盘只剩 F05 那个，n7/w7 的构建已不在位，且 `n7` 无法由固定提交重建——审定前必须按 run 分别对待，不能当成同一二进制。

## 2. 证据矩阵

| 包 | 结论文档 | 证据 run | 复核命令 | 当前结论 |
|---|---|---|---|---|
| F01 | `docs/83`–`85` | `review/f01-evidence-consolidation-2026-11-30.csv`、`review/f01-consolidation-static-check-2026-11-30.txt` | 静态审查文件（本轮未重跑，仅核对存在） | 范围内证据齐备，待签 |
| F02 | `docs/86`–`87` | `review/f02-01-verification-2026-11-30.txt`、`review/f02-02-verification-2026-11-30.txt` | 静态审查文件（本轮未重跑，仅核对存在） | 范围内证据齐备，待签 |
| F03 | `docs/88`–`89` | `f03-runtime-cases-30-r3` / `-33-r3`、`f03-runtime-regression-30/33-f3` | `verify_f03_runtime_evidence.py --run r3`、`verify_f03_response_regression.py --run f3` | 双版本通过（本轮复核重跑） |
| F04 | `docs/90`–`92` | `f04-preview-w7`、`f04-native-n7` | `verify_f04_preview_evidence.py --run w7`、`verify_f04_native_preview.py --run n7 --versions 30,33` | 双版本 5/5，待签 |
| F05 | `docs/93`（v4）–`107` | `f05-perf-final6`、`f05-perf-final8`、`windowdiag1`、`displaygap1` | `verify_f05_performance.py --run final8 --versions 30,33`；短诊断命令见 `docs/105`–`106` | 负责人已选择 W1b 限定接受；正式 T2 不通过/未验证，`final8` 33/B 超 0.1%，新短诊断仍有未覆盖项；F05 限定结论待 F06 签收（见 §5） |

## 3. 18 项命令用例

`review/p4-finite-command-audit-after-f03-2026-11-30.csv`：18 项全部 `ready_for_consolidated_review`，`execution_gap=0`，正式状态 **18/18 `planned`**。按包分布：F01 10 项（CR01/02/05/06/07/08/09/10/11/17），F02 6 项（CR03/04/13/14/15/18），F03 2 项（CR12/16）。

「可复核」只表示证据够看，不等于通过；正式状态由负责人签收后才会变更。

## 4. 本轮复核输出（2026-12-02 重跑，原文）

证据不入库（`review/runtime-private/` 被 .gitignore 排除），以下为实际命令输出，原始文件另存 `review/f06-raw-outputs-2026-12-02.txt`。

```text
### F03 runtime
f03_evidence: obs=30, normal_exits=4/4, queued_target_change_rejected=True, input_ABA_rejected=True, real_provenance_read_failure_null=True, known_result_preserved=True, recovery_and_reconnect_regrant=0, actual_updates=2, pixel_captures=25/25, cpu_rgb_error=1, alpha_error=0
f03_evidence: obs=33, normal_exits=4/4, queued_target_change_rejected=True, input_ABA_rejected=True, real_provenance_read_failure_null=True, known_result_preserved=True, recovery_and_reconnect_regrant=0, actual_updates=2, pixel_captures=25/25, cpu_rgb_error=1, alpha_error=0
scope=single_UI_owner_controlled_SDR_input_identity_epoch_and_real_binding_provenance_read_failure; camera_hotplug_general_external_writers_preview_performance_and_P4_signoff=unverified
### F03 regression
history_evidence: obs=30, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=70/70, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, privacy_queries_without_state=13/13, valid_after_rejection=13/13, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error=1, alpha_error=0
history_evidence: obs=33, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=70/70, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, privacy_queries_without_state=13/13, valid_after_rejection=13/13, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error=1, alpha_error=0
scope=history_and_strict_response_regression_on_F03_v3; runtime_fault_evidence=separate_f03_runtime_cases; general_migration_and_P4_signoff=unverified
### F04 window
normal: ok presented=6 rejects={}
no_frame: ok presented=0 rejects={}
stale: ok presented=1 rejects={'stale': 2}
reconnect: ok presented=5 rejects={'capture_mismatch': 1, 'generation_mismatch': 1, 'invalidated': 1}
close: ok presented=2 rejects={}
f04_preview_evidence: cases=5, failures=0
scope=window_gate_and_lifecycle_only; real_obs_frame_path_and_window_visual_similarity=unverified
### F04 native
30/normal: ok
30/no_frame: ok
30/stale: ok
30/reconnect: ok
30/close: ok
33/normal: ok
33/no_frame: ok
33/stale: ok
33/reconnect: ok
33/close: ok
f04_native_evidence: failures=0
scope=real_obs_scene_render_to_window; performance_and_visual_colour_accuracy=unverified
### F05 final6 v4
30/A: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "cpu_avg": "6.42%", "cpu_p99": "8.74%", "mem_growth": "0.0MB", "baseline": "0.0000%", "relative_delta": "+0.0000pp", "relative_result": "baseline_only", "guardrail": "not_applicable"}
30/B: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.032ms", "cpu_avg": "8.22%", "cpu_p99": "12.49%", "mem_growth": "0.1MB", "baseline": "0.0000%", "relative_delta": "+0.0000pp", "relative_result": "pass", "absolute_result": "pass"}
30/C: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.019ms", "display_p99": "0.239ms", "latency_p95": "0.2ms", "latency_p99": "0.3ms", "cpu_avg": "9.94%", "cpu_p99": "13.27%", "mem_growth": "0.0MB", "baseline": "0.0000%", "relative_delta": "+0.0000pp", "relative_result": "pass", "absolute_result": "pass"}
33/A: ok {"span_s": "600.0", "fps": "58.98", "drop_rate": "1.7324%(613)", "cpu_avg": "7.35%", "cpu_p99": "12.33%", "mem_growth": "-7.9MB", "baseline": "1.7324%", "relative_delta": "+0.0000pp", "relative_result": "baseline_only", "guardrail": "not_applicable"}
33/B: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.016ms", "cpu_avg": "7.92%", "cpu_p99": "9.21%", "mem_growth": "-6.4MB", "baseline": "1.7324%", "relative_delta": "-1.7324pp", "relative_result": "pass", "absolute_result": "pass"}
33/C: ok {"span_s": "600.0", "fps": "60.00", "drop_rate": "0.0000%(0)", "filter_p99": "0.014ms", "display_p99": "0.213ms", "latency_p95": "0.2ms", "latency_p99": "0.2ms", "cpu_avg": "7.49%", "cpu_p99": "9.83%", "mem_growth": "-6.9MB", "baseline": "1.7324%", "relative_delta": "-1.7324pp", "relative_result": "pass", "absolute_result": "pass"}
f05_performance: failures=0
thresholds=docs/93 v4 approved; T2 absolute 0.1% with same-round A diagnostic; T4 preview render p99
### preview model
...............
----------------------------------------------------------------------
Ran 15 tests in 0.000s

OK
```

F01/F02：`not_run`，只核对静态检查文件存在。

## 5. 审定前必须知道的事

> **2026-12-03 W1b 负责人决定（待 F06 签收，不代表签收已完成）**：负责人明确选择接受 F05 限定：「实现达标（预览 0.21–0.45 ms、CPU ≤16%、内存 ±8 MB），T2 在本机不可验证」。此限定引用历史实现指标，不宣称正式 T2 通过，也不覆盖新证据中的超线或缺帧。`final8` 的 33/B 正式 600 秒掉帧率为 0.1307%（47 帧），超过 `docs/93` 的 0.1% 线；`windowdiag1` 33/B 的 15 秒短段亦观测到 1/898（0.1114%），30/C 的 display/RGB 覆盖为 896/900。其后 `displaygap1` 30/C、33/C 各 30 秒均为 1800/1800 回调，但不能解释旧四帧缺口。原因没有被证明为环境问题，正式 T2 结论仍是**未验证/未通过**。负责人接受的是把这一限制带入 P4 审查，不是把失败改写成通过。详见 [docs/101](101-f05-current-machine-final8-t2-failure.md)、[docs/105](105-f05-window-profiler-rgb-evidence.md)、[docs/106](106-f05-display-gap-diagnosis.md)、[docs/107](107-f05-display-internal-observation-feasibility.md)。

> 2026-12-03 T4/T8追加：[docs/105](105-f05-window-profiler-rgb-evidence.md) 提供新的schema3测量证据；T4短段p99为0.688/0.678ms，33/C有900/900帧非黑纹理见证，30/C只有896/900，仍不完整。33/B短段T2为0.1114%；注入黑帧负例已被检出。新构建不继承旧C档性能结论，正式测量/独立review/QA仍待，签收栏不变。

> 2026-12-03 W1 修复追加：[docs/104](104-f05-callback-sampler-repair.md) 已将 T2 改为视频 tick 回调采集并增加队列完整性验证，同时修正 T3 帧关联、T5 采样时点/裁剪与 T6 窗口。双版本短时诊断已执行，最终资源精度修订仅有 33/B 短时证据；正式60+600秒测量、T4/T8范围及独立review/QA仍未完成。F05保持blocked，不代签。

> 2026-12-02 W1 离线诊断追加：[docs/103](103-f05-offline-measurement-audit.md) 确认 final5–final8 的 24 档算术复算一致，同时发现 T2 轮询缺少逐帧完整性证明。final8 的 T2 失败保留，但尚不能认定其原因是环境或产品；T3 帧关联、T5 时点/裁剪、T6 窗口也存在测量限制。下列历史“实现达标”仅能理解为工具记录值在阈值内。F05 仍 blocked，签收栏保持空白。

1. **两份检出的历史问题**：F01–F03 的原始证据是在 `D:\Users\Administrator\Documents\yx-color-workbench` 检出里跑出来的，F04/F05 在 `D:\Users\Administrator\Desktop\调色台\yx-color-workbench`。两者的 F03 工具源文件逐字节相同，二进制哈希一致。为本轮复核，F03 两个校验脚本把「部署路径必须相同」放宽为「名称相同 + 两边哈希都等于清单」，哈希校验没有放宽；这是证据工具在证据产生之后的修改，必须在此披露。
2. **预览是权衡结果**：C 档最终实现为 OBS 进程内 `obs_display` 渲染到独立窗口（候选 #2）。历史轮次预览渲染 p99 为 0.21–0.45 ms，`final8` 为 0.609–0.693 ms，仍低于 1.5 ms。代价是同一场景被渲染两次；真实呈现延迟未测（T5 量的是绘制偏移，不含交换/合成）。
3. **P2 没有关闭**：所有调色结论都建立在 4K 合成色源上；真实相机 HLG/Log/采集卡链路仍无证据。P4 签收不等于色彩链路可信。
5. **F05 的正式补测未通过，负责人已选择限定接受**：`final8` 33/B 为 0.1307%（47 帧），超过 v4 的 0.1% 绝对线；30/B、30/C、33/C 为 0。开测前仍可见 Codex/Edge WebView、DeepSeek Harness 等后台进程，不是无后台负载的新机证据。负责人于 2026-12-03 选择 W1b，接受将「实现达标、T2 在本机不可验证」作为限定结论提交审查。此选择保留 `final8` 失败事实；后续 schema3 短测还发现 33/B 单帧超线及 30/C 缺失 display/RGB 帧，30 秒 `displaygap1` 未能定位旧缺口原因。T2 根因及正式达标仍未验证，不得写成通过；签收栏仍由负责人填写。
6. **T8 黑帧只抽查一次**：进程启动约 2 秒后抓一帧 scene 图像做非零检查，不覆盖整段 10 分钟。
7. **A 档异常不阻断 B/C**：v4 下只要 B/C 各自 ≤0.1% 即通过，即使 A 抖到 4%（`final5` 30 档就是这样）。A 是环境参照、不是产品档，但环境问题因此只被记录、不被拦截。
4. **F05 的卡被改过三次（v2、v3、v4）**：v2 把 C 档从 4K 读回换成进程内 display；v3 把 T2 改为「相对基线 + 1.0% 护栏」；v4 在独立审查后**撤回 v3 的放宽**，B/C 回到 0.1% 绝对线，相对基线降为诊断。签收即表示接受这三次变更，不能事后按旧卡回溯。

## 6. 未覆盖清单

- 真实相机、HLG/S-Log、Magewell 采集卡链路（P2）
- 推流输出与平台端到端延迟；本轮延迟只到窗口呈现
- 超过 10 分钟的热降频、长时间内存趋势
- 多机位、多窗口、断电/磁盘满等物理故障
- 客户机器配置、安装/升级/回滚
- 独立 review 与 QA（作者自审见 `docs/engineering/tasks/F04-self-review.md`）

## 7. 签收栏（负责人已填写）

> 绑定版本以文末「Git 记录」为准；旧版材料在 `13a7237`（F05 仍标「已撤回」），不要按那个提交号复核。  
> **2026-12-03 负责人认可本表。** F05/P4 为有条件签收：接受 §5 W1b 限定，保留 `final8` 等失败事实，不宣称正式 T2 通过；不覆盖 P2 真机链路，不批准 P5–P7 产品编码。

| 项 | 结论（通过/不通过/有条件） | 签字人 | 日期 | 绑定版本 |
|---|---|---|---|---|
| F01 命令结果与恢复闭环 | 有条件通过（范围内证据） | Dane | 2026-12-03 | 本材料提交 |
| F02 请求/响应入口失败关闭 | 有条件通过（范围内证据） | Dane | 2026-12-03 | 本材料提交 |
| F03 运行中失效与读取不可用 | 有条件通过（双版本范围内） | Dane | 2026-12-03 | 本材料提交 |
| F04 独立预览最小可行性 | 有条件通过（见 n7/w7 局限披露） | Dane | 2026-12-03 | 本材料提交 |
| F05 性能判据与 4K60 | 有条件（W1b：实现指标可参考，正式 T2 未验证通过） | Dane | 2026-12-03 | 本材料提交 |
| **P4 整体** | **有条件通过**（上列限定；≠ P2 关闭 ≠ 产品发布） | Dane | 2026-12-03 | 本材料提交 |

签收后只代表 P4 有限清单范围；不代表 P5–P7、真机色彩链路或客户机发布。

## Git 记录

- 签收包提交：**本文件所在提交**，用 `git log -1 -- docs/95-f06-consolidated-signoff.md` 取得（分支 `codex/f05-performance`）；HEAD 应与之相同
- 材料修订链（旧→新）：`f47267e`（F05 卡 v3 + 校验器 v3）→ `13a7237`（旧版 F06 材料，F05 仍标「已撤回」）→ `57792b4`（v4 校验器与首次修正）→ `deb5ae7`（v4 正文与原文输出）→ 本文件所在提交
- 证据位置：`review/runtime-private/` 不入库；以各 run 的 `meta.json` 二进制哈希与 §1 对照
- 本材料不覆盖任何历史证据；旧 run 目录保持原样。
