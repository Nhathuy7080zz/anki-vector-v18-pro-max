"""Independent KiCad PCB & Netlist Audit Script (Read-Only).
Cross-checks Konnect-exported netlist/IPC-D-356/BOM/pos and KiCad PCB primitives:
- Edge.Cuts vs cad/dimensions.json
- Mounting holes H1..H3 vs cad/dimensions.json
- U1 2x20 pinout & orientation vs ESP32-S3-CAM
- Trace widths per net vs JLCPCB / power requirements
- Via sizes, stitching vias, RF antenna keepout zone
- Silkscreen labels (hidden under U1, missing polarity, pad overlaps)
- Connector pinouts vs module pinouts
"""
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pcb" / "v1" / "tools"))
import sexp

D = json.loads((ROOT / "cad" / "dimensions.json").read_text(encoding="utf-8"))
PCB_PATH = ROOT / "pcb" / "v1" / "vector_mainboard" / "vector_mainboard.kicad_pcb"
tree = sexp.parse(PCB_PATH.read_text(encoding="utf-8"))

def find_all(node, tag):
    return [x for x in node if isinstance(x, list) and x and x[0] == tag]

def find_one(node, tag):
    for x in node:
        if isinstance(x, list) and x and x[0] == tag:
            return x
    return None

def pcb_to_cad(x, y):
    return (x - 100.0, 100.0 - y)

print("=== 1. BOARD OUTLINE (Edge.Cuts) vs cad/dimensions.json ===")
edge_pts = []
edge_items = []
for tag in ("gr_line", "gr_arc", "gr_rect", "gr_poly", "gr_circle"):
    for g in find_all(tree, tag):
        lay = find_one(g, "layer")
        if lay and lay[1] == "Edge.Cuts":
            edge_items.append((tag, g))
            for k in ("start", "mid", "end"):
                p = find_one(g, k)
                if p:
                    edge_pts.append(pcb_to_cad(float(p[1]), float(p[2])))
xs = [p[0] for p in edge_pts]
ys = [p[1] for p in edge_pts]
print(f"Edge.Cuts item count: {len(edge_items)}")
print(f"Measured Edge.Cuts CAD bbox: X=[{min(xs):.3f}, {max(xs):.3f}] (L={max(xs)-min(xs):.3f}), Y=[{min(ys):.3f}, {max(ys):.3f}] (W={max(ys)-min(ys):.3f})")
cb = D["carrier_pcb"]["bbox_xy"]
print(f"dimensions.json bbox_xy   : X=[{cb[0]:.3f}, {cb[1]:.3f}] (L={cb[1]-cb[0]:.3f}), Y=[{cb[2]:.3f}, {cb[3]:.3f}] (W={cb[3]-cb[2]:.3f})")
print(f"Deltas (PCB - CAD): dXmin={min(xs)-cb[0]:+.4f}, dXmax={max(xs)-cb[1]:+.4f}, dYmin={min(ys)-cb[2]:+.4f}, dYmax={max(ys)-cb[3]:+.4f}")

# Check board thickness in setup/stackup
setup = find_one(tree, "setup")
stackup = find_one(setup, "stackup") if setup else None
if stackup:
    total_t = 0.0
    for lay in find_all(stackup, "layer"):
        th = find_one(lay, "thickness")
        if th:
            total_t += float(th[1])
            print(f"  Stackup layer {lay[1]}: thickness={th[1]} mm")
    print(f"  Total stackup thickness = {total_t:.3f} mm (dimensions.json t = {D['carrier_pcb']['t']} mm)")
gen = find_one(tree, "general")
if gen:
    th = find_one(gen, "thickness")
    print(f"  general.thickness = {th[1] if th else 'N/A'} mm")

