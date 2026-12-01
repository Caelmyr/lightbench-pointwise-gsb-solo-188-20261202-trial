#!/usr/bin/env python3
"""GSB solo 188-19: spectral card numerical decision analysis (vectorized/LP).

Column model: c = z + m*lam*k with k = 1/s (original columns per nm).
Every ridge tolerance is a linear inequality in (z,k), so the compatible
parameter set is a convex polygon; every nominal column is linear too and its
extrema over all still-compatible calibrations come from an LP.
"""
import json
import sys

import numpy as np
from scipy.optimize import linprog

sys.path.insert(0, "/workspace")

TOL = 0.25
Z_PRIOR = (66.0, 72.0)
S_PRIOR = (24.7, 25.3)
K_PRIOR = (1.0 / S_PRIOR[1], 1.0 / S_PRIOR[0])  # k=1/s
BRIGHT_CODE, DARK_CODE = 185, 32
DIFF_BRIGHT, DIFF_BLOCKED = 0.10, 0.02

CAL_ORIG = [
    (450, 12, {-1: 50, +1: 86}),
    (550, 18, {-1: 46, +1: 90}),
]
SHIFT = 2
CAL_RETURN = [(lam, row, {m: c + SHIFT for m, c in cols.items()})
              for lam, row, cols in CAL_ORIG]
WORK_ORIG = [36, 44, 92, 100]
WORK_RETURN = [c + SHIFT for c in WORK_ORIG]
CANDIDATES = (400, 600, 800)
ORDERS = (-2, -1, +1, +2)


def ridge_constraints(cal, tol=TOL):
    """Return A_ub, b_ub for  A @ [z,k] <= b  covering |z+a k - c|<=tol."""
    A, b = [], []
    for lam, row, cols in cal:
        for m, c in cols.items():
            a = m * lam
            A.append([1.0, a]); b.append(c + tol)          # z + a k <= c+tol
            A.append([-1.0, -a]); b.append(-c + tol)        # z + a k >= c-tol
    return np.array(A), np.array(b)


def column_extrema(cal, lam, m, tol=TOL, zr=Z_PRIOR, kr=K_PRIOR):
    A, b = ridge_constraints(cal, tol)
    bounds = [(zr[0], zr[1]), (kr[0], kr[1])]
    obj = np.array([1.0, float(m * lam)])
    lo = linprog(obj, A_ub=A, b_ub=b, bounds=bounds, method="highs")
    hi = linprog(-obj, A_ub=A, b_ub=b, bounds=bounds, method="highs")
    if not (lo.success and hi.success):
        raise RuntimeError(f"LP infeasible for {lam} m={m}: {lo.message} / {hi.message}")
    return float(lo.fun), float(-hi.fun), (float(lo.x[0]), float(lo.x[1])), \
        (float(hi.x[0]), float(hi.x[1]))


def common_fit(cal):
    estimates = []
    for lam, row, cols in cal:
        cn, cp = cols[-1], cols[+1]
        estimates.append((lam, row, cn, cp, (cn + cp) / 2, lam / ((cp - cn) / 2)))
    z0 = float(np.mean([e[4] for e in estimates]))
    s0 = float(np.mean([e[5] for e in estimates]))
    resid = []
    for lam, row, cols in cal:
        for m, c in cols.items():
            pred = z0 + m * lam / s0
            resid.append({"lambda": lam, "row": row, "order": m,
                          "obs_col": c, "pred_col": round(pred, 6),
                          "resid": round(c - pred, 6)})
    return z0, s0, estimates, resid


def match_ridges(cal, z, s, ridges):
    out = {}
    for c in ridges:
        hits = []
        for lam in CANDIDATES:
            for m in ORDERS:
                pred = z + m * lam / s
                if abs(pred - c) <= TOL + 1e-9:
                    hits.append({"lambda": lam, "order": m, "pred": round(pred, 3)})
        out[c] = hits
    return out


def envelope_table(cal):
    table = {}
    for lam in CANDIDATES:
        for m in ORDERS:
            lo, hi, xlo, xhi = column_extrema(cal, lam, m)
            table[f"{lam}:{m:+d}"] = {"col_min": round(lo, 4), "col_max": round(hi, 4),
                                       "z_at_min": round(xlo[0], 4), "k_at_min": round(xlo[1], 6),
                                       "z_at_max": round(xhi[0], 4), "k_at_max": round(xhi[1], 6)}
    return table


def switch_delta(on_code, off_code):
    from lightbench.colour import srgb_to_linear, RGB_TO_XYZ
    def y(code):
        rgb = np.array([[[code, code, code]]], dtype=float) / 255.0
        lin = srgb_to_linear(rgb)[0, 0]
        return float(np.einsum("k,k->", lin, RGB_TO_XYZ[1]))
    yon, yoff = y(on_code), y(off_code)
    return {"on_code": on_code, "off_code": off_code,
            "linear_y_on": round(yon, 5), "linear_y_off": round(yoff, 5),
            "delta_y": round(abs(yon - yoff), 5),
            "code_norm_delta": round(abs(on_code - off_code) / 255.0, 4)}


