# P7-UI-S3 review 包

状态：ready_for_independent_review

## 范围

- 原始任务：`docs/engineering/tasks/P7-UI-S3.md`
- 精确范围：`product/yx_cwb_ui/s1_path.py`、bridge 提交路径、提交按钮接线、`test_ui_*.py`、README
- 非范围：真实 OBS runtime、生效读回、共享纹理、contracts

## 审查要点

1. 提交是否走 S1 编解码 + write_gate，而非 UI 侧自造状态。
2. 非就绪门禁是否阻塞，reason 是否与 S1 一致。
3. claims/README 是否避免“OBS 已提交”误导。
4. 是否保持 fail-closed，不把 isolation_pass/customer_install 打开。

## 独立性

写 `P7-UI-S3-independent-review.md`。不代替 QA/合并/§2.1 pass。