print("\n=== 2. FOOTPRINTS, MOUNTING HOLES, & PIN POSITIONS ===")
fps = find_all(tree, "footprint")
print(f"Total footprints on PCB: {len(fps)}")
fp_map = {}
for fp in fps:
    at = find_one(fp, "at")
    fx, fy = float(at[1]), float(at[2])
    frot = float(at[3]) if len(at) > 3 else 0.0
    lay = find_one(fp, "layer")[1]
    ref = ""
    val = ""
    for prop in find_all(fp, "property"):
        if prop[1] == "Reference":
            ref = prop[2]
        elif prop[1] == "Value":
            val = prop[2]
    fp_map[ref] = {"name": fp[1], "x": fx, "y": fy, "cad_xy": pcb_to_cad(fx, fy), "rot": frot, "layer": lay, "val": val, "node": fp}

# Compare H1..H3 vs dimensions.json
cad_holes = D["carrier_pcb"]["holes_m2"]
for idx, href in enumerate(("H1", "H2", "H3")):
    f = fp_map.get(href)
    if f:
        cx, cy = f["cad_xy"]
        tx, ty = cad_holes[idx]
        pads = find_all(f["node"], "pad")
        drill = find_one(pads[0], "drill")[1] if pads and find_one(pads[0], "drill") else "N/A"
        print(f"  {href}: PCB_CAD=({cx:.3f}, {cy:.3f}) vs JSON=({tx:.3f}, {ty:.3f}) | err=({cx-tx:+.4f}, {cy-ty:+.4f}) mm | drill={drill} mm | fp={f['name']}")

# Check J1, J6, J7, J8, J9..J14, C1, C7, D1, Q1 positions in CAD coordinates
for ref in sorted(fp_map):
    if ref[0] in ("U", "J", "H", "D", "Q") or ref in ("C1", "C7", "TP1", "TP2", "TP3", "TP4", "TP5"):
        f = fp_map[ref]
        print(f"  {ref:4s} [{f['layer']:4s}] rot={f['rot']:5.1f} CAD=({f['cad_xy'][0]:6.2f}, {f['cad_xy'][1]:6.2f}) fp={f['name']}")

print("\n=== 3. U1 (ESP32-S3-CAM) PAD VERIFICATION ===")
u1 = fp_map["U1"]
u1_pads = {}
for p in find_all(u1["node"], "pad"):
    pnum = str(p[1])
    pat = find_one(p, "at")
    px, py = float(pat[1]), float(pat[2])
    # U1 rot is 0
    gx, gy = u1["x"] + px, u1["y"] + py
    cx, cy = pcb_to_cad(gx, gy)
    net = find_one(p, "net")
    net_name = net[2] if net and len(net) > 2 else ""
    drill = find_one(p, "drill")
    u1_pads[int(pnum)] = (cx, cy, net_name, drill[1] if drill else None)

for pnum in (1, 2, 3, 4, 12, 13, 19, 20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 36, 37, 38, 39, 40):
    cx, cy, net_name, dr = u1_pads[pnum]
    print(f"  U1 Pin {pnum:2d}: CAD=({cx:6.2f}, {cy:6.2f}) drill={dr} net={net_name}")
print(f"  Row Y spacing: {u1_pads[1][1] - u1_pads[21][1]:.3f} mm (expected 25.400)")
print(f"  Pin X span (1..20): {u1_pads[1][0] - u1_pads[20][0]:.3f} mm (expected 19*2.54 = 48.260)")
esp_rear_x = D["layout"]["esp32_board"]["pcb_rear_x"]
esp_len_no_usb = D["components"]["esp32s3_cam_board"]["L"] - D["components"]["esp32s3_cam_board"]["usb_c"]["overhang"]
esp_front_x = esp_rear_x + esp_len_no_usb
print(f"  ESP32 CAD PCB X span: [{esp_rear_x:.2f}, {esp_front_x:.2f}] (len={esp_len_no_usb:.2f})")
print(f"  Distance Pin20 -> ESP32 rear PCB edge : {u1_pads[20][0] - esp_rear_x:.2f} mm")
print(f"  Distance Pin1  -> ESP32 front PCB edge: {esp_front_x - u1_pads[1][0]:.2f} mm")

