# P2-REF-DELIVERY-PREMULTIPLY-01 QA

- 版本：QA 对象 tip `a3a481be72e9f72d6c5b3d262edf8a260b175d98`（`a3a481b`；含独立 review 提交）；PR [#68](https://github.com/yxsj-tst/yx-color-workbench/pull/68) 分支 `codex/p2-ref-delivery-premultiply-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU 交付预乘策略 metadata/数值；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-delivery-premultiply-01`（与审查包一致）；review `cursor-review.p2-ref-delivery-premultiply-01.r68`；本 QA `cursor-qa.p2-ref-delivery-premultiply-01.q68`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现逻辑，未 merge，未 attest，未发 GitHub PR 评论，未改 `P2-REF-DELIVERY-PREMULTIPLY-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `66739c9564b988d83bac7c9a03c6c34b7dc850bbf729c58db30725c4e6649a03`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `delivery-premultiply/v0.1`：`prepare_delivery_rgba_v01` / `restore_straight_rgba_v01` 只调 alpha-policy helpers；`limited_pack_carries_alpha=false`；`display_over=false` | 走读 `tools/delivery_premultiply.py` L25-78：`straight` 仅 `apply_color_stage_passthrough_alpha`（L40）；`premultiplied` 仅 `premultiply_rgb`（L51）；`restore_straight_rgba_v01` 仅 `unpremultiply_rgb`（L67）；返回体 `limited_pack_carries_alpha`/`display_over` 恒 false（L48-49、L60-61、L76-77）；`product/tests/test_delivery_premultiply.py` 随 **305** OK unittest | pass |
| AC-02 | 固定 JSON 含 straight/premul/clip/zero-alpha；非法 mode 与负 alpha 拒绝 | 走读 `tests/reference/delivery-premultiply-v0.1.json` 6 向量 + `invalid_vectors`（`bad_mode`→`invalid_delivery_alpha_mode`、`negative_alpha`→`invalid_alpha`）；QA `python -B tools/verify_delivery_premultiply.py` → 6/6、`invalid_delivery_rejections=2`、`max_abs_error=0`（`P2-REF-DELIVERY-PREMULTIPLY-01-qa-verify-run.txt`） | pass |
| AC-03 | portable validator；`product/tests` 绿；docs/README 诚实；stage-trace 登记；无 `contracts/` | `tools/ci/checks.json` 含 `verify_delivery_premultiply.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-DELIVERY-PREMULTIPLY-01-qa-portable-ci-run.txt`，UTF-8 无 `FF FE`、`OBS_runtime_device_delivery=not_run`）；`python -m unittest discover -s product/tests -p test_*.py` → **305** OK（`P2-REF-DELIVERY-PREMULTIPLY-01-qa-unittest-run.txt`）；README L142、`docs/04` L42、`docs/05` 诚实边界（非显示 over、非 OBS、非 P2 Gate）；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | verifier 末行 `stage_status=synthetic_cpu_delivery_premultiply_not_display_over_not_obs_not_p2_gate`；JSON `status`/honesty 不声称 P2 Gate 等；stage-trace 登记 | 走读 `delivery-premultiply-v0.1.json` L3-11 `status`/`honesty`（`p2_gate`、`display_over`、`obs_texture_delivery` false）；`stage-trace-v0.1.json` `delivery_premultiply` 阶段与 `delivery_premultiply_executable` path；QA verify 末行 `stage_status=synthetic_cpu_delivery_premultiply_not_display_over_not_obs_not_p2_gate`；`python -B tools/verify_stage_trace.py` → **23** stages、**17** edges、**17** paths（`P2-REF-DELIVERY-PREMULTIPLY-01-qa-stage-trace-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `a3a481be72e9f72d6c5b3d262edf8a260b175d98`。
  - `python -B tools/verify_delivery_premultiply.py` → 6/6，`invalid_delivery_rejections=2`，`max_abs_error=0`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**305** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py`：23 stages，17 edges，17 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、stage-trace verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读。未声称 OBS 纹理交付、显示 over 合成、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；GitHub Actions workflow；OBS RGBA 交付链与显示合成；P2 Gate 全项（含显示 over 仍待）。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-DELIVERY-PREMULTIPLY-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-DELIVERY-PREMULTIPLY-01-qa-*-run.txt`（UTF-8，非 UTF-16）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU 交付预乘策略在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、显示 over Gate、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。