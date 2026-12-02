# F06 统一签收材料（P4 有限清单）

2026-12-01。把 F01–F05 的证据、18 项命令用例和固定版本归并成一份可审定材料。**本文件不构成 P4 通过**：18 项正式状态仍是 `planned`，签收栏留空，等负责人审定。

## 1. 被固定的原型版本

| 项 | 值 |
|---|---|
| 分支 | `codex/f05-performance` |
| 提交 | 当前 HEAD `f47267e`（F05 卡 v3 + `final6`）；F01–F04 证据提交为 `6a2378e`；F03 校验器放宽在 `6d67647` |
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

窗口 EXE 实际有**三个**构建：`w7` 用 `63ce9076…`、`n7` 用 `7ba8a1cc…`（加了 `latency_ms`）、F05 用 `a8294653…`。当前磁盘只剩 F05 那个，n7/w7 的构建已不在位，且 `n7` 无法由固定提交重建——审定前必须按 run 分别对待，不能当成同一二进制。

## 2. 证据矩阵

| 包 | 结论文档 | 证据 run | 复核命令 | 当前结论 |
|---|---|---|---|---|
| F01 | `docs/83`–`85` | `review/f01-evidence-consolidation-2026-11-30.csv`、`review/f01-consolidation-static-check-2026-11-30.txt` | 静态审查文件（本轮未重跑，仅核对存在） | 范围内证据齐备，待签 |
| F02 | `docs/86`–`87` | `review/f02-01-verification-2026-11-30.txt`、`review/f02-02-verification-2026-11-30.txt` | 静态审查文件（本轮未重跑，仅核对存在） | 范围内证据齐备，待签 |
| F03 | `docs/88`–`89` | `f03-runtime-cases-30-r3` / `-33-r3`、`f03-runtime-regression-30/33-f3` | `verify_f03_runtime_evidence.py --run r3`、`verify_f03_response_regression.py --run f3` | 双版本通过（本轮复核重跑） |
| F04 | `docs/90`–`92` | `f04-preview-w7`、`f04-native-n7` | `verify_f04_preview_evidence.py --run w7`、`verify_f04_native_preview.py --run n7 --versions 30,33` | 双版本 5/5，待签 |
| F05 | `docs/93`（v3）–`97`、`docs/98`、`docs/99` | `f05-perf-final6` | `verify_f05_performance.py --run final6 --versions 30,33` | 卡 v3 下双版本通过（作者测试；独立 review 待办） |

## 3. 18 项命令用例

`review/p4-finite-command-audit-after-f03-2026-11-30.csv`：18 项全部 `ready_for_consolidated_review`，`execution_gap=0`，正式状态 **18/18 `planned`**。按包分布：F01 10 项（CR01/02/05/06/07/08/09/10/11/17），F02 6 项（CR03/04/13/14/15/18），F03 2 项（CR12/16）。

「可复核」只表示证据够看，不等于通过；正式状态由负责人签收后才会变更。

## 4. 本轮复核输出（2026-12-01 重跑）

> 更正：下表为 F03–F05 的原文输出；F01/F02 本轮**没有重跑**，只核对了静态检查文件存在，不能算「输出粘原文」。

```text
15 tests OK                                     (预览门禁模型)
f04_preview_evidence: cases=5, failures=0        (run w7)
f04_native_evidence: failures=0                  (run n7, 30+33)
f05_performance: failures=0                      (run final1)
f05_performance: failures=0                      (run final2)
f03_evidence: obs=30/33, normal_exits=4/4, pixel_captures=25/25, cpu_rgb_error=1
history_evidence: obs=30/33, native_processes=11/11, pixel_captures=70/70, cpu_rgb_error=1
```

## 5. 审定前必须知道的三件事

1. **两份检出的历史问题**：F01–F03 的原始证据是在 `D:\Users\Administrator\Documents\yx-color-workbench` 检出里跑出来的，F04/F05 在 `D:\Users\Administrator\Desktop\调色台\yx-color-workbench`。两者的 F03 工具源文件逐字节相同，二进制哈希一致。为本轮复核，F03 两个校验脚本把「部署路径必须相同」放宽为「名称相同 + 两边哈希都等于清单」，哈希校验没有放宽；这是证据工具在证据产生之后的修改，必须在此披露。
2. **预览是权衡结果**：C 档从每帧 4K 读回（不合格）改为 OBS raw video 回调 15 fps / 640×360（通过），延迟 63 ms。15 fps 是否满足现场观感仍是产品判断。
3. **P2 没有关闭**：所有调色结论都建立在 4K 合成色源上；真实相机 HLG/Log/采集卡链路仍无证据。P4 签收不等于色彩链路可信。
4. **F05 的卡被改过两次（v2、v3）**：v2 把 C 档从 4K 读回换成进程内 display；v3 把 T2 从绝对 0.1% 改为「同轮 A 基线 +0.1pp + 1.0% 绝对护栏」。变更理由与三轮证据见 `docs/96`–`docs/99`。签收即表示接受这两次变更，不能事后按旧卡回溯。

## 6. 未覆盖清单

- 真实相机、HLG/S-Log、Magewell 采集卡链路（P2）
- 推流输出与平台端到端延迟；本轮延迟只到窗口呈现
- 超过 10 分钟的热降频、长时间内存趋势
- 多机位、多窗口、断电/磁盘满等物理故障
- 客户机器配置、安装/升级/回滚
- 独立 review 与 QA（作者自审见 `docs/engineering/tasks/F04-self-review.md`）

## 7. 签收栏（待负责人填写）

| 项 | 结论（通过/不通过/有条件） | 签字人 | 日期 | 绑定版本 |
|---|---|---|---|---|
| F01 命令结果与恢复闭环 | | | | `6a2378e` |
| F02 请求/响应入口失败关闭 | | | | `6a2378e` |
| F03 运行中失效与读取不可用 | | | | `6a2378e` |
| F04 独立预览最小可行性 | | | | `6a2378e` |
| F05 性能判据与 4K60 | | | | `f47267e` |
| **P4 整体** | | | | `f47267e` |

签收前不得把本表之外的任何数字当作已批准；签收后也只代表 P4 范围，不代表 P5–P7 或产品发布。
