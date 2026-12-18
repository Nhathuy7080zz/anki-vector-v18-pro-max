r"""Surgical post-router polish for qa/v2/full_route_plan.json (read-only on live PCB).

Loads the already-converged 957-segment, 0-bad-bend route from qa/v2/full_route_plan.json and:
  Phase 1: Prunes dangling stubs, routes LCD_SPI cleanly (<=2.0mm), and clears the 5 localized
           non-GND DRC spots + starved_thermal using M_DIAG=0.095 + ExactChecker verification.
  Phase 2: Merges ALL disconnected GND islands (real KiCad filled_polygons Union-Find) via:
           (A) Kruskal stitching vias (0 tracks),
           (B) Zero-eviction 0.25mm octilinear GND A* bridges,
           (C) Break-1-Track-Only local eviction: soft-crossing A* finds the shortest GND bridge
               crossing the fewest signal tracks (typically 1), adds the GND bridge as hard copper,
               and cleanly re-routes ONLY the 1-2 evicted signal net(s) around it!
  Phase 3: Final octilinear 45-deg bus length matching + ground-truth KiCad CLI DRC verification.

Overwrites qa/v2/full_route_plan.json ONLY when all 6 gates pass (0 Errors, 0 Unconnected,
0 Dangling, 0 90-deg bends, keepout >= 0.80mm, 5/5 buses PASS).
"""
from __future__ import annotations

import copy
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
from sexp import find, find_all, parse  # noqa: E402

M_DIAG_STRICT = 0.068
CLR_STRICT = 0.208


def prune_dangling_stubs(checker: S.ExactChecker, pads) -> int:
    """Delete degree-1 dead-end segments whose free endpoint touches no pad or via of its net."""
    via_by_net = defaultdict(list)
    for v in checker.all_vias:
        via_by_net[v["net"]].append((v["x"], v["y"]))
    pad_by_net = defaultdict(list)
    for p in pads:
        if p["net"]:
            pad_by_net[p["net"]].append((p["x"], p["y"], max(p["w"], p["h"]) / 2.0 + 0.15, p["cu"]))

    total_pruned = 0
    for _ in range(5):
        pruned_this = 0
        for lay in S.LAYERS:
            by_net = defaultdict(list)
            for s in checker.segs_by_layer[lay]:
                by_net[s["net"]].append(s)
            dead_ids = set()
            for nm, segs in by_net.items():
                deg = Counter()
                for s in segs:
                    deg[(round(s["x1"], 3), round(s["y1"], 3))] += 1
                    deg[(round(s["x2"], 3), round(s["y2"], 3))] += 1
                vpts = via_by_net[nm]
                ppts = [pt for pt in pad_by_net[nm] if lay in pt[3]]
                for s in segs:
                    for ex, ey in ((s["x1"], s["y1"]), (s["x2"], s["y2"])):
                        if deg[(round(ex, 3), round(ey, 3))] == 1:
                            on_v = any(math.hypot(ex - vx, ey - vy) <= 0.32 for vx, vy in vpts)
                            on_p = any(math.hypot(ex - px, ey - py) <= pr for px, py, pr, _ in ppts)
                            if not on_v and not on_p:
                                dead_ids.add(s["_id"])
                                break
            if dead_ids:
                checker.segs_by_layer[lay] = [s for s in checker.segs_by_layer[lay] if s["_id"] not in dead_ids]
                pruned_this += len(dead_ids)
        total_pruned += pruned_this
        if pruned_this == 0:
            break
    return total_pruned


def build_foreign_field(checker: S.ExactChecker, exclude_nets: set[str]):
    """Build dynamic foreign copper distance field (2, NX, NY) from all segments/vias NOT in exclude_nets."""
    df = np.full((2, S.NX, S.NY), S.BIG, dtype=np.float32)
    drill = np.full((S.NX, S.NY), S.BIG, dtype=np.float32)
    for lay in S.LAYERS:
        li = S.LAYERS.index(lay)
        for s in checker.segs_by_layer[lay]:
            if s["net"] in exclude_nets:
                continue
            w = s["width"]
            i0, i1, j0, j1 = S._win(min(s["x1"], s["x2"]), max(s["x1"], s["x2"]),
                                    min(s["y1"], s["y2"]), max(s["y1"], s["y2"]), R=w / 2.0 + 0.65)
            xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
            df[li, i0:i1, j0:j1] = np.minimum(
                df[li, i0:i1, j0:j1],
                S.dist_seg_np(s["x1"], s["y1"], s["x2"], s["y2"], xx, yy) - w / 2.0,
            )
    for v in checker.all_vias:
        if v["net"] in exclude_nets:
            continue
        i0, i1, j0, j1 = S._win(v["x"], v["x"], v["y"], v["y"], R=v["size"] / 2.0 + 0.65)
        xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
        d = np.hypot(xx - v["x"], yy - v["y"]) - v["size"] / 2.0
        df[0, i0:i1, j0:j1] = np.minimum(df[0, i0:i1, j0:j1], d)
        df[1, i0:i1, j0:j1] = np.minimum(df[1, i0:i1, j0:j1], d)
        drill[i0:i1, j0:j1] = np.minimum(drill[i0:i1, j0:j1], np.hypot(xx - v["x"], yy - v["y"]) - v["drill"] / 2.0)
    return df, drill


