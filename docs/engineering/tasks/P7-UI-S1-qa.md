# P7-UI-S1 QA

- 版本：作者 tip `6c1f862816c9ef6215b76c93a4fa331fa318de42`；`origin/main`=`bca0890c8c35464b2fae3f258ef93120b1f4313d`。PR #26 OPEN/MERGEABLE。Windows 10.0.26300；Python 3.12.10；PySide6 6.8.1。
- 独立性：`cursor-qa.p7-ui-s1-workbench-shell.q26`；审查 `cursor-review.p7-ui-s1-workbench-shell.r26`；作者 `cursor-author.p7-ui-s1-workbench-shell`。未接 OBS；未改业务规则进控件。
- AC-01：offscreen 窗口测列出 9 阶段并切换到调色面板。pass。
- AC-02：就绪壳旗标下 footer `write_obs=True`；非调色/未确认时 False（bridge 测）。pass。
- AC-03：`requirements-ui.txt` 为 `PySide6==6.8.1`；UI 6 OK。pass。
- AC-04：claims 文案含 isolation_pass=False；portable `OBS_runtime_device_delivery=not_run`；无 contracts。pass。
- 命令：UI 6 OK；全产品 140 OK；portable pass。
- 结论：**QA pass**。可签收合并；不构成 isolation_pass / 预览已通 / 客户安装。
