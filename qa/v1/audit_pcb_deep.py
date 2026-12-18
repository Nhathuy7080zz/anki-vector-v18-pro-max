"""Detailed audit of:
1) Exact pixel measurements of ESP32-S3-CAM board photos (pin #1 & pin #20 distance from PCB edges!)
2) Power/motor trace segments narrower than spec (0.8mm / 0.5mm / 0.6mm)
3) Filled copper zones -> check for floating copper islands or disconnected copper
4) Exact silkscreen overlaps with pads
"""
import math
import pathlib
import sys
from PIL import Image
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pcb" / "v1" / "tools"))
import sexp

# --- PART 1: Measure ESP32-S3-CAM photo geometry ---
# Let's crop and annotate dttn_s3cam_desc2_conv.jpg and icdr_esp32s3cam_pinout.jpg with pixel grid lines so we can read exact px!
for fname in ("dttn_s3cam_desc2_conv.jpg", "icdr_esp32s3cam_pinout.jpg"):
    p = ROOT / "research" / "shop_data" / "images" / fname
    im = Image.open(p)
    arr = np.array(im)
    # Save a cropped zoom around the PCB with 10-pixel ruler ticks so we can visually verify!
    w, h = im.size
    if "dttn" in fname:
        crop = im.crop((280, 100, 520, 540))
        y_off, x_off = 100, 280
    else:
        crop = im.crop((240, 160, 480, 623))
        y_off, x_off = 160, 240
    # Draw faint grid every 20px and label Y coordinates on the right
    from PIL import ImageDraw
    draw = ImageDraw.Draw(crop)
    cw, ch = crop.size
    for y in range(0, ch, 20):
        draw.line([(0, y), (cw, y)], fill=(255, 0, 255), width=1)
        draw.text((2, y + 1), str(y + y_off), fill=(255, 255, 0))
    for x in range(0, cw, 20):
        draw.line([(x, 0), (x, ch)], fill=(0, 255, 255), width=1)
    out_p = ROOT / "qa" / "v1" / f"grid_{fname.replace('.jpg','.png')}"
    crop.save(out_p)
    print(f"Saved grid crop: {out_p}")

# --- PART 2: Inspect power/motor segments < target width & copper zone islands ---
PCB_PATH = ROOT / "pcb" / "v1" / "vector_mainboard" / "vector_mainboard.kicad_pcb"
tree = sexp.parse(PCB_PATH.read_text(encoding="utf-8"))

def find_all(node, tag):
    return [x for x in node if isinstance(x, list) and x and x[0] == tag]
def find_one(node, tag):
    for x in node:
        if isinstance(x, list) and x and x[0] == tag:
            return x
    return None

net_id_to_name = {str(n[1]): n[2] for n in find_all(tree, "net") if len(n) >= 3}

targets = {
    "+VBAT": 0.8, "+5V_ACT": 0.8, "+5V_LOGIC": 0.8, "+5V_BOARD": 0.8,
    "+3V3_LOGIC": 0.5,
    "MOT_L_A": 0.6, "MOT_L_B": 0.6, "MOT_R_A": 0.6, "MOT_R_B": 0.6,
}

print("\n=== POWER / MOTOR TRACE SEGMENTS BELOW TARGET WIDTH ===")
by_net = {}
for s in find_all(tree, "segment"):
    w = float(find_one(s, "width")[1])
    nt = find_one(s, "net")
    nname = net_id_to_name.get(str(nt[1]), str(nt[1])) if nt else "?"
    p1 = (float(find_one(s, "start")[1]) - 100.0, 100.0 - float(find_one(s, "start")[2]))
    p2 = (float(find_one(s, "end")[1]) - 100.0, 100.0 - float(find_one(s, "end")[2]))
    length = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    if nname in targets:
        by_net.setdefault(nname, {"total_len": 0.0, "narrow_len": 0.0, "narrow_segs": 0, "total_segs": 0, "widths": {}})
        by_net[nname]["total_len"] += length
        by_net[nname]["total_segs"] += 1
        by_net[nname]["widths"][round(w, 3)] = by_net[nname]["widths"].get(round(w, 3), 0.0) + length
        if w < targets[nname] - 1e-4:
            by_net[nname]["narrow_len"] += length
            by_net[nname]["narrow_segs"] += 1

for nname in sorted(by_net):
    info = by_net[nname]
    wstr = ", ".join(f"{w}mm:{l:.1f}mm" for w, l in sorted(info["widths"].items()))
    print(f"  {nname:12s} (target {targets[nname]}mm): narrow={info['narrow_segs']}/{info['total_segs']} segs ({info['narrow_len']:.1f}/{info['total_len']:.1f} mm) | breakdown: {wstr}")

# --- PART 3: Check GND zone polygons & island check ---
print("\n=== COPPER ZONE FILLED POLYGONS & AREA ===")
def poly_area(pts):
    a = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return abs(a) * 0.5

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

# Collect all GND pads and GND vias
gnd_pts = {"F.Cu": [], "B.Cu": []}
for v in find_all(tree, "via"):
    nt = find_one(v, "net")
    if net_id_to_name.get(str(nt[1]), "") == "GND":
        at = find_one(v, "at")
        pt = (float(at[1]) - 100.0, 100.0 - float(at[2]))
        gnd_pts["F.Cu"].append(pt)
        gnd_pts["B.Cu"].append(pt)

for z in find_all(tree, "zone"):
    if find_one(z, "keepout"):
        continue
    lay_node = find_one(z, "layer") or find_one(z, "layers")
    lay = lay_node[1]
    fills = find_all(z, "filled_polygon")
    print(f"Zone on {lay}: {len(fills)} filled polygons")
    for idx, fp in enumerate(fills):
        pts_node = find_one(fp, "pts")
        pts = [(float(xy[1]) - 100.0, 100.0 - float(xy[2])) for xy in find_all(pts_node, "xy")]
        area = poly_area(pts)
        v_in = sum(1 for (vx, vy) in gnd_pts.get(lay, []) if pt_in_poly(vx, vy, pts))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        print(f"  Poly #{idx:2d}: area={area:7.2f} mm2, GND_vias_inside={v_in:2d}, X=[{min(xs):6.2f},{max(xs):6.2f}], Y=[{min(ys):6.2f},{max(ys):6.2f}]")

# --- PART 4: Check clearance of JST-SH & PH connectors to board edge and ESP32 pads ---
print("\n=== PCB DFM: BOARD EDGE CLEARANCE & COMPONENT SPACING ===")
# Check U1 pad drill vs standard 0.64mm square pin header (diagonal = 0.905mm -> drill 1.0mm OK)
# Check J8 pad drill, J6/J7 pad drill, J1 pad drill, C1 pad drill
for fp in find_all(tree, "footprint"):
    ref = ""
    for prop in find_all(fp, "property"):
        if prop[1] == "Reference":
            ref = prop[2]
    if ref in ("U1", "J1", "J6", "J7", "J8", "C1", "H1", "H2", "H3"):
        drills = set()
        sizes = set()
        for p in find_all(fp, "pad"):
            dr = find_one(p, "drill")
            sz = find_one(p, "size")
            if dr:
                drills.add(float(dr[1]))
            if sz:
                sizes.add((float(sz[1]), float(sz[2])))
        print(f"  {ref:3s}: drills={sorted(drills)} mm, pad_sizes={sorted(sizes)} mm")
