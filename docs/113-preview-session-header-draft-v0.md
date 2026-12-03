# 预览会话头草案 v0（共享纹理传输）

2026-12-03。落实 ADR 0007；**自研布局，不复制第三方 magic/字段表**。  
状态：草案。P5 Gate 走查与 P7 实现批准前**不作为实现强制**；可与 docs/111 走查并行评审。

配套：`tests/reference/preview-frame-profile.v0.json`（F04 帧门禁）、docs/90。

## 1. 分工

| 层 | 职责 |
|---|---|
| 会话头（本草案） | 存活、几何、格式、令牌、GPU 句柄世代；心跳 |
| F04 帧描述 | `capture_id` / `frame_seq` / `binding_generation` / `revision` / `stage` 等门禁 |
| 像素 | 共享 GPU 纹理；监看可按 `short_edge` 降采样 |

消费者必须先通过会话头校验，再跑 F04 判定顺序；任一层失败 → 不显示为实时帧，不写 OBS。

## 2. 常数（v0）

| 名 | 值 | 说明 |
|---|---|---|
| `magic` | `0x43574250`（ASCII `CWBP` = Color Workbench Preview） | 自研；遇未知 magic 拒绝 |
| `version` | `1` | 破坏性变更 +1 |
| `header_size` | `128` | 固定；不足/超出按失败 |
| 字节序 | little-endian | |
| 心跳超时 | `2000` ms | 超过则 unavailable；可配置但默认此值 |
| `short_edge` 默认 | `720` | 钳制建议 `[720, 2160]`（产品可再定） |
| 消费者数 | MVP **单消费者** | 第二连接拒绝或抢占策略留 P7 |

## 3. 布局（128 字节）

偏移以十进制计；未列字节填 `0`。

| 偏移 | 类型 | 字段 | 规则 |
|---|---|---|---|
| 0 | u32 | `magic` | 必须 = `CWBP` |
| 4 | u32 | `version` | 必须 = 1 |
| 8 | u32 | `header_size` | 必须 = 128 |
| 12 | u32 | `flags` | bit0=producer_alive；其余保留 0 |
| 16 | u32 | `producer_pid` | 信息用 |
| 20 | u32 | `short_edge` | 0 表示未降采样意图；否则为目标短边 |
| 24 | u32 | `width` | 监看纹理宽；0=无帧 |
| 28 | u32 | `height` | 监看纹理高；0=无帧 |
| 32 | u32 | `format_code` | 见 §4；0=非法 |
| 36 | u32 | `frame_seq` | 与 F04 同义；单调 |
| 40 | u64 | `session_token` | 非 0；重连必须换新；拒绝复用上一会话 |
| 48 | u64 | `heartbeat_tick_ms` | 单调时钟毫秒；消费者用本地时钟判超时 |
| 56 | u64 | `capture_id_lo` | 与 F04 `capture_id` 绑定（UUID 低 64 或哈希） |
| 64 | u64 | `capture_id_hi` | 高 64；非 UUID 时可 hi=0、lo=哈希 |
| 72 | u64 | `binding_generation` | |
| 80 | u64 | `revision` | |
| 88 | u32 | `stage` | 0=raw，1=graded；其它拒绝 |
| 92 | u32 | `reserved0` | 0 |
| 96 | u64 | `gpu_handle_key` | 实现定义的共享句柄键/世代；0=无纹理 |
| 104 | u64 | `sync_state` | 实现定义；MVP 可用 0=idle 1=publishing 2=ready |
| 112 | u64 | `reserved1` | 0 |
| 120 | u64 | `reserved2` | 0 |

映射名（实现时自定，勿抄竞品字符串）：建议 `Local\YXColorWorkbenchPreview-v1`。

## 4. `format_code`（v0）

| code | 含义 |
|---|---|
| 1 | `RGBA16F_LE` 预乘 alpha（监看默认候选） |
| 2 | `BGRA8_UNORM`（仅回退/调试；须在 UI 标明） |
| 其它 | 拒绝显示 |

字符串标签仅用于日志/UI，不以第三方产品格式串为契约源。

## 5. 令牌与生命周期

1. 建立预览会话：生成 `session_token ∈ (0, 2^64)`，禁止 0；若实现用缩小熵，须文档化并仍禁止与上一会话相同。  
2. 重连 / 崩溃恢复：新 token；旧头一律 `capture_mismatch` 或 invalidated，不自动授写。  
3. Producer 退出：`flags.producer_alive=0` 或停跳心跳 → 消费者 unavailable。  
4. 关闭窗口：释放消费者；`writes_issued=0`；不要求 producer 清滤镜参数。

## 6. 与 F04 判定的衔接

会话头通过后，仍按 docs/90 顺序：  
`closed → invalidated → unbound → 无帧 → capture_id → binding_generation → stage → 尺寸/格式 → 旧帧 → frame_seq → 交付`。

头内 `frame_seq`/`stage`/几何须与帧描述一致；不一致 → 拒绝该帧。

## 7. 明确非目标（v0）

- 多消费者合成、远程预览、加密隧道  
- 把会话头当命令通道写滤镜  
- 兼容或解析第三方预览映射  

## 8. 下一步

1. P5 走查通过后，将本草案升为 `preview-session-header.v0.json` 机器契约。  
2. P7 前实现探针：头校验单测 + 隔离 OBS 生命周期（对齐 F04 五类）。  
3. 新开 F05 类测量卡专测共享纹理路径（旧 display 数字不继承）。
