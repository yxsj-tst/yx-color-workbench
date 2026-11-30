# P4 场景集合上下文：持久化与复制边界调查

日期：2026-11-29。结论：自有上下文元数据可保存，但单靠磁盘文件 ID 的登记方案不可采用；本项尚未完成。

## 官方接口核对

检查 [OBS 30 前端 API](https://github.com/obsproject/obs-studio/blob/30.0.0/UI/obs-frontend-api/obs-frontend-api.h) 与 [33.0.3 前端 API](https://github.com/obsproject/obs-studio/blob/33.0.3/frontend/api/obs-frontend-api.h)：有集合名称列表、当前名称、切换、集合变更/改名事件，以及 save/preload 回调；未找到公开的场景集合 UUID 获取接口。源 UUID、场景源 UUID、Canvas UUID 均不能直接替代集合上下文身份。

[30 前端保存/加载代码](https://github.com/obsproject/obs-studio/blob/30.0.0/UI/window-basic-main.cpp) 在 modules 对象上调用插件 on_save/on_preload/on_load；[33 对应代码](https://github.com/obsproject/obs-studio/blob/33.0.3/frontend/widgets/OBSBasic_SceneCollections.cpp)仍保留该路径。因此把自有 obs_context_id 放在插件 modules 命名空间是可研究的接入点，但本轮未实际执行这些前端回调。

原生复制集合也不能仅当作改名：[30 集合代码](https://github.com/obsproject/obs-studio/blob/30.0.0/UI/window-basic-main-scene-collections.cpp)的 AddSceneCollection(false) 调用 obs_reset_source_uuids；[33 集合代码](https://github.com/obsproject/obs-studio/blob/33.0.3/frontend/widgets/OBSBasic_SceneCollections.cpp)的 SetupDuplicateSceneCollection 也有源 UUID 生成逻辑。本轮这是源码证据，未操作 GUI 验证。

## 隔离探针

tools/prototype_obs_collection_context.py 使用临时目录、合成集合 JSON 和独立子进程。不会读写客户集合。候选策略：集合保存自有 UUID，本机登记该 UUID 与磁盘文件身份，通过文件对象区别复制文件；集合名称和路径只用于定位。

两端 libobs 通过 JSON 解析/输出保留自有 modules 元数据。额外使用真实 obs_data_save_json_safe 调用进行两次保存，观察文件身份。没有启动 OBS 核心或前端，也没有把模拟文件操作称为完整集合操作。

```powershell
python -B tools/prototype_obs_collection_context.py --obs-bin "$PWD/review/runtime-private/bin/64bit"
python -B tools/prototype_obs_collection_context.py --obs-bin "$PWD/review/runtime-private/obs-33.0.3/bin/64bit"
```

## 观察结果

| 检查 | 30.0.0 与 33.0.3 |
|---|---|
| libobs JSON 与真实安全保存保留 modules 元数据 | 保留 |
| 新进程读取本机登记信息 | 能识别同一文件 |
| 原地写入、文件改名 | 候选登记策略保持上下文 |
| 整文件复制到另一文件 | 候选策略拒绝自动绑定 |
| 跨安装、元数据缺失、未知上下文 | 候选策略要求人工处理 |
| 临时文件替换 | 磁盘文件身份变化，候选策略要求人工处理 |
| 真实 OBS 安全保存 | 文件身份同样变化，产生正常保存误判 |

两版关键输出相同：

```text
P4_SAFE_SAVE_RESULT={"file_identity_changed": true, "registry_classification_after_real_obs_safe_save": "copied_or_replaced_requires_technician"}
frontend_callbacks=untested; collection_gui_operations=untested; installation_registry_recovery=untested
finding=file_identity_alone_cannot_handle_obs_safe_save_without_reenrolment
```

探针十项检查通过仅表示观测结果符合预期，包括成功复现候选策略的缺陷，不表示场景集合身份设计通过。

完整日志（已忽略，保留本机）：

- review/runtime-private/context-30.0.0-final.log：SHA256 `103c6b49fd7ee8e687662d580c79d6be34440daad6f9f8842b2455aed21e1d3e`。
- review/runtime-private/context-33.0.3-final.log：SHA256 `6807efd2ebac897394cda560769ac1466d32130b7aafa49590c07ba1e3b3b30c`。

正常客户 OBS 仍为 PID 30748，本轮没有连接、切换或修改它。

## 方案判定

拒绝仅靠文件 ID 的实现：它会在正常安全保存后要求重新登记。不把路径、名称或文件内容哈希提升为主身份；这些也无法单独可靠地区分改名、复制和恢复。

纯字节相同副本与原件若脱离操作记录，不可能只靠文件内容区分；遇到这类不确定性必须保留人工确认出口。现有冻结契约的“上下文 UUID 持久化”仍是目标，接入机制尚未验证，无需为本轮试验改写契约。

## 下一步执行范围

制作最小前端事件记录插件，在独立便携测试 OBS 中观察 save/preload、集合改名、复制、切换及导入事件序列。核对能否在正常保存中维持自有上下文，并在复制/导入时识别新对象或明确拒绝自动匹配。事件时序和异常退出证据完成前，不进入 revision 原子事务原型。

需编译实际插件并验证双端加载；本轮 ctypes 数据探针不代替该步骤。完整前端运行、集合导入、回调顺序和登记恢复均未测。
