"""body_shell v2: than "mai rua" (pebble / turtle-back) = loft B-spline qua cac mat cat YZ (body.hump_sections)
+ mui thap phia truoc (deck) giua 2 dai xich. Mat truoc u lung la hoc cong (cradle) = bao quet cua dau tren toan
hanh trinh gat + khe nest_gap, nen dau "long" sat vao lung o moi tu the.

Chi tiet: body_outer_shell (vo, gom 2 cot co), upper_tray (khay tren: TP4056, MAX98357, perfboard, cong tac),
back_strip (dai vuot ve tren dinh lung, lap phang mat vo, giau khe loa ben duoi).
Mat sau: hoc cong lom (bay) vien vat, gom USB-C ESP32 (qua ong dan), USB-C TP4056 va can gat cong tac.
"""
from __future__ import annotations

import math
from functools import lru_cache

import cadquery as cq

import head
import neck
from common import (C, D, FIT, M2, WALL, axle, box, cut_all, cyl, drivetrain_geom, lift_geom, poly_prism_xz,
                    profile_prism, rrect_prism, union_all)

B = D["body"]
L = D["layout"]
ZB = B["ZB"]
HW_N = D["chassis"]["half_w"]  # nua be rong phan hep (giua 2 dai xich)


# ---------------------------------------------------------------- u lung (loft)
def _sec_wire(x, w, zb, top, r) -> cq.Wire:
    V = lambda y, z: cq.Vector(x, y, z)
    c = math.cos(math.pi / 4)
    e = [cq.Edge.makeLine(V(-w, zb), V(w, zb)),
         cq.Edge.makeLine(V(w, zb), V(w, top - r)),
         cq.Edge.makeThreePointArc(V(w, top - r), V(w - r + r * c, top - r + r * c), V(w - r, top)),
         cq.Edge.makeLine(V(w - r, top), V(-w + r, top)),
         cq.Edge.makeThreePointArc(V(-w + r, top), V(-w + r - r * c, top - r + r * c), V(-w, top - r)),
         cq.Edge.makeLine(V(-w, top - r), V(-w, zb))]
    return cq.Wire.assembleEdges(e)


@lru_cache(maxsize=None)
def hump(shrink: float = 0.0) -> cq.Shape:
    """Loft min (B-spline) qua cac mat cat; shrink > 0: thu vao trong (mat trong / dai vuot ve)."""
    zb = ZB - (1.0 if shrink > 0 else 0.0)
    ws = [_sec_wire(x, w - shrink, zb, top - shrink, max(r - shrink, 0.6)) for (x, w, top, r) in B["hump_sections"]]
    return cq.Solid.makeLoft(ws, False)


def fender_z(x: float) -> float:
    """Mat duoi chan bun = dinh xich (nhanh tren) + fender_clear."""
    g = drivetrain_geom()
    _, zr, Rr = axle("rear")
    _, zf, Rf = axle("front")
    zt_r, zt_f = zr + Rr + g["outer"], zf + Rf + g["outer"]
    if x <= g["x_rear"]:
        return zt_r + B["fender_clear"]
    return zt_r + (zt_f - zt_r) * (x - g["x_rear"]) / g["a"] + B["fender_clear"]


def wedge(dz: float, y_in: float) -> cq.Shape:
    """Khoi cat phan u lung nam tren dai xich (|y| > y_in) duoi duong chan bun (+dz)."""
    xs = [-60.0, drivetrain_geom()["x_rear"], 60.0]
    pts = [(-60.0, 0.0)] + [(x, fender_z(x) + dz) for x in xs] + [(60.0, 0.0)]
    return union_all([poly_prism_xz(pts, y_in, 45.0), poly_prism_xz(pts, -45.0, -y_in)])


