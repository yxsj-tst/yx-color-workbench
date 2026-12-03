# F04-02：独立预览窗口候选与五类生命周期证据

2026-11-30。F04 窗口侧第一版实跑：一个独立顶层窗口 + 一条帧门禁通路，覆盖无帧、旧帧、重连、失效、关闭五类场景。**帧源是合成 feed，不是 OBS 真实帧**；真实帧通路、视觉一致性和双版本运行仍未做。因此 F04 未完成，P4 仍未通过。

## 先说明帧源边界

本轮把"窗口 + 判定"与"OBS 取帧"拆开验证：

- 已验证：窗口能否独立存在、按契约接收/拒绝帧、关闭后不产生任何 OBS 写。
- 未验证：帧是否真的来自 OBS 渲染结果，颜色/尺寸是否一致。

这样拆是为了让负例只有一种解释。合成 feed 通过**不代表**真实链路会通过；真实链路必须另跑。

## 实现

| 文件 | 作用 |
|---|---|
| `tools/f04_preview_window.cpp` | 独立 Win32 窗口，GDI `StretchDIBits` 呈现，16 ms 轮询 feed，账本逐事件落盘 |
| `tools/build_f04_preview_window.ps1` | MSVC 构建，产出 `review/runtime-private/f04-preview-window.exe` |
| `tools/run_f04_preview_cases.py` | 先起窗口再写帧（否则帧一到就已超显示预算，全部误判 stale），跑五场景 |
| `tools/verify_f04_preview_evidence.py` | 只从保留账本核对，不信任运行中的内存状态 |

二进制：`f04-preview-window.exe`，SHA-256 `63ce9076f327f0344c31c8b03113de5d4b3ee1ea14a0efa4d537e55c0ccc07fb`。

窗口不持有 OBS 权限，代码里没有写接口；账本 `obs_writes` 字段恒为 0，作为可证伪记录保留，而不是口头保证。

## 判定顺序（与 `tools/preview_frame_model.py` 一致）

`closed → invalidated → unbound → capture_id → binding_generation → stage → format/size → stale → seq → 呈现`

两条语义与契约一致：旧捕获会话的迟到帧只丢弃；代际不匹配即失效，必须重新 bind。

## 五场景结果（run `w7`）

| 场景 | 呈现 | 拒绝 | 关闭方式 |
|---|---|---|---|
| normal | 6 | 0 | 超时退出 |
| no_frame | 0 | 0 | 超时退出 |
| stale | 1 | 2 × stale | 超时退出 |
| reconnect | 5 | 1 × capture_mismatch、1 × generation_mismatch、1 × invalidated | 超时退出 |
| close | 2 | 0 | 由 feed 关闭指令触发 |

窗口截图（normal，第 2 帧时抓取）：`review/runtime-private/f04-preview-w7/normal/window.bmp`，640×360，标题 "F04 Preview normal"，画面为合成渐变帧，说明窗口确实在独立显示而非复用 OBS 界面。

## 可复现命令与原始输出

```powershell
./tools/build_f04_preview_window.ps1
python tools/run_f04_preview_cases.py --run w7
python tools/verify_f04_preview_evidence.py --run w7
```

```text
normal: ok presented=6 rejects={}
no_frame: ok presented=0 rejects={}
stale: ok presented=1 rejects={'stale': 2}
reconnect: ok presented=5 rejects={'capture_mismatch': 1, 'generation_mismatch': 1, 'invalidated': 1}
close: ok presented=2 rejects={}
f04_preview_evidence: cases=5, failures=0
scope=window_gate_and_lifecycle_only; real_obs_frame_path_and_window_visual_similarity=unverified
```

开发期 w1–w6 的失败保留在私有目录：w1/w2 是账本 JSON 转义与读帧失败，w3–w5 是帧行前缀与 sscanf 偏移导致的挂起，w6 是路径反斜杠破坏 JSON。只有 w7 作为本轮证据。

## 未覆盖

- **真实 OBS 帧通路**：帧不是从 OBS 渲染结果取的，本节不证明"看到的画面 = OBS 输出"。
- **关闭后 OBS 不变的原生实测**：本轮窗口侧 `obs_writes=0` 是构造保证，不是对真实 OBS 进程的观测。
- 视觉一致性（sRGB/尺寸/缩放）、真实重连竞态、多窗口、预览延迟与帧率（归 F05）。
- 双版本（OBS 30/33）运行。

## 下一步

把 feed 换成 OBS 原生探针捕获的帧：复用 F03 已固定的身份/代际来源与 GPU 读回路径，在隔离宿主里跑同样五场景，补"关闭后 OBS 参数与直播画面不变"的原生核对，再报 F04。
