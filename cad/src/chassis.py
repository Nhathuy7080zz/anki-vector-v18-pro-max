"""chassis_base v2: thung de (tub) giua 2 dai xich + khay module (module_tray) nam trong thung.

Bo cuc trong thung (tu duoi len): san -> 2 MT3608 nam phang -> khay module (ADS1115, DRV8833, BMI160)
-> board ESP32-S3 (gac tren cot khay phia sau + cot san phia truoc, tren mep thung).
2 motor N20 so le: trai o truc sau, phai o truc truoc. Moi kich thuoc doc tu cad/dimensions.json.
"""
from __future__ import annotations

import cadquery as cq

from common import C, D, FIT, M2, WALL, axle, box, cbox, cut_all, cyl, drivetrain_geom, fit_of, rrect_prism, union_all

CH = D["chassis"]
MT = D["module_tray"]
L = D["layout"]
G = drivetrain_geom()


def _tub_outer(z0, z1):
    s = cq.Workplane("XY", origin=(0, 0, z0)).rect(CH["x_max"] - CH["x_min"], 2 * CH["half_w"]).extrude(z1 - z0)
    s = s.edges("|Z").fillet(CH["corner_r"]).faces("<Z").edges().fillet(CH["bottom_fillet"])
    return s.val()


def motor_axis(key):
    """(x, z, sgn, y_face, y_end) cua motor: sgn = huong truc theo y."""
    m = L[key]
    xc, zc, _ = axle(m["at"])
    sgn = 1 if m["shaft_dir"] == "+y" else -1
    y_face = m["shaft_y"]
    return xc, zc, sgn, y_face, y_face - sgn * C["n20"]["body_len"]


def cliff_positions():
    cl = CH["cliff"]
    xf = G["x_front"] + cl["x_from_axle"]
    xr = G["x_rear"] - cl["x_from_axle"]
    return [(xf, cl["y"]), (xf, -cl["y"]), (xr, cl["y"]), (xr, -cl["y"])]


def _board_post(x, z_base, add):
    """Cot do mep board ESP32: de do + gai giu mep (2 ben)."""
    e = C["esp32s3_cam_board"]
    bp = MT["board_post"]
    hwb = e["W"] / 2
    zb = L["esp32_board"]["pcb_bottom_z"]
    for s in (1, -1):
        yp0 = s * (hwb + FIT)
        add.append(box(x - bp["size"] / 2, yp0, z_base - 0.01, x + bp["size"] / 2, yp0 + s * bp["size"], zb + e["pcb_t"] + 0.2 + bp["lip_t"]))
        add.append(box(x - bp["size"] / 2, s * (hwb - bp["pad_w"] + 0.3), z_base - 0.01, x + bp["size"] / 2, yp0 + s * 0.01, zb))
        add.append(box(x - bp["size"] / 2, s * (hwb - bp["hook"]), zb + e["pcb_t"] + 0.2,
                       x + bp["size"] / 2, yp0 + s * 0.01, zb + e["pcb_t"] + 0.2 + bp["lip_t"]))