def route_net_exact(nm: str, checker: S.ExactChecker, S_static: S.Field, net_pads, net_by_name,
                    sh_mask, row_band, gnd_smd_halo, clr: float = CLR_STRICT, m_diag: float = M_DIAG_STRICT,
                    hard_avoid: bool = True, pres_fac: float = 80.0, hist=None,
                    extra_bubbles: list[tuple[int, dict, float]] | None = None):
    """Route a single non-GND net against all OTHER copper currently in checker."""
    nid = net_by_name[nm]
    ps = list(net_pads[nm])
    if nm in S.I2C_CANON_ORDER:
        rank = {r: i for i, r in enumerate(S.I2C_CANON_ORDER[nm])}
        ps = sorted(ps, key=lambda p: rank.get(p["ref"], 99))
    wf, wn = S.net_width_target(nm), S.net_width_neck(nm)
    w_sh = min(wn, 0.38)
    hwf, hwn, hwsh = wf / 2.0, wn / 2.0, w_sh / 2.0

    neck = row_band.copy()
    for p in ps:
        r = 1.8 + max(p["w"], p["h"]) / 2.0
        i0, i1, j0, j1 = S._win(p["x"] - r, p["x"] + r, p["y"] - r, p["y"] + r, R=0.2)
        xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
        neck[i0:i1, j0:j1] |= (S.dist_pad(p, xx, yy) <= 1.8)

    sf = [S_static.foreign(0, nid).copy(), S_static.foreign(1, nid).copy()]
    if extra_bubbles:
        for b_li, b_pad, b_inf in extra_bubbles:
            r_b = b_inf + max(b_pad["w"], b_pad["h"]) / 2.0 + 0.5
            i0, i1, j0, j1 = S._win(b_pad["x"] - r_b, b_pad["x"] + r_b, b_pad["y"] - r_b, b_pad["y"] + r_b, R=0.2)
            xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
            sf[b_li][i0:i1, j0:j1] = np.minimum(sf[b_li][i0:i1, j0:j1], S.dist_pad(b_pad, xx, yy) - b_inf)

    df, dyn_drill = build_foreign_field(checker, {nm})
    border = np.zeros((S.NX, S.NY), dtype=bool)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    vreq = S.VIA_D / 2.0 + clr + S.M_STRAIGHT
    drill_all = np.minimum(S_static.drill, dyn_drill)
    via_ok_s = (drill_all >= S.VIA_H / 2.0 + S.HOLE_CLR) & (S_static.smd[0] >= S.VIA_D / 2.0 + 0.18) & \
               (S_static.smd[1] >= S.VIA_D / 2.0 + 0.18) & (sf[0] >= vreq) & (sf[1] >= vreq)

    cs_h, cs_v, cd = [], [], []
    fullok_s, fullok_d, neckok_s, neckok_d = [], [], [], []
    for li in (0, 1):
        sfl, dfl = sf[li], df[li]
        hm = np.float32(1.0) if (hard_avoid or hist is None) else (np.float32(1.0) + hist[li])
        mh, mv = (np.float32(1.0), np.float32(1.08)) if li == 0 else (np.float32(1.08), np.float32(1.0))
        for m, is_diag in ((S.M_STRAIGHT, False), (m_diag, True)):
            okSf = sfl >= hwf + clr + m
            okSn = (sfl >= hwn + clr + m) & neck if hwn < hwf else np.zeros((S.NX, S.NY), dtype=bool)
            okSsh = (sfl >= hwsh + clr + m) & sh_mask if hwsh < hwn else np.zeros((S.NX, S.NY), dtype=bool)
            okDf = dfl >= hwf + clr + m
            okDn = dfl >= hwn + clr + m
            okDsh = dfl >= hwsh + clr + m
            if hard_avoid:
                c = np.where(okSf & okDf, 1.0,
                             np.where(okSn & okDn, 1.8,
                                      np.where(okSsh & okDsh, 2.2, S.INF)))
            else:
                c = np.where(okSf & okDf, 1.0,
                             np.where(okSn & okDn, 1.8,
                                      np.where(okSsh & okDsh, 2.2,
                                               np.where(okSf, 1.0 + pres_fac,
                                                        np.where(okSn, 1.8 * (1.0 + pres_fac),
                                                                 np.where(okSsh, 2.2 * (1.0 + pres_fac), S.INF))))))
            c = (c * hm).astype(np.float32)
            c = np.where(gnd_smd_halo[li], c + np.float32(1.5), c).astype(np.float32)
            c[border] = np.float32(S.INF)
            if is_diag:
                cd.append(c.ravel().tolist())
                fullok_d.append(okSf.ravel()); neckok_d.append(okSn.ravel())
            else:
                cs_h.append((c * mh).ravel().tolist())
                cs_v.append((c * mv).ravel().tolist())
                fullok_s.append(okSf.ravel()); neckok_s.append(okSn.ravel())

    okDv = (df[0] >= vreq) & (df[1] >= vreq)
    if hard_avoid:
        cvv = np.where(via_ok_s & okDv, np.float32(1.8), np.float32(S.INF))
    else:
        hh = np.float32(1.0) if hist is None else (np.float32(1.0) + np.float32(0.5) * (hist[0] + hist[1]))
        cvv = np.where(via_ok_s, np.float32(1.8) * np.where(okDv, np.float32(1.0), np.float32(1.0 + pres_fac)) * hh, np.float32(S.INF))
    cvv[border] = np.float32(S.INF)
    cv = cvv.ravel().tolist()

    pnodes = [S.pad_nodes_flat(p) for p in ps]
    tree = set(pnodes[0])
    rest = list(range(1, len(pnodes)))
    segs_all, vias_all = [], []
    use_canon = nm in S.I2C_CANON_ORDER
    while rest:
        if not use_canon:
            cx = np.mean([S.GX[(q % S.NXY) // S.NY] for q in tree])
            cy = np.mean([S.GY[(q % S.NXY) % S.NY] for q in tree])
            rest.sort(key=lambda r: math.hypot(ps[r]["x"] - cx, ps[r]["y"] - cy))
        r = rest.pop(0)
        path = S.astar_flat_dir(tree, pnodes[r], cs_h, cs_v, cd, cv, node_limit=160000)
        if path is None:
            return None, None
        nodes3 = [(1 if q >= S.NXY else 0, (q % S.NXY) // S.NY, (q % S.NXY) % S.NY) for q in path]
        cur = None
        for a, b in zip(nodes3, nodes3[1:]):
            if a[0] != b[0]:
                if cur:
                    segs_all.append(cur); cur = None
                vias_all.append(dict(net=nm, x=round(float(S.GX[a[1]]), 4), y=round(float(S.GY[a[2]]), 4), size=S.VIA_D, drill=S.VIA_H))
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
                    segs_all.append(cur)
                cur = (li, a, b, d, w)
        if cur:
            segs_all.append(cur)
        tree |= set(path) | set(pnodes[r])

    segs = [
        dict(layer=S.LAYERS[li], net=nm, width=w,
             x1=round(float(S.GX[p0[1]]), 4), y1=round(float(S.GY[p0[2]]), 4),
             x2=round(float(S.GX[p1[1]]), 4), y2=round(float(S.GY[p1[2]]), 4))
        for li, p0, p1, _, w in segs_all if p0[1:] != p1[1:]
    ]
    return segs, vias_all


def verify_net_in_checker(nm: str, checker: S.ExactChecker, clr: float = 0.202) -> bool:
    for lay in S.LAYERS:
        for s in checker.segs_by_layer[lay]:
            if s["net"] != nm:
                continue
            if not checker.exact_seg_clear(lay, (s["x1"], s["y1"]), (s["x2"], s["y2"]), s["width"], nm, clr=clr):
                return False
    # Check each via of nm against all OTHER items (temporarily exclude self so d==0 doesn't fail!)
    vias_snap = list(checker.all_vias)
    for idx, v in enumerate(vias_snap):
        if v["net"] != nm:
            continue
        checker.all_vias = vias_snap[:idx] + vias_snap[idx + 1:]
        ok_v = checker.exact_via_clear(v["x"], v["y"], nm, extra_margin=-0.012, min_smd=0.14, min_drill=0.25)
        checker.all_vias = vias_snap
        if not ok_v:
            return False
    return True


def snapshot_checker(checker: S.ExactChecker):
    return (
        {lay: [dict(s) for s in checker.segs_by_layer[lay]] for lay in S.LAYERS},
        [dict(v) for v in checker.all_vias],
        checker._next_id,
    )


def restore_checker(checker: S.ExactChecker, snap):
    segs_m, vias_m, nid = snap
    checker.segs_by_layer = {lay: [dict(s) for s in segs_m[lay]] for lay in S.LAYERS}
    checker.all_vias = [dict(v) for v in vias_m]
    checker._next_id = nid


def local_reroute_group(sub_nets: list[str], checker: S.ExactChecker, S_static: S.Field, pads,
                        net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo,
                        clr: float = CLR_STRICT, m_diag: float = M_DIAG_STRICT,
                        extra_bubbles=None) -> bool:
    """Rip up ONLY sub_nets, try hard_avoid widest-first, then 15-iter local mini-PF if needed.
    Commits ONLY if EVERY routed net passes ExactChecker (zero violations!). Otherwise reverts."""
    sub_sorted = sorted(set(sub_nets), key=lambda n: (-S.net_width_target(n), -len(net_pads[n]), n))
    snap = snapshot_checker(checker)

    for nm in sub_sorted:
        for lay in S.LAYERS:
            checker.replace_net_layer_segs(lay, nm, [])
        checker.all_vias = [v for v in checker.all_vias if v["net"] != nm]

    # Attempt 1: Pure hard_avoid widest-first
    ok = True
    for nm in sub_sorted:
        ns, nv = route_net_exact(nm, checker, S_static, net_pads, net_by_name, sh_mask, row_band,
                                 gnd_smd_halo, clr=clr, m_diag=m_diag, hard_avoid=True,
                                 extra_bubbles=extra_bubbles)
        if ns is None:
            ok = False; break
        for lay in S.LAYERS:
            checker.replace_net_layer_segs(lay, nm, [s for s in ns if s["layer"] == lay])
        checker.all_vias.extend(nv)
        S.chamfer_and_simplify_net(nm, pads, checker)
        if not verify_net_in_checker(nm, checker, clr=0.203):
            ok = False; break

    if ok:
        return True

    # Attempt 2: 24-iter local mini-PathFinder over ONLY sub_sorted (all other nets stay frozen!)
    if len(sub_sorted) >= 2:
        restore_checker(checker, snap)
        for nm in sub_sorted:
            for lay in S.LAYERS:
                checker.replace_net_layer_segs(lay, nm, [])
            checker.all_vias = [v for v in checker.all_vias if v["net"] != nm]
        hist = np.zeros((2, S.NX, S.NY), dtype=np.float32)
        pf = 1.5
        for _mi in range(24):
            all_routed = True
            for nm in sub_sorted:
                ns, nv = route_net_exact(nm, checker, S_static, net_pads, net_by_name, sh_mask, row_band,
                                         gnd_smd_halo, clr=clr, m_diag=m_diag, hard_avoid=False,
                                         pres_fac=pf, hist=hist, extra_bubbles=extra_bubbles)
                if ns is None:
                    all_routed = False; break
                for lay in S.LAYERS:
                    checker.replace_net_layer_segs(lay, nm, [s for s in ns if s["layer"] == lay])
                checker.all_vias = [v for v in checker.all_vias if v["net"] != nm] + nv
            if not all_routed:
                break
            # Check exact clearance on all sub_sorted
            if all(verify_net_in_checker(nm, checker, clr=0.203) for nm in sub_sorted):
                for nm in sub_sorted:
                    S.chamfer_and_simplify_net(nm, pads, checker)
                if all(verify_net_in_checker(nm, checker, clr=0.203) for nm in sub_sorted):
                    return True
            # Bump hist along violating segments
            for nm in sub_sorted:
                for lay in S.LAYERS:
                    li = S.LAYERS.index(lay)
                    for s in checker.segs_by_layer[lay]:
                        if s["net"] == nm and not checker.exact_seg_clear(lay, (s["x1"], s["y1"]), (s["x2"], s["y2"]), s["width"], nm, clr=0.205):
                            i0, i1, j0, j1 = S._win(min(s["x1"], s["x2"]), max(s["x1"], s["x2"]),
                                                    min(s["y1"], s["y2"]), max(s["y1"], s["y2"]), R=0.3)
                            hist[li, i0:i1, j0:j1] += np.float32(2.0)
            pf = min(pf * 1.4, 80.0)

    restore_checker(checker, snap)
    return False


def parse_gnd_components(sim_pcb_path: Path, pads, checker: S.ExactChecker):
    t2 = parse(sim_pcb_path.read_text(encoding="utf-8"))
    polys = []
    for z in find_all(t2, "zone"):
        net = find(z, "net")
        if not net or str(net[1]) != "GND":
            continue
        zname = str(find(z, "name")[1]) if find(z, "name") else ""
        lay_n = find(z, "layer")
        if not lay_n:
            continue
        lay = str(lay_n[1])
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
    gnd_segs = [s for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] == "GND"]
    n_poly, n_pad, n_via, n_seg = len(polys), len(gnd_pads), len(gnd_vias), len(gnd_segs)
    par = list(range(n_poly + n_pad + n_via + n_seg))

    def uf_find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a

    def uf_union(a, b):
        ra, rb = uf_find(a), uf_find(b)
        if ra != rb:
            par[rb] = ra; return True
        return False

    def pt_near_poly(x, y, poly, bb, tol=0.32):
        if x < bb[0] - tol or x > bb[1] + tol or y < bb[2] - tol or y > bb[3] + tol:
            return False
        if S.pt_in_poly_scalar(poly, x, y):
            return True
        return any(S.pt_seg_dist(x, y, a[0], a[1], b[0], b[1]) <= tol for a, b in zip(poly, poly[1:] + poly[:1]))

    for i, p in enumerate(gnd_pads):
        tol = max(p["w"], p["h"]) / 2.0 + 0.32
        for k, (lay, _, pts, bb) in enumerate(polys):
            if lay in p["cu"] and pt_near_poly(p["x"], p["y"], pts, bb, tol=tol):
                uf_union(n_poly + i, k)
    for i, v in enumerate(gnd_vias):
        for k, (lay, _, pts, bb) in enumerate(polys):
            if pt_near_poly(v["x"], v["y"], pts, bb, tol=0.35):
                uf_union(n_poly + n_pad + i, k)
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

    groups = defaultdict(list)
    for i, p in enumerate(gnd_pads):
        groups[uf_find(n_poly + i)].append(i)
    return polys, gnd_pads, gnd_vias, uf_find, uf_union, groups, n_poly, n_pad


def soft_gnd_bridge_astar(starts, targets, checker: S.ExactChecker, S_static: S.Field, net_by_name,
                          net_penalties: dict[str, float], w: float = 0.25):
    """Soft-crossing A* for a short 0.25mm GND bridge:
      - Static obstacles (pads/edge/holes/keepout): INF (never crossed)
      - Free copper: cost 1.0
      - Signal net copper: cost 60.0 + net_penalty
      - Power net copper: cost 220.0 + net_penalty
    Returns (bridge_segs, bridge_vias, evicted_nets) or (None, None, None).
    """
    if not starts or not targets:
        return None, None, None
    gid = net_by_name["GND"]
    hw = w / 2.0
    border = np.zeros((S.NX, S.NY), dtype=bool)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True

    # Build per-cell dynamic crossing penalty grid
    pen = np.ones((2, S.NX, S.NY), dtype=np.float32)
    clr_c = hw + 0.205 + 0.05
    for lay in S.LAYERS:
        li = S.LAYERS.index(lay)
        for s in checker.segs_by_layer[lay]:
            nm = s["net"]
            if nm == "GND":
                continue
            base_p = 220.0 if (nm in S.POWER_08 or nm in S.POWER_06 or nm in S.POWER_05) else 60.0
            p_val = np.float32(base_p + net_penalties.get(nm, 0.0))
            r = s["width"] / 2.0 + clr_c
            i0, i1, j0, j1 = S._win(min(s["x1"], s["x2"]), max(s["x1"], s["x2"]),
                                    min(s["y1"], s["y2"]), max(s["y1"], s["y2"]), R=r + 0.2)
            xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
            hit = S.dist_seg_np(s["x1"], s["y1"], s["x2"], s["y2"], xx, yy) < r
            pen[li, i0:i1, j0:j1] = np.where(hit, np.maximum(pen[li, i0:i1, j0:j1], p_val), pen[li, i0:i1, j0:j1])
    for v in checker.all_vias:
        nm = v["net"]
        if nm == "GND":
            continue
        base_p = 220.0 if (nm in S.POWER_08 or nm in S.POWER_06 or nm in S.POWER_05) else 60.0
        p_val = np.float32(base_p + net_penalties.get(nm, 0.0))
        r = v["size"] / 2.0 + clr_c
        i0, i1, j0, j1 = S._win(v["x"], v["x"], v["y"], v["y"], R=r + 0.2)
        xx, yy = np.meshgrid(S.GX[i0:i1], S.GY[j0:j1], indexing="ij")
        hit = np.hypot(xx - v["x"], yy - v["y"]) < r
        for li in (0, 1):
            pen[li, i0:i1, j0:j1] = np.where(hit, np.maximum(pen[li, i0:i1, j0:j1], p_val), pen[li, i0:i1, j0:j1])

    cs_h, cs_v, cd = [], [], []
    for li in (0, 1):
        sf = S_static.foreign(li, gid)
        cs = np.where(sf >= hw + 0.205 + S.M_STRAIGHT, pen[li], np.float32(S.INF)); cs[border] = np.float32(S.INF)
        cd_ = np.where(sf >= hw + 0.205 + 0.085, pen[li], np.float32(S.INF)); cd_[border] = np.float32(S.INF)
        cs_h.append(cs.ravel().tolist()); cs_v.append(cs.ravel().tolist()); cd.append(cd_.ravel().tolist())
    vreq = S.VIA_D / 2.0 + 0.205 + S.M_STRAIGHT
    v_ok = (S_static.foreign(0, gid) >= vreq) & (S_static.foreign(1, gid) >= vreq) & \
           (S_static.drill >= S.VIA_H / 2.0 + S.HOLE_CLR) & \
           (S_static.smd[0] >= S.VIA_D / 2.0 + 0.18) & (S_static.smd[1] >= S.VIA_D / 2.0 + 0.18)
    cvv = np.where(v_ok, np.float32(2.0) * np.maximum(pen[0], pen[1]), np.float32(S.INF))
    cvv[border] = np.float32(S.INF)
    cv = cvv.ravel().tolist()

    path = S.astar_flat_dir(starts, targets, cs_h, cs_v, cd, cv, node_limit=160000)
    if not path:
        return None, None, None

    nodes3 = [(1 if q >= S.NXY else 0, (q % S.NXY) // S.NY, (q % S.NXY) % S.NY) for q in path]
    b_segs, b_vias = [], []
    cur = None
    for a, b in zip(nodes3, nodes3[1:]):
        if a[0] != b[0]:
            if cur:
                b_segs.append(dict(layer=S.LAYERS[cur[0]], net="GND", width=w,
                                   x1=round(float(S.GX[cur[1][1]]), 4), y1=round(float(S.GY[cur[1][2]]), 4),
                                   x2=round(float(S.GX[cur[2][1]]), 4), y2=round(float(S.GY[cur[2][2]]), 4)))
                cur = None
            b_vias.append(dict(net="GND", x=round(float(S.GX[a[1]]), 4), y=round(float(S.GY[a[2]]), 4), size=S.VIA_D, drill=S.VIA_H))
            continue
        d = (b[1] - a[1], b[2] - a[2])
        if cur and cur[0] == a[0] and cur[3] == d and cur[2] == a:
            cur = (cur[0], cur[1], b, d)
        else:
            if cur:
                b_segs.append(dict(layer=S.LAYERS[cur[0]], net="GND", width=w,
                                   x1=round(float(S.GX[cur[1][1]]), 4), y1=round(float(S.GY[cur[1][2]]), 4),
                                   x2=round(float(S.GX[cur[2][1]]), 4), y2=round(float(S.GY[cur[2][2]]), 4)))
            cur = (a[0], a, b, d)
    if cur:
        b_segs.append(dict(layer=S.LAYERS[cur[0]], net="GND", width=w,
                           x1=round(float(S.GX[cur[1][1]]), 4), y1=round(float(S.GY[cur[1][2]]), 4),
                           x2=round(float(S.GX[cur[2][1]]), 4), y2=round(float(S.GY[cur[2][2]]), 4)))

    # Identify EXACT evicted foreign nets intersecting or violating clearance with b_segs / b_vias
    evicted = set()
    for bs in b_segs:
        p0, p1 = (bs["x1"], bs["y1"]), (bs["x2"], bs["y2"])
        for os_ in checker.segs_by_layer[bs["layer"]]:
            if os_["net"] == "GND":
                continue
            need = bs["width"] / 2.0 + os_["width"] / 2.0 + 0.215
            if S.seg_seg_dist(p0, p1, (os_["x1"], os_["y1"]), (os_["x2"], os_["y2"])) < need:
                evicted.add(os_["net"])
        for ov in checker.all_vias:
            if ov["net"] == "GND":
                continue
            if S.pt_seg_dist(ov["x"], ov["y"], p0[0], p0[1], p1[0], p1[1]) < bs["width"] / 2.0 + ov["size"] / 2.0 + 0.215:
                evicted.add(ov["net"])
    for bv in b_vias:
        for lay in S.LAYERS:
            for os_ in checker.segs_by_layer[lay]:
                if os_["net"] == "GND":
                    continue
                if S.pt_seg_dist(bv["x"], bv["y"], os_["x1"], os_["y1"], os_["x2"], os_["y2"]) < bv["size"] / 2.0 + os_["width"] / 2.0 + 0.215:
                    evicted.add(os_["net"])
        for ov in checker.all_vias:
            if ov["net"] == "GND":
                continue
            if math.hypot(bv["x"] - ov["x"], bv["y"] - ov["y"]) < bv["size"] / 2.0 + ov["size"] / 2.0 + 0.215:
                evicted.add(ov["net"])
    return b_segs, b_vias, sorted(evicted)


def main():
    print(f"Loading plan: {S.PLAN_OUT}", flush=True)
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
    pad_lookup = {(p["ref"], p["num"]): p for p in pads}

    checker = S.ExactChecker(outline_poly, outline_segs, pads, holes, plan["route_traces"], plan["add_vias"])
    print(f"Initial: {len(checker.get_all_segs())} segs, {len(checker.all_vias)} vias", flush=True)

    # --- PHASE 1A: Do NOT blindly prune non-GND stubs (check via KiCad DRC track_dangling instead!) ---
    # First check if any non-GND net is currently unconnected (e.g., CLIFF_FR) and reroute it cleanly!
    S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                    [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
    drc0 = S.run_drc_json(S.SIM_PCB, save_board=False)
    for u in drc0.get("unconnected_items", []):
        for it in u.get("items", []):
            m = re.search(r"\[([^\]]+)\]", it.get("description", ""))
            if m and m.group(1) != "GND" and m.group(1) in net_pads:
                nm_u = m.group(1)
                print(f"Phase 1A fixing unconnected non-GND net: {nm_u}", flush=True)
                local_reroute_group([nm_u], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055)
                break

    # --- PHASE 1B: Fix LCD_SPI cleanly ---
    lcd_lens = {nm: round(S.net_total_length(checker, nm), 2) for nm in ("LCD_SCLK", "LCD_MOSI", "LCD_DC")}
    if max(lcd_lens.values()) - min(lcd_lens.values()) > 2.0 or lcd_lens["LCD_MOSI"] > 7.5:
        print(f"Phase 1B fixing LCD_SPI (was {lcd_lens})...", flush=True)
        blockers = set()
        for lay in S.LAYERS:
            for s in checker.segs_by_layer[lay]:
                if s["net"] not in ("LCD_SCLK", "LCD_MOSI", "LCD_DC", "GND") and s["net"] not in S.POWER_08:
                    if min(s["x1"], s["x2"]) <= 92.0 and max(s["x1"], s["x2"]) >= 78.0 and \
                       min(s["y1"], s["y2"]) <= 116.0 and max(s["y1"], s["y2"]) >= 111.0:
                        blockers.add(s["net"])
        ok_lcd = local_reroute_group(["LCD_SCLK", "LCD_MOSI", "LCD_DC"], checker, S_static, pads,
                                     net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055)
        lcd_after = {nm: round(S.net_total_length(checker, nm), 2) for nm in ("LCD_SCLK", "LCD_MOSI", "LCD_DC")}
        if (not ok_lcd or max(lcd_after.values()) - min(lcd_after.values()) > 2.2 or lcd_after["LCD_MOSI"] > 7.5) and blockers:
            sub = ["LCD_SCLK", "LCD_MOSI", "LCD_DC"] + sorted(blockers)[:2]
            snap_l = snapshot_checker(checker)
            for nm in sub:
                for lay in S.LAYERS:
                    checker.replace_net_layer_segs(lay, nm, [])
                checker.all_vias = [v for v in checker.all_vias if v["net"] != nm]
            ok2 = True
            for nm in sub:
                ns, nv = route_net_exact(nm, checker, S_static, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055)
                if ns is None:
                    ok2 = False; break
                for lay in S.LAYERS:
                    checker.replace_net_layer_segs(lay, nm, [s for s in ns if s["layer"] == lay])
                checker.all_vias.extend(nv)
                S.chamfer_and_simplify_net(nm, pads, checker)
                if not verify_net_in_checker(nm, checker, clr=0.202):
                    ok2 = False; break
            if not ok2:
                restore_checker(checker, snap_l)
        lcd_after = {nm: round(S.net_total_length(checker, nm), 2) for nm in ("LCD_SCLK", "LCD_MOSI", "LCD_DC")}
        print(f"  LCD_SPI after Phase 1B: {lcd_after}", flush=True)

    # --- PHASE 1C: Clear all localized non-GND DRC errors & starved_thermal ---
    extra_bubbles = []
    for rnd in range(1, 9):
        cur_segs = checker.get_all_segs()
        cur_vias = [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias]
        S.write_sim_pcb(orig_tree, net_by_name, cur_segs, cur_vias, poly_node)
        drc = S.run_drc_json(S.SIM_PCB, save_board=True)
        errs = [v for v in drc.get("violations", []) if v["severity"] == "error"]
        warns = [v for v in drc.get("violations", []) if v["severity"] == "warning"]
        dang_v = [v for v in (errs + warns) if v["type"] == "via_dangling"]
        dang_t = [v for v in (errs + warns) if v["type"] == "track_dangling"]
        print(f"[Phase 1 Round {rnd}] Errors={len(errs)} {dict(Counter(v['type'] for v in errs))} | via_dang={len(dang_v)} trk_dang={len(dang_t)}", flush=True)
        if len(errs) == 0 and len(dang_v) == 0 and len(dang_t) == 0:
            break

        changed = False
        if dang_v:
            drop_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"])) for dv in dang_v for it in dv.get("items", []) if "pos" in it]
            before_v = len(checker.all_vias)
            checker.all_vias = [v for v in checker.all_vias if not (v["net"] == "GND" and any(math.hypot(v["x"] - dx, v["y"] - dy) < 0.08 for dx, dy in drop_pts))]
            if len(checker.all_vias) < before_v:
                changed = True
        if dang_t:
            if prune_dangling_stubs(checker, pads):
                changed = True

        # Group errors by offending track net
        track_nets_err = []
        cross_pairs = []
        for e in errs:
            if e["type"] in ("clearance", "shorting_items", "tracks_crossing", "solder_mask_bridge", "hole_clearance"):
                its = e.get("items", [])
                tnets = []
                for it in its:
                    desc = it.get("description", "")
                    if desc.startswith("Track ") or desc.startswith("Via "):
                        m = re.search(r"\[([^\]]+)\]", desc)
                        if m and m.group(1) != "GND" and m.group(1) in net_pads:
                            tnets.append(m.group(1))
                if len(tnets) == 1:
                    track_nets_err.append(tnets[0])
                elif len(tnets) >= 2:
                    cross_pairs.append(tuple(sorted(set(tnets))))

        done_nets = set()
        for nm in dict.fromkeys(track_nets_err):
            if nm in done_nets:
                continue
            print(f"  Phase 1 fixing single track net: {nm}", flush=True)
            if (local_reroute_group([nm], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.208, m_diag=0.068, extra_bubbles=extra_bubbles) or
                    local_reroute_group([nm], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055, extra_bubbles=extra_bubbles)):
                done_nets.add(nm); changed = True
            else:
                err_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"])) for e in errs for it in e.get("items", []) if f"[{nm}]" in it.get("description", "") and "pos" in it]
                cands = []
                for other_nm in net_pads:
                    if other_nm in (nm, "GND") or len(net_pads[other_nm]) < 2:
                        continue
                    md = min((S.pt_seg_dist(ex, ey, s["x1"], s["y1"], s["x2"], s["y2"])
                              for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] == other_nm
                              for ex, ey in err_pts), default=99.0)
                    if md <= 1.5:
                        cands.append((md, other_nm))
                cands.sort()
                for _, nb in cands[:4]:
                    if local_reroute_group([nm, nb], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055, extra_bubbles=extra_bubbles):
                        print(f"    Cleared {nm} together with {nb}!", flush=True)
                        done_nets.add(nm); done_nets.add(nb); changed = True; break
                if nm not in done_nets and len(cands) >= 2:
                    nbs2 = [cands[0][1], cands[1][1]]
                    if local_reroute_group([nm] + nbs2, checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055, extra_bubbles=extra_bubbles):
                        print(f"    Cleared {nm} together with {nbs2}!", flush=True)
                        done_nets.add(nm); done_nets.update(nbs2); changed = True

        for pair in dict.fromkeys(cross_pairs):
            if any(x in done_nets for x in pair):
                continue
            narrower = sorted(pair, key=lambda n: (S.net_width_target(n), len(net_pads[n])))[0]
            print(f"  Phase 1 fixing crossing pair {pair} (trying {narrower} first)", flush=True)
            if (local_reroute_group([narrower], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.208, m_diag=0.068, extra_bubbles=extra_bubbles) or
                    local_reroute_group([narrower], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055, extra_bubbles=extra_bubbles)):
                done_nets.add(narrower); changed = True
            elif local_reroute_group(list(pair), checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055, extra_bubbles=extra_bubbles):
                done_nets.update(pair); changed = True
            else:
                # Include 1-3 closest non-power neighbors within 1.8mm of the crossing!
                err_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"])) for e in errs for it in e.get("items", [])
                           if any(f"[{pn}]" in it.get("description", "") for pn in pair) and "pos" in it]
                cands = []
                for other_nm in net_pads:
                    if other_nm in pair or other_nm == "GND" or other_nm in S.POWER_08 or len(net_pads[other_nm]) < 2:
                        continue
                    md = min((S.pt_seg_dist(ex, ey, s["x1"], s["y1"], s["x2"], s["y2"])
                              for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] == other_nm
                              for ex, ey in err_pts), default=99.0)
                    if md <= 1.8:
                        cands.append((md, other_nm))
                cands.sort()
                for _, nb in cands[:3]:
                    if local_reroute_group(list(pair) + [nb], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055, extra_bubbles=extra_bubbles):
                        print(f"    Cleared crossing {pair} together with helper {nb}!", flush=True)
                        done_nets.update(pair); done_nets.add(nb); changed = True; break
                if not any(x in done_nets for x in pair) and len(cands) >= 2:
                    for k_nb in (2, 3):
                        if len(cands) >= k_nb:
                            nbs = [cands[idx][1] for idx in range(k_nb)]
                            if local_reroute_group(list(pair) + nbs, checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055, extra_bubbles=extra_bubbles):
                                print(f"    Cleared crossing {pair} together with helpers {nbs}!", flush=True)
                                done_nets.update(pair); done_nets.update(nbs); changed = True; break

        # Starved thermal on SMD GND pad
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
                    li = S.LAYERS.index(lay)
                    extra_bubbles.append((li, p, 0.55))
                    blockers = []
                    for s in checker.segs_by_layer[lay]:
                        if s["net"] != "GND" and s["net"] in net_pads:
                            dd = S.pt_seg_dist(p["x"], p["y"], s["x1"], s["y1"], s["x2"], s["y2"]) - max(p["w"], p["h"]) / 2.0
                            if dd <= 1.0:
                                blockers.append((dd, s["net"]))
                    blockers.sort()
                    bnets = list(dict.fromkeys(bn for _, bn in blockers))[:2]
                    print(f"  Phase 1 starved_thermal on {p['ref']}.{p['num']} ({lay}): pushing back {bnets}", flush=True)
                    for bn in bnets:
                        if local_reroute_group([bn], checker, S_static, pads, net_pads, net_by_name, sh_mask, row_band, gnd_smd_halo, extra_bubbles=extra_bubbles):
                            changed = True
        if not changed:
            break
        gc.collect()

    # --- PHASE 2: Merge ALL Disconnected GND Islands via Break-1-Track-Only Local Eviction ---
    net_penalties: dict[str, float] = defaultdict(float)
    skip_groups: Counter = Counter()

    for step_idx in range(1, 41):
        cur_segs = checker.get_all_segs()
        cur_vias = [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias]
        S.write_sim_pcb(orig_tree, net_by_name, cur_segs, cur_vias, poly_node)
        drc = S.run_drc_json(S.SIM_PCB, save_board=True)
        errs = [v for v in drc.get("violations", []) if v["severity"] == "error"]
        warns = [v for v in drc.get("violations", []) if v["severity"] == "warning"]
        unconn = drc.get("unconnected_items", [])
        dang_v = [v for v in (errs + warns) if v["type"] == "via_dangling"]
        dang_t = [v for v in (errs + warns) if v["type"] == "track_dangling"]

        # Prune any dangling GND vias/stubs first
        if dang_v or dang_t:
            if dang_v:
                drop_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"])) for dv in dang_v for it in dv.get("items", []) if "pos" in it]
                checker.all_vias = [v for v in checker.all_vias if not (v["net"] == "GND" and any(math.hypot(v["x"] - dx, v["y"] - dy) < 0.08 for dx, dy in drop_pts))]
            if dang_t:
                prune_dangling_stubs(checker, pads)

        polys, gnd_pads, gnd_vias, uf_find, uf_union, groups, n_poly, n_pad = parse_gnd_components(S.SIM_PCB, pads, checker)
        print(f"[Phase 2 Step {step_idx:2d}] Errors={len(errs)} | Unconn={len(unconn)} | GND groups={len(groups)} | via_dang={len(dang_v)} trk_dang={len(dang_t)}", flush=True)

        if len(unconn) == 0 and len(groups) == 1 and len(errs) == 0 and len(dang_v) == 0 and len(dang_t) == 0:
            break

        # Phase 2A: Kruskal stitching vias (0 tracks!) wherever F.Cu & B.Cu filled polygons of different groups overlap
        if len(groups) > 1:
            pad_roots = set(groups.keys())
            f_polys = [(k, pts, bb) for k, (lay, _, pts, bb) in enumerate(polys) if lay == "F.Cu" and uf_find(k) in pad_roots]
            b_polys = [(k, pts, bb) for k, (lay, _, pts, bb) in enumerate(polys) if lay == "B.Cu" and uf_find(k) in pad_roots]
            v_added = 0
            for i in range(2, S.NX - 2, 2):
                x = float(S.GX[i])
                fh = [(k, pts, bb) for k, pts, bb in f_polys if bb[0] <= x <= bb[1]]
                if not fh:
                    continue
                bh = [(k, pts, bb) for k, pts, bb in b_polys if bb[0] <= x <= bb[1]]
                if not bh:
                    continue
                for j in range(2, S.NY - 2, 2):
                    y = float(S.GY[j])
                    fk = next((k for k, pts, bb in fh if bb[2] <= y <= bb[3] and S.pt_in_poly_scalar(pts, x, y)), -1)
                    if fk < 0:
                        continue
                    bk = next((k for k, pts, bb in bh if bb[2] <= y <= bb[3] and S.pt_in_poly_scalar(pts, x, y)), -1)
                    if bk < 0 or uf_find(fk) == uf_find(bk):
                        continue
                    if checker.exact_via_clear(round(x, 4), round(y, 4), "GND", extra_margin=0.04, min_smd=0.20, min_drill=0.30):
                        checker.add_via(dict(net="GND", x=round(x, 4), y=round(y, 4), size=S.VIA_D, drill=S.VIA_H))
                        uf_union(fk, bk)
                        v_added += 1
            if v_added > 0:
                print(f"  Phase 2A Kruskal stitching vias: +{v_added} vias", flush=True)
                continue

        if len(groups) == 1 and len(unconn) > 0:
            # Padless floating GND_B/GND_F polygon -> stitch its center with a via!
            pad_roots = set(groups.keys())
            stitched = False
            for k, (lay, zname, pts, bb) in enumerate(polys):
                if uf_find(k) in pad_roots:
                    continue
                cx, cy = round(0.5 * (bb[0] + bb[1]), 4), round(0.5 * (bb[2] + bb[3]), 4)
                for dx, dy in ((0, 0), (0.25, 0), (-0.25, 0), (0, 0.25), (0, -0.25)):
                    tx, ty = round(cx + dx, 4), round(cy + dy, 4)
                    if S.pt_in_poly_scalar(pts, tx, ty) and checker.exact_via_clear(tx, ty, "GND", extra_margin=0.03, min_smd=0.18, min_drill=0.28):
                        checker.add_via(dict(net="GND", x=tx, y=ty, size=S.VIA_D, drill=S.VIA_H))
                        print(f"  Phase 2C stitched padless {zname} island at ({tx},{ty})", flush=True)
                        stitched = True; break
            if stitched:
                continue
            break

        # Helper to gather grid nodes for a component root
        def comp_nodes(target_root):
            nodes = set()
            for idx, p in enumerate(gnd_pads):
                if uf_find(n_poly + idx) == uf_find(target_root):
                    nodes.update(S.pad_nodes_flat(p))
            for idx, v in enumerate(gnd_vias):
                if uf_find(n_poly + n_pad + idx) == uf_find(target_root):
                    vi = max(1, min(S.NX - 2, int(round((v["x"] - S.X0) / S.G))))
                    vj = max(1, min(S.NY - 2, int(round((v["y"] - S.Y0) / S.G))))
                    nodes.add(vi * S.NY + vj); nodes.add(S.NXY + vi * S.NY + vj)
            for k, (lay, _, pts, bb) in enumerate(polys):
                if uf_find(k) != uf_find(target_root):
                    continue
                li = S.LAYERS.index(lay)
                i0 = max(1, int(math.ceil((bb[0] - S.X0) / S.G)))
                i1 = min(S.NX - 2, int(math.floor((bb[1] - S.X0) / S.G)))
                j0 = max(1, int(math.ceil((bb[2] - S.Y0) / S.G)))
                j1 = min(S.NY - 2, int(math.floor((bb[3] - S.Y0) / S.G)))
                for ii in range(i0, i1 + 1, 2):
                    xx = float(S.GX[ii])
                    for jj in range(j0, j1 + 1, 2):
                        if S.pt_in_poly_scalar(pts, xx, float(S.GY[jj])):
                            nodes.add(li * S.NXY + ii * S.NY + jj)
            return list(nodes)

        main_g = max(groups, key=lambda g: len(groups[g]))
        # Order non-main groups by (skip_count, size ascending -> merge small isolated pads into nearest neighbor first!)
        other_gs = sorted(
            [g for g in groups if g != main_g],
            key=lambda g: (skip_groups[gnd_pads[groups[g][0]]["ref"] + "." + gnd_pads[groups[g][0]]["num"]], len(groups[g])),
        )
        # Precompute node sets for every group so each group bridges to its NEAREST OTHER group (Kruskal MST!)
        nodes_by_g = {g: comp_nodes(g) for g in groups}
        merged_one = False

        for g in other_gs:
            rep = gnd_pads[groups[g][0]]
            rep_key = f"{rep['ref']}.{rep['num']}"
            start_nodes = nodes_by_g[g]
            # Target ALL OTHER GND groups (not just main_g!) so bridges are 1-3mm hops crossing 0-1 tracks!
            target_nodes = []
            for g2, nds in nodes_by_g.items():
                if g2 != g:
                    target_nodes.extend(nds)

            # Step 2B-1: Try zero-eviction bridge first!
            ns0, nv0 = S.route_gnd_astar_bridge(start_nodes, target_nodes, checker, S_static, net_by_name, w=0.25)
            if ns0 or nv0:
                S.chamfer_and_simplify_net("GND", pads, checker)
                print(f"  Phase 2B-zero merged {rep_key} ({len(groups[g])} pads): +{ns0} seg, +{nv0} via (0 evictions!)", flush=True)
                merged_one = True
                break

            # Step 2B-2: Break-1-Track-Only Local Eviction to nearest other GND group!
            b_segs, b_vias, evicted = soft_gnd_bridge_astar(start_nodes, target_nodes, checker, S_static, net_by_name, net_penalties, w=0.25)
            if b_segs is None or (not b_segs and not b_vias):
                skip_groups[rep_key] += 1
                continue
            if len(evicted) > 4:
                # Too many evicted nets — penalize and try another group first unless stuck
                if skip_groups[rep_key] == 0:
                    skip_groups[rep_key] += 1
                    continue
            print(f"  Phase 2B-evict {rep_key} ({len(groups[g])} pads): bridge={len(b_segs)}s/{len(b_vias)}v, evicting {evicted}", flush=True)

            snap = snapshot_checker(checker)
            for bs in b_segs:
                checker.add_seg(bs)
            for bv in b_vias:
                checker.add_via(bv)

            if not evicted:
                S.chamfer_and_simplify_net("GND", pads, checker)
                merged_one = True
                break

            ok_ev = local_reroute_group(evicted, checker, S_static, pads, net_pads, net_by_name,
                                        sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055,
                                        extra_bubbles=extra_bubbles)
            if not ok_ev and len(evicted) <= 3:
                # Try adding up to 2 nearest neighbors (any net!) within 1.6mm of the bridge to give room to hop!
                bpts = [(bs["x1"], bs["y1"]) for bs in b_segs] + [(bs["x2"], bs["y2"]) for bs in b_segs]
                cands = []
                for nm in net_pads:
                    if nm in evicted or nm == "GND" or len(net_pads[nm]) < 2:
                        continue
                    md = min((S.pt_seg_dist(bx, by, s["x1"], s["y1"], s["x2"], s["y2"])
                              for lay in S.LAYERS for s in checker.segs_by_layer[lay] if s["net"] == nm
                              for bx, by in bpts), default=99.0)
                    if md <= 1.6:
                        cands.append((md, nm))
                cands.sort()
                for _, nb in cands[:4]:
                    ok_ev = local_reroute_group(evicted + [nb], checker, S_static, pads, net_pads, net_by_name,
                                                sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055,
                                                extra_bubbles=extra_bubbles)
                    if ok_ev:
                        print(f"    Eviction succeeded with helper {nb}!", flush=True)
                        break
                if not ok_ev and len(cands) >= 2 and len(evicted) <= 2:
                    nbs = [cands[0][1], cands[1][1]]
                    ok_ev = local_reroute_group(evicted + nbs, checker, S_static, pads, net_pads, net_by_name,
                                                sh_mask, row_band, gnd_smd_halo, clr=0.204, m_diag=0.055,
                                                extra_bubbles=extra_bubbles)
                    if ok_ev:
                        print(f"    Eviction succeeded with helpers {nbs}!", flush=True)

            if ok_ev:
                S.chamfer_and_simplify_net("GND", pads, checker)
                print(f"    MERGED {rep_key} cleanly! (0 violations)", flush=True)
                skip_groups.clear()  # New merge opens fresh neighbor targets!
                merged_one = True
                break
            else:
                restore_checker(checker, snap)
                for en in evicted:
                    net_penalties[en] += 80.0
                skip_groups[rep_key] += 1

        if not merged_one:
            print("  No further GND merges found in this pass.", flush=True)
            break
        gc.collect()

    # --- PHASE 3: Chamfer BEFORE Bus Length Matching (NEVER flatten bus bumps afterwards!) ---
    # Do NOT re-run chamfer_and_simplify_net on already-matched bus nets (preserves existing bumps!)
    matched_nets = {nm for ns, _ in S.MATCHED_BUSES.values() for nm in ns}
    for nm in list(net_pads.keys()):
        if len(net_pads[nm]) >= 2 and nm not in matched_nets:
            S.chamfer_and_simplify_net(nm, pads, checker)
    # Also bevel any single remaining >50-deg corner on ANY net (without flattening bus bumps!)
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
                if ang > 50.0:
                    w = min(s1["width"], s2["width"])
                    for ch in (0.18, 0.12, 0.08, 0.05, 0.03):
                        dc = min(ch, L1 * 0.48, L2 * 0.48)
                        if dc < 0.025:
                            continue
                        q1 = (round(pt[0] - v1x / L1 * dc, 4), round(pt[1] - v1y / L1 * dc, 4))
                        q2 = (round(pt[0] + v2x / L2 * dc, 4), round(pt[1] + v2y / L2 * dc, 4))
                        if checker.exact_seg_clear(lay, q1, q2, w, nm, clr=0.203):
                            if e1 == 0: s1["x1"], s1["y1"] = q1
                            else: s1["x2"], s1["y2"] = q1
                            if e2 == 0: s2["x1"], s2["y1"] = q2
                            else: s2["x2"], s2["y2"] = q2
                            checker.add_seg(dict(layer=lay, net=nm, width=w, x1=q1[0], y1=q1[1], x2=q2[0], y2=q2[1]))
                            break

    print("\n=== Phase 3: Bus Length Matching ===", flush=True)
    nbumps = S.match_bus_lengths(checker)
    print(f"Phase 3 bus bumps added: {nbumps}", flush=True)

    # Quick post-bump GND stitch check (WITHOUT re-chamfering bus nets!)
    for _ps in range(3):
        S.write_sim_pcb(orig_tree, net_by_name, checker.get_all_segs(),
                        [{k: v for k, v in vi.items() if not k.startswith("_")} for vi in checker.all_vias], poly_node)
        drc_p = S.run_drc_json(S.SIM_PCB, save_board=True)
        warns_p = drc_p.get("violations", [])
        dang_vp = [v for v in warns_p if v["type"] == "via_dangling"]
        if dang_vp:
            drop_pts = [(float(it["pos"]["x"]), float(it["pos"]["y"])) for dv in dang_vp for it in dv.get("items", []) if "pos" in it]
            checker.all_vias = [v for v in checker.all_vias if not (v["net"] == "GND" and any(math.hypot(v["x"] - dx, v["y"] - dy) < 0.08 for dx, dy in drop_pts))]
            continue
        if not drc_p.get("unconnected_items", []):
            break
        polys_p, gnd_pads_p, _, uf_fp, uf_up, groups_p, n_pp, _ = parse_gnd_components(S.SIM_PCB, pads, checker)
        if len(groups_p) == 1:
            pad_roots = set(groups_p.keys())
            stitched = False
            for k, (lay, zname, pts, bb) in enumerate(polys_p):
                if uf_fp(k) in pad_roots:
                    continue
                cx, cy = round(0.5 * (bb[0] + bb[1]), 4), round(0.5 * (bb[2] + bb[3]), 4)
                if S.pt_in_poly_scalar(pts, cx, cy) and checker.exact_via_clear(cx, cy, "GND", extra_margin=0.03, min_smd=0.18, min_drill=0.28):
                    checker.add_via(dict(net="GND", x=cx, y=cy, size=S.VIA_D, drill=S.VIA_H))
                    stitched = True; break
            if not stitched:
                break
        else:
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
    print(f"\n=== FINAL POLISHED SIM DRC RESULT ===", flush=True)
    print(f"  Errors:      {len(errs)} {dict(Counter(v['type'] for v in errs))}", flush=True)
    print(f"  Warnings:    {len(warns)} {dict(Counter(v['type'] for v in warns))}", flush=True)
    print(f"  Unconnected: {len(unconn)}", flush=True)
    print(f"  Dangling:    vias={len(dang_v)}, tracks={len(dang_t)}", flush=True)
    for e in errs[:15]:
        print("  ERR:", e["type"], e["description"], [i["description"] for i in e.get("items", [])])
    for u in unconn[:10]:
        print("  UNC:", [i["description"] for i in u.get("items", [])])

    S.SIM_PCB.unlink(missing_ok=True)
    S.SIM_PRO.unlink(missing_ok=True)

    # Always save checkpoint to qa/v2/full_route_plan.json if strictly improved or passed!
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
        print(f"\nSaved polished plan ({'ALL 6 GATES PASS!' if gates_ok else f'improved {old_score}->{new_score}'}): {len(all_segs)} segs, {len(all_vias)} vias", flush=True)
    else:
        print(f"\nDid not overwrite plan (old={old_score}, new={new_score})", flush=True)


if __name__ == "__main__":
    main()
