# P7-UI-S2 review 包

状态：ready_for_independent_review

## 范围

- 原始任务：`docs/engineering/tasks/P7-UI-S2.md`
- 精确范围：UI bridge grade API、`grade_panel.py`、window 接线、UI 单测、README
- 非范围：OBS I/O、共享纹理、contracts、S2 公式改写

## 审查要点

1. 编辑是否只在调色阶段；是否经 `validate_grade_state`。
2. OBS commit 是否 fail-closed。
3. claims / README 是否冒充已提交 OBS 或 isolation_pass。
4. Qt 回调是否只调 bridge。

## 独立性

写 `P7-UI-S2-independent-review.md`。不代替 QA/合并/§2.1 pass。
