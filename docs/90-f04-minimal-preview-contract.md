# F04-01：最小独立预览契约与帧门禁模型

2026-11-30。进入 F04 独立预览。本轮只冻结最小预览契约，并把"哪一帧可以显示"写成可执行模型与契约测试；独立窗口、真实 GPU 帧通路和真实 OBS 运行**尚未开始**。因此没有新增运行时证据，P4 仍未通过，也没有产品协议或预览性能结论。

## 范围

一个候选通路：取原生 owner 已经捕获的帧，交给一个独立预览窗口显示。非目标：多候选、滤镜参数联动、预览延迟/帧率、真实相机与 HLG/Log、多窗口、生产协议。

F04 的出口（见 [六包导航](../review/p4-finite-closeout-work-after-f03-2026-11-30.csv)）仍是：一条真实帧通路 + 一个最小窗口，覆盖无帧、旧帧、重连、关闭不复位。本轮只完成"契约 + 门禁"这一半。

## 帧身份

一帧必须同时携带下列字段，缺一项就不能显示，不做默认值补全：

| 字段 | 含义 | 作用 |
|---|---|---|
| `schema` | `yx-color-workbench.preview-frame.v0` | 版本边界 |
| `capture_id` | 一次捕获会话的身份 | 重连后必须更换，旧帧不得复用 |
| `frame_seq` | 单调递增帧号 | 拒绝重复与倒序 |
| `source_uuid` / `input_signature` | 源与输入解释（宽高、color space、source_type） | 输入变化的识别依据 |
| `stage` | `raw` / `graded` | 显示阶段必须显式声明 |
| `revision` | 绑定的 revision | 与 F01–F03 的命令结果对齐 |
| `binding_generation` | 绑定代际 | 代际推进即失效 |
| `produced_at_ms` | 出生时刻（单调时钟） | 旧帧判据 |
| `width` / `height` / `format` | 尺寸与像素格式 | 与订阅目标核对 |

机器可读版本：[preview-frame-profile.v0.json](../tests/reference/preview-frame-profile.v0.json)。

## 生命周期与判定顺序

```text
unbound → bind → live ──超预算──→ stale ──新帧──→ live
                  │
                  ├──代际变化──→ invalidated（必须重新 bind，不自动恢复）
                  └──关闭窗口──→ closed（不再交付，不下发任何 OBS 命令）
```

判定顺序固定为：`closed → invalidated → unbound → 无帧 → capture_id → binding_generation → stage → 尺寸/格式 → 旧帧 → 帧序号 → 交付`。顺序固定是为了让负例只有一个解释，不因判定顺序不同产生"偶尔通过"。

两条容易写错、本轮明确固定的语义：

1. **旧捕获会话的帧只是丢弃**（`capture_mismatch`），不把当前绑定判为失效。它是输出端滞后，不是绑定变化。
2. **代际不匹配即失效**（`generation_mismatch`），必须重新 bind 才可能再显示；reconnect 或读取恢复都不自动恢复显示。

## 关闭预览的边界

关闭只停止交付：不重放、不写 OBS、不复位滤镜或直播画面。模型把 `writes_issued` 固定在 0，关闭后 `bind` 也不会复活。真实窗口关闭后 OBS 参数不变，仍需原生实测，本轮只是把该约束写进契约，不能算已验证。

## 已实现与测试

- 可执行门禁模型：`tools/preview_frame_model.py`（无 OBS、无 GPU、无窗口、无管道）。
- 契约测试：`tools/test_preview_frame_model.py`，15 组，覆盖 P01–P10 全部条目。
- 旧帧预算 250 ms 是原型显示预算，不是产品延迟承诺，也不是 F05 的性能判据。

```powershell
python -B -m unittest discover -s tools -p test_preview_frame_model.py
```

```text
Ran 15 tests in 0.000s

OK
```

## 未验证项

- 独立窗口本身：Win32 窗口、尺寸自适应、关闭按钮、无帧/旧帧时的界面状态。
- 真实帧通路：从已捕获 GPU 帧进入窗口的拷贝/共享路径，以及关闭后 OBS 参数、滤镜链和直播画面不变的原生实测。
- 重连与目标/输入变化的真实运行时竞态（契约只定义判定，不证明运行期顺序）。
- 预览性能：延迟、掉帧、GPU/CPU 开销，归 F05，且门槛需先由负责人定。

## 下一步

实现一个候选窗口 + 一条真实帧链路，用 F03 已固定的原生身份/代际来源喂帧；先跑 no-frame / stale / reconnect / close 四类场景，再补"关闭后 OBS 状态不变"的原生核对。真实运行前不宣称 F04 完成。
