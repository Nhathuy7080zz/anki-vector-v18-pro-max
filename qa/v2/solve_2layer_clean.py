r"""Full-board clean 2-layer octilinear PCB router (read-only on live PCB).

Reads live-saved pcb/v2/vector_mainboard/vector_mainboard.kicad_pcb (NEVER modifies it!),
computes a brand-new, clean, non-spaghetti 2-layer route from scratch:
  - Routes ONLY the 44 non-GND nets in PathFinder (GND connects via priority-1 thermal pours +
    verified stitching vias + surgical island/starved-thermal bridges via KiCad DRC closure!)
  - Strictly octilinear (H, V, +/-45 deg), ZERO 90-degree or acute bends!
  - Exact analytic geometric clearance checker (ExactChecker) updated live after every edit so
    post-processing (straightening, 45-deg chamfer, parallel U1 power, bus length matching, GND
    closure) can NEVER introduce crossings or clearance violations.
  - Signal bus length matching: LCD SPI (<=2mm), I2S (<=3mm), I2C (<=3mm), MOT_L/R (<=3mm)
  - M-03: 0.80mm power rails (+VBAT_IN/+VBAT/+5V_ACT/+5V_LOGIC/+5V_BOARD), 0.50mm across U1
          rows + dual-layer parallel 0.50+0.50mm crossings where clear; 0.50mm +3V3_LOGIC
          (0.38mm entry stub only within 1.35mm of 1.0mm-pitch JST-SH pads)
  - m-03: >= 0.80mm clearance from ANTENNA_KEEPOUT for ALL tracks/vias
  - M-08: U1 1.44mm NC pads + priority-1 thermal-relief GND zones + GND stitching vias

Verifies 0 DRC Errors, 0 Unconnected, 0 Dangling, 0 90-deg bends on a temporary simulation
copy qa/v2/_sim_check.kicad_pcb via kicad-cli, deletes the temp copy, and writes
qa/v2/full_route_plan.json for 100% live execution via MCP Konnect-EDA!
"""
from __future__ import annotations

import copy
import gc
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
PLAN_OUT = ROOT / "qa" / "v2" / "full_route_plan.json"

G = 0.254
X0 = 108.95 - G * 198
Y0 = 100.0 - G * 75
NX, NY = 296, 151
NXY = NX * NY
GX = X0 + G * np.arange(NX)
GY = Y0 + G * np.arange(NY)
LAYERS = ("F.Cu", "B.Cu")

CLR = 0.210
EXACT_CLR = 0.215
EDGE_CLR = 0.34
EXACT_EDGE_CLR = 0.32
HOLE_CLR = 0.28
VIA_D, VIA_H = 0.6, 0.3
BIG = 9.0
INF = float("inf")
M_STRAIGHT, M_DIAG = 0.004, 0.055
HINC = 1.5

POWER_08 = {"+VBAT", "+VBAT_IN", "+5V_ACT", "+5V_LOGIC", "+5V_BOARD"}
POWER_06 = {"MOT_L_A", "MOT_L_B", "MOT_R_A", "MOT_R_B"}
POWER_05 = {"+3V3_LOGIC"}
MATCHED_BUSES = {
    "LCD_SPI": (["LCD_SCLK", "LCD_MOSI", "LCD_DC"], 2.0),
    "I2S_AUD": (["I2S_BCLK", "I2S_LRCK", "I2S_DOUT"], 3.0),
    "I2C_BUS": (["I2C_SDA", "I2C_SCL"], 3.0),
    "MOT_L":   (["MOT_L_A", "MOT_L_B"], 3.0),
    "MOT_R":   (["MOT_R_A", "MOT_R_B"], 3.0),
}
I2C_CANON_ORDER = {
    "I2C_SDA": ["J9B", "J12", "U1", "R4", "J11"],
    "I2C_SCL": ["J9B", "J12", "U1", "R5", "J11"],
}
SH_CONNS = {"J9A", "J9B", "J10", "J11", "J13", "J14"}
ANT_KO = (110.0, 124.0, 86.1, 113.9)
ANT_MARGIN = 0.85
EXACT_ANT_MARGIN = 0.82
U1_ROW_Y = (87.3, 112.7)


def net_width_target(name: str) -> float:
    if name in POWER_08:
        return 0.80
    if name in POWER_06:
        return 0.60
    if name in POWER_05:
        return 0.50
    if name == "GND":
        return 0.35
    return 0.25


def net_width_neck(name: str) -> float:
    if name in POWER_08:
        return 0.50
    if name in POWER_06:
        return 0.50
    if name in POWER_05:
        return 0.50
    if name == "GND":
        return 0.35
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
            net_by_id[str(nid)] = name; net_by_id[name] = name; net_by_name[name] = nid

    def ensure_net(val):
        s = str(val)
        name = net_by_id.get(s, s)
        if name not in net_by_name:
            nid = len(net_by_name) + 1
            net_by_name[name] = nid; net_by_id[str(nid)] = name; net_by_id[name] = name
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

    orig_seg_uuids = [str(find(s, "uuid")[1]) for s in find_all(t, "segment")]
    orig_via_uuids = [str(find(v, "uuid")[1]) for v in find_all(t, "via")]
    return t, net_by_name, outline_segs, pads, holes, orig_seg_uuids, orig_via_uuids


def dist_pad(p, XX, YY):
    c, s = math.cos(math.radians(p["a"])), math.sin(math.radians(p["a"]))
    dx, dy = XX - p["x"], YY - p["y"]
    u, v = dx * c - dy * s, dx * s + dy * c
    rr = p["rr"]
    qx = np.abs(u) - (p["w"] / 2.0 - rr)
    qy = np.abs(v) - (p["h"] / 2.0 - rr)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rr


def dist_pad_scalar(p, x, y) -> float:
    c, s = math.cos(math.radians(p["a"])), math.sin(math.radians(p["a"]))
    dx, dy = x - p["x"], y - p["y"]
    u, v = dx * c - dy * s, dx * s + dy * c
    rr = p["rr"]
    qx = abs(u) - (p["w"] / 2.0 - rr)
    qy = abs(v) - (p["h"] / 2.0 - rr)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - rr


def pt_seg_dist(px, py, ax, ay, bx, by) -> float:
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    if L2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def _orient(ax, ay, bx, by, cx, cy) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _on_seg(ax, ay, bx, by, cx, cy) -> bool:
    return (min(ax, bx) - 1e-9 <= cx <= max(ax, bx) + 1e-9 and
            min(ay, by) - 1e-9 <= cy <= max(ay, by) + 1e-9)


def segs_intersect(a0, a1, b0, b1) -> bool:
    o1 = _orient(a0[0], a0[1], a1[0], a1[1], b0[0], b0[1])
    o2 = _orient(a0[0], a0[1], a1[0], a1[1], b1[0], b1[1])
    o3 = _orient(b0[0], b0[1], b1[0], b1[1], a0[0], a0[1])
    o4 = _orient(b0[0], b0[1], b1[0], b1[1], a1[0], a1[1])
    if (o1 > 1e-12 and o2 < -1e-12 or o1 < -1e-12 and o2 > 1e-12) and \
       (o3 > 1e-12 and o4 < -1e-12 or o3 < -1e-12 and o4 > 1e-12):
        return True
    if abs(o1) <= 1e-12 and _on_seg(a0[0], a0[1], a1[0], a1[1], b0[0], b0[1]):
        return True
    if abs(o2) <= 1e-12 and _on_seg(a0[0], a0[1], a1[0], a1[1], b1[0], b1[1]):
        return True
    if abs(o3) <= 1e-12 and _on_seg(b0[0], b0[1], b1[0], b1[1], a0[0], a0[1]):
        return True
    if abs(o4) <= 1e-12 and _on_seg(b0[0], b0[1], b1[0], b1[1], a1[0], a1[1]):
        return True
    return False


def seg_seg_dist(a0, a1, b0, b1) -> float:
    if segs_intersect(a0, a1, b0, b1):
        return 0.0
    return min(
        pt_seg_dist(a0[0], a0[1], b0[0], b0[1], b1[0], b1[1]),
        pt_seg_dist(a1[0], a1[1], b0[0], b0[1], b1[0], b1[1]),
        pt_seg_dist(b0[0], b0[1], a0[0], a0[1], a1[0], a1[1]),
        pt_seg_dist(b1[0], b1[1], a0[0], a0[1], a1[0], a1[1]),
    )


def dist_seg_np(ax, ay, bx, by, XX, YY):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    if L2 < 1e-12:
        return np.hypot(XX - ax, YY - ay)
    t = np.clip(((XX - ax) * vx + (YY - ay) * vy) / L2, 0.0, 1.0)
    return np.hypot(XX - (ax + t * vx), YY - (ay + t * vy))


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
        x1, y1 = poly[k]; x2, y2 = poly[(k + 1) % n]
        cond = (y1 > YY) != (y2 > YY)
        xint = (x2 - x1) * (YY - y1) / ((y2 - y1) if y2 != y1 else 1e-12) + x1
        inside ^= cond & (XX < xint)
    return inside


def pt_in_poly_scalar(poly, x, y) -> bool:
    inside = False
    n = len(poly)
    for k in range(n):
        x1, y1 = poly[k]; x2, y2 = poly[(k + 1) % n]
        if (y1 > y) != (y2 > y):
            xint = (x2 - x1) * (y - y1) / ((y2 - y1) if y2 != y1 else 1e-12) + x1
            if x < xint:
                inside = not inside
    return inside


