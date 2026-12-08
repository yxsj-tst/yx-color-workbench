# P7-UI-S9-CANONICAL-STATE-01 UI运行时规范状态入口

状态：superseded（验收归并至 `P7-UI-S9-STABILITY-BUNDLE-01`）

> 本卡保留历史设计与作者证据，不再作为独立任务签收。

- 用户/问题与可观察目标：UI默认、预设加载和重置已使用 v16，但构造器注入旧版合法状态时仍保留旧 schema，迫使后续调用者继续处理版本差异；目标是让 `WorkbenchUiBridge` 始终拥有 v16 状态。
- 范围与非目标：构造器入口使用既有 `upgrade_grade_state`；增加旧状态注入回归测试。非目标为改变颜色数学、删除历史schema、修改备份格式、增加GradePlan或启动OBS。
- 产品Gate/授权依据：用户要求继续按既定优化路线执行；本任务只收紧UI内部状态不变量。
- 风险G0/G1/G2及理由：G1；纯内存状态升级，不接触OBS、GPU、设备或持久化文件。
- BA/交互/接口设计与异常、状态owner：`WorkbenchUiBridge` 是UI状态owner；构造成功后 `grade_snapshot().state.schema` 必须为 v16，revision和既有可迁移语义保持。不可迁移的历史占位LUT继续按既有升级规则拒绝。
- 冻结契约/兼容/数据/回退影响：不改冻结contracts或grade schema；只让构造器与既有 `load_grade_state` 行为一致。
- AC-01：给定合法v0中性状态及revision 7，当构造bridge，则内部状态为v16且revision仍为7；验证方法为公开bridge接口测试。
- AC-02：现有UI grade测试、全量产品测试和portable通过；不启动OBS。
- 依赖与待拍板项：统一GradePlan属于后续任务，本任务不提前引入新接口。
- 分支/Issue/PR：`codex/p7-ui-s9-grade-preview`；未创建Issue/PR，未授权推送。
- 作者测试与原始输出：针对性 `python -B -m unittest product.tests.test_ui_grade -v` → 12 OK；全量 `python -B -m unittest discover -s product/tests -p "test_*.py"` → `Ran 608 tests in 60.176s`、`OK (skipped=2)`；`python -B tools/ci/run_checks.py --suite portable` → passed，CI守卫30 OK。OBS/GPU/设备/安装均未运行。
- 独立review记录/版本/结论：由权威归并任务统一复核。
- QA记录/版本/结论：已归并至 `P7-UI-S9-STABILITY-BUNDLE-01`；本历史子卡不再单独签收。
- 合并/发布授权：pending；不授权合并、发布或安装。
- 未验证项与交接：OBS、GPU、设备、安装均not_run。