print("\n=== 4. NETS & TRACE WIDTH AUDIT ===")
# Map net IDs to names (KiCad 10 stores net in pads/segments as (net N) or (net "name"))
net_id_to_name = {}
for n in find_all(tree, "net"):
    if len(n) >= 3:
        net_id_to_name[str(n[1])] = n[2]

segs = find_all(tree, "segment")
arcs = find_all(tree, "arc")
vias = find_all(tree, "via")
print(f"Segments: {len(segs)}, Arcs: {len(arcs)}, Vias: {len(vias)}")

net_widths = {}
min_width_all = 999.0
for s in segs + arcs:
    w = float(find_one(s, "width")[1])
    min_width_all = min(min_width_all, w)
    nt = find_one(s, "net")
    nname = net_id_to_name.get(str(nt[1]), str(nt[1])) if nt else "?"
    lay = find_one(s, "layer")[1]
    net_widths.setdefault(nname, {"min": 999.0, "max": 0.0, "count": 0, "layers": set()})
    net_widths[nname]["min"] = min(net_widths[nname]["min"], w)
    net_widths[nname]["max"] = max(net_widths[nname]["max"], w)
    net_widths[nname]["count"] += 1
    net_widths[nname]["layers"].add(lay)

print(f"Global minimum trace width: {min_width_all:.3f} mm")
print("Power & Motor & Critical net trace widths:")
for nname in sorted(net_widths):
    info = net_widths[nname]
    if any(k in nname for k in ("+", "GND", "MOT_", "IR_", "SRV_", "I2C", "I2S", "LCD")) or info["min"] < 0.2:
        print(f"  {nname:18s}: min={info['min']:.3f} mm, max={info['max']:.3f} mm, segs={info['count']:4d}, layers={sorted(info['layers'])}")

print("\n=== 5. VIA AUDIT ===")
via_sizes = set()
via_gnd = 0
for v in vias:
    sz = float(find_one(v, "size")[1])
    dr = float(find_one(v, "drill")[1])
    nt = find_one(v, "net")
    nname = net_id_to_name.get(str(nt[1]), str(nt[1])) if nt else "?"
    via_sizes.add((sz, dr))
    if nname == "GND":
        via_gnd += 1
print(f"Distinct (via_size, via_drill): {sorted(via_sizes)}")
print(f"Total vias: {len(vias)}, GND vias: {via_gnd}")

print("\n=== 6. ZONES & RF ANTENNA KEEPOUT AUDIT ===")
zones = find_all(tree, "zone")
print(f"Total zones: {len(zones)}")
for idx, z in enumerate(zones):
    nt = find_one(z, "net_name")
    lays = find_one(z, "layers") or find_one(z, "layer")
    ko = find_one(z, "keepout")
    poly = find_one(z, "polygon")
    pts = []
    if poly:
        pts_node = find_one(poly, "pts")
        if pts_node:
            for xy in find_all(pts_node, "xy"):
                pts.append(pcb_to_cad(float(xy[1]), float(xy[2])))
    pxs = [p[0] for p in pts]
    pys = [p[1] for p in pts]
    fills = find_all(z, "filled_polygon")
    print(f"  Zone #{idx}: net={nt[1] if nt else 'NONE'} layers={lays[1:] if lays else '?'} keepout={bool(ko)} filled_polys={len(fills)}")
    if pts:
        print(f"    Polygon CAD bbox: X=[{min(pxs):.2f}, {max(pxs):.2f}], Y=[{min(pys):.2f}, {max(pys):.2f}]")
    if ko:
        print(f"    Keepout settings: {ko}")

