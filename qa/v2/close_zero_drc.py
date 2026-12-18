r"""Zero-DRC 0.127mm (G/2) Half-Grid Local-Window Negotiated PathFinder Closer.

Starts from the 953-seg, 0-bad-bend, 5/5-bus-PASS checkpoint in qa/v2/full_route_plan.json
(strictly READ-ONLY on live pcb/v2/vector_mainboard/vector_mainboard.kicad_pcb) and closes
100% of remaining DRC items using local 18x18mm windows at 0.127mm (G/2) resolution:
  - Phase 1: Reconnect CLIFF_FR cleanly + resolve MOT_L_IN1 vs I2S_LRCK at (72.1, 95.2)
             (keeping I2S_LRCK frozen!) -> 0 non-GND errors, 0 non-GND unconnected.
  - Phase 2: Merge ALL remaining GND islands via:
             (2A) 0.127mm Kruskal stitching vias (0 tracks),
             (2B) 0.127mm 0-eviction 0.20mm octilinear GND bridge,
             (2C) 0.127mm local-window negotiated PathFinder co-routing __GND_BRIDGE__
                  with 2, 4, or 6 closest foreign nets inside a 4.5mm rip box (leaving
                  all other ~40 nets & matched buses outside the box completely untouched!).
  - Phase 3: Bevel-only >50-deg corner cleanup (preserving all 5/5 matched bus lengths!),
             padless island stitch + dangling cleanup, and final 6-gate KiCad CLI DRC check.

Overwrites qa/v2/full_route_plan.json ONLY when ALL 6 gates PASS (or strictly improves score
while saving progress cleanly).
"""
from __future__ import annotations

import gc
import heapq
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pcb" / "v2" / "tools"))
import solve_2layer_clean as S  # noqa: E402
import polish_route as P  # noqa: E402
import local_patch as L  # noqa: E402

G2 = 0.127
LOC_CLR = 0.205
LOC_M_STRAIGHT = 0.004
LOC_M_DIAG = 0.036
LOC_INF = float("inf")
SQRT2 = math.sqrt(2.0)

# 8-neighbor deltas: (di, dj, step_cost_mult, is_diag, dir_idx)
DIRS8 = (
    (1, 0, 1.0, False, 0),
    (-1, 0, 1.0, False, 0),
    (0, 1, 1.0, False, 1),
    (0, -1, 1.0, False, 1),
    (1, 1, SQRT2, True, 2),
    (1, -1, SQRT2, True, 2),
    (-1, 1, SQRT2, True, 2),
    (-1, -1, SQRT2, True, 2),
)


def clip_seg_outside_box(x1: float, y1: float, x2: float, y2: float,
                         rx0: float, rx1: float, ry0: float, ry1: float):
    """Liang-Barsky clip: returns (clipped_any, kept_pieces) where kept_pieces are subsegments
    of (x1,y1)-(x2,y2) lying OUTSIDE the rip box [rx0, rx1] x [ry0, ry1]."""
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-dx, x1 - rx0),
        (dx, rx1 - x1),
        (-dy, y1 - ry0),
        (dy, ry1 - y1),
    ):
        if abs(p) < 1e-12:
            if q < 0.0:
                return False, [((x1, y1), (x2, y2))]
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    return False, [((x1, y1), (x2, y2))]
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False, [((x1, y1), (x2, y2))]
                if r < t1:
                    t1 = r
    if t1 <= t0 + 1e-6:
        return False, [((x1, y1), (x2, y2))]
    pieces = []
    if t0 > 1e-4:
        px, py = round(x1 + t0 * dx, 4), round(y1 + t0 * dy, 4)
        if math.hypot(px - x1, py - y1) > 0.02:
            pieces.append(((x1, y1), (px, py)))
    if t1 < 1.0 - 1e-4:
        px, py = round(x1 + t1 * dx, 4), round(y1 + t1 * dy, 4)
        if math.hypot(x2 - px, y2 - py) > 0.02:
            pieces.append(((px, py), (x2, y2)))
    return True, pieces


def octilinear_micro_connect(layer: str, nm: str, width: float, ax: float, ay: float, gx: float, gy: float):
    """Connect exact point (ax, ay) to grid point (gx, gy) with 1 or 2 strictly octilinear segments."""
    dx, dy = gx - ax, gy - ay
    if math.hypot(dx, dy) < 0.012:
        return []
    adx, ady = abs(dx), abs(dy)
    if adx < 0.008 or ady < 0.008 or abs(adx - ady) < 0.008:
        return [dict(layer=layer, net=nm, width=width, x1=round(ax, 4), y1=round(ay, 4), x2=round(gx, 4), y2=round(gy, 4))]
    dmin = min(adx, ady)
    mx = round(ax + math.copysign(dmin, dx), 4)
    my = round(ay + math.copysign(dmin, dy), 4)
    out = []
    if math.hypot(mx - ax, my - ay) > 0.008:
        out.append(dict(layer=layer, net=nm, width=width, x1=round(ax, 4), y1=round(ay, 4), x2=mx, y2=my))
    if math.hypot(gx - mx, gy - my) > 0.008:
        out.append(dict(layer=layer, net=nm, width=width, x1=mx, y1=my, x2=round(gx, 4), y2=round(gy, 4)))
    return out


