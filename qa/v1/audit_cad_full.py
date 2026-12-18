"""Independent 3D CAD & Electro-Mechanical Audit Script (Read-Only).
Runs boolean intersections, Z-stackup, combined kinematics, mating-plug clearances,
neck cable aperture checks, and wall-thickness checks.
"""
import json
import math
import os
import sys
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
        if v > 1e-6:
            bb = aabb(shape)
            cx = (bb[0] + bb[3]) / 2
            cy = (bb[1] + bb[4]) / 2
            cz = (bb[2] + bb[5]) / 2
            return v, bb, (cx, cy, cz)
    except Exception:
        pass
    return 0.0, None, None

def bbox_overlap(b1, b2, tol=0.0):
    return (b1[0] < b2[3] - tol and b1[3] > b2[0] + tol and
            b1[1] < b2[4] - tol and b1[4] > b2[1] + tol and
            b1[2] < b2[5] - tol and b1[5] > b2[2] + tol)

def main():
    print("=== 1. BUILDING ALL CAD PARTS ===")
    P = assembly.build_parts()
    print(f"Total parts built: {len(P)}")

    # Compare pcb/v1/export/mainboard.step vs fresh qa/v1/audit_mainboard.step
    existing_step = ROOT / "pcb" / "v1" / "export" / "mainboard.step"
    fresh_step = ROOT / "qa" / "v1" / "audit_mainboard.step"
    cp = D["carrier_pcb"]
    z_shift = cp["z_bottom"] - cp["step_board_bottom_z"]

    if existing_step.exists():
        s_ex = cq.importers.importStep(str(existing_step)).val().translate(cq.Vector(0, 0, z_shift))
        print(f"Existing pcb/v1/export/mainboard.step AABB (shifted z+{z_shift}): {[round(x,3) for x in aabb(s_ex)]}, Vol={s_ex.Volume():.2f} mm3")
    if fresh_step.exists():
        s_fr = cq.importers.importStep(str(fresh_step)).val()
        print(f"Fresh Konnect audit_mainboard.step RAW AABB: {[round(x,3) for x in aabb(s_fr)]}, Vol={s_fr.Volume():.2f} mm3")
        # Note: export_3d without --user-origin exports in KiCad sheet coordinates (origin 0,0 -> board centered ~100,100)
        # Let's check offset between existing_step and fresh_step!
        bb_ex = aabb(s_ex)
        bb_fr = aabb(s_fr)
        print(f"  Diff X_min: {bb_fr[0] - bb_ex[0]:.3f}, Y_min: {bb_fr[1] - bb_ex[1]:.3f}, Z_min(raw vs shifted): {bb_fr[2]:.3f} vs {bb_ex[2]:.3f}")
        print(f"  Size Existing: dx={bb_ex[3]-bb_ex[0]:.3f}, dy={bb_ex[4]-bb_ex[1]:.3f}, dz={bb_ex[5]-bb_ex[2]:.3f}")
        print(f"  Size Fresh   : dx={bb_fr[3]-bb_fr[0]:.3f}, dy={bb_fr[4]-bb_fr[1]:.3f}, dz={bb_fr[5]-bb_fr[2]:.3f}")

    # Replace/confirm dummy_carrier_pcb is present
    has_carrier = "dummy_carrier_pcb" in P
    print(f"dummy_carrier_pcb in assembly: {has_carrier}")

    # Filter out individual track links/pins into merged drive_train per side for faster pair check,
    # while STILL checking every single part!
    # Actually let's check how many parts are in drive_train
    dt_names = [n for n, v in P.items() if v["file"] == "drive_train"]
    non_dt_names = [n for n, v in P.items() if v["file"] != "drive_train"]
    print(f"Non-drivetrain parts: {len(non_dt_names)}, Drivetrain sub-parts: {len(dt_names)}")
    for n in sorted(non_dt_names):
        bb = aabb(P[n]["shape"])
        print(f"  {n:22s} [{P[n]['group']:5s}] X:[{bb[0]:6.2f},{bb[3]:6.2f}] Y:[{bb[1]:6.2f},{bb[4]:6.2f}] Z:[{bb[2]:6.2f},{bb[5]:6.2f}]")

    # === 2. FULL PAIRWISE INTERFERENCE CHECK AT NEUTRAL ===
    print("\n=== 2. FULL PAIRWISE INTERFERENCE CHECK (ALL NON-DRIVETRAIN PAIRS + DRIVETRAIN VS SHELL/ELECTRONICS) ===")
    # Intentional touching/mating pairs? NO - report EVERY pair with volume > 0.01 mm3!
    poses = [
        ("neutral_0_0", 0.0, 0.0),
        ("head_up_35_0", 35.0, 0.0),
        ("head_down_-22_0", -22.0, 0.0),
        ("lift_up_0_70", 0.0, 70.0),
        ("combo_head_down_lift_up_-22_70", -22.0, 70.0),
        ("combo_head_up_lift_up_35_70", 35.0, 70.0),
        ("combo_mid_head_down_lift_35", -22.0, 35.0),
        ("combo_mid_head_up_lift_35", 35.0, 35.0),
    ]

    # Pre-check fixed vs fixed once
    fixed_names = [n for n in non_dt_names if P[n]["group"] == "fixed"]
    print(f"\n--- 2A. Fixed-vs-Fixed pairs ({len(fixed_names)} parts) ---")
    fixed_bbs = {n: aabb(P[n]["shape"]) for n in fixed_names}
    fixed_hits = []
    for i in range(len(fixed_names)):
        for j in range(i + 1, len(fixed_names)):
            n1, n2 = fixed_names[i], fixed_names[j]
            if not bbox_overlap(fixed_bbs[n1], fixed_bbs[n2], tol=1e-4):
                continue
            try:
                inter = P[n1]["shape"].intersect(P[n2]["shape"])
                v, bb, cen = vol_and_bbox(inter)
                if v > 1e-4:
                    fixed_hits.append((n1, n2, v, cen, bb))
                    print(f"  HIT: {n1} <-> {n2} | vol={v:.3f} mm3 | center=({cen[0]:.2f}, {cen[1]:.2f}, {cen[2]:.2f}) | bbox={[round(x,2) for x in bb]}")
            except Exception as ex:
                print(f"  ERR intersecting {n1} <-> {n2}: {ex}")
    if not fixed_hits:
        print("  0 fixed-vs-fixed interferences (> 1e-4 mm3).")

    # Check drivetrain vs all non-drivetrain (fixed) at neutral
    print(f"\n--- 2B. Drivetrain vs Fixed parts ---")
    dt_hits = []
    dt_bbs = {n: aabb(P[n]["shape"]) for n in dt_names}
    for n1 in dt_names:
        for n2 in fixed_names:
            if not bbox_overlap(dt_bbs[n1], fixed_bbs[n2], tol=1e-4):
                continue
            try:
                inter = P[n1]["shape"].intersect(P[n2]["shape"])
                v, bb, cen = vol_and_bbox(inter)
                if v > 1e-4:
                    dt_hits.append((n1, n2, v, cen, bb))
                    print(f"  HIT: {n1} <-> {n2} | vol={v:.3f} mm3 | center=({cen[0]:.2f}, {cen[1]:.2f}, {cen[2]:.2f})")
            except Exception as ex:
                print(f"  ERR {n1} <-> {n2}: {ex}")
    if not dt_hits:
        print("  0 drivetrain-vs-fixed interferences.")

    # Check moving parts (head, lift) vs fixed, vs each other, and vs drivetrain across ALL poses
    moving_names = [n for n in non_dt_names if P[n]["group"] != "fixed"]
    print(f"\n--- 2C. Moving Parts Interference Across 8 Poses (incl. worst-case combos) ---")
    for pname, tilt, lift_deg in poses:
        posed_shapes = assembly.posed(P, tilt=tilt, lift_deg=lift_deg)
        posed_bbs = {n: aabb(posed_shapes[n]) for n in non_dt_names}
        hits = []
        # moving vs non_dt (skip same-group pairs except once at neutral)
        for i, n1 in enumerate(moving_names):
            g1 = P[n1]["group"]
            for n2 in non_dt_names:
                if n1 == n2:
                    continue
                g2 = P[n2]["group"]
                if g1 == g2:
                    if pname != "neutral_0_0" or n1 > n2:
                        continue
                elif g2 != "fixed" and n1 > n2:
                    continue
                if not bbox_overlap(posed_bbs[n1], posed_bbs[n2], tol=1e-4):
                    continue
                try:
                    inter = posed_shapes[n1].intersect(posed_shapes[n2])
                    v, bb, cen = vol_and_bbox(inter)
                    if v > 1e-4:
                        hits.append((n1, n2, v, cen, bb))
                except Exception as ex:
                    print(f"  [{pname}] ERR {n1} <-> {n2}: {ex}")
        # also lift vs drivetrain
        for n1 in moving_names:
            for n2 in dt_names:
                if not bbox_overlap(posed_bbs[n1], dt_bbs[n2], tol=1e-4):
                    continue
                try:
                    inter = posed_shapes[n1].intersect(posed_shapes[n2])
                    v, bb, cen = vol_and_bbox(inter)
                    if v > 1e-4:
                        hits.append((n1, n2, v, cen, bb))
                except Exception as ex:
                    pass
        print(f"  Pose {pname:32s} (tilt={tilt:5.1f}, lift={lift_deg:4.1f}): {len(hits)} hits")
        for n1, n2, v, cen, bb in hits:
            print(f"    HIT: {n1} <-> {n2} | vol={v:.3f} mm3 | center=({cen[0]:.2f}, {cen[1]:.2f}, {cen[2]:.2f}) | bbox={[round(x,2) for x in bb]}")

    # === 3. REAL-WORLD PLUGS, HEADER PINS, SCREW HEADS & OFF-BOARD CAPS CHECK ===
    print("\n=== 3. REAL-WORLD HARDWARE ENVELOPES (MATING PLUGS, SCREWS, PIN TAILS, OFF-BOARD CAPS) ===")
    # Build keepout envelopes for connectors from KiCad pos CSV / known positions
    # Coordinate mapping: x_cad = X_pcb - 100, y_cad = 100 - Y_pcb
    # Carrier PCB: z_bottom = 19.7, z_top = 20.9
    z_bot = cp["z_bottom"]
    z_top = z_bot + cp["t"]

    real_envelopes = {
        # J8 SRV_LIFT (1x3 PinHeader 2.54mm vertical at x=2.55, y=16.45, rot 90 -> pins along X: 0.01, 2.55, 5.09? Wait let's check d356!)
        # From d356: J8-1 (X=+100.4 mil = +2.55mm), J8-2 (+200.4 mil = +5.09mm), J8-3 (+300.4 mil = +7.63mm), Y=+647.6 mil = +16.45mm!
        # Standard SG90 3-pin DuPont female housing: 7.62 x 2.54 x 14.0 mm sitting on top of 2.5mm plastic base -> z = 20.9 + 2.5 .. 20.9 + 16.5 (or seated flush on 2.5mm plastic: 14mm tall -> z=23.4..37.4; even with trimmed 11mm plug -> z=23.4..34.4!)
        "J8_SRV_LIFT_pins_only": box(1.28, 15.18, z_top, 8.90, 17.72, z_top + 8.2),
        "J8_SRV_LIFT_with_SG90_plug_14mm": box(1.28, 15.18, z_top, 8.90, 17.72, z_top + 2.5 + 14.0),
        "J8_SRV_LIFT_with_short_plug_10mm": box(1.28, 15.18, z_top, 8.90, 17.72, z_top + 2.5 + 10.0),

        # JST-SH vertical connectors on TOP (z_top = 20.9):
        # BMxxB-SRSS-TB height = 4.3mm; with mated SHR-xxV-S-B housing = 5.3mm; with wire bend radius >= 3mm -> ~8.5mm total height!
        "J9_HEAD_BUS_mated_SH10P": box(-17.9, -18.0, z_top, -6.9, -15.0, z_top + 8.5),
        "J10_SPK_mated_SH5P": box(-33.3, 15.0, z_top, -26.3, 18.0, z_top + 8.5),
        "J11_ADS_mated_SH8P": box(-14.3, 15.0, z_top, -4.3, 18.0, z_top + 8.5),
        "J13_CLIFF_L_mated_SH6P": box(-24.3, 15.0, z_top, -16.3, 18.0, z_top + 8.5),
        "J14_CLIFF_R_mated_SH6P": box(-28.4, -18.0, z_top, -20.4, -15.0, z_top + 8.5),

        # JST-PH 2.0mm vertical on BOTTOM (z_bot = 19.7):
        # B2B-PH-K housing height = 6.0mm; mated PHR-2 plug = 8.0mm; with wire bend = 12.0mm below z_bot!
        # J6 M_L: d356 pads at (-32.0, -16.9) and (-30.0, -16.9)
        "J6_M_L_mated_PH2P_8mm": box(-34.0, -19.1, z_bot - 8.0, -28.0, -14.6, z_bot),
        "J6_M_L_mated_PH2P_12mm_wires": box(-34.0, -19.1, z_bot - 12.0, -28.0, -14.6, z_bot),
        # J7 M_R: d356 pads at (+20.1, +15.6) and (+22.1, +15.6)
        "J7_M_R_mated_PH2P_8mm": box(18.1, 13.4, z_bot - 8.0, 24.1, 17.9, z_bot),
        "J7_M_R_mated_PH2P_12mm_wires": box(18.1, 13.4, z_bot - 12.0, 24.1, 17.9, z_bot),

        # C1 470uF 16V 8x12.5mm radial cap on BOTTOM at (27.25, 14.40)
        "C1_470uF_real_8x12.5mm": cyl(4.0, 12.5, (27.25, 14.40, z_bot - 12.5)),

        # U1 ESP32 header pins trimmed to 1.5mm below carrier PCB (z_bot - 1.5 .. z_bot)
        "U1_header_pin_tails_1.5mm_rowP": box(-40.0, 11.7, z_bot - 1.5, 9.6, 13.7, z_bot),
        "U1_header_pin_tails_1.5mm_rowN": box(-40.0, -13.7, z_bot - 1.5, 9.6, -11.7, z_bot),

        # M2 DIN912 screw heads (D=3.8, H=2.0) on top of H1, H2, H3
        "H1_M2_screw_head": cyl(1.9, 2.0, (-1.35, 16.45, z_top)),
        "H2_M2_screw_head": cyl(1.9, 2.0, (5.10, -16.45, z_top)),
        "H3_M2_screw_head": cyl(1.9, 2.0, (12.86, -16.45, z_top)),
    }

    check_targets = ["tub", "module_tray", "body_outer_shell", "upper_tray", "dummy_esp32_board",
                     "dummy_battery", "dummy_drv8833", "dummy_bmi160", "dummy_mt3608_act",
                     "dummy_mt3608_logic", "dummy_motor_L", "dummy_motor_R", "dummy_ads1115",
                     "dummy_max98357", "dummy_servo_lift", "dummy_cliff_0", "dummy_cliff_1",
                     "dummy_cliff_2", "dummy_cliff_3"]

    for ename, eshp in real_envelopes.items():
        ebb = aabb(eshp)
        env_hits = []
        for tname in check_targets:
            if tname not in P:
                continue
            tbb = aabb(P[tname]["shape"])
            if not bbox_overlap(ebb, tbb, tol=1e-4):
                continue
            try:
                inter = eshp.intersect(P[tname]["shape"])
                v, bb, cen = vol_and_bbox(inter)
                if v > 1e-4:
                    env_hits.append((tname, v, cen, bb))
            except Exception as ex:
                print(f"  ERR {ename} vs {tname}: {ex}")
        if env_hits:
            for tname, v, cen, bb in env_hits:
                print(f"  ENV HIT: {ename:32s} <-> {tname:20s} | vol={v:7.3f} mm3 | cen=({cen[0]:.2f},{cen[1]:.2f},{cen[2]:.2f}) | z=[{bb[2]:.2f},{bb[5]:.2f}]")
        else:
            print(f"  ENV OK : {ename}")

    # === 4. Z-STACKUP & CLEARANCE MEASUREMENTS ===
    print("\n=== 4. Z-STACKUP & KEY CLEARANCES ===")
    def dist_between(n1, n2):
        try:
            d, _, _ = P[n1]["shape"].distToShape(P[n2]["shape"])
            return d
        except Exception:
            try:
                # CadQuery OCP BRepExtrema
                from OCP.BRepExtrema import BRepExtrema_DistShapeShape
                ext = BRepExtrema_DistShapeShape(P[n1]["shape"].wrapped, P[n2]["shape"].wrapped)
                ext.Perform()
                return ext.Value()
            except Exception as e:
                return -1.0

    pairs_to_measure = [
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
        ("dummy_speaker", "body_outer_shell"),
        ("dummy_mt3608_act", "module_tray"),
        ("dummy_mt3608_logic", "module_tray"),
    ]
    for n1, n2 in pairs_to_measure:
        if n1 in P and n2 in P:
            d = dist_between(n1, n2)
            print(f"  Min dist {n1:20s} <-> {n2:20s} = {d:.3f} mm")

    # === 5. NECK CABLE ROUTING APERTURE ACROSS TILT ANGLES ===
    print("\n=== 5. NECK CABLE ROUTING (head.wire_hole vs body.fpc_slot & neck_posts) ===")
    wh = D["head"]["wire_hole"]
    fs = D["body"]["fpc_slot"]
    hx, hz = head_geom()["pivot"]
    print(f"  Head pivot: ({hx}, {hz})")
    print(f"  body.fpc_slot: X={fs['x']}, Y={fs['y']}")
    print(f"  head.wire_hole (tilt=0): X={wh['x']}, Y={wh['y']}, Z_bottom={D['head']['z_bottom']}")
    print(f"  body.fpc_channel: X={D['body']['fpc_channel']['x']}, Y={D['body']['fpc_channel']['y']}, Z={D['body']['fpc_channel']['z']}")
    for tilt in (-22.0, -10.0, 0.0, 15.0, 35.0):
        # Transform corners of head.wire_hole at head bottom z=36.0
        rad = math.radians(-tilt) # rot_y uses -deg
        xs = []
        zs = []
        for x0 in wh["x"]:
            z0 = D["head"]["z_bottom"]
            dx, dz = x0 - hx, z0 - hz
            # rotation around +Y by rad: x' = x*cos + z*sin, z' = -x*sin + z*cos
            xr = hx + dx * math.cos(rad) + dz * math.sin(rad)
            zr = hz - dx * math.sin(rad) + dz * math.cos(rad)
            xs.append(xr)
            zs.append(zr)
        # Check distance from transformed wire_hole to deck top (z=30.5)
        overlap_x = min(max(xs), fs["x"][1]) - max(min(xs), fs["x"][0])
        print(f"  tilt={tilt:+5.1f} deg: head wire_hole X=[{min(xs):.2f}, {max(xs):.2f}], Z=[{min(zs):.2f}, {max(zs):.2f}] | X-overlap with body.fpc_slot={overlap_x:.2f} mm | gap above deck(30.5)={min(zs)-30.5:.2f} mm")

    # Check if a 4mm diameter cable bundle (10x 26AWG silicon OD 1.3mm -> bundle ~4.5mm + 8mm wide FPC) fits in fpc_channel!
    fc = D["body"]["fpc_channel"]
    esp_top = D["layout"]["esp32_board"]["pcb_bottom_z"] + C["esp32s3_cam_board"]["pcb_t"] + C["esp32s3_cam_board"]["module"]["H"]
    print(f"  ESP32 metal shield top Z = {esp_top:.2f} mm; fpc_channel Z = {fc['z']} (height = {fc['z'][1]-fc['z'][0]:.2f} mm); deck outer top = {D['body']['deck']['top']} -> remaining roof wall above fpc_channel = {D['body']['deck']['top'] - fc['z'][1]:.2f} mm!")

    # === 6. CHECK CRITICAL WALL THICKNESSES (FDM < 1.8mm CHECK) ===
    print("\n=== 6. FDM WALL THICKNESS / FEATURE AUDIT ===")
    print(f"  Deck top ({D['body']['deck']['top']}) - fpc_channel z_max ({fc['z'][1]}) = {D['body']['deck']['top'] - fc['z'][1]:.2f} mm (< 1.8mm?!)")
    print(f"  Rear bay floor_t = {D['body']['bay']['floor_t']} mm (< 1.8mm?!)")
    print(f"  Speaker ring_wall = {D['body']['speaker']['ring_wall']} mm")
    print(f"  Cliff block_wall = {D['chassis']['cliff']['block_wall']} mm")
    print(f"  Module tray thickness = {D['module_tray']['z'][1] - D['module_tray']['z'][0]:.2f} mm")
    print(f"  Upper tray thickness = {D['body']['upper_tray']['z'][1] - D['body']['upper_tray']['z'][0]:.2f} mm")
    print(f"  Back strip thickness = {D['body']['strip']['t']} mm (recess {D['body']['strip']['recess']} mm -> remaining shell wall under strip = {D['print']['wall'] - D['body']['strip']['recess']:.2f} mm!)")
    print(f"  LCD clips thickness = {D['head']['lcd_clips']['t']} mm")
    print(f"  Head pivot cap thickness = {D['head']['pivot_cap']['t']} mm, recess = {D['head']['pivot_cap']['recess']} mm -> remaining wall = {D['head']['wall'] - D['head']['pivot_cap']['recess']:.2f} mm")
    print(f"  Lift skirt wall = {(D['lift']['skirt']['od'] - D['lift']['skirt']['id'])/2:.2f} mm")
    print(f"  Lift cbore floor_from_wall = {D['body']['lift_cbore']['floor_from_wall']} mm -> remaining body wall at lift cbore = {D['print']['wall'] - D['body']['lift_cbore']['floor_from_wall']:.2f} mm")
    print(f"  Rear wall around USB plug step: x_rear={D['body']['hump_sections'][0][0]}, bay depth={D['body']['bay']['depth']} -> x_floor={D['body']['hump_sections'][0][0]+D['body']['bay']['depth']}, x_floor_in={D['body']['hump_sections'][0][0]+D['body']['bay']['depth']+D['body']['bay']['floor_t']}")
    print(f"  ESP32 USB-C front x = {D['layout']['esp32_board']['pcb_rear_x'] - C['esp32s3_cam_board']['usb_c']['overhang']:.2f} mm (bay x_floor = -42.0, x_floor_in = -40.8)")
    print(f"  TP4056 USB-C front x = {D['layout']['tp4056']['center'][0] - C['tp4056_typec']['L']/2 - C['tp4056_typec']['usb_c']['overhang']:.2f} mm (bay x_floor = -42.0, x_floor_in = -40.8)")

if __name__ == "__main__":
    main()
