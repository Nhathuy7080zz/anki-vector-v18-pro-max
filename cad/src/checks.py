"""Kiem tra tu dong:
 1. Hinh hoc: moi solid hop le (BRepCheck), chi tiet in = 1 solid.
 2. Dam xuyen tinh (tu the mac dinh): the tich giao (boolean common) moi cap chi tiet = 0.
 3. Hanh trinh gat dau: quet goc gat min..max, nhom dau vs nhom co dinh.
 4. Hanh trinh tay nang: quet goc nang min..max, nhom tay nang vs co dinh (dau 0 deg).
 5. Luoi cheo tay nang x goc gat: tay nang vs nhom dau.
 6. Doc lai tung file STEP: so solid + hop le + the tich khop.
Ket qua: cad/export/reports/checks.json + checks.md
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # tranh loi cap phat bo nho OpenBLAS (numpy)

import json
import math
import time

import cadquery as cq
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from assembly import DEFAULT_LIFT, DEFAULT_TILT, build_parts, posed
from common import D, EXPORT, REPORTS

VOL_TOL = 1e-3  # mm^3
PRINTED_FILES = {"chassis_base", "body_shell", "head_housing", "lift_arm", "drive_train"}


def _bb(s, g=0.0):
    b = s.BoundingBox()
    return (b.xmin - g, b.ymin - g, b.zmin - g, b.xmax + g, b.ymax + g, b.zmax + g)


def _ov(a, b):
    return a[0] <= b[3] and b[0] <= a[3] and a[1] <= b[4] and b[1] <= a[4] and a[2] <= b[5] and b[2] <= a[5]


def common_vol(a: cq.Shape, b: cq.Shape) -> float:
    r = a.intersect(b)
    return r.Volume() if r is not None else 0.0


def min_dist(a: cq.Shape, b: cq.Shape) -> float:
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    d.Perform()
    return d.Value() if d.IsDone() else float("nan")


def clash_pairs(shapes_a: dict, shapes_b: dict, same=False):
    """Tra ve list (a, b, vol) co the tich giao > VOL_TOL."""
    bba = {k: _bb(v, 0.01) for k, v in shapes_a.items()}
    bbb = bba if same else {k: _bb(v, 0.01) for k, v in shapes_b.items()}
    hits, tested = [], 0
    ka = sorted(shapes_a)
    kb = sorted(shapes_b)
    for i, a in enumerate(ka):
        for b in (ka[i + 1:] if same else kb):
            if not _ov(bba[a], bbb[b]):
                continue
            tested += 1
            v = common_vol(shapes_a[a], shapes_b[b])
            if v > VOL_TOL:
                hits.append((a, b, round(v, 4)))
    return hits, tested


def frange(a, b, step):
    n = max(1, int(math.ceil((b - a) / step - 1e-9)))
    return [round(a + (b - a) * k / n, 3) for k in range(n + 1)]


def run():
    REPORTS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    P = build_parts()
    rep = {"tolerance_mm3": VOL_TOL}

    # 1. hinh hoc
    geo = []
    for n, v in sorted(P.items()):
        s = v["shape"]
        ns = len(s.Solids())
        geo.append({"part": n, "file": v["file"], "valid": bool(s.isValid()), "solids": ns,
                    "volume_mm3": round(s.Volume(), 2)})
    bad = [g for g in geo if not g["valid"] or (g["file"] in PRINTED_FILES and g["solids"] != 1)]
    rep["geometry"] = {"n_parts": len(geo), "bad": bad}
    print("[1] geometry: parts", len(geo), "bad", len(bad))

    # 1b. vo than khong co chi tiet trong nao lo ra ngoai bien (tru 2 cot co)
    from body import fins, shell_solids
    from common import union_all
    outer, _ = shell_solids()
    out_vol = P["body_outer_shell"]["shape"].cut(outer).cut(union_all(fins())).Volume()
    rep["envelope"] = {"body_volume_outside_envelope_mm3": round(out_vol, 4)}
    print("[1b] envelope: body volume outside outer profile (excl. neck fins)", round(out_vol, 4))

    # 2. dam xuyen tinh
    S = posed(P)
    hits, tested = clash_pairs(S, S, same=True)
    rep["static"] = {"pose": {"tilt_deg": DEFAULT_TILT, "lift_deg": DEFAULT_LIFT}, "pairs_tested": tested, "clashes": hits}
    print("[2] static: pairs", tested, "clashes", len(hits), hits[:10])

    groups = {g: [n for n, v in P.items() if v["group"] == g] for g in ("fixed", "head", "lift")}
    hd = D["head"]["tilt_deg"]
    ld = D["lift"]["angle_deg"]

    # 3. gat dau
    tilt_res = []
    fixed = {n: P[n]["shape"] for n in groups["fixed"]}
    for t in frange(hd["min"], hd["max"], 2.5):
        Sp = posed(P, tilt=t)
        ha = {n: Sp[n] for n in groups["head"]}
        h, k = clash_pairs(ha, fixed)
        dmin = min_dist(cq.Compound.makeCompound([Sp["head_shell"], Sp["head_back_cover"]]), P["body_outer_shell"]["shape"])
        tilt_res.append({"tilt_deg": t, "clashes": h, "pairs": k, "head_to_body_min_mm": round(dmin, 3)})
    rep["head_tilt_sweep"] = tilt_res
    print("[3] tilt sweep:", sum(len(r["clashes"]) for r in tilt_res), "clashes; min clearance",
          min(r["head_to_body_min_mm"] for r in tilt_res))

    # 4. tay nang (dau 0 deg)
    track = cq.Compound.makeCompound([P[n]["shape"] for n in groups["fixed"] if P[n]["file"] == "drive_train"])
    lift_res = []
    base = posed(P, tilt=DEFAULT_TILT)
    others = {n: base[n] for n in groups["fixed"] + groups["head"]}
    for a in frange(ld["min"], ld["max"], 2.5):
        Sp = posed(P, lift_deg=a)
        la = {n: Sp[n] for n in groups["lift"]}
        h, k = clash_pairs(la, others)
        fr = Sp["lift_frame"]
        lift_res.append({"lift_deg": a, "clashes": h, "pairs": k,
                         "to_body_min_mm": round(min_dist(fr, P["body_outer_shell"]["shape"]), 3),
                         "to_head_min_mm": round(min_dist(fr, others["head_shell"]), 3),
                         "to_track_min_mm": round(min_dist(fr, track), 3)})
    rep["lift_sweep"] = lift_res
    print("[4] lift sweep:", sum(len(r["clashes"]) for r in lift_res), "clashes; min body/head/track",
          min(r["to_body_min_mm"] for r in lift_res), min(r["to_head_min_mm"] for r in lift_res),
          min(r["to_track_min_mm"] for r in lift_res))

    # 5. luoi tay nang x gat dau
    grid = []
    worst = (1e9, None)
    for a in frange(ld["min"], ld["max"], 5.0):
        for t in frange(hd["min"], hd["max"], 5.0):
            Sp = posed(P, tilt=t, lift_deg=a)
            la = {n: Sp[n] for n in groups["lift"]}
            ha = {n: Sp[n] for n in groups["head"]}
            h, _ = clash_pairs(la, ha)
            d = min_dist(Sp["lift_frame"], cq.Compound.makeCompound([Sp["head_shell"], Sp["head_back_cover"]]))
            grid.append({"lift_deg": a, "tilt_deg": t, "clashes": h, "min_mm": round(d, 3)})
            if d < worst[0]:
                worst = (d, (a, t))
    rep["lift_x_tilt_grid"] = {"n": len(grid), "clashes": [g for g in grid if g["clashes"]],
                               "min_clearance_mm": round(worst[0], 3), "at": {"lift_deg": worst[1][0], "tilt_deg": worst[1][1]}}
    print("[5] grid:", len(grid), "poses; clashes", len(rep["lift_x_tilt_grid"]["clashes"]), "min", round(worst[0], 3), "at", worst[1])

    # 6. doc lai STEP
    step = []
    by_file = {}
    for n, v in P.items():
        by_file.setdefault(v["file"], []).append(n)
    # the tich ky vong = tong tung solid (giong cach tinh phia doc lai). Volume() cua ca compound co the lech khi cac
    # solid dung chung mat (STEP carrier tu KiCad: compound 3516.96 vs tong solid 3530.38 mm3)
    expect = {f: (sum(len(P[n]["shape"].Solids()) for n in ns), sum(s.Volume() for n in ns for s in P[n]["shape"].Solids()))
              for f, ns in by_file.items()}
    expect["full_assembly"] = (sum(e[0] for e in expect.values()), sum(e[1] for e in expect.values()))
    for f in list(by_file) + ["full_assembly"]:
        p = EXPORT / f"{f}.step"
        imp = cq.importers.importStep(str(p))
        sols = imp.solids().vals()
        valid = all(s.isValid() for s in sols)
        vol = sum(s.Volume() for s in sols)
        step.append({"file": p.name, "size_kb": p.stat().st_size // 1024, "solids": len(sols), "expected_solids": expect[f][0],
                     "all_valid": bool(valid), "volume_mm3": round(vol, 1), "expected_volume_mm3": round(expect[f][1], 1)})
        print("[6]", step[-1])
    rep["step_reimport"] = step
    rep["elapsed_s"] = round(time.time() - t0, 1)

    ok = (not bad and out_vol < VOL_TOL and not hits and not any(r["clashes"] for r in tilt_res) and not any(r["clashes"] for r in lift_res)
          and not rep["lift_x_tilt_grid"]["clashes"]
          and all(s["all_valid"] and s["solids"] == s["expected_solids"] and abs(s["volume_mm3"] - s["expected_volume_mm3"]) < 1.0 for s in step))
    rep["PASS"] = bool(ok)
    (REPORTS / "checks.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    _write_md(rep)
    print("PASS" if ok else "FAIL", "elapsed", rep["elapsed_s"], "s")
    return rep


def _write_md(rep):
    L = ["# Bao cao kiem tra CAD (tu dong - checks.py)", "",
         f"Ket qua tong: **{'PASS' if rep['PASS'] else 'FAIL'}** - nguong the tich giao {rep['tolerance_mm3']} mm^3, thoi gian {rep['elapsed_s']} s.", "",
         "## 1. Hinh hoc", f"- So chi tiet: {rep['geometry']['n_parts']}; loi (khong hop le / chi tiet in nhieu solid): {len(rep['geometry']['bad'])}",
         f"- The tich vo than lo ra ngoai bien profile (tru 2 cot co): {rep['envelope']['body_volume_outside_envelope_mm3']} mm^3", ""]
    for b in rep["geometry"]["bad"]:
        L.append(f"  - {b}")
    s = rep["static"]
    L += ["## 2. Dam xuyen tinh (tu the mac dinh)", f"- Tu the: dau {s['pose']['tilt_deg']} deg, tay nang {s['pose']['lift_deg']} deg",
          f"- So cap kiem tra (sau loc hop bao): {s['pairs_tested']}; so cap dam xuyen: {len(s['clashes'])}", ""]
    for c in s["clashes"]:
        L.append(f"  - {c[0]} x {c[1]}: {c[2]} mm^3")
    L += ["## 3. Hanh trinh gat dau", "| goc gat (deg) | dam xuyen | khe ho vo dau - vo than (mm) |", "|---:|---:|---:|"]
    for r in rep["head_tilt_sweep"]:
        L.append(f"| {r['tilt_deg']} | {len(r['clashes'])} | {r['head_to_body_min_mm']} |")
    L += ["", "## 4. Hanh trinh tay nang (dau 0 deg)", "| goc nang (deg) | dam xuyen | khe ho - than | khe ho - dau | khe ho - xich |", "|---:|---:|---:|---:|---:|"]
    for r in rep["lift_sweep"]:
        L.append(f"| {r['lift_deg']} | {len(r['clashes'])} | {r['to_body_min_mm']} | {r['to_head_min_mm']} | {r['to_track_min_mm']} |")
    g = rep["lift_x_tilt_grid"]
    L += ["", "## 5. Luoi cheo tay nang x goc gat", f"- {g['n']} tu the; dam xuyen: {len(g['clashes'])}; khe ho nho nhat tay nang - dau: {g['min_clearance_mm']} mm tai {g['at']}", ""]
    L += ["## 6. Doc lai file STEP", "| file | KB | solid | ky vong | hop le | the tich (mm^3) | ky vong |", "|---|---:|---:|---:|---|---:|---:|"]
    for r in rep["step_reimport"]:
        L.append(f"| {r['file']} | {r['size_kb']} | {r['solids']} | {r['expected_solids']} | {r['all_valid']} | {r['volume_mm3']} | {r['expected_volume_mm3']} |")
    (REPORTS / "checks.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run()
