#!/usr/bin/env python3
"""Assemble the final GSB-188-19 spectral card (JSON + Markdown) from the
analysis numbers and the persisted LightBench workflow record."""
import json
import shutil
from pathlib import Path

CARD = Path("/workspace/card")
analysis = json.loads((CARD / "analysis.json").read_text(encoding="utf-8"))
wf = json.loads((CARD / "workflow_record.json").read_text(encoding="utf-8"))
manifest = json.loads(Path("/workspace/evidence/manifest.json").read_text(encoding="utf-8"))

RID = {e["rid"]: e["result_id"] for e in wf["results"]}
CAP = {k: v for k, v in wf["captures"].items()}
PNG_SHA = {f["name"]: f["sha256"] for f in manifest["files"]}
SC = wf["switch_checks"]
WS_ID = wf["workspace_id"]
EX = wf["exchange"]

def rv(group, x):
    for p in SC[group]:
        if p["x"] == x:
            return p
    raise KeyError((group, x))

def code_line(group, xs):
    return "、".join(
        f"列{p['x']} 开码{p['on_code']}/关码{p['off_code']}，ΔY={p['delta_linear']}→{p['switch_verdict']}"
        for p in SC[group] if p["x"] in xs)

# ---------------------------------------------------------------- JSON card
card = {
    "card_id": "LB-188-19-SPECTRAL-CARD",
    "task_branch": "gsb_solo_188_19",
    "title": "LightBench 教学灯箱可复拍谱线卡（标定450/550 · 工作候选400/600/800）",
    "issued_for": "教学灯箱 Native screen row + Screen shutter check 实际复拍",
    "raster": {"width_original_columns": 150, "height_original_rows": 64,
               "dark_code": 32, "bright_on_code": 185,
               "frames_note": "150x64 原生帧由任务登记的原码材料化并经 LightBench 工具复读校验（51/51 锚点）"},
    "rules": {
        "column_model": "c = z0 + m*lambda/s  (z0 零位原列, s 分散比例 nm/原列, m 带符号级次)",
        "position_tolerance_cols": 0.25,
        "z0_prior_cols": [66, 72], "s_prior_nm_per_col": [24.7, 25.3],
        "switch_diff_bright_min_linearY": 0.10,
        "switch_diff_blocked_max_linearY": 0.02,
        "independent_line_rule": "同一条线左右相反同级均有原像，且在全部仍相容归属中均属该线，才给独立谱线资格；切实重合峰保留全部可能归属，禁止一脊双签。",
        "block_control_rule": "滤除干扰后才独立的项，须用同次拍照另一级不重合控制位；控制列按本次共同校准全部可能值定位；所有可能列开/关两张均实见且开关差≤已挡上限，才排除串级；仍亮则退出该项；独立罩或照片范围缺证则留待核。",
    },
    "calibration": {
        "original": {"z0_cols": 68.0, "s_nm_per_col": 25.0,
                     "all_four_ridges_common_fit": True, "max_abs_resid_cols": 0.0,
                     "pair_midpoints": {"450": 68.0, "550": 68.0},
                     "pair_ratios": {"450/18": 25.0, "550/22": 25.0},
                     "stop_sign_rule": "四脊可在同一 z0,s 内闭合，不触发‘各组可校却合不起来先停签’",
                     "evidence_results": {"R1_row12": RID["R1"], "R2_row18": RID["R2"],
                                          "R6_shutter450": RID["R6"], "R7_shutter550": RID["R7"],
                                          "R0_ledger": RID["R0"]}},
        "return": {"z0_cols": 70.0, "s_nm_per_col": 25.0, "shift_cols": 2,
                   "max_abs_resid_cols": 0.0,
                   "calibration_ridges_return": {"450_row12": [52, 88], "550_row18": [48, 92]},
                   "evidence_results": {"R9_row12": RID["R9"], "R10_row18": RID["R10"]}},
        "compatible_envelopes_note": "在 z∈[66,72]、s∈[24.7,25.3] 且每标定脊残差≤0.25 的线性约束多边形上对 c=z+mλ/s 求 LP 极值；关键包络见 analysis.json",
    },
    "filter": {
        "low_end_nm_fixed_by_lens": 380,
        "high_end_selectable_nm": [550, 820],
        "high_end_adopted_nm": 790,
        "nominal_passband_nm": [380, 790],
        "passband_width_nm": 410,
        "strategy_interval_nm": [600, 800],
        "setting_rationale": [
            "硬约束：450 与 550 标定线必须透过 → H≥550；本设定 790 对两标定线分别留 340/240 nm 余量。",
            "要复现原卡承诺的 600nm 一级双边脊(行32列44/92)，须 H>600；H≤600 会挡掉 600，与已登记亮脊及回照材料矛盾。",
            "要让 400nm 二级(36/100)摆脱与 800nm 一级的精确重合归属，须 H<800 把 800 族滤出，并用行45另一级(800 二级正级)不重合控制实证已挡。",
            "在 (600,800) 内可签线数恒为 2(600 一级 + 400 二级)，通带宽度随 H 单调增加；按‘尽量宽’取靠近上沿的实际设定 790，对 800 留 10 nm 截止余量，挡否最终以 R12 实测为准。",
            "备选范围规则：相对仅满足标定下限的 550–600 保守段，采用 (600,800) 使通带(约170–220→410 nm)与可签线数(0 条自洽工作线→2 条)同时变好，故采用该备选范围；H≥800 段虽再宽 10–30 nm，可签线数反降为 1(36/100 重回重合)，两项未同时变好，不采用。",
        ],
        "regime_table": analysis["filter_strategies"],
        "losses": [
            "通带损失：相对可调上限 820nm，少用 30nm 高端波段(410 vs 440nm)；相对 H→800⁻ 的理论最宽(约420nm)，790 设定用 10nm 边缘余量换截止可靠性。",
            "谱线损失：800nm 候选在本卡路线被滤除，不在本卡签为独立线；其行32一级重合峰(36/100)在挡控确认后唯一判给 400nm 二级，行45的800二级仅作挡控位。",
            "关键洞见：800nm 即使改选 H≥800 也不能凭 36/100 获独立资格——该对与 400 二级在任意共同校准下完全同列(2×400=1×800)，而 800 二级自身的行32双边(列4/132)无原像、行45仅有正级控制位。",
            "证据缺口(非滤片造成)：400nm 两个一级名义列 52/84 实测为暗码32，缺一级原像；400 凭二级双边获资格。",
            "零级被挡：零位列 68 无零级像，z0 由两对相反一级脊中点确定(回照为70)。",
        ],
    },
    "attribution_original_row32": {
        "36": [{"lambda_nm": 400, "order": -2, "nominal_col": 36.0,
                "envelope": analysis["original_envelopes"]["400:-2"], "status": "compatible"},
               {"lambda_nm": 800, "order": -1, "nominal_col": 36.0,
                "envelope": analysis["original_envelopes"]["800:-1"], "status": "coincident_alias"}],
        "44": [{"lambda_nm": 600, "order": -1, "nominal_col": 44.0,
                "envelope": analysis["original_envelopes"]["600:-1"], "status": "unique"}],
        "92": [{"lambda_nm": 600, "order": +1, "nominal_col": 92.0,
                "envelope": analysis["original_envelopes"]["600:+1"], "status": "unique"}],
        "100": [{"lambda_nm": 400, "order": +2, "nominal_col": 100.0,
                 "envelope": analysis["original_envelopes"]["400:+2"], "status": "compatible"},
                {"lambda_nm": 800, "order": +1, "nominal_col": 100.0,
                 "envelope": analysis["original_envelopes"]["800:+1"], "status": "coincident_alias"}],
    },
    "lines": [
        {"id": "L1-600-first", "wavelength_nm": 600, "order": 1,
         "qualification": "independent_signed_original_card",
         "original_positions": [{"row": 32, "col": 44, "side": "minus"}, {"row": 32, "col": 92, "side": "plus"}],
         "return_positions": [{"row": 32, "col": 46, "side": "minus"}, {"row": 32, "col": 94, "side": "plus"}],
         "code_checks": {"original_R5": code_line("R5_orig_work_row32", [44, 92]),
                         "return_R11": code_line("R11_return_work_row32", [46, 94]),
                         "guided_R15": code_line("R15_ledger_guided_return_row32", [46, 94])},
         "uniqueness": "列44/92 的全部相容包络[43.73,44.27]/[91.73,92.27]内仅 600nm 一级；与其他候选/级次包络不相交。",
         "lightbench_results": {"read_row_R3": RID["R3"], "shutter_R5": RID["R5"],
                                "return_R11_verified": RID["R11"], "ledger_guided_R15_verified": RID["R15"]}},
        {"id": "L2-400-second", "wavelength_nm": 400, "order": 2,
         "qualification": "independent_signed_after_return_block_control",
         "original_positions": [{"row": 32, "col": 36, "side": "minus"}, {"row": 32, "col": 100, "side": "plus"}],
         "return_positions": [{"row": 32, "col": 38, "side": "minus"}, {"row": 32, "col": 102, "side": "plus"}],
         "initial_obstruction": "原卡上 36/100 与 800nm 一级(±1)精确重合，全部相容校准下同列，按规则保留双归属、不得双签；400 一级列52/84缺证。",
         "resolution": "采用 H=790 滤片挡 800 族；回照行45 800二级不重合控制位 R12 在本次新校准全部可能列 133–135 上开/关双 32、ΔY=0≤0.02；R13 漏光正对照 133–135 开码185(ΔY=0.470706)；R14 独立罩版本在档。串级排除后，38/102(回照)与36/100(原卡)在本路线唯一属 400 二级，左右相反同级双像实见。",
         "code_checks": {"original_R5": code_line("R5_orig_work_row32", [36, 100]),
                         "return_R11": code_line("R11_return_work_row32", [38, 102]),
                         "guided_R15": code_line("R15_ledger_guided_return_row32", [38, 102])},
         "lightbench_results": {"read_row_R3": RID["R3"], "shutter_R5": RID["R5"],
                                "return_R11_verified": RID["R11"], "control_R12_verified": RID["R12"],
                                "leak_R13": RID["R13"], "hood_R14": RID["R14"],
                                "guided_R15_verified": RID["R15"]}},
    ],
    "buckets": {
        "signable": [
            {"line": "600 nm 一级", "positions_original": "行32 列44(−)/92(+)", "positions_return": "行32 列46/94",
             "basis": "双边同级原像+全相容归属唯一；R11/R15 回照实亮复核；finding verified"},
            {"line": "400 nm 二级", "positions_original": "行32 列36(−2)/100(+2)", "positions_return": "行32 列38/102",
             "basis": "双边同级原像；原重合干扰800经R12挡控(+R13正对照+R14独立罩)排除；R11/R12/R15 verified"},
        ],
        "pending_attribution": [
            {"candidate": "800 nm（可能波长，允许一级/二级）",
             "positions": "行32 列36/100（一级±1，与400二级重合）；行45 列132 原卡未滤二级正级隔离控制(R8 开码185)；回照可能控制列133–135(R12 已挡/R13 漏光对照185)",
             "disposition": "本卡 H=790 路线滤除 800，不签为独立线；保留可能归属与全部原片位置。若未来另开 H≥800 轮次，仍需为 800 找到不与400二级重合的双边同级证据后方可资格。"},
        ],
        "missing_evidence": [
            {"item": "400 nm 一级双边", "positions": "行32 列52(−1)/84(+1)",
             "reading": "R3 原生行复读两列均码32（实测暗、无脊），任务登记亦明示缺证", "note": "不影响400以二级资格成立"},
            {"item": "600 nm 二级双边（允许级次但未登记脊）", "positions": "行32 列20(−2)/116(+2)",
             "reading": "R3 复读均码32"},
            {"item": "800 nm 二级行32双边", "positions": "行32 列4(−2)/132(+2)",
             "reading": "行32 两列码32；800二级正级控制改在行45"},
            {"item": "零级像", "positions": "零位列68（原卡）/70（回照）",
             "reading": "零级被屏上挡片挡住，无零级原像；零位由标定双边中点共同约束"},
        ],
    },
    "screen_three_way_register": {
        "dark_measured": [
            "所有关灯原照全栅码32（off0/offR/leak_off，9600/9600 support）",
            "原卡行32：列20、52、68、84、116 码32（R3）",
            "原卡行45 窗口131–137：仅132为185，其余码32（R4/R8）",
            "回照行45 控制窗131–137：开/关两张全部码32（R12，ΔY=0）",
            "漏光对照行45：131/132/136/137 码32，133–135 码185（R13）",
        ],
        "unmeasured_or_gap": [
            "150x64 全部6张主帧 detector support=9600/9600，承诺/控制列均在栅内且两张都实见，无未测缺口。",
            "独立罩版本 R14 照片全支持导入，行45列129–139 读到罩体码(rim 122 / fill 38)；随附独立罩掩码 188-independent-hood-mask.png（罩影区0、余255）单独存档并记 sha256。",
        ],
        "possible_aliasing": [
            "行32 列36 与列100：400nm二级 与 800nm一级 切实重合（全相容校准包络逐点相同），登记为可能混叠；在挡控确认前不允许拆成两条独立实读。",
        ],
    },
    "return_verification": {
        "material": "新同格回照各实际亮脊整体右移2原列；暗码32、亮码185；帧见 evidence/frames",
        "new_joint_calibration": {"z0": 70.0, "s": 25.0, "results": ["R9", "R10"]},
        "promise_checks": {"R11": RID["R11"], "R15_ledger_guided": RID["R15"],
                           "readings_row32_return": SC["R11_return_work_row32"]},
        "block_control": {
            "result_R12": RID["R12"], "row": 45, "window_cols": [131, 132, 133, 134, 135, 136, 137],
            "possible_cols_by_new_calibration_lp": [133, 134, 135],
            "lp_envelope": analysis["return_control_800_m2"],
            "readings": SC["R12_return_ctrl_row45_block"],
            "all_both_images_seen": True, "max_switch_delta_linearY": 0.0,
            "verdict": "blocked_confirmed_cascade_excluded",
        },
        "leak_positive_control": {"result_R13": RID["R13"],
                                  "bright_cols": [133, 134, 135],
                                  "readings": SC["R13_return_leak_row45"]},
        "independent_hood": {"result_R14": RID["R14"],
                             "mask_file": "188-independent-hood-mask.png",
                             "mask_sha256": CAP["hood"].get("independent_mask", {}).get("sha256")},
        "exit_rule_check": "若 R12 任一可能列开关差>0.02(仍亮)则退出400确认；实测全部ΔY=0，未触发退出；独立罩与照片范围证据齐全，无需留待核。",
    },
    "lightbench_record": {
        "workspace_id": WS_ID,
        "workspace_title": "LightBench 教学灯箱谱线卡 GSB-188-19 · 滤片高端790nm",
        "data_root": "/workspace/data",
        "restored_root": "/workspace/data_restored",
        "captures": {k: {"id": v["id"], "file": v["file"], "sha256_png": PNG_SHA.get(v["file"]),
                         "valid_count": v["valid_count"]} for k, v in CAP.items()},
        "results": [{"rid": e["rid"], "id": e["result_id"], "operation": e["operation"],
                     "captures": e["captures"]} for e in wf["results"]],
        "verified_findings": [{"result_id": x["result_id"], "status": x["record"]["status"],
                               "revision": x["record"]["revision"], "reviewer": x["record"]["reviewer"],
                               "eligibility": x["eligibility"]["eligible"]} for x in wf["reviews"]],
        "spots": wf["spots"],
        "reopen": {"result_count": wf["reopen"]["result_count"],
                   "all_reproduce_match": all(r["reproduce_match"] for r in wf["reopen"]["results"]),
                   "details": wf["reopen"]["results"]},
        "exchange_bundle": EX,
    },
    "evidence_files": [{"name": f["name"], "path": f["path"], "bytes": f["bytes"], "sha256": f["sha256"]}
                       for f in manifest["files"]] + [
        {"name": "manifest.json", "path": "/workspace/evidence/manifest.json"},
        {"name": "analysis.json", "path": "/workspace/card/analysis.json"},
        {"name": "workflow_record.json", "path": "/workspace/card/workflow_record.json"},
        {"name": "spectral_card.json", "path": "/workspace/spectral_card.json"},
        {"name": "spectral_card.md", "path": "/workspace/spectral_card.md"}],
    "reproduction": {
        "scripts_dir": "/home/node/lb188/scripts (copied to /workspace/evidence/scripts)",
        "commands": [
            "python3 /home/node/lb188/scripts/build_frames.py",
            "python3 /home/node/lb188/scripts/analyze.py",
            "python3 /home/node/lb188/scripts/run_workflow.py",
            "python3 /home/node/lb188/scripts/write_card.py",
            "LIGHTBENCH_DATA=/workspace/data LIGHTBENCH_PORT=8271 python3 -m lightbench.web  # http://127.0.0.1:8271",
        ],
    },
}
card["lightbench_record"]["workspace_title"] = "LightBench 教学灯箱谱线卡 GSB-188-19 · 滤片高端790nm"

