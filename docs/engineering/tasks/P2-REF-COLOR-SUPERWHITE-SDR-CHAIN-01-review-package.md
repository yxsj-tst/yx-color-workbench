# P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01 审查包

- 任务：`P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01.md`
- 分支：`codex/p2-ref-color-superwhite-sdr-chain-01`
- PR：https://github.com/yxsj-tst/yx-color-workbench/pull/67
- 实施上下文：`cursor-author.p2-ref-color-superwhite-sdr-chain-01`
- 审查上下文：`cursor-review.p2-ref-color-superwhite-sdr-chain-01.r67`
- tip：审查 `c73c7516838414001669b118061cd7ab3eafe651`

## 审查要点

1. AC-01..AC-04：`color-superwhite-sdr-chain/v0.1` 是否仅编排 `color-superwhite/v0` + `sdr-output-quant-limited/v0.1`；可选并列 Y′CbCr；传播 `policy_path`/`chroma_reduced`/`clipped_flag`。
2. 向量与非法 HLG：6/6 + `negative_channel`；verifier 与 `product/tests/test_color_superwhite_sdr_chain.py` 一致。
3. 诚实表述：**不是**外观 Gate、**不是** OBS 编码/平台交付、**不**关闭 P2 Gate；**不**声称 `isolation_pass` 或 F05。
4. `stage-trace/v0.1` 登记 `color_superwhite_sdr_chain`；portable CI 含新 verifier。
5. 作者 `author-*-run.txt` 须为 UTF-8（非 FF FE）；审查者须独立复跑 verifier / unittest / portable / stage-trace。

## 证据入口

- `tests/reference/color-superwhite-sdr-chain-v0.1.json`
- `python -B tools/verify_color_superwhite_sdr_chain.py`
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`
- `python -B tools/verify_stage_trace.py`
- `docs/engineering/evidence/P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-review.json`
- `docs/engineering/tasks/P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-independent-review.md`