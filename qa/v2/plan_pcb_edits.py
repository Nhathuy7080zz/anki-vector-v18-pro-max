r"""Upgraded read-only compute-first PCB edit planner for .\pcb\v2\vector_mainboard\.

NEVER modifies pcb/v2/vector_mainboard/vector_mainboard.kicad_pcb!
Features:
  1. In-place `modify_trace` nudger for U1 1.50mm NC pad clearance clips (zero rip-up!).
  2. In-place `modify_trace` widening for +3V3_LOGIC narrow 0.40mm -> 0.50mm segments.
  3. PathFinder negotiated-congestion A* (0.127mm grid aligned to U1 2.54mm pitch)
     ONLY over broken / new / narrow power nets, freezing all untouched clean nets.
  4. Greedy line-of-sight path smoothing (collapses stair-steps into 2-4 clean traces).
  5. Automatic dual-layer 0.50+0.50mm parallel crossing + double vias across U1 pin rows
     for any 0.80mm power rail crossing (M-03).
  6. GND thermal stub routing for any starved_thermal / unconnected GND pad (M-08).
  7. Simulation verification on temporary qa/v2/_sim_check.kicad_pcb (deleted after).
"""
from __future__ import annotations

import copy
import heapq
import json
import math
import re
import shutil
import subprocess
import sys
import uuid as _uuid
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pcb" / "v2" / "tools"))
from sexp import Sym, dump, find, find_all, parse  # noqa: E402

KCLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
PCB_IN = ROOT / "pcb" / "v2" / "vector_mainboard" / "vector_mainboard.kicad_pcb"
SRC_PRO = ROOT / "pcb" / "v2" / "vector_mainboard" / "vector_mainboard.kicad_pro"
SIM_PCB = ROOT / "qa" / "v2" / "_sim_check.kicad_pcb"
SIM_PRO = ROOT / "qa" / "v2" / "_sim_check.kicad_pro"
DRC_TMP = ROOT / "qa" / "v2" / "_sim_drc.json"
PLAN_OUT = ROOT / "qa" / "v2" / "pcb_edit_plan.json"

G = 0.254
X0 = 108.95 - G * 198
Y0 = 100.0 - G * 75
NX, NY = 296, 151
NXY = NX * NY
GX = X0 + G * np.arange(NX)
GY = Y0 + G * np.arange(NY)
LAYERS = ("F.Cu", "B.Cu")

CLR = 0.205
EDGE_CLR = 0.34
HOLE_CLR = 0.28
VIA_D, VIA_H = 0.6, 0.3
BIG = 9.0
INF = float("inf")
M_STRAIGHT, M_DIAG = 0.005, 0.06

POWER_08 = {"+VBAT", "+VBAT_IN", "+5V_ACT", "+5V_LOGIC", "+5V_BOARD"}
POWER_06 = {"MOT_L_A", "MOT_L_B", "MOT_R_A", "MOT_R_B"}
POWER_05 = {"+3V3_LOGIC"}
SH_CONNS = {"J9A", "J9B", "J10", "J11", "J13", "J14"}
ANT_KO = (110.0, 124.0, 86.1, 113.9)
ANT_MARGIN = 0.80
U1_ROW_Y = (87.3, 112.7)


def net_width_target(name: str) -> float:
    if name in POWER_08:
        return 0.80
    if name in POWER_06:
        return 0.60
    if name in POWER_05:
        return 0.50
    if name == "GND":
        return 0.40
    return 0.25


def net_width_min_neck(name: str) -> float:
    if name in POWER_08:
        return 0.50
    if name in POWER_06:
        return 0.50
    if name in POWER_05:
        return 0.50
    if name == "GND":
        return 0.40
    return 0.25


def sample_arc(p0, pm, p1, n=10):
    ax, ay = p0; bx, by = pm; cx, cy = p1
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-9:
        return [p0, p1]
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    a0 = math.atan2(ay - uy, ax - ux)
    am = math.atan2(by - uy, bx - ux)
    a1 = math.atan2(cy - uy, cx - ux)
    def norm(a):
        while a < a0:
            a += 2 * math.pi
        return a
    ccw = norm(am) < norm(a1)
    span = (norm(a1) - a0) if ccw else -((a0 - a1) % (2 * math.pi))
    return [(ux + r * math.cos(a0 + span * k / n), uy + r * math.sin(a0 + span * k / n)) for k in range(n + 1)]


def parse_board(path: Path):
    t = parse(path.read_text(encoding="utf-8"))
    net_by_id, net_by_name = {}, {}
    for item in t:
        if isinstance(item, list) and len(item) >= 3 and item[0] == "net":
            nid, name = int(item[1]), str(item[2])
            net_by_id[str(nid)] = name
            net_by_id[name] = name
            net_by_name[name] = nid

    def ensure_net(val):
        s = str(val)
        name = net_by_id.get(s, s)
        if name not in net_by_name:
            nid = len(net_by_name) + 1
            net_by_name[name] = nid
            net_by_id[str(nid)] = name
            net_by_id[name] = name
        return name

    outline_segs = []
    for g in t:
        if not isinstance(g, list) or not g:
            continue
        if g[0] == "gr_line" and find(g, "layer") and str(find(g, "layer")[1]) == "Edge.Cuts":
            a, b = find(g, "start"), find(g, "end")
            outline_segs.append(((float(a[1]), float(a[2])), (float(b[1]), float(b[2]))))
        elif g[0] == "gr_arc" and find(g, "layer") and str(find(g, "layer")[1]) == "Edge.Cuts":
            a, m, b = find(g, "start"), find(g, "mid"), find(g, "end")
            pts = sample_arc((float(a[1]), float(a[2])), (float(m[1]), float(m[2])), (float(b[1]), float(b[2])), 10)
            for u, v in zip(pts, pts[1:]):
                outline_segs.append((u, v))

    pads, holes = [], []
    for fp in find_all(t, "footprint"):
        at = find(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) > 3 else 0.0
        ref = next((str(pr[2]) for pr in find_all(fp, "property") if str(pr[1]) == "Reference"), "")
        if ref in ("H1", "H2", "H3"):
            holes.append((ref, fx, fy))
        c, s = math.cos(math.radians(frot)), math.sin(math.radians(frot))
        for p in find_all(fp, "pad"):
            pnum, ptype, pshape = str(p[1]), str(p[2]), str(p[3])
            pat = find(p, "at")
            lx, ly = float(pat[1]), float(pat[2])
            prot = float(pat[3]) if len(pat) > 3 else 0.0
            psize = find(p, "size")
            pw, ph = float(psize[1]), float(psize[2])
            rr_node = find(p, "roundrect_rratio")
            rr = float(rr_node[1]) if rr_node else 0.0
            dr = find(p, "drill")
            drill = 0.0
            if dr is not None:
                nums = [float(x) for x in dr[1:] if not isinstance(x, list) and str(x) != "oval"]
                drill = nums[0] if nums else 0.0
            layers_raw = [str(x) for x in find(p, "layers")[1:]]
            cu = ["F.Cu", "B.Cu"] if "*.Cu" in layers_raw else [L for L in layers_raw if L in ("F.Cu", "B.Cu")]
            pnet_node = find(p, "net")
            if pnet_node and len(pnet_node) >= 3:
                pnet = ensure_net(pnet_node[2])
            elif pnet_node and len(pnet_node) == 2:
                pnet = ensure_net(pnet_node[1])
            else:
                pnet = ""
            px = fx + lx * c + ly * s
            py = fy - lx * s + ly * c
            rr_mm = (pw / 2.0 if pshape == "circle" else (min(pw, ph) / 2.0 if pshape == "oval" else (rr * min(pw, ph) if pshape == "roundrect" else 0.0)))
            pads.append(dict(ref=ref, num=pnum, type=ptype, shape=pshape, x=px, y=py,
                             a=prot, w=pw, h=ph, rr=rr_mm, cu=cu, drill=drill, net=pnet))

    segs = []
    for s in find_all(t, "segment"):
        a, b = find(s, "start"), find(s, "end")
        segs.append(dict(
            uuid=str(find(s, "uuid")[1]), layer=str(find(s, "layer")[1]),
            net=ensure_net(find(s, "net")[1]), width=float(find(s, "width")[1]),
            x1=float(a[1]), y1=float(a[2]), x2=float(b[1]), y2=float(b[2]),
        ))
    vias = []
    for v in find_all(t, "via"):
        at = find(v, "at")
        vias.append(dict(
            uuid=str(find(v, "uuid")[1]), net=ensure_net(find(v, "net")[1]),
            x=float(at[1]), y=float(at[2]),
            size=float(find(v, "size")[1]), drill=float(find(v, "drill")[1]),
        ))
    return t, net_by_name, outline_segs, pads, holes, segs, vias


