# P7-S2 review 包（待独立执行）

状态：**reviewed**（tip `eabb321`；见 `P7-S2-independent-review.md` 修复复核四）。QA / 合并授权仍 pending。

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S2.md`
- 首次审查：`docs/engineering/tasks/P7-S2-independent-review.md`
- 精确范围：`product/yx_cwb_s2/`、`product/tests/test_s2_*.py`、`docs/engineering/tasks/P7-S2*`

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s2_*.py" -v
```

## 复核重点

1. B-1：sat/contrast/WB/gamma/gain/LUT 混合/顺序/负幂是否有金值测例。
2. B-2：softclip 不越出 `[black,white]∩[0,1]`；高/低侧测例。
3. B-3：哈希金值 + 内容敏感性；`-0.0` 规范化。
4. M-2/M-3：非 str profile → ProtocolError；power/gain 上界拒绝。

## 产出要求

追加「## 修复复核」到 `P7-S2-independent-review.md`。不代替 QA 或合并授权。