class ExactChecker:
    """Exact analytic geometric clearance checker updated live after every post-processing edit."""

    def __init__(self, outline_poly, outline_segs, pads, holes, all_segs, all_vias):
        self.poly = outline_poly
        self.outline_segs = outline_segs
        self.holes = holes
        self.pads_by_layer = {"F.Cu": [], "B.Cu": []}
        self.drill_pads = []
        for p in pads:
            pr = math.hypot(p["w"], p["h"]) / 2.0
            entry = (p, pr)
            for L in p["cu"]:
                self.pads_by_layer[L].append(entry)
            if p["drill"] > 0:
                self.drill_pads.append((p["x"], p["y"], p["drill"] / 2.0))
        self.segs_by_layer = {"F.Cu": [], "B.Cu": []}
        self._next_id = 1
        for s in all_segs:
            self.add_seg(s)
        self.all_vias = [dict(v) for v in all_vias]

    def add_seg(self, s: dict) -> int:
        sid = self._next_id
        self._next_id += 1
        sc = dict(s)
        sc["_id"] = sid
        self.segs_by_layer[sc["layer"]].append(sc)
        return sid

    def replace_net_layer_segs(self, layer: str, net_name: str, new_segs: list[dict]):
        self.segs_by_layer[layer] = [s for s in self.segs_by_layer[layer] if s["net"] != net_name]
        for s in new_segs:
            self.add_seg(s)

    def remove_seg_by_id(self, layer: str, sid: int):
        self.segs_by_layer[layer] = [s for s in self.segs_by_layer[layer] if s["_id"] != sid]

    def add_via(self, v: dict):
        self.all_vias.append(dict(v))

    def get_all_segs(self) -> list[dict]:
        out = []
        for lay in LAYERS:
            for s in self.segs_by_layer[lay]:
                out.append({k: v for k, v in s.items() if k != "_id"})
        return out

    def _seg_dist_to_rect(self, p0, p1, rx0, rx1, ry0, ry1) -> float:
        # Check if either endpoint inside rect or intersects rect edges
        for x, y in (p0, p1):
            if rx0 <= x <= rx1 and ry0 <= y <= ry1:
                return 0.0
        edges = [((rx0, ry0), (rx1, ry0)), ((rx1, ry0), (rx1, ry1)),
                 ((rx1, ry1), (rx0, ry1)), ((rx0, ry1), (rx0, ry0))]
        return min(seg_seg_dist(p0, p1, e0, e1) for e0, e1 in edges)

    def exact_seg_clear(self, layer: str, p0, p1, width: float, net_name: str,
                        skip_ids: set[int] | None = None, clr: float = EXACT_CLR) -> bool:
        hw = width / 2.0
        x0, x1 = min(p0[0], p1[0]), max(p0[0], p1[0])
        y0, y1 = min(p0[1], p1[1]), max(p0[1], p1[1])

        # 1. Board outline: endpoints & midpoint inside polygon + edge clearance
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        if not (pt_in_poly_scalar(self.poly, p0[0], p0[1]) and
                pt_in_poly_scalar(self.poly, p1[0], p1[1]) and
                pt_in_poly_scalar(self.poly, mx, my)):
            return False
        edge_need = hw + EXACT_EDGE_CLR
        for a, b in self.outline_segs:
            if max(a[0], b[0]) < x0 - edge_need or min(a[0], b[0]) > x1 + edge_need:
                continue
            if max(a[1], b[1]) < y0 - edge_need or min(a[1], b[1]) > y1 + edge_need:
                continue
            if seg_seg_dist(p0, p1, a, b) < edge_need:
                return False

        # 2. Antenna keepout
        ax0, ax1, ay0, ay1 = ANT_KO
        ant_need = hw + EXACT_ANT_MARGIN
        if not (x1 < ax0 - ant_need or x0 > ax1 + ant_need or y1 < ay0 - ant_need or y0 > ay1 + ant_need):
            if self._seg_dist_to_rect(p0, p1, ax0, ax1, ay0, ay1) < ant_need:
                return False

        # 3. Mounting holes (H1..H3)
        hole_r = 1.95 if layer == "F.Cu" else 1.35
        for _, hx, hy in self.holes:
            if pt_seg_dist(hx, hy, p0[0], p0[1], p1[0], p1[1]) < hw + clr + hole_r:
                return False

        # 4. Foreign pads on layer (sample segment densely for exact rounded-rect pad SDF)
        pad_need = hw + clr
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        nsamp = max(3, int(math.ceil(L / 0.12)) + 1)
        for p, pr in self.pads_by_layer[layer]:
            if p["net"] == net_name and net_name:
                continue
            bb = pr + pad_need + 0.05
            if p["x"] < x0 - bb or p["x"] > x1 + bb or p["y"] < y0 - bb or p["y"] > y1 + bb:
                continue
            # Fast point-to-segment bound first
            if pt_seg_dist(p["x"], p["y"], p0[0], p0[1], p1[0], p1[1]) >= pr + pad_need + 0.05:
                continue
            for k in range(nsamp):
                t = k / (nsamp - 1)
                sx = p0[0] + (p1[0] - p0[0]) * t
                sy = p0[1] + (p1[1] - p0[1]) * t
                if dist_pad_scalar(p, sx, sy) < pad_need:
                    return False

        # 5. Foreign vias
        for v in self.all_vias:
            if v["net"] == net_name:
                continue
            need = hw + v["size"] / 2.0 + clr
            if v["x"] < x0 - need or v["x"] > x1 + need or v["y"] < y0 - need or v["y"] > y1 + need:
                continue
            if pt_seg_dist(v["x"], v["y"], p0[0], p0[1], p1[0], p1[1]) < need:
                return False

        # 6. Foreign segments on same layer
        for s in self.segs_by_layer[layer]:
            if s["net"] == net_name:
                continue
            if skip_ids and s["_id"] in skip_ids:
                continue
            need = hw + s["width"] / 2.0 + clr
            if max(s["x1"], s["x2"]) < x0 - need or min(s["x1"], s["x2"]) > x1 + need:
                continue
            if max(s["y1"], s["y2"]) < y0 - need or min(s["y1"], s["y2"]) > y1 + need:
                continue
            if seg_seg_dist(p0, p1, (s["x1"], s["y1"]), (s["x2"], s["y2"])) < need:
                return False

        return True

    def exact_via_clear(self, x: float, y: float, net_name: str, extra_margin: float = 0.0,
                        min_smd: float = 0.20, min_drill: float = 0.30, check_same_smd: bool = True) -> bool:
        vr = VIA_D / 2.0
        dr = VIA_H / 2.0
        if not pt_in_poly_scalar(self.poly, x, y):
            return False
        edge_need = vr + EXACT_EDGE_CLR + extra_margin
        for a, b in self.outline_segs:
            if pt_seg_dist(x, y, a[0], a[1], b[0], b[1]) < edge_need:
                return False
        ax0, ax1, ay0, ay1 = ANT_KO
        ant_need = vr + EXACT_ANT_MARGIN + extra_margin
        qx = max(ax0 - x, 0.0, x - ax1)
        qy = max(ay0 - y, 0.0, y - ay1)
        if math.hypot(qx, qy) < ant_need:
            return False
        for _, hx, hy in self.holes:
            if math.hypot(x - hx, y - hy) < vr + EXACT_CLR + extra_margin + 1.95:
                return False
            if math.hypot(x - hx, y - hy) < dr + min_drill + 1.10:
                return False
        for px, py, pdr in self.drill_pads:
            if math.hypot(x - px, y - py) < dr + pdr + min_drill:
                return False
        for lay in LAYERS:
            for p, pr in self.pads_by_layer[lay]:
                if p["type"] == "smd" and (check_same_smd or p["net"] != net_name):
                    if dist_pad_scalar(p, x, y) < vr + min_smd:
                        return False
                if p["net"] == net_name and net_name:
                    continue
                if dist_pad_scalar(p, x, y) < vr + EXACT_CLR + extra_margin:
                    return False
            for s in self.segs_by_layer[lay]:
                if s["net"] == net_name:
                    continue
                if pt_seg_dist(x, y, s["x1"], s["y1"], s["x2"], s["y2"]) < vr + s["width"] / 2.0 + EXACT_CLR + extra_margin:
                    return False
        for v in self.all_vias:
            d = math.hypot(x - v["x"], y - v["y"])
            if v["net"] == net_name:
                if d < dr + v["drill"] / 2.0 + min_drill:
                    return False
            else:
                if d < vr + v["size"] / 2.0 + EXACT_CLR + extra_margin:
                    return False
                if d < dr + v["drill"] / 2.0 + min_drill:
                    return False
        return True


def build_static_field(outline_segs, pads, holes, net_by_name):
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
    return F, poly


def pad_nodes_flat(p):
    hw = max(p["w"], p["h"]) / 2.0
    i0, i1, j0, j1 = _win(p["x"] - hw, p["x"] + hw, p["y"] - hw, p["y"] + hw, R=0.35)
    xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
    d = dist_pad(p, xx, yy)
    hits = list(zip(*np.nonzero(d <= -0.04)))
    if not hits:
        ic = max(0, min(NX - 1, int(round((p["x"] - X0) / G))))
        jc = max(0, min(NY - 1, int(round((p["y"] - Y0) / G))))
        return [LAYERS.index(L) * NXY + ic * NY + jc for L in p["cu"]]
    out = []
    for a, b in hits:
        ii, jj = int(i0 + a), int(j0 + b)
        for L in p["cu"]:
            out.append(LAYERS.index(L) * NXY + ii * NY + jj)
    return out


def build_sh_mask(pads):
    mask = np.zeros((NX, NY), dtype=bool)
    for p in pads:
        if p["ref"] in SH_CONNS:
            i0, i1, j0, j1 = _win(p["x"] - 1.4, p["x"] + 1.4, p["y"] - 1.4, p["y"] + 1.4, R=0.2)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            mask[i0:i1, j0:j1] |= (np.hypot(xx - p["x"], yy - p["y"]) <= 1.35)
    return mask


def build_row_band():
    XX, YY = np.meshgrid(GX, GY, indexing="ij")
    m = np.zeros((NX, NY), dtype=bool)
    for ry in U1_ROW_Y:
        m |= (np.abs(YY - ry) <= 1.35) & (XX >= 59.5) & (XX <= 110.2)
    return m


_ASTAR_G = [INF] * (2 * NXY)
_ASTAR_PREV = [-1] * (2 * NXY)


def astar_flat_dir(starts, targets, cs_h, cs_v, cd, cv, node_limit=160000):
    tset = set(targets)
    txy = [divmod(q % NXY, NY) for q in targets]
    ti0 = min(a for a, _ in txy); ti1 = max(a for a, _ in txy)
    tj0 = min(b for _, b in txy); tj1 = max(b for _, b in txy)

    def h(idx):
        i, j = divmod(idx, NY)
        di = ti0 - i if i < ti0 else (i - ti1 if i > ti1 else 0)
        dj = tj0 - j if j < tj0 else (j - tj1 if j > tj1 else 0)
        return 1.15 * G * math.hypot(di, dj)

    g = _ASTAR_G
    prev = _ASTAR_PREV
    touched = []
    openq = []
    try:
        for s_ in starts:
            if g[s_] == INF:
                touched.append(s_)
            g[s_] = 0.0
            prev[s_] = -1
            heapq.heappush(openq, (h(s_ % NXY), 0.0, s_))

        HD = (NY, -NY)
        VD = (1, -1)
        DD = (NY + 1, NY - 1, -NY + 1, -NY - 1)
        GD = G * 1.41421356 * 1.02
        n = 0
        while openq:
            _, gc_val, u = heapq.heappop(openq)
            if gc_val > g[u] + 1e-9:
                continue
            if u in tset:
                path = []
                while u != -1:
                    path.append(u)
                    u = prev[u]
                return path[::-1]
            n += 1
            if n > node_limit:
                return None
            li = 1 if u >= NXY else 0
            idx = u - li * NXY
            base = li * NXY
            chl, cvl, cdl = cs_h[li], cs_v[li], cd[li]
            for d in HD:
                vi = idx + d
                v = base + vi
                c = 1.0 if v in tset else chl[vi]
                if c == INF:
                    continue
                ng = gc_val + G * c
                if ng < g[v]:
                    if g[v] == INF:
                        touched.append(v)
                    g[v] = ng; prev[v] = u
                    heapq.heappush(openq, (ng + h(vi), ng, v))
            for d in VD:
                vi = idx + d
                v = base + vi
                c = 1.0 if v in tset else cvl[vi]
                if c == INF:
                    continue
                ng = gc_val + G * c
                if ng < g[v]:
                    if g[v] == INF:
                        touched.append(v)
                    g[v] = ng; prev[v] = u
                    heapq.heappush(openq, (ng + h(vi), ng, v))
            for d in DD:
                vi = idx + d
                v = base + vi
                c = 1.0 if v in tset else cdl[vi]
                if c == INF:
                    continue
                ng = gc_val + GD * c
                if ng < g[v]:
                    if g[v] == INF:
                        touched.append(v)
                    g[v] = ng; prev[v] = u
                    heapq.heappush(openq, (ng + h(vi), ng, v))
            c = cv[idx]
            if c != INF:
                v = (NXY - base) + idx
                ng = gc_val + c
                if ng < g[v]:
                    if g[v] == INF:
                        touched.append(v)
                    g[v] = ng; prev[v] = u
                    heapq.heappush(openq, (ng + h(idx), ng, v))
        return None
    finally:
        for t in touched:
            g[t] = INF
            prev[t] = -1


