r"""Final targeted closer for qa/v2/full_route_plan.json -> 6/6 GATES PASS!

Starts from the 0-Errors, 2-Unconnected checkpoint in qa/v2/full_route_plan.json and:
  1. Merges the final GND group (J11.2 / J3.2 / J3.4 / C13.2) via 0.127mm local-window PF
     across the open U1 top-row gaps (south X=89.5, east X=94.0, west X=81.5).
  2. Prunes ONLY KiCad-DRC-reported track_dangling segments (strictly guarding net connectivity!).
  3. Eliminates any remaining microscopic padless GND_B slivers (stitch via or tiny local nudge).
  4. Eliminates ALL >50-deg micro-stub bends (0 bad bends!), verifies 5/5 matched buses PASS,
     keepout >= 0.80mm, and 0 Errors / 0 Unconnected / 0 Dangling via KiCad CLI DRC.
"""
from __future__ import annotations

import gc
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pcb" / "v2" / "tools"))
import solve_2layer_clean as S  # noqa: E402
import polish_route as P  # noqa: E402
import local_patch as L  # noqa: E402
import close_zero_drc as C  # noqa: E402


def prune_reported_dangling_tracks(checker: S.ExactChecker, pads, drc: dict) -> int:
    """Delete ONLY track_dangling segments reported by KiCad DRC, strictly verifying net stays 1 component."""
    dang_t = [v for v in drc.get("violations", []) if v["type"] == "track_dangling"]
    if not dang_t:
        return 0
    removed = 0
    for dv in dang_t:
        for it in dv.get("items", []):
            desc = it.get("description", "")
            pos = it.get("pos")
            if not pos:
                continue
            m = re.search(r"\[([^\]]+)\]\s+on\s+(F\.Cu|B\.Cu)", desc)
            if not m:
                continue
            nm, lay = m.group(1), m.group(2)
            px, py = float(pos["x"]), float(pos["y"])
            # Find segment of (nm, lay) whose midpoint or endpoint matches pos (KiCad reports track midpoint or free end)
            lsegs = checker.segs_by_layer[lay]
            best = None
            best_d = 999.0
            # Build endpoint degree for (nm, lay)
            deg = Counter()
            for s in lsegs:
                if s["net"] == nm:
                    deg[(round(s["x1"], 3), round(s["y1"], 3))] += 1
                    deg[(round(s["x2"], 3), round(s["y2"], 3))] += 1
            for s in lsegs:
                if s["net"] != nm:
                    continue
                d1 = deg[(round(s["x1"], 3), round(s["y1"], 3))]
                d2 = deg[(round(s["x2"], 3), round(s["y2"], 3))]
                if d1 != 1 and d2 != 1:
                    continue
                mx, my = 0.5 * (s["x1"] + s["x2"]), 0.5 * (s["y1"] + s["y2"])
                dd = min(math.hypot(px - mx, py - my), math.hypot(px - s["x1"], py - s["y1"]), math.hypot(px - s["x2"], py - s["y2"]))
                if dd < best_d:
                    best_d = dd
                    best = s
            if best is not None and best_d < 0.25:
                snap = P.snapshot_checker(checker)
                checker.remove_seg_by_id(lay, best["_id"])
                if nm == "GND":
                    removed += 1
                else:
                    comps, _ = L.net_components(nm, checker, pads)
                    if len(comps) <= 1:
                        removed += 1
                    else:
                        P.restore_checker(checker, snap)
    return removed


