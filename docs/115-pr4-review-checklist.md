# PR #4 审阅清单

PR：https://github.com/yxsj-tst/yx-color-workbench/pull/4  
分支：`codex/f05-clean-machine` → `main`  
目的：有条件 P4 收口证据 + P5 规划文档；**不**自动合并。

## 审阅人先读

1. `docs/95-f06-consolidated-signoff.md` §5 与 §7（有条件边界）  
2. `docs/108` / `docs/110` / `docs/114`（P5 范围与走查阻塞）  
3. ADR 0007、`docs/113`（预览方向）  
4. `docs/112`（权威检出）

## 检查项

| # | 检查 | 期望 | 审阅记录 |
|---|---|---|---|
| 1 | 是否宣称 P4 无条件通过 / T2 正式通过 | 否；仅 W1b 有条件 | |
| 2 | 是否宣称 P2 真机关闭或产品发布 | 否 | |
| 3 | `review/runtime-private/` 是否进入 diff | 否 | |
| 4 | 客户/私有素材是否入库 | 否 | |
| 5 | F04/F05 代码与 docs 是否同属隔离原型 | 是；非 P7 产品 | |
| 6 | ENG-001/002 与 merge-preflight 是否被本 PR「跳过」 | 合 main 前仍要走 preflight | |
| 7 | P5 Gate 是否被本 PR 写成已通过 | 否；docs/114 仍有阻塞 | |
| 8 | 单测：`test_preview_frame_model.py` | 本地可跑通 | |

```powershell
python -B -m unittest discover -s tools -p test_preview_frame_model.py
```

## 合并建议

- **可以继续挂着 PR 做审阅**，但在 docs/114 阻塞关闭或路径 β 收窄之前，**不建议**把「P5 已关」写进发布说明。  
- 若 PR 过大难审：可后续拆「仅文档签收包」与「F04/F05 运行时」两枚 PR（需另开分支，本次不自动拆）。  
- 合并动作仅在负责人授权 + merge-preflight `eligible_for_manual_merge` 后手动进行。
