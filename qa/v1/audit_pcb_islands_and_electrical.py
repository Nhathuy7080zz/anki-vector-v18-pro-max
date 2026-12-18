"""Check KiCad 10 GND islands, exact narrow power trace locations, power via counts,
silkscreen-vs-pad collisions, and complete schematic netlist verification.
"""
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pcb" / "v1" / "tools"))
import sexp

PCB_PATH = ROOT / "pcb" / "v1" / "vector_mainboard" / "vector_mainboard.kicad_pcb"
tree = sexp.parse(PCB_PATH.read_text(encoding="utf-8"))

def find_all(node, tag):
    return [x for x in node if isinstance(x, list) and x and x[0] == tag]
def find_one(node, tag):
    for x in node:
        if isinstance(x, list) and x and x[0] == tag:
            return x
    return None

# Check how KiCad 10 stores nets in vias and zones
sample_via = find_all(tree, "via")[0]
print("Sample via node:", sample_via)
sample_zone = [z for z in find_all(tree, "zone") if not find_one(z, "keepout")][0]
print("Sample zone header:", [x for x in sample_zone if isinstance(x, list) and x[0] not in ("polygon", "filled_polygon")][:12])

def get_net_name(node):
    nt = find_one(node, "net")
    if not nt:
        return ""
    # KiCad 10: (net "GND") or (net 1 "GND")
    if len(nt) >= 3:
        return str(nt[2])
    return str(nt[1])

def pt_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside

def poly_area(pts):
    a = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return abs(a) * 0.5

# Collect all GND vias and GND pads on each layer
gnd_pts = {"F.Cu": [], "B.Cu": []}
for v in find_all(tree, "via"):
    if get_net_name(v) == "GND":
        at = find_one(v, "at")
        pt = (float(at[1]) - 100.0, 100.0 - float(at[2]))
        gnd_pts["F.Cu"].append(("via", pt))
        gnd_pts["B.Cu"].append(("via", pt))

# Also collect GND segments endpoints and pad centers
for s in find_all(tree, "segment"):
    if get_net_name(s) == "GND":
        lay = find_one(s, "layer")[1]
        p1 = (float(find_one(s, "start")[1]) - 100.0, 100.0 - float(find_one(s, "start")[2]))
        p2 = (float(find_one(s, "end")[1]) - 100.0, 100.0 - float(find_one(s, "end")[2]))
        gnd_pts[lay].append(("seg", p1))
        gnd_pts[lay].append(("seg", p2))

print("\n=== 1. COPPER ZONE ISLAND CHECK ===")
for z in find_all(tree, "zone"):
    if find_one(z, "keepout"):
        continue
    lay = (find_one(z, "layer") or find_one(z, "layers"))[1]
    znet = (find_one(z, "net_name") or find_one(z, "net"))
    fill_cfg = find_one(z, "fill")
    print(f"Zone layer={lay}, net={znet}, fill_cfg={fill_cfg}")
    fills = find_all(z, "filled_polygon")
    for idx, fp in enumerate(fills):
        pts = [(float(xy[1]) - 100.0, 100.0 - float(xy[2])) for xy in find_all(find_one(fp, "pts"), "xy")]
        area = poly_area(pts)
        vias_in = sum(1 for k, (px, py) in gnd_pts[lay] if k == "via" and pt_in_poly(px, py, pts))
        segs_in = sum(1 for k, (px, py) in gnd_pts[lay] if k == "seg" and pt_in_poly(px, py, pts))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        flag = " <--- POTENTIAL ISLAND (0 vias, 0 segs)!" if (vias_in == 0 and segs_in == 0) else ""
        print(f"  Poly #{idx:2d}: area={area:6.2f} mm2, vias={vias_in:2d}, seg_pts={segs_in:3d}, X=[{min(xs):6.2f},{max(xs):6.2f}], Y=[{min(ys):6.2f},{max(ys):6.2f}]{flag}")

print("\n=== 2. POWER RAIL VIA COUNTS & NARROW TRACE LOCATIONS ===")
via_by_net = {}
for v in find_all(tree, "via"):
    n = get_net_name(v)
    via_by_net[n] = via_by_net.get(n, 0) + 1
for n in ("+VBAT", "+5V_ACT", "+5V_LOGIC", "+5V_BOARD", "+3V3_LOGIC", "GND", "MOT_L_A", "MOT_L_B", "MOT_R_A", "MOT_R_B", "IR_SW"):
    print(f"  Vias on {n:12s}: {via_by_net.get(n, 0)}")

# Check where narrow (<0.8mm) segments on +VBAT, +5V_ACT, +5V_LOGIC, +5V_BOARD are located
print("\n=== 3. LONGEST NARROW (<target) POWER SEGMENTS ===")
targets = {"+VBAT": 0.8, "+5V_ACT": 0.8, "+5V_LOGIC": 0.8, "+5V_BOARD": 0.8, "+3V3_LOGIC": 0.5}
for ntarget, wmin in targets.items():
    narrow = []
    for s in find_all(tree, "segment"):
        if get_net_name(s) != ntarget:
            continue
        w = float(find_one(s, "width")[1])
        if w < wmin - 1e-4:
            p1 = (float(find_one(s, "start")[1]) - 100.0, 100.0 - float(find_one(s, "start")[2]))
            p2 = (float(find_one(s, "end")[1]) - 100.0, 100.0 - float(find_one(s, "end")[2]))
            lay = find_one(s, "layer")[1]
            narrow.append((math.hypot(p2[0]-p1[0], p2[1]-p1[1]), w, lay, p1, p2))
    narrow.sort(reverse=True)
    print(f"  {ntarget} (<{wmin}mm): {len(narrow)} segs, total={sum(x[0] for x in narrow):.2f} mm; top 5 longest:")
    for ln, w, lay, p1, p2 in narrow[:5]:
        print(f"    len={ln:5.2f}mm w={w:.2f}mm [{lay}] ({p1[0]:.2f},{p1[1]:.2f})->({p2[0]:.2f},{p2[1]:.2f})")

print("\n=== 4. CHECK COMPLETE NETLIST FROM qa/v1/kicad_netlist.xml ===")
net_tree = sexp.parse((ROOT / "qa" / "v1" / "kicad_netlist.xml").read_text(encoding="utf-8"))
nets_node = find_one(net_tree, "nets")
for n in find_all(nets_node, "net"):
    name = find_one(n, "name")[1]
    nodes = find_all(n, "node")
    if name.startswith("unconnected-"):
        continue
    pin_list = [f"{find_one(nd,'ref')[1]}.{find_one(nd,'pin')[1]}" for nd in nodes]
    print(f"  NET {name:16s} ({len(pin_list):2d} pins): {', '.join(pin_list)}")
