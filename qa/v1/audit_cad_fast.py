"""Fast, unbuffered Independent 3D CAD & Electro-Mechanical Audit Script (Read-Only)."""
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
import assembly
from common import D, C, aabb, box, cyl, head_geom, lift_geom, drivetrain_geom

def vol_and_bbox(shape):
    try:
        v = shape.Volume()
        if v > 1e-5:
            bb = aabb(shape)
            cen = ((bb[0]+bb[3])/2, (bb[1]+bb[4])/2, (bb[2]+bb[5])/2)
            return v, bb, cen
    except Exception:
        pass
    return 0.0, None, None

def bbox_overlap(b1, b2, tol=1e-4):
    return (b1[0] < b2[3] - tol and b1[3] > b2[0] + tol and
            b1[1] < b2[4] - tol and b1[4] > b2[1] + tol and
            b1[2] < b2[5] - tol and b1[5] > b2[2] + tol)

def intersect_fast(s1, s2, b1, b2):
    """If either shape is a multi-solid Compound (like KiCad STEP), test per solid with AABB culling."""
    sols1 = s1.Solids() if len(s1.Solids()) > 1 else [s1]
    sols2 = s2.Solids() if len(s2.Solids()) > 1 else [s2]
    total_v = 0.0
    bbs = []
    for a in sols1:
        ba = aabb(a)
        if not bbox_overlap(ba, b2):
            continue
        for b in sols2:
            bb = aabb(b)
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

