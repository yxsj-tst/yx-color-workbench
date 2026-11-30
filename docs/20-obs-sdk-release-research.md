# OBS 30.0.0 → 33.0.3：Windows 插件 SDK、ABI 与发布变化

调研日期：2026-11-29。只采用 OBS 官方源码、官方文档及官方 GitHub 发布说明。本文的“已验证”指本轮读取官方材料；没有构建或运行各版 OBS，不代表运行兼容性已经验收。

## 结论

官方 GitHub `releases/latest` 本轮返回 **33.0.3**，发布时间 **2026-11-22T02:06:35Z**；不是 32.x，也没有把搜索摘要中的候选版当稳定版。[API](https://api.github.com/repos/obsproject/obs-studio/releases/latest)、[发布说明](https://github.com/obsproject/obs-studio/releases/tag/33.0.3)。

若希望一个纯 C/libobs 滤镜 DLL 覆盖 OBS 30 到当前版，应优先以最低支持版 30.0.0 的公开 SDK 构建，再在各目标版本实际加载和渲染验收。这个策略是官方兼容建议支持的工程推断，并非“30 编译就保证兼容 33”。当前还有两个必须独立解决的升级点：32 起拦截较新 SDK 插件，33 更换 Windows 安装目录；33 的 `gs_image_file` 有明确破坏性变更。

## obs_module_ver 与 ABI：源码能证明什么

- `OBS_DECLARE_MODULE()` 导出 `obs_module_ver()`，返回编译时头文件的 `LIBOBS_API_VER`；它不是插件自身版本，也不是构建机器上安装的 OBS 版本。[33.0.3 obs-module.h](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs-module.h#L68-L84)
- `LIBOBS_API_VER = (major << 24) | (minor << 16) | patch`。头文件注释约定 major 用于重大破坏性 API 变化，minor 用于向后兼容增加，patch 用于向后兼容修复。30.0.0 与 33.0.3 分别定义 30/0/0、33/0/3。[30 头文件](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/obs-config.h)、[33 头文件](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs-config.h)
- **不能据此声称“major 不同一律不加载”**。33.0.3 加载器取得模块版本后执行 `ver = mod.ver() & 0xFFFF0000`，仅当 `ver > LIBOBS_API_VER` 时返回 `MODULE_INCOMPATIBLE_VER`；忽略模块 patch，允许旧 major/minor 进入后续加载过程。Windows 的 `os_dlopen` 在该检查之前，缺少导入符号仍可能更早失败。[加载器](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs-module.c#L129-L162)
- 30.0.0 加载器检查该导出存在，但 `obs_open_module` 中没有上述版本大小比较。官方 32.0.0 发布说明明确说从此不加载为较新 OBS 构建的插件。[30 加载器](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/obs-module.c#L91-L139)、[32 发布说明](https://github.com/obsproject/obs-studio/releases/tag/32.0.0)
- 官方插件模板说明：通常尽量维持 API/ABI 稳定；旧 libobs 构建插件可以合理期待继续工作，新 libobs 构建不保证旧宿主可用。从 30 起提供的 libobs 头文件仅含公开功能，私有头文件没有兼容保证。[官方模板兼容说明](https://github.com/obsproject/obs-plugintemplate/wiki/How-Plugins-Interact-With-OBS-Studio#abi-and-api-compatibility-concerns)

因此，major 是版本/变更信号，加载器规则是实际准入条件，两者都不能替代具体函数、结构布局和运行测试。不要伪造 obs_module_ver 来绕过检查。

## 构建工具与 Qt

以下为官方 OBS 本体源码预设/最低 CMake；不是“所有第三方 C 插件必须完全相同工具链”的承诺。

| 标签 | Windows 官方 generator | 预设 SDK/架构 | 顶层 CMake 最低 |
|---|---|---|---|
| 30.0.0 | Visual Studio 17 2022 | x64，未在 architecture 固定 SDK | 3.22 |
| 31.0.0 | Visual Studio 17 2022 | x64,version=10.0.22621 | 3.28 |
| 32.0.0 | Visual Studio 17 2022 | x64/ARM64,version=10.0.22621.0 | 3.28 |
| 33.0.3 | Visual Studio 18 2026 | x64/ARM64,version=10.0.26100.0 | 3.28 |

证据是各标签 [30 preset](https://github.com/obsproject/obs-studio/blob/30.0.0/CMakePresets.json)、[31 preset](https://github.com/obsproject/obs-studio/blob/31.0.0/CMakePresets.json)、[32 preset](https://github.com/obsproject/obs-studio/blob/32.0.0/CMakePresets.json)、[33 preset](https://github.com/obsproject/obs-studio/blob/33.0.3/CMakePresets.json)，及对应标签顶层 `CMakeLists.txt`。33 发布说明明确提高受支持 VS/SDK 最低版本，旧工具可能仍可工作，但不再测试/支持。不要把 VS generator 名直接写成已实测的 MSVC 编译器小版本；本轮未提取官方构建编译器 patch 版本。

30 发布说明移除 Qt5 支持；33 移除 Qt6.4–6.9 支持，即当前 UI 构建应以 Qt6.10 或更新受支持版本为目标。[30 发布说明](https://github.com/obsproject/obs-studio/releases/tag/30.0.0)、[33 发布说明](https://github.com/obsproject/obs-studio/releases/tag/33.0.3)。30 `buildspec.json` 固定官方 Qt 预构建依赖发行号 `2023-11-03`，该日期不是 Qt 语义版本；本轮未下载该包，因此不把 Qt 精确运行时小版本作为已验证结论。[30 buildspec](https://github.com/obsproject/obs-studio/blob/30.0.0/buildspec.json)

**对当前双进程结构的推断**：纯 C 滤镜如果只链接 libobs，就没有理由仅因 OBS 的 Qt 升级而跟随链接 Qt；独立 Qt 调色台不进入 OBS 进程，可维护自己的 Qt 部署。若将来加入 OBS 内嵌 Qt dock，则需重新验证宿主 Qt/C++ ABI 与运行库，不能套用独立进程结论。

33 另更新 libnsgif 1.0.0，发布说明明确指出这对使用 `libobs/graphics` 中 `gs_image_file` 的插件是破坏性变化；是否影响本插件必须按真实调用点检查，不应推断“所有图形滤镜都破坏”。

## Windows 插件安装目录：33 是分界

官方 2026-09-21 文档与 33 发布说明已确认新结构，先查新位置，成功加载后跳过旧位置同名插件。[开发者目录说明](https://obsproject.com/kb/legacy-plugin-developer-info)、[迁移说明](https://obsproject.com/kb/legacy-plugin-locations)

| 情况 | DLL | 数据 |
|---|---|---|
| 33 新标准 | `%ProgramData%\obs-studio\plugins\yx-grade\yx-grade.dll` | 同目录 `data\*` |
| ProgramData 旧标准 | `%ProgramData%\obs-studio\plugins\yx-grade\bin\64bit\yx-grade.dll` | 插件根目录 `data\*` |
| Program Files 旧标准 | `%ProgramFiles%\obs-studio\obs-plugins\64bit\yx-grade.dll` | `%ProgramFiles%\obs-studio\data\obs-plugins\yx-grade\*` |
| 33 portable 新标准 | `<OBS根>\plugins\yx-grade\yx-grade.dll` | 同目录 `data\*` |

33 继续读取旧路径并显示 Legacy 标记；官方开发者文档明确 Program Files 旧插件从 34 起不再加载，发布说明也把旧位置支持截止指向 34。未来版时间/规则仍需发布时复核。portable 启动忽略 ProgramData；第三方插件不可安装进新的 `core`，那里只加载官方插件。

**安装方案推断**：覆盖 30–33 不能只把 DLL 放到 33 新路径并宣布完成，因为旧宿主未证明识别该新层级。应按宿主版本分别出包/选择目标结构，或设计明确的兼容安装策略，并以同名去重、资源路径、卸载清理和便携模式验证为准。这里没有修改安装器或移动任何现场 DLL。

## 后续可执行验收与本轮证据

重新确认最新稳定版：

```powershell
Invoke-RestMethod https://api.github.com/repos/obsproject/obs-studio/releases/latest |
  Select-Object tag_name,published_at,html_url
```

本轮输出原文：

```json
{"tag_name":"33.0.3","published_at":"2026-11-22T02:06:35Z","html_url":"https://github.com/obsproject/obs-studio/releases/tag/33.0.3"}
```

建议运行矩阵：以 30 SDK 构建的 Release x64 DLL，在 30.0.0、31.x、32.x、33.0.3 分别验证加载日志、参数持久化、视频源实际渲染与退出；33 验证新目录和旧目录的优先级；portable 验证 ProgramData 隔离。**以上运行矩阵、MSVC 跨版本二进制兼容、Qt 精确部署版本均未验证：本轮只做官方资料调研，未安装/启动 OBS、未编译/部署插件。**