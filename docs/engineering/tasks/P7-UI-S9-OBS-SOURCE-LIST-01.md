# P7-UI-S9-OBS-SOURCE-LIST-01 OBS 源列表与自动 LUT 滤镜

状态：review（实现与隔离实测完成；PR 待建；独立 review/QA 待执行）

- 用户/问题与可观察目标：试用版“连接 / 刷新 OBS”只列带 OBS 内置「应用 LUT」（`clut_filter`）的源；案例机 OBS 的 6 个源没有该滤镜（源上只有 `yx_grade_filter`、JYYS 桥接或无色校正），界面因此显示 0 个目标，看起来像没连上。目标：列出 OBS 里全部源；推送时若源没有 `clut_filter`，自动创建一个再写入 LUT；已有滤镜时沿用，不重复创建。
- 范围与非目标：`product/yx_cwb_ui/obs_push.py`（probe 增加 `sources`、push 支持自动建滤镜）、`product/yx_cwb_ui/grade_preview.py`（目标下拉/状态/选中保存）、对应测试；隔离便携 OBS 30 实测。非目标：不驱动 `yx_grade_filter`/JYYS 桥接滤镜；不改冻结 `contracts/`；不改颜色数学；不做客户安装或签名。
- 产品 Gate/授权依据：负责人 2026-12-09 明确选择“列全部源 + 推送时自动加 LUT 滤镜”；本任务只改 OBS 连接与滤镜创建路径，不推进 P2/P4/P7 产品 Gate。
- 风险G0/G1/G2及理由：G2（写 OBS 场景：创建滤镜、改滤镜设置）。缓解：只在负责人选中的源上操作；已有 `clut_filter` 优先复用；新建名称冲突加序号；失败保持原状态并显示原因；隔离便携 OBS 验证，不在客户/在播 OBS 上自动测试。
- BA/设计/owner：`probe_obs` 返回 `sources`（源名、kind、已有 LUT 滤镜、启用状态）并保留 `targets`；`push_lut_to_obs(create_filter=True)` 在指定源无 `clut_filter` 时用 `CreateSourceFilter(filterKind="clut_filter", filterSettings={image_path, clut_amount:1.0})` 新建；UI 目标下拉写 `源 / 滤镜` 或 `源 · 推送时新建「应用 LUT」`；选中项持久化 source/filter（filter 可为空）。
- 兼容/回退：未指定 `source_name` 的旧调用保持“只找现有 `clut_filter`、绝不新建”；`probe_obs` 的 `targets` 字段保留；无 UI 时可传 `create_filter=False` 恢复旧行为。回退为还原这两个源文件。
- AC-01：`probe_obs` 返回全部源（含无 LUT 的源），每个源带 `filter`（无则空串）和 `enabled`；`targets` 仍只含已有 `clut_filter` 的源，旧消费方不受影响。
- AC-02：指定源且无 `clut_filter` 时，推送自动创建 `clut_filter` 并写入 `image_path`/`clut_amount=1.0`，返回 `created=true`；第二次推送复用同一滤镜，不再新建；同名非 LUT 滤镜存在时新名称加序号。
- AC-03：UI 目标下拉列出全部源，无 LUT 的项显示“推送时新建「应用 LUT」”，状态栏显示源数与已有 LUT 数；未指定源或 `create_filter=False` 时保持旧错误，不写 OBS。
- AC-04：隔离便携 OBS 30 实测：对无滤镜源推送会自动建滤镜并改变画面；`targets` 可查到该滤镜；推送后 `global.ini` 还原、OBS 退出。
- 分支/Issue/PR：`codex/p7-ui-s9-obs-source-list`；不新建 Issue。
- 作者测试与原始输出：产品测试 `python -B -m unittest discover -s product/tests -p "test_*.py"` → 624 tests OK（含新增 6 项源列表/自动建滤镜用例）；定向 `test_ui_obs_push` + `test_ui_grade_preview` → 64 tests OK；portable 通过。隔离便携 OBS 30.0.0 实机：`review/runtime-private/yx-cwb-preview-b82faee/venv/Scripts/python.exe -B tools/run_obs_source_list_case.py` → `status=pass`；对无滤镜图像源首次推送 `created=true`、新建 `YX 调色 LUT`（`clut_filter`，`image_path`/`clut_amount=1.0`），截图前后 `max_diff=204`、`mean_diff=109.9224`、57600/57600 像素变化；第二次推送 `created=false`（复用）；`targets` 可查到该滤镜；`global.ini` 已还原；摘要 `review/runtime-private/obs-source-list/9836b81b/summary.json`（前置运行 `b04810f1` 同为 pass）。运行中的用户 OBS 未被触碰（隔离宿主独立端口 4466）。
- 独立review记录/版本/结论：待执行并回填。
- QA记录/版本/结论：待执行并回填。
- 远端CI记录：PR 建后由 pull_request run 覆盖；未通过前保持待审。
- 合并/发布授权：pending；不授权推送、合并、发布或客户安装。
- 未验证项与交接：未在客户播出的 OBS 上运行；`yx_grade_filter`/JYYS 桥接滤镜不驱动；真实相机、采集卡、4K60、HDR 与客户安装仍 not_run。
