"""GD4: kiem tra lap carrier PCB (pcb/v1/export/mainboard.step, dat o z_bottom theo dimensions.json) trong khung CAD v2.
Voi tung khoi (board + tung linh kien co model 3D) cua carrier: the tich giao va khe ho nho nhat toi moi chi tiet
lan can o tu the mac dinh. Tiep xuc mat (gia do sau, tru vit) = khe 0, giao 0 -> hop le.
Ghi cad/export/reports/carrier_fit.json + in bang.

    python carrier_fit.py
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import json
import time

from assembly import build_parts, posed
from checks import VOL_TOL, _bb, _ov, common_vol, min_dist
from common import REPORTS

NEAR = 3.0   # mm: chi do khe ho voi chi tiet co hop bao cach carrier < NEAR


def run():
    t0 = time.time()
    S = posed(build_parts())
    car = S.pop("dummy_carrier_pcb")
    blocks = car.Solids()
    rows = []
    for n, s in sorted(S.items()):
        sb = _bb(s)
        if not _ov(_bb(car, NEAR), sb):
            continue
        best = None
        vol = 0.0
        for k, blk in enumerate(blocks):
            if not _ov(_bb(blk, NEAR), sb):
                continue
            d = min_dist(blk, s)
            v = common_vol(blk, s) if d < 1e-6 else 0.0
            vol += v
            if best is None or d < best[0]:
                b = blk.BoundingBox()
                best = (d, k, [round(b.xmin, 1), round(b.xmax, 1), round(b.ymin, 1), round(b.ymax, 1),
                               round(b.zmin, 2), round(b.zmax, 2)])
        if best is None:
            continue
        rows.append({"part": n, "min_mm": round(best[0], 3), "common_mm3": round(vol, 4),
                     "carrier_block": best[1], "carrier_block_bbox_xyz": best[2]})
    rows.sort(key=lambda r: (r["common_mm3"] <= VOL_TOL, r["min_mm"]))
    bad = [r for r in rows if r["common_mm3"] > VOL_TOL]
    rep = {"PASS": not bad, "n_blocks": len(blocks), "near_mm": NEAR, "parts": rows, "clashes": bad,
           "note": "khe 0 + giao 0 = tiep xuc mat (do/kep), hop le", "seconds": round(time.time() - t0, 1)}
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "carrier_fit.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    for r in rows:
        print(f"  {r['part']:28s} khe {r['min_mm']:7.3f} mm  giao {r['common_mm3']:9.4f} mm3  khoi {r['carrier_block']:2d} {r['carrier_block_bbox_xyz']}")
    print("carrier_fit:", "PASS" if rep["PASS"] else f"FAIL ({len(bad)} chi tiet giao)", f"{rep['seconds']} s")
    return rep


if __name__ == "__main__":
    run()
