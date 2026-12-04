# P7-UI-S4 预览会话接到 C 区域（S4 consumer，无共享纹理）

状态：merged

- 用户/问题与可观察目标：把 UI C 区预览占位接到 S4 `PreviewSessionConsumer` 会话态（open/reconnect/heartbeat/availability），可测展示 token/status/reason；仍不接真实共享纹理/GPU。
- 范围与非目标：
  - 范围：`product/yx_cwb_ui/preview_session.py`、bridge C_preview、window 会话按钮、UI 单测、README、本任务卡。
  - 非目标：共享纹理/GPU 句柄、独立预览窗口、OBS 宿主帧 I/O、改 `contracts/`、把 `shared_texture_wired`/`isolation_pass` 置真。
- 产品Gate/授权依据：P7-S4；UI-S1/S2/S3；负责人「接 S4 预览会话到 C 区域」。
- 风险：会话 live ≠ 画面已到；claims 必须区分 `preview_session_wired` 与 `shared_texture_wired`。
- BA/交互/接口设计与异常、状态owner：
  - C 区真相来自 S4 consumer；shell 断线时覆盖为 `disconnected`。
  - Open 可注入 demo live header；Reconnect 强制新 token；Heartbeat 刷新 tick；Close 后可再开。
  - 无帧/超时/producer_gone 保持 S4 稳定 reason。
- 冻结契约/兼容/数据/回退影响：不改 `contracts/`。
- AC-01：连接后 Open → C 区 `status=live` 且 token 可见；claims `preview_session_wired=true`、`shared_texture_wired=false`。
- AC-02：断线覆盖 S4 live → `unavailable/disconnected`；超时/无帧/producer_gone reason 稳定。
- AC-03：Reconnect 换新 token；Close 后 unbound 且可再开。
- AC-04：无 `contracts/`；UI 与全产品测试绿。
- 依赖与待拍板项：下一刀见 `P7-UI-S5.md`（纹理门禁 + 本机 DXGI）；OBS 产端另授权。
- 分支/Issue/PR：`codex/p7-ui-s4-preview-session` · https://github.com/yxsj-tst/yx-color-workbench/pull/29
- 作者测试与原始输出：`docs/engineering/tasks/P7-UI-S4-verification.txt`（UI **26** OK；全产品 **160** OK；portable exit 0；含 Bugbot 三项修复）
- 独立review：reviewed（P7-UI-S4-independent-review.md；evidence P7-UI-S4-review.json；cursor-review.p7-ui-s4-preview-session.r29；tip `0497bd9`；open_findings=0）。
- QA记录/版本/结论：QA pass（P7-UI-S4-qa.md；evidence P7-UI-S4-qa.json；cursor-qa.p7-ui-s4-preview-session.q29；UI **26** / 全产品 **160** OK；open_findings=0）。
- 合并/发布授权：已合并 PR #29 → `main`（`2b0b06d`，2026-12-04）；不构成共享纹理/OBS runtime/isolation_pass
- 未验证项与交接：无共享纹理；无 GPU；F01–F05 仍 not_run。