def deck(inner: bool = False) -> cq.Shape:
    dk = B["deck"]
    x0, x1, top = dk["x0"], dk["x1"], dk["top"]
    if inner:
        pts = [(x0 - 5, ZB - 1), (x1 - WALL, ZB - 1), (x1 - WALL, top - WALL), (x0 - 5, top - WALL)]
        side = profile_prism("XZ", pts, [0, 0, dk["nose_r"] - WALL, 0], HW_N - WALL)
        hw = HW_N - WALL
        plan = profile_prism("XY", [(x0 - 5, -hw), (x1 - WALL, -hw), (x1 - WALL, hw), (x0 - 5, hw)],
                             [0, dk["plan_r"] - WALL, dk["plan_r"] - WALL, 0], (ZB - 2, top))
    else:
        pts = [(x0, ZB), (x1, ZB), (x1, top), (x0, top)]
        side = profile_prism("XZ", pts, [0, 0, dk["nose_r"], 0], HW_N)
        plan = profile_prism("XY", [(x0, -HW_N), (x1, -HW_N), (x1, HW_N), (x0, HW_N)],
                             [0, dk["plan_r"], dk["plan_r"], 0], (ZB - 1, top + 1))
    return side.intersect(plan)


@lru_cache(maxsize=None)
def envelope() -> cq.Shape:
    """Khoi bao ngoai cua than (chua cat hoc dau)."""
    return union_all([hump(0.0).cut(wedge(0.0, HW_N)), deck(False)])


def inner_cavity() -> cq.Shape:
    x_in = B["hump_sections"][0][0] + WALL
    x_out = B["hump_sections"][-1][0] - WALL  # vach truoc u lung (mat cat loft cuoi)
    h = hump(WALL).intersect(box(x_in, -60, 0, x_out, 60, 100)).cut(wedge(WALL, HW_N - WALL))
    return union_all([h, deck(True)])


def strip_band(shrink_out: float, shrink_in: float, grow: float) -> cq.Shape:
    s = B["strip"]
    band = hump(shrink_out).cut(hump(shrink_in)) if shrink_out > 0 else hump(0.0).cut(hump(shrink_in))
    w = s["w"] + 2 * grow
    lx = s["x"][1] - s["x"][0] + 2 * grow
    tool = rrect_prism((s["x"][0] + s["x"][1]) / 2, 0, lx, w, w / 2 - 0.01, 40, 80)
    return band.intersect(tool)


def fins():
    """2 cot co (than) - duoc phep nam ngoai khoi bao than (xuyen vao dau)."""
    return [neck.post(1), neck.post(-1)]


def shell_solids():
    """(khoi bao ngoai, khoang rong trong) - dung cho kiem tra bao hinh."""
    return envelope(), inner_cavity()


