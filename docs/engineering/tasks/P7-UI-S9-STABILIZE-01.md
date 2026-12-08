# P7-UI-S9-STABILIZE-01 恢复产品测试与 CI 门禁可信度

状态：superseded（验收归并至 `P7-UI-S9-STABILITY-BUNDLE-01`）

> 本卡保留历史设计与作者证据，不再作为独立任务签收。

- 用户/问题与可观察目标：当前 UI-S9 工作树的产品测试因旧版 neutral state 缺少 `curve` 而失败，但 portable CI 仍通过；目标是让所有受支持 schema 的中性状态可判定，并让产品测试成为 CI 必过项。
- 范围与非目标：修复 `neutral_check` 的 v0–v16 兼容；增加版本矩阵回归测试；新增独立 CI product job 并接入总门禁和合并前检查。非目标为新增调色功能、启动 OBS、改变颜色数学、发布、安装或关闭 P2 Gate。
- 产品Gate/授权依据：用户要求按诊断建议直接开始优化；本任务只恢复工程可信度，不改变产品 Gate。
- 风险G0/G1/G2及理由：G1；涉及纯计算兼容判断、产品单测和 CI 配置，不接触运行中 OBS 或客户设备。
- BA/交互/接口设计与异常、状态owner：`neutral_check(state)` 是本轮公开测试接缝；合法 v0–v16 中性状态均返回 `True`，非中性状态保持 `False`。CI product job 独立安装锁定依赖并执行 `product/tests`。
- 冻结契约/兼容/数据/回退影响：不改 `contracts/`、grade_state schema、证据原始字节或运行时数据；回退时可删除 product job及新增测试，但会重新产生门禁盲区。
- AC-01：给定任一受支持 v0–v16 中性状态，当调用 `neutral_check`，则返回 `True` 且不抛异常；验证方法为版本矩阵单测。
- AC-02：给定产品测试失败，当 GitHub CI 运行，则 product job 和 ci-gate 失败；验证方法为 workflow、`JOB_STEPS` 守卫测试及本地全量产品测试。
- AC-03：当前全量产品测试与 portable suite 通过，且不启动 OBS；记录精确命令、结果和未测项。
- 依赖与待拍板项：GitHub hosted runner 首次执行仍需远端验证；本地验证不能替代云端作业实际运行。
- 分支/Issue/PR：`codex/p7-ui-s9-grade-preview`；未创建 Issue/PR，未授权推送。
- 作者测试与原始输出：初始失败为全量产品测试 `KeyError: 'curve'`，且portable未运行产品测试；修复后针对性v0–v16 neutral矩阵通过。独立初审另复现四依赖全部成功时 `check_gate.py` 因仍要求3项而退出1；修复后四成功退出0、三项缺依赖退出1，workflow product/needs守卫通过。最终全量 `python -B -m unittest discover -s product/tests -p "test_*.py"` → `Ran 616 tests in 59.852s`、`OK (skipped=2)`；`python -B tools/ci/run_checks.py --suite portable` → passed，其中CI测试33项通过；`git diff --check`通过。OBS/GPU/设备/安装均未运行。
- 独立review记录/版本/结论：由权威归并任务统一复核。
- QA记录/版本/结论：已归并至 `P7-UI-S9-STABILITY-BUNDLE-01`；本历史子卡不再单独签收。
- 合并/发布授权：pending；本任务不授权合并、发布或安装。
- 未验证项与交接：GitHub product job 的实际 hosted-runner 结果；OBS、GPU、设备、安装均 not_run。
