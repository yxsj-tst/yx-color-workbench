# OBS 30.0.0 与 33.0.3 核心 API 对比

核对日期：2026-11-29。范围：Windows x64 插件与独立调色台。源码核对，不代表二进制和渲染验证通过。

## 当前版本与结论

GitHub 官方 releases/latest API 返回 tag_name=33.0.3，published_at=2026-11-22T02:06:35Z。来源：[官方发布](https://github.com/obsproject/obs-studio/releases/tag/33.0.3)。产品目标为最低 OBS 30.0，持续兼容最新稳定版；不能承诺尚未发布的任意未来版本。

| 范围 | 核对结果 | 项目影响 |
|---|---|---|
| 源 UUID | 两版均声明 obs_source_get_uuid、obs_get_source_by_uuid | 稳定源身份可以使用共同 API；持久性仍需运行验证 |
| 源注册 | 两版均使用 obs_register_source_s(info, size) | 依赖公共结构与注册宏，不读取 OBS 私有结构 |
| obs_source_info | 33.0.3 尾部增加 get_dark_icon/get_light_icon | 结构发生扩展，不能把两版 SDK 当作完全相同 |
| 滤镜回调 | video_render、filter_video、video_get_color_space 两版均存在 | 基础滤镜可以优先保持 30.0 接口范围 |
| 图形共享接口 | Windows gs_texture_open_shared、open_nt_shared、get_shared_handle 两版签名一致 | 支持共同接口方案，GPU 同步和生命周期仍待验证 |
| Canvas | 33.0.3 声明 obs_get_main_canvas、obs_source_get_canvas、obs_canvas_get_uuid 等；30.0.0 没有这些声明 | 不把新 Canvas API 静态链接为基础 DLL 的硬依赖；后续预览与源枚举设计需考虑 Canvas |
| sRGB | OBS_SOURCE_SRGB 位值相同，两版滤镜路径均操作 sRGB 状态 | 接口相同不等于输出像素一致，需单独跑恒等/HLG 等渲染向量 |

对应官方头文件：[30.0.0 obs.h](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/obs.h)、[33.0.3 obs.h](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs.h)、[30.0.0 obs-source.h](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/obs-source.h)、[33.0.3 obs-source.h](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs-source.h)、[30.0.0 graphics.h](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/graphics/graphics.h)、[33.0.3 graphics.h](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/graphics/graphics.h)。

## 加载版本与构建方向

两版 OBS_DECLARE_MODULE 都导出 obs_module_ver，返回编译时 LIBOBS_API_VER。[33.0.3 obs-module.c](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs-module.c) 的 obs_open_module 路径明确将插件版本低 16 位清零后比较，插件声明版本比宿主新则返回 MODULE_INCOMPATIBLE_VER。

因此不能用最新 SDK 编译后假定最低版会接受；也不能伪造模块版本来绕过检查。建议基础插件使用 OBS 30.0 公共头文件与对应导入库，审计所有静态导入符号。新能力需选用运行时能力探测与适配，或确有必要时提供独立构建。此处是工程建议，尚未证明一个 DLL 能覆盖整个范围。

## 运行行为也会变化

[30.0.0 obs-source.c](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/obs-source.c) 与[33.0.3 obs-source.c](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs-source.c) 中核对到的滤镜直接渲染判定均检查父源 OBS_SOURCE_CUSTOM_DRAW、OBS_SOURCE_ASYNC 和 sRGB 标记。此处没有证据证明这段条件改变；局部一致仍不能证明整个渲染路径或输出像素一致，不能以能加载代替画面验证。

下一轮至少验证视频输入、静态图、嵌套场景、透明度、SDR/HLG 输入、4K60 GPU 路径与共享预览。具体测试按独立原型逐项完成，不同时把这些功能加入当前身份探针。

## Qt 与进程边界

独立 Qt 调色台不加载到 OBS 地址空间，因此它自己的 Qt 版本无需与 OBS UI 的 Qt 版本相同。这是进程隔离带来的设计推论；前提是插件不链接 Qt/OBS UI 私有 C++ 接口。若将来引入 OBS 内嵌窗口或 Qt 插件，则需要重新评估。

## 兼容验证策略

1. 固定 OBS 30.0.0 与 33.0.3 的独立测试环境；现有 30.1.2 作为现场补充版本。
2. 以 30.0 接口构建最小插件，检查导入依赖并在两个端点加载同一 DLL。
3. 逐项验证身份、保存加载、复制冲突、卸载/退出及图形路径。
4. 每个发布包记录已实测 OBS 版本；新稳定版发布后更新端点并做回归。
5. 安装路径按目标 OBS 加载规则适配，防止新旧路径同时残留导致重复加载。33.0 的加载路径变化见[官方发布说明](https://obsproject.com/blog/obs-studio-33-0-release-notes)。

未完成：30.0.0 / 33.0.3 二进制端点测试、完整 API/ABI 扫描、插件双端加载及像素性能验证。本记录不宣称全 SDK ABI 相同，也不宣称同一 DLL 已兼容全部版本。
