# P7-S4 review 包

状态：reviewed（tip `8597371`）；下一步独立 QA

## 给独立 QA

- 原始任务：`docs/engineering/tasks/P7-S4.md`
- 独立审查：`docs/engineering/tasks/P7-S4-independent-review.md`（结论 **reviewed**）
- 审查证据草稿：`docs/engineering/evidence/P7-S4-review.json`
- 精确范围：`product/yx_cwb_s4/`、`product/tests/test_s4_*.py`、`docs/engineering/tasks/P7-S4*`、`docs/engineering/evidence/P7-S4-*`
- tip：以当时 `git rev-parse HEAD` 为准（推送审查记录后 tip 会再前进；产品树相对 `8597371`）

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s4_*.py" -v
python -B -m unittest discover -s product/tests -p "test_*.py" -v
python -B tools/ci/run_checks.py --suite portable
git diff --check origin/main...HEAD
```

## 产出要求

写 `docs/engineering/tasks/P7-S4-qa.md` 与 `docs/engineering/evidence/P7-S4-qa.json`。结论 `pass` 或 `fail`。不代替合并授权；不启动 OBS/GPU/UI；不 push/merge。
