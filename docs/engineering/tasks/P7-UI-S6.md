# P7-UI-S6 跨进程 DXGI + OBS 共享纹理产端探针

状态：in_progress（独立 review reviewed；QA pass；合并未授权）

- 用户/问题与可观察目标：在 UI-S5 门禁之上落地跨进程 CWBP+DXGI 共享句柄通路，并提供 OBS 模块探针源码/构建；C 区可消费跨进程像素。OBS 隔离实机加载本刀未跑通，不得标 `shared_texture_wired` / `obs_producer` live。
- 范围与非目标：
  - 范围：`product/yx_cwb_s4p/`、S4T `SOURCE_CROSSPROC`、UI texture/bridge/window、crossproc producer/consumer 工具、OBS 模块源与构建脚本、隔离 runner、单测、任务卡/README、本机证据摘要。
  - 非目标：`shared_texture_wired=true`、`isolation_pass`、改 `contracts/`、客户安装/签名、F01–F05 关闭。
- 产品Gate/授权依据：ADR 0007；docs/113；负责人「按你建议的来」续 UI-S5→OBS 产端刀。
- 风险：跨进程 NT handle 须 DuplicateHandle；OBS 模块已编译但本机 portable 加载未进入 `obs_module_load`（记 not_run）；claims 必须拆分 crossproc / obs_producer / wired。
- BA/交互/接口设计与异常、状态owner：
  - S4P publish 协议 encode/decode（无 GPU）。
  - Crossproc stand-in：NT shared handle + CWBP mapping；consumer DuplicateHandle(producer_pid)。
  - C 区「Crossproc DXGI」按钮；claims `shared_texture_crossproc` / `shared_texture_obs_producer` / `shared_texture_wired=false`。
  - OBS 模块：`YX_S4P_ISOLATED=1` 才激活；GetProcAddress 解析 OBS 符号。
- AC-01：S4P 协议单测绿；无 GPU。
- AC-02：本机 crossproc producer+consumer exit 0 + marker_ok；摘要 `P7-UI-S6-crossproc-dxgi-summary.json`。
- AC-03：C 区可绑定 crossproc 像素；claims crossproc 随探针、obs_producer/wired 保持 false（除非另有 live OBS 证据）。
- AC-04：OBS 模块可编译；隔离 runner 诚实记录 not_run/pass；无 `contracts/`。
- 依赖与待拍板项：下一刀修复 portable OBS 模块加载并做 UI live 消费后才可标 `shared_texture_wired`。
- 分支/Issue/PR：`codex/p7-ui-s6-obs-texture-producer` · https://github.com/yxsj-tst/yx-color-workbench/pull/33 · QA 对象 tip `4333b22`（审查关闭 `a5c1bb5`；修复 `948b36b`）
- 作者测试与原始输出：见 `P7-UI-S6-verification.txt`（产品 **175** OK；crossproc pass 且 `cwbp_decode_ok`；OBS not_run）
- 独立review：reviewed（P7-UI-S6-independent-review.md；evidence P7-UI-S6-review.json；cursor-review.p7-ui-s6-obs-texture-producer.r33；tip `948b36b`；B-01 关闭；open_findings=0）。不构成 OBS 产端 / shared_texture_wired / isolation_pass
- QA记录/版本/结论：QA pass（P7-UI-S6-qa.md；evidence P7-UI-S6-qa.json；cursor-qa.p7-ui-s6-obs-texture-producer.q33；tip `4333b22`；crossproc exit 0 且 cwbp_decode_ok / flags=1 / short_edge=0 / marker_ok；全产品 **175** OK；OBS 摘要 not_run；open_findings=0）。不构成 OBS 产端 / shared_texture_wired / isolation_pass。
- 合并/发布授权：未授权；作者完成后保持待审，不自动合并
- 未验证项与交接：OBS 隔离 `module_ready=false`（not_run）；F01–F05 仍 not_run；`isolation_pass` 仍 false。
