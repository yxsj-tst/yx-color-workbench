# PR #4 审阅清单

PR：https://github.com/yxsj-tst/yx-color-workbench/pull/4  
分支：`codex/f05-clean-machine` → `main`  
目的：P4 有条件收口证据 + P5/P6 Gate + P7 批准包与工程基线；**不**自动合并；**不含** S1 产品代码（见 PR #5）。

作者核对基准 tip：曾对 `0cdaddf` / `8b98857` 做卫生检查。独立审查 `PR4-independent-review.md` 对 `8b98857` 判 `changes_requested`（F-1/F-2/F-3 文档不一致）。本轮作者已按意见修正状态框；**须在新 tip 上独立重审**，作者勾选不代替重审。

## 审阅人先读

1. `docs/95-f06-consolidated-signoff.md` §5 与 §7（有条件边界）  
2. `docs/108` / `docs/110` / `docs/114`（P5 范围；α 后阻塞 1–4 已关）  
3. ADR 0007、`docs/113`（预览方向）  
4. `docs/112`（权威检出）  
5. `docs/116` / `docs/117` / `docs/118`（P6）  
6. `docs/119` §7（P7 批准；≠ 客户安装授权）

## 检查项

| # | 检查 | 期望 | 作者核对 2026-12-03 |
|---|---|---|---|
| 1 | 是否宣称 P4 无条件通过 / T2 正式通过 | 否；仅 W1b 有条件 | 通过：docs/95 §5/§7 写有条件；未把 T2 标正式通过 |
| 2 | 是否宣称 P2 真机关闭或产品客户安装 | 否 | 通过：README / docs/119 明确 P2 未关、安装另授权 |
| 3 | `review/runtime-private/` 是否进入 diff | 否 | 通过：`origin/main...HEAD` 0 命中 |
| 4 | 客户/私有素材是否入库 | 否 | 通过：未见 credential/pem/pfx/secret 路径 |
| 5 | F04/F05 代码与 docs 是否同属隔离原型 | 是；非客户交付物 | 通过：仍标隔离原型；P7 产品代码在 PR #5 |
| 6 | ENG merge-preflight 是否被跳过 | 合 main 前仍要走 | **blocked（预期）**：缺结构化签收评论；独立 review=reviewed、QA=pass 已落库，仍须负责人 attestation；`merge_executed=false` |
| 7 | P5/P6/P7 文档状态是否与 tip 一致 | P5 有条件通过；P6 通过；P7 批准 | 独立审查曾 fail（110/116 §0、95 头部过期）；作者已修 §0/状态框，待重审 |
| 8 | 单测：`test_preview_frame_model.py` | 本地可跑通 | 通过：15 OK（2026-12-03） |

```powershell
python -B -m unittest discover -s tools -p test_preview_frame_model.py -v
python -B tools/ci/merge_preflight.py --pr 4
```

预检原文摘要（exit 2）：

```text
status=blocked
blockers=review_attestation_missing, qa_attestation_missing, authorization_attestation_missing
head_sha=0cdaddf982d668b1f56d82b8823cb5011847d9c8
base_sha=9c1ff21eb526d6a631bb7c22bb0802d7cd58b2f5
merge_executed=false
```

## 合并建议

- 本 PR 可作 **main 文档/证据收口** 候选；合入后 PR #5 相对 main 可收缩为 S1 产品三连提交。  
- **不得**因作者勾选或 CI 绿自动合并。须：独立 review + QA 报告入库 → 负责人结构化签收 → `merge_preflight` 返回 `eligible_for_manual_merge` → 再手工合。  
- 若仍嫌过大：可后续拆「仅 Gate 文档」与「F04/F05 运行时」；本次不自动拆支。  
- 作者核对 ≠ 独立 review / QA。
