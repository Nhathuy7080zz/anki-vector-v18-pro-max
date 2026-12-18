r"""Fix all 34 pad-AABB corner clips in qa/v2/full_route_plan.json with ZERO via changes.

Root cause: Konnect-EDA's route_trace pre-check approximates circular/oval pads as
axis-aligned bounding boxes (size_x x size_y), refusing any segment whose distance
to the pad's AABB is <= width / 2.

This script repairs ONLY those segments (without moving/adding/deleting any of the
182 already-placed vias), verifies ALL 7 gates (0 pad/via AABB touches, 0 SIM DRC
errors, 0 unconnected, 0 dangling, 0 90/acute bends, 5/5 matched buses PASS,
antenna keepout >= 0.80 mm), and saves the verified qa/v2/full_route_plan.json.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pcb" / "v2" / "tools"))
import solve_2layer_clean as S  # noqa: E402
import finish_zero_drc as F  # noqa: E402

PCB_PATH = S.PCB_IN
PLAN_PATH = S.PLAN_OUT


def parse_aabb_pads(pcb_txt: str):
    pads = []
    for blk in pcb_txt.split("\n\t(footprint ")[1:]:
        rm = re.search(r'\(property "Reference" "([^"]+)"', blk)
        ref = rm.group(1) if rm else "?"
        am = re.search(r"\(at ([\d.\-]+) ([\d.\-]+)(?: ([\d.\-]+))?\)", blk)
        fx, fy, frot = float(am.group(1)), float(am.group(2)), float(am.group(3) or 0)
        rad = math.radians(-frot)
        ca, sa = math.cos(rad), math.sin(rad)
        for pm in re.finditer(
            r'\(pad "([^"]*)" (\S+) (\S+)\s+\(at ([\d.\-]+) ([\d.\-]+)(?: ([\d.\-]+))?\)\s+\(size ([\d.\-]+) ([\d.\-]+)\)(.*?)\n\t\t\)',
            blk,
            re.S,
        ):
            pnum, ptype, pshape = pm.group(1), pm.group(2), pm.group(3)
            lx, ly = float(pm.group(4)), float(pm.group(5))
            prot = float(pm.group(6)) if pm.group(6) is not None else frot
            sx, sy = float(pm.group(7)), float(pm.group(8))
            rest = pm.group(9)
            nm = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', rest)
            net = nm.group(1) if nm else ""
            lm = re.search(r"\(layers ([^)]+)\)", rest)
            layers = lm.group(1) if lm else ""
            ax = fx + lx * ca - ly * sa
            ay = fy + lx * sa + ly * ca
            tot_rot = prot % 180
            hx, hy = (sy / 2.0, sx / 2.0) if abs(tot_rot - 90) < 1 else (sx / 2.0, sy / 2.0)
            pads.append({
                "ref": ref, "num": pnum, "x": ax, "y": ay, "hx": hx, "hy": hy,
                "net": net, "layers": layers, "shape": pshape,
            })
    return pads


def seg_rect_dist(x1, y1, x2, y2, cx, cy, hx, hy):
    minx, maxx, miny, maxy = cx - hx, cx + hx, cy - hy, cy + hy
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    hit = True
    for p, q in [(-dx, x1 - minx), (dx, maxx - x1), (-dy, y1 - miny), (dy, maxy - y1)]:
        if p == 0:
            if q < 0:
                hit = False
                break
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    hit = False
                    break
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    hit = False
                    break
                if r < t1:
                    t1 = r
    if hit:
        return 0.0

    def pt_seg(px, py, ax, ay, bx, by):
        vx, vy = bx - ax, by - ay
        l2 = vx * vx + vy * vy
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2)) if l2 > 0 else 0.0
        return math.hypot(px - (ax + t * vx), py - (ay + t * vy))

    def pt_rect(px, py):
        return math.hypot(px - max(minx, min(px, maxx)), py - max(miny, min(py, maxy)))

    return min(
        [pt_rect(x1, y1), pt_rect(x2, y2)]
        + [pt_seg(rx, ry, x1, y1, x2, y2) for rx, ry in [(minx, miny), (maxx, miny), (maxx, maxy), (minx, maxy)]]
    )


def pt_seg_dist(px, py, x1, y1, x2, y2):
    vx, vy = x2 - x1, y2 - y1
    l2 = vx * vx + vy * vy
    t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / l2)) if l2 > 0 else 0.0
    return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))


def seg_seg_dist(ax, ay, bx, by, cx, cy, dx, dy):
    def cross(ox, oy, px, py, qx, qy):
        return (px - ox) * (qy - oy) - (py - oy) * (qx - ox)

    def on_seg(px, py, qx, qy, rx, ry):
        return (min(px, rx) - 1e-9 <= qx <= max(px, rx) + 1e-9) and (min(py, ry) - 1e-9 <= qy <= max(py, ry) + 1e-9)

    c1 = cross(ax, ay, bx, by, cx, cy)
    c2 = cross(ax, ay, bx, by, dx, dy)
    c3 = cross(cx, cy, dx, dy, ax, ay)
    c4 = cross(cx, cy, dx, dy, bx, by)
    if (
        (c1 * c2 < 0 and c3 * c4 < 0)
        or (abs(c1) < 1e-9 and on_seg(ax, ay, cx, cy, bx, by))
        or (abs(c2) < 1e-9 and on_seg(ax, ay, dx, dy, bx, by))
        or (abs(c3) < 1e-9 and on_seg(cx, cy, ax, ay, dx, dy))
        or (abs(c4) < 1e-9 and on_seg(cx, cy, bx, by, dx, dy))
    ):
        return 0.0
    return min(
        pt_seg_dist(ax, ay, cx, cy, dx, dy),
        pt_seg_dist(bx, by, cx, cy, dx, dy),
        pt_seg_dist(cx, cy, ax, ay, bx, by),
        pt_seg_dist(dx, dy, ax, ay, bx, by),
    )


def r4(v):
    return round(float(v), 4)


def pkey(x, y):
    return (round(x, 3), round(y, 3))


def is_octilinear(x1, y1, x2, y2):
    dx, dy = abs(x2 - x1), abs(y2 - y1)
    if dx < 1e-4 and dy < 1e-4:
        return False
    if dx < 1e-3 or dy < 1e-3:
        return True
    return abs(dx - dy) < 2e-3


def bend_ok(ax, ay, bx, by, cx, cy):
    """Return True if turn angle at B from A->B to B->C is <= 50 deg (octilinear straight or 45-deg)."""
    v1x, v1y = bx - ax, by - ay
    v2x, v2y = cx - bx, cy - by
    l1, l2 = math.hypot(v1x, v1y), math.hypot(v2x, v2y)
    if l1 < 1e-4 or l2 < 1e-4:
        return False
    cos_a = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (l1 * l2)))
    return math.degrees(math.acos(cos_a)) <= 50.0


def find_aabb_hits(traces, aabb_pads, vias, margin=0.006):
    pad_hits = []
    via_hits = []
    for i, t in enumerate(traces):
        hw = t["width"] / 2.0
        for p in aabb_pads:
            if p["net"] == t["net"]:
                continue
            if "*.Cu" not in p["layers"] and t["layer"] not in p["layers"]:
                continue
            d = seg_rect_dist(t["x1"], t["y1"], t["x2"], t["y2"], p["x"], p["y"], p["hx"], p["hy"])
            if d <= hw + margin:
                pad_hits.append((i, p, d, hw))
        for v in vias:
            if v["net"] == t["net"]:
                continue
            d = seg_rect_dist(t["x1"], t["y1"], t["x2"], t["y2"], v["x"], v["y"], 0.3, 0.3)
            if d <= hw + margin:
                via_hits.append((i, v, d, hw))
    return pad_hits, via_hits


def seg_clear_all(x1, y1, x2, y2, layer, net, width, traces, skip_idxs, aabb_pads, vias,
                  outline_segs, aabb_margin=0.008, drc_clr=0.205):
    if math.hypot(x2 - x1, y2 - y1) < 0.02:
        return False
    if not is_octilinear(x1, y1, x2, y2):
        return False
    hw = width / 2.0
    # Antenna keepout check (keep >= 0.85 mm)
    ax0, ax1, ay0, ay1 = S.ANT_KO
    for k in range(5):
        px = x1 + (x2 - x1) * k / 4.0
        py = y1 + (y2 - y1) * k / 4.0
        dko = math.hypot(max(ax0 - px, 0.0, px - ax1), max(ay0 - py, 0.0, py - ay1)) - hw
        if dko < 0.85:
            return False
    # Edge clearance check (>= 0.31 mm)
    for p_a, p_b in outline_segs:
        ox1, oy1 = p_a
        ox2, oy2 = p_b
        if seg_seg_dist(x1, y1, x2, y2, ox1, oy1, ox2, oy2) - hw < 0.31:
            return False
    # Pad AABB + true DRC clearance
    for p in aabb_pads:
        if p["net"] == net:
            continue
        if "*.Cu" not in p["layers"] and layer not in p["layers"]:
            continue
        dr = seg_rect_dist(x1, y1, x2, y2, p["x"], p["y"], p["hx"], p["hy"])
        if dr <= hw + aabb_margin:
            return False
        if p["shape"] == "circle":
            dc = pt_seg_dist(p["x"], p["y"], x1, y1, x2, y2) - p["hx"] - hw
            if dc < drc_clr:
                return False
        else:
            if dr - hw < drc_clr:
                return False
    # Via clearance
    for v in vias:
        if v["net"] == net:
            continue
        if seg_rect_dist(x1, y1, x2, y2, v["x"], v["y"], 0.3, 0.3) <= hw + aabb_margin:
            return False
        if pt_seg_dist(v["x"], v["y"], x1, y1, x2, y2) - 0.3 - hw < drc_clr:
            return False
    # Other-net traces on same layer
    for i, ot in enumerate(traces):
        if i in skip_idxs or ot["layer"] != layer or ot["net"] == net:
            continue
        if seg_seg_dist(x1, y1, x2, y2, ot["x1"], ot["y1"], ot["x2"], ot["y2"]) - hw - ot["width"] / 2.0 < drc_clr:
            return False
    return True


def build_adj(traces):
    adj = defaultdict(list)
    for i, t in enumerate(traces):
        adj[(t["net"], t["layer"], pkey(t["x1"], t["y1"]))].append((i, 1))
        adj[(t["net"], t["layer"], pkey(t["x2"], t["y2"]))].append((i, 2))
    return adj


def try_repair_segment(idx, pad, traces, aabb_pads, vias, fixed_pts, outline_segs):
    """Try geometric shifts/bypasses at full width first; fallback to bounded local pin-throat neck."""
    t = traces[idx]
    net, layer, w = t["net"], t["layer"], t["width"]
    p1 = (t["x1"], t["y1"])
    p2 = (t["x2"], t["y2"])
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    adj = build_adj(traces)
    n1 = [e for e in adj[(net, layer, pkey(*p1))] if e[0] != idx]
    n2 = [e for e in adj[(net, layer, pkey(*p2))] if e[0] != idx]
    f1 = (net, pkey(*p1)) in fixed_pts
    f2 = (net, pkey(*p2)) in fixed_pts

    # --- Strategy 1: 45-degree diagonal segment with 2 unfixed degree-2 neighbors ---
    if abs(abs(dx) - abs(dy)) < 2e-3 and abs(dx) > 0.01 and len(n1) == 1 and len(n2) == 1 and not f1 and not f2:
        i1, e1 = n1[0]
        i2, e2 = n2[0]
        t1, t2 = traces[i1], traces[i2]
        o1 = (t1["x2"], t1["y2"]) if e1 == 1 else (t1["x1"], t1["y1"])
        o2 = (t2["x2"], t2["y2"]) if e2 == 1 else (t2["x1"], t2["y1"])
        t1_h, t1_v = abs(p1[1] - o1[1]) < 1e-3, abs(p1[0] - o1[0]) < 1e-3
        t2_h, t2_v = abs(p2[1] - o2[1]) < 1e-3, abs(p2[0] - o2[0]) < 1e-3

        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L
        mx, my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
        if (mx - pad["x"]) * nx + (my - pad["y"]) * ny < 0:
            nx, ny = -nx, -ny
        sx = 1.0 if nx > 0 else -1.0
        sy = 1.0 if ny > 0 else -1.0

        # Subcase 1a: V-45-H or H-45-V
        if (t1_v and t2_h) or (t1_h and t2_v):
            for step in [0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.25, 0.30]:
                if t1_v and t2_h:
                    np1 = (r4(p1[0]), r4(p1[1] + sy * step))
                    np2 = (r4(p2[0] + sx * step), r4(p2[1]))
                else:
                    np1 = (r4(p1[0] + sx * step), r4(p1[1]))
                    np2 = (r4(p2[0]), r4(p2[1] + sy * step))
                skip = {idx, i1, i2}
                if (
                    bend_ok(*o1, *np1, *np2) and bend_ok(*np1, *np2, *o2)
                    and seg_clear_all(*np1, *np2, layer, net, w, traces, skip, aabb_pads, vias, outline_segs)
                    and seg_clear_all(*o1, *np1, layer, net, t1["width"], traces, skip, aabb_pads, vias, outline_segs)
                    and seg_clear_all(*o2, *np2, layer, net, t2["width"], traces, skip, aabb_pads, vias, outline_segs)
                ):
                    t["x1"], t["y1"], t["x2"], t["y2"] = np1[0], np1[1], np2[0], np2[1]
                    if e1 == 1: t1["x1"], t1["y1"] = np1
                    else: t1["x2"], t1["y2"] = np1
                    if e2 == 1: t2["x1"], t2["y1"] = np2
                    else: t2["x2"], t2["y2"] = np2
                    return "geom_VH"

        # Subcase 1b: V-45-V (slide both endpoints along Y) or H-45-H (slide both endpoints along X)
        if (t1_v and t2_v) or (t1_h and t2_h):
            for step in [0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.25, 0.30]:
                if t1_v and t2_v:
                    np1 = (r4(p1[0]), r4(p1[1] + sy * step))
                    np2 = (r4(p2[0]), r4(p2[1] + sy * step))
                else:
                    np1 = (r4(p1[0] + sx * step), r4(p1[1]))
                    np2 = (r4(p2[0] + sx * step), r4(p2[1]))
                skip = {idx, i1, i2}
                if (
                    bend_ok(*o1, *np1, *np2) and bend_ok(*np1, *np2, *o2)
                    and seg_clear_all(*np1, *np2, layer, net, w, traces, skip, aabb_pads, vias, outline_segs)
                    and seg_clear_all(*o1, *np1, layer, net, t1["width"], traces, skip, aabb_pads, vias, outline_segs)
                    and seg_clear_all(*o2, *np2, layer, net, t2["width"], traces, skip, aabb_pads, vias, outline_segs)
                ):
                    t["x1"], t["y1"], t["x2"], t["y2"] = np1[0], np1[1], np2[0], np2[1]
                    if e1 == 1: t1["x1"], t1["y1"] = np1
                    else: t1["x2"], t1["y2"] = np1
                    if e2 == 1: t2["x1"], t2["y1"] = np2
                    else: t2["x2"], t2["y2"] = np2
                    return "geom_VV_HH"

    # --- Strategy 2: H or V segment clipping pad AABB corner -> shift sideways along its normal ---
    is_h = abs(dy) < 1e-3 and abs(dx) > 0.01
    is_v = abs(dx) < 1e-3 and abs(dy) > 0.01
    if (is_h or is_v) and len(n1) == 1 and len(n2) == 1 and not f1 and not f2:
        i1, e1 = n1[0]
        i2, e2 = n2[0]
        t1, t2 = traces[i1], traces[i2]
        o1 = (t1["x2"], t1["y2"]) if e1 == 1 else (t1["x1"], t1["y1"])
        o2 = (t2["x2"], t2["y2"]) if e2 == 1 else (t2["x1"], t2["y1"])
        # Can slide p1 along t1's direction and p2 along t2's direction if t1 and t2 are 45-deg or orthogonal!
        d1x, d1y = p1[0] - o1[0], p1[1] - o1[1]
        d2x, d2y = p2[0] - o2[0], p2[1] - o2[1]
        if is_h:
            sign = 1.0 if ((p1[1] + p2[1]) / 2.0 - pad["y"]) >= 0 else -1.0
            if abs(d1y) > 1e-3 and abs(d2y) > 1e-3:
                for step in [0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.22]:
                    ny_val = r4(p1[1] + sign * step)
                    # Slide along t1 and t2 lines to reach y = ny_val
                    np1 = (r4(p1[0] + (d1x / d1y) * (ny_val - p1[1])), ny_val)
                    np2 = (r4(p2[0] + (d2x / d2y) * (ny_val - p2[1])), ny_val)
                    skip = {idx, i1, i2}
                    if (
                        bend_ok(*o1, *np1, *np2) and bend_ok(*np1, *np2, *o2)
                        and seg_clear_all(*np1, *np2, layer, net, w, traces, skip, aabb_pads, vias, outline_segs)
                        and seg_clear_all(*o1, *np1, layer, net, t1["width"], traces, skip, aabb_pads, vias, outline_segs)
                        and seg_clear_all(*o2, *np2, layer, net, t2["width"], traces, skip, aabb_pads, vias, outline_segs)
                    ):
                        t["x1"], t["y1"], t["x2"], t["y2"] = np1[0], np1[1], np2[0], np2[1]
                        if e1 == 1: t1["x1"], t1["y1"] = np1
                        else: t1["x2"], t1["y2"] = np1
                        if e2 == 1: t2["x1"], t2["y1"] = np2
                        else: t2["x2"], t2["y2"] = np2
                        return "geom_H_shift"
        elif is_v:
            sign = 1.0 if ((p1[0] + p2[0]) / 2.0 - pad["x"]) >= 0 else -1.0
            if abs(d1x) > 1e-3 and abs(d2x) > 1e-3:
                for step in [0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.22]:
                    nx_val = r4(p1[0] + sign * step)
                    np1 = (nx_val, r4(p1[1] + (d1y / d1x) * (nx_val - p1[0])))
                    np2 = (nx_val, r4(p2[1] + (d2y / d2x) * (nx_val - p2[0])))
                    skip = {idx, i1, i2}
                    if (
                        bend_ok(*o1, *np1, *np2) and bend_ok(*np1, *np2, *o2)
                        and seg_clear_all(*np1, *np2, layer, net, w, traces, skip, aabb_pads, vias, outline_segs)
                        and seg_clear_all(*o1, *np1, layer, net, t1["width"], traces, skip, aabb_pads, vias, outline_segs)
                        and seg_clear_all(*o2, *np2, layer, net, t2["width"], traces, skip, aabb_pads, vias, outline_segs)
                    ):
                        t["x1"], t["y1"], t["x2"], t["y2"] = np1[0], np1[1], np2[0], np2[1]
                        if e1 == 1: t1["x1"], t1["y1"] = np1
                        else: t1["x2"], t1["y2"] = np1
                        if e2 == 1: t2["x1"], t2["y1"] = np2
                        else: t2["x2"], t2["y2"] = np2
                        return "geom_V_shift"

    # --- Strategy 3: 45-deg segment with 1 fixed endpoint (via/pad) and 1 unfixed H/V neighbor ---
    # Replace p_fixed -> p_free with 2-segment octilinear path p_fixed -> p_mid -> p_free'
    if abs(abs(dx) - abs(dy)) < 2e-3 and abs(dx) > 0.05:
        for fixed_end in (1, 2):
            if fixed_end == 1 and (f1 or len(n1) == 0) and len(n2) == 1 and not f2:
                pf, pu, nu = p1, p2, n2[0]
            elif fixed_end == 2 and (f2 or len(n2) == 0) and len(n1) == 1 and not f1:
                pf, pu, nu = p2, p1, n1[0]
            else:
                continue
            iu, eu = nu
            tu = traces[iu]
            ou = (tu["x2"], tu["y2"]) if eu == 1 else (tu["x1"], tu["y1"])
            tu_h, tu_v = abs(pu[1] - ou[1]) < 1e-3, abs(pu[0] - ou[0]) < 1e-3
            if not (tu_h or tu_v):
                continue
            # Vector from fixed to free
            vx, vy = pu[0] - pf[0], pu[1] - pf[1]
            sx_v = 1.0 if vx > 0 else -1.0
            sy_v = 1.0 if vy > 0 else -1.0
            # Try exiting pf along H (dx=step, dy=0) or V (dx=0, dy=step) and then 45-deg to npu on tu
            for exit_axis in ("H", "V"):
                for step in [0.10, 0.12, 0.15, 0.18, 0.20, 0.25, 0.30, 0.35]:
                    if exit_axis == "H":
                        # pf -> pm = (pf.x + s*step, pf.y), then 45-deg to npu on tu
                        for s_dir in (sx_v, -sx_v):
                            pm = (r4(pf[0] + s_dir * step), r4(pf[1]))
                            if tu_h:
                                # npu has y = pu.y; 45-deg from pm: |npu.x - pm.x| = |pu.y - pm.y|
                                dy45 = abs(pu[1] - pm[1])
                                npu = (r4(pm[0] + sx_v * dy45), r4(pu[1]))
                            else:
                                # tu is V: npu has x = pu.x; 45-deg from pm: |npu.y - pm.y| = |pu.x - pm.x|
                                dx45 = abs(pu[0] - pm[0])
                                npu = (r4(pu[0]), r4(pm[1] + sy_v * dx45))
                            skip = {idx, iu}
                            if (
                                bend_ok(*pf, *pm, *npu) and bend_ok(*pm, *npu, *ou)
                                and seg_clear_all(*pf, *pm, layer, net, w, traces, skip, aabb_pads, vias, outline_segs)
                                and seg_clear_all(*pm, *npu, layer, net, w, traces, skip, aabb_pads, vias, outline_segs)
                                and seg_clear_all(*ou, *npu, layer, net, tu["width"], traces, skip, aabb_pads, vias, outline_segs)
                            ):
                                t["x1"], t["y1"], t["x2"], t["y2"] = pf[0], pf[1], pm[0], pm[1]
                                traces.append({"layer": layer, "net": net, "width": w, "x1": pm[0], "y1": pm[1], "x2": npu[0], "y2": npu[1]})
                                if eu == 1: tu["x1"], tu["y1"] = npu
                                else: tu["x2"], tu["y2"] = npu
                                return "geom_fixed_H"
                    else:
                        for s_dir in (sy_v, -sy_v):
                            pm = (r4(pf[0]), r4(pf[1] + s_dir * step))
                            if tu_h:
                                dy45 = abs(pu[1] - pm[1])
                                npu = (r4(pm[0] + sx_v * dy45), r4(pu[1]))
                            else:
                                dx45 = abs(pu[0] - pm[0])
                                npu = (r4(pu[0]), r4(pm[1] + sy_v * dx45))
                            skip = {idx, iu}
                            if (
                                bend_ok(*pf, *pm, *npu) and bend_ok(*pm, *npu, *ou)
                                and seg_clear_all(*pf, *pm, layer, net, w, traces, skip, aabb_pads, vias, outline_segs)
                                and seg_clear_all(*pm, *npu, layer, net, w, traces, skip, aabb_pads, vias, outline_segs)
                                and seg_clear_all(*ou, *npu, layer, net, tu["width"], traces, skip, aabb_pads, vias, outline_segs)
                            ):
                                t["x1"], t["y1"], t["x2"], t["y2"] = pf[0], pf[1], pm[0], pm[1]
                                traces.append({"layer": layer, "net": net, "width": w, "x1": pm[0], "y1": pm[1], "x2": npu[0], "y2": npu[1]})
                                if eu == 1: tu["x1"], tu["y1"] = npu
                                else: tu["x2"], tu["y2"] = npu
                                return "geom_fixed_V"

    # --- Strategy 4 (Priority 2): Bounded local pin-throat neck ONLY for short (<= 2.2 mm) pin-adjacent stubs ---
    seg_len = math.hypot(dx, dy)
    d_now = seg_rect_dist(p1[0], p1[1], p2[0], p2[1], pad["x"], pad["y"], pad["hx"], pad["hy"])
    if seg_len <= 2.2:
        cands = []
        if net in ("+5V_ACT", "+VBAT", "+5V_BOARD", "+VBAT_IN"):
            if w > 0.50:
                cands = [0.70, 0.60, 0.55, 0.50]
        elif net.startswith("MOT_L_") or net.startswith("MOT_R_"):
            if net.endswith("_A") or net.endswith("_B"):
                cands = [0.55, 0.50]
        elif net in ("+3V3_LOGIC", "+5V_LOGIC"):
            if seg_len <= 1.2:
                cands = [0.46, 0.44, 0.40]
        else:
            if w > 0.20:
                cands = [0.20]
        for cw in cands:
            if cw < w and d_now > cw / 2.0 + 0.008:
                if seg_clear_all(p1[0], p1[1], p2[0], p2[1], layer, net, cw, traces, {idx}, aabb_pads, vias, outline_segs):
                    t["width"] = cw
                    return f"neck_{w}->{cw}"

    return None


def main():
    pcb_txt = PCB_PATH.read_text(encoding="utf-8")
    aabb_pads = parse_aabb_pads(pcb_txt)
    orig_tree, net_by_name, outline_segs, pads, holes, orig_seg_uuids, orig_via_uuids = S.parse_board(PCB_PATH)
    poly_node, zone_polygon_pts = S.extract_gnd_zone_pts(orig_tree)
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))

    traces = [dict(t) for t in plan["route_traces"]]
    vias = [dict(v) for v in plan["add_vias"]]  # NEVER MODIFIED!

    fixed_pts = {(p["net"], pkey(p["x"], p["y"])) for p in aabb_pads} | {(v["net"], pkey(v["x"], v["y"])) for v in vias}

    pad_hits, via_hits = find_aabb_hits(traces, aabb_pads, vias, margin=0.006)
    print(f"Initial AABB hits (margin=0.006): pads={len(pad_hits)}, vias={len(via_hits)}", flush=True)

    # Pre-pass: clean collinear-diagonal slides & staircase simplification for the 4 multi-segment chains
    # 1) CLIFF_FL F.Cu [467..476]: replace staircase around U1.9 with clean V -> 45 (through via 87.614,88.189) -> H
    drop_idxs = set()
    if (
        traces[467]["net"] == "CLIFF_FL" and traces[476]["net"] == "CLIFF_FL"
        and abs(traces[467]["x1"] - 87.487) < 1e-3 and abs(traces[475]["x2"] - 88.757) < 1e-3
    ):
        traces[467]["x2"], traces[467]["y2"] = 87.487, 88.062
        traces[468] = {"layer": "F.Cu", "net": "CLIFF_FL", "width": 0.25, "x1": 87.487, "y1": 88.062, "x2": 87.614, "y2": 88.189}
        traces[469] = {"layer": "F.Cu", "net": "CLIFF_FL", "width": 0.25, "x1": 87.614, "y1": 88.189, "x2": 87.868, "y2": 88.443}
        traces[470] = {"layer": "F.Cu", "net": "CLIFF_FL", "width": 0.25, "x1": 87.868, "y1": 88.443, "x2": 88.757, "y2": 88.443}
        drop_idxs.update({471, 472, 473, 474, 475, 476})

    # 2) MOT_L_B F.Cu [84..87]: merge collinear 45-deg [85,86] and slide outward by 0.14 mm at full 0.60 width
    if traces[84]["net"] == "MOT_L_B" and traces[87]["net"] == "MOT_L_B":
        # (72.12, 113.208)->(72.12, 112.052) -> (72.742, 111.43) -> (74.406, 111.43)
        traces[84]["y2"] = 112.052
        traces[85] = {"layer": "F.Cu", "net": "MOT_L_B", "width": 0.6, "x1": 72.12, "y1": 112.052, "x2": 72.742, "y2": 111.43}
        traces[87]["x1"] = 72.742
        drop_idxs.add(86)

    # 3) +5V_BOARD B.Cu [1010..1014]: slide collinear 45-deg [1011,1012,1013] by +0.12 mm right at full 0.80 width
    if traces[1010]["net"] == "+5V_BOARD" and traces[1014]["net"] == "+5V_BOARD":
        traces[1010]["x2"] = 70.462
        traces[1011] = {"layer": "B.Cu", "net": "+5V_BOARD", "width": 0.8, "x1": 70.462, "y1": 115.24, "x2": 71.732, "y2": 116.51}
        traces[1014]["x1"] = 71.732
        drop_idxs.update({1012, 1013})

    # 4) CLIFF_RR B.Cu [1456..1460]: merge collinear 45-deg [1457,1458,1459] and slide outward by 0.14 mm
    if traces[1456]["net"] == "CLIFF_RR" and traces[1460]["net"] == "CLIFF_RR":
        traces[1456]["x2"] = 93.316
        traces[1457] = {"layer": "B.Cu", "net": "CLIFF_RR", "width": 0.25, "x1": 93.316, "y1": 86.03, "x2": 92.567, "y2": 86.779}
        traces[1460]["y1"] = 86.779
        drop_idxs.update({1458, 1459})

    if drop_idxs:
        traces = [t for i, t in enumerate(traces) if i not in drop_idxs]
        print(f"Pre-pass simplified {len(drop_idxs)} collinear/staircase segments -> {len(traces)} segs", flush=True)

    # Multi-pass repair
    stats = Counter()
    for p_iter in range(3):
        pad_hits, via_hits = find_aabb_hits(traces, aabb_pads, vias, margin=0.002)
        if not pad_hits:
            break
        progressed = 0
        for idx, pad, d0, hw0 in list(pad_hits):
            if idx >= len(traces):
                continue
            t = traces[idx]
            if seg_rect_dist(t["x1"], t["y1"], t["x2"], t["y2"], pad["x"], pad["y"], pad["hx"], pad["hy"]) > t["width"] / 2.0 + 0.002:
                continue
            res = try_repair_segment(idx, pad, traces, aabb_pads, vias, fixed_pts, outline_segs)
            if res:
                stats[res] += 1
                progressed += 1
        print(f"Pass {p_iter + 1}: repaired={progressed}", flush=True)
        if progressed == 0:
            break

    print("Repair breakdown:", dict(stats), flush=True)
    rem_pad, rem_via = find_aabb_hits(traces, aabb_pads, vias, margin=0.0005)
    print(f"Remaining AABB hits (margin=0.0005): pads={len(rem_pad)}, vias={len(rem_via)}", flush=True)
    for idx, pad, d, hw in rem_pad:
        t = traces[idx]
        adj = build_adj(traces)
        n1 = [e for e in adj[(t["net"], t["layer"], pkey(t["x1"], t["y1"]))] if e[0] != idx]
        n2 = [e for e in adj[(t["net"], t["layer"], pkey(t["x2"], t["y2"]))] if e[0] != idx]
        print(
            f"  REM [{idx:4d}] {t['net']:12s} {t['layer']} w={t['width']} "
            f"({t['x1']},{t['y1']})->({t['x2']},{t['y2']}) vs {pad['ref']}.{pad['num']} "
            f"d={d:.4f} hw={hw:.3f} deg=({len(n1)},{len(n2)})",
            flush=True,
        )

    if rem_pad or rem_via:
        print("NOT ALL AABB HITS CLEARED — inspecting before overwriting!", flush=True)
        sys.exit(2)

    # Full 7-gate verification using solve_2layer_clean + real kicad-cli pcb drc
    bends = S.count_bad_bends(traces, vias, pads, verbose=True)
    bus_report = {}
    all_bus_pass = True
    print("\n=== Bus Length Report ===", flush=True)
    for bname, (bnets, limit) in S.MATCHED_BUSES.items():
        lens = {
            nm: round(sum(math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"]) for s in traces if s["net"] == nm), 2)
            for nm in bnets
        }
        dl = round(max(lens.values()) - min(lens.values()), 2) if lens else 0.0
        ok_b = dl <= limit
        all_bus_pass = all_bus_pass and ok_b
        bus_report[bname] = {"lengths_mm": lens, "delta_mm": dl, "limit_mm": limit, "pass": ok_b}
        print(f"  {bname:8s}: {lens}  delta={dl:.2f} mm (limit {limit:.1f} mm) {'PASS' if ok_b else 'FAIL'}", flush=True)

    ax0, ax1, ay0, ay1 = S.ANT_KO
    min_ko = 99.0
    for s in traces:
        for k in range(5):
            x = s["x1"] + (s["x2"] - s["x1"]) * k / 4.0
            y = s["y1"] + (s["y2"] - s["y1"]) * k / 4.0
            d = math.hypot(max(ax0 - x, 0.0, x - ax1), max(ay0 - y, 0.0, y - ay1)) - s["width"] / 2.0
            min_ko = min(min_ko, d)
    print(f"Min track-edge distance to ANTENNA_KEEPOUT: {min_ko:.3f} mm", flush=True)
    print(f"Final 90/acute bends: {bends}", flush=True)

    S.write_sim_pcb(orig_tree, net_by_name, traces, vias, poly_node)
    sim_drc = S.run_drc_json(S.SIM_PCB, save_board=False)
    errs = [v for v in sim_drc.get("violations", []) if v["severity"] == "error"]
    warns = [v for v in sim_drc.get("violations", []) if v["severity"] == "warning"]
    unconn = sim_drc.get("unconnected_items", [])
    dang_v = [v for v in (errs + warns) if v["type"] == "via_dangling"]
    dang_t = [v for v in (errs + warns) if v["type"] == "track_dangling"]

    print("\n=== 7-GATE SIM DRC RESULT ===", flush=True)
    print(f"  AABB hits:   pads={len(rem_pad)}, vias={len(rem_via)}", flush=True)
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

    gates_ok = (
        len(rem_pad) == 0 and len(rem_via) == 0
        and len(errs) == 0 and len(unconn) == 0
        and len(dang_v) == 0 and len(dang_t) == 0
        and bends == 0 and min_ko >= 0.80 and all_bus_pass
    )
    if gates_ok:
        plan["route_traces"] = traces
        plan["add_vias"] = vias
        plan["metrics"] = {
            "legacy_delete_vias": len(plan.get("delete_vias", [])),
            "legacy_delete_traces": len(plan.get("delete_traces", [])),
            "new_vias": len(vias),
            "new_traces": len(traces),
            "pad_aabb_hits": 0,
            "via_aabb_hits": 0,
            "bad_bends_90_or_acute": bends,
            "min_antenna_keepout_mm": round(min_ko, 3),
            "bus_lengths": bus_report,
            "sim_drc_errors": len(errs),
            "sim_drc_unconnected": len(unconn),
            "via_dangling": len(dang_v),
            "track_dangling": len(dang_t),
            "all_6_gates_pass": True,
            "all_7_gates_pass": True,
        }
        PLAN_PATH.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        print(f"\nALL 7 GATES PASS! Updated {PLAN_PATH} ({len(traces)} segs, {len(vias)} vias unchanged)", flush=True)
    else:
        print("\nGATE CHECK FAILED — did NOT overwrite full_route_plan.json!", flush=True)
        sys.exit(2)


if __name__ == "__main__":
    main()
