"""Cold-Start Neutral Inspection of pcb/v1/ vs pcb/v2/ (READ-ONLY).

Parses the actual KiCad 10 .kicad_sch and .kicad_pcb files directly (never trusting
stale generator scripts) and compares against cad/dimensions.json.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pcb" / "v1" / "tools"))
import sexp  # noqa: E402


def parse_sch_dir(sch_dir: pathlib.Path) -> dict:
    syms = {}
    for f in sorted(sch_dir.glob("*.kicad_sch")):
        tree = sexp.parse(f.read_text(encoding="utf-8"))
        for node in sexp.find_all(tree, "symbol"):
            lib_id = sexp.find(node, "lib_id")
            if not lib_id:
                continue
            ref = val = fp = ""
            props = {}
            for p in sexp.find_all(node, "property"):
                k, v = str(p[1]), str(p[2])
                if k == "Reference":
                    ref = v
                elif k == "Value":
                    val = v
                elif k == "Footprint":
                    fp = v
                elif k not in ("Datasheet", "Description"):
                    props[k] = v
            if not ref or ref.startswith("#"):
                continue
            in_bom = sexp.find(node, "in_bom")
            on_board = sexp.find(node, "on_board")
            syms[ref] = {
                "sheet": f.name,
                "lib_id": str(lib_id[1]),
                "value": val,
                "footprint": fp,
                "in_bom": str(in_bom[1]) if in_bom else "yes",
                "on_board": str(on_board[1]) if on_board else "yes",
                "props": props,
            }
    return syms


def parse_pcb(pcb_path: pathlib.Path) -> dict:
    tree = sexp.parse(pcb_path.read_text(encoding="utf-8"))
    net_map = {}
    for n in sexp.find_all(tree, "net"):
        if len(n) >= 3:
            net_map[int(str(n[1]))] = str(n[2])

    fps = {}
    for node in sexp.find_all(tree, "footprint"):
        fp_name = str(node[1])
        layer = str(sexp.find(node, "layer")[1])
        at = [float(x) for x in sexp.find(node, "at")[1:]]
        x_pcb, y_pcb = at[0], at[1]
        rot = at[2] if len(at) > 2 else 0.0
        x_cad, y_cad = round(x_pcb - 100.0, 3), round(100.0 - y_pcb, 3)
        ref = val = ""
        for p in sexp.find_all(node, "property"):
            if p[1] == "Reference":
                ref = str(p[2])
            elif p[1] == "Value":
                val = str(p[2])
        pads = {}
        pad_geom = []
        for p in sexp.find_all(node, "pad"):
            pnum = str(p[1])
            ptype = str(p[2])
            net_n = sexp.find(p, "net")
            net_name = str(net_n[-1]) if net_n else "NC"
            pads[pnum] = net_name
            sz = sexp.find(p, "size")
            dr = sexp.find(p, "drill")
            pad_geom.append({
                "num": pnum,
                "type": ptype,
                "net": net_name,
                "size": [float(sz[1]), float(sz[2])] if sz else None,
                "drill": float(dr[1]) if (dr and len(dr) > 1 and str(dr[1]) != "oval") else None,
            })
        fps[ref] = {
            "value": val,
            "footprint": fp_name,
            "layer": layer,
            "pcb_xy": [round(x_pcb, 3), round(y_pcb, 3)],
            "cad_xy": [x_cad, y_cad],
            "rot": rot,
            "pads": pads,
            "pad_geom": pad_geom,
        }

    # Edge.Cuts
    edges = [
        n for n in tree
        if isinstance(n, list) and n and n[0] in ("gr_line", "gr_arc")
        and sexp.find(n, "layer") and str(sexp.find(n, "layer")[1]) == "Edge.Cuts"
    ]
    xs, ys = [], []
    for e in edges:
        for k in ("start", "mid", "end"):
            pt = sexp.find(e, k)
            if pt:
                xs.append(float(pt[1]) - 100.0)
                ys.append(100.0 - float(pt[2]))
    edge_bbox = [round(min(xs), 3), round(max(xs), 3), round(min(ys), 3), round(max(ys), 3)] if xs else []

    # Segments & track widths per net
    segs = sexp.find_all(tree, "segment")
    seg_stats = defaultdict(lambda: {"count": 0, "min_w": 999.0, "max_w": 0.0, "total_len": 0.0, "narrow_len": 0.0, "narrow_cnt": 0})
    power_targets = {
        "+VBAT": 0.8, "+VBAT_IN": 0.8, "+5V_ACT": 0.8, "+5V_LOGIC": 0.8, "+5V_BOARD": 0.8,
        "MOT_L_A": 0.6, "MOT_L_B": 0.6, "MOT_R_A": 0.6, "MOT_R_B": 0.6,
        "+3V3_LOGIC": 0.5,
    }
    min_track_all = 999.0
    for s in segs:
        st = sexp.find(s, "start")
        en = sexp.find(s, "end")
        wd = float(sexp.find(s, "width")[1])
        nn = sexp.find(s, "net")
        net_id_or_name = str(nn[1]) if nn else ""
        net_name = net_map.get(int(net_id_or_name), net_id_or_name) if net_id_or_name.isdigit() else net_id_or_name
        ln = math.hypot(float(en[1]) - float(st[1]), float(en[2]) - float(st[2]))
        if wd < min_track_all:
            min_track_all = wd
        d = seg_stats[net_name]
        d["count"] += 1
        d["min_w"] = min(d["min_w"], wd)
        d["max_w"] = max(d["max_w"], wd)
        d["total_len"] += ln
        tgt = power_targets.get(net_name)
        if tgt and wd < tgt - 1e-4:
            d["narrow_len"] += ln
            d["narrow_cnt"] += 1

    # Vias
    vias = sexp.find_all(tree, "via")
    via_by_net = defaultdict(int)
    via_sizes = set()
    for v in vias:
        sz = float(sexp.find(v, "size")[1])
        dr = float(sexp.find(v, "drill")[1])
        via_sizes.add((sz, dr))
        nn = sexp.find(v, "net")
        nid = str(nn[1]) if nn else ""
        net_name = net_map.get(int(nid), nid) if nid.isdigit() else nid
        via_by_net[net_name] += 1

    # Zones
    zones_info = []
    for z in sexp.find_all(tree, "zone"):
        nn = sexp.find(z, "net_name")
        ly = sexp.find(z, "layers") or sexp.find(z, "layer")
        ko = sexp.find(z, "keepout")
        cp = sexp.find(z, "connect_pads")
        fill = sexp.find(z, "fill")
        irm = sexp.find(fill, "island_removal_mode") if fill else None
        poly = sexp.find(z, "polygon")
        pts = []
        if poly:
            pts_node = sexp.find(poly, "pts")
            if pts_node:
                for xy in sexp.find_all(pts_node, "xy"):
                    pts.append((round(float(xy[1]) - 100.0, 2), round(100.0 - float(xy[2]), 2)))
        zbbox = None
        if pts:
            zbbox = [min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)]
        zones_info.append({
            "net": str(nn[1]) if nn else "",
            "layers": [str(x) for x in ly[1:]] if ly else [],
            "keepout": bool(ko),
            "connect_pads": str(cp[1]) if (cp and len(cp) > 1) else "thermal_default",
            "island_removal_mode": str(irm[1]) if irm else "default",
            "cad_bbox": zbbox,
        })

    # Stackup thickness
    thickness = None
    gen = sexp.find(tree, "general")
    if gen:
        th = sexp.find(gen, "thickness")
        if th:
            thickness = float(th[1])

    return {
        "fps": fps,
        "edge_count": len(edges),
        "edge_bbox": edge_bbox,
        "thickness": thickness,
        "seg_count": len(segs),
        "min_track_all": round(min_track_all, 3),
        "seg_stats": dict(seg_stats),
        "via_count": len(vias),
        "via_sizes": sorted(via_sizes),
        "via_by_net": dict(via_by_net),
        "zones": zones_info,
    }


def check_bottom_collisions(fps: dict, dims: dict) -> list[str]:
    ledge = dims["chassis"]["esp_rear_ledge"]
    lx0, lx1 = ledge["wall_x"], ledge["x"][1]
    ly = ledge["y_half"]
    standoffs = dims["module_tray"]["carrier_standoffs"]["xy"]
    sr = dims["module_tray"]["carrier_standoffs"]["d"] / 2.0
    drv = dims["layout"]["drv8833"]["center"]
    drv_c = dims["components"]["drv8833"]
    dx0, dx1 = drv[0] - drv_c["L"] / 2.0, drv[0] + drv_c["L"] / 2.0
    dy0, dy1 = drv[1] - drv_c["W"] / 2.0, drv[1] + drv_c["W"] / 2.0

    hits = []
    for ref, info in sorted(fps.items()):
        if info["layer"] != "B.Cu":
            continue
        x, y = info["cad_xy"]
        if lx0 - 1.0 <= x <= lx1 + 1.0 and -ly - 1.0 <= y <= ly + 1.0:
            hits.append(f"  [COLLISION esp_rear_ledge Z=19.7 (0.0mm gap)] {ref} ({info['value']}) at CAD ({x}, {y}) fp={info['footprint']}")
        if dx0 <= x <= dx1 and dy0 <= y <= dy1:
            hits.append(f"  [COLLISION DRV8833 ceiling Z=19.3 (0.4mm gap)] {ref} ({info['value']}) at CAD ({x}, {y}) fp={info['footprint']}")
        for idx, (sx, sy) in enumerate(standoffs, 1):
            d = math.hypot(x - sx, y - sy)
            if d < sr + 1.0:
                hits.append(f"  [PROXIMITY Standoff H{idx} ({sx},{sy}) d={d:.2f}mm] {ref} ({info['value']}) at CAD ({x}, {y})")
    return hits


def main():
    dims = json.loads((ROOT / "cad" / "dimensions.json").read_text(encoding="utf-8"))
    s_pcb = parse_sch_dir(ROOT / "pcb" / "v1" / "vector_mainboard")
    s_agy = parse_sch_dir(ROOT / "pcb" / "v2" / "vector_mainboard")
    p_pcb = parse_pcb(ROOT / "pcb" / "v1" / "vector_mainboard" / "vector_mainboard.kicad_pcb")
    p_agy = parse_pcb(ROOT / "pcb" / "v2" / "vector_mainboard" / "vector_mainboard.kicad_pcb")

    print("=" * 88)
    print("1. SUMMARY COMPARISON: pcb/v1/ vs pcb/v2/")
    print("=" * 88)
    off_pcb = sorted(r for r, v in s_pcb.items() if v["on_board"] == "no")
    off_agy = sorted(r for r, v in s_agy.items() if v["on_board"] == "no")
    print(f"pcb/v1/     : SCH={len(s_pcb)} symbols (off-board={len(off_pcb)}: {off_pcb}), PCB={len(p_pcb['fps'])} fps, {p_pcb['seg_count']} segs, {p_pcb['via_count']} vias, thickness={p_pcb['thickness']}mm")
    print(f"pcb/v2/ : SCH={len(s_agy)} symbols (off-board={len(off_agy)}: {off_agy}), PCB={len(p_agy['fps'])} fps, {p_agy['seg_count']} segs, {p_agy['via_count']} vias, thickness={p_agy['thickness']}mm")
    print(f"pcb/v1/     Edge.Cuts ({p_pcb['edge_count']} prims): CAD bbox={p_pcb['edge_bbox']} -> {p_pcb['edge_bbox'][1]-p_pcb['edge_bbox'][0]:.2f} x {p_pcb['edge_bbox'][3]-p_pcb['edge_bbox'][2]:.2f} mm")
    print(f"pcb/v2/ Edge.Cuts ({p_agy['edge_count']} prims): CAD bbox={p_agy['edge_bbox']} -> {p_agy['edge_bbox'][1]-p_agy['edge_bbox'][0]:.2f} x {p_agy['edge_bbox'][3]-p_agy['edge_bbox'][2]:.2f} mm")

    print("\n--- SCHEMATIC DIFF ---")
    print("Only in pcb/v1/    :", sorted(set(s_pcb) - set(s_agy)))
    print("Only in pcb/v2/:", sorted(set(s_agy) - set(s_pcb)))
    for r in sorted(set(s_agy) - set(s_pcb)):
        v = s_agy[r]
        print(f"  + {r:4s} [{v['sheet']:18s}] {v['value']:30s} | {v['footprint']} | on_board={v['on_board']}")
    print("Changed between pcb/v1/ and pcb/v2/:")
    for r in sorted(set(s_pcb) & set(s_agy)):
        a, b = s_pcb[r], s_agy[r]
        if (a["value"], a["footprint"], a["on_board"]) != (b["value"], b["footprint"], b["on_board"]):
            print(f"  ~ {r:4s} pcb=({a['value']}, {a['footprint']}, on_board={a['on_board']})")
            print(f"         agy=({b['value']}, {b['footprint']}, on_board={b['on_board']})")

    print("\n" + "=" * 88)
    print("2. ESP32-S3 (U1) 40-PIN PINOUT & ANNULAR RING CHECK")
    print("=" * 88)
    u1_a = p_pcb["fps"]["U1"]
    u1_b = p_agy["fps"]["U1"]
    pin_diffs = [k for k in u1_a["pads"] if u1_a["pads"].get(k) != u1_b["pads"].get(k)]
    print(f"U1 Pinout identical between pcb/v1/ and pcb/v2/? {len(pin_diffs) == 0} (diffs={pin_diffs})")
    print(f"U1 CAD pos: pcb={u1_a['cad_xy']} rot={u1_a['rot']} | agy={u1_b['cad_xy']} rot={u1_b['rot']}")
    # Annular ring check
    for lbl, u1 in [("pcb/v1/", u1_a), ("pcb/v2/", u1_b)]:
        rings = defaultdict(int)
        for pg in u1["pad_geom"]:
            if pg["size"] and pg["drill"]:
                ring = round((min(pg["size"]) - pg["drill"]) / 2.0, 3)
                rings[(min(pg["size"]), pg["drill"], ring)] += 1
        print(f"  {lbl} U1 pad geometry (pad_mm, drill_mm, annular_ring_mm): {dict(rings)}")
    for pin_i in range(1, 41):
        p = str(pin_i)
        n1 = u1_a["pads"].get(p, "NC")
        n2 = u1_b["pads"].get(p, "NC")
        if n1 != "NC" or n2 != "NC":
            print(f"  Pin {pin_i:2d}: {n1}")

    print("\n" + "=" * 88)
    print("3. POWER ARCHITECTURE & NETS (pcb/v2/ additions + common power parts)")
    print("=" * 88)
    pwr_refs = ["J1", "J2", "J3", "J15", "Q2", "Q3", "Q4", "D1", "D2", "C1", "C2", "C3", "C7", "C8", "C9", "C10", "C11", "C14", "C15", "C16", "C17", "R1", "R2", "R3", "R23", "R24", "R25", "R26", "R27", "R28"]
    for r in pwr_refs:
        in_a = p_pcb["fps"].get(r)
        in_b = p_agy["fps"].get(r)
        sa = f"{in_a['layer']} CAD={in_a['cad_xy']} pads={in_a['pads']}" if in_a else "NOT_ON_PCB"
        sb = f"{in_b['layer']} CAD={in_b['cad_xy']} pads={in_b['pads']}" if in_b else "NOT_ON_PCB"
        if sa == sb:
            print(f"  {r:4s} [SAME] {sa}")
        else:
            print(f"  {r:4s} [pcb] {sa}")
            print(f"       [agy] {sb}")

    print("\n" + "=" * 88)
    print("4. MOUNTING HOLES (vs cad/dimensions.json) & ZONES & POWER TRACK NECKING")
    print("=" * 88)
    cad_holes = dims["carrier_pcb"]["holes_m2"]
    for idx, (hx, hy) in enumerate(cad_holes, 1):
        href = f"H{idx}"
        ha = p_pcb["fps"][href]["cad_xy"]
        hb = p_agy["fps"][href]["cad_xy"]
        print(f"  {href}: CAD=({hx:6.2f}, {hy:6.2f}) | pcb={ha} d={math.hypot(ha[0]-hx, ha[1]-hy):.4f}mm | agy={hb} d={math.hypot(hb[0]-hx, hb[1]-hy):.4f}mm")

    for lbl, p in [("pcb/v1/", p_pcb), ("pcb/v2/", p_agy)]:
        print(f"\n  [{lbl}] Min track={p['min_track_all']}mm, Vias={p['via_count']} sizes={p['via_sizes']}, GND vias={p['via_by_net'].get('GND', 0)}")
        for z in p["zones"]:
            print(f"    Zone net={z['net']!r:6s} layers={z['layers']} keepout={z['keepout']} connect_pads={z['connect_pads']} island_rm={z['island_removal_mode']} bbox={z['cad_bbox']}")
        print(f"  [{lbl}] Power & Motor track width audit:")
        for net_name in ["+VBAT_IN", "+VBAT", "+5V_ACT", "+5V_LOGIC", "+5V_BOARD", "+3V3_LOGIC", "MOT_L_A", "MOT_L_B", "MOT_R_A", "MOT_R_B"]:
            st = p["seg_stats"].get(net_name)
            if st:
                print(f"    {net_name:11s}: segs={st['count']:3d}, min_w={st['min_w']:.2f}, max_w={st['max_w']:.2f}, total={st['total_len']:6.2f}mm, narrow={st['narrow_cnt']:2d} segs ({st['narrow_len']:5.2f}mm), vias={p['via_by_net'].get(net_name, 0)}")

    print("\n" + "=" * 88)
    print("5. BOTTOM-SIDE (B.Cu) 3D COLLISION PRE-CHECK vs cad/dimensions.json")
    print("=" * 88)
    for lbl, p in [("pcb/v1/", p_pcb), ("pcb/v2/", p_agy)]:
        print(f"[{lbl}]")
        hits = check_bottom_collisions(p["fps"], dims)
        if not hits:
            print("  No esp_rear_ledge / DRV8833 / standoff center collisions detected.")
        else:
            for h in hits:
                print(h)

    print("\n" + "=" * 88)
    print("6. REAR PORTS FROM cad/dimensions.json (for alignment reference)")
    print("=" * 88)
    e = dims["components"]["esp32s3_cam_board"]
    eb = dims["layout"]["esp32_board"]
    for uy in e["usb_c"]["y_centers"]:
        print(f"  ESP32 USB-C : Y={eb['y_center']+uy:+6.2f} mm, Z={eb['pcb_bottom_z']+e['pcb_t']+e['usb_c']['H']/2:5.2f} mm, X_front={eb['pcb_rear_x']-e['usb_c']['overhang']:6.2f} mm")
    tp = dims["components"]["tp4056_typec"]
    lt = dims["layout"]["tp4056"]
    print(f"  TP4056 USB-C: Y={lt['center'][1]:+6.2f} mm, Z={lt['center'][2]-tp['H']/2+tp['pcb_t']+tp['usb_c']['H']/2:5.2f} mm, X_front={lt['center'][0]-tp['L']/2-tp['usb_c']['overhang']:6.2f} mm")
    sw = dims["body"]["switch"]
    print(f"  Switch slot : Y={sw['center_yz'][0]:+6.2f} mm, Z={sw['center_yz'][1]:5.2f} mm, slot={sw['slot']}")


if __name__ == "__main__":
    main()
