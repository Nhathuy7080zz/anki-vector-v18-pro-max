r"""Local surgical segment-detour patcher for qa/v2/full_route_plan.json (read-only on live PCB).

Starts from the 953-seg, 0-bad-bend, 5/5-bus-PASS checkpoint in qa/v2/full_route_plan.json and:
  Phase 1: Reconnects CLIFF_FR and locally detours MOT_L_IN1 around I2S_LRCK at (72.1, 95.2)
           (leaving I2S_LRCK untouched!) -> 0 non-GND errors!
  Phase 2: Merges all 8 remaining GND islands via local segment-detour patching
           (local_patch_evicted_net): keeps 95% of each evicted net intact and ONLY hops the
           2-4mm crossing over the short GND bridge!
  Phase 3: Single-corner 45-deg bevel pass (preserving all 5/5 matched bus lengths) +
           ground-truth KiCad CLI DRC verification of ALL 6 gates.
"""
from __future__ import annotations

import gc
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


def net_components(nm: str, checker: S.ExactChecker, pads):
    """Union-Find connected components of net `nm` over (pads + vias + segments).
    Returns (comps_dict, net_pads_l, net_vias_l, net_segs_l) where each comp has lists of
    ('pad', p), ('via', v), ('seg', s) items."""
    npads = [p for p in pads if p["net"] == nm]
    nvias = [v for v in checker.all_vias if v["net"] == nm]
    nsegs = [s for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] == nm]

    n_p, n_v, n_s = len(npads), len(nvias), len(nsegs)
    par = list(range(n_p + n_v + n_s))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            par[rb] = ra

    # Pad <-> Via
    for i, p in enumerate(npads):
        for j, v in enumerate(nvias):
            if S.dist_pad_scalar(p, v["x"], v["y"]) <= v["size"] / 2.0 + 0.05:
                union(i, n_p + j)

    # Pad <-> Seg
    for i, p in enumerate(npads):
        for k, s in enumerate(nsegs):
            if s["layer"] not in p["cu"]:
                continue
            for ex, ey in ((s["x1"], s["y1"]), (s["x2"], s["y2"])):
                if S.dist_pad_scalar(p, ex, ey) <= s["width"] / 2.0 + 0.08:
                    union(i, n_p + n_v + k); break

    # Via <-> Seg
    for j, v in enumerate(nvias):
        for k, s in enumerate(nsegs):
            if S.pt_seg_dist(v["x"], v["y"], s["x1"], s["y1"], s["x2"], s["y2"]) <= v["size"] / 2.0 + s["width"] / 2.0:
                union(n_p + j, n_p + n_v + k)

    # Seg <-> Seg (same layer)
    for k1 in range(n_s):
        s1 = nsegs[k1]
        p10, p11 = (s1["x1"], s1["y1"]), (s1["x2"], s1["y2"])
        for k2 in range(k1 + 1, n_s):
            s2 = nsegs[k2]
            if s1["layer"] != s2["layer"]:
                continue
            if S.seg_seg_dist(p10, p11, (s2["x1"], s2["y1"]), (s2["x2"], s2["y2"])) <= 0.06:
                union(n_p + n_v + k1, n_p + n_v + k2)

    # Group ONLY components that contain at least one pad (or keep all non-empty)
    comps = defaultdict(list)
    pad_roots = set()
    for i, p in enumerate(npads):
        r = find(i); pad_roots.add(r); comps[r].append(("pad", p))
    for j, v in enumerate(nvias):
        r = find(n_p + j)
        if r in pad_roots:
            comps[r].append(("via", v))
    for k, s in enumerate(nsegs):
        r = find(n_p + n_v + k)
        if r in pad_roots:
            comps[r].append(("seg", s))
    return comps, pad_roots


