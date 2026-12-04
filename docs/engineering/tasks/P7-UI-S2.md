# P7-UI-S2 调色控件接入 S2 grade_state（docs/110 §5）

状态：in_progress

- 用户/问题与可观察目标：在 UI 调色阶段挂上 S2 `grade_state.v0` 一级/CDL饱和/LUT 强度控件；本地草稿可编辑并更新 content_hash；OBS 提交仍 fail-closed 未接线。
- 范围与非目标：
  - 范围：`product/yx_cwb_ui` bridge/grade_panel/window、UI 单测、本任务卡、README。
  - 非目标：真实 OBS 写滤镜；共享纹理；CDL RGB 三元完整滑条矩阵；客户安装；改 `contracts/`；改 S2 公式。
- 产品Gate/授权依据：ADR 0008；UI-S1；docs/110 §5；负责人「按建议接 S2」。
- 风险：控件只改本地 grade_state；不得宣称 OBS 已提交或 isolation_pass。
- BA/交互/接口设计与异常、状态owner：
  - 仅 `OBS 调色` 阶段可编辑；规则在 bridge，校验走 `validate_grade_state`。
  - `commit_grade_to_obs` 恒抛 `ProtocolError`。
  - claims 增加 `obs_grade_commit_wired=false`。
- AC-01：调色阶段显示 grade panel；非调色隐藏/禁用编辑。
- AC-02：改 exposure 等更新 revision 与 content_hash；reset 回中性。
- AC-03：写门禁允许时仍不能 OBS commit；claims 保持假。
- AC-04：无 `contracts/`；全产品单测绿。
- 依赖与待拍板项：后续接 S1 绑定写路径 / S4 预览。
- 分支/Issue/PR：`codex/p7-ui-s2-grade-controls` · https://github.com/yxsj-tst/yx-color-workbench/pull/27
- 作者测试与原始输出：`docs/engineering/tasks/P7-UI-S2-verification.txt`（UI **11** OK；全产品 **145** OK；portable pass）
- 独立review：reviewed（`P7-UI-S2-independent-review.md`；evidence `P7-UI-S2-review.json`；`cursor-review.p7-ui-s2-grade-controls.r27`；tip `d706392`；`open_findings=0`）。
- QA记录/版本/结论：QA pass（`P7-UI-S2-qa.md`；evidence `P7-UI-S2-qa.json`；`cursor-qa.p7-ui-s2-grade-controls.q27`；145 OK；`open_findings=0`）。
- 合并/发布授权：pending
- 未验证项与交接：无 OBS 提交；F01–F05 仍 not_run；无共享纹理。
