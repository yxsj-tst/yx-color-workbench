# 测试与QA

| 风险 | 示例 | 作者检查 | 独立QA/验收 |
|---|---|---|---|
| G0 | 文档、任务模板、流程配置 | 链接/配置/本地CI；CI配置另验失败能阻断 | 走查流程、记录真实平台限制 |
| G1 | 不影响画面的纯计算/工具逻辑 | 相关单元/契约/回归；缺陷测试能复现原问题 | 按AC检查边界与结果，不只重跑同一个测试 |
| G2 | 渲染、协议、身份、保存恢复、安装 | 单元/集成/故障回归、构建；隔离OBS版本证据 | 真实宿主/必要设备验证、恢复/回滚与既有状态保护 |

业务范围/冻结契约/发布批准始终由负责人决定。G0无需伪造新单元测试；修改CI门禁则要证明其失败路径不会放行。G2覆盖输入来源/阶段、旁路、中性、跨帧、断线/未知、不重放，具体取任务适用项。

自动检查的唯一清单在`tools/ci/checks.json`。命令：

```powershell
python -B tools/ci/run_checks.py --suite portable
python -B tools/ci/run_checks.py --suite windows
```

portable：跟踪文件安全边界、Python语法/JSON、冻结输入pin、标准/领域契约向量和合成资产。windows：现有unittest加CI守卫测试，包含Win32身份/DPAPI/NTFS行为，无OBS启动。native编译矩阵见workflow和`build_native.ps1`，只证明API头文件兼容与编译。

实机/设备/性能/安装属于独立受控验收；不在共享云runner或客户正在运行的OBS上自动执行。记录OBS/SDK/GPU/驱动/输入、源码/产物SHA、步骤、事先确定的判据、输出及限制；私有原始文件不上GitHub。CI源码/摘要可共享，缺私有数据不能说运行回放通过。

QA记录使用[模板](templates/qa.md)。标记pass/fail/not_run/blocked/not_applicable并说明证据与理由；not_run、blocked不是pass。新增失败测试应针对行为/边界，不追求测试数量或用宽松阈值制造绿色。当前旧代码未建立完整覆盖率/静态分析/性能CI，逐模块引入并记录，不设虚假的全仓覆盖率达标结论。
