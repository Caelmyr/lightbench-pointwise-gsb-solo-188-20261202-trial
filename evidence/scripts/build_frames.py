#!/usr/bin/env python3
"""Materialize the GSB-188-19 LightBench training/return native frames.

The brief registers exact native detector codes on a 150x64 raster:
  background dark code 32; every real ridge lamp-on code 185.
This script writes the original-card frame, the same-grid lamp-off frames,
the +2-column return frames (filtered route: row-45 800 control blocked),
the 133-135 leak comparison, and the independent-hood version + mask.
Every anchor code is re-read from the written PNGs and asserted.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 150, 64
DARK = 32
BRIGHT = 185
OUT = Path("/workspace/evidence/frames")
OUT.mkdir(parents=True, exist_ok=True)

# (row, column) registered bright ridges on the ORIGINAL training card
ORIG_RIDGES = [
    (12, 50), (12, 86),      # calibration 450 nm, +/-1
    (18, 46), (18, 90),      # calibration 550 nm, +/-1
    (32, 36), (32, 44), (32, 92), (32, 100),  # working row 32 four ridges
    (45, 132),               # unfiltered 800 nm +2 isolation control (nominal col)
]
# Return same-grid material: every actual ridge shifts exactly +2 columns,
# EXCEPT the row-45 800+2 control, which the H=790 filter blocks (all dark).
RET_RIDGES_SHIFTED = [(y, x + 2) for (y, x) in ORIG_RIDGES if not (y == 45 and x == 132)]
LEAK_PATCH = {"row": 45, "cols": [133, 134, 135], "rows": [44, 45, 46]}
HOOD_RECT = {"y0": 42, "y1": 48, "x0": 129, "x1": 139,
             "fill": (38, 38, 42), "rim": (122, 122, 126)}


def blank(code=DARK):
    img = np.full((H, W, 3), code, dtype=np.uint8)
    return img


def paint_ridge(img, y, x, code=BRIGHT, half_height=1):
    for yy in range(max(0, y - half_height), min(H, y + half_height + 1)):
        img[yy, x, :] = code


def write_png(name, img):
    path = OUT / name
    Image.fromarray(img, mode="RGB").save(path, format="PNG", optimize=True)
    return path


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def code_at(path, x, y):
    arr = np.asarray(Image.open(path).convert("RGB"))
    return int(arr[y, x, 0]), arr[y, x].tolist()


def main():
    manifest = {"raster": {"width": W, "height": H},
                "codes": {"dark": DARK, "bright": BRIGHT},
                "files": [], "checks": []}

    # 1) Original training card, lamp-on same imaging (all registered ridges)
    on0 = blank()
    for y, x in ORIG_RIDGES:
        paint_ridge(on0, y, x)
    p_on0 = write_png("188-card-original-on.png", on0)

    # 2) Original lamp-off same grid (normal dark codes all 32)
    off0 = blank()
    p_off0 = write_png("188-card-original-off.png", off0)

    # 3) Return lamp-on, +2 shifted actual ridges; row45 control window stays dark
    onr = blank()
    for y, x in RET_RIDGES_SHIFTED:
        paint_ridge(onr, y, x)
    p_onr = write_png("188-card-return-on.png", onr)

    # 4) Return lamp-off same grid (all 32)
    offr = blank()
    p_offr = write_png("188-card-return-off.png", offr)

    # 5) Leak-light comparison material on the return grid: row45 cols 133-135 = 185
    leak = blank()
    for y, x in RET_RIDGES_SHIFTED:
        paint_ridge(leak, y, x)
    for yy in LEAK_PATCH["rows"]:
        for xx in LEAK_PATCH["cols"]:
            leak[yy, xx, :] = BRIGHT
    p_leak = write_png("188-card-return-leak-on.png", leak)
    p_leak_off = write_png("188-card-return-leak-off.png", blank())

    # 6) Independent-hood covered version of the row-45 control spot
    hood = onr.copy()
    r = HOOD_RECT
    hood[r["y0"]:r["y1"] + 1, r["x0"]:r["x1"] + 1, :] = r["fill"]
    hood[r["y0"], r["x0"]:r["x1"] + 1, :] = r["rim"]
    hood[r["y1"], r["x0"]:r["x1"] + 1, :] = r["rim"]
    hood[r["y0"]:r["y1"] + 1, r["x0"], :] = r["rim"]
    hood[r["y0"]:r["y1"] + 1, r["x1"], :] = r["rim"]
    p_hood = write_png("188-card-return-hood-on.png", hood)

    # 7) Independently supplied hood/acquisition mask silhouette (mode L)
    mask = np.full((H, W), 255, dtype=np.uint8)          # full detector support
    mask[r["y0"]:r["y1"] + 1, r["x0"]:r["x1"] + 1] = 0   # hood silhouette
    p_mask = OUT / "188-independent-hood-mask.png"
    Image.fromarray(mask, mode="L").save(p_mask, format="PNG", optimize=True)

    paths = [p_on0, p_off0, p_onr, p_offr, p_leak, p_leak_off, p_hood, p_mask]
    for p in paths:
        manifest["files"].append({"name": p.name, "path": str(p),
                                  "bytes": p.stat().st_size, "sha256": sha256(p)})

    # ---- Self-verification: every anchor must carry the registered code ----
    def check(label, path, x, y, expected):
        c, rgb = code_at(path, x, y)
        ok = c == expected and rgb[0] == rgb[1] == rgb[2] == expected
        manifest["checks"].append({"check": label, "file": path.name, "x": x, "y": y,
                                   "expected_code": expected, "read_code": c, "ok": bool(ok)})
        if not ok:
            raise AssertionError(f"{label} failed: {path.name} ({x},{y}) code={c} want {expected}")

    for y, x in ORIG_RIDGES:
        check(f"orig ridge ({y},{x})", p_on0, x, y, BRIGHT)
    # dark background anchors at expected-but-missing positions
    for x, y in [(52, 32), (84, 32), (20, 32), (116, 32), (68, 32), (131, 45), (133, 45), (135, 45), (137, 45)]:
        check(f"orig dark anchor ({y},{x})", p_on0, x, y, DARK)
    for p in (p_off0, p_offr, p_leak_off):
        check(f"off frame dark {p.name}", p, 75, 32, DARK)
    for y, x in RET_RIDGES_SHIFTED:
        check(f"return shifted ridge ({y},{x})", p_onr, x, y, BRIGHT)
    # return filtered control window all dark on the actual pair
    for x in range(131, 138):
        check(f"return blocked control row45 col{x} on", p_onr, x, 45, DARK)
        check(f"return blocked control row45 col{x} off", p_offr, x, 45, DARK)
    # leak comparison bright exactly at 133-135 on row45
    for x in (133, 134, 135):
        check(f"leak bright row45 col{x}", p_leak, x, 45, BRIGHT)
    for x in (131, 132, 136, 137):
        check(f"leak window edge dark row45 col{x}", p_leak, x, 45, DARK)
    # hood version cover codes at row45 interior (not 185 screen ridge)
    c_hood, _ = code_at(p_hood, 134, 45)
    manifest["checks"].append({"check": "hood cover at (45,134)", "file": p_hood.name,
                               "x": 134, "y": 45, "expected_code": HOOD_RECT["fill"][0],
                               "read_code": c_hood, "ok": c_hood == HOOD_RECT["fill"][0]})
    assert c_hood == HOOD_RECT["fill"][0]
    mask_arr = np.asarray(Image.open(p_mask))
    assert mask_arr[45, 134] == 0 and mask_arr[0, 0] == 255

    n_ok = sum(1 for c in manifest["checks"] if c["ok"])
    manifest["all_checks_ok"] = n_ok == len(manifest["checks"])
    manifest["check_count"] = len(manifest["checks"])
    with open("/workspace/evidence/manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # ASCII profile preview of the key rows for the run log
    def ascii_row(path, y, x0=0, x1=149):
        arr = np.asarray(Image.open(path).convert("L"))[y, x0:x1 + 1]
        return "".join("#" if v >= 150 else ("+" if v > 60 else ".") for v in arr)
    print("All %d code checks passed." % n_ok)
    for name, p, rows in [("original-on", p_on0, [12, 18, 32, 45]),
                          ("return-on", p_onr, [12, 18, 32, 45]),
                          ("leak-on", p_leak, [45]),
                          ("hood-on", p_hood, [45])]:
        for y in rows:
            prof = ascii_row(p, y)
            marks = "".join(str((x // 10) % 10) if x % 10 == 0 else " " for x in range(W))
            tens = "".join(str(x % 10) if x % 10 == 0 else " " for x in range(W))
            print(f"\n{name} row {y:2d}")
            print("   " + tens)
            print(f"y{y:02d} " + prof)
    print("\nManifest -> /workspace/evidence/manifest.json")


if __name__ == "__main__":
    main()