# ---------------------------------------------------------------- vo than
def body_shell() -> cq.Shape:
    gap = B["nest_gap"]
    outer = envelope()
    shell = outer.cut(head.sweep_envelope(gap)).cut(inner_cavity().cut(head.sweep_envelope(gap + WALL)))
    add, sub = [], []

    # --- tru vit goc (vit M2 tu duoi day thung len)
    cb = B["corner_boss"]
    for (x, y) in D["chassis"]["corner_screws"]:
        add.append(cyl(cb["d"] / 2, cb["h"], (x, y, ZB)))
        sub.append(cyl(M2["pilot_d"] / 2, cb["h"] - 0.8, (x, y, ZB - 0.01)))

    # --- 2 cot co
    posts = fins()
    NP = B["neck_post"]
    px, pz = head.PX, head.PZ
    sub_post = [cyl(NP["access_d"] / 2, 10, (px, NP["y_inner"] - 1, pz), (0, 1, 0)),
                cyl(NP["pivot_pilot_d"] / 2, NP["t"] + 2, (px, -NP["y_inner"] + 1, pz), (0, -1, 0))]
    a = math.radians(NP["stem_deg"])
    for r in NP["horn_pilots_r"]:
        sub_post.append(cyl(NP["horn_pilot_d"] / 2, NP["t"] + 2, (px + r * math.cos(a), NP["y_inner"] - 1, pz + r * math.sin(a)), (0, 1, 0)))

    # --- mat sau: hoc lom (bay) + vat vien + san day hoc
    bay = B["bay"]
    x_rear = B["hump_sections"][0][0]
    yc, zc = (bay["y"][0] + bay["y"][1]) / 2, (bay["z"][0] + bay["z"][1]) / 2
    by, bz = bay["y"][1] - bay["y"][0], bay["z"][1] - bay["z"][0]
    x_floor = x_rear + bay["depth"]
    x_floor_in = x_floor + bay["floor_t"]
    add.append(head.rrect_prism_x(yc, zc, by + 3, bz + 3, bay["r"] + 1.5, x_rear + WALL - 0.05, x_floor_in).intersect(outer))
    sub.append(head.rrect_prism_x(yc, zc, by, bz, bay["r"], x_rear - 2, x_floor))
    ch = bay["chamfer"]
    rim = (cq.Workplane("YZ", origin=(x_rear - 0.01, yc, zc)).sketch().rect(by + 2 * ch, bz + 2 * ch).vertices().fillet(bay["r"] + ch)
           .finalize().extrude(ch + 0.01, taper=45).val())
    sub.append(rim)
    # cong USB-C: 2 cong ESP32 + 1 cong TP4056, mat cong sat mat hoc; bac lom cho dau cap + lo om vo cong
    e = C["esp32s3_cam_board"]
    eb = L["esp32_board"]
    uo, st = B["usb_opening"], B["usb_plug_step"]
    ports = [(eb["y_center"] + uy, eb["pcb_bottom_z"] + e["pcb_t"] + e["usb_c"]["H"] / 2, eb["pcb_rear_x"] - e["usb_c"]["overhang"])
             for uy in e["usb_c"]["y_centers"]]
    tp = C["tp4056_typec"]
    lt = L["tp4056"]
    ports.append((lt["center"][1], lt["center"][2] - tp["H"] / 2 + tp["pcb_t"] + tp["usb_c"]["H"] / 2,
                  lt["center"][0] - tp["L"] / 2 - tp["usb_c"]["overhang"]))
    for (py, pz_, pxf) in ports:
        sub.append(head.rrect_prism_x(py, pz_, st["W"], st["H"], st["r"], x_floor - 1, pxf))
        sub.append(head.rrect_prism_x(py, pz_, uo["W"], uo["H"], uo["r"], pxf - 0.1, x_floor_in + 0.5))
    # chan mep truoc board ESP32 (luc cam cap) + ranh cap FPC tren module
    fs_ = B["esp_front_stop"]
    for s in (1, -1):
        add.append(box(fs_["x"][0], s * fs_["y"][0], fs_["z_bottom"], fs_["x"][1], s * fs_["y"][1], 40).intersect(inner_cavity()).cut(head.sweep_envelope(gap)))
    fc = B["fpc_channel"]
    fpc_ch = box(fc["x"][0], fc["y"][0], fc["z"][0], fc["x"][1], fc["y"][1], fc["z"][1])
    sw = B["switch"]
    sub.append(head.rrect_prism_x(sw["center_yz"][0], sw["center_yz"][1], sw["slot"][0], sw["slot"][1], 0.8, x_floor - 1, x_floor_in + 0.5))

    # --- loa: vanh giu (chi phia ngoai servo nang) + khe loa an duoi mep dai vuot ve
    sp = C["spk204"]
    bs = B["speaker"]
    sx_, sy_ = bs["center_xy"]
    z0s = bs["top_z"] - sp["H"]
    zl = z0s - FIT - 0.8
    ring = cyl(sp["D"] / 2 + FIT + bs["ring_wall"], 16, (sx_, sy_, zl))
    ring = cut_all(ring, [cyl(sp["D"] / 2 + FIT, 16, (sx_, sy_, z0s - FIT)), cyl(sp["D"] / 2 - 1.5, 3, (sx_, sy_, zl - 1))])
    keep = box(-60, -60, 0, 60, bs["keep_y_max"], 100)
    add.append(ring.intersect(keep).intersect(outer))
    st = B["strip"]
    for (gx0, gx1) in st["grille_x"]:
        sub.append(box(gx0, st["grille_y"][0], z0s + 1, gx1, st["grille_y"][1], 70))

    # --- dai vuot ve: hoc lom tren dinh lung
    sub.append(strip_band(0.0, st["recess"], st["clear"]))

    # --- ga do pin (tren chan bun) + ga do khay tren
    br = B["battery_ribs"]
    lp = C["lipo_603450"]
    z_bat0 = L["battery"]["center"][2] - lp["T_swell"] / 2
    for s in (1, -1):
        add.append(box(br["x"][0], s * br["y"][0], ZB - 1, br["x"][1], s * br["y"][1], z_bat0 - FIT).intersect(outer))
    ut = B["upper_tray"]
    lg = ut["ledge"]
    for s in (1, -1):
        add.append(box(lg["x"][0], s * lg["y_in"], ut["z"][0] - lg["h"], lg["x"][1], s * 40, ut["z"][0]).intersect(outer))
    for (x, y) in ut["screws"]:
        sub.append(cyl(M2["pilot_d"] / 2, 4, (x, y, ut["z"][0] - 3.9)))

    # --- servo nang: vau bat tai + lo truc 2 ben (trai: o sung, phai: chot)
    lx, lz = lift_geom()["pivot"]
    LF = D["lift"]
    sg = C["sg90"]
    le = B["lift_servo_ears"]
    ly = LF["servo_case_y_top"]
    y_tab1 = ly - sg["H"] + sg["tab_z"] + sg["tab_t"]
    ext = (sg["tab_span"] - sg["L"]) / 2
    for hx in (lx - (-sg["shaft_offset"] - ext + sg["tab_hole_from_end"]), lx - (sg["L"] - sg["shaft_offset"] + ext - sg["tab_hole_from_end"])):
        add.append(box(hx - le["w"] / 2, y_tab1 + FIT, lz - le["h"] / 2, hx + le["w"] / 2, y_tab1 + FIT + le["t"], 80).intersect(outer))
        sub.append(cyl(M2["pilot_d"] / 2, le["t"] + 1, (hx, y_tab1 + FIT - 0.5, lz), (0, 1, 0)))
    sub.append(cyl(B["lift_wall_hole_d"] / 2, 10, (lx, 24, lz), (0, 1, 0)))
    lcb = B["lift_cbore"]
    sub.append(cyl(lcb["d"] / 2, 10, (lx, B["hump_sections"][4][1] - lcb["floor_from_wall"], lz), (0, 1, 0)))
    rb = LF["right_boss"]
    y_wi = -(B["hump_sections"][4][1] - WALL)
    add.append(cyl(rb["d"] / 2, rb["len"] + 0.5, (lx, y_wi - 0.5, lz), (0, 1, 0)))
    sub.append(cyl(B["lift_pin_hole_d"] / 2, 14, (lx, -34, lz), (0, 1, 0)))

    # --- khe cap man hinh/camera tu dau xuong board
    fs = B["fpc_slot"]
    sub.append(box(fs["x"][0], fs["y"][0], ZB + 4, fs["x"][1], fs["y"][1], 45))

    body = union_all([shell] + add)
    body = cut_all(body, sub)
    body = cut_all(body, [fpc_ch])
    body = union_all([body] + posts)
    return cut_all(body, sub_post)


def upper_tray() -> cq.Shape:
    ut = B["upper_tray"]
    z0, z1 = ut["z"]
    plate = box(ut["x"][0], -40, z0, ut["x"][1], 40, z1).intersect(hump(WALL + ut["fit"]))
    sub = [cyl(M2["clear_d"] / 2, 5, (x, y, z0 - 1)) for (x, y) in ut["screws"]]
    return cut_all(plate, sub)


def back_strip() -> cq.Shape:
    st = B["strip"]
    return strip_band(0.0, st["t"], 0.0)


def build() -> dict:
    return {
        "body_outer_shell": {"shape": body_shell(), "color": "body"},
        "upper_tray": {"shape": upper_tray(), "color": "tray"},
        "back_strip": {"shape": back_strip(), "color": "strip"},
    }


if __name__ == "__main__":
    import time
    t = time.time()
    for k, v in build().items():
        s = v["shape"]
        bb = s.BoundingBox()
        print(k, s.isValid(), len(s.Solids()), round(s.Volume(), 1),
              [round(q, 2) for q in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)], round(time.time() - t, 1))