def tub() -> cq.Shape:
    x0, x1, hw = CH["x_min"], CH["x_max"], CH["half_w"]
    z0, z1 = CH["z_bottom"], CH["z_top"]
    zf = z0 + D["print"]["floor"]
    outer = _tub_outer(z0, z1)
    cav = rrect_prism(0, 0, x1 - x0 - 2 * WALL, 2 * hw - 2 * WALL, CH["corner_r"] - WALL, zf, z1 + 1)
    body = outer.cut(cav)
    yi = hw - WALL
    add, sub = [], []
    n20 = C["n20"]

    # --- cam bien chong roi (TCRT5000 nhin xuong) + khoi bao quanh
    t = C["tcrt5000"]
    cl = CH["cliff"]
    f = fit_of("tcrt5000")
    sx, sy = (t["W"], t["L"]) if cl["long_axis"] == "y" else (t["L"], t["W"])
    bw = cl["block_wall"]
    for (x, y) in cliff_positions():
        px0, px1 = x - sx / 2 - f, x + sx / 2 + f
        py0, py1 = y - sy / 2 - f, y + sy / 2 + f
        add.append(box(px0 - bw, py0 - bw, zf - 0.01, px1 + bw, py1 + bw, cl["block_top_z"]))
        sub.append(box(px0, py0, cl["face_z"], px1, py1, cl["block_top_z"] + 1))
        wx, wy = (cl["window"][1], cl["window"][0]) if cl["long_axis"] == "y" else cl["window"]
        sub.append(cbox(x, y, (z0 + cl["face_z"]) / 2, wx, wy, cl["face_z"] - z0 + 0.2))

    # --- tru vit goc (M2 tu duoi len than, dau vit chim)
    for (x, y) in CH["corner_screws"]:
        add.append(cyl(CH["corner_screw_d"] / 2, z1 - z0 - 0.5, (x, y, z0 + 0.5)))
        sub.append(cyl(M2["clear_d"] / 2, z1 - z0 + 2, (x, y, z0 - 1)))
        sub.append(cyl(M2["cbore_d"] / 2, CH["cbore_top_z"] - z0 + 1, (x, y, z0 - 1)))

    # --- motor: ray kep 2 ben (theo x), de do, chan cuoi, lo bac truc qua vach
    rt = CH["motor_rail_t"]
    for key in ("motor_L", "motor_R"):
        mx, mz, sgn, y_face, y_end = motor_axis(key)
        zr = mz + CH["motor_rail_above_axle"]
        for s in (1, -1):
            xr = mx + s * (n20["W"] / 2 + FIT)
            add.append(box(xr, y_end + sgn * 1.0, zf - 0.01, xr + s * rt["inner"], y_face + sgn * 0.5, zr))
        if mz - n20["H"] / 2 - FIT > zf + 0.2:  # motor truoc nam cao hon san -> de do
            add.append(box(mx - CH["motor_saddle_w"] / 2, y_end + sgn * 1.0, zf - 0.01, mx + CH["motor_saddle_w"] / 2,
                           y_face + sgn * 0.5, mz - n20["H"] / 2 - FIT))
        es = CH["motor_end_stop"]
        y_st = y_end - sgn * (n20["terminal_len"] + FIT)
        for dx in (-es["x_off"], es["x_off"]):
            add.append(box(mx + dx - es["w"] / 2, y_st, zf - 0.01, mx + dx + es["w"] / 2, y_st - sgn * es["t"], mz))
        sub.append(cyl((n20["boss_d"] + 0.6) / 2, WALL + 2, (mx, sgn * (yi - 1), mz), (0, sgn, 0)))

    # --- truc nhong bi dong (truc nhua D6 tren vach ngoai, vit M2 + long den giu nhong)
    sp = D["drivetrain"]["sprocket"]
    stubs = []
    for side, tag in ((1, "left"), (-1, "right")):
        drv = D["drivetrain"]["driven"][tag]
        idl = "rear" if drv == "front" else "front"
        xi, zi, _ = axle(idl)
        y0 = side * (hw - 0.5)
        ln = sp["idler_stub_end_y"] - (hw - 0.5)
        stubs.append(cyl(sp["idler_stub_d"] / 2, ln, (xi, y0, zi), (0, side, 0)))
        sub.append(cyl(M2["pilot_d"] / 2, 7.0, (xi, side * (sp["idler_stub_end_y"] - 6.5), zi), (0, side, 0)))

    # --- gan do khay module tren vach doc
    tr = CH["tray_rib"]
    for s in (1, -1):
        add.append(box(-tr["x_half"], s * tr["y_in"], MT["z"][0] - tr["h"], tr["x_half"], s * (yi + 0.5), MT["z"][0]))
    # --- goi do mep sau board ESP32 (noi vao vach sau thung)
    lg_ = CH["esp_rear_ledge"]
    zb_ = L["esp32_board"]["pcb_bottom_z"]
    add.append(box(lg_["wall_x"], -lg_["y_half"], lg_["z_bottom"], lg_["x"][1], lg_["y_half"], z1))
    add.append(box(lg_["x"][0], -lg_["y_half"], z1 - 0.01, lg_["x"][1], lg_["y_half"], zb_))
    if CH["board_posts"]["x_front"] is not None:
        _board_post(CH["board_posts"]["x_front"], zf, add)

    body = union_all([body] + add)
    body = body.intersect(_tub_outer(z0, z1 + 5))  # cot board duoc phep vuot mep tren
    body = union_all([body] + stubs)
    return cut_all(body, sub)


def module_tray() -> cq.Shape:
    z0, z1 = MT["z"]
    plate = rrect_prism(0, 0, 2 * MT["x_half"], 2 * MT["y_half"], MT["corner_r"], z0, z1)
    add, sub = [], []
    for (x, y, lx, wy) in MT["wire_slots"]:
        sub.append(rrect_prism(x, y, lx, wy, min(wy, lx) / 2 - 0.01, z0 - 1, z1 + 1))
    for (x, y) in MT["screws"]:
        sub.append(cyl(M2["clear_d"] / 2, z1 - z0 + 2, (x, y, z0 - 1)))
    _board_post(MT["board_post_x"], z1, add)
    # chan dau -x cho tung module (khong vuot ra mep khay / ray motor)
    mg = MT["module_guide"]
    for key, comp in (("ads1115", "ads1115"), ("bmi160", "bmi160")):
        cc = C[comp]
        size = {"x": 0.0, "y": 0.0, "z": 0.0}
        for d_, a_ in zip((cc["L"], cc["W"], cc.get("T", 0)), L[key]["axes"]):
            size[a_] = d_
        cx0, cy0 = L[key]["center"][0], L[key]["center"][1]
        x0 = cx0 - size["x"] / 2 - FIT
        add.append(box(x0 - mg["t"], cy0 - size["y"] / 2 + 1, z1 - 0.01, x0, cy0 + size["y"] / 2 - 1, z1 + mg["h"]))
    s = union_all([plate] + add)
    return cut_all(s, sub)


def build() -> dict:
    return {
        "tub": {"shape": tub(), "color": "chassis"},
        "module_tray": {"shape": module_tray(), "color": "tray_dark"},
    }


if __name__ == "__main__":
    for k, v in build().items():
        s = v["shape"]
        bb = s.BoundingBox()
        print(k, s.isValid(), len(s.Solids()), round(s.Volume(), 1),
              [round(t, 2) for t in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)])