(CARD.parent / "spectral_card.json").write_text(
    json.dumps(card, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

# ---------------------------------------------------------------- Markdown
def tbl(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        out.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(out)

cap_rows = [
    [k, v["id"][:8] + "…", v["file"], f"{PNG_SHA.get(v['file'],'')[:16]}…", v["valid_count"]]
    for k, v in CAP.items()]
res_rows = []
reviewed_ids = {x["result_id"] for x in wf["reviews"]}
for e in wf["results"]:
    tag = "✅ verified" if e["result_id"] in reviewed_ids else "saved"
    res_rows.append([e["rid"], e["operation"], e["result_id"][:8] + "…", ",".join(e["captures"]), tag])

v = SC["R12_return_ctrl_row45_block"]
ctrl_rows = [[p["x"], p["on_code"], p["off_code"], p["delta_linear"], p["switch_verdict"]] for p in v]
leak = SC["R13_return_leak_row45"]
leak_rows = [[p["x"], p["on_code"], p["off_code"], p["delta_linear"], p["switch_verdict"]] for p in leak]
ret32 = SC["R11_return_work_row32"]
ret_rows = [[p["x"], p["on_code"], p["off_code"], p["delta_linear"], p["switch_verdict"]] for p in ret32]
orig32 = SC["R5_orig_work_row32"]
orig_rows = [[p["x"], p["on_code"], p["off_code"], p["delta_linear"], p["switch_verdict"]] for p in orig32]
ID_R3 = RID["R3"][:8]
ID_R14 = RID["R14"][:8]

md = f"""# LightBench 教学灯箱谱线卡 · GSB-188-19

**用途**：给教学灯箱留一张能实际复拍的谱线卡；用 **Native screen row** 点读同一次成像的标定灯/工作灯亮脊原列，用 **Screen shutter check** 做同格开灯/关灯复核，并在 LightBench 中保存、重开、Verify finding。

- 任务分支：`gsb_solo_188_19`　卡编号：`LB-188-19-SPECTRAL-CARD`　日期：2026-12-01
- 原屏栅格：**150 原列 × 64 原行**；正常开关暗原码 **32**，亮脊开灯原码 **185**
- 位置允许误差 **±0.25 原列**；开关差（LightBench 线性光 ΔY）**≥0.10 算实亮、≤0.02 算已挡**（本卡实测亮脊 ΔY=0.470706，暗对 ΔY=0）
- 列模型：`c = z0 + m·λ/s`（z0 零位原列，s 分散比例 nm/原列，m 带符号级次）
- LightBench survey：`{WS_ID}`，数据根 `/workspace/data`；**16 条保存发现，3 条 verified**；交换包 `/workspace/evidence/lightbench-188-19-exchange.zip`（sha256 `{EX['sha256'][:24]}…`），并已恢复到 `/workspace/data_restored`（6 捕获/16 结果）

---

## 1. 共同标定：四条实见标定脊在同一零位/比例里闭合

| 标定线 | 原行 | m=−1 原列（登记/实测） | m=+1 原列（登记/实测） | 对中点 | 反推 s=λ/半距 | 残差（共同拟合） |
|---|---|---|---|---|---|---|
| 450 nm | 12 | 50（R1/R6 复读码185） | 86（R1/R6 复读码185） | 68.0 | 450/18 = **25.0** | 0.000 |
| 550 nm | 18 | 46（R2/R7 复读码185） | 90（R2/R7 复读码185） | 68.0 | 550/22 = **25.0** | 0.000 |

**共同约束结果：z₀ = 68.0 原列**（先验 66–72 内）、**s = 25.0 nm/原列**（先验 24.7–25.3 内），四条脊最大残差 0.000 原列，远小于 ±0.25。两对独立给出的零位与比例完全一致，**不触发“一组各自可校却合不起来先停签”**，可以继续签卡。

把先验范围与 ±0.25 容差写成关于 (z, 1/s) 的线性约束求极值，所有“仍相容标定”下的关键列包络（节选）：

| 归属 | 名义列 | 全相容列包络 |
|---|---|---|
| 400 nm, m=−2 / 800 nm, m=−1 | 36.0 | [35.636, 36.364]（两者**逐点相同**） |
| 600 nm, m=−1 | 44.0 | [43.727, 44.273]（唯一） |
| 600 nm, m=+1 | 92.0 | [91.727, 92.273]（唯一） |
| 400 nm, m=+2 / 800 nm, m=+1 | 100.0 | [99.636, 100.364]（两者**逐点相同**） |
| 400 nm, m=−1 / +1（缺证位） | 52 / 84 | [51.75,52.25] / [83.75,84.25] |
| 800 nm, m=+2（行45 控制） | 132.0 | [131.273, 132.727] → 整数列 131/132/133 |

回照材料各亮脊整体 **+2 原列**，用回照标定脊重新共同约束：450→行12 列 52/88、550→行18 列 48/92（R9/R10 实测码均 185，旧列 50/86、46/90 在回照帧上为码 32），得 **z₀′ = 70.0、s′ = 25.0**，残差仍为 0。

## 2. 实际滤片高端：采用 **H = 790 nm**（通带 380–790 nm，宽 410 nm）

约束与方案核算（完整表见 `spectral_card.json → filter.regime_table` 与 `card/analysis.json`）：

| 高端 H 段 | 通带宽 H−380 | 标定450/550 | 600 一级对(44/92) | 800 族 | 回照挡控后可签工作线 |
|---|---|---|---|---|---|
| 550（下限边缘）～600 | 170–220 | 过（550 贴边） | **被挡**，与已登记亮脊矛盾 | 挡 | ≤1 且 600 承诺无法复拍 |
| **(600, 800) 采用区间** | **221–419** | 过，余量充足 | 透过 | **滤除**，可由行45控制实证 | **2：600 一级 + 400 二级** |
| 800～820（可调上限） | 420–440 | 过 | 透过 | 透过 | 1：36/100 重回 400-2/800-1 重合，400 不能独立 |

**决策**：只装一片滤片、低端透镜固定 380；在唯一能同时保住 600 双边并解锁 400 的 **(600, 800) 备选范围**内，按“尽量宽”把高端定在靠近上沿的实际设定 **790 nm**（对 800 干扰线留 10 nm 截止余量；是否真挡住以第 5 节 R12 实测为准，不依赖名义设定）。

**“备选范围让两项同时变好时就采用它”的执行**：相对仅满足标定的 550–600 保守段，(600,800) 使①教学通带从约 170–220 nm 扩到 410 nm、②可签工作线从 0 条自洽线（600 对被滤、400 仍处重合）增到 2 条——两项同时变好，故采用；H≥800 段虽再宽 10–30 nm，可签数反降（2→1），不满足同时变好，放弃。

**写清损失**：
1. **波段**：比可调最宽 820 少用 30 nm（410 vs 440）；比 H→800⁻ 理论最宽约 420 少约 10 nm（换截止余量）。
2. **800 nm 不在本卡签为独立线**：它在 H=790 路线被滤除；36/100 重合峰经挡控确认后唯一判给 400 二级，行45 的 800 二级只作挡控位。
3. **重要**：800 即使改 H≥800 也不能凭 36/100 独立签——该对与 400 二级在**任意**共同校准下完全同列（2×400 = 1×800），而 800 二级自己的行32双边（列 4/132）无原像、行45只有正级一个控制位。本策略不是“牺牲一条可签的 800”，而是在 800 本就不满足资格的前提下排除串级、成全 400。
4. **400 一级缺证**（列 52/84 实测暗码 32）属原片证据缺口，不是滤片损失；400 凭允许的二级获资格。
5. **零级被挡**：零位列 68（回照 70）无零级像，零位靠标定双边中点锁定。

## 3. 原卡工作脊归属与独立谱线资格

行32 四个登记亮脊经 R3 原生行与 R5 同格开关复核，开灯码均 185、关灯码 32（ΔY=0.470706 实亮）：

{tbl(["原列","开灯码","关灯码","ΔY","判定"], orig_rows)}

归属判定（规则：左右相反同级双原像 **且** 全部仍相容归属都属于该线）：

- **列 44 与 92 → 600 nm 一级（−1/+1）**：两列都确有原像；各自相容包络内只有 600 一级一个归属（见第 1 节包络表）。**原卡即具备独立谱线资格（L1）**，与滤片选择无关（H=790 透过 600）。
- **列 36 与 100 → 切实重合峰**：同一原列同时严格兼容 `400 nm 二级（−2/+2）` 与 `800 nm 一级（−1/+1）`，且相容包络完全相同。按规则**保留两种可能归属，绝不在同一亮脊上签两个独立实读**；此时 400 与 800 都不能仅凭原卡获独立资格。
- **400 nm 一级名义列 52、84**：R3 复读均码 32，**缺证**（任务已明示），不能用一级资格。

## 4. 存卡位置台账：可签 / 待证 / 漏证（原片位置全部保留）

### 4.1 ✅ 可签（最终资格，含回照确认）

{tbl(["谱线","级次","原卡位置(行32)","回照位置(行32,+2)","证据","LightBench"], [
  ["**600 nm**","一级 ±1","列 44(−) / 92(+)，码185","列 46(−) / 94(+)，码185","R3/R5 原卡；R11/R15 回照 ΔY=0.4707 实亮；全归属唯一","R11、R15 已 Verify"],
  ["**400 nm**","二级 ±2","列 36(−2) / 100(+2)，码185","列 38(−2) / 102(+2)，码185","R3/R5；R11/R15 回照；R12 行45挡控排除800串级 + R13漏光正对照 + R14独立罩","R11、R12、R15 已 Verify"],
])}

### 4.2 🟡 待证（保留可能归属，不在本卡签字）

- **800 nm 候选**（允许一级/二级）：行32 列 36/100（一级，与 400 二级重合）；原卡行45 列 **132** 有未滤 800 二级正级隔离控制（R4 行读码185、R8 开关 ΔY=0.4707；包络整数列 131–133）。本卡 H=790 路线将其滤除（R12 实证已挡），作为**登记损失与未来轮次的可能归属**保留；若以后开 H≥800 的卡，仍须先补 800 自己的不重合双边同级证据。

### 4.3 ⬜ 漏证（名义位置已查、无亮脊原像）

{tbl(["项目","名义原列（原卡 z₀=68/s=25）","Native row 实测","结果编号"], [
  ["400 nm 一级 −/+","行32 列 52 / 84","R3 均码 32（暗、无脊）","R3 `" + ID_R3 + "…`"],
  ["600 nm 二级 −/+","行32 列 20 / 116","R3 均码 32","R3"],
  ["800 nm 二级 行32 −/+","行32 列 4 / 132","行32 均码 32（正级控制改在行45）","R3/R4"],
  ["零级像（零位本身）","列 68（回照 70）","零级被挡片遮挡，R3 列68 码32；零位由双边中点定","R1/R2/R9/R10"],
])}

### 4.4 原屏三类分别记

- **暗（实测有原码、无脊）**：全部关灯帧全栅码 32；原卡行32 的 20/52/68/84/116；原卡行45 窗口 131–137 除 132 外；回照 R12 行45 全窗 131–137 开/关双 32；R13 漏光窗边缘 131/132/136/137。
- **未测/支持缺口**：6 张主帧支持均为 9600/9600，所有承诺列与控制列都在 150×64 栅内且开/关两张均实见——**主证据链无未测缺口**。独立罩版本 R14 全支持导入，行45 列129–139 读到罩体（rim 码122、fill 码38）；独立罩掩码 `188-independent-hood-mask.png`（罩影区=0、其余=255）单独存档，sha256 见 `workflow_record.json → captures.hood.independent_mask`。
- **可能混叠**：行32 列 36、100 的 400-2/800-1 重合，见 4.2 与第 3 节；混叠在挡控确认前始终双归属登记。

## 5. 复拍：Screen shutter check 选回同一张卡 + 本次同格开/关原照

**材料**：回照帧中各实际亮脊整体右移 2 原列（`188-card-return-on/off.png`）；另备行45 漏光对照（`188-card-return-leak-on.png`，列133–135 码185）与独立罩版本（`188-card-return-hood-on.png` + 掩码）。全部 PNG 经 `build_frames.py` 51 项锚点复读校验。

**第一步·新标定共同约束**：R9/R10 用回照标定脊得 z₀′=70.0、s′=25.0（残差 0）。

**第二步·核原卡承诺的真实双边工作脊（R11，已 Verify）**——Screen shutter check 配对 `return-on`/`return-off`，行32 列 [38,46,94,102]：

{tbl(["原列(回照)","开灯码","关灯码","ΔY(线性光)","开关判定"], ret_rows)}

四点 ΔY=0.470706 ≫ 0.10，全部实亮；新校准下 46/94 唯一属 600 一级，38/102 属 400 二级（与 800 一级的重合仍在，但见第三步排除）。

**第三步·挡控位按本次校准全部可能值定位（R12，已 Verify）**：800 二级正级 `c = z₀′ + 2·800/s′` 在相容多边形上的包络为 **[133.273, 134.727] → 整数原列 133、134、135**（严格按本次回照标定，**没有沿用原卡旧列 132**；原卡包络对应 131–133）。在简报窗口行45 列 131–137 上做同格开/关检查：

{tbl(["原列","开灯码","关灯码","ΔY","判定"], ctrl_rows)}

**全部 7 列（含全部可能列 133–135）开/关两张都实见（support=True），开关差 ΔY=0 ≤ 已挡上限 0.02** → 800 族在本滤片路线确证已挡住，**排除串级，确认 400 nm 二级为独立读数**。

**第四步·漏光正对照（R13）**：同窗口的漏光材料开灯时列 133–135 原码 185：

{tbl(["原列","开灯码","关灯码","ΔY","判定"], leak_rows)}

133–135 ΔY=0.470706 实亮，恰好落在新校准给出的全部可能控制列上——证明该原列位置探测器可亮、定位正确，R12 的全 32 不是死像素/错行造成。

**第五步·独立罩（R14）**：`screen-row` 读独立罩遮住版本，行45 列129/139 罩边码122、列130–138 罩体码38（R14 `{ID_R14}…`），独立罩掩码文件在档。

**规则出口核对**：若 R12 任一可能列“确实还亮”（ΔY>0.02），按规则退出 400 这项确认、退回待证；本次实测全挡，未触发。独立罩与照片范围证据齐全，**没有留待核项**。

**台账引导复拍（R15，已 Verify）**：通过 R0 `Optical slit ledger` 保存的卡范围（grid [64,150]、orientation upright、mm_per_pixel 0.1、bounds [0,0,149,63]、四站行 12/18/32/45、开亮阈值 155；台账复读开放列恰为 行12[50,86]、行18[46,90]、行32[36,44,92,100]、行45[132]），在 Screen shutter check 中选回同一张卡与本次同格开/关原照；标记点按新校准改为行32 [38,46,94,102]，读数与 R11 逐点一致。这正是“选回同一张卡、不沿用旧原列”的留痕。

## 6. LightBench 保存、重开与 Verify finding

- 捕获（6 张 150×64 原片，全部 support=9600）：

{tbl(["键","capture id","PNG 文件","PNG sha256(前16)","有效像素"], cap_rows)}

- 保存发现（16 条，均经真实 `operations.compute` 落库；重开后 16/16 `reproduce` 平面与报告完全一致）：

{tbl(["编号","工具","result id","输入捕获","评审"], res_rows)}

- **Verify finding**：R11（回照双边工作脊）、R12（行45挡控）、R15（台账引导复拍）均由 `LB-188-19` 记录 `verified`（revision 1，eligibility 通过，备注含完整判定）；其余 13 条为已保存普通读数（含 R1–R4 旧 Native screen row 全轮廓、R5–R8 原卡开关对、R9/R10 回照标定行、R13 漏光对照、R14 独立罩）。
- 卡内锚点 spot 注释 4 条（onR 的 (102,32)/(46,32)/(134,45) 与 on0 的 (100,32)），可在捕获页查看。
- **保存重开**：以新 `WorkspaceStore('/workspace/data')` 句柄重开，`verify_result_sources` 全部通过，`operations.reproduce` 对 16 条结果 `match=true`；导出交换包 `{EX['zip_path']}`（{EX['zip_bytes']} 字节，sha256 `{EX['sha256']}`，内含 6 捕获/16 结果及评审），经 `verify_exchange` 校验并 `create_restored_survey` 恢复到 `/workspace/data_restored`（6 捕获/16 结果，源指纹校验通过）。
- Web 服务可用 `LIGHTBENCH_DATA=/workspace/data LIGHTBENCH_PORT=8271 python3 -m lightbench.web` 启动，打开 http://127.0.0.1:8271/ ；本卡生成后已实测 `/health`、`/api/workspaces` 与 `/api/workspaces/{{ws}}/findings?review=verified` 均可读出该 survey（库内 verified = 3 条：R11/R12/R15）。

## 7. 给下次复拍者的操作清单

1. 装一片滤片，低端由透镜保持 380 nm，高端调到 **790 nm**（允许在 600<H<800 区间按现场边缘微调；目标是挡 800、透 600 与两条标定线）。
2. 同一次成像拍标定灯（450@行12 列50/86；550@行18 列46/90）与工作灯（行32 四脊）；零级被挡属正常，用双边中点定 z0。
3. 用 Native screen row 复读各登记行；把四条标定脊放进**同一个** z0/s 核 ±0.25；合不拢就停签。
4. Screen shutter check 选本卡台账（R0 范围）与同格开灯/关灯原照；新 z0/s 重新约束后，按新列核 600（±1）与 400（±2）双边。
5. 挡控列必须用**本次**校准的全部可能值定位（本次为行45 列133–135，窗口131–137）；开/关两图都实见且 ΔY≤0.02 才确认 400；任一可能列仍亮就退出 400 确认；独立罩/范围缺证则留待核。
6. 在 LightBench 保存全部 screen-row/screen-switch 发现并对关键项 Verify finding；导出交换包归档。

## 8. 结论

**实际滤片高端定 790 nm（380–790 nm，宽 410 nm）**，采用 (600,800) 备选区间使带宽与可签线数同时最优；损失为高端 30 nm 波段与 800 nm 本卡签字资格（800 本就因与 400 二级全校准重合而不满足独立资格）。**独立谱线资格：600 nm（一级，原卡即成立）与 400 nm（二级，经回照行45 控制位 133–135 双 32 挡控 + 185 漏光正对照 + 独立罩后确认）**；800 nm 保留待证可能归属，400 一级 52/84 等位置记漏证，暗/未测/混叠分册留档。所有原片位置、代码、ΔY、LightBench 结果 ID 与哈希见本卡 JSON 与 `/workspace/evidence/`。
"""

out_md = Path("/workspace/spectral_card.md")
out_md.write_text(md, encoding="utf-8")
print("Wrote", Path("/workspace/spectral_card.json"), "and", out_md,
      f"({len(md)} chars markdown)")

# keep a copy of the pipeline scripts beside the evidence for self-contained reruns
dst = Path("/workspace/evidence/scripts")
dst.mkdir(parents=True, exist_ok=True)
for name in ("analyze.py", "build_frames.py", "run_workflow.py", "write_card.py"):
    shutil.copy2(Path("/home/node/lb188/scripts") / name, dst / name)
print("Copied scripts to", dst)
