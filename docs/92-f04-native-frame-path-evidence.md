# F04-03：真实 OBS 场景渲染到独立窗口的双版本证据

2026-11-30。F04 最后一块接通：帧不再来自合成 feed，而是 OBS 当前场景的真实渲染结果——`gs_texrender` 渲染场景 → staging 读回 → feed → 独立窗口。OBS 30.0.0 与 33.0.3 各跑五场景，全部通过。

这是 F04 范围内的原型证据，不等于 P4 通过；独立 review/QA 仍 pending。

## 结论先行

| 检查项 | 结果 |
|---|---|
| 真实帧尺寸 | 320×180，与场景 `custom_size` 一致 |
| 真实帧像素 | 全部 57600 个像素为 `(0,255,0)`，与场景里 color source 的设定一致 |
| 每帧字节 | 230400 = 320×180×4，无截断 |
| 五场景 | 30 与 33 各 5/5 通过 |
| 关闭前后场景文件 | SHA-256 完全一致（30: `0f98dfed…`，33: `f51d0fe8…`） |
| 窗口侧 OBS 写 | `obs_writes=0`（窗口无写接口） |

## 通路

```text
OBS 30/33 隔离宿主
  └─ f04-native-preview.dll（原生探针，YX_F04_ISOLATED=1 才加载）
       每 10 ms 轮询 control 文件
       emit → obs_queue_task(GRAPHICS)
             → obs_frontend_get_current_scene()
             → gs_texrender 渲染场景 → gs_stagesurface 读回
             → 写 frame-N.rgba + feed 行（produced 取捕获时刻）
  └─ f04-preview-window.exe（独立窗口，无 OBS 权限）
       按契约判定后 GDI 显示
```

`produced` 在**捕获时刻**取值，`delay=600` 才能造出真正的旧帧；这一条在 n4 之前是错的（延迟后才取时间），旧的实现会把旧帧当新帧。

## 五场景（run `n7`，两版本一致）

| 场景 | 帧数 | 呈现 | 拒绝 |
|---|---|---|---|
| normal | 6 | 6 | 0 |
| no_frame | 0 | 0 | 0 |
| stale | 2 | 1 | 1 × stale |
| reconnect | 8 | 5 | capture_mismatch / generation_mismatch / invalidated 各 1 |
| close | 2 | 2 | 0，由 feed 关闭 |

## 二进制与复现

| 产物 | SHA-256 |
|---|---|
| `review/runtime-private/f04-native-preview.dll` | `1eebee0bb49a0a3b73282ef0d50802017a03b38088ff5c76345ab1e2408fe399` |
| `review/runtime-private/f04-preview-window.exe` | `7ba8a1cc2721d544f4a89523ac926167e076511043b0e79c75090827f5d569b8` |

```powershell
./tools/build_f04_native_preview.ps1
./tools/build_f04_preview_window.ps1
python tools/run_f04_native_preview.py --run n7 --versions 30,33
python tools/verify_f04_native_preview.py --run n7 --versions 30,33
```

```text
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
```

窗口显示内容（`f04-native-n7/30/normal/window.bmp`）：320×180 纯绿，即 color source 经 OBS 渲染后的结果。这里保存的是**窗口呈现的那一帧**，不是桌面截图——n6 的桌面 BitBlt 抓到的是别的窗口，已改为从呈现缓冲导出。

## 开发期失败（保留在私有目录，不覆盖）

| run | 问题 |
|---|---|
| n1 | 运行器等待 `bind` 行，但 `bind` 由运行器自己触发，形成死锁；改为探针主动写 `module_ready` |
| n2 | 模块刚加载时场景尺寸还是 0，前几次 emit 失败 |
| n3 | 场景未就绪的 emit 直接丢弃；加重试后正常 |
| n4 | `produced` 在延迟后才取，旧帧被当成新帧 |
| n6 | 截图用桌面 BitBlt，抓到的是前台其他窗口 |

只有 n7 是本轮证据。

## 未覆盖

- **视觉色彩精度**：只验证了单色源（0,255,0）逐像素一致；渐变/照片、sRGB 处理链、缩放与窗口尺寸适配都没验证。
- **关闭后直播输出**：证据是"场景文件哈希未变"，不是"推流画面未变"；没有观测直播输出。
- **性能**：延迟、帧率、GPU/CPU 开销归 F05，且门槛未定。
- 真实相机 / HLG / 采集卡链路仍在 P2，本轮用的是合成 color source。
- 多窗口、多机位、生产协议均未涉及。
- 独立 review 与 QA 未执行。

## 下一步

F04 只剩独立 review/QA 与（可选）视觉一致性补强。之后进入 F05：先由负责人定性能门槛，再测 4K60。
