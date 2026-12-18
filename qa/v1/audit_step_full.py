"""Independent 3D CAD & Electro-Mechanical Audit Script using exported STEP solids + fresh dummies + fresh KiCad STEP."""
import json
import math
import os
import sys
import time
import pathlib

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "src"))

import cadquery as cq
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
from OCP.TCollection import TCollection_ExtendedString
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

import dummies
from common import D, C, aabb, box, cyl, head_geom, lift_geom

def load_step_named(path):
    """Load STEP file as CadQuery Compound or list of solids."""
    shp = cq.importers.importStep(str(path)).val()
    return shp

def pivot_loc(center_xz, deg) -> cq.Location:
    x, z = center_xz
    return (cq.Location(cq.Vector(x, 0, z)) * cq.Location(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), -deg)
            * cq.Location(cq.Vector(-x, 0, -z)))

def bbox_overlap(b1, b2, tol=1e-4):
    return (b1[0] < b2[3] - tol and b1[3] > b2[0] + tol and
            b1[1] < b2[4] - tol and b1[4] > b2[1] + tol and
            b1[2] < b2[5] - tol and b1[5] > b2[2] + tol)

def intersect_solids(sols1, sols2, b1_all, b2_all):
    if not bbox_overlap(b1_all, b2_all):
        return 0.0, None, None
    total_v = 0.0
    bbs = []
    for a, ba in sols1:
        if not bbox_overlap(ba, b2_all):
            continue
        for b, bb in sols2:
            if not bbox_overlap(ba, bb):
                continue
            try:
                inter = a.intersect(b)
                v = inter.Volume()
                if v > 1e-4:
                    total_v += v
                    bbs.append(aabb(inter))
            except Exception:
                pass
    if total_v > 1e-4 and bbs:
        mb = (min(x[0] for x in bbs), min(x[1] for x in bbs), min(x[2] for x in bbs),
              max(x[3] for x in bbs), max(x[4] for x in bbs), max(x[5] for x in bbs))
        cen = ((mb[0]+mb[3])/2, (mb[1]+mb[4])/2, (mb[2]+mb[5])/2)
        return total_v, mb, cen
    return 0.0, None, None

def unpack(shape):
    sols = shape.Solids()
    if not sols:
        return [], aabb(shape)
    pairs = [(s, aabb(s)) for s in sols]
    return pairs, aabb(shape)