def main():
    t0 = time.time()
    print("=== 1. BUILDING ALL CAD PARTS ===", flush=True)
    P = assembly.build_parts()
    print(f"Built {len(P)} parts in {time.time()-t0:.1f}s", flush=True)

    # Compare pcb/v1/export/mainboard.step vs fresh qa/v1/audit_mainboard.step
    cp = D["carrier_pcb"]
    z_shift = cp["z_bottom"] - cp["step_board_bottom_z"]
    ex_stp = ROOT / "pcb" / "v1" / "export" / "mainboard.step"
    fr_stp = ROOT / "qa" / "v1" / "audit_mainboard.step"
    s_ex = cq.importers.importStep(str(ex_stp)).val().translate(cq.Vector(0, 0, z_shift))
    s_fr = cq.importers.importStep(str(fr_stp)).val()
    bb_ex, bb_fr = aabb(s_ex), aabb(s_fr)
    print(f"Existing mainboard.step (shifted z+{z_shift}): solids={len(s_ex.Solids())}, vol={s_ex.Volume():.2f} mm3, bbox={[round(x,3) for x in bb_ex]}", flush=True)
    print(f"Fresh Konnect audit_mainboard.step (raw)  : solids={len(s_fr.Solids())}, vol={s_fr.Volume():.2f} mm3, bbox={[round(x,3) for x in bb_fr]}", flush=True)
    print(f"  Size Existing: ({bb_ex[3]-bb_ex[0]:.3f}, {bb_ex[4]-bb_ex[1]:.3f}, {bb_ex[5]-bb_ex[2]:.3f})", flush=True)
    print(f"  Size Fresh   : ({bb_fr[3]-bb_fr[0]:.3f}, {bb_fr[4]-bb_fr[1]:.3f}, {bb_fr[5]-bb_fr[2]:.3f})", flush=True)

    dt_names = [n for n, v in P.items() if v["file"] == "drive_train"]
    non_dt_names = [n for n, v in P.items() if v["file"] != "drive_train"]
    fixed_names = [n for n in non_dt_names if P[n]["group"] == "fixed"]
    moving_names = [n for n in non_dt_names if P[n]["group"] != "fixed"]

    print(f"\n=== 2A. FIXED-VS-FIXED BOOLEAN INTERSECTION ({len(fixed_names)} parts) ===", flush=True)
    fbbs = {n: aabb(P[n]["shape"]) for n in fixed_names}
    f_hits = 0
    for i in range(len(fixed_names)):
        for j in range(i + 1, len(fixed_names)):
            n1, n2 = fixed_names[i], fixed_names[j]
            if not bbox_overlap(fbbs[n1], fbbs[n2]):
                continue
            v, bb, cen = intersect_fast(P[n1]["shape"], P[n2]["shape"], fbbs[n1], fbbs[n2])
            if v > 1e-4:
                f_hits += 1
                print(f"  HIT: {n1} <-> {n2} | vol={v:.3f} mm3 | cen=({cen[0]:.2f}, {cen[1]:.2f}, {cen[2]:.2f}) | bbox={[round(x,2) for x in bb]}", flush=True)
    print(f"  Total fixed-vs-fixed hits: {f_hits}", flush=True)

    print(f"\n=== 2B. DRIVETRAIN ({len(dt_names)} parts) VS FIXED ===", flush=True)
    dbbs = {n: aabb(P[n]["shape"]) for n in dt_names}
    dt_hits = 0
    for n1 in dt_names:
        for n2 in fixed_names:
            if not bbox_overlap(dbbs[n1], fbbs[n2]):
                continue
            v, bb, cen = intersect_fast(P[n1]["shape"], P[n2]["shape"], dbbs[n1], fbbs[n2])
            if v > 1e-4:
                dt_hits += 1
                print(f"  HIT: {n1} <-> {n2} | vol={v:.3f} mm3 | cen=({cen[0]:.2f}, {cen[1]:.2f}, {cen[2]:.2f})", flush=True)
    print(f"  Total drivetrain-vs-fixed hits: {dt_hits}", flush=True)

    print(f"\n=== 2C. KINEMATIC POSES (SINGLE + COMBINED WORST-CASE) ===", flush=True)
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
    for pname, tilt, ldeg in poses:
        ps = assembly.posed(P, tilt=tilt, lift_deg=ldeg)
        pbbs = {n: aabb(ps[n]) for n in non_dt_names}
        hits = []
        for n1 in moving_names:
            g1 = P[n1]["group"]
            for n2 in non_dt_names:
                if n1 == n2:
                    continue
                g2 = P[n2]["group"]
                if g1 == g2:
                    if tilt != 0.0 or ldeg != 0.0 or n1 > n2:
                        continue
                elif g2 != "fixed" and n1 > n2:
                    continue
                if not bbox_overlap(pbbs[n1], pbbs[n2]):
                    continue
                v, bb, cen = intersect_fast(ps[n1], ps[n2], pbbs[n1], pbbs[n2])
                if v > 1e-4:
                    hits.append((n1, n2, v, cen, bb))
            for n2 in dt_names:
                if not bbox_overlap(pbbs[n1], dbbs[n2]):
                    continue
                v, bb, cen = intersect_fast(ps[n1], P[n2]["shape"], pbbs[n1], dbbs[n2])
                if v > 1e-4:
                    hits.append((n1, n2, v, cen, bb))
        print(f"  Pose {pname:36s}: {len(hits)} hits", flush=True)
        for n1, n2, v, cen, bb in hits:
            print(f"    HIT: {n1} <-> {n2} | vol={v:.3f} mm3 | cen=({cen[0]:.2f}, {cen[1]:.2f}, {cen[2]:.2f}) | bbox={[round(x,2) for x in bb]}", flush=True)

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
        # Also check ESP32 top pin stick-out if 11.2mm header not trimmed on top! (z_esp_top = 25.0 .. 29.1)
        "U1_untrimmed_top_pins_4.1mm_P": box(-40.0, 11.7, 25.0, 9.6, 13.7, 29.1),
        "U1_untrimmed_top_pins_4.1mm_N": box(-40.0, -13.7, 25.0, 9.6, -11.7, 29.1),
    }
    targets = ["tub", "module_tray", "body_outer_shell", "upper_tray", "dummy_esp32_board",
               "dummy_battery", "dummy_drv8833", "dummy_bmi160", "dummy_mt3608_act",
               "dummy_mt3608_logic", "dummy_motor_L", "dummy_motor_R", "dummy_ads1115",
               "dummy_max98357", "dummy_servo_lift", "dummy_cliff_0", "dummy_cliff_1",
               "dummy_cliff_2", "dummy_cliff_3"]
    for ename, eshp in real_envelopes.items():
        ebb = aabb(eshp)
        hits = []
        for tname in targets:
            if tname not in P or not bbox_overlap(ebb, fbbs[tname]):
                continue
            v, bb, cen = intersect_fast(eshp, P[tname]["shape"], ebb, fbbs[tname])
            if v > 1e-4:
                hits.append((tname, v, cen, bb))
        if hits:
            for tname, v, cen, bb in hits:
                print(f"  ENV HIT: {ename:32s} <-> {tname:18s} | vol={v:7.2f} mm3 | cen=({cen[0]:.2f},{cen[1]:.2f},{cen[2]:.2f}) | z=[{bb[2]:.2f},{bb[5]:.2f}]", flush=True)
        else:
            print(f"  ENV OK : {ename}", flush=True)

    print("\n=== 4. MINIMUM CLEARANCES (BRepExtrema) ===", flush=True)
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    def min_dist(n1, n2):
        ext = BRepExtrema_DistShapeShape(P[n1]["shape"].wrapped, P[n2]["shape"].wrapped)
        ext.Perform()
        return ext.Value()

    for n1, n2 in [
        ("dummy_carrier_pcb", "dummy_esp32_board"),
        ("dummy_carrier_pcb", "dummy_drv8833"),
        ("dummy_carrier_pcb", "dummy_bmi160"),
        ("dummy_carrier_pcb", "module_tray"),
        ("dummy_carrier_pcb", "tub"),
        ("dummy_carrier_pcb", "body_outer_shell"),
        ("dummy_esp32_board", "body_outer_shell"),
        ("dummy_esp32_board", "dummy_battery"),
        ("dummy_ads1115", "body_outer_shell"),
        ("dummy_ads1115", "dummy_max98357"),
        ("dummy_ads1115", "dummy_servo_lift"),
        ("dummy_max98357", "body_outer_shell"),
        ("dummy_tp4056", "body_outer_shell"),
        ("dummy_battery", "upper_tray"),
        ("dummy_battery", "body_outer_shell"),
        ("dummy_mt3608_act", "module_tray"),
        ("dummy_mt3608_logic", "module_tray"),
        ("dummy_motor_R", "dummy_carrier_pcb"),
        ("dummy_motor_L", "dummy_carrier_pcb"),
    ]:
        print(f"  Dist {n1:20s} <-> {n2:20s} = {min_dist(n1, n2):.3f} mm", flush=True)

    print("\n=== 5. NECK CABLE ROUTING APERTURE ACROSS TILT ===", flush=True)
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

    # Check actual body_outer_shell vertical clearance above J8 (2.55..7.63, y=16.45)
    print("\n=== 6. BODY SHELL CEILING HEIGHT ABOVE J8 (SRV_LIFT) & ESP32 ===", flush=True)
    # Probe vertical line rays against body_outer_shell!
    body_s = P["body_outer_shell"]["shape"]
    for label, xq, yq in [
        ("J8 pin1 (2.55, 16.45)", 2.55, 16.45),
        ("J8 pin2 (5.09, 16.45)", 5.09, 16.45),
        ("J8 pin3 (7.63, 16.45)", 7.63, 16.45),
        ("J11 center (-9.3, 16.5)", -9.30, 16.50),
        ("J9 center (-12.4, -16.5)", -12.40, -16.50),
        ("ESP32 front center (15.0, 0)", 15.0, 0.0),
        ("ESP32 rear center (-30.0, 0)", -30.0, 0.0),
        ("H1 (-1.35, 16.45)", -1.35, 16.45),
        ("H2 (5.10, -16.45)", 5.10, -16.45),
        ("H3 (12.86, -16.45)", 12.86, -16.45),
    ]:
        probe = box(xq - 0.1, yq - 0.1, 21.0, xq + 0.1, yq + 0.1, 65.0)
        inter = body_s.intersect(probe)
        sols = inter.Solids()
        zranges = sorted((round(aabb(s)[2], 2), round(aabb(s)[5], 2)) for s in sols)
        print(f"  Body shell Z material at {label:28s}: {zranges}", flush=True)

    # Check lift_arm assembly spread required
    lf = D["lift"]
    hw_body = D["body"]["hump_sections"][4][1]
    y_pin_end = -(hw_body - D["print"]["wall"] - lf["right_boss"]["len"]) - 0.3
    y_sk0 = hw_body - lf["skirt"]["depth"]
    print(f"\n=== 7. ASSEMBLY / DFA GEOMETRY CHECKS ===", flush=True)
    print(f"  Body outer half-width at lift pivot: ±{hw_body:.2f} mm (full width {2*hw_body:.2f} mm)", flush=True)
    print(f"  One-piece lift_frame left skirt inner Y = +{y_sk0:.2f} mm (intrudes {hw_body - y_sk0:.2f} mm into wall)", flush=True)
    print(f"  One-piece lift_frame right pin inner Y  = {y_pin_end:.2f} mm (intrudes {hw_body - abs(y_pin_end):.2f} mm into wall!)", flush=True)
    print(f"  Total rigid PLA spread needed to snap lift_frame over body = {(hw_body - y_sk0) + (hw_body - abs(y_pin_end)):.2f} mm!", flush=True)
    print(f"  upper_tray screw XY = {D['body']['upper_tray']['screws']}, tray Z = {D['body']['upper_tray']['z']}, body dome roof above = ~58-61 mm (CLOSED TOP!)", flush=True)

    # Check head_back_cover screw vs dummy_lcd_pcb!
    print("\n=== 8. HEAD BACK COVER SCREWS vs INTERNAL COMPONENTS ===", flush=True)
    for (sy, sz) in D["head"]["cap_screws"]:
        # Screw M2x6 from back cover toward +X
        screw_ray = cyl(1.1, 15.0, (D["head"]["split_x"] - 8.0, sy, sz), (1, 0, 0))
        for tname in ("dummy_lcd_pcb", "dummy_lcd_panel", "dummy_servo_head", "dummy_camera", "dummy_tof"):
            inter = screw_ray.intersect(P[tname]["shape"])
            if inter.Volume() > 1e-4:
                bb = aabb(inter)
                print(f"  HEAD SCREW ({sy}, {sz}) intersects {tname} at X=[{bb[0]:.2f}, {bb[3]:.2f}]!", flush=True)
        # Check distance from pilot hole end (split_x + cap_boss_len = 25.0) to lcd_pcb
        lcd_bb = aabb(P["dummy_lcd_pcb"]["shape"])
        print(f"  Head cap screw ({sy}, {sz}): boss ends X={D['head']['split_x']+D['head']['cap_boss_len']:.2f}, dummy_lcd_pcb X=[{lcd_bb[0]:.2f},{lcd_bb[3]:.2f}], Y=[{lcd_bb[1]:.2f},{lcd_bb[4]:.2f}], Z=[{lcd_bb[2]:.2f},{lcd_bb[5]:.2f}]", flush=True)

    print(f"\nDone in {time.time()-t0:.1f}s", flush=True)

if __name__ == "__main__":
    main()
