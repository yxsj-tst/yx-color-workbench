# W1：display 内部分支可观测性核对（2026-12-03）

基线：`codex/f05-clean-machine`、`54af709`，工作树干净。本项继续追查 [docs/106](106-f05-display-gap-diagnosis.md) 中旧 `windowdiag1` 的 OBS 30/C 四次缺回调。只读检查，不启动 OBS，不产生新性能轮次。

## 实际命令与原始输出

在仓库根目录用 `Get-Content review/runtime-private/sdk-30/libobs/obs-display.c` 核对第 180–282 行，用 `Get-Content review/runtime-private/sdk-30/libobs/graphics/graphics.c` 核对第 1946–1954 行；用 VS BuildTools 的 `dumpbin /exports` 分别检查两个隔离宿主的 `bin/64bit/obs.dll`，并用 `Get-FileHash -Algorithm SHA256` 绑定文件。检查调试器命令及 SDK 根目录：

```powershell
Get-Command cdb,windbg,WinDbgX -ErrorAction SilentlyContinue
Get-ChildItem review/runtime-private/sdk-30 -Force | Select-Object Name,Mode
Get-ChildItem review/runtime-private/sdk-30 -Filter CMakeLists.txt
```

原始输出关键行：

```text
obs-display.c:196: const bool success = gs_is_present_ready();
obs-display.c:262: if (render_display_begin(display, cx, cy, update_color_space)) {
obs-display.c:271: callback->draw(callback->param, cx, cy);
OBS 30 obs.dll: 277 114 000741E0 gs_is_present_ready = gs_is_present_ready
OBS 33 obs.dll: 276 113 000B5A80 gs_is_present_ready = gs_is_present_ready
sdk-30 top-level: libobs, UI; top-level CMakeLists.txt: 0
cdb / windbg / WinDbgX: no command found
obs64 processes: 0
```

`render_display` 不在两个 DLL 的导出表中；`gs_is_present_ready` 虽导出，但从插件在视频 tick 时调用它，无法替代 `render_display_begin` 中加载预览交换链后的那一次返回值。30 的源码快照显示，display 无效/禁用可在第 245–246 行直接返回；就绪失败可在第 262 行跳过 draw callback。33 的内部实现未以源文件核对。以上是源码路径和导出边界，不是旧四帧的运行时根因。

## 后续隔离诊断的可执行条件

取得与目标版本匹配、可构建的完整 OBS 源码及依赖后，在**诊断专用宿主**的 `render_display` 内记录：视频时间戳、display 标识、进入次数、`enabled`、`render_display_begin` 的结果及 `gs_is_present_ready` 返回值，并与探针的 tick/draw 序号关联。先验证正常回调逐帧一一对应，再仅做一次预先定义时长的异常捕获；若缺回调发生，按同一视频时间戳归因。若没有再现，只报告未定位。此构建改变宿主二进制，不能与原版宿主的 F05 性能结果混用，也不能取代干净机器的正式六档。

当前 `sdk-30` 只是 `libobs` 与 `UI` 快照，根目录无构建入口；未找到命令行调试器。现有 `obs.pdb` 可作为未来调试条件，但本次未验证其与 DLL 的调试符号标识相匹配。故这台机器目前不能以低侵入方式直接记录目标内部分支；不对发布宿主打补丁、不做运行中内存钩子。

## 证据绑定与结论

| 私有文件 | SHA-256 |
|---|---|
| `review/runtime-private/sdk-30/libobs/obs-display.c` | `6ec8ca9469206b4a8887f45c28feb98bad8deac1c63686a21c2eceb4cabb2d34` |
| `review/runtime-private/bin/64bit/obs.dll` | `841151f250d159b3839b3465406b65f7d7a36d0091964912debb7367cd630171` |
| `review/runtime-private/bin/64bit/obs.pdb` | `9130943351f7d9b5ea81f29299c8c420c54bce45246aea8a911a69c204d635e5` |
| `review/runtime-private/obs-33.0.3/bin/64bit/obs.dll` | `4aa1efd403d8c61a54c2e72d04c9b94dad9d53f0d96cd5d6e61b2fc218b67f0f` |
| `review/runtime-private/obs-33.0.3/bin/64bit/obs.pdb` | `f224dbf63b6b9910d19150ae0bc6355057e222570e7728c9e46e0aef92c4acf1` |

结论：**未验证**旧四次缺回调的原因。未覆盖：内部分支逐帧运行事件、33 源码对应路径、可构建诊断宿主、干净机器正式 60+600 秒六档、独立审查/QA。F05/F06 继续 blocked；不推进 W2 或宣布 P4 通过。
