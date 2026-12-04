# P7-UI-S1 review 包

状态：ready_for_independent_review

## 范围

- 原始任务：`docs/engineering/tasks/P7-UI-S1.md`
- 精确范围：`product/yx_cwb_ui/`、`product/tests/test_ui_*.py`、`requirements-ui.txt`、任务卡、README
- 非范围：OBS I/O、共享纹理、S2 实装、客户安装、`contracts/`

## 审查要点

1. 业务规则是否仍在 S3 / bridge，而非散落在 Qt 回调。
2. A–E 与九阶段是否对齐 docs/110；调色控件是否仅为 placeholder。
3. claims / README 是否冒充 isolation_pass 或预览已通。
4. PySide6 是否钉扎；offscreen 测试是否可复现。

## 独立性

写 `P7-UI-S1-independent-review.md`。不代替 QA/合并，更不代替 §2.1 pass。