def is_octilinear(p0, p1) -> bool:
    dx, dy = abs(p1[0] - p0[0]), abs(p1[1] - p0[1])
    if dx < 1e-3 or dy < 1e-3:
        return True
    return abs(dx - dy) < 0.02


def chamfer_and_simplify_net(net_name: str, pads, checker: ExactChecker):
    """Pass 1: DRC-safe octilinear straightening & zero-90-deg chamfering using ExactChecker.
    Updates checker.segs_by_layer LIVE after each layer so subsequent nets never cross!"""
    via_pts = [(v["x"], v["y"]) for v in checker.all_vias if v["net"] == net_name]
    pad_centers = [(p["x"], p["y"]) for p in pads if p["net"] == net_name]

    def is_pinned(x, y):
        for vx, vy in via_pts:
            if math.hypot(x - vx, y - vy) < 0.12:
                return True
        for px, py in pad_centers:
            if math.hypot(x - px, y - py) < 0.08:
                return True
        return False

    def key(x, y):
        return (round(x, 3), round(y, 3))

    for lay in LAYERS:
        lsegs = [{k: v for k, v in s.items() if k != "_id"}
                 for s in checker.segs_by_layer[lay] if s["net"] == net_name]
        if not lsegs:
            continue

        # Pass A: Octilinear chain straightening (1-seg H/V/45 or 2-seg 45-deg dogleg)
        for _ in range(4):
            adj = defaultdict(list)
            for idx, s in enumerate(lsegs):
                adj[key(s["x1"], s["y1"])].append((idx, 0))
                adj[key(s["x2"], s["y2"])].append((idx, 1))
            used = set()
            new_lsegs = []
            for start_idx in range(len(lsegs)):
                if start_idx in used:
                    continue
                s0 = lsegs[start_idx]
                w0 = s0["width"]
                chain_pts = [(s0["x1"], s0["y1"]), (s0["x2"], s0["y2"])]
                used.add(start_idx)
                while True:
                    cur = chain_pts[-1]
                    kcur = key(*cur)
                    if is_pinned(*cur) or len(adj[kcur]) != 2:
                        break
                    nxt_edge = None
                    for ei, end_i in adj[kcur]:
                        if ei not in used and abs(lsegs[ei]["width"] - w0) < 1e-4:
                            nxt_edge = (ei, end_i)
                    if nxt_edge is None:
                        break
                    ei, end_i = nxt_edge
                    used.add(ei)
                    se = lsegs[ei]
                    chain_pts.append((se["x2"], se["y2"]) if end_i == 0 else (se["x1"], se["y1"]))
                while True:
                    cur = chain_pts[0]
                    kcur = key(*cur)
                    if is_pinned(*cur) or len(adj[kcur]) != 2:
                        break
                    nxt_edge = None
                    for ei, end_i in adj[kcur]:
                        if ei not in used and abs(lsegs[ei]["width"] - w0) < 1e-4:
                            nxt_edge = (ei, end_i)
                    if nxt_edge is None:
                        break
                    ei, end_i = nxt_edge
                    used.add(ei)
                    se = lsegs[ei]
                    chain_pts.insert(0, (se["x2"], se["y2"]) if end_i == 0 else (se["x1"], se["y1"]))

                simp = [chain_pts[0]]
                ci = 0
                while ci < len(chain_pts) - 1:
                    p0 = chain_pts[ci]
                    jumped = False
                    hi = min(len(chain_pts) - 1, ci + 25)
                    for nj in range(hi, ci + 1, -1):
                        p1 = chain_pts[nj]
                        if is_octilinear(p0, p1) and checker.exact_seg_clear(lay, p0, p1, w0, net_name):
                            simp.append(p1)
                            ci = nj
                            jumped = True
                            break
                    if jumped:
                        continue
                    for nj in range(hi, ci + 2, -1):
                        p1 = chain_pts[nj]
                        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                        adx, ady = abs(dx), abs(dy)
                        if adx < 0.05 or ady < 0.05 or abs(adx - ady) < 0.05:
                            continue
                        d_diag = min(adx, ady)
                        sx, sy = math.copysign(1.0, dx), math.copysign(1.0, dy)
                        m1 = (round(p0[0] + sx * d_diag, 4), round(p0[1] + sy * d_diag, 4))
                        m2 = (round(p1[0] - sx * d_diag, 4), round(p1[1] - sy * d_diag, 4))
                        found_m = None
                        for mid in (m1, m2):
                            if (checker.exact_seg_clear(lay, p0, mid, w0, net_name) and
                                    checker.exact_seg_clear(lay, mid, p1, w0, net_name)):
                                found_m = mid
                                break
                        if found_m is not None:
                            simp.append(found_m)
                            simp.append(p1)
                            ci = nj
                            jumped = True
                            break
                    if not jumped:
                        ci += 1
                        simp.append(chain_pts[ci])

                for a, b in zip(simp, simp[1:]):
                    if math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-3:
                        new_lsegs.append(dict(layer=lay, net=net_name, width=w0,
                                              x1=round(a[0], 4), y1=round(a[1], 4),
                                              x2=round(b[0], 4), y2=round(b[1], 4)))
            lsegs = new_lsegs

        # Pass B: Merge collinear & eliminate EVERY remaining >50-deg bend!
        for _ in range(12):
            adj = defaultdict(list)
            for idx, s in enumerate(lsegs):
                adj[key(s["x1"], s["y1"])].append((idx, 0))
                adj[key(s["x2"], s["y2"])].append((idx, 1))
            merged_any = False
            dead = set()
            for pt, inc in list(adj.items()):
                if len(inc) != 2:
                    continue
                (i1, e1), (i2, e2) = inc
                if i1 == i2 or i1 in dead or i2 in dead:
                    continue
                s1, s2 = lsegs[i1], lsegs[i2]
                if abs(s1["width"] - s2["width"]) > 1e-4 or is_pinned(pt[0], pt[1]):
                    continue
                p1 = (s1["x2"], s1["y2"]) if e1 == 0 else (s1["x1"], s1["y1"])
                p2 = (s2["x2"], s2["y2"]) if e2 == 0 else (s2["x1"], s2["y1"])
                v1x, v1y = pt[0] - p1[0], pt[1] - p1[1]
                v2x, v2y = p2[0] - pt[0], p2[1] - pt[1]
                L1, L2 = math.hypot(v1x, v1y), math.hypot(v2x, v2y)
                if L1 < 1e-5 or L2 < 1e-5:
                    continue
                if (v1x * v2x + v1y * v2y) / (L1 * L2) > 0.999:
                    lsegs[i1]["x1"], lsegs[i1]["y1"] = round(p1[0], 4), round(p1[1], 4)
                    lsegs[i1]["x2"], lsegs[i1]["y2"] = round(p2[0], 4), round(p2[1], 4)
                    dead.add(i2)
                    merged_any = True
            if dead:
                lsegs = [s for idx, s in enumerate(lsegs) if idx not in dead]

            adj = defaultdict(list)
            for idx, s in enumerate(lsegs):
                adj[key(s["x1"], s["y1"])].append((idx, 0))
                adj[key(s["x2"], s["y2"])].append((idx, 1))
            chamfered_any = False
            dead_c = set()
            new_bevels = []
            for pt, inc in list(adj.items()):
                if len(inc) != 2 or is_pinned(pt[0], pt[1]):
                    continue
                (i1, e1), (i2, e2) = inc
                if i1 == i2 or i1 in dead_c or i2 in dead_c:
                    continue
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
                # First try direct octilinear diagonal replacement (p1 -> p2) if same width!
                if abs(s1["width"] - s2["width"]) < 1e-4 and is_octilinear(p1, p2) and \
                        checker.exact_seg_clear(lay, p1, p2, w, net_name):
                    lsegs[i1]["x1"], lsegs[i1]["y1"] = round(p1[0], 4), round(p1[1], 4)
                    lsegs[i1]["x2"], lsegs[i1]["y2"] = round(p2[0], 4), round(p2[1], 4)
                    dead_c.add(i2)
                    chamfered_any = True
                    continue
                # Else try 45-deg bevel down to 0.025mm
                for ch in (0.508, 0.381, 0.254, 0.18, 0.127, 0.09, 0.06, 0.04, 0.025):
                    dc = min(ch, L1 * 0.48, L2 * 0.48)
                    if dc < 0.024:
                        continue
                    q1 = (round(pt[0] - v1x / L1 * dc, 4), round(pt[1] - v1y / L1 * dc, 4))
                    q2 = (round(pt[0] + v2x / L2 * dc, 4), round(pt[1] + v2y / L2 * dc, 4))
                    if checker.exact_seg_clear(lay, q1, q2, w, net_name):
                        if e1 == 0:
                            s1["x1"], s1["y1"] = q1
                        else:
                            s1["x2"], s1["y2"] = q1
                        if e2 == 0:
                            s2["x1"], s2["y1"] = q2
                        else:
                            s2["x2"], s2["y2"] = q2
                        new_bevels.append(dict(layer=lay, net=net_name, width=w,
                                               x1=q1[0], y1=q1[1], x2=q2[0], y2=q2[1]))
                        chamfered_any = True
                        break
            if dead_c:
                lsegs = [s for idx, s in enumerate(lsegs) if idx not in dead_c]
            lsegs.extend(new_bevels)
            if not merged_any and not chamfered_any:
                break

        lsegs = [s for s in lsegs if math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"]) > 1e-3]
        checker.replace_net_layer_segs(lay, net_name, lsegs)


def count_bad_bends(segs, vias, pads, verbose=False):
    by_ln = defaultdict(list)
    for s in segs:
        by_ln[(s["layer"], s["net"])].append(s)
    via_by_net = defaultdict(list)
    for v in vias:
        via_by_net[v["net"]].append((v["x"], v["y"]))
    pad_by_net = defaultdict(list)
    for p in pads:
        pad_by_net[p["net"]].append((p["x"], p["y"]))
    bad = 0
    details = []
    for (lay, net), lsegs in by_ln.items():
        adj = defaultdict(list)
        for idx, s in enumerate(lsegs):
            adj[(round(s["x1"], 3), round(s["y1"], 3))].append((idx, 0))
            adj[(round(s["x2"], 3), round(s["y2"], 3))].append((idx, 1))
        for pt, inc in adj.items():
            if len(inc) != 2:
                continue
            if any(math.hypot(pt[0] - vx, pt[1] - vy) < 0.12 for vx, vy in via_by_net[net]):
                continue
            if any(math.hypot(pt[0] - px, pt[1] - py) < 0.08 for px, py in pad_by_net[net]):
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
            if ang > 50.0:
                bad += 1
                details.append((net, lay, pt, round(ang, 1), round(L1, 3), round(L2, 3)))
    if verbose and details:
        for d in details[:10]:
            print("  BAD BEND:", d)
    return bad


def add_parallel_u1_power_crossings(checker: ExactChecker):
    """Pass 2 (M-03): For any 0.50mm POWER_08 segment crossing a U1 pin row, add a parallel 0.50mm
    companion track on the opposite copper layer + end vias if verified clear in ExactChecker."""
    added_s, added_v = 0, 0
    for lay in LAYERS:
        opp_lay = LAYERS[1 - LAYERS.index(lay)]
        for s in list(checker.segs_by_layer[lay]):
            if s["net"] not in POWER_08 or s["width"] >= 0.79:
                continue
            y_mid = 0.5 * (s["y1"] + s["y2"])
            if not any(abs(y_mid - ry) <= 1.5 for ry in U1_ROW_Y):
                continue
            if abs(s["y2"] - s["y1"]) < 0.8:
                continue
            p0, p1 = (s["x1"], s["y1"]), (s["x2"], s["y2"])
            if not checker.exact_seg_clear(opp_lay, p0, p1, s["width"], s["net"]):
                continue
            if not (checker.exact_via_clear(p0[0], p0[1], s["net"], min_smd=0.22, min_drill=0.28) and
                    checker.exact_via_clear(p1[0], p1[1], s["net"], min_smd=0.22, min_drill=0.28)):
                continue
            checker.add_seg(dict(layer=opp_lay, net=s["net"], width=s["width"],
                                 x1=p0[0], y1=p0[1], x2=p1[0], y2=p1[1]))
            checker.add_via(dict(net=s["net"], x=p0[0], y=p0[1], size=VIA_D, drill=VIA_H))
            checker.add_via(dict(net=s["net"], x=p1[0], y=p1[1], size=VIA_D, drill=VIA_H))
            added_s += 1; added_v += 2
    return added_s, added_v


def net_total_length(checker: ExactChecker, net_name: str) -> float:
    L = 0.0
    for lay in LAYERS:
        for s in checker.segs_by_layer[lay]:
            if s["net"] == net_name:
                L += math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"])
    return L


def match_bus_lengths(checker: ExactChecker):
    """Pass 2.5: Clean octilinear bus length matching (45-deg trapezoid / chamfered U-trombone bumps).
    Strictly ZERO 90-deg bends, validated live with ExactChecker, max 3 neat bumps per net."""
    k_45 = math.sqrt(2.0) - 1.0  # ~0.41421356
    bumps_added = 0

    for bname, (bnets, limit) in MATCHED_BUSES.items():
        for _round in range(16):
            lens = {nm: net_total_length(checker, nm) for nm in bnets}
            mx, mn = max(lens.values()), min(lens.values())
            if mx - mn <= limit - 0.05:
                break
            nm = min(lens, key=lens.get)
            need = (mx - limit * 0.40) - lens[nm]
            if need <= 0.12:
                break

            # Gather all straight H or V segments of nm sorted longest first
            cand_segs = []
            for lay in LAYERS:
                for s in checker.segs_by_layer[lay]:
                    if s["net"] != nm:
                        continue
                    dx, dy = s["x2"] - s["x1"], s["y2"] - s["y1"]
                    L_s = math.hypot(dx, dy)
                    if L_s < 1.0:
                        continue
                    if abs(dy) < 1e-3 or abs(dx) < 1e-3:
                        cand_segs.append((L_s, lay, s))
            cand_segs.sort(key=lambda x: -x[0])

            best_move = None  # (score, lay, sid, new_segs, added_len)
            for L_s, lay, s in cand_segs:
                dx, dy = s["x2"] - s["x1"], s["y2"] - s["y1"]
                ux, uy = dx / L_s, dy / L_s
                w = s["width"]
                sid = s["_id"]
                margin_end = 0.15

                for side in (1.0, -1.0):
                    nx, ny = -uy * side, ux * side

                    # Shape 1: Pure 45-deg trapezoid (4x 45-deg bends): adds 2 * h * (sqrt(2)-1)
                    h_ideal = need / (2.0 * k_45)
                    h_max = min(3.8, (L_s - 2.0 * margin_end - 0.30) / 2.0)
                    h_cands = []
                    if h_max >= 0.35:
                        for h_try in (min(h_ideal, h_max), h_max, min(h_max, 1.5), min(h_max, 0.9), 0.5):
                            if 0.35 <= h_try <= h_max + 1e-6:
                                h_cands.append(("trap", round(h_try, 3), 0.0))

                    # Shape 2: Tall 45-deg-chamfered U-trombone (6x 45-deg bends) when need > 0.8mm
                    c_bev = 0.25
                    if need > 0.8 and L_s >= 2.0 * margin_end + 4.0 * c_bev + 0.30:
                        p_ideal = max(0.20, (need - 4.0 * c_bev * k_45) / 2.0)
                        for p_try in (min(p_ideal, 3.6), min(p_ideal, 2.2), min(p_ideal, 1.2), 0.6, 0.35):
                            if p_try >= 0.20:
                                h_cands.append(("utrom", c_bev, round(p_try, 3)))

                    for shape, p1v, p2v in h_cands:
                        for t_frac in (0.5, 0.35, 0.65, 0.25, 0.75):
                            if shape == "trap":
                                h = p1v
                                flat = min(0.60, max(0.30, L_s - 2.0 * margin_end - 2.0 * h))
                                span = 2.0 * h + flat
                                if span > L_s - 2.0 * margin_end + 1e-6:
                                    continue
                                t0 = margin_end + (L_s - 2.0 * margin_end - span) * t_frac
                                pts = [
                                    (s["x1"], s["y1"]),
                                    (s["x1"] + ux * t0, s["y1"] + uy * t0),
                                    (s["x1"] + ux * (t0 + h) + nx * h, s["y1"] + uy * (t0 + h) + ny * h),
                                    (s["x1"] + ux * (t0 + h + flat) + nx * h, s["y1"] + uy * (t0 + h + flat) + ny * h),
                                    (s["x1"] + ux * (t0 + span), s["y1"] + uy * (t0 + span)),
                                    (s["x2"], s["y2"]),
                                ]
                                added = 2.0 * h * k_45
                            else:
                                c = p1v
                                p_leg = p2v
                                flat = 0.35
                                span = 4.0 * c + flat
                                if span > L_s - 2.0 * margin_end + 1e-6:
                                    continue
                                t0 = margin_end + (L_s - 2.0 * margin_end - span) * t_frac
                                pts = [
                                    (s["x1"], s["y1"]),
                                    (s["x1"] + ux * t0, s["y1"] + uy * t0),
                                    (s["x1"] + ux * (t0 + c) + nx * c, s["y1"] + uy * (t0 + c) + ny * c),
                                    (s["x1"] + ux * (t0 + c) + nx * (c + p_leg), s["y1"] + uy * (t0 + c) + ny * (c + p_leg)),
                                    (s["x1"] + ux * (t0 + 2 * c) + nx * (2 * c + p_leg), s["y1"] + uy * (t0 + 2 * c) + ny * (2 * c + p_leg)),
                                    (s["x1"] + ux * (t0 + 2 * c + flat) + nx * (2 * c + p_leg), s["y1"] + uy * (t0 + 2 * c + flat) + ny * (2 * c + p_leg)),
                                    (s["x1"] + ux * (t0 + 3 * c + flat) + nx * (c + p_leg), s["y1"] + uy * (t0 + 3 * c + flat) + ny * (c + p_leg)),
                                    (s["x1"] + ux * (t0 + 3 * c + flat) + nx * c, s["y1"] + uy * (t0 + 3 * c + flat) + ny * c),
                                    (s["x1"] + ux * (t0 + span), s["y1"] + uy * (t0 + span)),
                                    (s["x2"], s["y2"]),
                                ]
                                added = 2.0 * p_leg + 4.0 * c * k_45

                            if added > need + limit * 0.45:
                                continue
                            # Check ALL bump segments with ExactChecker AND ensure no self-overlap
                            pts_r = [(round(a, 4), round(b, 4)) for a, b in pts]
                            segs_new = []
                            ok = True
                            for a, b in zip(pts_r, pts_r[1:]):
                                if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-3:
                                    continue
                                if not checker.exact_seg_clear(lay, a, b, w, nm, skip_ids={sid}):
                                    ok = False
                                    break
                                segs_new.append(dict(layer=lay, net=nm, width=w, x1=a[0], y1=a[1], x2=b[0], y2=b[1]))
                            if not ok or len(segs_new) < 3:
                                continue
                            # Also check non-adjacent new segments keep clearance from other segments of SAME net?
                            # (Avoid looping over own net's perpendicular stubs)
                            own_ok = True
                            for ns in segs_new[1:-1]:
                                p_a, p_b = (ns["x1"], ns["y1"]), (ns["x2"], ns["y2"])
                                for os_ in checker.segs_by_layer[lay]:
                                    if os_["net"] != nm or os_["_id"] == sid:
                                        continue
                                    # Skip segments sharing an endpoint with parent s
                                    if (math.hypot(os_["x1"] - s["x1"], os_["y1"] - s["y1"]) < 0.05 or
                                            math.hypot(os_["x2"] - s["x1"], os_["y2"] - s["y1"]) < 0.05 or
                                            math.hypot(os_["x1"] - s["x2"], os_["y1"] - s["y2"]) < 0.05 or
                                            math.hypot(os_["x2"] - s["x2"], os_["y2"] - s["y2"]) < 0.05):
                                        continue
                                    if seg_seg_dist(p_a, p_b, (os_["x1"], os_["y1"]), (os_["x2"], os_["y2"])) < w + 0.25:
                                        own_ok = False
                                        break
                                if not own_ok:
                                    break
                            if not own_ok:
                                continue
                            # Prefer exact fit & simpler Shape 1
                            score = abs(need - added) + (0.0 if shape == "trap" else 0.15)
                            if best_move is None or score < best_move[0]:
                                best_move = (score, lay, sid, segs_new, added)
                            if score < 0.25:
                                break
                        if best_move and best_move[0] < 0.25:
                            break
                    if best_move and best_move[0] < 0.25:
                        break
                if best_move and best_move[0] < 0.25:
                    break

            if best_move is None:
                break
            _, lay, sid, segs_new, added = best_move
            checker.remove_seg_by_id(lay, sid)
            for ns in segs_new:
                checker.add_seg(ns)
            bumps_added += 1
            print(f"  Length match [{bname}] {nm}: +{added:.2f} mm on {lay} ({len(segs_new)} segs)", flush=True)
    return bumps_added


def extract_gnd_zone_pts(orig_tree):
    z_orig = next(z for z in find_all(orig_tree, "zone") if find(z, "net") and str(find(z, "net")[1]) == "GND")
    poly_node = find(z_orig, "polygon")
    pts_node = find(poly_node, "pts")
    pts = [{"x": round(float(xy[1]), 4), "y": round(float(xy[2]), 4)} for xy in find_all(pts_node, "xy")]
    return poly_node, pts


def write_sim_pcb(orig_tree, net_by_name, new_segs, new_vias, poly_node):
    uses_str_net = any(
        isinstance(it, list) and it and it[0] == "segment" and find(it, "net") and not str(find(it, "net")[1]).isdigit()
        for it in orig_tree
    )
    out = [it for it in orig_tree if not (isinstance(it, list) and it and it[0] in ("segment", "via"))]

    for idx, s in enumerate(new_segs):
        nval = s["net"] if uses_str_net else net_by_name[s["net"]]
        uid = str(_uuid.uuid5(_uuid.NAMESPACE_DNS, f"cln_seg_{idx}_{s['layer']}_{s['x1']}_{s['y1']}_{s['x2']}_{s['y2']}"))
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
        uid = str(_uuid.uuid5(_uuid.NAMESPACE_DNS, f"cln_via_{idx}_{v['x']}_{v['y']}"))
        out.append([
            Sym("via"),
            [Sym("at"), v["x"], v["y"]],
            [Sym("size"), v["size"]],
            [Sym("drill"), v["drill"]],
            [Sym("layers"), "F.Cu", "B.Cu"],
            [Sym("net"), nval],
            [Sym("uuid"), uid],
        ])

    for lay in ("F.Cu", "B.Cu"):
        z = [Sym("zone")]
        if uses_str_net:
            z.append([Sym("net"), "GND"])
        else:
            z.extend([[Sym("net"), net_by_name["GND"]], [Sym("net_name"), "GND"]])
        z.extend([
            [Sym("layer"), lay],
            [Sym("uuid"), str(_uuid.uuid5(_uuid.NAMESPACE_DNS, f"cln_gnd_th_{lay}"))],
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


def run_drc_json(pcb_path: Path, save_board: bool = False):
    cmd = [KCLI, "pcb", "drc", "--refill-zones", "--severity-all", "--format", "json", "-o", str(DRC_TMP)]
    if save_board:
        cmd.append("--save-board")
    cmd.append(str(pcb_path))
    subprocess.run(cmd, check=False, capture_output=True)
    data = json.loads(DRC_TMP.read_text(encoding="utf-8"))
    DRC_TMP.unlink(missing_ok=True)
    return data


def join_gnd_islands_exact(sim_pcb_path: Path, pads, checker: ExactChecker, S: Field, net_by_name) -> tuple[int, int]:
    """Parse KiCad's ACTUAL refilled GND filled_polygons from sim_pcb_path, Union-Find over
    (filled_polygons + gnd_pads + gnd_vias + gnd_segs), and merge ALL disconnected GND islands:
      Phase A: Kruskal stitching vias (0 tracks!) where F.Cu & B.Cu islands of different groups overlap.
      Phase B: Short octilinear 0.35mm A* GND bridges ONLY for remaining enclosed islands.
    """
    t2 = parse(sim_pcb_path.read_text(encoding="utf-8"))
    polys = []  # (layer, zname, pts, bbox)
    for z in find_all(t2, "zone"):
        net = find(z, "net")
        if not net or str(net[1]) != "GND":
            continue
        zname = str(find(z, "name")[1]) if find(z, "name") else ""
        lay_node = find(z, "layer")
        if not lay_node:
            continue
        lay = str(lay_node[1])
        for fp in find_all(z, "filled_polygon"):
            pts_n = find(fp, "pts")
            if not pts_n:
                continue
            pts = [(float(xy[1]), float(xy[2])) for xy in find_all(pts_n, "xy")]
            if len(pts) < 3:
                continue
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            polys.append((lay, zname, pts, (min(xs), max(xs), min(ys), max(ys))))

    gnd_pads = [p for p in pads if p["net"] == "GND"]
    gnd_vias = [v for v in checker.all_vias if v["net"] == "GND"]
    gnd_segs = [s for lay in LAYERS for s in checker.segs_by_layer[lay] if s["net"] == "GND"]

    n_poly, n_pad, n_via, n_seg = len(polys), len(gnd_pads), len(gnd_vias), len(gnd_segs)
    par = list(range(n_poly + n_pad + n_via + n_seg))

    def uf_find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    def uf_union(a, b):
        ra, rb = uf_find(a), uf_find(b)
        if ra != rb:
            par[rb] = ra
            return True
        return False

    def pt_near_poly(x, y, poly, bb, tol=0.32):
        if x < bb[0] - tol or x > bb[1] + tol or y < bb[2] - tol or y > bb[3] + tol:
            return False
        if pt_in_poly_scalar(poly, x, y):
            return True
        for a, b in zip(poly, poly[1:] + poly[:1]):
            if pt_seg_dist(x, y, a[0], a[1], b[0], b[1]) <= tol:
                return True
        return False

    for i, p in enumerate(gnd_pads):
        pi = n_poly + i
        tol = max(p["w"], p["h"]) / 2.0 + 0.32
        for k, (lay, _, pts, bb) in enumerate(polys):
            if lay in p["cu"] and pt_near_poly(p["x"], p["y"], pts, bb, tol=tol):
                uf_union(pi, k)
    for i, v in enumerate(gnd_vias):
        vi = n_poly + n_pad + i
        for k, (lay, _, pts, bb) in enumerate(polys):
            if pt_near_poly(v["x"], v["y"], pts, bb, tol=0.35):
                uf_union(vi, k)
    for i, s in enumerate(gnd_segs):
        si = n_poly + n_pad + n_via + i
        for ex, ey in ((s["x1"], s["y1"]), (s["x2"], s["y2"])):
            for k, (lay, _, pts, bb) in enumerate(polys):
                if lay == s["layer"] and pt_near_poly(ex, ey, pts, bb, tol=0.25):
                    uf_union(si, k)
            for j, p in enumerate(gnd_pads):
                if s["layer"] in p["cu"] and math.hypot(ex - p["x"], ey - p["y"]) <= max(p["w"], p["h"]) / 2.0 + 0.2:
                    uf_union(si, n_poly + j)
            for j, v in enumerate(gnd_vias):
                if math.hypot(ex - v["x"], ey - v["y"]) <= 0.35:
                    uf_union(si, n_poly + n_pad + j)

    def get_pad_groups():
        gs = defaultdict(list)
        for i, p in enumerate(gnd_pads):
            gs[uf_find(n_poly + i)].append(i)
        return gs

    groups = get_pad_groups()
    print(f"    [GND Island UF] {len(groups)} pad groups (before merge)", flush=True)
    added_v, added_s = 0, 0

    # Phase A: Kruskal stitching vias (0 tracks!) where F.Cu & B.Cu filled polygons of different pad groups overlap
    f_polys = [(k, pts, bb) for k, (lay, _, pts, bb) in enumerate(polys) if lay == "F.Cu"]
    b_polys = [(k, pts, bb) for k, (lay, _, pts, bb) in enumerate(polys) if lay == "B.Cu"]

    if len(groups) > 1:
        pad_roots = set(groups.keys())
        # Rasterize coarse step=2 grid (0.508mm) for overlapping F.Cu/B.Cu filled polygons
        cand_vias = []
        for i in range(2, NX - 2, 2):
            x = float(GX[i])
            f_hit_x = [(k, pts, bb) for k, pts, bb in f_polys if bb[0] <= x <= bb[1] and uf_find(k) in pad_roots]
            if not f_hit_x:
                continue
            b_hit_x = [(k, pts, bb) for k, pts, bb in b_polys if bb[0] <= x <= bb[1] and uf_find(k) in pad_roots]
            if not b_hit_x:
                continue
            for j in range(2, NY - 2, 2):
                y = float(GY[j])
                fk = -1
                for k, pts, bb in f_hit_x:
                    if bb[2] <= y <= bb[3] and pt_in_poly_scalar(pts, x, y):
                        fk = k; break
                if fk < 0:
                    continue
                bk = -1
                for k, pts, bb in b_hit_x:
                    if bb[2] <= y <= bb[3] and pt_in_poly_scalar(pts, x, y):
                        bk = k; break
                if bk < 0:
                    continue
                ra, rb = uf_find(fk), uf_find(bk)
                if ra != rb:
                    cand_vias.append((round(x, 4), round(y, 4), fk, bk))

        # Prefer high-margin via sites first (extra_margin=0.10, then 0.03)
        for em in (0.10, 0.03):
            for x, y, fk, bk in cand_vias:
                if uf_find(fk) == uf_find(bk):
                    continue
                if checker.exact_via_clear(x, y, "GND", extra_margin=em, min_smd=0.20, min_drill=0.30):
                    checker.add_via(dict(net="GND", x=x, y=y, size=VIA_D, drill=VIA_H, _stitch=True))
                    uf_union(fk, bk)
                    added_v += 1

    groups = get_pad_groups()
    print(f"    [GND Island UF] After Phase A Kruskal vias (+{added_v} vias): {len(groups)} pad groups remain", flush=True)

    # Phase B: Short octilinear 0.25mm A* GND bridges ONLY for remaining enclosed groups!
    if len(groups) > 1:
        main_g = max(groups, key=lambda g: len(groups[g]))

        def poly_interior_nodes(target_root):
            nodes = set()
            for idx, p in enumerate(gnd_pads):
                if uf_find(n_poly + idx) == uf_find(target_root):
                    nodes.update(pad_nodes_flat(p))
            for idx, v in enumerate(gnd_vias):
                if uf_find(n_poly + n_pad + idx) == uf_find(target_root):
                    vi = max(1, min(NX - 2, int(round((v["x"] - X0) / G))))
                    vj = max(1, min(NY - 2, int(round((v["y"] - Y0) / G))))
                    nodes.add(vi * NY + vj)
                    nodes.add(NXY + vi * NY + vj)
            for k, (lay, _, pts, bb) in enumerate(polys):
                if uf_find(k) != uf_find(target_root):
                    continue
                li = LAYERS.index(lay)
                i0 = max(1, int(math.ceil((bb[0] - X0) / G)))
                i1 = min(NX - 2, int(math.floor((bb[1] - X0) / G)))
                j0 = max(1, int(math.ceil((bb[2] - Y0) / G)))
                j1 = min(NY - 2, int(math.floor((bb[3] - Y0) / G)))
                for ii in range(i0, i1 + 1, 2):
                    xx = float(GX[ii])
                    for jj in range(j0, j1 + 1, 2):
                        if pt_in_poly_scalar(pts, xx, float(GY[jj])):
                            nodes.add(li * NXY + ii * NY + jj)
            return list(nodes)

        target_nodes = poly_interior_nodes(main_g)
        for g, pad_idxs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            if uf_find(g) == uf_find(main_g):
                continue
            start_nodes = poly_interior_nodes(g)
            ns, nv = route_gnd_astar_bridge(start_nodes, target_nodes, checker, S, net_by_name, w=0.25)
            if ns or nv:
                added_s += ns; added_v += nv
                uf_union(g, main_g)
                target_nodes = poly_interior_nodes(main_g)
                rep = gnd_pads[pad_idxs[0]]
                print(f"      Phase B A* bridge for group {rep['ref']}.{rep['num']} ({len(pad_idxs)} pads): +{ns} seg, +{nv} via", flush=True)
        if added_s > 0:
            chamfer_and_simplify_net("GND", pads, checker)

    # Phase C: Check if any floating padless polygon exists on GND_B/GND_F and stitch with 1 via if clear
    pad_roots = set(get_pad_groups().keys())
    for k, (lay, zname, pts, bb) in enumerate(polys):
        if uf_find(k) in pad_roots:
            continue
        cx, cy = round(0.5 * (bb[0] + bb[1]), 4), round(0.5 * (bb[2] + bb[3]), 4)
        if pt_in_poly_scalar(pts, cx, cy) and checker.exact_via_clear(cx, cy, "GND", extra_margin=0.05, min_smd=0.22, min_drill=0.30):
            checker.add_via(dict(net="GND", x=cx, y=cy, size=VIA_D, drill=VIA_H, _stitch=True))
            added_v += 1
            print(f"      Phase C stitched padless {zname} island at ({cx:.2f},{cy:.2f})", flush=True)

    return added_s, added_v


def route_gnd_astar_bridge(starts, targets, checker: ExactChecker, S: Field, net_by_name, w: float = 0.30) -> tuple[int, int]:
    """Targeted A* octilinear GND bridge from an isolated GND group's pad/poly nodes to main GND group."""
    if not starts or not targets:
        return 0, 0
    gid = net_by_name["GND"]
    F = copy.deepcopy(S)
    for lay in LAYERS:
        li = LAYERS.index(lay)
        for s in checker.segs_by_layer[lay]:
            sw = s["width"]
            nid = net_by_name.get(s["net"], -999)
            i0, i1, j0, j1 = _win(min(s["x1"], s["x2"]), max(s["x1"], s["x2"]),
                                  min(s["y1"], s["y2"]), max(s["y1"], s["y2"]), R=sw / 2.0 + 0.6)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            F.add(li, i0, i1, j0, j1, dist_seg_np(s["x1"], s["y1"], s["x2"], s["y2"], xx, yy) - sw / 2.0, nid)
    for v in checker.all_vias:
        nid = net_by_name.get(v["net"], -999)
        i0, i1, j0, j1 = _win(v["x"], v["x"], v["y"], v["y"], R=v["size"] / 2.0 + 0.6)
        xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
        d = np.hypot(xx - v["x"], yy - v["y"]) - v["size"] / 2.0
        F.add(0, i0, i1, j0, j1, d, nid)
        F.add(1, i0, i1, j0, j1, d, nid)
        F.drill[i0:i1, j0:j1] = np.minimum(F.drill[i0:i1, j0:j1], np.hypot(xx - v["x"], yy - v["y"]) - v["drill"] / 2.0)

    border = np.zeros((NX, NY), dtype=bool)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    hw = w / 2.0
    cs_h, cs_v, cd = [], [], []
    for li in (0, 1):
        fl = F.foreign(li, gid)
        cs = np.where(fl >= hw + EXACT_CLR + M_STRAIGHT, np.float32(1.0), np.float32(INF)); cs[border] = np.float32(INF)
        cd_ = np.where(fl >= hw + EXACT_CLR + M_DIAG, np.float32(1.0), np.float32(INF)); cd_[border] = np.float32(INF)
        cs_h.append(cs.ravel().tolist()); cs_v.append(cs.ravel().tolist()); cd.append(cd_.ravel().tolist())
    vreq = VIA_D / 2.0 + EXACT_CLR + M_STRAIGHT
    cvv = np.where((F.foreign(0, gid) >= vreq) & (F.foreign(1, gid) >= vreq) &
                   (F.drill >= VIA_H / 2.0 + HOLE_CLR) &
                   (F.smd[0] >= VIA_D / 2.0 + 0.18) & (F.smd[1] >= VIA_D / 2.0 + 0.18), np.float32(2.0), np.float32(INF))
    cvv[border] = np.float32(INF)
    cv = cvv.ravel().tolist()

    path = astar_flat_dir(starts, targets, cs_h, cs_v, cd, cv, node_limit=140000)
    if not path:
        return 0, 0
    nodes3 = [(1 if q >= NXY else 0, (q % NXY) // NY, (q % NXY) % NY) for q in path]
    ns_added, nv_added = 0, 0
    cur = None
    for a, b in zip(nodes3, nodes3[1:]):
        if a[0] != b[0]:
            if cur:
                checker.add_seg(dict(layer=LAYERS[cur[0]], net="GND", width=w,
                                     x1=round(float(GX[cur[1][1]]), 4), y1=round(float(GY[cur[1][2]]), 4),
                                     x2=round(float(GX[cur[2][1]]), 4), y2=round(float(GY[cur[2][2]]), 4)))
                ns_added += 1; cur = None
            checker.add_via(dict(net="GND", x=round(float(GX[a[1]]), 4), y=round(float(GY[a[2]]), 4), size=VIA_D, drill=VIA_H))
            nv_added += 1
            continue
        d = (b[1] - a[1], b[2] - a[2])
        if cur and cur[0] == a[0] and cur[3] == d and cur[2] == a:
            cur = (cur[0], cur[1], b, d)
        else:
            if cur:
                checker.add_seg(dict(layer=LAYERS[cur[0]], net="GND", width=w,
                                     x1=round(float(GX[cur[1][1]]), 4), y1=round(float(GY[cur[1][2]]), 4),
                                     x2=round(float(GX[cur[2][1]]), 4), y2=round(float(GY[cur[2][2]]), 4)))
                ns_added += 1
            cur = (a[0], a, b, d)
    if cur:
        checker.add_seg(dict(layer=LAYERS[cur[0]], net="GND", width=w,
                             x1=round(float(GX[cur[1][1]]), 4), y1=round(float(GY[cur[1][2]]), 4),
                             x2=round(float(GX[cur[2][1]]), 4), y2=round(float(GY[cur[2][2]]), 4)))
        ns_added += 1
    return ns_added, nv_added


def main():
    print(f"Reading live-saved PCB (read-only): {PCB_IN}", flush=True)
    orig_tree, net_by_name, outline_segs, pads, holes, orig_seg_uuids, orig_via_uuids = parse_board(PCB_IN)
    poly_node, zone_polygon_pts = extract_gnd_zone_pts(orig_tree)
    print(f"Legacy copper to replace via Konnect: {len(orig_seg_uuids)} segs, {len(orig_via_uuids)} vias (GND zone pts={len(zone_polygon_pts)})", flush=True)

    S, outline_poly = build_static_field(outline_segs, pads, holes, net_by_name)
    sh_mask = build_sh_mask(pads)
    row_band = build_row_band()

    # Soft thermal-relief breathing halo (0.85mm around SMD GND pads on their own copper layer)
    gnd_smd_halo = np.zeros((2, NX, NY), dtype=bool)
    for p in pads:
        if p["net"] == "GND" and p["type"] == "smd":
            li = LAYERS.index(p["cu"][0])
            r = 0.90 + max(p["w"], p["h"]) / 2.0
            i0, i1, j0, j1 = _win(p["x"] - r, p["x"] + r, p["y"] - r, p["y"] + r, R=0.2)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            gnd_smd_halo[li, i0:i1, j0:j1] |= (dist_pad(p, xx, yy) <= 0.85)

    # Group routable non-GND nets (>= 2 pads) — GND is handled by priority-1 pours + filled-poly closure!
    net_pads = defaultdict(list)
    for p in pads:
        if p["net"] and not p["net"].startswith("unconnected-"):
            net_pads[p["net"]].append(p)

    pri0_nets = {"LCD_SCLK", "LCD_MOSI", "LCD_DC", "MOT_L_A", "MOT_L_B", "MOT_R_A", "MOT_R_B",
                 "I2S_BCLK", "I2S_LRCK", "I2S_DOUT"}
    pri2_nets = {"I2C_SDA", "I2C_SCL"}

    order = []
    for nm, ps in net_pads.items():
        if nm == "GND" or len(ps) < 2:
            continue
        # Canonical pad ordering for I2C so SDA & SCL share identical parallel trunk topology!
        if nm in I2C_CANON_ORDER:
            rank = {r: i for i, r in enumerate(I2C_CANON_ORDER[nm])}
            ps = sorted(ps, key=lambda p: rank.get(p["ref"], 99))
        span = (max(p["x"] for p in ps) - min(p["x"] for p in ps)) + (max(p["y"] for p in ps) - min(p["y"] for p in ps))
        if nm in pri0_nets:
            pri = 0
        elif nm in POWER_08:
            pri = 1
        elif nm in pri2_nets:
            pri = 2
        elif nm in POWER_05:
            pri = 3
        else:
            pri = 4
        order.append((pri, span, nm, ps))
    order.sort(key=lambda x: (x[0], x[1], x[2]))
    names = [o[2] for o in order]
    k_of = {nm: k for k, nm in enumerate(names)}
    NN = len(names)
    print(f"Routing {NN} non-GND nets from scratch via full-board PathFinder (GND via pours+closure)...", flush=True)

    stack = np.full((NN, 2, NX, NY), BIG, dtype=np.float32)
    hist = np.zeros((2, NX, NY), dtype=np.float32)
    border = np.zeros((NX, NY), dtype=bool)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    VIA_REQ = VIA_D / 2.0 + CLR + M_STRAIGHT
    via_static = (S.drill >= VIA_H / 2.0 + HOLE_CLR) & (S.smd[0] >= VIA_D / 2.0 + 0.18) & (S.smd[1] >= VIA_D / 2.0 + 0.18)

    info = {}
    for _, _, nm, ps in order:
        nid = net_by_name[nm]
        wf = net_width_target(nm)
        wn = net_width_neck(nm)
        neck = row_band.copy()
        for p in ps:
            r = 1.8 + max(p["w"], p["h"]) / 2.0
            i0, i1, j0, j1 = _win(p["x"] - r, p["x"] + r, p["y"] - r, p["y"] + r, R=0.2)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            neck[i0:i1, j0:j1] |= (dist_pad(p, xx, yy) <= 1.8)
        sf = [S.foreign(0, nid), S.foreign(1, nid)]
        vs = via_static & (sf[0] >= VIA_REQ) & (sf[1] >= VIA_REQ)
        pnodes = [pad_nodes_flat(p) for p in ps]
        info[nm] = dict(nid=nid, wf=wf, wn=wn, pads_obj=ps, neck=neck, sf=sf, vs=vs, pnodes=pnodes, items=([], []), steps=[], fail=[])

    def dyn_foreign(k):
        keep = stack[k].copy()
        stack[k] = BIG
        df = stack.min(axis=0)
        stack[k] = keep
        return df

    def rebuild(k, segs, vias):
        a = np.full((2, NX, NY), BIG, dtype=np.float32)
        for s in segs:
            li = LAYERS.index(s["layer"])
            w = s["width"]
            i0, i1, j0, j1 = _win(min(s["x1"], s["x2"]), max(s["x1"], s["x2"]),
                                  min(s["y1"], s["y2"]), max(s["y1"], s["y2"]), R=w / 2.0 + 0.7)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            a[li, i0:i1, j0:j1] = np.minimum(a[li, i0:i1, j0:j1], dist_seg_np(s["x1"], s["y1"], s["x2"], s["y2"], xx, yy) - w / 2.0)
        for v in vias:
            i0, i1, j0, j1 = _win(v["x"], v["x"], v["y"], v["y"], R=v["size"] / 2.0 + 0.7)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            d = np.hypot(xx - v["x"], yy - v["y"]) - v["size"] / 2.0
            a[0, i0:i1, j0:j1] = np.minimum(a[0, i0:i1, j0:j1], d)
            a[1, i0:i1, j0:j1] = np.minimum(a[1, i0:i1, j0:j1], d)
        stack[k] = a

    def route_net(nm, pres_fac, clr_override=None, hard_avoid=False):
        I = info[nm]
        k = k_of[nm]
        df = dyn_foreign(k)
        c_use = CLR if clr_override is None else clr_override
        vreq = VIA_D / 2.0 + c_use + M_STRAIGHT
        hwf = I["wf"] / 2.0
        hwn = I["wn"] / 2.0
        w_sh = min(I["wn"], 0.38)
        hwsh = w_sh / 2.0
        cs_h, cs_v, cd = [], [], []
        fullok_s, fullok_d = [], []
        neckok_s, neckok_d = [], []
        for li in (0, 1):
            sfl, dfl = I["sf"][li], df[li]
            hm = 1.0 if hard_avoid else (1.0 + hist[li])
            mh, mv = (1.0, 1.08) if li == 0 else (1.08, 1.0)
            for m, is_diag in ((M_STRAIGHT, False), (M_DIAG, True)):
                okSf = sfl >= hwf + c_use + m
                okSn = (sfl >= hwn + c_use + m) & I["neck"] if hwn < hwf else np.zeros((NX, NY), dtype=bool)
                okSsh = (sfl >= hwsh + c_use + m) & sh_mask if hwsh < hwn else np.zeros((NX, NY), dtype=bool)
                okDf = dfl >= hwf + c_use + m
                okDn = dfl >= hwn + c_use + m
                okDsh = dfl >= hwsh + c_use + m
                if hard_avoid:
                    c = np.where(okSf & okDf, 1.0,
                                 np.where(okSn & okDn, 1.8,
                                          np.where(okSsh & okDsh, 2.2, INF)))
                else:
                    c = np.where(okSf & okDf, 1.0,
                                 np.where(okSn & okDn, 1.8,
                                          np.where(okSsh & okDsh, 2.2,
                                                   np.where(okSf, 1.0 + pres_fac,
                                                            np.where(okSn, 1.8 * (1.0 + pres_fac),
                                                                     np.where(okSsh, 2.2 * (1.0 + pres_fac), INF))))))
                c = (c * hm).astype(np.float32)
                c = np.where(gnd_smd_halo[li], c + np.float32(1.5), c).astype(np.float32)
                c[border] = np.float32(INF)
                if is_diag:
                    cd.append(c.ravel().tolist())
                    fullok_d.append(okSf.ravel())
                    neckok_d.append(okSn.ravel())
                else:
                    cs_h.append((c * np.float32(mh)).ravel().tolist())
                    cs_v.append((c * np.float32(mv)).ravel().tolist())
                    fullok_s.append(okSf.ravel())
                    neckok_s.append(okSn.ravel())
        okDv = (df[0] >= vreq) & (df[1] >= vreq)
        vs_local = I["vs"] if clr_override is None else (via_static & (I["sf"][0] >= vreq) & (I["sf"][1] >= vreq))
        if hard_avoid:
            cvv = np.where(vs_local & okDv, np.float32(1.8), np.float32(INF))
        else:
            cvv = np.where(vs_local, np.float32(1.8) * np.where(okDv, np.float32(1.0), np.float32(1.0 + pres_fac)) * (np.float32(1.0) + np.float32(0.5) * (hist[0] + hist[1])), np.float32(INF))
        cvv[border] = np.float32(INF)
        cv = cvv.ravel().tolist()

        pnodes = I["pnodes"]
        ps = I["pads_obj"]
        tree = set(pnodes[0])
        rest = list(range(1, len(pnodes)))
        segs_all, vias_all, steps_all, fail = [], [], [], []
        use_canon = nm in I2C_CANON_ORDER
        while rest:
            if not use_canon:
                cx = np.mean([GX[(q % NXY) // NY] for q in tree])
                cy = np.mean([GY[(q % NXY) % NY] for q in tree])
                rest.sort(key=lambda r: math.hypot(ps[r]["x"] - cx, ps[r]["y"] - cy))
            r = rest.pop(0)
            path = astar_flat_dir(tree, pnodes[r], cs_h, cs_v, cd, cv)
            if path is None:
                fail.append((ps[r]["ref"], ps[r]["num"]))
                continue
            nodes3 = [(1 if q >= NXY else 0, (q % NXY) // NY, (q % NXY) % NY) for q in path]
            cur = None
            for a, b in zip(nodes3, nodes3[1:]):
                if a[0] != b[0]:
                    if cur:
                        segs_all.append(cur); cur = None
                    vias_all.append(dict(net=nm, x=round(float(GX[a[1]]), 4), y=round(float(GY[a[2]]), 4), size=VIA_D, drill=VIA_H))
                    steps_all.append(("v", a[1], a[2], 0.0, 0.0))
                    continue
                d = (b[1] - a[1], b[2] - a[2])
                li = a[0]
                is_d = bool(d[0] and d[1])
                fo = fullok_d if is_d else fullok_s
                no = neckok_d if is_d else neckok_s
                ia, ib = a[1] * NY + a[2], b[1] * NY + b[2]
                if I["wf"] <= I["wn"] or (fo[li][ia] and fo[li][ib]):
                    w = I["wf"]
                elif no[li][ia] and no[li][ib]:
                    w = I["wn"]
                elif sh_mask[a[1], a[2]] or sh_mask[b[1], b[2]]:
                    w = w_sh
                else:
                    w = I["wn"]
                steps_all.append((li, b[1], b[2], w / 2.0, M_DIAG if is_d else M_STRAIGHT))
                if cur and cur[0] == li and cur[3] == d and abs(cur[4] - w) < 1e-4 and cur[2] == a:
                    cur = (li, cur[1], b, d, w)
                else:
                    if cur:
                        segs_all.append(cur)
                    cur = (li, a, b, d, w)
            if cur:
                segs_all.append(cur)
            tree |= set(path) | set(pnodes[r])
        segs = [
            dict(layer=LAYERS[li], net=nm, width=w,
                 x1=round(float(GX[p0[1]]), 4), y1=round(float(GY[p0[2]]), 4),
                 x2=round(float(GX[p1[1]]), 4), y2=round(float(GY[p1[2]]), 4))
            for li, p0, p1, _, w in segs_all if p0[1:] != p1[1:]
        ]
        I["items"] = (segs, vias_all)
        I["steps"] = steps_all
        I["fail"] = fail
        rebuild(k, segs, vias_all)

    def count_viol():
        nv, bn, viol_pts = 0, [], []
        for nm in names:
            I = info[nm]
            df = dyn_foreign(k_of[nm])
            bad = 0
            for st in I["steps"]:
                if st[0] == "v":
                    _, i, j, _, _ = st
                    if df[0, i, j] < VIA_REQ or df[1, i, j] < VIA_REQ:
                        hist[0, i, j] += HINC; hist[1, i, j] += HINC; bad += 1
                        viol_pts.append((i, j))
                else:
                    li, i, j, hw, m = st
                    if df[li, i, j] < hw + CLR + m:
                        hist[li, i, j] += HINC; bad += 1
                        viol_pts.append((i, j))
            if bad:
                bn.append(nm)
            nv += bad
        return nv, bn, viol_pts

    pres_fac = 0.5
    redo = list(names)
    best = (10**9, None)
    rng = np.random.default_rng(42)
    for it in range(110):
        for nm in (names if it < 8 else redo):
            route_net(nm, pres_fac)
        nviol, bad_nets, vpts = count_viol()
        nfail = sum(len(info[nm]["fail"]) for nm in names)
        tot_s = sum(len(info[nm]["items"][0]) for nm in names)
        print(f"  PF iter {it+1:2d}: viol={nviol:4d} bad_nets={len(bad_nets):2d} fail={nfail} segs={tot_s} {bad_nets[:6]}", flush=True)
        if nviol + 1000 * nfail < best[0]:
            best = (nviol + 1000 * nfail, {
                nm: (([dict(s) for s in info[nm]["items"][0]], [dict(v) for v in info[nm]["items"][1]]),
                     list(info[nm]["steps"]), list(info[nm]["fail"]))
                for nm in names
            })
        if nviol == 0 and nfail == 0:
            break
        RIP = int(round(1.6 / G))
        near = set(bad_nets)
        if vpts:
            vmask = np.zeros((NX, NY), dtype=bool)
            for vi, vj in vpts:
                vmask[max(0, vi - RIP):min(NX, vi + RIP + 1), max(0, vj - RIP):min(NY, vj + RIP + 1)] = True
            for nm in names:
                if nm not in near and any(vmask[s[1], s[2]] for s in info[nm]["steps"]):
                    near.add(nm)
        redo = [nm for nm in names if nm in near]
        rng.shuffle(redo)
        pres_fac = min(pres_fac * 1.22, 80.0)
        gc.collect()

    if best[1] is not None:
        for nm, (items, steps, fail) in best[1].items():
            info[nm]["items"], info[nm]["steps"], info[nm]["fail"] = items, steps, fail
            rebuild(k_of[nm], *items)

    # Assemble initial 44-net copper
    raw_segs, raw_vias = [], []
    for nm in names:
        s_k, v_k = info[nm]["items"]
        raw_segs.extend(s_k)
        raw_vias.extend(v_k)
    seen_v, uniq_v = set(), []
    for v in raw_vias:
        kv = (v["net"], round(v["x"], 3), round(v["y"], 3))
        if kv not in seen_v:
            seen_v.add(kv); uniq_v.append(v)

    bends_before = count_bad_bends(raw_segs, uniq_v, pads)
    print(f"\nBefore Pass 1 (ExactChecker): {len(raw_segs)} segs, {len(uniq_v)} vias, 90/acute bends={bends_before}", flush=True)

    # Build ExactChecker and run Pass 1 (live-updating!)
    checker = ExactChecker(outline_poly, outline_segs, pads, holes, raw_segs, uniq_v)
    for nm in names:
        chamfer_and_simplify_net(nm, pads, checker)
    # Second pass for any newly opened corridors
    for nm in names:
        chamfer_and_simplify_net(nm, pads, checker)

    segs_p1 = checker.get_all_segs()
    bends_p1 = count_bad_bends(segs_p1, checker.all_vias, pads, verbose=True)
    print(f"After Pass 1 (straighten+chamfer): {len(segs_p1)} segs, {len(checker.all_vias)} vias, 90/acute bends={bends_p1}", flush=True)

    # Pass 2: Dual-layer parallel U1 power crossings (M-03)
    par_s, par_v = add_parallel_u1_power_crossings(checker)
    print(f"Pass 2 dual-layer U1 power crossings: +{par_s} segs, +{par_v} vias", flush=True)

    # Pass 3: Initial GND stitching vias (pitch=3.5mm) + Real Filled-Polygon DRC Closure Loop
    stitch_count = 0
    step = int(round(3.5 / G))
    for i in range(3, NX - 3, step):
        for j in range(3, NY - 3, step):
            x, y = round(float(GX[i]), 4), round(float(GY[j]), 4)
            if checker.exact_via_clear(x, y, "GND", extra_margin=0.14, min_smd=0.35, min_drill=0.45):
                checker.add_via(dict(net="GND", x=x, y=y, size=VIA_D, drill=VIA_H, _stitch=True))
                stitch_count += 1
    print(f"Pass 3 initial GND stitching vias (3.5mm pitch): +{stitch_count}", flush=True)

    pad_lookup = {(p["ref"], p["num"]): p for p in pads}

    def sync_stack_from_checker():
        for nm in names:
            ns_n = [{k: v for k, v in s.items() if k != "_id"} for lay in LAYERS for s in checker.segs_by_layer[lay] if s["net"] == nm]
            nv_n = [v for v in checker.all_vias if v["net"] == nm]
            rebuild(k_of[nm], ns_n, nv_n)

    def group_reroute_subset(sub_nets: list[str], clr_use: float = 0.212) -> bool:
        """Remove ALL sub_nets simultaneously from stack, reroute widest-first with hard_avoid=True,
        falling back to a 15-iter mini-PathFinder on ONLY sub_nets. STRICTLY REVERTS unless sub_v == 0
        and zero fails so it can NEVER make DRC worse!"""
        sub_sorted = sorted(sub_nets, key=lambda n: (-info[n]["wf"], -len(info[n]["pads_obj"]), n))
        sync_stack_from_checker()
        saved = {nm: ([dict(s) for s in info[nm]["items"][0]], [dict(v) for v in info[nm]["items"][1]]) for nm in sub_sorted}
        for nm in sub_sorted:
            stack[k_of[nm]] = BIG
        failed_any = False
        for nm in sub_sorted:
            route_net(nm, pres_fac=150.0, clr_override=clr_use, hard_avoid=True)
            if info[nm]["fail"]:
                failed_any = True
        sub_v = 0
        if failed_any:
            # 15-iter mini-PathFinder on ONLY sub_sorted (all other nets stay frozen in stack!)
            pf = 1.0
            for _mi in range(15):
                for nm in sub_sorted:
                    route_net(nm, pres_fac=pf, clr_override=clr_use, hard_avoid=False)
                sub_v = 0
                for nm in sub_sorted:
                    df = dyn_foreign(k_of[nm])
                    for st in info[nm]["steps"]:
                        if st[0] == "v":
                            if df[0, st[1], st[2]] < VIA_REQ or df[1, st[1], st[2]] < VIA_REQ:
                                hist[0, st[1], st[2]] += HINC; hist[1, st[1], st[2]] += HINC; sub_v += 1
                        else:
                            if df[st[0], st[1], st[2]] < st[3] + clr_use + st[4]:
                                hist[st[0], st[1], st[2]] += HINC; sub_v += 1
                if sub_v == 0 and all(not info[nm]["fail"] for nm in sub_sorted):
                    break
                pf = min(pf * 1.35, 80.0)
        if sub_v > 0 or any(info[nm]["fail"] for nm in sub_sorted):
            # Strict revert — NEVER commit a colliding subset!
            for nm in sub_sorted:
                info[nm]["items"] = saved[nm]
                rebuild(k_of[nm], *saved[nm])
            print(f"      Reverted subset {sub_sorted} (residual sub_v={sub_v})", flush=True)
            return False
        for nm in sub_sorted:
            ns_n, nv_n = info[nm]["items"]
            for lay in LAYERS:
                checker.replace_net_layer_segs(lay, nm, [s for s in ns_n if s["layer"] == lay])
            checker.all_vias = [v for v in checker.all_vias if v["net"] != nm] + list(nv_n)
            chamfer_and_simplify_net(nm, pads, checker)
        return True

    def run_drc_closure(max_rounds=8):
        for rnd in range(1, max_rounds + 1):
            cur_segs = checker.get_all_segs()
            cur_vias = [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias]
            write_sim_pcb(orig_tree, net_by_name, cur_segs, cur_vias, poly_node)
            sim_drc = run_drc_json(SIM_PCB, save_board=True)
            errs = [v for v in sim_drc.get("violations", []) if v["severity"] == "error"]
            warns = [v for v in sim_drc.get("violations", []) if v["severity"] == "warning"]
            unconn = sim_drc.get("unconnected_items", [])
            dang_v = [v for v in (errs + warns) if v["type"] == "via_dangling"]
            dang_t = [v for v in (errs + warns) if v["type"] == "track_dangling"]
            print(f"  [DRC Closure Round {rnd}] Errors={len(errs)} {dict(Counter(v['type'] for v in errs))} | Unconn={len(unconn)} | via_dang={len(dang_v)} trk_dang={len(dang_t)}", flush=True)

            if len(errs) == 0 and len(unconn) == 0 and len(dang_v) == 0 and len(dang_t) == 0:
                return sim_drc

            changed = False

            # 1. Prune dangling vias & dangling tracks
            if dang_v:
                drop_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"]))
                            for dv in dang_v for it in dv.get("items", []) if "pos" in it]
                before_v = len(checker.all_vias)
                checker.all_vias = [
                    v for v in checker.all_vias
                    if not (v["net"] == "GND" and any(math.hypot(v["x"] - dx, v["y"] - dy) < 0.08 for dx, dy in drop_pts))
                ]
                if len(checker.all_vias) < before_v:
                    print(f"    Pruned {before_v - len(checker.all_vias)} dangling GND vias", flush=True)
                    changed = True
            if dang_t:
                drop_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"]))
                            for dt in dang_t for it in dt.get("items", []) if "pos" in it]
                pruned_t = 0
                for lay in LAYERS:
                    keep = []
                    for s in checker.segs_by_layer[lay]:
                        hit = any(pt_seg_dist(dx, dy, s["x1"], s["y1"], s["x2"], s["y2"]) < 0.08 for dx, dy in drop_pts)
                        if hit and s["net"] == "GND":
                            pruned_t += 1
                        else:
                            keep.append(s)
                    checker.segs_by_layer[lay] = keep
                if pruned_t:
                    print(f"    Pruned {pruned_t} dangling GND track stubs", flush=True)
                    changed = True

            # 2. First fix non-GND trace/via/pad errors BEFORE adding any GND bridges!
            bad_sig_nets = set()
            err_pts = []
            for e in errs:
                if e["type"] in ("clearance", "shorting_items", "tracks_crossing", "hole_clearance", "solder_mask_bridge"):
                    for it in e.get("items", []):
                        m = re.search(r"\[([^\]]+)\]", it.get("description", ""))
                        if m and m.group(1) in k_of:
                            bad_sig_nets.add(m.group(1))
                        if "pos" in it:
                            err_pts.append((float(it["pos"]["x"]), float(it["pos"]["y"])))
            if bad_sig_nets:
                # Only add up to 2 closest blocking neighbors within 0.55mm (NOT 14-net explosion!)
                near_cands = []
                for nm in names:
                    if nm in bad_sig_nets:
                        continue
                    md = min((pt_seg_dist(ex, ey, s["x1"], s["y1"], s["x2"], s["y2"])
                              for lay in LAYERS for s in checker.segs_by_layer[lay] if s["net"] == nm
                              for ex, ey in err_pts), default=99.0)
                    if md <= 0.55:
                        near_cands.append((md, nm))
                near_cands.sort()
                sub = sorted(bad_sig_nets | {nm for _, nm in near_cands[:2]})
                print(f"    Group rip-up-reroute ({len(sub)} nets): {sub}", flush=True)
                if group_reroute_subset(sub, clr_use=0.212):
                    changed = True
                elif len(bad_sig_nets) < len(sub):
                    # Try just bad_sig_nets alone
                    if group_reroute_subset(sorted(bad_sig_nets), clr_use=0.212):
                        changed = True
                if changed:
                    continue  # Re-check clean non-GND before touching GND!

            # 3. Fix starved_thermal on GND pad: push ONLY the closest 1-2 blocking foreign tracks back!
            starved_handled = False
            for e in errs:
                if e["type"] == "starved_thermal":
                    for it in e.get("items", []):
                        m = re.search(r"Pad\s+([^\s]+)\s+\[GND\]\s+of\s+([A-Za-z0-9_]+)", it.get("description", ""))
                        if not m:
                            continue
                        p = pad_lookup.get((m.group(2), m.group(1)))
                        if not p:
                            continue
                        lay = p["cu"][0]
                        li = LAYERS.index(lay)
                        r_bub = 0.95 + max(p["w"], p["h"]) / 2.0
                        i0, i1, j0, j1 = _win(p["x"] - r_bub, p["x"] + r_bub, p["y"] - r_bub, p["y"] + r_bub, R=0.2)
                        xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
                        d_p = dist_pad(p, xx, yy)
                        blockers = []
                        for s in checker.segs_by_layer[lay]:
                            if s["net"] in k_of:
                                dd = pt_seg_dist(p["x"], p["y"], s["x1"], s["y1"], s["x2"], s["y2"]) - max(p["w"], p["h"]) / 2.0
                                if dd <= 1.0:
                                    blockers.append((dd, s["net"]))
                        blockers.sort()
                        b_nets = []
                        for _, bn in blockers:
                            if bn not in b_nets:
                                b_nets.append(bn)
                            if len(b_nets) >= 2:
                                break
                        if b_nets:
                            for bn in b_nets:
                                info[bn]["sf"][li][i0:i1, j0:j1] = np.minimum(info[bn]["sf"][li][i0:i1, j0:j1], d_p - 0.50)
                            print(f"    Starved thermal on {p['ref']}.{p['num']} ({lay}): pushing back {b_nets}", flush=True)
                            if group_reroute_subset(b_nets, clr_use=0.212):
                                starved_handled = True; changed = True
            if starved_handled:
                continue

            # 4. ONLY once non-GND nets are clean (or unchanged), run real filled-polygon GND island merge!
            if unconn:
                ns_g, nv_g = join_gnd_islands_exact(SIM_PCB, pads, checker, S, net_by_name)
                if ns_g or nv_g:
                    changed = True

            if not changed:
                return sim_drc
        return sim_drc

    # Run DRC Closure BEFORE bus length matching so all 44 nets + GND islands are clean first
    gc.collect()
    run_drc_closure(max_rounds=8)

    # Pass 2.5: Clean octilinear bus length matching (AFTER DRC Closure so bumps stay clean & intact!)
    print("\n=== Bus Lengths BEFORE Matching ===", flush=True)
    for bname, (bnets, limit) in MATCHED_BUSES.items():
        lens = {nm: round(net_total_length(checker, nm), 2) for nm in bnets}
        dl = round(max(lens.values()) - min(lens.values()), 2)
        print(f"  {bname:8s}: {lens}  delta={dl:.2f} mm (limit {limit:.1f} mm)", flush=True)

    nbumps = match_bus_lengths(checker)
    print(f"Pass 2.5 bus length matching: {nbumps} neat 45-deg bumps added", flush=True)

    # One quick post-bump DRC closure verification (in case a bus bump split a GND pour pocket!)
    if nbumps > 0:
        run_drc_closure(max_rounds=4)
        # Top-up if closure rerouted anything
        extra_b = match_bus_lengths(checker)
        if extra_b:
            print(f"Post-closure bus top-up: +{extra_b} neat 45-deg bumps", flush=True)
            run_drc_closure(max_rounds=2)

    # Final metrics & audit
    all_segs = checker.get_all_segs()
    all_vias = [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias]
    bends_after = count_bad_bends(all_segs, all_vias, pads, verbose=True)

    bus_report = {}
    print("\n=== Final Bus Length Report ===", flush=True)
    for bname, (bnets, limit) in MATCHED_BUSES.items():
        lens = {}
        for nm in bnets:
            L = sum(math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"]) for s in all_segs if s["net"] == nm)
            lens[nm] = round(L, 2)
        dl = round(max(lens.values()) - min(lens.values()), 2) if lens else 0.0
        bus_report[bname] = {"lengths_mm": lens, "delta_mm": dl, "limit_mm": limit, "pass": dl <= limit}
        print(f"  {bname:8s}: {lens}  delta={dl:.2f} mm (limit {limit:.1f} mm) {'PASS' if dl <= limit else 'CHECK'}", flush=True)

    ax0, ax1, ay0, ay1 = ANT_KO
    min_ko = 99.0
    for s in all_segs:
        for k in range(5):
            x = s["x1"] + (s["x2"] - s["x1"]) * k / 4
            y = s["y1"] + (s["y2"] - s["y1"]) * k / 4
            d = math.hypot(max(ax0 - x, 0.0, x - ax1), max(ay0 - y, 0.0, y - ay1)) - s["width"] / 2.0
            min_ko = min(min_ko, d)
    print(f"Min track-edge distance to ANTENNA_KEEPOUT: {min_ko:.3f} mm", flush=True)
    print(f"Final 90/acute bends: {bends_after}", flush=True)

    write_sim_pcb(orig_tree, net_by_name, all_segs, all_vias, poly_node)
    sim_drc = run_drc_json(SIM_PCB)
    errs = [v for v in sim_drc.get("violations", []) if v["severity"] == "error"]
    warns = [v for v in sim_drc.get("violations", []) if v["severity"] == "warning"]
    unconn = sim_drc.get("unconnected_items", [])
    print(f"\n=== FINAL SIM DRC RESULT ===", flush=True)
    print(f"  Errors:      {len(errs)} {dict(Counter(v['type'] for v in errs))}", flush=True)
    print(f"  Warnings:    {len(warns)} {dict(Counter(v['type'] for v in warns))}", flush=True)
    print(f"  Unconnected: {len(unconn)}", flush=True)
    for e in errs[:15]:
        print("  ERR:", e["type"], e["description"], [i["description"] for i in e.get("items", [])])
    for u in unconn[:15]:
        print("  UNC:", [i["description"] for i in u.get("items", [])])

    SIM_PCB.unlink(missing_ok=True)
    SIM_PRO.unlink(missing_ok=True)

    plan = {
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
        },
    }
    PLAN_OUT.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(f"\nSaved plan to {PLAN_OUT}: new_segs={len(all_segs)}, new_vias={len(all_vias)}", flush=True)


if __name__ == "__main__":
    main()
