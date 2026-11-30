# P4 测试输入源与滤镜身份双端验证

日期：2026-11-29。状态：本轮身份验证通过，P4 Gate 仍未通过。

## 方法与边界

使用 tools/prototype_obs_filter_identity.py，在独立子进程加载官方 OBS 30.0.0 / 33.0.3 libobs，通过 obs_register_source_s 注册临时输入源和滤镜类型。测试滤镜在创建时保留 settings 中已有的 p4_filter_instance_id，仅在缺失时生成新 UUID。

这是可丢弃的 SDK 行为探针。公开结构声明来自 [OBS 30 obs-source.h 接口](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/obs-source.h)，当前 x64 指针 8 字节，SourceInfo 声明大小 408 字节；不是编译后的插件 DLL，不构成生产 ABI 验证。生产代码必须包含官方 SDK 头文件，不手写结构布局。

输入源和滤镜注册了视频能力及空 render 回调，但不输出帧、不建立 GPU 上下文。测试使用真实 libobs 对象与 settings 序列化；不是实际相机/采集卡画面验证。

## 执行命令

```powershell
python -B tools/prototype_obs_filter_identity.py --obs-bin "$PWD/review/runtime-private/bin/64bit"
python -B tools/prototype_obs_filter_identity.py --obs-bin "$PWD/review/runtime-private/obs-33.0.3/bin/64bit"
```

两个版本均通过下列检查：

| 操作 | 结果 |
|---|---|
| 重命名滤镜 | 自有实例 ID 保持 |
| 复制输入源 | 新源 UUID，不应继承原调色绑定 |
| 复制源携带滤镜 | settings 中的自有实例 ID 也被复制 |
| 将滤镜复制回同源 | 该源存在两个测试滤镜，且实例 ID 重复 |
| 扫描同源多滤镜 | 探针判定需要禁止写入 |
| 移除并重新创建滤镜 | 新实例 ID |
| 文件保存后由新进程加载 | 源 UUID 和滤镜实例 ID 均保持 |

“需要禁止写入”是探针基于观察数据作出的冲突判定。尚未实现产品命令通道，因此不声称已验证实际参数写入会被插件拦截。

## 关键原始输出

30.0.0：

```text
phase=create, exit_code=0
P4_FILTER_RESULT={"source_uuid": "6e4f2f58-b79a-4bb0-8113-3095319c0c39", "filter_id": "b9d61955-4342-484c-a718-eb55c1abc054", "rename_preserves_filter_id": true, "duplicate_source_has_new_uuid": true, "duplicate_source_copies_filter_setting": true, "same_source_filter_count": 2, "same_source_duplicate_id_conflict": true, "conflict_requires_write_block": true, "recreated_filter_has_new_id": true, "runtime_version": "30.0.0"}
phase=load, exit_code=0
P4_FILTER_RESULT={"source_uuid": "6e4f2f58-b79a-4bb0-8113-3095319c0c39", "filter_id": "b9d61955-4342-484c-a718-eb55c1abc054", "runtime_version": "30.0.0"}
cross_process_filter_identity_preserved=true
```

33.0.3：

```text
phase=create, exit_code=0
P4_FILTER_RESULT={"source_uuid": "4fa6c887-a52a-429b-a59b-29b3ae46d976", "filter_id": "bcdea3cf-22af-41bf-9ce3-33e5ef40fc47", "rename_preserves_filter_id": true, "duplicate_source_has_new_uuid": true, "duplicate_source_copies_filter_setting": true, "same_source_filter_count": 2, "same_source_duplicate_id_conflict": true, "conflict_requires_write_block": true, "recreated_filter_has_new_id": true, "runtime_version": "33.0.3"}
phase=load, exit_code=0
P4_FILTER_RESULT={"source_uuid": "4fa6c887-a52a-429b-a59b-29b3ae46d976", "filter_id": "bcdea3cf-22af-41bf-9ce3-33e5ef40fc47", "runtime_version": "33.0.3"}
cross_process_filter_identity_preserved=true
```

完整日志位于已忽略目录：

- review/runtime-private/filter-30.0.0-final.log，SHA256 `2e68721eeeb623a72193c5ffb9831b9514e70b87960d06f7cc68215eada9225c`。
- review/runtime-private/filter-33.0.3.log，SHA256 `0e94db299a3117359de44113f3e9364f347096329cbe4493a5c1348b6225a763`。

两轮子进程无 error: 输出。客户 OBS 仍为 PID 30748，未连接、安装或修改。

## 对冻结契约的解释

滤镜身份是安装/上下文/源 UUID/filter_instance_id 的完整元组。复制源后即使 filter_instance_id 相同，源 UUID 不同，完整身份已不同；不能仅因局部 ID 相同就认为仍是原实例。

同一个源出现多个产品滤镜时，无论实例 ID 是否重复，均按已有契约进入 conflict。检测到重复不能自动生成新 ID 然后继续调色，应让调试老师显式选择和重新确认。

本轮不改变已冻结契约；它验证了为什么需要完整身份和同源多滤镜冲突规则。

## 后续

下一项先补场景集合上下文的持久化与复制边界，再开展 revision 原子事务。尚未验证：完整 OBS 前端退出重启、实际采集源、生产插件 DLL 加载、GPU 输出与性能、真实写入拦截、中间 OBS 版本。
