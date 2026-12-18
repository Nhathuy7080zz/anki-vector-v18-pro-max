"""Precise same-side check for F.Cu Poly #2 GND island and Silkscreen-on-Pad collisions."""
import math
import pathlib
import re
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

def dist_pt_poly(x, y, poly):
    if pt_in_poly(x, y, poly):
        return 0.0
    md = 1e9
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (l2 + 1e-12)))
        d = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
        if d < md:
            md = d
    return md

# Parse d356 accurately using regex for A00 (THT), A01 (F.Cu), A02 (B.Cu)
pads = []
for line in (ROOT / "qa" / "v1" / "kicad_pcb.d356").read_text(encoding="utf-8").splitlines():
    if line.startswith(("317", "327")):
        net = line[3:17].strip()
        ref = line[20:26].strip()
        if ref == "VIA":
            continue
        pin = line[27:31].strip()
        m = re.search(r"(A0[012])X([+-]\d{6})Y([+-]\d{6})X(\d{4})Y(\d{4})", line)
        if m:
            lc = m.group(1)
            px = int(m.group(2)) * 0.00254
            py = int(m.group(3)) * 0.00254
            sx = int(m.group(4)) * 0.00254
            sy = int(m.group(5)) * 0.00254
            if sy == 0:
                sy = sx
            pads.append((net, ref, pin, px, py, sx, sy, lc))

print(f"Parsed {len(pads)} component pads from IPC-D-356.")

# Check F.Cu Poly #2 against ALL GND pads (A00 and A01)
for z in find_all(tree, "zone"):
    if find_one(z, "keepout"):
        continue
    lay = (find_one(z, "layer") or find_one(z, "layers"))[1]
    if lay != "F.Cu":
        continue
    fp = find_all(z, "filled_polygon")[2]
    pts = [(float(xy[1]) - 100.0, 100.0 - float(xy[2])) for xy in find_all(find_one(fp, "pts"), "xy")]
    print("F.Cu Poly #2 nearest GND pads (A00/A01):")
    for net, ref, pin, px, py, sx, sy, lc in pads:
        if net == "GND" and lc in ("A00", "A01"):
            d = dist_pt_poly(px, py, pts)
            if d < 5.0:
                print(f"  {ref}.{pin} [{lc}] at ({px:.2f},{py:.2f}) pad_r={sx/2:.2f} -> dist to poly={d:.3f} mm (edge gap={d - sx/2:.3f} mm)")

# Check SAME-SIDE silkscreen text vs pads
print("\n=== SAME-SIDE SILKSCREEN TEXT vs PAD COLLISIONS ===")
hits = 0
for t in find_all(tree, "gr_text"):
    txt = t[1]
    at = find_one(t, "at")
    tx, ty = float(at[1]) - 100.0, 100.0 - float(at[2])
    lay = find_one(t, "layer")[1]
    eff = find_one(t, "effects")
    font = find_one(eff, "font") if eff else None
    sz = find_one(font, "size") if font else None
    fh = float(sz[2]) if sz else 1.0
    fw = float(sz[1]) if sz else 1.0
    half_w = len(txt) * fw * 0.45
    half_h = fh * 0.55
    for net, ref, pin, px, py, sx, sy, lc in pads:
        if lay.startswith("F.") and lc == "A02":
            continue
        if lay.startswith("B.") and lc == "A01":
            continue
        # Check bbox overlap between text bbox and pad bbox
        if abs(tx - px) < (half_w + sx / 2) and abs(ty - py) < (half_h + sy / 2):
            hits += 1
            print(f"  OVERLAP: [{lay}] '{txt}' at ({tx:.2f},{ty:.2f}) [w={2*half_w:.1f},h={2*half_h:.1f}] vs {ref}.{pin} [{lc}] at ({px:.2f},{py:.2f})")
print(f"Total same-side silkscreen-pad overlaps: {hits}")