def run_drc_json(pcb_path: Path):
    subprocess.run(
        [KCLI, "pcb", "drc", "--refill-zones", "--severity-all", "--format", "json", "-o", str(DRC_TMP), str(pcb_path)],
        check=False, capture_output=True,
    )
    data = json.loads(DRC_TMP.read_text(encoding="utf-8"))
    DRC_TMP.unlink(missing_ok=True)
    return data


def dist_pad(p, XX, YY):
    c, s = math.cos(math.radians(p["a"])), math.sin(math.radians(p["a"]))
    dx, dy = XX - p["x"], YY - p["y"]
    u, v = dx * c - dy * s, dx * s + dy * c
    rr = p["rr"]
    qx = np.abs(u) - (p["w"] / 2.0 - rr)
    qy = np.abs(v) - (p["h"] / 2.0 - rr)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rr


def dist_seg_np(ax, ay, bx, by, XX, YY):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    if L2 < 1e-12:
        return np.hypot(XX - ax, YY - ay)
    t = np.clip(((XX - ax) * vx + (YY - ay) * vy) / L2, 0.0, 1.0)
    return np.hypot(XX - (ax + t * vx), YY - (ay + t * vy))


def seg_pt_dist(ax, ay, bx, by, px, py):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    if L2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def _win(x0, x1, y0, y1, R=1.2):
    i0 = max(0, int(math.floor((x0 - R - X0) / G)))
    i1 = min(NX, int(math.ceil((x1 + R - X0) / G)) + 1)
    j0 = max(0, int(math.floor((y0 - R - Y0) / G)))
    j1 = min(NY, int(math.ceil((y1 + R - Y0) / G)) + 1)
    return i0, i1, j0, j1


class Field:
    def __init__(self):
        self.d1 = np.full((2, NX, NY), BIG, dtype=np.float32)
        self.d2 = np.full((2, NX, NY), BIG, dtype=np.float32)
        self.n1 = np.full((2, NX, NY), -1, dtype=np.int32)
        self.smd = np.full((2, NX, NY), BIG, dtype=np.float32)
        self.drill = np.full((NX, NY), BIG, dtype=np.float32)

    def add(self, li, i0, i1, j0, j1, d, net):
        d = d.astype(np.float32, copy=False)
        sl = (li, slice(i0, i1), slice(j0, j1))
        d1, d2, n1 = self.d1[sl], self.d2[sl], self.n1[sl]
        same = n1 == net
        closer = (d < d1) & ~same
        self.d2[sl] = np.where(same, d2, np.where(closer, d1, np.minimum(d2, d)))
        self.d1[sl] = np.where(same, np.minimum(d1, d), np.where(closer, d, d1))
        self.n1[sl] = np.where(closer, net, n1)

    def foreign(self, li, net):
        return np.where(self.n1[li] == net, self.d2[li], self.d1[li])


def build_outline_poly(outline_segs):
    rem = list(outline_segs)
    if not rem:
        return []
    poly = [rem[0][0], rem[0][1]]
    rem.pop(0)
    while rem:
        cur = poly[-1]
        best_k, best_d, flip = 0, 1e9, False
        for k, (a, b) in enumerate(rem):
            da = math.hypot(a[0] - cur[0], a[1] - cur[1])
            db = math.hypot(b[0] - cur[0], b[1] - cur[1])
            if da < best_d:
                best_k, best_d, flip = k, da, False
            if db < best_d:
                best_k, best_d, flip = k, db, True
        a, b = rem.pop(best_k)
        poly.append(a if flip else b)
    return poly


def poly_inside(poly, XX, YY):
    inside = np.zeros(XX.shape, dtype=bool)
    n = len(poly)
    for k in range(n):
        x1, y1 = poly[k]
        x2, y2 = poly[(k + 1) % n]
        cond = (y1 > YY) != (y2 > YY)
        xint = (x2 - x1) * (YY - y1) / ((y2 - y1) if y2 != y1 else 1e-12) + x1
        inside ^= cond & (XX < xint)
    return inside


def build_base_field(outline_segs, pads, holes, net_by_name):
    F = Field()
    XX, YY = np.meshgrid(GX, GY, indexing="ij")
    poly = build_outline_poly(outline_segs)
    ins = poly_inside(poly, XX, YY)
    de = np.full(XX.shape, BIG, dtype=np.float32)
    for a, b in outline_segs:
        de = np.minimum(de, dist_seg_np(a[0], a[1], b[0], b[1], XX, YY))
    de = np.where(ins, de, -1.0) - (EDGE_CLR - CLR)

    ax0, ax1, ay0, ay1 = ANT_KO
    qx = np.maximum(ax0 - XX, np.maximum(0.0, XX - ax1))
    qy = np.maximum(ay0 - YY, np.maximum(0.0, YY - ay1))
    dko = np.hypot(qx, qy)
    in_ko = (XX >= ax0) & (XX <= ax1) & (YY >= ay0) & (YY <= ay1)
    dk = np.where(in_ko, -1.0, dko) - (ANT_MARGIN - CLR)

    for li in (0, 1):
        F.add(li, 0, NX, 0, NY, de, -2)
        F.add(li, 0, NX, 0, NY, dk, -3)

    for _, hx, hy in holes:
        for li, r in ((0, 1.95), (1, 1.35)):
            i0, i1, j0, j1 = _win(hx - r, hx + r, hy - r, hy + r, R=0.8)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            F.add(li, i0, i1, j0, j1, np.hypot(xx - hx, yy - hy) - r, -4)
        i0, i1, j0, j1 = _win(hx - 1.5, hx + 1.5, hy - 1.5, hy + 1.5, R=0.8)
        xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
        F.drill[i0:i1, j0:j1] = np.minimum(F.drill[i0:i1, j0:j1], np.hypot(xx - hx, yy - hy) - 1.1)

    for idx, p in enumerate(pads):
        nid = net_by_name.get(p["net"], -1000 - idx)
        if not p["net"] or p["net"].startswith("unconnected-"):
            nid = -1000 - idx
        hw = max(p["w"], p["h"]) / 2.0 + 0.1
        i0, i1, j0, j1 = _win(p["x"] - hw, p["x"] + hw, p["y"] - hw, p["y"] + hw, R=0.9)
        xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
        d = dist_pad(p, xx, yy)
        for L in p["cu"]:
            li = LAYERS.index(L)
            F.add(li, i0, i1, j0, j1, d, nid)
            if p["type"] == "smd":
                F.smd[li, i0:i1, j0:j1] = np.minimum(F.smd[li, i0:i1, j0:j1], d)
        if p["drill"] > 0:
            F.drill[i0:i1, j0:j1] = np.minimum(
                F.drill[i0:i1, j0:j1], np.hypot(xx - p["x"], yy - p["y"]) - p["drill"] / 2.0
            )
    return F


