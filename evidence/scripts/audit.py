#!/usr/bin/env python3
"""Independent final audit for GSB-188-19: card JSON <-> LightBench store <->
evidence files. Prints PASS/FAIL lines and writes /workspace/evidence/audit.txt."""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, "/workspace")
from lightbench.store import WorkspaceStore
from lightbench import operations

ROOT = Path("/workspace")
card = json.loads((ROOT / "spectral_card.json").read_text(encoding="utf-8"))
analysis = json.loads((ROOT / "card/analysis.json").read_text(encoding="utf-8"))
manifest = json.loads((ROOT / "evidence/manifest.json").read_text(encoding="utf-8"))
checks = []

def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    print(("PASS" if ok else "FAIL"), "-", name, detail)

# 1. numerical invariants
of = analysis["original_fit"]; rf = analysis["return_fit"]
check("orig common fit z=68 s=25", of["z0"] == 68.0 and of["s"] == 25.0, f"z={of['z0']} s={of['s']}")
check("return common fit z'=70 s'=25", rf["z0"] == 70.0 and rf["s"] == 25.0)
check("all orig residuals <=0.25", all(abs(r["resid"]) <= 0.25 for r in of["residuals"]))
ctrl = analysis["return_control_800_m2"]
check("return control possible integer cols 133-135", ctrl["integer_cols"] == [133, 134, 135], str(ctrl["integer_cols"]))
check("control envelope inside brief window 131-137", ctrl["within_window"])
check("adopted filter H=790 in (600,800), >=550, <=820",
      card["filter"]["high_end_adopted_nm"] == 790 and 550 <= 790 <= 820 and 600 < 790 < 800)

# 2. card -> store consistency
st = WorkspaceStore(str(ROOT / "data"))
ws_id = card["lightbench_record"]["workspace_id"]
ws = st.find_workspace(ws_id)
check("card workspace exists in store", ws["id"] == ws_id, ws["title"][:40])
db_results = {r["id"]: r for r in st.list_results(ws_id)}
card_results = card["lightbench_record"]["results"]
check("card lists 16 results, store has 16", len(card_results) == 16 and len(db_results) == 16,
      f"card={len(card_results)} db={len(db_results)}")
for e in card_results:
    db = db_results.get(e["id"])
    check(f"result {e['rid']} id/operation match", db is not None and db["operation"] == e["operation"])
verified = {v["result_id"]: v for v in card["lightbench_record"]["verified_findings"]}
check("three verified findings", len(verified) == 3)
for rid_label, rid in [("R11", card["lines"][0]["lightbench_results"]["return_R11_verified"]),
                       ("R12", card["lines"][1]["lightbench_results"]["control_R12_verified"]),
                       ("R15", card["lightbench_record"]["results"][-1]["id"])]:
    pass
# explicit verified ids from record
wf = json.loads((ROOT / "card/workflow_record.json").read_text(encoding="utf-8"))
for rv in wf["reviews"]:
    rh = st.find_result(rv["result_id"])
    state = st.review_history(rh.id)[-1]["status"]
    check(f"review verified in DB for {rv['result_id'][:8]}", state == "verified", state)
    repro = operations.reproduce(st, rh)
    check(f"reproduce match {rv['result_id'][:8]}", repro["match"],
          f"report={repro['report_match']} planes={all(p['match'] for p in repro['compared_planes'])}")

# 3. captures and evidence files
db_caps = {c.id: c for c in st.list_captures(ws_id)}
check("six captures in store", len(db_caps) == 6)
for key, c in card["lightbench_record"]["captures"].items():
    h = db_caps.get(c["id"])
    png = ROOT / "evidence/frames" / c["file"]
    sha = hashlib.sha256(png.read_bytes()).hexdigest() if png.exists() else None
    check(f"capture {key} stored + PNG sha matches card",
          h is not None and sha == c["sha256_png"], c["file"])
check("manifest 51 anchor checks all ok", manifest["all_checks_ok"] and manifest["check_count"] == 51,
      f"{manifest['check_count']} checks")
bundle = ROOT / "evidence/lightbench-188-19-exchange.zip"
check("exchange zip exists and nonempty", bundle.exists() and bundle.stat().st_size > 0,
      f"{bundle.stat().st_size} bytes")
rest = WorkspaceStore(str(ROOT / "data_restored"))
rw = rest.workspaces()
check("restored root has 6/16 survey", any(w["capture_count"] == 6 and w["result_count"] == 16 for w in rw))
for p in [ROOT / "spectral_card.md", ROOT / "spectral_card.json", ROOT / "evidence/manifest.json",
          ROOT / "card/analysis.json", ROOT / "card/workflow_record.json"]:
    check(f"deliverable exists: {p.relative_to(ROOT)}", p.exists() and p.stat().st_size > 0)

# 4. card content rules
buckets = card["buckets"]
check("three buckets populated",
      len(buckets["signable"]) == 2 and len(buckets["pending_attribution"]) == 1 and len(buckets["missing_evidence"]) >= 4)
check("no double-sign of coincidence: 36/100 carry two attributions",
      len(card["attribution_original_row32"]["36"]) == 2 and len(card["attribution_original_row32"]["100"]) == 2)
rb = card["return_verification"]["block_control"]
check("R12 control all possible cols blocked dY=0",
      all(p["delta_linear"] == 0.0 and p["switch_verdict"] == "blocked" for p in rb["readings"])
      and rb["all_both_images_seen"])
leak = card["return_verification"]["leak_positive_control"]["readings"]
check("R13 leak bright exactly 133-135",
      sorted(p["x"] for p in leak if p["switch_verdict"] == "actually_bright") == [133, 134, 135])

fails = [c for c in checks if not c[1]]
report = ["GSB-188-19 final audit", f"total={len(checks)} pass={len(checks)-len(fails)} fail={len(fails)}"]
for name, ok, detail in checks:
    report.append(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
(ROOT / "evidence/audit.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
print(f"\nTOTAL {len(checks)}  PASS {len(checks)-len(fails)}  FAIL {len(fails)}")
sys.exit(1 if fails else 0)