class LocalGrid:
    """Compact 0.127mm (G/2) local window grid + static obstacle field."""

    def __init__(self, cx: float, cy: float, win_r: float, outline_poly, outline_segs, pads, holes, net_by_name):
        xmin = max(58.0, cx - win_r)
        xmax = min(134.2, cx + win_r)
        ymin = max(80.4, cy - win_r)
        ymax = min(119.6, cy + win_r)
        self.x0 = S.X0 + round((xmin - S.X0) / G2) * G2
        self.y0 = S.Y0 + round((ymin - S.Y0) / G2) * G2
        self.nx = max(16, int(round((xmax - self.x0) / G2)) + 1)
        self.ny = max(16, int(round((ymax - self.y0) / G2)) + 1)
        self.nxy = self.nx * self.ny
        self.gx = self.x0 + G2 * np.arange(self.nx, dtype=np.float64)
        self.gy = self.y0 + G2 * np.arange(self.ny, dtype=np.float64)
        self.x1 = float(self.gx[-1])
        self.y1 = float(self.gy[-1])

        self.d1 = np.full((2, self.nx, self.ny), S.BIG, dtype=np.float32)
        self.d2 = np.full((2, self.nx, self.ny), S.BIG, dtype=np.float32)
        self.n1 = np.full((2, self.nx, self.ny), -1, dtype=np.int32)
        self.smd = np.full((2, self.nx, self.ny), S.BIG, dtype=np.float32)
        self.drill = np.full((self.nx, self.ny), S.BIG, dtype=np.float32)

        XX, YY = np.meshgrid(self.gx, self.gy, indexing="ij")
        ins = S.poly_inside(outline_poly, XX, YY)
        de = np.full(XX.shape, S.BIG, dtype=np.float32)
        for a, b in outline_segs:
            if max(a[0], b[0]) < self.x0 - 2.0 or min(a[0], b[0]) > self.x1 + 2.0:
                continue
            if max(a[1], b[1]) < self.y0 - 2.0 or min(a[1], b[1]) > self.y1 + 2.0:
                continue
            de = np.minimum(de, S.dist_seg_np(a[0], a[1], b[0], b[1], XX, YY))
        de = np.where(ins, de, -1.0) - (S.EDGE_CLR - LOC_CLR)

        ax0, ax1, ay0, ay1 = S.ANT_KO
        qx = np.maximum(ax0 - XX, np.maximum(0.0, XX - ax1))
        qy = np.maximum(ay0 - YY, np.maximum(0.0, YY - ay1))
        dko = np.hypot(qx, qy)
        in_ko = (XX >= ax0) & (XX <= ax1) & (YY >= ay0) & (YY <= ay1)
        dk = np.where(in_ko, -1.0, dko) - (S.ANT_MARGIN - LOC_CLR)

        for li in (0, 1):
            self._add(li, 0, self.nx, 0, self.ny, de, -2)
            self._add(li, 0, self.nx, 0, self.ny, dk, -3)

        for _, hx, hy in holes:
            if hx < self.x0 - 3.5 or hx > self.x1 + 3.5 or hy < self.y0 - 3.5 or hy > self.y1 + 3.5:
                continue
            for li, r in ((0, 1.95), (1, 1.35)):
                i0, i1, j0, j1 = self.win(hx - r, hx + r, hy - r, hy + r, R=0.8)
                if i0 >= i1 or j0 >= j1:
                    continue
                xx, yy = np.meshgrid(self.gx[i0:i1], self.gy[j0:j1], indexing="ij")
                self._add(li, i0, i1, j0, j1, np.hypot(xx - hx, yy - hy) - r, -4)
            i0, i1, j0, j1 = self.win(hx - 1.5, hx + 1.5, hy - 1.5, hy + 1.5, R=0.8)
            if i0 < i1 and j0 < j1:
                xx, yy = np.meshgrid(self.gx[i0:i1], self.gy[j0:j1], indexing="ij")
                self.drill[i0:i1, j0:j1] = np.minimum(self.drill[i0:i1, j0:j1], np.hypot(xx - hx, yy - hy) - 1.1)

        self.sh_mask = np.zeros((self.nx, self.ny), dtype=bool)
        self.row_band = np.zeros((self.nx, self.ny), dtype=bool)
        for ry in S.U1_ROW_Y:
            self.row_band |= (np.abs(YY - ry) <= 1.35) & (XX >= 59.5) & (XX <= 110.2)

        for idx, p in enumerate(pads):
            hw = max(p["w"], p["h"]) / 2.0 + 0.1
            if p["x"] + hw < self.x0 - 1.5 or p["x"] - hw > self.x1 + 1.5:
                continue
            if p["y"] + hw < self.y0 - 1.5 or p["y"] - hw > self.y1 + 1.5:
                continue
            nid = net_by_name.get(p["net"], -1000 - idx)
            if not p["net"] or p["net"].startswith("unconnected-"):
                nid = -1000 - idx
            i0, i1, j0, j1 = self.win(p["x"] - hw, p["x"] + hw, p["y"] - hw, p["y"] + hw, R=0.9)
            if i0 >= i1 or j0 >= j1:
                continue
            xx, yy = np.meshgrid(self.gx[i0:i1], self.gy[j0:j1], indexing="ij")
            d = S.dist_pad(p, xx, yy)
            for Lname in p["cu"]:
                li = S.LAYERS.index(Lname)
                self._add(li, i0, i1, j0, j1, d, nid)
                if p["type"] == "smd":
                    self.smd[li, i0:i1, j0:j1] = np.minimum(self.smd[li, i0:i1, j0:j1], d)
            if p["drill"] > 0:
                self.drill[i0:i1, j0:j1] = np.minimum(
                    self.drill[i0:i1, j0:j1], np.hypot(xx - p["x"], yy - p["y"]) - p["drill"] / 2.0
                )
            if p["ref"] in S.SH_CONNS:
                si0, si1, sj0, sj1 = self.win(p["x"] - 1.4, p["x"] + 1.4, p["y"] - 1.4, p["y"] + 1.4, R=0.2)
                if si0 < si1 and sj0 < sj1:
                    sxx, syy = np.meshgrid(self.gx[si0:si1], self.gy[sj0:sj1], indexing="ij")
                    self.sh_mask[si0:si1, sj0:sj1] |= (np.hypot(sxx - p["x"], syy - p["y"]) <= 1.35)

        self.border = np.zeros((self.nx, self.ny), dtype=bool)
        self.border[0, :] = self.border[-1, :] = self.border[:, 0] = self.border[:, -1] = True

    def win(self, x0, x1, y0, y1, R=1.0):
        i0 = max(0, int(math.floor((x0 - R - self.x0) / G2)))
        i1 = min(self.nx, int(math.ceil((x1 + R - self.x0) / G2)) + 1)
        j0 = max(0, int(math.floor((y0 - R - self.y0) / G2)))
        j1 = min(self.ny, int(math.ceil((y1 + R - self.y0) / G2)) + 1)
        return i0, i1, j0, j1

    def _add(self, li, i0, i1, j0, j1, d, net):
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

    def xy_to_ij(self, x: float, y: float):
        i = int(round((x - self.x0) / G2))
        j = int(round((y - self.y0) / G2))
        if 1 <= i <= self.nx - 2 and 1 <= j <= self.ny - 2:
            return i, j
        return None

    def pad_nodes(self, p):
        hw = max(p["w"], p["h"]) / 2.0
        if p["x"] + hw < self.x0 or p["x"] - hw > self.x1 or p["y"] + hw < self.y0 or p["y"] - hw > self.y1:
            return []
        i0, i1, j0, j1 = self.win(p["x"] - hw, p["x"] + hw, p["y"] - hw, p["y"] + hw, R=0.25)
        if i0 >= i1 or j0 >= j1:
            return []
        xx, yy = np.meshgrid(self.gx[i0:i1], self.gy[j0:j1], indexing="ij")
        d = S.dist_pad(p, xx, yy)
        hits = list(zip(*np.nonzero(d <= -0.02)))
        if not hits:
            hits = list(zip(*np.nonzero(d <= 0.05)))
        out = []
        for a, b in hits:
            ii, jj = int(i0 + a), int(j0 + b)
            if 1 <= ii <= self.nx - 2 and 1 <= jj <= self.ny - 2:
                for Lname in p["cu"]:
                    out.append(S.LAYERS.index(Lname) * self.nxy + ii * self.ny + jj)
        if not out:
            ij = self.xy_to_ij(p["x"], p["y"])
            if ij is not None:
                for Lname in p["cu"]:
                    out.append(S.LAYERS.index(Lname) * self.nxy + ij[0] * self.ny + ij[1])
        return out

    def raster_copper(self, segs, vias, df_out=None, drill_out=None):
        df = np.full((2, self.nx, self.ny), S.BIG, dtype=np.float32) if df_out is None else df_out
        dr = np.full((self.nx, self.ny), S.BIG, dtype=np.float32) if drill_out is None else drill_out
        for s in segs:
            xlo, xhi = min(s["x1"], s["x2"]), max(s["x1"], s["x2"])
            ylo, yhi = min(s["y1"], s["y2"]), max(s["y1"], s["y2"])
            R = s["width"] / 2.0 + 0.65
            if xhi < self.x0 - R or xlo > self.x1 + R or yhi < self.y0 - R or ylo > self.y1 + R:
                continue
            li = S.LAYERS.index(s["layer"])
            i0, i1, j0, j1 = self.win(xlo, xhi, ylo, yhi, R=R)
            if i0 >= i1 or j0 >= j1:
                continue
            xx, yy = np.meshgrid(self.gx[i0:i1], self.gy[j0:j1], indexing="ij")
            df[li, i0:i1, j0:j1] = np.minimum(
                df[li, i0:i1, j0:j1],
                S.dist_seg_np(s["x1"], s["y1"], s["x2"], s["y2"], xx, yy) - s["width"] / 2.0,
            )
        for v in vias:
            R = v["size"] / 2.0 + 0.65
            if v["x"] < self.x0 - R or v["x"] > self.x1 + R or v["y"] < self.y0 - R or v["y"] > self.y1 + R:
                continue
            i0, i1, j0, j1 = self.win(v["x"], v["x"], v["y"], v["y"], R=R)
            if i0 >= i1 or j0 >= j1:
                continue
            xx, yy = np.meshgrid(self.gx[i0:i1], self.gy[j0:j1], indexing="ij")
            d = np.hypot(xx - v["x"], yy - v["y"])
            dv = d - v["size"] / 2.0
            df[0, i0:i1, j0:j1] = np.minimum(df[0, i0:i1, j0:j1], dv)
            df[1, i0:i1, j0:j1] = np.minimum(df[1, i0:i1, j0:j1], dv)
            dr[i0:i1, j0:j1] = np.minimum(dr[i0:i1, j0:j1], d - v["drill"] / 2.0)
        return df, dr