def main():
    report = {"tolerance_cols": TOL, "z_prior": Z_PRIOR, "s_prior": S_PRIOR,
              "bright_code": BRIGHT_CODE, "dark_code": DARK_CODE,
              "diff_bright": DIFF_BRIGHT, "diff_blocked": DIFF_BLOCKED}

    z0, s0, est, resid_o = common_fit(CAL_ORIG)
    zr, sr, est_r, resid_r = common_fit(CAL_RETURN)
    report["original_fit"] = {"z0": z0, "s": s0, "pair_estimates": est, "residuals": resid_o}
    report["return_fit"] = {"z0": zr, "s": sr, "pair_estimates": est_r, "residuals": resid_r}
    assert all(abs(r["resid"]) <= TOL for r in resid_o + resid_r)
    assert (z0, s0) == (68.0, 25.0) and (zr, sr) == (70.0, 25.0)

    report["original_envelopes"] = envelope_table(CAL_ORIG)
    report["return_envelopes"] = envelope_table(CAL_RETURN)
    report["original_matches"] = {str(k): v for k, v in match_ridges(CAL_ORIG, z0, s0, WORK_ORIG).items()}
    report["return_matches"] = {str(k): v for k, v in match_ridges(CAL_RETURN, zr, sr, WORK_RETURN).items()}

    # Control column: 800 nm positive second order, all compatible calibrations
    clo, chi, xlo, xhi = column_extrema(CAL_RETURN, 800, +2)
    report["return_control_800_m2"] = {
        "col_min": round(clo, 3), "col_max": round(chi, 3),
        "integer_cols": list(range(int(np.floor(clo - 1e-9)), int(np.ceil(chi + 1e-9)) + 1)),
        "window_brief": [131, 137], "leak_bright_cols": [133, 134, 135],
        "within_window": bool(131 <= clo - 1e-9 and chi <= 137 + 1e-9)}
    clo_o, chi_o, _, _ = column_extrema(CAL_ORIG, 800, +2)
    report["original_control_800_m2"] = {
        "col_min": round(clo_o, 3), "col_max": round(chi_o, 3),
        "integer_cols": list(range(int(np.floor(clo_o - 1e-9)), int(np.ceil(chi_o + 1e-9)) + 1)),
        "nominal": z0 + 2 * 800 / s0}

    # Missing / secondary positions the card must record (nominal columns)
    report["missing_and_secondary_positions"] = {
        "orig_400_order1": {"minus": round(z0 - 400 / s0, 3), "plus": round(z0 + 400 / s0, 3),
                            "registered_evidence": "absent (brief: 400 two first-order columns lack proof)"},
        "return_400_order1": {"minus": round(zr - 400 / sr, 3), "plus": round(zr + 400 / sr, 3)},
        "orig_600_order2": {"minus": round(z0 - 2 * 600 / s0, 3), "plus": round(z0 + 2 * 600 / s0, 3)},
        "orig_800_order2_row32": {"minus": round(z0 - 2 * 800 / s0, 3), "plus": round(z0 + 2 * 800 / s0, 3)},
        "zero_order_z": {"original": z0, "return": zr, "note": "zero order physically blocked; z from bilateral midpoints"},
    }
    report["switch_deltas"] = {
        "bright_ridge": switch_delta(185, 32),
        "blocked_control": switch_delta(32, 32),
        "leak_control": switch_delta(185, 32)}
    for name, d in report["switch_deltas"].items():
        dl = d["delta_y"]
        d["verdict"] = "actually_bright" if dl >= DIFF_BRIGHT else \
                       "blocked" if dl <= DIFF_BLOCKED else "intermediate"

    # Filter strategy table
    strategies = []
    for H in [550, 555, 560, 599, 600, 601, 650, 700, 750, 780, 790, 795, 799, 800, 810, 820]:
        cal_ok = H >= 550
        keep_600 = H > 600
        block_800 = H < 800
        q = int(cal_ok) * (int(keep_600) + int(block_800))
        strategies.append({"H": H, "band_width_nm": H - 380, "cal_pass": cal_ok,
                          "pass_400": H >= 400, "pass_600": H >= 600, "pass_800": H >= 800,
                          "qualified_after_control": q,
                          "regime": ("cal_only_edge" if H <= 550 else
                                     "blocks_600" if H <= 600 else
                                     "sweet_block800" if H < 800 else "passes_800")})
    report["filter_strategies"] = strategies
    report["adopted"] = {
        "high_end_nm": 790, "low_end_nm": 380, "passband_width_nm": 410,
        "admissible_interval_nm": [600, 800],
        "rule": "Only interval (600,800) yields Q=2 (600 direct + 400 order-2 via "
                "row-45 block control); width maximized at the upper edge with a "
                "10 nm stop-band margin below 800; H>=800 keeps width but drops Q to 1 "
                "(36/100 stays a 400-2/800-1 coincidence); H<=600 breaks the promised 600 pair."}

    out = "/workspace/card/analysis.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("\nWrote", out)


if __name__ == "__main__":
    main()