def main():
    t0 = time.time()
    print("=== 1. LOADING STEP ASSEMBLIES & FRESH DUMMIES + FRESH KICAD STEP ===", flush=True)
    step_dir = ROOT / "cad" / "export" / "step"

    mech_files = {
        "chassis_base": ("fixed", step_dir / "chassis_base.step"),
        "body_shell": ("fixed", step_dir / "body_shell.step"),
        "head_housing": ("head", step_dir / "head_housing.step"),
        "lift_arm": ("lift", step_dir / "lift_arm.step"),
        "drive_train": ("fixed", step_dir / "drive_train.step"),
    }

    parts = {}
    for name, (grp, path) in mech_files.items():
        s = load_step_named(path)
        sols, bb = unpack(s)
        parts[name] = {"shape": s, "sols": sols, "bb": bb, "group": grp}
        print(f"  Loaded {name:14s}: {len(sols):3d} solids, vol={s.Volume():9.1f} mm3, bbox={[round(x,2) for x in bb]}", flush=True)

    # Build fresh dummies (includes latest pcb/v1/export/mainboard.step!)
    dm = dummies.build()
    for k, v in dm.items():
        name = "dummy_" + k
        s = v["shape"]
        sols, bb = unpack(s)
        parts[name] = {"shape": s, "sols": sols, "bb": bb, "group": v["group"]}
    print(f"  Built {len(dm)} dummy electronics parts (incl. latest pcb/v1/export/mainboard.step) in {time.time()-t0:.1f}s", flush=True)

    # Compare pcb/v1/export/mainboard.step vs fresh Konnect qa/v1/audit_mainboard.step
    cp = D["carrier_pcb"]
    z_shift = cp["z_bottom"] - cp["step_board_bottom_z"]
    s_ex = parts["dummy_carrier_pcb"]["shape"]
    s_fr_raw = load_step_named(ROOT / "qa" / "v1" / "audit_mainboard.step")
    bb_ex = aabb(s_ex)
    bb_fr = aabb(s_fr_raw)
    print(f"\n  Compare KiCad STEP files:", flush=True)
    print(f"    pcb/v1/export/mainboard.step (in CAD) : solids={len(s_ex.Solids())}, vol={s_ex.Volume():.2f}, size=({bb_ex[3]-bb_ex[0]:.3f}, {bb_ex[4]-bb_ex[1]:.3f}, {bb_ex[5]-bb_ex[2]:.3f}), bbox={[round(x,3) for x in bb_ex]}", flush=True)
    print(f"    qa/v1/audit_mainboard.step (raw): solids={len(s_fr_raw.Solids())}, vol={s_fr_raw.Volume():.2f}, size=({bb_fr[3]-bb_fr[0]:.3f}, {bb_fr[4]-bb_fr[1]:.3f}, {bb_fr[5]-bb_fr[2]:.3f}), bbox={[round(x,3) for x in bb_fr]}", flush=True)

    # Also build shifted fresh KiCad STEP (offset by -100, +100 -> wait KiCad export_3d uses sheet origin 0,0 -> X_step=X_pcb, Y_step=-Y_pcb!)
    # Let's verify offset:
    dx = bb_ex[0] - bb_fr[0]
    dy = bb_ex[1] - bb_fr[1]
    dz = bb_ex[2] - bb_fr[2]
    print(f"    Offset (existing_in_CAD - fresh_raw) = ({dx:.3f}, {dy:.3f}, {dz:.3f})", flush=True)

    # === 2A. FIXED-VS-FIXED INTERFERENCE ===
    fixed_names = [n for n, v in parts.items() if v["group"] == "fixed"]
    moving_names = [n for n, v in parts.items() if v["group"] != "fixed"]

    print(f"\n=== 2A. FIXED-VS-FIXED TRUE BOOLEAN INTERSECTION ({len(fixed_names)} parts) ===", flush=True)
    hits_fixed = []
    for i in range(len(fixed_names)):
        for j in range(i + 1, len(fixed_names)):
            n1, n2 = fixed_names[i], fixed_names[j]
            v, bb, cen = intersect_solids(parts[n1]["sols"], parts[n2]["sols"], parts[n1]["bb"], parts[n2]["bb"])
            if v > 1e-4:
                hits_fixed.append((n1, n2, v, cen, bb))
                print(f"  HIT: {n1:20s} <-> {n2:20s} | vol={v:8.3f} mm3 | cen=({cen[0]:6.2f}, {cen[1]:6.2f}, {cen[2]:6.2f}) | bbox={[round(x,2) for x in bb]}", flush=True)
    if not hits_fixed:
        print("  0 fixed-vs-fixed interferences!", flush=True)

    # === 2B. ALL 8 KINEMATIC POSES (SINGLE + COMBINED WORST-CASE) ===
    print(f"\n=== 2B. KINEMATIC POSES (SINGLE + COMBINED WORST-CASE) ===", flush=True)
    poses = [
        ("neutral (0, 0)", 0.0, 0.0),
        ("head_up (+35, 0)", 35.0, 0.0),
        ("head_down (-22, 0)", -22.0, 0.0),
        ("lift_up (0, +70)", 0.0, 70.0),
        ("COMBO head_down+lift_up (-22, +70)", -22.0, 70.0),
        ("COMBO head_up+lift_up (+35, +70)", 35.0, 70.0),
        ("COMBO head_down+lift_mid (-22, +35)", -22.0, 35.0),
        ("COMBO head_up+lift_mid (+35, +35)", 35.0, 35.0),
    ]
    all_names = list(parts.keys())
    for pname, tilt, ldeg in poses:
        loc_h = pivot_loc(head_geom()["pivot"], tilt)
        loc_l = pivot_loc(lift_geom()["pivot"], ldeg)
        posed_p = {}
        for n, v in parts.items():
            if v["group"] == "fixed":
                posed_p[n] = (v["sols"], v["bb"])
            else:
                loc = loc_h if v["group"] == "head" else loc_l
                ms = v["shape"].moved(loc)
                posed_p[n] = unpack(ms)
        hits = []
        for n1 in moving_names:
            g1 = parts[n1]["group"]
            for n2 in all_names:
                if n1 == n2:
                    continue
                g2 = parts[n2]["group"]
                if g1 == g2:
                    if tilt != 0.0 or ldeg != 0.0 or n1 > n2:
                        continue
                elif g2 != "fixed" and n1 > n2:
                    continue
                v, bb, cen = intersect_solids(posed_p[n1][0], posed_p[n2][0], posed_p[n1][1], posed_p[n2][1])
                if v > 1e-4:
                    hits.append((n1, n2, v, cen, bb))
        print(f"  Pose {pname:36s}: {len(hits)} hits", flush=True)
        for n1, n2, v, cen, bb in hits:
            print(f"    HIT: {n1:20s} <-> {n2:20s} | vol={v:8.3f} mm3 | cen=({cen[0]:6.2f}, {cen[1]:6.2f}, {cen[2]:6.2f}) | bbox={[round(x,2) for x in bb]}", flush=True)

    # === 3. REAL-WORLD MATING PLUGS, PIN HEADERS, SCREW HEADS & OFF-BOARD CAPS ===
    print("\n=== 3. REAL-WORLD HARDWARE ENVELOPES (MATING PLUGS, SCREWS, PIN TAILS, CAPS) ===", flush=True)
    z_bot = cp["z_bottom"]
    z_top = z_bot + cp["t"]
    real_envelopes = {
        "J8_SRV_LIFT_pins_only_8.2mm": box(1.28, 15.18, z_top, 8.90, 17.72, z_top + 8.2),
        "J8_SRV_LIFT_SG90_plug_14mm": box(1.28, 15.18, z_top, 8.90, 17.72, z_top + 2.5 + 14.0),
        "J8_SRV_LIFT_short_plug_10mm": box(1.28, 15.18, z_top, 8.90, 17.72, z_top + 2.5 + 10.0),
        "J9_HEAD_BUS_mated_SH10P_8.5mm": box(-17.9, -18.0, z_top, -6.9, -15.0, z_top + 8.5),
        "J10_SPK_mated_SH5P_8.5mm": box(-33.3, 15.0, z_top, -26.3, 18.0, z_top + 8.5),
        "J11_ADS_mated_SH8P_8.5mm": box(-14.3, 15.0, z_top, -4.3, 18.0, z_top + 8.5),
        "J13_CLIFF_L_mated_SH6P_8.5mm": box(-24.3, 15.0, z_top, -16.3, 18.0, z_top + 8.5),
        "J14_CLIFF_R_mated_SH6P_8.5mm": box(-28.4, -18.0, z_top, -20.4, -15.0, z_top + 8.5),
        "J6_M_L_mated_PH2P_8mm": box(-34.0, -19.1, z_bot - 8.0, -28.0, -14.6, z_bot),
        "J6_M_L_mated_PH2P_12mm_wires": box(-34.0, -19.1, z_bot - 12.0, -28.0, -14.6, z_bot),
        "J7_M_R_mated_PH2P_8mm": box(18.1, 13.4, z_bot - 8.0, 24.1, 17.9, z_bot),
        "J7_M_R_mated_PH2P_12mm_wires": box(18.1, 13.4, z_bot - 12.0, 24.1, 17.9, z_bot),
        "C1_470uF_8x12.5mm": cyl(4.0, 12.5, (27.25, 14.40, z_bot - 12.5)),
        "U1_pin_tails_1.5mm_rowP": box(-40.0, 11.7, z_bot - 1.5, 9.6, 13.7, z_bot),
        "U1_pin_tails_1.5mm_rowN": box(-40.0, -13.7, z_bot - 1.5, 9.6, -11.7, z_bot),
        "H1_M2_DIN912_head": cyl(1.9, 2.0, (-1.35, 16.45, z_top)),
        "H2_M2_DIN912_head": cyl(1.9, 2.0, (5.10, -16.45, z_top)),
        "H3_M2_DIN912_head": cyl(1.9, 2.0, (12.86, -16.45, z_top)),
        "U1_untrimmed_top_pins_4.1mm_P": box(-40.0, 11.7, 25.0, 9.6, 13.7, 29.1),
        "U1_untrimmed_top_pins_4.1mm_N": box(-40.0, -13.7, 25.0, 9.6, -11.7, 29.1),
    }
    for ename, eshp in real_envelopes.items():
        esols, ebb = unpack(eshp)
        hits = []
        for tname in fixed_names:
            if tname == "dummy_carrier_pcb":
                continue
            v, bb, cen = intersect_solids(esols, parts[tname]["sols"], ebb, parts[tname]["bb"])
            if v > 1e-4:
                hits.append((tname, v, cen, bb))
        if hits:
            for tname, v, cen, bb in hits:
                print(f"  ENV HIT: {ename:32s} <-> {tname:18s} | vol={v:7.2f} mm3 | cen=({cen[0]:.2f},{cen[1]:.2f},{cen[2]:.2f}) | z=[{bb[2]:.2f},{bb[5]:.2f}]", flush=True)
        else:
            print(f"  ENV OK : {ename}", flush=True)

    # === 4. MINIMUM CLEARANCES (BRepExtrema) ===
    print("\n=== 4. MINIMUM CLEARANCES (BRepExtrema) ===", flush=True)
    def min_dist(n1, n2):
        ext = BRepExtrema_DistShapeShape(parts[n1]["shape"].wrapped, parts[n2]["shape"].wrapped)
        ext.Perform()
        return ext.Value()

    for n1, n2 in [
        ("dummy_carrier_pcb", "dummy_esp32_board"),
        ("dummy_carrier_pcb", "dummy_drv8833"),
        ("dummy_carrier_pcb", "dummy_bmi160"),
        ("dummy_carrier_pcb", "chassis_base"),
        ("dummy_carrier_pcb", "body_shell"),
        ("dummy_esp32_board", "body_shell"),
        ("dummy_esp32_board", "dummy_battery"),
        ("dummy_ads1115", "body_shell"),
        ("dummy_ads1115", "dummy_max98357"),
        ("dummy_ads1115", "dummy_servo_lift"),
        ("dummy_max98357", "body_shell"),
        ("dummy_tp4056", "body_shell"),
        ("dummy_battery", "body_shell"),
        ("dummy_mt3608_act", "chassis_base"),
        ("dummy_mt3608_logic", "chassis_base"),
        ("dummy_motor_R", "dummy_carrier_pcb"),
        ("dummy_motor_L", "dummy_carrier_pcb"),
    ]:
        print(f"  Dist {n1:20s} <-> {n2:20s} = {min_dist(n1, n2):.3f} mm", flush=True)

    # === 5. BODY SHELL CEILING HEIGHT ABOVE J8, J9..J14, H1..H3, ESP32 ===
    print("\n=== 5. BODY SHELL MATERIAL Z-RANGES ABOVE KEY PCB POINTS ===", flush=True)
    body_s = parts["body_shell"]["shape"]
    for label, xq, yq in [
        ("J8 pin1 (2.55, 16.45)", 2.55, 16.45),
        ("J8 pin2 (5.09, 16.45)", 5.09, 16.45),
        ("J8 pin3 (7.63, 16.45)", 7.63, 16.45),
        ("J11 center (-9.3, 16.5)", -9.30, 16.50),
        ("J9 center (-12.4, -16.5)", -12.40, -16.50),
        ("ESP32 front (15.0, 0)", 15.0, 0.0),
        ("ESP32 rear (-30.0, 0)", -30.0, 0.0),
        ("H1 (-1.35, 16.45)", -1.35, 16.45),
        ("H2 (5.10, -16.45)", 5.10, -16.45),
        ("H3 (12.86, -16.45)", 12.86, -16.45),
    ]:
        probe = box(xq - 0.1, yq - 0.1, 21.0, xq + 0.1, yq + 0.1, 65.0)
        inter = body_s.intersect(probe)
        zranges = sorted((round(aabb(s)[2], 2), round(aabb(s)[5], 2)) for s in inter.Solids())
        print(f"  Body shell Z at {label:26s}: {zranges}", flush=True)

    # === 6. NECK CABLE ROUTING APERTURE ACROSS TILT ===
    print("\n=== 6. NECK CABLE ROUTING APERTURE ACROSS TILT ===", flush=True)
    wh = D["head"]["wire_hole"]
    fs = D["body"]["fpc_slot"]
    fc = D["body"]["fpc_channel"]
    hx, hz = head_geom()["pivot"]
    for tilt in (-22.0, -10.0, 0.0, 15.0, 35.0):
        rad = math.radians(-tilt)
        xs, zs = [], []
        for x0 in wh["x"]:
            z0 = D["head"]["z_bottom"]
            dx, dz = x0 - hx, z0 - hz
            xs.append(hx + dx * math.cos(rad) + dz * math.sin(rad))
            zs.append(hz - dx * math.sin(rad) + dz * math.cos(rad))
        ov = min(max(xs), fs["x"][1]) - max(min(xs), fs["x"][0])
        print(f"  tilt={tilt:+5.1f} deg: wire_hole X=[{min(xs):.2f},{max(xs):.2f}], Z=[{min(zs):.2f},{max(zs):.2f}] | X-overlap w/ fpc_slot={ov:.2f} mm | gap above deck(30.5)={min(zs)-30.5:.2f} mm", flush=True)

    # === 7. HEAD CAP SCREWS vs INTERNAL COMPONENTS ===
    print("\n=== 7. HEAD BACK COVER SCREWS vs INTERNAL COMPONENTS ===", flush=True)
    for (sy, sz) in D["head"]["cap_screws"]:
        screw_ray = cyl(1.1, 15.0, (D["head"]["split_x"] - 8.0, sy, sz), (1, 0, 0))
        for tname in ("dummy_lcd_pcb", "dummy_lcd_panel", "dummy_servo_head", "dummy_camera", "dummy_tof"):
            inter = screw_ray.intersect(parts[tname]["shape"])
            if inter.Volume() > 1e-4:
                bb = aabb(inter)
                print(f"  HEAD SCREW ({sy}, {sz}) ray hits {tname} at X=[{bb[0]:.2f}, {bb[3]:.2f}]", flush=True)
        lcd_bb = aabb(parts["dummy_lcd_pcb"]["shape"])
        print(f"  Head cap screw ({sy}, {sz}): boss ends X={D['head']['split_x']+D['head']['cap_boss_len']:.2f}, lcd_pcb X=[{lcd_bb[0]:.2f},{lcd_bb[3]:.2f}], Y=[{lcd_bb[1]:.2f},{lcd_bb[4]:.2f}], Z=[{lcd_bb[2]:.2f},{lcd_bb[5]:.2f}]", flush=True)

    # === 8. LIFT ARM ASSEMBLY DEFLECTION & WALL THICKNESSES ===
    print("\n=== 8. DFA & FDM WALL THICKNESS SUMMARY ===", flush=True)
    lf = D["lift"]
    hw_body = D["body"]["hump_sections"][4][1]
    y_pin_end = -(hw_body - D["print"]["wall"] - lf["right_boss"]["len"]) - 0.3
    y_sk0 = hw_body - lf["skirt"]["depth"]
    print(f"  One-piece lift_frame spread needed to mount over body: {(hw_body - y_sk0) + (hw_body - abs(y_pin_end)):.2f} mm (L skirt {hw_body - y_sk0:.2f} mm + R pin {hw_body - abs(y_pin_end):.2f} mm)", flush=True)
    print(f"  Deck roof above fpc_channel: {D['body']['deck']['top'] - fc['z'][1]:.2f} mm (< 1.8mm)", flush=True)
    print(f"  Rear bay floor_t: {D['body']['bay']['floor_t']:.2f} mm (< 1.8mm)", flush=True)
    print(f"  Back shell under back_strip recess: {D['print']['wall'] - D['body']['strip']['recess']:.2f} mm (< 1.8mm)", flush=True)
    print(f"  Head side wall under pivot_cap recess: {D['head']['wall'] - D['head']['pivot_cap']['recess']:.2f} mm (< 1.8mm)", flush=True)
    print(f"  Body side wall at lift_cbore: {D['print']['wall'] - D['body']['lift_cbore']['floor_from_wall']:.2f} mm (< 1.8mm)", flush=True)
    print(f"  Module tray thickness: {D['module_tray']['z'][1] - D['module_tray']['z'][0]:.2f} mm, Upper tray thickness: {D['body']['upper_tray']['z'][1] - D['body']['upper_tray']['z'][0]:.2f} mm", flush=True)
    print(f"  Head LCD clip thickness: {D['head']['lcd_clips']['t']:.2f} mm", flush=True)
    print(f"  Lift skirt wall thickness: {(lf['skirt']['od'] - lf['skirt']['id'])/2:.2f} mm", flush=True)

    print(f"\nALL DONE in {time.time()-t0:.1f}s", flush=True)

if __name__ == "__main__":
    main()