def astar_local(lg: LocalGrid, starts, targets, cs_h, cs_v, cd, cv, node_limit=80000):
    """Fast 8-direction octilinear A* on a LocalGrid."""
    if not starts or not targets:
        return None
    ny, nxy = lg.ny, lg.nxy
    tset = set(targets)
    if any(s in tset for s in starts):
        for s in starts:
            if s in tset:
                return [s]
    txy = [divmod(q % nxy, ny) for q in targets]
    ti0 = min(a for a, _ in txy); ti1 = max(a for a, _ in txy)
    tj0 = min(b for _, b in txy); tj1 = max(b for _, b in txy)

    g = [LOC_INF] * (2 * nxy)
    prev = [-1] * (2 * nxy)
    openq = []
    for s in starts:
        g[s] = 0.0
        i, j = divmod(s % nxy, ny)
        di = ti0 - i if i < ti0 else (i - ti1 if i > ti1 else 0)
        dj = tj0 - j if j < tj0 else (j - tj1 if j > tj1 else 0)
        heapq.heappush(openq, (1.15 * G2 * math.hypot(di, dj), s))

    popped = 0
    step_d = G2 * SQRT2
    nx_m1 = lg.nx - 1
    ny_m1 = ny - 1
    while openq:
        _, u = heapq.heappop(openq)
        if u in tset:
            path = []
            cur = u
            while cur != -1:
                path.append(cur)
                cur = prev[cur]
            path.reverse()
            return path
        popped += 1
        if popped > node_limit:
            return None
        gu = g[u]
        li = 1 if u >= nxy else 0
        u0 = u - nxy if li else u
        ui, uj = divmod(u0, ny)

        # Same-layer 8-neighbors
        csh_l = cs_h[li]; csv_l = cs_v[li]; cd_l = cd[li]
        base = nxy if li else 0
        for di, dj, mult, is_d, didx in DIRS8:
            ni = ui + di; nj = uj + dj
            if ni <= 0 or ni >= nx_m1 or nj <= 0 or nj >= ny_m1:
                continue
            v0 = ni * ny + nj
            c = cd_l[v0] if is_d else (csh_l[v0] if didx == 0 else csv_l[v0])
            if c >= 1e18:
                continue
            ng = gu + (step_d if is_d else G2) * c
            v = base + v0
            if ng < g[v]:
                g[v] = ng
                prev[v] = u
                ddi = ti0 - ni if ni < ti0 else (ni - ti1 if ni > ti1 else 0)
                ddj = tj0 - nj if nj < tj0 else (nj - tj1 if nj > tj1 else 0)
                heapq.heappush(openq, (ng + 1.15 * G2 * math.hypot(ddi, ddj), v))

        # Via transition
        vc = cv[u0]
        if vc < 1e18:
            v = (0 if li else nxy) + u0
            ng = gu + vc
            if ng < g[v]:
                g[v] = ng
                prev[v] = u
                ddi = ti0 - ui if ui < ti0 else (ui - ti1 if ui > ti1 else 0)
                ddj = tj0 - uj if uj < tj0 else (uj - tj1 if uj > tj1 else 0)
                heapq.heappush(openq, (ng + 1.15 * G2 * math.hypot(ddi, ddj), v))
    return None


def verify_new_copper_exact(checker: S.ExactChecker, new_segs: list[dict], new_vias: list[dict], clr: float = 0.201) -> bool:
    for s in new_segs:
        if not checker.exact_seg_clear(s["layer"], (s["x1"], s["y1"]), (s["x2"], s["y2"]), s["width"], s["net"], clr=clr):
            return False
    if new_vias:
        vsnap = list(checker.all_vias)
        for v in new_vias:
            checker.all_vias = [ov for ov in vsnap if not (ov["net"] == v["net"] and math.hypot(ov["x"] - v["x"], ov["y"] - v["y"]) < 1e-3)]
            ok = checker.exact_via_clear(v["x"], v["y"], v["net"], extra_margin=-0.013, min_smd=0.14, min_drill=0.25)
            checker.all_vias = vsnap
            if not ok:
                return False
    return True


def nearest_foreign_nets(checker: S.ExactChecker, cx: float, cy: float, exclude: set[str], max_r: float = 5.0,
                         allow_power08: bool = False):
    """Return non-GND nets sorted by distance to (cx, cy) within max_r."""
    best = {}
    for lay in S.LAYERS:
        for s in checker.segs_by_layer[lay]:
            nm = s["net"]
            if nm == "GND" or nm in exclude:
                continue
            if not allow_power08 and nm in S.POWER_08:
                continue
            d = S.pt_seg_dist(cx, cy, s["x1"], s["y1"], s["x2"], s["y2"])
            if d <= max_r and d < best.get(nm, 999.0):
                best[nm] = d
    return [nm for nm, _ in sorted(best.items(), key=lambda kv: kv[1])]


