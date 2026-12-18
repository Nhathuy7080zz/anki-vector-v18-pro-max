r"""Final 20-second surgical closure for qa/v2/full_route_plan.json -> 6/6 GATES PASS!

1. Adds 1 verified GND stitching via at (68.905, 95.699) connecting C3.2 GND_THERMAL_B to F.Cu.
2. Trims the exact 4 KiCad-reported track_dangling T-junction overhangs cleanly.
3. Runs eliminate_all_bad_bends to guarantee 0 >50-deg bends while keeping 5/5 matched buses PASS.
4. Verifies ALL 6 gates via real kicad-cli pcb drc --refill-zones --severity-all on SIM_PCB,
   deletes temp files, and saves qa/v2/full_route_plan.json with all_6_gates_pass=True.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pcb" / "v2" / "tools"))
import solve_2layer_clean as S  # noqa: E402
import finish_zero_drc as F  # noqa: E402


def trim_exact_segment(checker: S.ExactChecker, layer: str, net: str,
                       old_p1: tuple[float, float], old_p2: tuple[float, float],
                       new_p1: tuple[float, float], new_p2: tuple[float, float]) -> bool:
    for s in checker.segs_by_layer[layer]:
        if s["net"] != net:
            continue
        match_fwd = (math.hypot(s["x1"] - old_p1[0], s["y1"] - old_p1[1]) < 0.01 and
                     math.hypot(s["x2"] - old_p2[0], s["y2"] - old_p2[1]) < 0.01)
        match_rev = (math.hypot(s["x2"] - old_p1[0], s["y2"] - old_p1[1]) < 0.01 and
                     math.hypot(s["x1"] - old_p2[0], s["y1"] - old_p2[1]) < 0.01)
        if match_fwd or match_rev:
            s["x1"], s["y1"] = round(new_p1[0], 4), round(new_p1[1], 4)
            s["x2"], s["y2"] = round(new_p2[0], 4), round(new_p2[1], 4)
            return True
    return False


def main():
    orig_tree, net_by_name, outline_segs, pads, holes, orig_seg_uuids, orig_via_uuids = S.parse_board(S.PCB_IN)
    poly_node, zone_polygon_pts = S.extract_gnd_zone_pts(orig_tree)
    plan = json.loads(S.PLAN_OUT.read_text(encoding="utf-8"))
    _, outline_poly = S.build_static_field(outline_segs, pads, holes, net_by_name)
    checker = S.ExactChecker(outline_poly, outline_segs, pads, holes, plan["route_traces"], plan["add_vias"])
    print(f"Loaded: {len(checker.get_all_segs())} segs, {len(checker.all_vias)} vias", flush=True)

    # 1. Add 1 verified GND stitching via for C3.2 GND_THERMAL_B
    via_added = False
    for vx, vy in ((68.905, 95.699), (68.905, 95.572), (68.905, 95.826), (69.032, 95.572), (69.032, 95.699)):
        if checker.exact_via_clear(vx, vy, "GND", extra_margin=0.01, min_smd=0.16, min_drill=0.27):
            checker.add_via(dict(net="GND", x=vx, y=vy, size=S.VIA_D, drill=S.VIA_H))
            print(f"Added C3.2 stitching via at ({vx}, {vy})", flush=True)
            via_added = True
            break
    if not via_added:
        print("WARNING: Could not add C3.2 stitching via!", flush=True)

    # 2. Trim the 4 exact T-junction track_dangling overhangs
    trims = [
        ("F.Cu", "I2C_SDA",      (101.965, 86.03),  (100.822, 86.03),  (101.5078, 86.03),  (100.822, 86.03)),
        ("F.Cu", "SRV_HEAD_PWM", (89.138, 104.826), (86.979, 104.826), (89.138, 104.826),  (87.4588, 104.826)),
        ("F.Cu", "MOT_L_IN1",    (80.883, 92.761),  (81.518, 93.396),  (81.137, 93.015),   (81.518, 93.396)),
        ("B.Cu", "MOT_L_IN2",    (86.979, 101.651), (88.63, 100.0),    (87.4743, 101.1557), (88.63, 100.0)),
    ]
    for lay, nm, o1, o2, n1, n2 in trims:
        ok = trim_exact_segment(checker, lay, nm, o1, o2, n1, n2)
        print(f"  Trimmed {nm} on {lay}: {ok}", flush=True)

    # 3. Eliminate any >50-deg corner introduced by trimming
    F.eliminate_all_bad_bends(checker, pads)

    all_segs = checker.get_all_segs()
    all_vias = [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias]
    bends_after = S.count_bad_bends(all_segs, all_vias, pads, verbose=True)

    bus_report = {}
    all_bus_pass = True
    print("\n=== Final Bus Length Report ===", flush=True)
    for bname, (bnets, limit) in S.MATCHED_BUSES.items():
        lens = {nm: round(sum(math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"]) for s in all_segs if s["net"] == nm), 2) for nm in bnets}
        dl = round(max(lens.values()) - min(lens.values()), 2) if lens else 0.0
        ok_b = dl <= limit
        all_bus_pass = all_bus_pass and ok_b
        bus_report[bname] = {"lengths_mm": lens, "delta_mm": dl, "limit_mm": limit, "pass": ok_b}
        print(f"  {bname:8s}: {lens}  delta={dl:.2f} mm (limit {limit:.1f} mm) {'PASS' if ok_b else 'CHECK'}", flush=True)

    ax0, ax1, ay0, ay1 = S.ANT_KO
    min_ko = 99.0
    for s in all_segs:
        for k in range(5):
            x = s["x1"] + (s["x2"] - s["x1"]) * k / 4
            y = s["y1"] + (s["y2"] - s["y1"]) * k / 4
            d = math.hypot(max(ax0 - x, 0.0, x - ax1), max(ay0 - y, 0.0, y - ay1)) - s["width"] / 2.0
            min_ko = min(min_ko, d)
    print(f"Min track-edge distance to ANTENNA_KEEPOUT: {min_ko:.3f} mm", flush=True)
    print(f"Final 90/acute bends: {bends_after}", flush=True)

    S.write_sim_pcb(orig_tree, net_by_name, all_segs, all_vias, poly_node)
    sim_drc = S.run_drc_json(S.SIM_PCB, save_board=False)
    errs = [v for v in sim_drc.get("violations", []) if v["severity"] == "error"]
    warns = [v for v in sim_drc.get("violations", []) if v["severity"] == "warning"]
    unconn = sim_drc.get("unconnected_items", [])
    dang_v = [v for v in (errs + warns) if v["type"] == "via_dangling"]
    dang_t = [v for v in (errs + warns) if v["type"] == "track_dangling"]
    print(f"\n=== FINAL 6-GATE SIM DRC RESULT ===", flush=True)
    print(f"  Errors:      {len(errs)} {dict(Counter(v['type'] for v in errs))}", flush=True)
    print(f"  Warnings:    {len(warns)} {dict(Counter(v['type'] for v in warns))}", flush=True)
    print(f"  Unconnected: {len(unconn)}", flush=True)
    print(f"  Dangling:    vias={len(dang_v)}, tracks={len(dang_t)}", flush=True)
    for e in errs[:10]:
        print("  ERR:", e["type"], e["description"], [i["description"] for i in e.get("items", [])], flush=True)
    for u in unconn[:10]:
        print("  UNC:", [i["description"] for i in u.get("items", [])], flush=True)
    for dt in dang_t[:10]:
        print("  DT:", [i["description"] for i in dt.get("items", [])], flush=True)

    S.SIM_PCB.unlink(missing_ok=True)
    S.SIM_PRO.unlink(missing_ok=True)
    S.DRC_TMP.unlink(missing_ok=True)

    gates_ok = (len(errs) == 0 and len(unconn) == 0 and len(dang_v) == 0 and len(dang_t) == 0
                and bends_after == 0 and min_ko >= 0.80 and all_bus_pass)
    if gates_ok:
        out_plan = {
            "delete_vias": orig_via_uuids,
            "delete_traces": orig_seg_uuids,
            "add_vias": all_vias,
            "route_traces": all_segs,
            "zone_polygon_pts": zone_polygon_pts,
            "metrics": {
                "legacy_delete_vias": len(orig_via_uuids),
                "legacy_delete_traces": len(orig_seg_uuids),
                "new_vias": len(all_vias),
                "new_traces": len(all_segs),
                "bad_bends_90_or_acute": bends_after,
                "min_antenna_keepout_mm": round(min_ko, 3),
                "bus_lengths": bus_report,
                "sim_drc_errors": len(errs),
                "sim_drc_unconnected": len(unconn),
                "via_dangling": len(dang_v),
                "track_dangling": len(dang_t),
                "all_6_gates_pass": True,
            },
        }
        S.PLAN_OUT.write_text(json.dumps(out_plan, indent=2), encoding="utf-8")
        print(f"\nALL 6 GATES PASS! Saved qa/v2/full_route_plan.json ({len(all_segs)} segs, {len(all_vias)} vias)", flush=True)
    else:
        print("\nNOT ALL GATES PASSED — did not overwrite full_route_plan.json!", flush=True)
        sys.exit(2)


if __name__ == "__main__":
    main()
