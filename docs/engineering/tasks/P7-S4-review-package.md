# P7-S4 review 包

状态：awaiting_independent_review

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S4.md`
- 精确范围：`product/yx_cwb_s4/`、`product/tests/test_s4_*.py`、`docs/engineering/tasks/P7-S4*`
- 依据：ADR 0007、docs/113、docs/90（F04 语义）、docs/119 §1 S4

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s4_*.py" -v
```

## 审查重点

1. AC-01：128 字节 CWBP 往返；非法 magic/version/size/format/stage/token=0 拒绝。
2. AC-02：心跳超时 / producer_gone → unavailable 稳定 reason。
3. AC-03：令牌不可复用；重连必须新 token。
4. AC-04：`short_edge` 0 保留、越界钳制；宽高 0 或 gpu_handle_key 0 → no_frame。
5. 越界：无 GPU/OBS/窗口 I/O；无 `contracts/` 改动。

## 产出要求

写 `P7-S4-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
