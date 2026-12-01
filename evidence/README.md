# GSB-188-19 谱线卡证据包（LightBench）

本目录是 `/workspace/spectral_card.md` 与 `/workspace/spectral_card.json` 的原始证据与可复跑材料。
所有 150×64 原生帧按任务登记的探测器原码（暗=32、亮脊开灯=185）材料化，并由 LightBench 真实工具
（`screen-row` / `screen-switch` / `slit-ledger`）复读落库；`manifest.json` 记录每个文件 sha256
与 51 项锚点代码校验（全部通过），`audit.txt` 是卡片 JSON ↔ LightBench 库 ↔ 证据文件的 50 项独立审计（全部 PASS）。

## 文件

- `frames/188-card-original-on.png` — 原卡同成像开灯原照：标定 450@行12 列50/86、550@行18 列46/90；
  工作行32 列36/44/92/100；行45 列132 为未滤 800 二级正级隔离控制。
- `frames/188-card-original-off.png` — 原卡同格关灯原照（全栅码 32）。
- `frames/188-card-return-on.png` — 复拍同格开灯原照：各实际亮脊整体右移 2 列
  （标定 52/88、48/92；工作 38/46/94/102）；H=790 滤片下行45 控制窗 131–137 全暗。
- `frames/188-card-return-off.png` — 复拍同格关灯原照（全栅码 32）。
- `frames/188-card-return-leak-on.png` / `...-leak-off.png` — 行45 列133–135 码185 的漏光/正对照材料。
- `frames/188-card-return-hood-on.png` — 行45 控制位独立罩遮住版本（罩边码122、罩体码38）。
- `frames/188-independent-hood-mask.png` — 独立罩/采集掩码（罩影区 0，其余 255，L 模式 150×64）。
- `lightbench-188-19-exchange.zip` — LightBench 交换包（6 捕获 / 16 结果 / 评审，sha 见 `card/workflow_record.json`），
  已通过 `POST /api/exchange/verify` 与 `verify_exchange`，并恢复到 `/workspace/data_restored`。
- `manifest.json` — 证据文件清单、sha256、51 项锚点校验。
- `audit.txt` — 最终独立审计结果（50/50 PASS）。
- `scripts/` — 可复跑流水线：`build_frames.py`（造帧+锚点校验）→ `analyze.py`（共同标定/LP 相容包络/滤片方案）
  → `run_workflow.py`（导入 LightBench、跑 16 条发现、4 条 spot、3 条 verified、重开复现、交换/恢复）
  → `write_card.py`（生成 `/workspace/spectral_card.{json,md}`）→ `audit.py`（独立审计）。
  规范脚本副本同时保存在 `/home/node/lb188/scripts/`。

## LightBench 状态

- 数据根：`/workspace/data`（sqlite + 内容寻址 blobs）；恢复根：`/workspace/data_restored`。
- Survey id：`6d55e1006f02477bb9c5a2a44bd0437a`（标题含 GSB-188-19 · 滤片高端790nm）。
- 16 条保存结果 R0–R15；R11（回照双边工作脊）、R12（行45 挡控）、R15（台账引导复拍）状态 `verified`（reviewer `LB-188-19`）。
- Web：`LIGHTBENCH_DATA=/workspace/data LIGHTBENCH_PORT=8271 python3 -m lightbench.web` → http://127.0.0.1:8271/