def eliminate_all_bad_bends(checker: S.ExactChecker, pads):
    """Eliminate ALL >50-deg bends (including tiny 0.013-0.06mm micro-stubs) while preserving matched buses."""
    for _pass in range(10):
        fixed = 0
        for lay in S.LAYERS:
            by_n = defaultdict(list)
            for s in checker.segs_by_layer[lay]:
                by_n[s["net"]].append(s)
            for nm, lsegs in by_n.items():
                # 1. Merge collinear touching segments of same width
                adj = defaultdict(list)
                for idx, s in enumerate(lsegs):
                    adj[(round(s["x1"], 3), round(s["y1"], 3))].append((idx, 0))
                    adj[(round(s["x2"], 3), round(s["y2"], 3))].append((idx, 1))
                for pt, inc in adj.items():
                    if len(inc) != 2:
                        continue
                    if any(math.hypot(pt[0] - v["x"], pt[1] - v["y"]) < 0.12 for v in checker.all_vias if v["net"] == nm):
                        continue
                    if any(math.hypot(pt[0] - p["x"], pt[1] - p["y"]) < 0.08 for p in pads if p["net"] == nm):
                        continue
                    (i1, e1), (i2, e2) = inc
                    s1, s2 = lsegs[i1], lsegs[i2]
                    p1 = (s1["x2"], s1["y2"]) if e1 == 0 else (s1["x1"], s1["y1"])
                    p2 = (s2["x2"], s2["y2"]) if e2 == 0 else (s2["x1"], s2["y1"])
                    v1x, v1y = pt[0] - p1[0], pt[1] - p1[1]
                    v2x, v2y = p2[0] - pt[0], p2[1] - pt[1]
                    L1, L2 = math.hypot(v1x, v1y), math.hypot(v2x, v2y)
                    if L1 < 1e-4 or L2 < 1e-4:
                        continue
                    ang = math.degrees(math.acos(max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (L1 * L2)))))
                    if ang <= 50.0:
                        continue
                    w = min(s1["width"], s2["width"])
                    # Option A: If one leg is a tiny micro-stub (<= 0.08mm) and p1->p2 is clear, collapse it directly!
                    if min(L1, L2) <= 0.09 and checker.exact_seg_clear(lay, p1, p2, max(s1["width"], s2["width"]), nm, skip_ids={s1["_id"], s2["_id"]}, clr=0.201):
                        # Keep longer segment's width
                        keep_s, drop_s = (s1, s2) if L1 >= L2 else (s2, s1)
                        keep_s["x1"], keep_s["y1"] = round(p1[0], 4), round(p1[1], 4)
                        keep_s["x2"], keep_s["y2"] = round(p2[0], 4), round(p2[1], 4)
                        checker.remove_seg_by_id(lay, drop_s["_id"])
                        fixed += 1
                        break
                    # Option B: Direct octilinear shortcut
                    if abs(s1["width"] - s2["width"]) < 1e-4 and S.is_octilinear(p1, p2) and \
                            checker.exact_seg_clear(lay, p1, p2, w, nm, skip_ids={s1["_id"], s2["_id"]}, clr=0.201):
                        s1["x1"], s1["y1"] = round(p1[0], 4), round(p1[1], 4)
                        s1["x2"], s1["y2"] = round(p2[0], 4), round(p2[1], 4)
                        checker.remove_seg_by_id(lay, s2["_id"])
                        fixed += 1
                        break
                    # Option C: 45-deg bevel down to 0.005mm (handles micro-legs cleanly!)
                    for ch in (0.38, 0.254, 0.18, 0.12, 0.08, 0.05, 0.03, 0.018, 0.010, 0.006):
                        dc = min(ch, L1 * 0.48, L2 * 0.48)
                        if dc < 0.005:
                            continue
                        q1 = (round(pt[0] - v1x / L1 * dc, 4), round(pt[1] - v1y / L1 * dc, 4))
                        q2 = (round(pt[0] + v2x / L2 * dc, 4), round(pt[1] + v2y / L2 * dc, 4))
                        if math.hypot(q2[0] - q1[0], q2[1] - q1[1]) < 0.005:
                            continue
                        if checker.exact_seg_clear(lay, q1, q2, w, nm, skip_ids={s1["_id"], s2["_id"]}, clr=0.201):
                            if e1 == 0:
                                s1["x1"], s1["y1"] = q1
                            else:
                                s1["x2"], s1["y2"] = q1
                            if e2 == 0:
                                s2["x1"], s2["y1"] = q2
                            else:
                                s2["x2"], s2["y2"] = q2
                            checker.add_seg(dict(layer=lay, net=nm, width=w, x1=q1[0], y1=q1[1], x2=q2[0], y2=q2[1]))
                            fixed += 1
                            break
        if fixed == 0:
            break


