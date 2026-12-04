# P7-UI-S4 review 包

- 任务：`docs/engineering/tasks/P7-UI-S4.md`
- 分支：`codex/p7-ui-s4-preview-session`
- 范围：`product/yx_cwb_ui/{preview_session,bridge,window,__init__}.py`、`product/tests/test_ui_{preview,bridge,window}.py`、任务卡/验证日志、README 状态行、`P7-UI-S3.md` 合并状态。
- 非范围：共享纹理/GPU、OBS 帧 I/O、`contracts/`、`isolation_pass`。
- 作者验证：`P7-UI-S4-verification.txt`（UI 26 OK；全产品 160 OK；portable pass；含 shell 超时回写、retired token、mode/stage 对齐修复）。
- 独立审查请对照 AC-01..AC-04 与 claims（`preview_session_wired=true` 且 `shared_texture_wired=false`）。
- 审查后写：`P7-UI-S4-independent-review.md` + `docs/engineering/evidence/P7-UI-S4-review.json`。
