# P7-UI-S6 review 包

- 任务：`docs/engineering/tasks/P7-UI-S6.md`
- 分支：`codex/p7-ui-s6-obs-texture-producer`
- 范围：`product/yx_cwb_s4p/`、`product/yx_cwb_s4t` SOURCE_CROSSPROC、`product/yx_cwb_ui/{texture_path,bridge,window}.py`、`tools/s4p_*`、tests、任务卡、README、crossproc/OBS 证据摘要。
- 非范围：`contracts/`、`shared_texture_wired=true`、`isolation_pass`、伪造 OBS live。
- 作者验证：`P7-UI-S6-verification.txt`；crossproc 摘要 `docs/engineering/evidence/P7-UI-S6-crossproc-dxgi-summary.json`；OBS 摘要 `docs/engineering/evidence/P7-UI-S6-obs-producer-summary.json`（not_run）。
- 独立 review：changes_requested。`P7-UI-S6-independent-review.md` + `docs/engineering/evidence/P7-UI-S6-review.json`。context `cursor-review.p7-ui-s6-obs-texture-producer.r33`；作者 tip `10c260e`；open_findings=1（B-01：映射 `flags=3`，`decode_publish` 拒绝）。OBS 摘要仍为 not_run，未标产端 pass。
