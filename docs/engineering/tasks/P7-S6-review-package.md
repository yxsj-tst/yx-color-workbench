# P7-S6 review 包

状态：awaiting_independent_review

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S6.md`
- 精确范围：`product/yx_cwb_s6/`、`product/tests/test_s6_*.py`、`docs/engineering/tasks/P7-S6*`
- 依据：docs/119 §1 S6、docs/116 §6–§8

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s6_*.py" -v
```

## 审查重点

1. AC-01：OBS major 30/33 supported；其它 unsupported。
2. AC-02：安装计划步骤完整；OBS 运行中拒绝且 `force_kill_obs=false`。
3. AC-03：升级先 `record_restore_point`；运行中拒绝。
4. AC-04：回滚仅允许本机 verified 哈希；未知哈希拒绝。
5. 越界：无真实安装/杀进程/签名；无 `contracts/`；不宣称客户安装授权。

## 产出要求

写 `P7-S6-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