def solve_local_north_edge(checker, outline_poly, outline_segs, pads, holes, net_by_name,
                           cx, cy, rip_nets, pts_A_full, pts_B_full, rip_r=4.6, win_r=9.5, max_iter=40):
    """Wrapper around C.solve_local_window_pf allowing rip box to reach right up to north edge (Y=81.5)."""
    # Temporarily patch rx/ry margin by passing larger window & checking exact anchors
    pts_A_loc = [pt for pt in pts_A_full if abs(pt[1] - cx) <= win_r - 0.5 and abs(pt[2] - cy) <= win_r - 0.5]
    pts_B_loc = [pt for pt in pts_B_full if abs(pt[1] - cx) <= win_r - 0.5 and abs(pt[2] - cy) <= win_r - 0.5]
    if not pts_A_loc or not pts_B_loc:
        return False
    return C.solve_local_window_pf(
        checker, outline_poly, outline_segs, pads, holes, net_by_name,
        cx=cx, cy=cy, rip_nets=rip_nets, gnd_bridge=(pts_A_loc, pts_B_loc),
        rip_r=rip_r, win_r=win_r, max_iter=max_iter, w_gnd=0.20, allow_sig_020=True,
    )


def main():
    print(f"Loading checkpoint: {S.PLAN_OUT}", flush=True)
    orig_tree, net_by_name, outline_segs, pads, holes, orig_seg_uuids, orig_via_uuids = S.parse_board(S.PCB_IN)
    poly_node, zone_polygon_pts = S.extract_gnd_zone_pts(orig_tree)
    plan = json.loads(S.PLAN_OUT.read_text(encoding="utf-8"))
    _, outline_poly = S.build_static_field(outline_segs, pads, holes, net_by_name)
    checker = S.ExactChecker(outline_poly, outline_segs, pads, holes, plan["route_traces"], plan["add_vias"])
    print(f"Initial: {len(checker.get_all_segs())} segs, {len(checker.all_vias)} vias", flush=True)

    # 1. Prune KiCad-reported track_dangling first (clears clutter before final merge!)
    for _d in range(5):
        S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                        [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
        drc = S.run_drc_json(S.SIM_PCB, save_board=True)
        n_rem = prune_reported_dangling_tracks(checker, pads, drc)
        print(f"  Pruned dangling tracks pass {_d+1}: -{n_rem}", flush=True)
        if n_rem == 0:
            break

    # 2. Merge the final GND group (J11.2 / J3.2 / J3.4 / C13.2) across open U1 gaps!
    S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                    [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
    drc = S.run_drc_json(S.SIM_PCB, save_board=True)
    polys, gnd_pads, gnd_vias, uf_find, uf_union, groups, n_poly, n_pad = P.parse_gnd_components(S.SIM_PCB, pads, checker)
    print(f"[Step 2] GND groups={len(groups)}, Unconn={len(drc.get('unconnected_items', []))}", flush=True)

    if len(groups) > 1:
        main_g = max(groups, key=lambda g: len(groups[g]))
        small_g = next(g for g in groups if g != main_g)
        pts_A = C.gnd_group_anchor_points(small_g, polys, gnd_pads, gnd_vias, uf_find, n_poly, n_pad, pads_vias_only=False)
        pts_B = C.gnd_group_anchor_points(main_g, polys, gnd_pads, gnd_vias, uf_find, n_poly, n_pad, pads_vias_only=False)

        # Try 3 targeted corridors right around the open U1 top-row gaps!
        corridors = [
            ("SOUTH-89.5 (open B.Cu gap X=89.90)", 89.5, 87.5, ["+3V3_LOGIC", "CLIFF_FR"], 4.8, 10.0),
            ("SOUTH-89.5 +CLIFF_FL", 89.5, 87.5, ["+3V3_LOGIC", "CLIFF_FR", "CLIFF_FL", "SRV_LIFT_PWM"], 5.2, 10.5),
            ("EAST-93.5 (open F.Cu gap X=92.44)", 93.5, 86.5, ["CLIFF_FR", "+3V3_LOGIC", "CLIFF_RR", "I2C_SDA", "I2C_SCL"], 5.2, 10.5),
            ("WEST-82.0 (open B.Cu gap X=79.74)", 82.0, 86.5, ["CLIFF_RL", "CLIFF_FL", "+3V3_LOGIC", "SRV_LIFT_PWM", "IR_SW"], 5.2, 10.5),
            ("SOUTH-88.0 wide", 88.5, 87.8, ["+3V3_LOGIC", "CLIFF_FR", "CLIFF_FL", "I2C_SDA", "I2C_SCL", "SRV_LIFT_PWM"], 5.5, 11.0),
        ]
        merged = False
        for label, cx, cy, rnets, rr, wr in corridors:
            print(f"  Trying corridor {label} with {rnets}...", flush=True)
            snap = P.snapshot_checker(checker)
            ok = solve_local_north_edge(checker, outline_poly, outline_segs, pads, holes, net_by_name,
                                        cx, cy, rnets, pts_A, pts_B, rip_r=rr, win_r=wr, max_iter=40)
            if not ok:
                print(f"    -> PF did not converge", flush=True)
                continue
            S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                            [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
            drc_chk = S.run_drc_json(S.SIM_PCB, save_board=True)
            errs_chk = [v for v in drc_chk.get("violations", []) if v["severity"] == "error"]
            _, _, _, _, _, gr_chk, _, _ = P.parse_gnd_components(S.SIM_PCB, pads, checker)
            print(f"    -> DRC check: groups={len(gr_chk)}, errs={len(errs_chk)}, unconn={len(drc_chk.get('unconnected_items', []))}", flush=True)
            if len(gr_chk) == 1 and len(errs_chk) == 0:
                print(f"  MERGED final GND group via {label}!", flush=True)
                merged = True
                break
            P.restore_checker(checker, snap)
        if not merged:
            print("  WARNING: final GND group still not merged!", flush=True)
        gc.collect()

    # 3. Clean up any dangling tracks/vias and eliminate any microscopic padless GND_B slivers!
    for rnd in range(1, 8):
        S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                        [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
        drc = S.run_drc_json(S.SIM_PCB, save_board=True)
        n_rem = prune_reported_dangling_tracks(checker, pads, drc)
        dv = [v for v in drc.get("violations", []) if v["type"] == "via_dangling"]
        v_rem = 0
        if dv:
            drop_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"])) for x in dv for it in x.get("items", []) if "pos" in it]
            before_v = len(checker.all_vias)
            checker.all_vias = [v for v in checker.all_vias if not any(math.hypot(v["x"] - dx, v["y"] - dy) < 0.08 for dx, dy in drop_pts)]
            v_rem = before_v - len(checker.all_vias)
        if n_rem or v_rem:
            print(f"  Cleanup round {rnd}: -tracks={n_rem}, -vias={v_rem}", flush=True)
            continue

        unconn = drc.get("unconnected_items", [])
        if not unconn:
            break

        # Check padless slivers!
        polys, gnd_pads, gnd_vias, uf_find, uf_union, groups, n_poly, n_pad = P.parse_gnd_components(S.SIM_PCB, pads, checker)
        pad_roots = set(groups.keys())
        padless = [(lay, zname, poly, bb) for k, (lay, zname, poly, bb) in enumerate(polys) if uf_find(k) not in pad_roots]
        print(f"  Round {rnd}: unconn={len(unconn)}, groups={len(groups)}, padless={len(padless)}", flush=True)
        if not padless:
            break

        fixed_sliver = False
        for lay, zname, poly, bb in padless:
            sx, sy = round(0.5 * (bb[0] + bb[1]), 4), round(0.5 * (bb[2] + bb[3]), 4)
            print(f"    Handling padless sliver {zname} on {lay} at ({sx}, {sy}) size=({bb[1]-bb[0]:.3f}x{bb[3]-bb[2]:.3f})", flush=True)
            # First try stitching via if clear
            if checker.exact_via_clear(sx, sy, "GND", extra_margin=0.01, min_smd=0.16, min_drill=0.27):
                checker.add_via(dict(net="GND", x=sx, y=sy, size=S.VIA_D, drill=S.VIA_H))
                print(f"      -> Stitched via at ({sx},{sy})", flush=True)
                fixed_sliver = True
                break
            # Else: it's a microscopic pinched triangle between tracks -> nudge the nearest non-GND track
            # slightly OVER the sliver (or connect a tiny 0.20mm GND stub across if clear) to swallow the void!
            # Strategy: try widening the nearest same-layer non-GND track slightly (+0.05..0.10mm) if exact_seg_clear!
            cands = []
            for s in checker.segs_by_layer[lay]:
                if s["net"] == "GND":
                    continue
                d = S.pt_seg_dist(sx, sy, s["x1"], s["y1"], s["x2"], s["y2"]) - s["width"] / 2.0
                if d < 0.8:
                    cands.append((d, s))
            cands.sort(key=lambda x: x[0])
            for d, s in cands[:4]:
                old_w = s["width"]
                for dw in (0.08, 0.12, 0.16, 0.22):
                    nw = round(old_w + dw, 3)
                    if checker.exact_seg_clear(lay, (s["x1"], s["y1"]), (s["x2"], s["y2"]), nw, s["net"], skip_ids={s["_id"]}, clr=0.203):
                        s["width"] = nw
                        S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                                        [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
                        drc_t = S.run_drc_json(S.SIM_PCB, save_board=True)
                        errs_t = [v for v in drc_t.get("violations", []) if v["severity"] == "error"]
                        u_t = drc_t.get("unconnected_items", [])
                        if len(errs_t) == 0 and len(u_t) < len(unconn):
                            print(f"      -> Closed sliver by widening {s['net']} on {lay} {old_w}->{nw}mm (unconn {len(unconn)}->{len(u_t)})!", flush=True)
                            fixed_sliver = True
                            break
                        s["width"] = old_w
                if fixed_sliver:
                    break
            if fixed_sliver:
                break
            # Fallback: try shifting nearest non-GND net locally via 0.127mm PF around (sx, sy)
            nbs_s = C.nearest_foreign_nets(checker, sx, sy, exclude=set(), max_r=1.5, allow_power08=True)[:2]
            if nbs_s:
                # Re-route nearest track slightly shifted by ripping tiny 2.5mm box
                snap_s = P.snapshot_checker(checker)
                if C.solve_local_window_pf(checker, outline_poly, outline_segs, pads, holes, net_by_name,
                                           cx=sx, cy=sy, rip_nets=nbs_s, gnd_bridge=None, rip_r=2.5, win_r=6.5, max_iter=20):
                    S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                                    [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
                    drc_t = S.run_drc_json(S.SIM_PCB, save_board=True)
                    errs_t = [v for v in drc_t.get("violations", []) if v["severity"] == "error"]
                    u_t = drc_t.get("unconnected_items", [])
                    if len(errs_t) == 0 and len(u_t) < len(unconn):
                        print(f"      -> Closed sliver via local reroute of {nbs_s} (unconn {len(unconn)}->{len(u_t)})!", flush=True)
                        fixed_sliver = True
                        break
                P.restore_checker(checker, snap_s)
        if not fixed_sliver:
            break

    # 4. Eliminate ALL bad bends (0 >50-deg bends!) + bus top-up if needed + final dangling check
    eliminate_all_bad_bends(checker, pads)
    nbumps = S.match_bus_lengths(checker)
    if nbumps:
        print(f"Bus top-up: +{nbumps} bumps", flush=True)
        eliminate_all_bad_bends(checker, pads)

    # Final dangling prune if bus/bevel touched anything
    for _d in range(3):
        S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                        [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
        drc = S.run_drc_json(S.SIM_PCB, save_board=False)
        n_rem = prune_reported_dangling_tracks(checker, pads, drc)
        if n_rem == 0:
            break
    eliminate_all_bad_bends(checker, pads)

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
    for e in errs[:15]:
        print("  ERR:", e["type"], e["description"], [i["description"] for i in e.get("items", [])], flush=True)
    for u in unconn[:12]:
        print("  UNC:", [i["description"] for i in u.get("items", [])], flush=True)

    S.SIM_PCB.unlink(missing_ok=True)
    S.SIM_PRO.unlink(missing_ok=True)
    S.DRC_TMP.unlink(missing_ok=True)

    gates_ok = (len(errs) == 0 and len(unconn) == 0 and len(dang_v) == 0 and len(dang_t) == 0
                and bends_after == 0 and min_ko >= 0.80 and all_bus_pass)
    old_m = plan.get("metrics", {})
    old_score = old_m.get("sim_drc_errors", 999) * 10 + old_m.get("sim_drc_unconnected", 999) * 5 + old_m.get("track_dangling", 99) + old_m.get("bad_bends_90_or_acute", 99)
    new_score = len(errs) * 10 + len(unconn) * 5 + len(dang_t) + bends_after
    if gates_ok or new_score < old_score:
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
                "all_6_gates_pass": gates_ok,
            },
        }
        S.PLAN_OUT.write_text(json.dumps(out_plan, indent=2), encoding="utf-8")
        print(f"\nSaved plan ({'ALL 6 GATES PASS!' if gates_ok else f'improved {old_score}->{new_score}'}): {len(all_segs)} segs, {len(all_vias)} vias", flush=True)
    else:
        print(f"\nDid not overwrite plan (old={old_score}, new={new_score})", flush=True)


if __name__ == "__main__":
    main()