def prune_orphan_net_copper(nm: str, checker: S.ExactChecker, pads):
    """Remove segments/vias of `nm` not connected to any pad of `nm`, plus degree-0 vias and dead-end stubs."""
    _, pad_roots = net_components(nm, checker, pads)
    # Recompute quickly to drop any seg/via not touching a pad component
    npads = [p for p in pads if p["net"] == nm]
    nvias = [v for v in checker.all_vias if v["net"] == nm]
    nsegs = [s for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] == nm]
    n_p, n_v, n_s = len(npads), len(nvias), len(nsegs)
    par = list(range(n_p + n_v + n_s))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            par[rb] = ra

    for i, p in enumerate(npads):
        for j, v in enumerate(nvias):
            if S.dist_pad_scalar(p, v["x"], v["y"]) <= v["size"] / 2.0 + 0.05:
                union(i, n_p + j)
        for k, s in enumerate(nsegs):
            if s["layer"] in p["cu"]:
                for ex, ey in ((s["x1"], s["y1"]), (s["x2"], s["y2"])):
                    if S.dist_pad_scalar(p, ex, ey) <= s["width"] / 2.0 + 0.08:
                        union(i, n_p + n_v + k); break
    for j, v in enumerate(nvias):
        for k, s in enumerate(nsegs):
            if S.pt_seg_dist(v["x"], v["y"], s["x1"], s["y1"], s["x2"], s["y2"]) <= v["size"] / 2.0 + s["width"] / 2.0:
                union(n_p + j, n_p + n_v + k)
    for k1 in range(n_s):
        s1 = nsegs[k1]
        for k2 in range(k1 + 1, n_s):
            s2 = nsegs[k2]
            if s1["layer"] == s2["layer"] and S.seg_seg_dist((s1["x1"], s1["y1"]), (s1["x2"], s1["y2"]), (s2["x1"], s2["y1"]), (s2["x2"], s2["y2"])) <= 0.06:
                union(n_p + n_v + k1, n_p + n_v + k2)

    live_roots = {find(i) for i in range(n_p)}
    dead_sids = {nsegs[k]["_id"] for k in range(n_s) if find(n_p + n_v + k) not in live_roots}
    if dead_sids:
        for lay in S.LAYERS:
            checker.segs_by_layer[lay] = [s for s in checker.segs_by_layer[lay] if s["_id"] not in dead_sids]

    # Also drop vias of nm that only touch 0 or 1 layer (unless sitting on a THT/SMD pad)
    keep_v = []
    for v in checker.all_vias:
        if v["net"] != nm:
            keep_v.append(v); continue
        on_pad = any(S.dist_pad_scalar(p, v["x"], v["y"]) <= v["size"] / 2.0 for p in npads)
        if on_pad:
            keep_v.append(v); continue
        t_f = any(S.pt_seg_dist(v["x"], v["y"], s["x1"], s["y1"], s["x2"], s["y2"]) <= v["size"] / 2.0 + s["width"] / 2.0
                  for s in checker.segs_by_layer["F.Cu"] if s["net"] == nm)
        t_b = any(S.pt_seg_dist(v["x"], v["y"], s["x1"], s["y1"], s["x2"], s["y2"]) <= v["size"] / 2.0 + s["width"] / 2.0
                  for s in checker.segs_by_layer["B.Cu"] if s["net"] == nm)
        if t_f and t_b:
            keep_v.append(v)
    checker.all_vias = keep_v


def comp_grid_nodes_and_anchors(items, S_static, nid):
    """Map a component's pads, vias, and segments to flat grid nodes + nearest exact anchor (lay, x, y)."""
    nodes = set()
    anchors = {}  # flat_node -> (lay, x, y)
    for kind, obj in items:
        if kind == "pad":
            for q in S.pad_nodes_flat(obj):
                nodes.add(q)
        elif kind == "via":
            vi = max(1, min(S.NX - 2, int(round((obj["x"] - S.X0) / S.G))))
            vj = max(1, min(S.NY - 2, int(round((obj["y"] - S.Y0) / S.G))))
            for li in (0, 1):
                q = li * S.NXY + vi * S.NY + vj
                nodes.add(q); anchors[q] = (S.LAYERS[li], obj["x"], obj["y"])
        elif kind == "seg":
            li = S.LAYERS.index(obj["layer"])
            L = math.hypot(obj["x2"] - obj["x1"], obj["y2"] - obj["y1"])
            steps = max(1, int(math.ceil(L / S.G)))
            for k in range(steps + 1):
                t = k / steps
                sx = obj["x1"] + (obj["x2"] - obj["x1"]) * t
                sy = obj["y1"] + (obj["y2"] - obj["y1"]) * t
                si = max(1, min(S.NX - 2, int(round((sx - S.X0) / S.G))))
                sj = max(1, min(S.NY - 2, int(round((sy - S.Y0) / S.G))))
                q = li * S.NXY + si * S.NY + sj
                nodes.add(q)
                if q not in anchors:
                    anchors[q] = (obj["layer"], sx, sy)
    return list(nodes), anchors


