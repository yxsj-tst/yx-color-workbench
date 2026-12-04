# P7-A2-OBS-FILL QA

- 版本：作者 tip `e8dbf783e54613d6103732517e5b28cb199c67c5`；`origin/main`=`53ffa87`。PR #25 OPEN/MERGEABLE。Windows 10.0.26300；Python 3.12.10。
- 独立性：`cursor-qa.p7-a2-obs-fill-authorized.q25`；审查 `cursor-review.p7-a2-obs-fill-authorized.r25`；作者 `cursor-author.p7-a2-obs-fill-authorized`。未改产品裁决为假绿；未记 isolation_pass。
- AC-01：复跑导出 `--release-sha 65cdb3fe81ff499bb41b2d7759535917c4eb6da3` → 版本行 `OBS Studio - 30.1.2`；与证据一致。pass。
- AC-02：证据与复跑均为五条 not_run；`isolation_pass=false`。pass。
- AC-03：README 无 isolation_pass 通过宣称。pass。
- AC-04：customer_install_authorized false；无 contracts。pass。
- 命令：134 OK；portable pass，`OBS_runtime_device_delivery=not_run`。
- 结论：**QA pass**。可签收合并；合并后仍不是 §2.1 isolation_pass。
