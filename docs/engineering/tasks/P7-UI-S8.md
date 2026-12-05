# P7-UI-S8 OBS 30/33 双端 S4P→UI live E2E

状态：ready_for_review

- 用户/问题与可观察目标：UI-S7 仅复跑 OBS 30；本刀在 portable 30 与 33 上各跑一遍 S4P producer + UI live consume，形成双端诚实摘要。`isolation_pass` 仍 false；不宣称 F01–F05 / 客户安装。
- 范围与非目标：
  - 范围：双端编排 runner、证据摘要、任务卡/README；沿用 UI-S7 Qt scrub / claims 语义。
  - 非目标：改 `contracts/`、签名/客户安装、把 `isolation_pass` 标真、F01–F05 关闭。
- 产品Gate/授权依据：ADR 0007；UI-S7 交接（OBS 33 未跑）；负责人「按你建议的来」；README 下一优先真机 E2E。
- 风险：OBS 33 插件部署路径与 30 不同；Actions 私有仓仍可能因计费秒挂（合入前可临时 Public，另确认）。
- AC-01：OBS 30 producer + UI live 均 pass；claims `shared_texture_obs_producer`/`shared_texture_wired` true，`isolation_pass` false。
- AC-02：OBS 33 producer + UI live 均 pass；同上 claims 约束。
- AC-03：双端编排摘要诚实记录两版本结果；任一侧 fail 则总 status 不为 pass。
- AC-04：无 `contracts/`；产品单测绿；stand-in crossproc 回归仍 pass。
- 分支/Issue/PR：`codex/p7-ui-s8-dual-obs-e2e` · https://github.com/yxsj-tst/yx-color-workbench/pull/37
- 作者测试与原始输出：见 `P7-UI-S8-verification.txt`；双端摘要 `P7-UI-S8-dual-e2e-summary.json`（30/33 均 pass；isolation_pass=false）
- 独立review：reviewed（P7-UI-S8-independent-review.md；evidence P7-UI-S8-review.json；cursor-review.p7-ui-s8-dual-obs-e2e.r37；open_findings=0；tip `e12be8b`）。
- QA记录/版本/结论：QA pass（P7-UI-S8-qa.md；evidence P7-UI-S8-qa.json；cursor-qa.p7-ui-s8-dual-obs-e2e.q37；open_findings=0）。
- 合并/发布授权：未授权
- 未验证项与交接：F01–F05；客户安装；签名。