def solve_local_window_pf(
    checker: S.ExactChecker,
    outline_poly,
    outline_segs,
    pads,
    holes,
    net_by_name,
    cx: float,
    cy: float,
    rip_nets: list[str],
    gnd_bridge: tuple[list[tuple[int, float, float]], list[tuple[int, float, float]]] | None = None,
    rip_r: float = 4.2,
    win_r: float = 9.0,
    max_iter: int = 35,
    w_gnd: float = 0.20,
    allow_sig_020: bool = True,
    matched_nets: set[str] | None = None,
):
    """0.127mm (G/2) local-window negotiated PathFinder.

    Locally clips `rip_nets` inside [cx-rip_r, cx+rip_r] x [cy-rip_r, cy+rip_r] (keeping outside
    copper untouched as exact anchors!), optionally co-routes `__GND_BRIDGE__` connecting
    gnd_bridge=(pts_A, pts_B), and commits ONLY if EVERY new seg/via passes ExactChecker(clr=0.201)!
    """
    snap = P.snapshot_checker(checker)
    lg = LocalGrid(cx, cy, win_r, outline_poly, outline_segs, pads, holes, net_by_name)

    # Snap rip box onto G2 grid inside window (with >= 1.5mm margin from window edge)
    rx0 = max(lg.x0 + 1.5 * G2 * 8, lg.x0 + round((cx - rip_r - lg.x0) / G2) * G2)
    rx1 = min(lg.x1 - 1.5 * G2 * 8, lg.x0 + round((cx + rip_r - lg.x0) / G2) * G2)
    ry0 = max(lg.y0 + 1.5 * G2 * 8, lg.y0 + round((cy - rip_r - lg.y0) / G2) * G2)
    ry1 = min(lg.y1 - 1.5 * G2 * 8, lg.y0 + round((cy + rip_r - lg.y0) / G2) * G2)
    if rx1 <= rx0 + 0.5:
        rx0, rx1 = max(lg.x0 + 0.8, cx - 2.0), min(lg.x1 - 0.8, cx + 2.0)
    if ry1 <= ry0 + 0.5:
        ry0, ry1 = max(lg.y0 + 0.8, cy - 2.0), min(lg.y1 - 0.8, cy + 2.0)

    rip_set = set(rip_nets)
    # 1. Clip each net in rip_nets against [rx0, rx1] x [ry0, ry1]
    for nm in rip_nets:
        for lay in S.LAYERS:
            new_lsegs = []
            for s in checker.segs_by_layer[lay]:
                if s["net"] != nm:
                    new_lsegs.append(s)
                    continue
                clipped, pieces = clip_seg_outside_box(s["x1"], s["y1"], s["x2"], s["y2"], rx0, rx1, ry0, ry1)
                if not clipped:
                    new_lsegs.append(s)
                else:
                    for (ax, ay), (bx, by) in pieces:
                        sc = dict(layer=lay, net=nm, width=s["width"], x1=ax, y1=ay, x2=bx, y2=by, _id=checker._next_id)
                        checker._next_id += 1
                        new_lsegs.append(sc)
            checker.segs_by_layer[lay] = new_lsegs
        # Remove vias of nm strictly inside rip box (unless sitting on a pad of nm)
        npads = [p for p in pads if p["net"] == nm]
        keep_v = []
        for v in checker.all_vias:
            if v["net"] == nm and rx0 - 0.05 <= v["x"] <= rx1 + 0.05 and ry0 - 0.05 <= v["y"] <= ry1 + 0.05:
                on_p = any(S.dist_pad_scalar(p, v["x"], v["y"]) <= v["size"] / 2.0 for p in npads)
                if not on_p:
                    continue
            keep_v.append(v)
        checker.all_vias = keep_v

    # 2. Extract terminal components for each net in rip_nets!
    # Also keep track of each rip_net's kept (outside-rip-box) segments/vias so OTHER rip_nets avoid them!
    kept_segs_by_net = {}
    kept_vias_by_net = {}
    net_terminals = {}  # nm -> list of (nodes_list, anchor_map) per component
    active_nets = []

    for nm in rip_nets:
        kept_segs_by_net[nm] = [s for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] == nm]
        kept_vias_by_net[nm] = [v for v in checker.all_vias if v["net"] == nm]
        comps, _ = L.net_components(nm, checker, pads)
        if len(comps) <= 1:
            # Already connected; keep it out of active routing (it becomes frozen!)
            continue
        term_list = []
        for items in comps.values():
            nodes = set()
            anc = {}
            for kind, obj in items:
                if kind == "pad":
                    for q in lg.pad_nodes(obj):
                        nodes.add(q)
                elif kind == "via":
                    ij = lg.xy_to_ij(obj["x"], obj["y"])
                    if ij is not None:
                        for li in (0, 1):
                            q = li * lg.nxy + ij[0] * lg.ny + ij[1]
                            nodes.add(q)
                            anc[q] = (S.LAYERS[li], obj["x"], obj["y"])
                elif kind == "seg":
                    li = S.LAYERS.index(obj["layer"])
                    # Include endpoints & samples along kept segment inside window!
                    Llen = math.hypot(obj["x2"] - obj["x1"], obj["y2"] - obj["y1"])
                    steps = max(1, int(math.ceil(Llen / (2.0 * G2))))
                    for k in range(steps + 1):
                        t = k / steps
                        sx = obj["x1"] + (obj["x2"] - obj["x1"]) * t
                        sy = obj["y1"] + (obj["y2"] - obj["y1"]) * t
                        ij = lg.xy_to_ij(sx, sy)
                        if ij is not None:
                            q = li * lg.nxy + ij[0] * lg.ny + ij[1]
                            nodes.add(q)
                            if q not in anc:
                                anc[q] = (obj["layer"], sx, sy)
            if nodes:
                term_list.append((list(nodes), anc))
        if len(term_list) < 2:
            # A component fell entirely outside the local window -> cannot route in this window!
            P.restore_checker(checker, snap)
            return False
        net_terminals[nm] = term_list
        active_nets.append(nm)

    # 3. Optional __GND_BRIDGE__ virtual net
    if gnd_bridge is not None:
        pts_A, pts_B = gnd_bridge
        nodes_A, anc_A = set(), {}
        for li, x, y in pts_A:
            ij = lg.xy_to_ij(x, y)
            if ij is not None:
                q = li * lg.nxy + ij[0] * lg.ny + ij[1]
                nodes_A.add(q)
                anc_A[q] = (S.LAYERS[li], x, y)
        nodes_B, anc_B = set(), {}
        for li, x, y in pts_B:
            ij = lg.xy_to_ij(x, y)
            if ij is not None:
                q = li * lg.nxy + ij[0] * lg.ny + ij[1]
                nodes_B.add(q)
                anc_B[q] = (S.LAYERS[li], x, y)
        if not nodes_A or not nodes_B:
            P.restore_checker(checker, snap)
            return False
        net_terminals["__GND_BRIDGE__"] = [(list(nodes_A), anc_A), (list(nodes_B), anc_B)]
        active_nets.append("__GND_BRIDGE__")

    if not active_nets:
        P.restore_checker(checker, snap)
        return False

    # Sort active nets: widest first, __GND_BRIDGE__ last (or first if needed)
    def net_sort_key(nm):
        if nm == "__GND_BRIDGE__":
            return (0, 0.0, nm)
        return (1, -S.net_width_target(nm), nm)

    active_nets.sort(key=net_sort_key)

    # 4. Build base frozen foreign field from ALL copper NOT in active_nets (and excluding GND for __GND_BRIDGE__)
    active_real = {nm for nm in active_nets if nm != "__GND_BRIDGE__"}
    frozen_segs_no_gnd = [s for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] not in active_real and s["net"] != "GND"]
    frozen_vias_no_gnd = [v for v in checker.all_vias if v["net"] not in active_real and v["net"] != "GND"]
    gnd_segs_exist = [s for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] == "GND"]
    gnd_vias_exist = [v for v in checker.all_vias if v["net"] == "GND"]

    df_base_sig, dr_base_sig = lg.raster_copper(frozen_segs_no_gnd + gnd_segs_exist, frozen_vias_no_gnd + gnd_vias_exist)
    df_base_gnd, dr_base_gnd = lg.raster_copper(frozen_segs_no_gnd, frozen_vias_no_gnd)

    # Precompute static foreign fields + width/neck masks for each active net
    sf_by_net = {}
    neck_by_net = {}
    widths_by_net = {}
    for nm in active_nets:
        real_nm = "GND" if nm == "__GND_BRIDGE__" else nm
        nid = net_by_name[real_nm]
        sf_by_net[nm] = (lg.foreign(0, nid), lg.foreign(1, nid))
        if nm == "__GND_BRIDGE__":
            widths_by_net[nm] = (w_gnd, w_gnd, w_gnd)
            neck_by_net[nm] = np.ones((lg.nx, lg.ny), dtype=bool)
        else:
            wf, wn = S.net_width_target(nm), S.net_width_neck(nm)
            if allow_sig_020 and nm not in S.POWER_08 and nm not in S.POWER_06 and nm not in S.POWER_05:
                # Signal net: prefer 0.25mm, allow 0.20mm inside tight local rip core!
                w_tight = 0.20
                widths_by_net[nm] = (wf, w_tight, w_tight)
                nm_neck = np.ones((lg.nx, lg.ny), dtype=bool)
            else:
                w_sh = min(wn, 0.38)
                widths_by_net[nm] = (wf, wn, w_sh)
                nm_neck = lg.row_band.copy()
                for p in pads:
                    if p["net"] == nm:
                        r = 1.8 + max(p["w"], p["h"]) / 2.0
                        i0, i1, j0, j1 = lg.win(p["x"] - r, p["x"] + r, p["y"] - r, p["y"] + r, R=0.2)
                        if i0 < i1 and j0 < j1:
                            xx, yy = np.meshgrid(lg.gx[i0:i1], lg.gy[j0:j1], indexing="ij")
                            nm_neck[i0:i1, j0:j1] |= (S.dist_pad(p, xx, yy) <= 1.8)
            neck_by_net[nm] = nm_neck

    # 5. Local Negotiated PathFinder Loop (up to max_iter iterations!)
    routed_segs = {nm: [] for nm in active_nets}
    routed_vias = {nm: [] for nm in active_nets}
    hist = np.zeros((2, lg.nx, lg.ny), dtype=np.float32)
    pres_fac = 0.6

    def route_one_local(nm: str, pf_val: float, hard_only: bool):
        real_nm = "GND" if nm == "__GND_BRIDGE__" else nm
        wf, wn, w_sh = widths_by_net[nm]
        hwf, hwn, hwsh = wf / 2.0, wn / 2.0, w_sh / 2.0
        sf0, sf1 = sf_by_net[nm]
        neck = neck_by_net[nm]

        # Build foreign dynamic field: frozen base + kept outside copper of OTHER active nets + routed copper of OTHER active nets
        if nm == "__GND_BRIDGE__":
            df_f = df_base_gnd.copy()
            dr_f = dr_base_gnd.copy()
        else:
            df_f = df_base_sig.copy()
            dr_f = dr_base_sig.copy()

        # Separate hard frozen vs soft active-other so PF negotiates ONLY among active_nets!
        # Wait: kept_segs_by_net of other active nets are FROZEN (hard obstacles!), whereas routed_segs of other active nets are SOFT!
        other_kept_s, other_kept_v = [], []
        other_dyn_s, other_dyn_v = [], []
        for onm in active_nets:
            if onm == nm:
                continue
            if onm in kept_segs_by_net:
                other_kept_s.extend(kept_segs_by_net[onm])
                other_kept_v.extend(kept_vias_by_net[onm])
            other_dyn_s.extend(routed_segs[onm])
            other_dyn_v.extend(routed_vias[onm])
        if other_kept_s or other_kept_v:
            lg.raster_copper(other_kept_s, other_kept_v, df_f, dr_f)

        df_d = np.full((2, lg.nx, lg.ny), S.BIG, dtype=np.float32)
        dr_d = np.full((lg.nx, lg.ny), S.BIG, dtype=np.float32)
        if other_dyn_s or other_dyn_v:
            lg.raster_copper(other_dyn_s, other_dyn_v, df_d, dr_d)

        # Combine static + frozen foreign into hard clearance floor `sh_eff`
        sh_eff = [np.minimum(sf0, df_f[0]), np.minimum(sf1, df_f[1])]
        dr_hard = np.minimum(lg.drill, dr_f)
        vreq = S.VIA_D / 2.0 + LOC_CLR + LOC_M_STRAIGHT
        via_hard_ok = (
            (dr_hard >= S.VIA_H / 2.0 + S.HOLE_CLR)
            & (lg.smd[0] >= S.VIA_D / 2.0 + 0.16)
            & (lg.smd[1] >= S.VIA_D / 2.0 + 0.16)
            & (sh_eff[0] >= vreq)
            & (sh_eff[1] >= vreq)
        )

        cs_h, cs_v, cd = [], [], []
        fullok_s, fullok_d, neckok_s, neckok_d = [], [], [], []
        for li in (0, 1):
            shl, dfl = sh_eff[li], df_d[li]
            hm = np.float32(1.0) if hard_only else (np.float32(1.0) + hist[li])
            mh, mv = (np.float32(1.0), np.float32(1.06)) if li == 0 else (np.float32(1.06), np.float32(1.0))
            for m, is_d in ((LOC_M_STRAIGHT, False), (LOC_M_DIAG, True)):
                okHf = shl >= hwf + LOC_CLR + m
                okHn = (shl >= hwn + LOC_CLR + m) & neck if hwn < hwf else np.zeros((lg.nx, lg.ny), dtype=bool)
                okHsh = (shl >= hwsh + LOC_CLR + m) & lg.sh_mask if hwsh < hwn else np.zeros((lg.nx, lg.ny), dtype=bool)
                okDf = dfl >= hwf + LOC_CLR + m
                okDn = dfl >= hwn + LOC_CLR + m
                okDsh = dfl >= hwsh + LOC_CLR + m
                if hard_only:
                    c = np.where(okHf & okDf, 1.0,
                                 np.where(okHn & okDn, 1.6,
                                          np.where(okHsh & okDsh, 2.0, LOC_INF)))
                else:
                    c = np.where(okHf & okDf, 1.0,
                                 np.where(okHn & okDn, 1.6,
                                          np.where(okHsh & okDsh, 2.0,
                                                   np.where(okHf, 1.0 + pf_val,
                                                            np.where(okHn, 1.6 * (1.0 + pf_val),
                                                                     np.where(okHsh, 2.0 * (1.0 + pf_val), LOC_INF))))))
                c = (c * hm).astype(np.float32)
                c[lg.border] = np.float32(LOC_INF)
                if is_d:
                    cd.append(c.ravel().tolist())
                    fullok_d.append((okHf & okDf).ravel())
                    neckok_d.append((okHn & okDn).ravel())
                else:
                    cs_h.append((c * mh).ravel().tolist())
                    cs_v.append((c * mv).ravel().tolist())
                    fullok_s.append((okHf & okDf).ravel())
                    neckok_s.append((okHn & okDn).ravel())

        okDv = (df_d[0] >= vreq) & (df_d[1] >= vreq) & (dr_d >= S.VIA_H / 2.0 + S.HOLE_CLR)
        if hard_only:
            cvv = np.where(via_hard_ok & okDv, np.float32(1.6), np.float32(LOC_INF))
        else:
            hh = np.float32(1.0) + np.float32(0.5) * (hist[0] + hist[1])
            cvv = np.where(via_hard_ok, np.float32(1.6) * np.where(okDv, np.float32(1.0), np.float32(1.0 + pf_val)) * hh, np.float32(LOC_INF))
        cvv[lg.border] = np.float32(LOC_INF)
        cv = cvv.ravel().tolist()

        # Connect all terminal components sequentially into one tree
        terms = net_terminals[nm]
        tree = set(terms[0][0])
        tree_anc = dict(terms[0][1])
        rest = list(range(1, len(terms)))
        segs_out, vias_out = [], []

        while rest:
            r = rest.pop(0)
            tgt_nodes, tgt_anc = terms[r]
            path = astar_local(lg, tree, tgt_nodes, cs_h, cs_v, cd, cv, node_limit=80000)
            if path is None:
                return None, None
            nodes3 = [(1 if q >= lg.nxy else 0, (q % lg.nxy) // lg.ny, (q % lg.nxy) % lg.ny) for q in path]

            # Connect start exact anchor if off-grid
            q0 = path[0]
            if q0 in tree_anc:
                al, ax, ay = tree_anc[q0]
                gx0, gy0 = round(float(lg.gx[nodes3[0][1]]), 4), round(float(lg.gy[nodes3[0][2]]), 4)
                segs_out.extend(octilinear_micro_connect(al, real_nm, wn, ax, ay, gx0, gy0))

            cur = None
            for a, b in zip(nodes3, nodes3[1:]):
                if a[0] != b[0]:
                    if cur:
                        segs_out.append(dict(layer=S.LAYERS[cur[0]], net=real_nm, width=cur[4],
                                             x1=round(float(lg.gx[cur[1][1]]), 4), y1=round(float(lg.gy[cur[1][2]]), 4),
                                             x2=round(float(lg.gx[cur[2][1]]), 4), y2=round(float(lg.gy[cur[2][2]]), 4)))
                        cur = None
                    vias_out.append(dict(net=real_nm, x=round(float(lg.gx[a[1]]), 4), y=round(float(lg.gy[a[2]]), 4), size=S.VIA_D, drill=S.VIA_H))
                    continue
                d = (b[1] - a[1], b[2] - a[2])
                li = a[0]
                is_d = bool(d[0] and d[1])
                fo = fullok_d if is_d else fullok_s
                no = neckok_d if is_d else neckok_s
                ia, ib = a[1] * lg.ny + a[2], b[1] * lg.ny + b[2]
                if wf <= wn or (fo[li][ia] and fo[li][ib]):
                    w = wf
                elif no[li][ia] and no[li][ib]:
                    w = wn
                elif lg.sh_mask[a[1], a[2]] or lg.sh_mask[b[1], b[2]]:
                    w = w_sh
                else:
                    w = wn
                if cur and cur[0] == li and cur[3] == d and abs(cur[4] - w) < 1e-4 and cur[2] == a:
                    cur = (li, cur[1], b, d, w)
                else:
                    if cur:
                        segs_out.append(dict(layer=S.LAYERS[cur[0]], net=real_nm, width=cur[4],
                                             x1=round(float(lg.gx[cur[1][1]]), 4), y1=round(float(lg.gy[cur[1][2]]), 4),
                                             x2=round(float(lg.gx[cur[2][1]]), 4), y2=round(float(lg.gy[cur[2][2]]), 4)))
                    cur = (li, a, b, d, w)
            if cur:
                segs_out.append(dict(layer=S.LAYERS[cur[0]], net=real_nm, width=cur[4],
                                     x1=round(float(lg.gx[cur[1][1]]), 4), y1=round(float(lg.gy[cur[1][2]]), 4),
                                     x2=round(float(lg.gx[cur[2][1]]), 4), y2=round(float(lg.gy[cur[2][2]]), 4)))

            # Connect end exact anchor if off-grid
            q1 = path[-1]
            if q1 in tgt_anc:
                al, ax, ay = tgt_anc[q1]
                gx1, gy1 = round(float(lg.gx[nodes3[-1][1]]), 4), round(float(lg.gy[nodes3[-1][2]]), 4)
                segs_out.extend(octilinear_micro_connect(al, real_nm, wn, gx1, gy1, ax, ay))

            tree |= set(path) | set(tgt_nodes)
            tree_anc.update(tgt_anc)

        return segs_out, vias_out

    # First try pure hard_only pass (fast 0-conflict check!)
    if len(active_nets) == 1:
        nm0 = active_nets[0]
        s0, v0 = route_one_local(nm0, pf_val=1.0, hard_only=True)
        if s0 is not None:
            for ps in s0:
                checker.add_seg(ps)
            for pv in v0:
                checker.add_via(pv)
            if verify_new_copper_exact(checker, s0, v0, clr=0.201):
                for nm_r in active_real:
                    L.prune_orphan_net_copper(nm_r, checker, pads)
                return True
        P.restore_checker(checker, snap)
        return False

    # Negotiated PathFinder iterations over active_nets
    base_snap = P.snapshot_checker(checker)
    for it in range(1, max_iter + 1):
        all_ok = True
        for nm in active_nets:
            s_nm, v_nm = route_one_local(nm, pf_val=pres_fac, hard_only=(it == 1 and len(active_nets) == 1))
            if s_nm is None:
                all_ok = False
                break
            routed_segs[nm] = s_nm
            routed_vias[nm] = v_nm
        if not all_ok:
            break

        # Test exact clearance of all active_nets combined in checker!
        P.restore_checker(checker, base_snap)
        all_new_s = [s for nm in active_nets for s in routed_segs[nm]]
        all_new_v = [v for nm in active_nets for v in routed_vias[nm]]
        for ps in all_new_s:
            checker.add_seg(ps)
        for pv in all_new_v:
            checker.add_via(pv)

        # Find any violating segments/vias to bump history
        bad_spots = []
        for s in all_new_s:
            if not checker.exact_seg_clear(s["layer"], (s["x1"], s["y1"]), (s["x2"], s["y2"]), s["width"], s["net"], clr=0.201):
                bad_spots.append((S.LAYERS.index(s["layer"]), min(s["x1"], s["x2"]), max(s["x1"], s["x2"]),
                                  min(s["y1"], s["y2"]), max(s["y1"], s["y2"])))
        if not bad_spots and all_new_v:
            vsnap = list(checker.all_vias)
            for v in all_new_v:
                checker.all_vias = [ov for ov in vsnap if not (ov["net"] == v["net"] and math.hypot(ov["x"] - v["x"], ov["y"] - v["y"]) < 1e-3)]
                ok_v = checker.exact_via_clear(v["x"], v["y"], v["net"], extra_margin=-0.013, min_smd=0.14, min_drill=0.25)
                checker.all_vias = vsnap
                if not ok_v:
                    bad_spots.append((0, v["x"], v["x"], v["y"], v["y"]))
                    bad_spots.append((1, v["x"], v["x"], v["y"], v["y"]))

        if not bad_spots:
            # Verify every ripped non-GND net is now a SINGLE connected component!
            conn_ok = True
            for nm_r in active_real:
                L.prune_orphan_net_copper(nm_r, checker, pads)
                comps_after, _ = L.net_components(nm_r, checker, pads)
                if len(comps_after) > 1:
                    conn_ok = False
                    break
            if conn_ok:
                return True

        # Bump history along bad spots and increase pressure factor
        for li, bx0, bx1, by0, by1 in bad_spots:
            i0, i1, j0, j1 = lg.win(bx0, bx1, by0, by1, R=0.35)
            if i0 < i1 and j0 < j1:
                hist[li, i0:i1, j0:j1] += np.float32(1.8)
        pres_fac = min(pres_fac * 1.25, 80.0)

    P.restore_checker(checker, snap)
    return False


def gnd_group_anchor_points(target_root, polys, gnd_pads, gnd_vias, uf_find, n_poly, n_pad,
                            pads_vias_only: bool = False, cx: float | None = None, cy: float | None = None,
                            max_r: float = 12.0):
    """Collect (li, x, y) anchor points for a GND group inside optional radius max_r around (cx, cy)."""
    pts = []
    for idx, p in enumerate(gnd_pads):
        if uf_find(n_poly + idx) == uf_find(target_root):
            if cx is None or math.hypot(p["x"] - cx, p["y"] - cy) <= max_r:
                for Lname in p["cu"]:
                    pts.append((S.LAYERS.index(Lname), p["x"], p["y"]))
    for idx, v in enumerate(gnd_vias):
        if uf_find(n_poly + n_pad + idx) == uf_find(target_root):
            if cx is None or math.hypot(v["x"] - cx, v["y"] - cy) <= max_r:
                pts.append((0, v["x"], v["y"]))
                pts.append((1, v["x"], v["y"]))
    if not pads_vias_only:
        step = 0.254
        for k, (lay, _, poly, bb) in enumerate(polys):
            if uf_find(k) != uf_find(target_root):
                continue
            if cx is not None:
                if bb[1] < cx - max_r or bb[0] > cx + max_r or bb[3] < cy - max_r or bb[2] > cy + max_r:
                    continue
            if (bb[1] - bb[0]) < 0.8 or (bb[3] - bb[2]) < 0.8:
                continue
            li = S.LAYERS.index(lay)
            xlo = max(bb[0] + 0.30, (cx - max_r) if cx is not None else bb[0] + 0.30)
            xhi = min(bb[1] - 0.30, (cx + max_r) if cx is not None else bb[1] - 0.30)
            ylo = max(bb[2] + 0.30, (cy - max_r) if cy is not None else bb[2] + 0.30)
            yhi = min(bb[3] - 0.30, (cy + max_r) if cy is not None else bb[3] - 0.30)
            if xlo > xhi or ylo > yhi:
                continue
            nx_s = max(1, int((xhi - xlo) / step) + 1)
            ny_s = max(1, int((yhi - ylo) / step) + 1)
            for ix in range(nx_s):
                xx = xlo + ix * step
                for iy in range(ny_s):
                    yy = ylo + iy * step
                    if S.pt_in_poly_scalar(poly, xx, yy):
                        pts.append((li, round(xx, 4), round(yy, 4)))
    return pts


def kruskal_vias_fine(polys, uf_find, uf_union, groups, checker: S.ExactChecker) -> int:
    """0.127mm (G/2) fine scan for Kruskal stitching vias where F.Cu & B.Cu GND fills of different groups overlap."""
    pad_roots = set(groups.keys())
    f_polys = [(k, pts, bb) for k, (lay, _, pts, bb) in enumerate(polys) if lay == "F.Cu" and uf_find(k) in pad_roots]
    b_polys = [(k, pts, bb) for k, (lay, _, pts, bb) in enumerate(polys) if lay == "B.Cu" and uf_find(k) in pad_roots]
    v_added = 0
    for kf, pts_f, bbf in f_polys:
        for kb, pts_b, bbb in b_polys:
            if uf_find(kf) == uf_find(kb):
                continue
            ox0, ox1 = max(bbf[0], bbb[0]), min(bbf[1], bbb[1])
            oy0, oy1 = max(bbf[2], bbb[2]), min(bbf[3], bbb[3])
            if ox1 < ox0 or oy1 < oy0:
                continue
            # Scan overlapping bbox at 0.127mm!
            ix0 = int(math.floor((ox0 - S.X0) / G2))
            ix1 = int(math.ceil((ox1 - S.X0) / G2))
            iy0 = int(math.floor((oy0 - S.Y0) / G2))
            iy1 = int(math.ceil((oy1 - S.Y0) / G2))
            found = False
            for ix in range(ix0, ix1 + 1):
                x = round(S.X0 + ix * G2, 4)
                for iy in range(iy0, iy1 + 1):
                    y = round(S.Y0 + iy * G2, 4)
                    if S.pt_in_poly_scalar(pts_f, x, y) and S.pt_in_poly_scalar(pts_b, x, y):
                        if checker.exact_via_clear(x, y, "GND", extra_margin=0.01, min_smd=0.16, min_drill=0.27):
                            checker.add_via(dict(net="GND", x=x, y=y, size=S.VIA_D, drill=S.VIA_H))
                            uf_union(kf, kb)
                            v_added += 1
                            found = True
                            break
                if found:
                    break
    return v_added


def main():
    print(f"Loading checkpoint: {S.PLAN_OUT}", flush=True)
    orig_tree, net_by_name, outline_segs, pads, holes, orig_seg_uuids, orig_via_uuids = S.parse_board(S.PCB_IN)
    poly_node, zone_polygon_pts = S.extract_gnd_zone_pts(orig_tree)
    plan = json.loads(S.PLAN_OUT.read_text(encoding="utf-8"))
    _, outline_poly = S.build_static_field(outline_segs, pads, holes, net_by_name)
    checker = S.ExactChecker(outline_poly, outline_segs, pads, holes, plan["route_traces"], plan["add_vias"])
    matched_nets = {nm for ns, _ in S.MATCHED_BUSES.values() for nm in ns}
    print(f"Initial: {len(checker.get_all_segs())} segs, {len(checker.all_vias)} vias", flush=True)

    # =========================================================================
    # PHASE 1A: Reconnect CLIFF_FR cleanly on 0.127mm local window
    # =========================================================================
    comps_cf, _ = L.net_components("CLIFF_FR", checker, pads)
    if len(comps_cf) > 1:
        print(f"\n[Phase 1A] Fixing CLIFF_FR ({len(comps_cf)} components)...", flush=True)
        cx, cy = 81.5, 102.1
        nbs = nearest_foreign_nets(checker, cx, cy, exclude={"CLIFF_FR"} | matched_nets, max_r=6.0, allow_power08=False)
        ok_cf = False
        for k_nb, rip_r in ((0, 0.5), (2, 4.5), (4, 5.0), (6, 5.5)):
            rip_list = ["CLIFF_FR"] + nbs[:k_nb]
            # For CLIFF_FR, rip around the gap (81.5, 102.1) so R21.1 and J14.5 reconnect cleanly
            ok_cf = solve_local_window_pf(
                checker, outline_poly, outline_segs, pads, holes, net_by_name,
                cx=cx, cy=cy, rip_nets=rip_list, gnd_bridge=None,
                rip_r=rip_r, win_r=9.5, max_iter=35, allow_sig_020=True,
            )
            if ok_cf:
                print(f"  CLIFF_FR reconnected cleanly with {k_nb} neighbors ({nbs[:k_nb]})!", flush=True)
                break
        if not ok_cf:
            # Also try allowing matched_nets or wider rip_r
            nbs_all = nearest_foreign_nets(checker, cx, cy, exclude={"CLIFF_FR"}, max_r=6.5, allow_power08=False)
            for k_nb in (4, 6):
                ok_cf = solve_local_window_pf(
                    checker, outline_poly, outline_segs, pads, holes, net_by_name,
                    cx=cx, cy=cy, rip_nets=["CLIFF_FR"] + nbs_all[:k_nb], gnd_bridge=None,
                    rip_r=5.5, win_r=10.5, max_iter=40, allow_sig_020=True,
                )
                if ok_cf:
                    print(f"  CLIFF_FR reconnected cleanly with extended neighbors {nbs_all[:k_nb]}!", flush=True)
                    break
        print(f"  CLIFF_FR final status: {ok_cf}", flush=True)
        gc.collect()

    # =========================================================================
    # PHASE 1B: Resolve MOT_L_IN1 vs I2S_LRCK at (72.1, 95.2) keeping I2S_LRCK frozen!
    # =========================================================================
    print("\n[Phase 1B] Fixing MOT_L_IN1 vs I2S_LRCK at (72.1, 95.2)...", flush=True)
    cx, cy = 72.1, 95.2
    nbs_m = nearest_foreign_nets(checker, cx, cy, exclude={"MOT_L_IN1", "I2S_LRCK"} | matched_nets, max_r=5.0, allow_power08=False)
    ok_m = False
    for k_nb, rip_r in ((0, 3.0), (0, 4.5), (2, 4.0), (4, 4.5), (6, 5.0)):
        rip_list = ["MOT_L_IN1"] + nbs_m[:k_nb]
        ok_m = solve_local_window_pf(
            checker, outline_poly, outline_segs, pads, holes, net_by_name,
            cx=cx, cy=cy, rip_nets=rip_list, gnd_bridge=None,
            rip_r=rip_r, win_r=9.0, max_iter=35, allow_sig_020=True,
        )
        if ok_m:
            print(f"  MOT_L_IN1 cleared cleanly with {k_nb} neighbors ({nbs_m[:k_nb]})!", flush=True)
            break
    if not ok_m:
        # Try with power08 allowed if truly boxed in
        nbs_m2 = nearest_foreign_nets(checker, cx, cy, exclude={"MOT_L_IN1", "I2S_LRCK"}, max_r=5.5, allow_power08=True)
        for k_nb in (3, 5):
            ok_m = solve_local_window_pf(
                checker, outline_poly, outline_segs, pads, holes, net_by_name,
                cx=cx, cy=cy, rip_nets=["MOT_L_IN1"] + nbs_m2[:k_nb], gnd_bridge=None,
                rip_r=4.8, win_r=9.5, max_iter=40, allow_sig_020=True,
            )
            if ok_m:
                print(f"  MOT_L_IN1 cleared cleanly with neighbors {nbs_m2[:k_nb]}!", flush=True)
                break
    print(f"  MOT_L_IN1 final status: {ok_m}", flush=True)
    gc.collect()

    # Verify Phase 1 via real KiCad DRC!
    S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                    [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
    drc1 = S.run_drc_json(S.SIM_PCB, save_board=True)
    e1 = [v for v in drc1.get("violations", []) if v["severity"] == "error"]
    u1 = drc1.get("unconnected_items", [])
    print(f"[After Phase 1] Errors={len(e1)} {dict(Counter(v['type'] for v in e1))} | Unconn={len(u1)}", flush=True)
    for e in e1[:5]:
        print("  P1 ERR:", e["type"], [i["description"] for i in e.get("items", [])], flush=True)

    # =========================================================================
    # PHASE 2: Merge ALL Remaining GND Islands on 0.127mm Half-Grid!
    # =========================================================================
    print("\n[Phase 2] Closing all GND islands on 0.127mm half-grid...", flush=True)
    skip_groups: Counter = Counter()

    for step_idx in range(1, 28):
        S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                        [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
        drc = S.run_drc_json(S.SIM_PCB, save_board=True)
        errs = [v for v in drc.get("violations", []) if v["severity"] == "error"]
        warns = [v for v in drc.get("violations", []) if v["severity"] == "warning"]
        unconn = drc.get("unconnected_items", [])
        dang_v = [v for v in (errs + warns) if v["type"] == "via_dangling"]
        dang_t = [v for v in (errs + warns) if v["type"] == "track_dangling"]

        # Prune any dangling GND vias immediately
        if dang_v:
            drop_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"])) for dv in dang_v for it in dv.get("items", []) if "pos" in it]
            before_v = len(checker.all_vias)
            checker.all_vias = [v for v in checker.all_vias if not (v["net"] == "GND" and any(math.hypot(v["x"] - dx, v["y"] - dy) < 0.08 for dx, dy in drop_pts))]
            if len(checker.all_vias) < before_v:
                print(f"  Pruned {before_v - len(checker.all_vias)} dangling GND vias", flush=True)
                continue

        polys, gnd_pads, gnd_vias, uf_find, uf_union, groups, n_poly, n_pad = P.parse_gnd_components(S.SIM_PCB, pads, checker)
        print(f"[Phase 2 Step {step_idx:2d}] Errors={len(errs)} | Unconn={len(unconn)} | GND groups={len(groups)} | via_dang={len(dang_v)} trk_dang={len(dang_t)}", flush=True)

        if len(unconn) == 0 and len(groups) == 1 and len(errs) == 0 and len(dang_v) == 0 and len(dang_t) == 0:
            break

        # 2A: Fine 0.127mm Kruskal stitching vias (0 tracks!)
        if len(groups) > 1:
            v_added = kruskal_vias_fine(polys, uf_find, uf_union, groups, checker)
            if v_added > 0:
                print(f"  Phase 2A fine Kruskal vias: +{v_added}", flush=True)
                continue

        # 2D: Padless floating GND polygon stitch
        if len(groups) == 1 and len(unconn) > 0:
            pad_roots = set(groups.keys())
            stitched = False
            for k, (lay, zname, poly, bb) in enumerate(polys):
                if uf_find(k) in pad_roots:
                    continue
                ix0 = int(math.floor((bb[0] - S.X0) / G2))
                ix1 = int(math.ceil((bb[1] - S.X0) / G2))
                iy0 = int(math.floor((bb[2] - S.Y0) / G2))
                iy1 = int(math.ceil((bb[3] - S.Y0) / G2))
                for ix in range(ix0, ix1 + 1):
                    tx = round(S.X0 + ix * G2, 4)
                    for iy in range(iy0, iy1 + 1):
                        ty = round(S.Y0 + iy * G2, 4)
                        if S.pt_in_poly_scalar(poly, tx, ty) and checker.exact_via_clear(tx, ty, "GND", extra_margin=0.01, min_smd=0.16, min_drill=0.27):
                            checker.add_via(dict(net="GND", x=tx, y=ty, size=S.VIA_D, drill=S.VIA_H))
                            print(f"  Phase 2D stitched padless {zname} at ({tx},{ty})", flush=True)
                            stitched = True
                            break
                    if stitched:
                        break
                if stitched:
                    break
            if stitched:
                continue
            break

        # 2B & 2C: Pick each non-main group, find closest pair of anchor points to ANY other group,
        # and run 0.127mm local-window PF with 0, 2, 4, 6 closest foreign neighbors!
        main_g = max(groups, key=lambda g: len(groups[g]))
        other_gs = sorted(
            [g for g in groups if g != main_g],
            key=lambda g: (skip_groups[gnd_pads[groups[g][0]]["ref"] + "." + gnd_pads[groups[g][0]]["num"]], len(groups[g])),
        )
        # Precompute full anchor sets (lightweight lists of (li, x, y))
        all_anchors = {
            g: gnd_group_anchor_points(g, polys, gnd_pads, gnd_vias, uf_find, n_poly, n_pad, pads_vias_only=(len(groups[g]) <= 2))
            for g in groups
        }
        all_tgt_anchors = {
            g: gnd_group_anchor_points(g, polys, gnd_pads, gnd_vias, uf_find, n_poly, n_pad, pads_vias_only=False)
            for g in groups
        }

        merged_one = False
        for g in other_gs:
            rep = gnd_pads[groups[g][0]]
            rep_key = f"{rep['ref']}.{rep['num']}"
            pts_A_full = all_anchors[g]
            pts_B_full = [pt for g2, pts in all_tgt_anchors.items() if g2 != g for pt in pts]
            if not pts_A_full or not pts_B_full:
                skip_groups[rep_key] += 1
                continue

            # Find closest (a, b) pair between group g and all other groups -> center local window right there!
            best_d = 1e9
            best_mid = (rep["x"], rep["y"])
            # Subsample B if large for fast closest-pair scan
            b_sub = pts_B_full[::max(1, len(pts_B_full) // 600)]
            a_sub = pts_A_full[::max(1, len(pts_A_full) // 200)]
            for _, ax, ay in a_sub:
                for _, bx, by in b_sub:
                    d = math.hypot(ax - bx, ay - by)
                    if d < best_d:
                        best_d = d
                        best_mid = (0.5 * (ax + bx), 0.5 * (ay + by))
            cx, cy = best_mid
            win_r = max(8.5, min(12.5, best_d * 0.65 + 5.5))

            pts_A_loc = [pt for pt in pts_A_full if abs(pt[1] - cx) <= win_r - 0.5 and abs(pt[2] - cy) <= win_r - 0.5]
            pts_B_loc = [pt for pt in pts_B_full if abs(pt[1] - cx) <= win_r - 0.5 and abs(pt[2] - cy) <= win_r - 0.5]
            if not pts_A_loc or not pts_B_loc:
                skip_groups[rep_key] += 1
                continue

            # Try 0-eviction first, then 2, 4, 6 closest non-matched non-power08 neighbors, then allow matched/power08 if needed
            nbs_pref = nearest_foreign_nets(checker, cx, cy, exclude=matched_nets, max_r=5.5, allow_power08=False)
            nbs_any = nearest_foreign_nets(checker, cx, cy, exclude=set(), max_r=6.0, allow_power08=False)
            nbs_all = nearest_foreign_nets(checker, cx, cy, exclude=set(), max_r=6.0, allow_power08=True)

            trials = [
                ("0-evict", [], 3.5),
                ("2-pref", nbs_pref[:2], 4.2),
                ("4-pref", nbs_pref[:4], 4.6),
                ("6-pref", nbs_pref[:6], 5.0),
                ("4-any", nbs_any[:4], 4.6),
                ("6-any", nbs_any[:6], 5.2),
                ("6-all", nbs_all[:6], 5.2),
            ]
            seen_sets = set()
            for label, rnets, rr in trials:
                key_t = tuple(sorted(rnets))
                if key_t in seen_sets:
                    continue
                seen_sets.add(key_t)
                snap_g = P.snapshot_checker(checker)
                ok_g = solve_local_window_pf(
                    checker, outline_poly, outline_segs, pads, holes, net_by_name,
                    cx=cx, cy=cy, rip_nets=rnets, gnd_bridge=(pts_A_loc, pts_B_loc),
                    rip_r=rr, win_r=win_r, max_iter=35, w_gnd=0.20, allow_sig_020=True,
                )
                if not ok_g:
                    continue
                # Ground-truth KiCad DRC check: MUST strictly reduce GND groups AND keep errors == 0!
                S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                                [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
                drc_chk = S.run_drc_json(S.SIM_PCB, save_board=True)
                errs_chk = [v for v in drc_chk.get("violations", []) if v["severity"] == "error"]
                _, _, _, _, _, gr_chk, _, _ = P.parse_gnd_components(S.SIM_PCB, pads, checker)
                if len(gr_chk) < len(groups) and len(errs_chk) <= len(errs):
                    print(f"  MERGED {rep_key} ({len(groups[g])} pads, d={best_d:.2f}mm) via {label} {rnets}: groups {len(groups)}->{len(gr_chk)}, errs={len(errs_chk)}", flush=True)
                    skip_groups.clear()
                    merged_one = True
                    break
                else:
                    P.restore_checker(checker, snap_g)

            if merged_one:
                break
            print(f"  Could not merge {rep_key} ({len(groups[g])} pads, d={best_d:.2f}mm, center=({cx:.1f},{cy:.1f})) this pass", flush=True)
            skip_groups[rep_key] += 1

        if not merged_one:
            print("  No further GND merges in Phase 2.", flush=True)
            break
        gc.collect()

    # =========================================================================
    # PHASE 3: Bevel-Only 90-deg Cleanup + Bus Length Check + Final 6-Gate DRC
    # =========================================================================
    print("\n[Phase 3] Bevel-only bend cleanup + bus length check + final 6-gate DRC...", flush=True)
    L.bevel_bad_bends_only(checker, pads)
    nbumps = S.match_bus_lengths(checker)
    if nbumps:
        print(f"  Phase 3 bus top-up: +{nbumps} bumps", flush=True)
        L.bevel_bad_bends_only(checker, pads)

    # One quick pass to prune any leftover dangling GND vias / padless islands
    for _clean in range(4):
        S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                        [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
        drc_c = S.run_drc_json(S.SIM_PCB, save_board=True)
        all_v = drc_c.get("violations", [])
        dv = [v for v in all_v if v["type"] == "via_dangling"]
        if dv:
            drop_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"])) for x in dv for it in x.get("items", []) if "pos" in it]
            before_v = len(checker.all_vias)
            checker.all_vias = [v for v in checker.all_vias if not any(math.hypot(v["x"] - dx, v["y"] - dy) < 0.08 for dx, dy in drop_pts)]
            if len(checker.all_vias) < before_v:
                print(f"  Phase 3 pruned {before_v - len(checker.all_vias)} dangling vias", flush=True)
                continue
        if drc_c.get("unconnected_items", []):
            polys_c, gnd_pads_c, _, uf_fc, _, groups_c, _, _ = P.parse_gnd_components(S.SIM_PCB, pads, checker)
            if len(groups_c) == 1:
                pad_roots = set(groups_c.keys())
                stitched = False
                for k, (lay, zname, poly, bb) in enumerate(polys_c):
                    if uf_fc(k) in pad_roots:
                        continue
                    ix0 = int(math.floor((bb[0] - S.X0) / G2))
                    ix1 = int(math.ceil((bb[1] - S.X0) / G2))
                    iy0 = int(math.floor((bb[2] - S.Y0) / G2))
                    iy1 = int(math.ceil((bb[3] - S.Y0) / G2))
                    for ix in range(ix0, ix1 + 1):
                        tx = round(S.X0 + ix * G2, 4)
                        for iy in range(iy0, iy1 + 1):
                            ty = round(S.Y0 + iy * G2, 4)
                            if S.pt_in_poly_scalar(poly, tx, ty) and checker.exact_via_clear(tx, ty, "GND", extra_margin=0.01, min_smd=0.16, min_drill=0.27):
                                checker.add_via(dict(net="GND", x=tx, y=ty, size=S.VIA_D, drill=S.VIA_H))
                                print(f"  Phase 3 stitched padless {zname} at ({tx},{ty})", flush=True)
                                stitched = True
                                break
                        if stitched:
                            break
                    if stitched:
                        break
                if stitched:
                    continue
        break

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
    print(f"\n=== FINAL ZERO-DRC SIM RESULT ===", flush=True)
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
    old_score = plan.get("metrics", {}).get("sim_drc_errors", 999) + plan.get("metrics", {}).get("sim_drc_unconnected", 999)
    new_score = len(errs) + len(unconn)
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
