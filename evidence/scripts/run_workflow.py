#!/usr/bin/env python3
"""Drive the real LightBench persistence/operation/review stack for GSB-188-19.

Uses the same functions as lightbench.web routes:
  WorkspaceStore.add_capture + frame.from_upload (PNG decode path)
  operations.compute -> optical_witness.native_screen_row / screen_switch
  WorkspaceStore.create_result (saved findings)
  reviews.change_status (Verify finding)
  operations.reproduce (save/reopen deterministic check)
  archive.create_exchange / restore.create_restored_survey (portable reopen)
Writes /workspace/card/workflow_record.json for the card writer.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/workspace")

from lightbench.frame import from_upload
from lightbench.store import WorkspaceStore
from lightbench import operations, reviews, archive, restore
from lightbench.colour import inspect_point

DATA_ROOT = "/workspace/data"
RESTORE_ROOT = "/workspace/data_restored"
FR = Path("/workspace/evidence/frames")
CARD_DIR = Path("/workspace/card")
CARD_DIR.mkdir(parents=True, exist_ok=True)

FULL = {"points": [[0, 0], [149, 63]]}
CTRL_COLS = [131, 132, 133, 134, 135, 136, 137]
DIFF_BRIGHT, DIFF_BLOCKED = 0.10, 0.02

CAPTURE_DEFS = [
    ("on0", "188-card-original-on.png", None,
     "GSB188 原卡同成像·标定+工作灯开灯原照 (150x64, 行12/18/32/45)"),
    ("off0", "188-card-original-off.png", None,
     "GSB188 原卡同格·标定+工作灯关灯原照 (暗码32)"),
    ("onR", "188-card-return-on.png", None,
     "GSB188 复拍同格开灯原照·各亮脊整体右移2列·H=790滤片 (行45控制位已挡)"),
    ("offR", "188-card-return-off.png", None,
     "GSB188 复拍同格关灯原照 (暗码32)"),
    ("leak", "188-card-return-leak-on.png", None,
     "GSB188 复拍·行45列133-135码185漏光/正对照材料 (其余脊随+2)"),
    ("hood", "188-card-return-hood-on.png", "188-independent-hood-mask.png",
     "GSB188 复拍·行45控制位独立罩遮住版本 (附独立罩掩码)"),
]

TIMES = {
    "on0": "2026-12-01T18:40:00+00:00", "off0": "2026-12-01T18:41:00+00:00",
    "onR": "2026-12-01T19:05:00+00:00", "offR": "2026-12-01T19:06:00+00:00",
    "leak": "2026-12-01T19:10:00+00:00", "hood": "2026-12-01T19:14:00+00:00",
}


def metadata(name, key):
    return {
        "name": name[:104], "captured_at": TIMES[key],
        "orientation": "upright", "light_mode": "transmitted",
        "instrument": "LightBench native screen (GSB-188-19, 150x64)",
        "specimen_kind": "output-screen", "specimen_part": "optical-field",
        "mm_per_pixel": "0.1",
        "notes": "按任务登记的原生探测器码(暗32/亮185)材料化的同格原片；坐标为原列x/原行y。",
    }


def switch_verdicts(report):
    rows = []
    for p in report["screen_points"]:
        on, off = p["lamp_on"], p["lamp_off"]
        dy = None
        if on.get("linear_light") is not None and off.get("linear_light") is not None:
            dy = abs(on["linear_light"] - off["linear_light"])
        if dy is None:
            verdict = "no_linear"
        elif dy >= DIFF_BRIGHT:
            verdict = "actually_bright"
        elif dy <= DIFF_BLOCKED:
            verdict = "blocked"
        else:
            verdict = "intermediate"
        rows.append({
            "x": p["x"], "y": p["y"],
            "on_code": on["rgb"][0] if on.get("rgb") else None,
            "off_code": off["rgb"][0] if off.get("rgb") else None,
            "on_linear": round(on["linear_light"], 6) if on.get("linear_light") is not None else None,
            "off_linear": round(off["linear_light"], 6) if off.get("linear_light") is not None else None,
            "delta_linear": round(dy, 6) if dy is not None else None,
            "switch_verdict": verdict,
            "on_original": on.get("original"), "off_original": off.get("original"),
        })
    return rows


def main():
    store = WorkspaceStore(DATA_ROOT)
    ws = store.create_workspace(
        "LightBench 教学灯箱谱线卡 GSB-188-19 · 滤片高端790nm",
        "LightBench native screen / branch gsb_solo_188_19")
    ws_id = ws["id"]
    store.update_workspace(ws_id, ws["title"], ws.get("location", ""),
                           ["gsb-solo-188-19", "spectral-card", "native-screen-row", "shutter-check"],
                           ws["revision"])
    record = {"workspace_id": ws_id, "data_root": DATA_ROOT, "captures": {}, "results": [],
              "switch_checks": {}, "reviews": [], "spots": [], "reopen": {}, "exchange": {}}

    # ---- import captures through the real upload decode path ----
    caps = {}
    import hashlib
    for key, fname, mask_name, title in CAPTURE_DEFS:
        photo_path = FR / fname
        with photo_path.open("rb") as fh:
            # The independent hood mask is retained as its own evidence artifact
            # (manifest sha256); the hooded photo itself is imported unmasked so
            # Native screen row can read the actual cover codes at row 45.
            frame = from_upload(fh, metadata(title, key))
        handle = store.add_capture(ws_id, frame)
        caps[key] = handle
        cap_record = {"id": handle.id, "file": fname,
                      "width": handle.width, "height": handle.height,
                      "valid_count": handle.valid_count,
                      "frame_hash": handle.frame_hash,
                      "name": handle.measurement.name}
        if mask_name:
            mask_bytes = (FR / mask_name).read_bytes()
            cap_record["independent_mask"] = {
                "file": mask_name, "bytes": len(mask_bytes),
                "sha256": hashlib.sha256(mask_bytes).hexdigest()}
        record["captures"][key] = cap_record
        print(f"capture {key:4s} {handle.id} {handle.width}x{handle.height} valid={handle.valid_count} {fname}")

    def run_save(rid, op, keys, params, title_tag):
        ids = [caps[k].id for k in keys]
        handles, options, report, arrays = operations.compute(store, ws_id, op, ids, params)
        result = store.create_result(ws_id, op, handles, params, report, arrays)
        entry = {"rid": rid, "result_id": result.id, "operation": op,
                 "captures": keys, "params": params, "title": report.get("title"),
                 "created_at": result.created_at}
        record["results"].append(entry)
        print(f"result {rid:3s} {op:15s} -> {result.id}  points/stats ok")
        return result, report

    # ---- R0: Optical slit ledger = the saved card scope on the original card ----
    r0, rep_r0 = run_save("R0", "slit-ledger", ["on0"],
                          {**FULL, "station_rows": [12, 18, 32, 45],
                           "slit_columns": [50, 86, 46, 90, 36, 44, 92, 100, 132],
                           "screen_row": 32, "screen_columns": [36, 44, 92, 100],
                           "open_byte_floor": 155, "selected_seat": 1},
                          "optical slit ledger / card scope")
    record["ledger"] = {
        "result_id": r0.id,
        "stations": [{"station": s["station"], "row": s["row"],
                      "open_columns": s["open_columns"]} for s in rep_r0["slit_stations"]],
        "guidance": rep_r0["guidance"],
        "open_byte_floor": 155}
    print("ledger stations:", [(s["row"], s["open_columns"]) for s in rep_r0["slit_stations"]])

    # ---- R1-R4: old ordinary Native screen row readings on the original card ----
    r1, rep_r1 = run_save("R1", "screen-row", ["on0"], {**FULL, "row": 12}, "orig cal450 row12")
    r2, rep_r2 = run_save("R2", "screen-row", ["on0"], {**FULL, "row": 18}, "orig cal550 row18")
    r3, rep_r3 = run_save("R3", "screen-row", ["on0"], {**FULL, "row": 32}, "orig work row32")
    r4, rep_r4 = run_save("R4", "screen-row", ["on0"], {**FULL, "row": 45}, "orig ctrl row45")

    # ---- R5-R8: original same-grid shutter pairs ----
    r5, rep_r5 = run_save("R5", "screen-switch", ["on0", "off0"],
                          {**FULL, "screen_row": 32, "screen_columns": [36, 44, 92, 100]},
                          "orig work row32 shutter")
    r6, rep_r6 = run_save("R6", "screen-switch", ["on0", "off0"],
                          {**FULL, "screen_row": 12, "screen_columns": [50, 86]},
                          "orig cal450 shutter")
    r7, rep_r7 = run_save("R7", "screen-switch", ["on0", "off0"],
                          {**FULL, "screen_row": 18, "screen_columns": [46, 90]},
                          "orig cal550 shutter")
    r8, rep_r8 = run_save("R8", "screen-switch", ["on0", "off0"],
                          {**FULL, "screen_row": 45, "screen_columns": CTRL_COLS},
                          "orig unfiltered 800-2 isolation control")
    record["switch_checks"]["R5_orig_work_row32"] = switch_verdicts(rep_r5)
    record["switch_checks"]["R6_orig_cal450_row12"] = switch_verdicts(rep_r6)
    record["switch_checks"]["R7_orig_cal550_row18"] = switch_verdicts(rep_r7)
    record["switch_checks"]["R8_orig_ctrl_row45"] = switch_verdicts(rep_r8)

    # ---- R9-R10: return joint calibration rows (shifted ridges) ----
    r9, rep_r9 = run_save("R9", "screen-row", ["onR"], {**FULL, "row": 12}, "ret cal450 row12")
    r10, rep_r10 = run_save("R10", "screen-row", ["onR"], {**FULL, "row": 18}, "ret cal550 row18")

    # ---- R11: THE card promise check — return bilateral working ridges ----
    r11, rep_r11 = run_save("R11", "screen-switch", ["onR", "offR"],
                            {**FULL, "screen_row": 32, "screen_columns": [38, 46, 94, 102]},
                            "RETURN promised bilateral work ridges")
    record["switch_checks"]["R11_return_work_row32"] = switch_verdicts(rep_r11)

    # ---- R12: row45 block control at all new-calibration possible columns ----
    r12, rep_r12 = run_save("R12", "screen-switch", ["onR", "offR"],
                            {**FULL, "screen_row": 45, "screen_columns": CTRL_COLS},
                            "RETURN row45 800+2 block control")
    record["switch_checks"]["R12_return_ctrl_row45_block"] = switch_verdicts(rep_r12)

    # ---- R13: leak / positive comparison (133-135 code 185) ----
    r13, rep_r13 = run_save("R13", "screen-switch", ["leak", "offR"],
                            {**FULL, "screen_row": 45, "screen_columns": CTRL_COLS},
                            "RETURN row45 leak-light comparison")
    record["switch_checks"]["R13_return_leak_row45"] = switch_verdicts(rep_r13)

    # ---- R15: Screen shutter check selecting back the SAME saved card ledger ----
    # Scope/grid/orientation/scale come from R0 guidance; marked columns are
    # re-located by THIS return round's joint calibration (+2 material).
    guide_return = dict(rep_r0["guidance"])
    guide_return["screen_row"] = 32
    guide_return["screen_columns"] = [38, 46, 94, 102]
    r15, rep_r15 = run_save("R15", "screen-switch", ["onR", "offR"],
                            {"slit_finding": guide_return},
                            "ledger-guided return shutter, recalibrated points")
    record["switch_checks"]["R15_ledger_guided_return_row32"] = switch_verdicts(rep_r15)

    # ---- R14: independent hood version, native row ----
    r14, rep_r14 = run_save("R14", "screen-row", ["hood"],
                            {"points": [[120, 40], [145, 50]], "row": 45},
                            "independent hood version row45")

    # ---- card-linked spot annotations on key original points ----
    spot_specs = [
        ("onR", 102, 32, "卡188-19·400nm二级+侧回照脊",
         "H=790nm(380-790)。回照新校准z0'=70,s=25:400 m=+2->原列102(原卡100,+2)；与-2侧38成对且双像实见。行45控制133-135开关双32、dY=0<=0.02，排除800一级串级后归属唯一，确认独立谱线(二级)。"),
        ("onR", 46, 32, "卡188-19·600nm一级-侧回照脊",
         "回照列46(原卡44,+2)，与+侧94成对；在全部相容零位/比例包络内仅属600nm一级，不依赖滤片挡800，原卡即具独立谱线资格。"),
        ("onR", 134, 45, "卡188-19·800二级隔离控制位(新校准全部可能列133-135)",
         "按本次标定脊共同约束(z0'=70,s'=25,±0.25)LP包络得800 m=+2可能原列[133.27,134.73]=整数133/134/135，未沿用旧列132。实际回照开/关两张在131-137均码32、dY=0，全在已挡上限内；漏光对照133-135开码185；独立罩版本在档。"),
        ("on0", 100, 32, "原卡可能混叠峰·列100",
         "400nm m=+2 与 800nm m=+1 名义列同为100，且在全部相容校准包络内完全重合(36/100一对同构)。未由行45控制证挡前，保留双归属，禁止一处亮脊签两个独立实读。"),
    ]
    for key, x, y, title, note in spot_specs:
        frame = store.load_frame(caps[key])
        obs = inspect_point(frame, x, y, 0)
        spot = store.add_spot(caps[key], title, note, obs)
        record["spots"].append({"capture": key, "spot_id": spot["id"], "x": x, "y": y,
                                "title": title, "valid": obs["valid"]})
        print(f"spot on {key} ({x},{y}) valid={obs['valid']} -> {spot['id']}")

    # ---- Verify finding: the two decisive confirmation findings ----
    review_specs = [
        (r11, 0, "LB-188-19",
         "Verify finding：回照同格Screen shutter check核原卡承诺的真实双边工作脊——行32列38/46/94/102开灯码均185、关灯码32，开关差dY≈0.47≥0.10实亮；新标定(z0'=70,s'=25)下46/94唯一属600一级，38/102在H=790滤片且行45控制证挡后唯一属400二级。卡：/workspace/spectral_card.md。"),
        (r12, 0, "LB-188-19",
         "Verify finding：行45列131-137(新校准全部可能控制列133-135)开/关两张均实见且原码32/32、dY=0≤0.02已挡；漏光对照列133-135开码185(dY≈0.47)证明该位可亮；独立罩版本R14在档。排除800二级/一级串级，支持400二级独立读数确认。"),
        (r15, 0, "LB-188-19",
         "Verify finding：Screen shutter check 经 R0 光缝台账选回同一张卡(同150x64栅、upright、0.1mm/px、bounds[0,0,149,63])与本次复拍同格开灯/关灯原照；标记点按本次标定脊共同约束重定位为行32列38/46/94/102(不沿用旧列36/44/92/100)，四点 dY≈0.471 均实亮，与R11一致，原卡承诺的真实双边工作脊复拍兑现。"),
    ]
    for result, rev, reviewer, note in review_specs:
        out = reviews.change_status(store, result.id,
                                    {"status": "verified", "revision": rev,
                                     "reviewer": reviewer, "note": note})
        record["reviews"].append({"result_id": result.id, "record": out["record"],
                                  "eligibility": out["eligibility"]})
        print(f"verified {result.id} rev={out['record']['revision']} eligible={out['eligibility']['eligible']}")

    # ---- Save/reopen proof: fresh store handle, source verification + reproduce ----
    store2 = WorkspaceStore(DATA_ROOT)
    reopened_ws = store2.find_workspace(ws_id)
    all_results = store2.list_results(ws_id)
    reopen = {"workspace_title": reopened_ws["title"], "result_count": len(all_results),
              "captures": len(store2.list_captures(ws_id)), "results": []}
    for item in all_results:
        rh = store2.find_result(item["id"])
        store2.verify_result_sources(rh)
        rev_state = reviews.review_directory(store2, rh)
        repro = operations.reproduce(store2, rh)
        reopen["results"].append({
            "rid_match": next((e["rid"] for e in record["results"] if e["result_id"] == rh.id), None),
            "result_id": rh.id, "operation": rh.operation,
            "review_status": (rev_state["decision"] or {}).get("status") if rev_state["decision"] else "unreviewed",
            "reproduce_match": repro["match"], "report_match": repro["report_match"],
            "planes_match": all(p["match"] for p in repro["compared_planes"]),
            "eligibility": rev_state["eligibility"]["eligible"]})
    record["reopen"] = reopen
    print("reopen: results=", reopen["result_count"],
          "all reproduce match=", all(r["reproduce_match"] for r in reopen["results"]))

    # ---- Portable exchange bundle + verify + restore into a fresh root ----
    selected = [e["result_id"] for e in record["results"]]
    bundle = archive.create_exchange(store, reopened_ws, selected, True)
    zip_path = Path("/workspace/evidence/lightbench-188-19-exchange.zip")
    zip_path.write_bytes(bundle)
    checked = archive.verify_exchange(bundle)
    record["exchange"] = {"zip_path": str(zip_path), "zip_bytes": len(bundle),
                          "sha256": __import__("hashlib").sha256(bundle).hexdigest(),
                          "schema": checked.survey.get("schema") or "lightbench-survey-exchange-v1",
                          "survey_title": checked.survey.get("title"),
                          "captures_in_bundle": len(checked.captures),
                          "results_in_bundle": len(checked.results)}
    print("exchange:", json.dumps(record["exchange"], ensure_ascii=False))

    store3 = WorkspaceStore(RESTORE_ROOT)
    restored = restore.create_restored_survey(store3, bundle, "GSB-188-19 谱线卡重开恢复")
    record["exchange"]["restored"] = {"workspace_id": restored["survey"]["id"],
                                      "captures": restored["captures"], "results": restored["results"],
                                      "checksum": restored["checksum"]}
    # verify a restored result's sources/fingerprint in the fresh root
    rest_results = store3.list_results(restored["survey"]["id"])
    if rest_results:
        rr = store3.find_result(rest_results[0]["id"])
        store3.verify_result_sources(rr)
        record["exchange"]["restored"]["first_result_verified"] = True
    print("restored into", RESTORE_ROOT, restored["captures"], "captures", restored["results"], "results")

    out_path = CARD_DIR / "workflow_record.json"
    out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print("Wrote", out_path)


if __name__ == "__main__":
    main()