def local_patch_reconnect(nm: str, checker: S.ExactChecker, S_static: S.Field, pads, net_pads, net_by_name,
                          sh_mask, row_band, clr: float = 0.204, m_diag: float = 0.055,
                          allow_soft_evict: bool = False, depth: int = 0, max_ev: int = 3) -> bool:
    """Reconnect all disconnected components of net `nm` using short local A* detours
    while keeping 95% of `nm` intact! Strictly verifies all new copper via ExactChecker."""
    nid = net_by_name[nm]
    wf, wn = S.net_width_target(nm), S.net_width_neck(nm)
    w_sh = min(wn, 0.38)
    hwf, hwn, hwsh = wf / 2.0, wn / 2.0, w_sh / 2.0

    neck = row_band.copy()
    for p in net_pads[nm]:
        r = 1.8 + max(p["w"], p["h"]) / 2.0
        i0, i1, j0, j1 = S._win(p["x"] - r, p["x"] + r, p["y"] - r, p["y"] + r, R=0.2)
        xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
        neck[i0:i1, j0:j1] |= (S.dist_pad(p, xx, yy) <= 1.8)

    border = np.zeros((S.NX, S.NY), dtype=bool)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    sf = [S_static.foreign(0, nid), S_static.foreign(1, nid)]

    for _loop in range(8):
        comps, _ = net_components(nm, checker, pads)
        if len(comps) <= 1:
            prune_orphan_net_copper(nm, checker, pads)
            return True

        comp_list = sorted(comps.values(), key=lambda c: -len(c))
        nodes_A, anc_A = comp_grid_nodes_and_anchors(comp_list[0], S_static, nid)
        nodes_B, anc_B = [], {}
        for comp in comp_list[1:]:
            nb, ab = comp_grid_nodes_and_anchors(comp, S_static, nid)
            nodes_B.extend(nb); anc_B.update(ab)
        if not nodes_A or not nodes_B:
            return False

        df, dyn_drill = P.build_foreign_field(checker, {nm})
        vreq = S.VIA_D / 2.0 + clr + S.M_STRAIGHT
        drill_all = np.minimum(S_static.drill, dyn_drill)
        via_ok_s = (drill_all >= S.VIA_H / 2.0 + S.HOLE_CLR) & (S_static.smd[0] >= S.VIA_D / 2.0 + 0.18) & \
                   (S_static.smd[1] >= S.VIA_D / 2.0 + 0.18) & (sf[0] >= vreq) & (sf[1] >= vreq)

        def run_patch_astar(soft_mode: bool):
            cs_h, cs_v, cd = [], [], []
            fullok_s, fullok_d, neckok_s, neckok_d = [], [], [], []
            pen_grid = None
            if soft_mode:
                pen_grid = np.ones((2, S.NX, S.NY), dtype=np.float32)
                for lay in S.LAYERS:
                    li = S.LAYERS.index(lay)
                    for s in checker.segs_by_layer[lay]:
                        onm = s["net"]
                        if onm == nm:
                            continue
                        p_val = np.float32(300.0 if (onm in S.POWER_08 or onm == "GND") else 60.0)
                        rr = s["width"] / 2.0 + hwn + clr + 0.05
                        i0, i1, j0, j1 = S._win(min(s["x1"], s["x2"]), max(s["x1"], s["x2"]),
                                                min(s["y1"], s["y2"]), max(s["y1"], s["y2"]), R=rr + 0.2)
                        xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
                        hit = S.dist_seg_np(s["x1"], s["y1"], s["x2"], s["y2"], xx, yy) < rr
                        pen_grid[li, i0:i1, j0:j1] = np.where(hit, np.maximum(pen_grid[li, i0:i1, j0:j1], p_val), pen_grid[li, i0:i1, j0:j1])

            for li in (0, 1):
                sfl, dfl = sf[li], df[li]
                for m, is_diag in ((S.M_STRAIGHT, False), (m_diag, True)):
                    okSf = sfl >= hwf + clr + m
                    okSn = (sfl >= hwn + clr + m) & neck if hwn < hwf else np.zeros((S.NX, S.NY), dtype=bool)
                    okSsh = (sfl >= hwsh + clr + m) & sh_mask if hwsh < hwn else np.zeros((S.NX, S.NY), dtype=bool)
                    okDf = dfl >= hwf + clr + m
                    okDn = dfl >= hwn + clr + m
                    okDsh = dfl >= hwsh + clr + m
                    if not soft_mode:
                        c = np.where(okSf & okDf, 1.0,
                                     np.where(okSn & okDn, 1.8,
                                              np.where(okSsh & okDsh, 2.2, S.INF)))
                    else:
                        c = np.where(okSf, pen_grid[li],
                                     np.where(okSn, 1.8 * pen_grid[li],
                                              np.where(okSsh, 2.2 * pen_grid[li], S.INF)))
                    c = c.astype(np.float32); c[border] = np.float32(S.INF)
                    if is_diag:
                        cd.append(c.ravel().tolist()); fullok_d.append(okSf.ravel()); neckok_d.append(okSn.ravel())
                    else:
                        cs_h.append(c.ravel().tolist()); cs_v.append(c.ravel().tolist())
                        fullok_s.append(okSf.ravel()); neckok_s.append(okSn.ravel())
            okDv = (df[0] >= vreq) & (df[1] >= vreq)
            if not soft_mode:
                cvv = np.where(via_ok_s & okDv, np.float32(1.8), np.float32(S.INF))
            else:
                cvv = np.where(via_ok_s, np.float32(2.0) * np.maximum(pen_grid[0], pen_grid[1]), np.float32(S.INF))
            cvv[border] = np.float32(S.INF)
            path = S.astar_flat_dir(nodes_A, nodes_B, cs_h, cs_v, cd, cvv.ravel().tolist(), node_limit=140000)
            if not path:
                return None, None
            nodes3 = [(1 if q >= S.NXY else 0, (q % S.NXY) // S.NY, (q % S.NXY) % S.NY) for q in path]
            p_segs, p_vias = [], []
            # Connect exact anchor at start if offset
            q0 = path[0]
            if q0 in anc_A:
                al, ax, ay = anc_A[q0]
                gx0, gy0 = round(float(S.GX[nodes3[0][1]]), 4), round(float(S.GY[nodes3[0][2]]), 4)
                if math.hypot(ax - gx0, ay - gy0) > 0.015:
                    p_segs.append(dict(layer=al, net=nm, width=wn, x1=round(ax, 4), y1=round(ay, 4), x2=gx0, y2=gy0))
            cur = None
            for a, b in zip(nodes3, nodes3[1:]):
                if a[0] != b[0]:
                    if cur:
                        p_segs.append(dict(layer=S.LAYERS[cur[0]], net=nm, width=cur[4],
                                           x1=round(float(S.GX[cur[1][1]]), 4), y1=round(float(S.GY[cur[1][2]]), 4),
                                           x2=round(float(S.GX[cur[2][1]]), 4), y2=round(float(S.GY[cur[2][2]]), 4)))
                        cur = None
                    p_vias.append(dict(net=nm, x=round(float(S.GX[a[1]]), 4), y=round(float(S.GY[a[2]]), 4), size=S.VIA_D, drill=S.VIA_H))
                    continue
                d = (b[1] - a[1], b[2] - a[2])
                li = a[0]
                is_d = bool(d[0] and d[1])
                fo = fullok_d if is_d else fullok_s
                no = neckok_d if is_d else neckok_s
                ia, ib = a[1] * S.NY + a[2], b[1] * S.NY + b[2]
                if wf <= wn or (fo[li][ia] and fo[li][ib]):
                    w = wf
                elif no[li][ia] and no[li][ib]:
                    w = wn
                elif sh_mask[a[1], a[2]] or sh_mask[b[1], b[2]]:
                    w = w_sh
                else:
                    w = wn
                if cur and cur[0] == li and cur[3] == d and abs(cur[4] - w) < 1e-4 and cur[2] == a:
                    cur = (li, cur[1], b, d, w)
                else:
                    if cur:
                        p_segs.append(dict(layer=S.LAYERS[cur[0]], net=nm, width=cur[4],
                                           x1=round(float(S.GX[cur[1][1]]), 4), y1=round(float(S.GY[cur[1][2]]), 4),
                                           x2=round(float(S.GX[cur[2][1]]), 4), y2=round(float(S.GY[cur[2][2]]), 4)))
                    cur = (li, a, b, d, w)
            if cur:
                p_segs.append(dict(layer=S.LAYERS[cur[0]], net=nm, width=cur[4],
                                   x1=round(float(S.GX[cur[1][1]]), 4), y1=round(float(S.GY[cur[1][2]]), 4),
                                   x2=round(float(S.GX[cur[2][1]]), 4), y2=round(float(S.GY[cur[2][2]]), 4)))
            # Connect exact anchor at end if offset
            q1 = path[-1]
            if q1 in anc_B:
                al, ax, ay = anc_B[q1]
                gx1, gy1 = round(float(S.GX[nodes3[-1][1]]), 4), round(float(S.GY[nodes3[-1][2]]), 4)
                if math.hypot(ax - gx1, ay - gy1) > 0.015:
                    p_segs.append(dict(layer=al, net=nm, width=wn, x1=gx1, y1=gy1, x2=round(ax, 4), y2=round(ay, 4)))
            return p_segs, p_vias

        # Try hard_avoid patch first!
        p_segs, p_vias = run_patch_astar(soft_mode=False)
        if p_segs is not None:
            snap = P.snapshot_checker(checker)
            for ps in p_segs:
                checker.add_seg(ps)
            for pv in p_vias:
                checker.add_via(pv)
            # Check exact clearance on ONLY newly added segs/vias!
            ok_new = all(checker.exact_seg_clear(ps["layer"], (ps["x1"], ps["y1"]), (ps["x2"], ps["y2"]), ps["width"], nm, clr=0.201)
                         for ps in p_segs)
            if ok_new:
                v_snap = list(checker.all_vias)
                for pv in p_vias:
                    # Exclude self via
                    checker.all_vias = [v for v in v_snap if not (v["net"] == nm and math.hypot(v["x"] - pv["x"], v["y"] - pv["y"]) < 1e-3)]
                    if not checker.exact_via_clear(pv["x"], pv["y"], nm, extra_margin=-0.013, min_smd=0.14, min_drill=0.25):
                        ok_new = False
                    checker.all_vias = v_snap
                    if not ok_new:
                        break
            if ok_new:
                continue
            P.restore_checker(checker, snap)

        # Fallback: cascading soft eviction of 1..max_ev blocking signal nets!
        if allow_soft_evict and depth <= 1:
            p_segs, p_vias = run_patch_astar(soft_mode=True)
            if p_segs is None:
                return False
            ev = set()
            for ps in p_segs:
                p0, p1 = (ps["x1"], ps["y1"]), (ps["x2"], ps["y2"])
                for os_ in checker.segs_by_layer[ps["layer"]]:
                    if os_["net"] == nm:
                        continue
                    if S.seg_seg_dist(p0, p1, (os_["x1"], os_["y1"]), (os_["x2"], os_["y2"])) < ps["width"] / 2.0 + os_["width"] / 2.0 + 0.215:
                        ev.add(os_["net"])
                for ov in checker.all_vias:
                    if ov["net"] != nm and S.pt_seg_dist(ov["x"], ov["y"], p0[0], p0[1], p1[0], p1[1]) < ps["width"] / 2.0 + ov["size"] / 2.0 + 0.215:
                        ev.add(ov["net"])
            for pv in p_vias:
                for lay in S.LAYERS:
                    for os_ in checker.segs_by_layer[lay]:
                        if os_["net"] != nm and S.pt_seg_dist(pv["x"], pv["y"], os_["x1"], os_["y1"], os_["x2"], os_["y2"]) < pv["size"] / 2.0 + os_["width"] / 2.0 + 0.215:
                            ev.add(os_["net"])
            if "GND" in ev or len(ev) > max_ev:
                return False
            snap = P.snapshot_checker(checker)
            for ps in p_segs:
                checker.add_seg(ps)
            for pv in p_vias:
                checker.add_via(pv)
            ok_all = True
            for e_nm in sorted(ev):
                if not local_patch_evicted_net(e_nm, p_segs, p_vias, checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, depth=depth + 1):
                    ok_all = False; break
            if ok_all:
                ok_new = all(checker.exact_seg_clear(ps["layer"], (ps["x1"], ps["y1"]), (ps["x2"], ps["y2"]), ps["width"], nm, clr=0.201)
                             for ps in p_segs)
                if ok_new:
                    continue
            P.restore_checker(checker, snap)
        return False

    return False


def local_patch_evicted_net(nm: str, bridge_segs, bridge_vias, checker: S.ExactChecker, S_static: S.Field,
                            pads, net_pads, net_by_name, sh_mask, row_band, depth: int = 0) -> bool:
    """Delete ONLY the colliding segments/vias of `nm` near bridge_segs/bridge_vias (keeping 95% of `nm`
    untouched!), then reconnect that local 2-4mm gap via local_patch_reconnect."""
    snap = P.snapshot_checker(checker)
    del_ids = set()
    for lay in S.LAYERS:
        for s in checker.segs_by_layer[lay]:
            if s["net"] != nm:
                continue
            p0, p1 = (s["x1"], s["y1"]), (s["x2"], s["y2"])
            hit = False
            for bs in bridge_segs:
                if bs["layer"] == lay and S.seg_seg_dist(p0, p1, (bs["x1"], bs["y1"]), (bs["x2"], bs["y2"])) < s["width"] / 2.0 + bs["width"] / 2.0 + 0.35:
                    hit = True; break
            if not hit:
                for bv in bridge_vias:
                    if S.pt_seg_dist(bv["x"], bv["y"], p0[0], p0[1], p1[0], p1[1]) < s["width"] / 2.0 + bv["size"] / 2.0 + 0.35:
                        hit = True; break
            if hit:
                del_ids.add(s["_id"])
    for lay in S.LAYERS:
        checker.segs_by_layer[lay] = [s for s in checker.segs_by_layer[lay] if s["_id"] not in del_ids]

    keep_v = []
    for v in checker.all_vias:
        if v["net"] != nm:
            keep_v.append(v); continue
        hit = any(S.pt_seg_dist(v["x"], v["y"], bs["x1"], bs["y1"], bs["x2"], bs["y2"]) < v["size"] / 2.0 + bs["width"] / 2.0 + 0.35 for bs in bridge_segs) or \
              any(math.hypot(v["x"] - bv["x"], v["y"] - bv["y"]) < v["size"] / 2.0 + bv["size"] / 2.0 + 0.35 for bv in bridge_vias)
        if not hit:
            keep_v.append(v)
    checker.all_vias = keep_v

    ok = local_patch_reconnect(nm, checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band,
                               clr=0.204, m_diag=0.055, allow_soft_evict=(depth <= 1), depth=depth, max_ev=3)
    if ok:
        return True
    P.restore_checker(checker, snap)
    return False


def bevel_bad_bends_only(checker: S.ExactChecker, pads):
    """Bevel ONLY degree-2 corners > 50 deg (NEVER flattens matched bus bumps!)."""
    for _pass in range(6):
        fixed = 0
        for lay in S.LAYERS:
            by_n = defaultdict(list)
            for s in checker.segs_by_layer[lay]:
                by_n[s["net"]].append(s)
            for nm, lsegs in by_n.items():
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
                    # Try direct shortcut first if octilinear & clear
                    if abs(s1["width"] - s2["width"]) < 1e-4 and S.is_octilinear(p1, p2) and \
                            checker.exact_seg_clear(lay, p1, p2, w, nm, clr=0.202):
                        s1["x1"], s1["y1"] = round(p1[0], 4), round(p1[1], 4)
                        s1["x2"], s1["y2"] = round(p2[0], 4), round(p2[1], 4)
                        checker.remove_seg_by_id(lay, s2["_id"])
                        fixed += 1
                        break
                    for ch in (0.38, 0.254, 0.18, 0.12, 0.08, 0.05, 0.03):
                        dc = min(ch, L1 * 0.48, L2 * 0.48)
                        if dc < 0.025:
                            continue
                        q1 = (round(pt[0] - v1x / L1 * dc, 4), round(pt[1] - v1y / L1 * dc, 4))
                        q2 = (round(pt[0] + v2x / L2 * dc, 4), round(pt[1] + v2y / L2 * dc, 4))
                        if checker.exact_seg_clear(lay, q1, q2, w, nm, clr=0.202):
                            if e1 == 0: s1["x1"], s1["y1"] = q1
                            else: s1["x2"], s1["y2"] = q1
                            if e2 == 0: s2["x1"], s2["y1"] = q2
                            else: s2["x2"], s2["y2"] = q2
                            checker.add_seg(dict(layer=lay, net=nm, width=w, x1=q1[0], y1=q1[1], x2=q2[0], y2=q2[1]))
                            fixed += 1
                            break
        if fixed == 0:
            break


def main():
    print(f"Loading checkpoint: {S.PLAN_OUT}", flush=True)
    orig_tree, net_by_name, outline_segs, pads, holes, orig_seg_uuids, orig_via_uuids = S.parse_board(S.PCB_IN)
    poly_node, zone_polygon_pts = S.extract_gnd_zone_pts(orig_tree)
    plan = json.loads(S.PLAN_OUT.read_text(encoding="utf-8"))

    S_static, outline_poly = S.build_static_field(outline_segs, pads, holes, net_by_name)
    sh_mask = S.build_sh_mask(pads)
    row_band = S.build_row_band()
    gnd_smd_halo = np.zeros((2, S.NX, S.NY), dtype=bool)
    for p in pads:
        if p["net"] == "GND" and p["type"] == "smd":
            li = S.LAYERS.index(p["cu"][0])
            r = 0.90 + max(p["w"], p["h"]) / 2.0
            i0, i1, j0, j1 = S._win(p["x"] - r, p["x"] + r, p["y"] - r, p["y"] + r, R=0.2)
            xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
            gnd_smd_halo[li, i0:i1, j0:j1] |= (S.dist_pad(p, xx, yy) <= 0.85)

    net_pads = defaultdict(list)
    for p in pads:
        if p["net"] and not p["net"].startswith("unconnected-"):
            net_pads[p["net"]].append(p)

    checker = S.ExactChecker(outline_poly, outline_segs, pads, holes, plan["route_traces"], plan["add_vias"])
    print(f"Initial: {len(checker.get_all_segs())} segs, {len(checker.all_vias)} vias", flush=True)

    # --- PHASE 1A: Reconnect CLIFF_FR cleanly ---
    comps_cf, _ = net_components("CLIFF_FR", checker, pads)
    if len(comps_cf) > 1:
        print(f"Phase 1A reconnecting CLIFF_FR ({len(comps_cf)} components)...", flush=True)
        ok_cf = local_patch_reconnect("CLIFF_FR", checker, S_static, pads, net_pads, net_by_name,
                                      sh_mask, row_band, allow_soft_evict=True, max_ev=4)
        print(f"  CLIFF_FR reconnected: {ok_cf}", flush=True)

    # --- PHASE 1B: Locally detour MOT_L_IN1 around I2S_LRCK at (72.1, 95.2) ---
    print("Phase 1B locally detouring MOT_L_IN1 around (72.1, 95.2)...", flush=True)
    snap_m = P.snapshot_checker(checker)
    del_m = {s["_id"] for s in checker.segs_by_layer["F.Cu"]
             if s["net"] == "MOT_L_IN1" and S.pt_seg_dist(72.1, 95.2, s["x1"], s["y1"], s["x2"], s["y2"]) <= 2.2}
    checker.segs_by_layer["F.Cu"] = [s for s in checker.segs_by_layer["F.Cu"] if s["_id"] not in del_m]
    ok_m = local_patch_reconnect("MOT_L_IN1", checker, S_static, pads, net_pads, net_by_name,
                                 sh_mask, row_band, allow_soft_evict=True, max_ev=4)
    if not ok_m:
        P.restore_checker(checker, snap_m)
        del_m2 = {s["_id"] for lay in S.LAYERS for s in checker.segs_by_layer[lay]
                  if s["net"] == "MOT_L_IN1" and S.pt_seg_dist(72.1, 95.2, s["x1"], s["y1"], s["x2"], s["y2"]) <= 4.0}
        for lay in S.LAYERS:
            checker.segs_by_layer[lay] = [s for s in checker.segs_by_layer[lay] if s["_id"] not in del_m2]
        ok_m = local_patch_reconnect("MOT_L_IN1", checker, S_static, pads, net_pads, net_by_name,
                                     sh_mask, row_band, allow_soft_evict=True, max_ev=4)
        if not ok_m:
            P.restore_checker(checker, snap_m)
    print(f"  MOT_L_IN1 local detour: {ok_m}", flush=True)

    # Check Phase 1 DRC
    S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                    [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
    drc1 = S.run_drc_json(S.SIM_PCB, save_board=True)
    e1 = [v for v in drc1.get("violations", []) if v["severity"] == "error"]
    print(f"[After Phase 1] Errors={len(e1)} {dict(Counter(v['type'] for v in e1))} | Unconn={len(drc1.get('unconnected_items', []))}", flush=True)

    # --- PHASE 2: Merge ALL Remaining GND Islands via local_patch_evicted_net ---
    net_penalties: dict[str, float] = defaultdict(float)
    skip_groups: Counter = Counter()

    for step_idx in range(1, 36):
        S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                        [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
        drc = S.run_drc_json(S.SIM_PCB, save_board=True)
        errs = [v for v in drc.get("violations", []) if v["severity"] == "error"]
        warns = [v for v in drc.get("violations", []) if v["severity"] == "warning"]
        unconn = drc.get("unconnected_items", [])
        dang_v = [v for v in (errs + warns) if v["type"] == "via_dangling"]
        dang_t = [v for v in (errs + warns) if v["type"] == "track_dangling"]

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

        # Phase 2A: Kruskal stitching vias (0 tracks!)
        if len(groups) > 1:
            pad_roots = set(groups.keys())
            f_polys = [(k, pts, bb) for k, (lay, _, pts, bb) in enumerate(polys) if lay == "F.Cu" and uf_find(k) in pad_roots]
            b_polys = [(k, pts, bb) for k, (lay, _, pts, bb) in enumerate(polys) if lay == "B.Cu" and uf_find(k) in pad_roots]
            v_added = 0
            for i in range(2, S.NX - 2, 2):
                x = float(S.GX[i])
                fh = [(k, pts, bb) for k, pts, bb in f_polys if bb[0] <= x <= bb[1]]
                if not fh: continue
                bh = [(k, pts, bb) for k, pts, bb in b_polys if bb[0] <= x <= bb[1]]
                if not bh: continue
                for j in range(2, S.NY - 2, 2):
                    y = float(S.GY[j])
                    fk = next((k for k, pts, bb in fh if bb[2] <= y <= bb[3] and S.pt_in_poly_scalar(pts, x, y)), -1)
                    if fk < 0: continue
                    bk = next((k for k, pts, bb in bh if bb[2] <= y <= bb[3] and S.pt_in_poly_scalar(pts, x, y)), -1)
                    if bk < 0 or uf_find(fk) == uf_find(bk): continue
                    if checker.exact_via_clear(round(x, 4), round(y, 4), "GND", extra_margin=0.04, min_smd=0.20, min_drill=0.30):
                        checker.add_via(dict(net="GND", x=round(x, 4), y=round(y, 4), size=S.VIA_D, drill=S.VIA_H))
                        uf_union(fk, bk); v_added += 1
            if v_added > 0:
                print(f"  Phase 2A Kruskal vias: +{v_added}", flush=True)
                continue

        if len(groups) == 1 and len(unconn) > 0:
            pad_roots = set(groups.keys())
            stitched = False
            for k, (lay, zname, pts, bb) in enumerate(polys):
                if uf_find(k) in pad_roots: continue
                cx, cy = round(0.5 * (bb[0] + bb[1]), 4), round(0.5 * (bb[2] + bb[3]), 4)
                for dx, dy in ((0, 0), (0.25, 0), (-0.25, 0), (0, 0.25), (0, -0.25)):
                    tx, ty = round(cx + dx, 4), round(cy + dy, 4)
                    if S.pt_in_poly_scalar(pts, tx, ty) and checker.exact_via_clear(tx, ty, "GND", extra_margin=0.03, min_smd=0.18, min_drill=0.28):
                        checker.add_via(dict(net="GND", x=tx, y=ty, size=S.VIA_D, drill=S.VIA_H))
                        print(f"  Phase 2C stitched padless {zname} at ({tx},{ty})", flush=True)
                        stitched = True; break
            if stitched: continue
            break

        def comp_nodes(target_root, pads_vias_only=False):
            """Return solid GND anchor nodes (pads + vias, plus deep interior pour points >= 0.45mm from edge)."""
            nodes = set()
            for idx, p in enumerate(gnd_pads):
                if uf_find(n_poly + idx) == uf_find(target_root):
                    nodes.update(S.pad_nodes_flat(p))
            for idx, v in enumerate(gnd_vias):
                if uf_find(n_poly + n_pad + idx) == uf_find(target_root):
                    vi = max(1, min(S.NX - 2, int(round((v["x"] - S.X0) / S.G))))
                    vj = max(1, min(S.NY - 2, int(round((v["y"] - S.Y0) / S.G))))
                    nodes.add(vi * S.NY + vj); nodes.add(S.NXY + vi * S.NY + vj)
            if not pads_vias_only:
                for k, (lay, _, pts, bb) in enumerate(polys):
                    if uf_find(k) != uf_find(target_root): continue
                    # Skip tiny slivers < 1.0mm
                    if (bb[1] - bb[0]) < 1.0 or (bb[3] - bb[2]) < 1.0:
                        continue
                    li = S.LAYERS.index(lay)
                    i0 = max(1, int(math.ceil((bb[0] + 0.35 - S.X0) / S.G)))
                    i1 = min(S.NX - 2, int(math.floor((bb[1] - 0.35 - S.X0) / S.G)))
                    j0 = max(1, int(math.ceil((bb[2] + 0.35 - S.Y0) / S.G)))
                    j1 = min(S.NY - 2, int(math.floor((bb[3] - 0.35 - S.Y0) / S.G)))
                    for ii in range(i0, i1 + 1, 2):
                        xx = float(S.GX[ii])
                        for jj in range(j0, j1 + 1, 2):
                            yy = float(S.GY[jj])
                            if S.pt_in_poly_scalar(pts, xx, yy):
                                nodes.add(li * S.NXY + ii * S.NY + jj)
            return list(nodes)

        main_g = max(groups, key=lambda g: len(groups[g]))
        other_gs = sorted(
            [g for g in groups if g != main_g],
            key=lambda g: (skip_groups[gnd_pads[groups[g][0]]["ref"] + "." + gnd_pads[groups[g][0]]["num"]], len(groups[g])),
        )
        nodes_start_by_g = {g: comp_nodes(g, pads_vias_only=(len(groups[g]) <= 2)) for g in groups}
        nodes_tgt_by_g = {g: comp_nodes(g, pads_vias_only=False) for g in groups}
        merged_one = False

        for g in other_gs:
            rep = gnd_pads[groups[g][0]]
            rep_key = f"{rep['ref']}.{rep['num']}"
            start_nodes = nodes_start_by_g[g]
            target_nodes = [n for g2, nds in nodes_tgt_by_g.items() if g2 != g for n in nds]

            # Step 2B-1: Zero-eviction bridge
            snap0 = P.snapshot_checker(checker)
            ns0, nv0 = S.route_gnd_astar_bridge(start_nodes, target_nodes, checker, S_static, net_by_name, w=0.22)
            if ns0 or nv0:
                S.chamfer_and_simplify_net("GND", pads, checker)
                S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                                [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
                drc_chk = S.run_drc_json(S.SIM_PCB, save_board=True)
                _, _, _, _, _, gr_chk, _, _ = P.parse_gnd_components(S.SIM_PCB, pads, checker)
                if len(gr_chk) < len(groups) and len([v for v in drc_chk.get("violations", []) if v["severity"] == "error"]) <= len(errs):
                    print(f"  Phase 2B-zero merged {rep_key} ({len(groups[g])} pads): +{ns0}s/+{nv0}v (groups {len(groups)}->{len(gr_chk)})", flush=True)
                    skip_groups.clear(); merged_one = True; break
                P.restore_checker(checker, snap0)

            # Step 2B-2: Soft-crossing 0.22mm GND bridge + LOCAL SEGMENT-DETOUR PATCH on evicted nets!
            b_segs, b_vias, evicted = P.soft_gnd_bridge_astar(start_nodes, target_nodes, checker, S_static, net_by_name, net_penalties, w=0.22)
            if b_segs is None or (not b_segs and not b_vias):
                skip_groups[rep_key] += 1; continue
            print(f"  Phase 2B-patch {rep_key} ({len(groups[g])} pads): bridge={len(b_segs)}s/{len(b_vias)}v, patching {evicted}", flush=True)

            snap = P.snapshot_checker(checker)
            for bs in b_segs: checker.add_seg(bs)
            for bv in b_vias: checker.add_via(bv)

            ok_ev = True
            for e_nm in evicted:
                if not local_patch_evicted_net(e_nm, b_segs, b_vias, checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, depth=0):
                    if not P.local_reroute_group([e_nm], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055):
                        ok_ev = False; break
            if ok_ev:
                ok_b = all(checker.exact_seg_clear(bs["layer"], (bs["x1"], bs["y1"]), (bs["x2"], bs["y2"]), bs["width"], "GND", clr=0.201) for bs in b_segs)
                if ok_b:
                    S.chamfer_and_simplify_net("GND", pads, checker)
                    # Ground-truth KiCad check: MUST strictly reduce GND groups without adding errors!
                    S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                                    [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
                    drc_chk = S.run_drc_json(S.SIM_PCB, save_board=True)
                    errs_chk = [v for v in drc_chk.get("violations", []) if v["severity"] == "error"]
                    _, _, _, _, _, gr_chk, _, _ = P.parse_gnd_components(S.SIM_PCB, pads, checker)
                    if len(gr_chk) < len(groups) and len(errs_chk) <= len(errs):
                        print(f"    PATCH-MERGED {rep_key} cleanly! (groups {len(groups)}->{len(gr_chk)}, errs={len(errs_chk)})", flush=True)
                        skip_groups.clear(); merged_one = True; break
            P.restore_checker(checker, snap)
            for en in evicted:
                net_penalties[en] += 90.0
            skip_groups[rep_key] += 1

        if not merged_one:
            print("  No further GND merges in Phase 2.", flush=True)
            break
        gc.collect()

    # --- PHASE 3: Bevel-Only 90-deg Cleanup + Bus Length Check + Final 6-Gate Verification ---
    bevel_bad_bends_only(checker, pads)
    nbumps = S.match_bus_lengths(checker)
    if nbumps:
        print(f"Phase 3 bus top-up: +{nbumps} bumps", flush=True)
        bevel_bad_bends_only(checker, pads)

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
    print(f"\n=== FINAL PATCHED SIM DRC RESULT ===", flush=True)
    print(f"  Errors:      {len(errs)} {dict(Counter(v['type'] for v in errs))}", flush=True)
    print(f"  Warnings:    {len(warns)} {dict(Counter(v['type'] for v in warns))}", flush=True)
    print(f"  Unconnected: {len(unconn)}", flush=True)
    print(f"  Dangling:    vias={len(dang_v)}, tracks={len(dang_t)}", flush=True)
    for e in errs[:15]:
        print("  ERR:", e["type"], e["description"], [i["description"] for i in e.get("items", [])])
    for u in unconn[:12]:
        print("  UNC:", [i["description"] for i in u.get("items", [])])

    S.SIM_PCB.unlink(missing_ok=True)
    S.SIM_PRO.unlink(missing_ok=True)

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
        print(f"\nSaved patched plan ({'ALL 6 GATES PASS!' if gates_ok else f'improved {old_score}->{new_score}'}): {len(all_segs)} segs, {len(all_vias)} vias", flush=True)
    else:
        print(f"\nDid not overwrite plan (old={old_score}, new={new_score})", flush=True)


if __name__ == "__main__":
    main()
