# 中性起点与现场调节权限契约 v0

状态：规划契约已形成，尚未进入运行时实现。本契约定义首版单机位工作流的状态所有权、默认行为、调节权限、确认/回退和客户备份恢复边界。

## 1. 中性起点不是固定效果

中性起点由两部分组成：

1. 已确认输入所必需的技术解释与标准化，例如 range、matrix、transfer、primaries 和 HLG/Log 解码。
2. 所有现场创意调整保持 identity 或 bypass，不自动添加肤色、美颜、锐化、LUT 或直播间风格。

因此：

- Rec.709 输入的中性起点应在数值允许范围内接近 identity。
- HLG、S-Log2、S-Log3 的中性起点必须包含已批准的技术转换，不能简单旁路后称为“还原”。
- 输入未确认时保持技术旁路并显示 `unconfirmed`；不根据相机型号、PP 名称或画面外观静默猜测。
- 中性起点只保证可解释、可调整、无隐藏风格，不保证人物已经达到客户想要的冷白或暖调效果。

## 2. 处理层与权限

| 层 | 默认 | 所有者 | 首版权限 |
|---|---|---|---|
| 源信号观察 | unknown 可存在、只读 | 系统 | 读取并报告，不改画面 |
| 输入解释 | `unconfirmed` | 调试老师确认 | 客户不可修改 |
| 技术标准化 | 未确认前 bypass | 系统 | 由已确认输入 profile 选择算法 |
| 一级现场调整 | identity | 调试老师 | 可实时调整、比较和回退 |
| 二级现场调整 | bypass | 调试老师 | 显式启用后生效 |
| 创意 LUT/风格 | bypass | 调试老师 | 不自动加载 |
| 输出转换 | SDR Rec.709 | 系统 | 第一版锁定，不作为现场风格旋钮 |
| OBS 实时输出 | 最后有效状态 | OBS 侧 | 调色台关闭或断线后继续生效 |

客户的受限入口只能查看交付状态、创建交付备份和恢复交付备份；不能更改输入解释、技术算法或现场调节参数。

## 3. 状态与操作

```text
disconnected
  └─ connect（不改画面） → connected_unconfirmed
       └─ confirm_input（先建确认点） → neutral_ready
            └─ begin_adjustment（建工作确认点） → adjusting_live
                 ├─ confirm_adjustment → confirmed
                 └─ revert_working_change → neutral_ready / confirmed
```

其它规则：

- 连接后先读取 OBS 侧现有状态，不能把界面默认值写回去。
- 从 `confirmed` 再调整时创建新的工作确认点；未确认修改不能冒充已批准状态。
- 关闭调色台或控制连接断开，只改变控制状态，不改变 OBS 最后有效画面。
- 检测到源身份或输入语义变化时回到 `connected_unconfirmed`，保留 OBS 最后有效画面并阻止继续写入，直到调试老师重新确认；不得自动旁路，也不得静默把旧调色迁移到新源。源、滤镜和机位的身份组成及错配处理遵循[场次、机位、OBS 源与调色绑定契约 v0](14-session-camera-source-binding-contract.md)。
- 严重渲染故障旁路到原始输入并告警，同时保留最后有效参数供诊断和恢复。

## 4. 实时状态、确认点和调试档案

- **实时状态**：客户 OBS 当前正在使用的产品状态，是直播期间的事实来源。
- **工作确认点**：本轮调整开始前的回退位置，不代表客户批准。
- **批准确认点**：调试老师明确确认的状态，可用于交付备份。
- **调试档案**：把批准确认点与直播间、机位、源身份、输入解释和现场条件关联起来。

撤销历史是场次级工作数据，不能代替批准确认点；调色台重启后必须先读取实时状态，再按[确认点、撤销与崩溃恢复契约 v0](15-checkpoint-undo-and-crash-recovery-contract.md)恢复工作上下文，绝不能自动重放记录。

## 5. 输入变化

以下变化都不能静默沿用旧状态：

- OBS 源身份改变。
- 相机或采集设备改变。
- Picture Profile、HLG/Log/Rec.709 模式改变。
- range、matrix、transfer、primaries 或上游转换位置改变。
- 分辨率/帧率变化同时伴随信号语义不确定。

如果系统只能观察到分辨率变化而无法证明色彩语义变化，应提示复核而不是自动选择转换。调试老师确认新输入前，技术转换保持旁路；旧批准状态保留为可回退记录，但不自动复制到新源。

## 6. 交付备份与恢复

交付备份必须包含：

- 契约 schema、参数 schema、应用/插件版本、算法身份和兼容清单。
- 源身份、滤镜身份、输入解释、输出 profile。
- 已批准现场调整、确认点 revision、资源哈希和整体 checksum。
- 创建时间和恢复所需的最小产品状态。

交付备份不得包含推流密钥、账号凭据、原始人物视频帧或无关 OBS 配置。

恢复顺序固定为：

```text
inspect
  → validate compatibility
  → show diff
  → create restore point
  → atomic apply
  → post verify
```

任何一步失败都保持原实时状态并报告；不能留下半套参数。旧备份的兼容分类、资源哈希和迁移权限遵循[版本兼容与迁移契约 v0](16-version-compatibility-and-migration-contract.md)。

## 7. 禁止的自动行为

- 只根据相机型号猜 Log/HLG。
- 自动肤色、美颜、创意 LUT 或固定直播间风格。
- 连接、关闭或断线时复位直播画面。
- 将一个源的调色静默复制到另一个源。
- 没有恢复点就执行客户恢复。
- 把未确认预览保存成已批准状态。

## 8. 最低验收场景

1. 新 Rec.709 直播间从 `unconfirmed` 经过人工确认到达 identity 中性起点。
2. HLG 只有在明确选择并确认 profile 后才启用技术转换。
3. 选错输入 profile 后能回到变更前确认点。
4. 关闭调色台不改变 OBS 输出。
5. 重连读取当前实时状态，不写入默认值。
6. 客户恢复先建恢复点并原子应用，失败保持原画面。
7. 新 OBS 源不会静默继承旧源调色。
8. 未来第二机位拥有独立输入解释、现场调整和确认点。

## 9. 机器契约与验证

机器可读版本：[neutral-start-field-control-v0.json](../contracts/neutral-start-field-control-v0.json)

执行：

```powershell
python -B tools/verify_neutral_start_contract.py
```

该验证只证明规划契约内部一致，不证明 OBS 持久化、原子恢复、GPU 旁路或 UI 已实现。

