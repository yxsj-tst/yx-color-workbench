# P7-UI-S3 UI 提交路径接 S1 写门禁（非 OBS runtime）

状态：in_progress

- 用户/问题与可观察目标：把 UI 调色阶段“提交”接到 S1 命令路径（request/result/isolated_dispatch + write_gate），形成可测提交链；仍不直连 OBS runtime。
- 范围与非目标：
  - 范围：`product/yx_cwb_ui/s1_path.py`、bridge 提交流、grade_panel 提交按钮、window 接线、UI 单测、README、本任务卡。
  - 非目标：真实 OBS 提交落盘确认、共享纹理预览、客户安装、改 `contracts/`、把 `isolation_pass` 置真。
- 产品Gate/授权依据：P7-S1（写门禁/命令编解码/隔离分发）；UI-S1/S2；负责人「S1 写路径」。
- 风险：仅“路径连通”不等于 OBS 生效；必须保留 fail-closed 边界与 claims 约束。
- BA/交互/接口设计与异常、状态owner：
  - 提交请求使用 `set_grade_state`，来源是本地 `grade_state` hash。
  - write_gate 输入来自 S3 shell 状态；非就绪时提交应 rejected（如 disconnected）。
  - 就绪时提交 accepted/pending（S1 语义），但 `obs_connected_runtime=false` 且非客户安装授权。
- AC-01：调色阶段可触发提交；非调色/断线等返回阻塞 reason。
- AC-02：提交路径经过 S1 request/result + write_gate；last_commit 可见且与门禁一致。
- AC-03：claims 不冒充 OBS runtime 已接通；`isolation_pass` 仍 false。
- AC-04：无 `contracts/`；UI 与全产品测试绿。
- 依赖与待拍板项：下一刀接 S4 预览会话与真实 OBS 接口适配。
- 分支/Issue/PR：`codex/p7-ui-s3-write-path`
- 作者测试与原始输出：`docs/engineering/tasks/P7-UI-S3-verification.txt`（UI **13** OK；全产品 **147** OK；portable pass）
- 独立review：reviewed（P7-UI-S3-independent-review.md；evidence P7-UI-S3-review.json；cursor-review.p7-ui-s3-write-path.r28；tip d91e28；open_findings=0）。
- QA记录/版本/结论：QA pass（P7-UI-S3-qa.md；evidence P7-UI-S3-qa.json；cursor-qa.p7-ui-s3-write-path.q28；UI **13** / 全产品 **147** OK；open_findings=0）。
- 合并/发布授权：pending
- 未验证项与交接：非 OBS runtime 提交；F01–F05 仍 not_run；无共享纹理。
