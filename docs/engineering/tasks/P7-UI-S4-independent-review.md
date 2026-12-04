# P7-UI-S4 review

- 对象：PR #29 https://github.com/yxsj-tst/yx-color-workbench/pull/29，tip `0497bd9`。范围含 `preview_session.py`、bridge C_preview、window 会话按钮、UI 单测、README、任务卡；含 Bugbot 三项修复（被动超时回写 shell、close 保留 retired token、mode/stage 对齐）。
- 独立性：`implementation_context`=`cursor-author.p7-ui-s4-preview-session`；审查 `cursor-review.p7-ui-s4-preview-session.r29`；QA `cursor-qa.p7-ui-s4-preview-session.q29`。
- AC-01：连接后 Open → C 区 live + token；claims `preview_session_wired=true`、`shared_texture_wired=false`。pass。
- AC-02：断线覆盖为 disconnected；超时/无帧/producer_gone reason 稳定；被动超时同步 shell preview。pass。
- AC-03：Reconnect 新 token；Close 后 unbound；retired token 复用拒绝；可再开。pass。
- AC-04：无 `contracts/`；UI 26 / 全产品 160 / portable pass。pass。
- 结论：**reviewed**。不代替 QA/合并，不构成共享纹理或 OBS 帧已接通。