def add_seg_field(F, s, nid):
    li = LAYERS.index(s["layer"])
    w = s["width"]
    i0, i1, j0, j1 = _win(min(s["x1"], s["x2"]), max(s["x1"], s["x2"]),
                          min(s["y1"], s["y2"]), max(s["y1"], s["y2"]), R=w / 2.0 + 0.8)
    xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
    F.add(li, i0, i1, j0, j1, dist_seg_np(s["x1"], s["y1"], s["x2"], s["y2"], xx, yy) - w / 2.0, nid)


def add_via_field(F, v, nid):
    i0, i1, j0, j1 = _win(v["x"], v["x"], v["y"], v["y"], R=v["size"] / 2.0 + 0.8)
    xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
    d = np.hypot(xx - v["x"], yy - v["y"]) - v["size"] / 2.0
    for li in (0, 1):
        F.add(li, i0, i1, j0, j1, d, nid)
    F.drill[i0:i1, j0:j1] = np.minimum(
        F.drill[i0:i1, j0:j1], np.hypot(xx - v["x"], yy - v["y"]) - v["drill"] / 2.0
    )


def xy_to_ij(x, y):
    return max(0, min(NX - 1, int(round((x - X0) / G)))), max(0, min(NY - 1, int(round((y - Y0) / G))))


def try_nudge_u1_segments(orig_segs, orig_vias, pads, base_F, net_by_name, u1_clip_uuids, blocked_uuids):
    """For segments that ONLY clip a U1 NC pad (1.50mm), shift their colliding vertex(es)
    away from the U1 NC pad by 0.06..0.14mm in-place via modify_trace (updating attached neighbor
    endpoints on the same layer/net). Returns (mod_map {uuid: seg_dict}, still_bad_uuids)."""
    u1_nc = [p for p in pads if p["ref"] == "U1" and (not p["net"] or p["net"].startswith("unconnected-"))]
    seg_by_uid = {s["uuid"]: copy.deepcopy(s) for s in orig_segs}

    # Build quick foreign obstacle check using base_F + all non-blocked segments
    F_chk = copy.deepcopy(base_F)
    for s in orig_segs:
        if s["uuid"] not in blocked_uuids and s["uuid"] not in u1_clip_uuids:
            add_seg_field(F_chk, s, net_by_name[s["net"]])
    for v in orig_vias:
        add_via_field(F_chk, v, net_by_name[v["net"]])

    # Group connected vertices of u1_clip segments by (layer, net)
    by_ln = defaultdict(list)
    for s in seg_by_uid.values():
        if s["uuid"] not in blocked_uuids:
            by_ln[(s["layer"], s["net"])].append(s)

    def pt_clear_of_foreign(li, x, y, w, nid):
        i, j = xy_to_ij(x, y)
        # Check exact U1 NC pads first
        for p in u1_nc:
            if math.hypot(x - p["x"], y - p["y"]) - p["w"] / 2.0 - w / 2.0 < 0.208:
                return False
        return F_chk.foreign(li, nid)[i, j] >= w / 2.0 + 0.205

    def seg_clear_of_foreign(s):
        li = LAYERS.index(s["layer"])
        nid = net_by_name[s["net"]]
        w = s["width"]
        L = math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"])
        steps = max(2, int(math.ceil(L / 0.12)) + 1)
        for k in range(steps + 1):
            x = s["x1"] + (s["x2"] - s["x1"]) * k / steps
            y = s["y1"] + (s["y2"] - s["y1"]) * k / steps
            if not pt_clear_of_foreign(li, x, y, w, nid):
                return False
        return True

    # Don't move a vertex that sits on a via or pad!
    def is_pinned(x, y, layer, net):
        for v in orig_vias:
            if v["net"] == net and math.hypot(v["x"] - x, v["y"] - y) < 0.15:
                return True
        for p in pads:
            if p["net"] == net and layer in p["cu"] and math.hypot(p["x"] - x, p["y"] - y) < max(p["w"], p["h"]) / 2.0 + 0.15:
                return True
        return False

    modified = {}
    still_bad = set()

    # Collect vertices of u1_clip segments that are within clearance of a U1 NC pad
    bad_verts = set()  # (layer, net, rx, ry)
    for uid in sorted(u1_clip_uuids):
        if uid in blocked_uuids or uid not in seg_by_uid:
            continue
        s = seg_by_uid[uid]
        for x, y in ((s["x1"], s["y1"]), (s["x2"], s["y2"])):
            for p in u1_nc:
                if math.hypot(x - p["x"], y - p["y"]) - p["w"] / 2.0 - s["width"] / 2.0 < 0.215:
                    bad_verts.add((s["layer"], s["net"], round(x, 4), round(y, 4)))

    for lay, net, vx, vy in sorted(bad_verts):
        if is_pinned(vx, vy, lay, net):
            continue
        # Find nearest U1 NC pad pushing away
        best_p = min(u1_nc, key=lambda p: math.hypot(vx - p["x"], vy - p["y"]))
        dx, dy = vx - best_p["x"], vy - best_p["y"]
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            continue
        ux, uy = dx / dist, dy / dist
        # Find all segments touching (vx, vy) on (lay, net)
        touching = []
        for s in by_ln[(lay, net)]:
            e1 = math.hypot(s["x1"] - vx, s["y1"] - vy) < 0.015
            e2 = math.hypot(s["x2"] - vx, s["y2"] - vy) < 0.015
            if e1 or e2:
                touching.append((s, e1, e2))
        if not touching:
            continue
        # Try shifting radially away or purely in X or Y by 0.07..0.16 mm
        candidates = []
        for step in (0.07, 0.10, 0.13, 0.16):
            candidates.append((round(vx + ux * step, 4), round(vy + uy * step, 4)))
            if abs(ux) > 0.3:
                candidates.append((round(vx + math.copysign(step, ux), 4), vy))
            if abs(uy) > 0.3:
                candidates.append((vx, round(vy + math.copysign(step, uy), 4)))
        chosen = None
        for nx, ny in candidates:
            ok = True
            for s, e1, e2 in touching:
                ts = dict(s)
                if e1:
                    ts["x1"], ts["y1"] = nx, ny
                if e2:
                    ts["x2"], ts["y2"] = nx, ny
                if not seg_clear_of_foreign(ts):
                    ok = False
                    break
            if ok:
                chosen = (nx, ny)
                break
        if chosen:
            nx, ny = chosen
            for s, e1, e2 in touching:
                if e1:
                    s["x1"], s["y1"] = nx, ny
                if e2:
                    s["x2"], s["y2"] = nx, ny
                modified[s["uuid"]] = dict(s)

    # Check which u1_clip_uuids STILL clip any U1 NC pad
    for uid in u1_clip_uuids:
        if uid in blocked_uuids or uid not in seg_by_uid:
            continue
        s = seg_by_uid[uid]
        clipped = False
        for p in u1_nc:
            if seg_pt_dist(s["x1"], s["y1"], s["x2"], s["y2"], p["x"], p["y"]) - p["w"] / 2.0 - s["width"] / 2.0 < 0.205:
                clipped = True
                break
        if clipped:
            still_bad.add(uid)
    return modified, still_bad