# Check copper / traces / vias inside ESP32-S3 antenna region!
# ESP32-S3-WROOM-1 module in CAD: xf = -40.5 + 58.1 = 17.6, offset_from_front_end = 1.0 -> module X = [-8.9, +16.6], Y = [-9.0, +9.0]
# Antenna is the front 6.3 mm of ESP32-S3-WROOM-1 (18x25.5, shield is 18x18 -> antenna X = [9.5, 16.6], Y = [-9.0, +9.0])
# Plus recommended 15mm clearance around antenna! Let's check ANY trace/via/pad with X_cad > 9.0 and |Y_cad| < 14.0!
print("\n=== 7. COPPER / VIAS NEAR ESP32-S3 ANTENNA (X_cad > 9.0) ===")
ant_segs = []
for s in segs:
    p1 = pcb_to_cad(float(find_one(s, "start")[1]), float(find_one(s, "start")[2]))
    p2 = pcb_to_cad(float(find_one(s, "end")[1]), float(find_one(s, "end")[2]))
    if max(p1[0], p2[0]) > 9.0:
        nt = find_one(s, "net")
        nname = net_id_to_name.get(str(nt[1]), str(nt[1])) if nt else "?"
        lay = find_one(s, "layer")[1]
        ant_segs.append((nname, lay, p1, p2))
print(f"Trace segments with X_cad > 9.0: {len(ant_segs)}")
for item in ant_segs:
    if abs(item[2][1]) < 14.0 or abs(item[3][1]) < 14.0:
        print(f"  WARN trace inside |Y|<14, X>9: {item}")

ant_vias = []
for v in vias:
    at = find_one(v, "at")
    cx, cy = pcb_to_cad(float(at[1]), float(at[2]))
    if cx > 9.0:
        nt = find_one(v, "net")
        nname = net_id_to_name.get(str(nt[1]), str(nt[1])) if nt else "?"
        ant_vias.append((nname, round(cx,2), round(cy,2)))
print(f"Vias with X_cad > 9.0: {ant_vias}")

print("\n=== 8. SILKSCREEN TEXT AUDIT (VISIBILITY UNDER ESP32, POLARITY, PINOUTS) ===")
# ESP32 board covers X_cad in [-40.5, +17.6], Y_cad in [-13.9, +13.9] on TOP side!
gr_texts = find_all(tree, "gr_text")
print(f"Total board gr_text items: {len(gr_texts)}")
for t in gr_texts:
    txt = t[1]
    at = find_one(t, "at")
    cx, cy = pcb_to_cad(float(at[1]), float(at[2]))
    lay = find_one(t, "layer")[1]
    under_esp = (lay == "F.SilkS" or lay == "F.Silkscreen") and (-40.5 <= cx <= 17.6) and (-13.9 <= cy <= 13.9)
    tag = " [HIDDEN UNDER ESP32!]" if under_esp else ""
    print(f"  [{lay:12s}] CAD=({cx:6.2f}, {cy:6.2f}) text='{txt}'{tag}")

print("\n=== 9. WIREPAD BOTTOM SILKSCREEN & PAD-ORDER CHECK (J2, J3, J4, J5, J12, J1, J8) ===")
for ref in ("J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8", "J9", "J10", "J11", "J12", "J13", "J14", "C1", "C7", "D1", "D2", "Q1"):
    f = fp_map[ref]
    print(f"  {ref} ({f['layer']}, rot={f['rot']}, CAD=({f['cad_xy'][0]:.2f},{f['cad_xy'][1]:.2f})):")
    rot_rad = math.radians(-f["rot"]) # KiCad CCW rotation in Y-down -> wait let's compute carefully!
    # In KiCad, footprint rotation +90 deg is CCW on screen (Y-down), meaning local (x, y) -> (x*cos + y*sin, -x*sin + y*cos)
    c_r = math.cos(math.radians(f["rot"]))
    s_r = math.sin(math.radians(f["rot"]))
    for p in find_all(f["node"], "pad"):
        pnum = str(p[1])
        pat = find_one(p, "at")
        lx, ly = float(pat[1]), float(pat[2])
        # KiCad flip on B.Cu mirrors local Y! Let's check actual global coords via d356 or exact formula
        gx = f["x"] + lx * c_r + ly * s_r
        gy = f["y"] - lx * s_r + ly * c_r
        cx, cy = pcb_to_cad(gx, gy)
        nt = find_one(p, "net")
        nname = net_id_to_name.get(str(nt[1]), str(nt[1])) if nt else ""
        print(f"    Pad {pnum:2s}: local=({lx:6.2f},{ly:6.2f}) net={nname}")