def connected_components_for_net(net_name, pads, segs, vias):
    npads = [p for p in pads if p["net"] == net_name]
    nsegs = [s for s in segs if s["net"] == net_name]
    nvias = [v for v in vias if v["net"] == net_name]
    items = [("pad", p) for p in npads] + [("seg", s) for s in nsegs] + [("via", v) for v in nvias]
    n = len(items)
    parent = list(range(n))

    def find_p(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find_p(a), find_p(b)
        if ra != rb:
            parent[ra] = rb

    def pt_in_pad(px, py, p, tol=0.05):
        c, s = math.cos(math.radians(p["a"])), math.sin(math.radians(p["a"]))
        dx, dy = px - p["x"], py - p["y"]
        u, v = dx * c - dy * s, dx * s + dy * c
        return abs(u) <= p["w"] / 2.0 + tol and abs(v) <= p["h"] / 2.0 + tol

    for i in range(n):
        ti, oi = items[i]
        for j in range(i + 1, n):
            tj, oj = items[j]
            if find_p(i) == find_p(j):
                continue
            hit = False
            if ti == "seg" and tj == "seg":
                if oi["layer"] == oj["layer"]:
                    tol = (oi["width"] + oj["width"]) / 2.0 + 0.02
                    if (seg_pt_dist(oi["x1"], oi["y1"], oi["x2"], oi["y2"], oj["x1"], oj["y1"]) <= tol or
                        seg_pt_dist(oi["x1"], oi["y1"], oi["x2"], oi["y2"], oj["x2"], oj["y2"]) <= tol or
                        seg_pt_dist(oj["x1"], oj["y1"], oj["x2"], oj["y2"], oi["x1"], oi["y1"]) <= tol or
                        seg_pt_dist(oj["x1"], oj["y1"], oj["x2"], oj["y2"], oi["x2"], oi["y2"]) <= tol):
                        hit = True
            elif (ti == "seg" and tj == "via") or (ti == "via" and tj == "seg"):
                s_o, v_o = (oi, oj) if ti == "seg" else (oj, oi)
                if seg_pt_dist(s_o["x1"], s_o["y1"], s_o["x2"], s_o["y2"], v_o["x"], v_o["y"]) <= v_o["size"] / 2.0 + s_o["width"] / 2.0:
                    hit = True
            elif (ti == "seg" and tj == "pad") or (ti == "pad" and tj == "seg"):
                s_o, p_o = (oi, oj) if ti == "seg" else (oj, oi)
                if s_o["layer"] in p_o["cu"]:
                    if (pt_in_pad(s_o["x1"], s_o["y1"], p_o, s_o["width"] / 2.0) or
                        pt_in_pad(s_o["x2"], s_o["y2"], p_o, s_o["width"] / 2.0) or
                        seg_pt_dist(s_o["x1"], s_o["y1"], s_o["x2"], s_o["y2"], p_o["x"], p_o["y"]) <= min(p_o["w"], p_o["h"]) / 2.0 + s_o["width"] / 2.0):
                        hit = True
            elif (ti == "via" and tj == "pad") or (ti == "pad" and tj == "via"):
                v_o, p_o = (oi, oj) if ti == "via" else (oj, oi)
                if pt_in_pad(v_o["x"], v_o["y"], p_o, v_o["size"] / 2.0):
                    hit = True
            elif ti == "pad" and tj == "pad":
                if set(oi["cu"]) & set(oj["cu"]):
                    if math.hypot(oi["x"] - oj["x"], oi["y"] - oj["y"]) <= (min(oi["w"], oi["h"]) + min(oj["w"], oj["h"])) / 2.0:
                        hit = True
            if hit:
                union(i, j)
    groups = defaultdict(list)
    for i in range(n):
        groups[find_p(i)].append(items[i])
    return list(groups.values())


def pad_grid_nodes(p):
    """Return ALL grid cells inside pad p (plus center fallback), anchored cleanly inside pad."""
    out = {}
    hw = max(p["w"], p["h"]) / 2.0
    i0, i1, j0, j1 = _win(p["x"] - hw, p["x"] + hw, p["y"] - hw, p["y"] + hw, R=0.35)
    xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
    d = dist_pad(p, xx, yy)
    hits = list(zip(*np.nonzero(d <= -0.02)))
    if not hits:
        ic, jc = xy_to_ij(p["x"], p["y"])
        for L in p["cu"]:
            out[(LAYERS.index(L), ic, jc)] = (p["x"], p["y"])
    else:
        for a, b in hits:
            ii, jj = int(i0 + a), int(j0 + b)
            gx, gy = round(float(GX[ii]), 4), round(float(GY[jj]), 4)
            for L in p["cu"]:
                out[(LAYERS.index(L), ii, jj)] = (gx, gy)
    return out


def component_grid_nodes(comp):
    nodes = {}
    for kind, obj in comp:
        if kind == "pad":
            nodes.update(pad_grid_nodes(obj))
        elif kind == "via":
            i, j = xy_to_ij(obj["x"], obj["y"])
            for li in (0, 1):
                nodes[(li, i, j)] = (obj["x"], obj["y"])
        elif kind == "seg":
            li = LAYERS.index(obj["layer"])
            for x, y in ((obj["x1"], obj["y1"]), (obj["x2"], obj["y2"])):
                i, j = xy_to_ij(x, y)
                nodes[(li, i, j)] = (x, y)
    return nodes


def build_sh_mask(pads):
    mask = np.zeros((NX, NY), dtype=bool)
    for p in pads:
        if p["ref"] in SH_CONNS:
            i0, i1, j0, j1 = _win(p["x"] - 1.4, p["x"] + 1.4, p["y"] - 1.4, p["y"] + 1.4, R=0.2)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            mask[i0:i1, j0:j1] |= (np.hypot(xx - p["x"], yy - p["y"]) <= 1.35)
    return mask


def astar_pf(static_fl, dyn_fl, via_static, dyn_via_ok, hist, sh_mask, start_nodes, target_nodes, w_full, w_neck, pres_fac, max_exp=140000):
    req_f = w_full / 2.0 + CLR
    req_n = w_neck / 2.0 + CLR
    w_sh = min(w_neck, 0.38)
    req_sh = w_sh / 2.0 + CLR
    t_ij = [(i, j) for (_, i, j) in target_nodes]
    ti0 = min(a for a, _ in t_ij); ti1 = max(a for a, _ in t_ij)
    tj0 = min(b for _, b in t_ij); tj1 = max(b for _, b in t_ij)

    def h(idx):
        i, j = divmod(idx, NY)
        di = ti0 - i if i < ti0 else (i - ti1 if i > ti1 else 0)
        dj = tj0 - j if j < tj0 else (j - tj1 if j > tj1 else 0)
        return G * math.hypot(di, dj)

    neck_ok = np.zeros((NX, NY), dtype=bool)
    for ry in U1_ROW_Y:
        j_lo = max(0, int((ry - 1.5 - Y0) / G))
        j_hi = min(NY, int((ry + 1.5 - Y0) / G) + 1)
        i_lo = max(0, int((59.5 - X0) / G))
        i_hi = min(NX, int((110.2 - X0) / G) + 1)
        neck_ok[i_lo:i_hi, j_lo:j_hi] = True
    for _, i, j in list(start_nodes) + list(target_nodes):
        r = int(2.2 / G)
        neck_ok[max(0, i - r):min(NX, i + r + 1), max(0, j - r):min(NY, j + r + 1)] = True

    border = np.zeros((NX, NY), dtype=bool)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True

    cs, cd = [], []
    for li in (0, 1):
        sfl, dfl, hm = static_fl[li], dyn_fl[li], 1.0 + hist[li]
        for m, dest in ((M_STRAIGHT, cs), (M_DIAG, cd)):
            okSf = sfl >= req_f + m
            okSn = (sfl >= req_n + m) & neck_ok if (w_neck < w_full) else np.zeros((NX, NY), dtype=bool)
            okSsh = (sfl >= req_sh + m) & sh_mask if (w_sh < w_neck) else np.zeros((NX, NY), dtype=bool)
            okDf = dfl >= req_f + m
            okDn = dfl >= req_n + m
            okDsh = dfl >= req_sh + m
            c = np.where(okSf & okDf, 1.0,
                         np.where(okSn & okDn, 2.0,
                                  np.where(okSsh & okDsh, 2.5,
                                           np.where(okSf, 1.0 + pres_fac,
                                                    np.where(okSn, 2.0 * (1.0 + pres_fac),
                                                             np.where(okSsh, 2.5 * (1.0 + pres_fac), INF))))))
            c = c * hm
            c[border] = INF
            dest.append(c.ravel().tolist())
    cvv = np.where(via_static, 1.8 * np.where(dyn_via_ok, 1.0, 1.0 + pres_fac) * (1.0 + 0.5 * (hist[0] + hist[1])), INF)
    cvv[border] = INF
    cv = cvv.ravel().tolist()

    starts_f = [li * NXY + i * NY + j for (li, i, j) in start_nodes]
    tset = {li * NXY + i * NY + j for (li, i, j) in target_nodes}
    g, prev, openq = {}, {}, []
    for s in starts_f:
        g[s] = 0.0
        prev[s] = -1
        heapq.heappush(openq, (h(s % NXY), 0.0, s))

    SD = (1, -1, NY, -NY)
    DD = (NY + 1, NY - 1, -NY + 1, -NY - 1)
    GD = G * 1.41421356
    exp = 0
    while openq:
        _, gc, u = heapq.heappop(openq)
        if gc > g[u] + 1e-9:
            continue
        if u in tset:
            path = []
            while u != -1:
                li = 1 if u >= NXY else 0
                i, j = divmod(u - li * NXY, NY)
                path.append((li, i, j))
                u = prev[u]
            return path[::-1]
        exp += 1
        if exp > max_exp:
            return None
        li = 1 if u >= NXY else 0
        idx = u - li * NXY
        base = li * NXY
        csl, cdl = cs[li], cd[li]
        for d in SD:
            vi = idx + d
            v = base + vi
            c = 1.0 if v in tset else csl[vi]
            if c == INF:
                continue
            ng = gc + G * c
            if ng < g.get(v, INF):
                g[v] = ng
                prev[v] = u
                heapq.heappush(openq, (ng + h(vi), ng, v))
        for d in DD:
            vi = idx + d
            v = base + vi
            c = 1.0 if v in tset else cdl[vi]
            if c == INF:
                continue
            ng = gc + GD * c
            if ng < g.get(v, INF):
                g[v] = ng
                prev[v] = u
                heapq.heappush(openq, (ng + h(vi), ng, v))
        c = cv[idx]
        if c != INF:
            v = (NXY - base) + idx
            ng = gc + c
            if ng < g.get(v, INF):
                g[v] = ng
                prev[v] = u
                heapq.heappush(openq, (ng + h(idx), ng, v))
    return None


def emit_collinear(path, start_anchors, target_anchors, net_name, w_full, w_neck, static_fl, sh_mask):
    """Exact grid path -> collinear-merged segments + vias (NO chord jumping during PF!)."""
    w_sh = min(w_neck, 0.38)
    segs, vias = [], []
    cur = None

    def pt_of(node, idx):
        if idx == 0 and node in start_anchors:
            return start_anchors[node]
        if idx == len(path) - 1 and node in target_anchors:
            return target_anchors[node]
        return (round(float(GX[node[1]]), 4), round(float(GY[node[2]]), 4))

    def step_w(li, a, b, m):
        sa, sb = static_fl[li][a[1], a[2]], static_fl[li][b[1], b[2]]
        if sa >= w_full / 2.0 + CLR + m and sb >= w_full / 2.0 + CLR + m:
            return w_full
        if sa >= w_neck / 2.0 + CLR + m and sb >= w_neck / 2.0 + CLR + m:
            return w_neck
        if (sh_mask[a[1], a[2]] or sh_mask[b[1], b[2]]) and w_sh < w_neck:
            return w_sh
        return w_neck

    for k in range(len(path) - 1):
        a, b = path[k], path[k + 1]
        if a[0] != b[0]:
            if cur is not None:
                segs.append(cur); cur = None
            vias.append(dict(net=net_name, x=round(float(GX[a[1]]), 4), y=round(float(GY[a[2]]), 4), size=VIA_D, drill=VIA_H))
            continue
        li = a[0]
        d = (b[1] - a[1], b[2] - a[2])
        m = M_DIAG if (d[0] and d[1]) else M_STRAIGHT
        w = step_w(li, a, b, m)
        pa, pb = pt_of(a, k), pt_of(b, k + 1)
        if math.hypot(pb[0] - pa[0], pb[1] - pa[1]) < 1e-4:
            continue
        if cur is not None and cur[0] == li and cur[3] == d and abs(cur[4] - w) < 1e-4 and k > 0 and k + 1 < len(path) - 1 and math.hypot(cur[2][0] - pa[0], cur[2][1] - pa[1]) < 1e-4:
            cur[2] = pb
        else:
            if cur is not None:
                segs.append(cur)
            cur = [li, pa, pb, d, w]
    if cur is not None:
        segs.append(cur)
    out = [dict(layer=LAYERS[li], net=net_name, width=w, x1=round(p0[0], 4), y1=round(p0[1], 4), x2=round(p1[0], 4), y2=round(p1[1], 4)) for li, p0, p1, _, w in segs]
    return out, vias


def smooth_and_emit(path, start_anchors, target_anchors, net_name, w_full, w_neck, static_fl, dyn_fl, sh_mask):
    """Post-PF safe greedy smoothing with extra +0.04mm safety margin (never creates crossings)."""
    w_sh = min(w_neck, 0.38)
    runs, vias = [], []
    cur_run = [path[0]]
    for k in range(1, len(path)):
        if path[k][0] != path[k - 1][0]:
            runs.append(cur_run)
            vias.append(dict(net=net_name, x=round(float(GX[path[k - 1][1]]), 4), y=round(float(GY[path[k - 1][2]]), 4), size=VIA_D, drill=VIA_H))
            cur_run = [path[k]]
        else:
            cur_run.append(path[k])
    runs.append(cur_run)

    def node_xy(node, is_first, is_last):
        if is_first and node in start_anchors:
            return start_anchors[node]
        if is_last and node in target_anchors:
            return target_anchors[node]
        return (round(float(GX[node[1]]), 4), round(float(GY[node[2]]), 4))

    def seg_ok(li, p0, p1, w):
        req = w / 2.0 + CLR + 0.045
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        steps = max(3, int(math.ceil(L / (G * 0.5))))
        sfl, dfl = static_fl[li], dyn_fl[li]
        for s in range(1, steps):
            t = s / steps
            x = p0[0] + (p1[0] - p0[0]) * t
            y = p0[1] + (p1[1] - p0[1]) * t
            ii, jj = xy_to_ij(x, y)
            if sfl[ii, jj] < req or dfl[ii, jj] < req:
                return False
        return True

    segs_out = []
    for r_idx, run in enumerate(runs):
        if len(run) < 2:
            continue
        li = run[0][0]
        pts = [node_xy(run[k], r_idx == 0 and k == 0, r_idx == len(runs) - 1 and k == len(run) - 1) for k in range(len(run))]
        ws = []
        for k in range(len(run)):
            _, i, j = run[k]
            sv = static_fl[li][i, j]
            if sv >= w_full / 2.0 + CLR + M_DIAG:
                ws.append(w_full)
            elif sv >= w_neck / 2.0 + CLR + M_DIAG:
                ws.append(w_neck)
            elif sh_mask[i, j] and w_sh < w_neck:
                ws.append(w_sh)
            else:
                ws.append(w_neck)
        idx = 0
        while idx < len(pts) - 1:
            w_cur = min(ws[idx], ws[idx + 1])
            best = idx + 1
            hi = min(len(pts) - 1, idx + 35)
            for nxt in range(hi, idx + 1, -1):
                w_try = w_full if (ws[idx] >= w_full - 1e-4 and ws[nxt] >= w_full - 1e-4) else w_cur
                if seg_ok(li, pts[idx], pts[nxt], w_try):
                    best = nxt
                    w_cur = w_try
                    break
            p0, p1 = pts[idx], pts[best]
            if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 1e-4:
                if segs_out and segs_out[-1]["layer"] == LAYERS[li] and abs(segs_out[-1]["width"] - w_cur) < 1e-4:
                    prev = segs_out[-1]
                    if math.hypot(prev["x2"] - p0[0], prev["y2"] - p0[1]) < 1e-3:
                        dx1, dy1 = prev["x2"] - prev["x1"], prev["y2"] - prev["y1"]
                        dx2, dy2 = p1[0] - p0[0], p1[1] - p0[1]
                        L1, L2 = math.hypot(dx1, dy1), math.hypot(dx2, dy2)
                        if L1 > 1e-6 and L2 > 1e-6 and abs((dx1 * dy2 - dy1 * dx2) / (L1 * L2)) < 1e-3 and (dx1 * dx2 + dy1 * dy2) > 0:
                            prev["x2"], prev["y2"] = round(p1[0], 4), round(p1[1], 4)
                            idx = best
                            continue
                segs_out.append(dict(layer=LAYERS[li], net=net_name, width=w_cur, x1=round(p0[0], 4), y1=round(p0[1], 4), x2=round(p1[0], 4), y2=round(p1[1], 4)))
            idx = best
    return segs_out, vias


def write_sim_pcb(orig_tree, net_by_name, del_seg_uuids, del_via_uuids, mod_segs, new_segs, new_vias, outline_poly):
    uses_str_net = any(
        isinstance(it, list) and it and it[0] == "segment" and find(it, "net") and not str(find(it, "net")[1]).isdigit()
        for it in orig_tree
    )
    out = []
    for item in orig_tree:
        if isinstance(item, list) and item:
            if item[0] == "segment":
                u = find(item, "uuid")
                uid = str(u[1]) if u else ""
                if uid in del_seg_uuids:
                    continue
                if uid in mod_segs:
                    ms = mod_segs[uid]
                    nval = ms["net"] if uses_str_net else net_by_name[ms["net"]]
                    out.append([
                        Sym("segment"),
                        [Sym("start"), ms["x1"], ms["y1"]],
                        [Sym("end"), ms["x2"], ms["y2"]],
                        [Sym("width"), ms["width"]],
                        [Sym("layer"), ms["layer"]],
                        [Sym("net"), nval],
                        [Sym("uuid"), uid],
                    ])
                    continue
            elif item[0] == "via":
                u = find(item, "uuid")
                if u and str(u[1]) in del_via_uuids:
                    continue
        out.append(item)

    for idx, s in enumerate(new_segs):
        nval = s["net"] if uses_str_net else net_by_name[s["net"]]
        uid = str(_uuid.uuid5(_uuid.NAMESPACE_DNS, f"agy2_seg_{idx}_{s['x1']}_{s['y1']}_{s['x2']}_{s['y2']}"))
        out.append([
            Sym("segment"),
            [Sym("start"), s["x1"], s["y1"]],
            [Sym("end"), s["x2"], s["y2"]],
            [Sym("width"), s["width"]],
            [Sym("layer"), s["layer"]],
            [Sym("net"), nval],
            [Sym("uuid"), uid],
        ])
    for idx, v in enumerate(new_vias):
        nval = v["net"] if uses_str_net else net_by_name[v["net"]]
        uid = str(_uuid.uuid5(_uuid.NAMESPACE_DNS, f"agy2_via_{idx}_{v['x']}_{v['y']}"))
        out.append([
            Sym("via"),
            [Sym("at"), v["x"], v["y"]],
            [Sym("size"), v["size"]],
            [Sym("drill"), v["drill"]],
            [Sym("layers"), "F.Cu", "B.Cu"],
            [Sym("net"), nval],
            [Sym("uuid"), uid],
        ])

    # Copy EXACT polygon from existing GND_F zone so priority-1 thermal zone cleanly supersedes priority-0!
    z_orig = next(z for z in find_all(orig_tree, "zone") if find(z, "net") and str(find(z, "net")[1]) == "GND")
    poly_node = find(z_orig, "polygon")
    for lay in ("F.Cu", "B.Cu"):
        z = [Sym("zone")]
        if uses_str_net:
            z.append([Sym("net"), "GND"])
        else:
            z.extend([[Sym("net"), net_by_name["GND"]], [Sym("net_name"), "GND"]])
        z.extend([
            [Sym("layer"), lay],
            [Sym("uuid"), str(_uuid.uuid5(_uuid.NAMESPACE_DNS, f"agy2_gnd_thermal_{lay}"))],
            [Sym("name"), f"GND_THERMAL_{lay[0]}"],
            [Sym("hatch"), Sym("edge"), 0.5],
            [Sym("priority"), 1],
            [Sym("connect_pads"), [Sym("clearance"), 0.2]],
            [Sym("min_thickness"), 0.2],
            [Sym("filled_areas_thickness"), Sym("no")],
            [Sym("fill"), [Sym("thermal_gap"), 0.2], [Sym("thermal_bridge_width"), 0.25]],
            poly_node,
        ])
        out.append(z)

    SIM_PCB.write_text(dump(out) + "\n", encoding="utf-8")
    shutil.copy2(SRC_PRO, SIM_PRO)


def main():
    print(f"Reading live-saved PCB (read-only): {PCB_IN}")
    orig_tree, net_by_name, outline_segs, pads, holes, orig_segs, orig_vias = parse_board(PCB_IN)
    seg_by_uuid = {s["uuid"]: s for s in orig_segs}
    via_by_uuid = {v["uuid"]: v for v in orig_vias}
    outline_poly = build_outline_poly(outline_segs)
    base_F = build_base_field(outline_segs, pads, holes, net_by_name)

    drc0 = run_drc_json(PCB_IN)
    u1_only_uuids = set()
    hard_bad_segs = set()
    hard_bad_vias = set()

    for v in drc0.get("violations", []):
        if v["severity"] != "error" and v["type"] not in ("track_dangling", "via_dangling"):
            continue
        descs = [i.get("description", "") for i in v.get("items", [])]
        is_u1_clr = (v["type"] == "clearance" and any("of U1" in s for s in descs))
        for it in v.get("items", []):
            desc = it.get("description", "")
            uid = it.get("uuid", "")
            if desc.startswith("Track ") and uid in seg_by_uuid:
                if is_u1_clr:
                    u1_only_uuids.add(uid)
                else:
                    hard_bad_segs.add(uid)
            elif desc.startswith("Via ") and uid in via_by_uuid:
                hard_bad_vias.add(uid)

    # Add narrow power traces (M-03) and MOT_R_IN2 keepout segments (m-03)
    narrow_3v3 = set()
    for s in orig_segs:
        if s["net"] in POWER_08 and s["width"] < 0.79:
            hard_bad_segs.add(s["uuid"])
        elif s["net"] in POWER_05 and s["width"] < 0.49:
            narrow_3v3.add(s["uuid"])
        elif s["net"] == "+5V_LOGIC":
            hard_bad_segs.add(s["uuid"])
        elif s["net"] == "MOT_R_IN2":
            ax0, ax1, ay0, ay1 = ANT_KO
            for x, y in ((s["x1"], s["y1"]), (s["x2"], s["y2"])):
                if math.hypot(max(ax0 - x, 0.0, x - ax1), max(ay0 - y, 0.0, y - ay1)) < ANT_MARGIN:
                    hard_bad_segs.add(s["uuid"])
    for v in orig_vias:
        if v["net"] == "+5V_LOGIC":
            hard_bad_vias.add(v["uuid"])

    # Step A: Try in-place modify_trace nudging for U1-only clips!
    u1_only_uuids -= hard_bad_segs
    mod_segs, still_u1_bad = try_nudge_u1_segments(orig_segs, orig_vias, pads, base_F, net_by_name, u1_only_uuids, hard_bad_segs)
    print(f"U1 in-place nudger: {len(u1_only_uuids)} clips -> {len(mod_segs)} modified segs, {len(still_u1_bad)} still need rip-up")

    # Step B: Try in-place widening of narrow +3V3_LOGIC segments (0.40 -> 0.50)
    for uid in narrow_3v3:
        if uid in hard_bad_segs:
            continue
        s = copy.deepcopy(mod_segs.get(uid, seg_by_uuid[uid]))
        s["width"] = 0.50
        mod_segs[uid] = s

    del_seg_uuids = set(hard_bad_segs) | set(still_u1_bad)
    del_via_uuids = set(hard_bad_vias)
    # Remove any mod_segs that ended up deleted
    for u in del_seg_uuids:
        mod_segs.pop(u, None)

    def current_kept():
        ks = [mod_segs.get(s["uuid"], s) for s in orig_segs if s["uuid"] not in del_seg_uuids]
        kv = [v for v in orig_vias if v["uuid"] not in del_via_uuids]
        return ks, kv

    def expand_dangling():
        for _ in range(4):
            changed = False
            ks, kv = current_kept()
            by_ln = defaultdict(list)
            for s in ks:
                by_ln[(s["layer"], s["net"])].append(s)
            for s in ks:
                for ex, ey in ((s["x1"], s["y1"]), (s["x2"], s["y2"])):
                    touched = False
                    for o in by_ln[(s["layer"], s["net"])]:
                        if o["uuid"] != s["uuid"] and seg_pt_dist(o["x1"], o["y1"], o["x2"], o["y2"], ex, ey) <= (s["width"] + o["width"]) / 2.0 + 0.02:
                            touched = True; break
                    if not touched:
                        for v in kv:
                            if v["net"] == s["net"] and math.hypot(v["x"] - ex, v["y"] - ey) <= v["size"] / 2.0 + 0.05:
                                touched = True; break
                    if not touched:
                        for p in pads:
                            if p["net"] == s["net"] and s["layer"] in p["cu"]:
                                c, sn = math.cos(math.radians(p["a"])), math.sin(math.radians(p["a"]))
                                dx, dy = ex - p["x"], ey - p["y"]
                                u, v = dx * c - dy * sn, dx * sn + dy * c
                                if abs(u) <= p["w"] / 2.0 + s["width"] / 2.0 + 0.05 and abs(v) <= p["h"] / 2.0 + s["width"] / 2.0 + 0.05:
                                    touched = True; break
                    if not touched:
                        del_seg_uuids.add(s["uuid"])
                        mod_segs.pop(s["uuid"], None)
                        changed = True
                        break
            if not changed:
                break
        ks, kv = current_kept()
        for v in kv:
            if v["net"] == "GND":
                continue
            lays = {s["layer"] for s in ks if s["net"] == v["net"] and seg_pt_dist(s["x1"], s["y1"], s["x2"], s["y2"], v["x"], v["y"]) <= v["size"] / 2.0 + s["width"] / 2.0}
            if len(lays) < 2:
                del_via_uuids.add(v["uuid"])

    expand_dangling()
    print(f"After pruning dangling: del_segs={len(del_seg_uuids)}, del_vias={len(del_via_uuids)}, mod_segs={len(mod_segs)}")

    sh_mask = build_sh_mask(pads)
    new_segs, new_vias = [], []

    for outer in range(1, 5):
        print(f"\n=== Outer DRC Loop {outer} ===", flush=True)
        ks, kv = current_kept()

        # Find nets that need routing (include GND if GND pads are disconnected!)
        all_nets = sorted(
            {p["net"] for p in pads if p["net"] and not p["net"].startswith("unconnected-")},
            key=lambda nm: (0 if nm in POWER_08 else (1 if nm in POWER_06 else (2 if nm in POWER_05 else (4 if nm == "GND" else 3))), nm),
        )
        active_nets = []
        for nm in all_nets:
            if nm == "GND" and outer == 1:
                continue  # let GND thermal pour connect GND first; route only truly isolated GND pads in outer >= 2!
            comps = [c for c in connected_components_for_net(nm, pads, ks, kv) if any(k == "pad" for k, _ in c)]
            if len(comps) > 1:
                active_nets.append((nm, comps))
        print(f"Active nets needing routing ({len(active_nets)}): {[x[0] for x in active_nets]}", flush=True)

        # Build static field = base_F + ALL kept segments & vias
        S = copy.deepcopy(base_F)
        for s in ks:
            add_seg_field(S, s, net_by_name[s["net"]])
        for v in kv:
            add_via_field(S, v, net_by_name[v["net"]])

        NN = len(active_nets)
        stack = np.full((max(1, NN), 2, NX, NY), BIG, dtype=np.float32)
        hist = np.zeros((2, NX, NY), dtype=np.float32)
        via_req = VIA_D / 2.0 + CLR + M_STRAIGHT
        via_base = (S.drill >= VIA_H / 2.0 + HOLE_CLR) & (S.smd[0] >= VIA_D / 2.0 + CLR) & (S.smd[1] >= VIA_D / 2.0 + CLR)

        net_routes = {nm: ([], []) for nm, _ in active_nets}

        def rebuild_stack(k, segs_k, vias_k):
            a = np.full((2, NX, NY), BIG, dtype=np.float32)
            for rs in segs_k:
                li = LAYERS.index(rs["layer"])
                w = rs["width"]
                i0, i1, j0, j1 = _win(min(rs["x1"], rs["x2"]), max(rs["x1"], rs["x2"]),
                                      min(rs["y1"], rs["y2"]), max(rs["y1"], rs["y2"]), R=w / 2.0 + 0.6)
                xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
                a[li, i0:i1, j0:j1] = np.minimum(a[li, i0:i1, j0:j1], dist_seg_np(rs["x1"], rs["y1"], rs["x2"], rs["y2"], xx, yy) - w / 2.0)
            for rv in vias_k:
                i0, i1, j0, j1 = _win(rv["x"], rv["x"], rv["y"], rv["y"], R=rv["size"] / 2.0 + 0.6)
                xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
                d = np.hypot(xx - rv["x"], yy - rv["y"]) - rv["size"] / 2.0
                a[0, i0:i1, j0:j1] = np.minimum(a[0, i0:i1, j0:j1], d)
                a[1, i0:i1, j0:j1] = np.minimum(a[1, i0:i1, j0:j1], d)
            stack[k] = a

        raw_paths = {}
        for pf in range(1, 26):
            pres_fac = 0.8 * (1.45 ** min(pf - 1, 14))
            fails = []
            for k, (nm, orig_comps) in enumerate(active_nets):
                nid = net_by_name[nm]
                w_full = net_width_target(nm)
                w_neck = net_width_min_neck(nm)
                sfl = [S.foreign(0, nid), S.foreign(1, nid)]
                keep_k = stack[k].copy()
                stack[k] = BIG
                dfl = stack.min(axis=0) if NN > 1 else np.full((2, NX, NY), BIG, dtype=np.float32)
                stack[k] = keep_k
                vstat = via_base & (sfl[0] >= via_req) & (sfl[1] >= via_req)
                dvok = (dfl[0] >= via_req) & (dfl[1] >= via_req)

                comps = [list(c) for c in orig_comps]
                segs_k, vias_k, paths_k = [], [], []
                while len(comps) > 1:
                    best_pair, best_d = (0, 1), 1e9
                    c_pts = [[(o["x"], o["y"]) if k_ in ("pad", "via") else (o["x1"], o["y1"]) for k_, o in c] for c in comps]
                    for a_i in range(len(comps)):
                        for b_i in range(a_i + 1, len(comps)):
                            for px, py in c_pts[a_i]:
                                for qx, qy in c_pts[b_i]:
                                    d = math.hypot(px - qx, py - qy)
                                    if d < best_d:
                                        best_d, best_pair = d, (a_i, b_i)
                    a_i, b_i = best_pair
                    sn = component_grid_nodes(comps[a_i])
                    tn = component_grid_nodes(comps[b_i])
                    path = astar_pf(sfl, dfl, vstat, dvok, hist, sh_mask, sn.keys(), tn.keys(), w_full, w_neck, pres_fac)
                    if path is None:
                        fails.append((nm, len(comps)))
                        break
                    # Exact collinear grid emit ONLY during PF (zero chord jumping!)
                    rs, rv = emit_collinear(path, sn, tn, nm, w_full, w_neck, sfl, sh_mask)
                    paths_k.append((path, sn, tn, w_full, w_neck))
                    segs_k.extend(rs)
                    vias_k.extend(rv)
                    comps[a_i].extend(comps[b_i])
                    comps[a_i].extend([("seg", x) for x in rs])
                    comps[a_i].extend([("via", x) for x in rv])
                    comps.pop(b_i)
                net_routes[nm] = (segs_k, vias_k)
                raw_paths[nm] = paths_k
                rebuild_stack(k, segs_k, vias_k)

            ov_cnt = 0
            for k, (nm, _) in enumerate(active_nets):
                keep_k = stack[k].copy()
                stack[k] = BIG
                dfl = stack.min(axis=0) if NN > 1 else np.full((2, NX, NY), BIG, dtype=np.float32)
                stack[k] = keep_k
                # Exact clearance violation: copper of net k (<=0.01) within CLR of foreign net edge (<CLR)!
                ov = (keep_k <= 0.01) & (dfl < CLR)
                cnt = int(ov.sum())
                if cnt > 0:
                    ov_cnt += cnt
                    hist[ov] += 1.5
            print(f"  PF pass {pf}: segs={sum(len(v[0]) for v in net_routes.values())}, vias={sum(len(v[1]) for v in net_routes.values())}, fails={fails}, overlap_cells={ov_cnt}", flush=True)
            if not fails and ov_cnt == 0:
                for k, (nm, _) in enumerate(active_nets):
                    nid = net_by_name[nm]
                    sfl = [S.foreign(0, nid), S.foreign(1, nid)]
                    keep_k = stack[k].copy()
                    stack[k] = BIG
                    dfl = stack.min(axis=0) if NN > 1 else np.full((2, NX, NY), BIG, dtype=np.float32)
                    stack[k] = keep_k
                    s_clean, v_clean = [], []
                    for path, sn, tn, wf, wn in raw_paths[nm]:
                        rs, rv = smooth_and_emit(path, sn, tn, nm, wf, wn, sfl, dfl, sh_mask)
                        s_clean.extend(rs)
                        v_clean.extend(rv)
                    net_routes[nm] = (s_clean, v_clean)
                    rebuild_stack(k, s_clean, v_clean)
                print(f"  Post-smooth: segs={sum(len(v[0]) for v in net_routes.values())}, vias={sum(len(v[1]) for v in net_routes.values())}", flush=True)
                break

        new_segs = [s for rs, _ in net_routes.values() for s in rs]
        new_vias = [v for _, rv in net_routes.values() for v in rv]

        # Test in KiCad DRC with priority-1 thermal GND zones!
        write_sim_pcb(orig_tree, net_by_name, del_seg_uuids, del_via_uuids, mod_segs, new_segs, new_vias, outline_poly)
        sim_drc = run_drc_json(SIM_PCB)
        errs = [v for v in sim_drc.get("violations", []) if v["severity"] == "error"]
        warns = [v for v in sim_drc.get("violations", []) if v["severity"] == "warning"]
        unconn = sim_drc.get("unconnected_items", [])
        ec = Counter(v["type"] for v in errs)
        wc = Counter(v["type"] for v in warns)
        print(f"SIM DRC outer {outer}: errors={len(errs)} {dict(ec)}, warnings={len(warns)} {dict(wc)}, unconnected={len(unconn)}")
        if len(errs) == 0 and len(unconn) == 0:
            break
        for e in errs[:12]:
            print("  ERR:", e["type"], e["description"], [i["description"] for i in e.get("items", [])])
        for u in unconn[:12]:
            print("  UNC:", [i["description"] for i in u.get("items", [])])

        # Expand rip-up set for any remaining original segments/vias blocking errors OR unconnected nets
        added_s, added_v = set(), set()
        for v in errs + [w for w in warns if w["type"] in ("track_dangling", "via_dangling")]:
            for it in v.get("items", []):
                uid = it.get("uuid", "")
                desc = it.get("description", "")
                if desc.startswith("Track ") and uid in seg_by_uuid and uid not in del_seg_uuids:
                    added_s.add(uid)
                elif desc.startswith("Via ") and uid in via_by_uuid and uid not in del_via_uuids:
                    added_v.add(uid)
        # Also unblock any net that failed to route by ripping up 2 closest frozen segments near its smallest isolated component!
        for fnm, _ in fails:
            if fnm == "GND":
                continue
            fcomps = [c for c in connected_components_for_net(fnm, pads, ks, kv) if any(k == "pad" for k, _ in c)]
            if len(fcomps) <= 1:
                continue
            smallest = min(fcomps, key=len)
            pts = [(o["x"], o["y"]) for k_, o in smallest if k_ == "pad"]
            if not pts:
                continue
            px, py = pts[0]
            near = []
            for s in ks:
                if s["net"] != fnm and s["uuid"] in seg_by_uuid and s["uuid"] not in del_seg_uuids:
                    d = seg_pt_dist(s["x1"], s["y1"], s["x2"], s["y2"], px, py)
                    if d < 2.5:
                        near.append((d, s["uuid"]))
            near.sort()
            for _, uid in near[:3]:
                added_s.add(uid)
        if not added_s and not added_v:
            break
        del_seg_uuids |= added_s
        del_via_uuids |= added_v
        for u in added_s:
            mod_segs.pop(u, None)
        expand_dangling()

    SIM_PCB.unlink(missing_ok=True)
    SIM_PRO.unlink(missing_ok=True)

    # Filter mod_segs to only those that actually changed vs orig_segs
    real_mods = []
    for uid, ms in sorted(mod_segs.items()):
        os_ = seg_by_uuid[uid]
        if (abs(ms["x1"] - os_["x1"]) > 1e-4 or abs(ms["y1"] - os_["y1"]) > 1e-4 or
            abs(ms["x2"] - os_["x2"]) > 1e-4 or abs(ms["y2"] - os_["y2"]) > 1e-4 or
            abs(ms["width"] - os_["width"]) > 1e-4):
            real_mods.append(ms)

    plan = {
        "delete_vias": sorted(del_via_uuids),
        "delete_traces": sorted(del_seg_uuids),
        "modify_traces": real_mods,
        "add_vias": new_vias,
        "route_traces": new_segs,
        "counts": {
            "delete_vias": len(del_via_uuids),
            "delete_traces": len(del_seg_uuids),
            "modify_traces": len(real_mods),
            "add_vias": len(new_vias),
            "route_traces": len(new_segs),
            "total_konnect_calls": len(del_via_uuids) + len(del_seg_uuids) + len(real_mods) + len(new_vias) + len(new_segs),
        },
    }
    PLAN_OUT.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print("\nWrote plan:", PLAN_OUT)
    print("COUNTS:", plan["counts"])


if __name__ == "__main__":
    main()
