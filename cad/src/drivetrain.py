"""Bo truyen dong xich kieu Vector: nhong truoc 14 rang (R 13.89) to, nhong sau 10 rang (R 10) nho.
Ben trai: motor N20 dan nhong sau; ben phai: motor N20 dan nhong truoc (2 motor so le, khong dong truc).
30 mat xich in PLA moi ben (buoc 6.18 = mat xich cu), chot = soi filament 1.75, long den M2.

Vong xich giai so trong common._solve_track: 9 mat nhanh duoi, 9 mat nhanh tren, om 7 buoc nhong truoc,
5 buoc nhong sau -> khoang truc a = 55.35 mm, nhanh duoi nam ngang (tiep dat phang).
"""
from __future__ import annotations

import math

import cadquery as cq

from common import C, D, FIT, M2, axle, box, cyl, cut_all, drivetrain_geom, frame_loc, rot_y, union_all

DT = D["drivetrain"]
LK = DT["link"]
SP = DT["sprocket"]
G = drivetrain_geom()


# ---------------------------------------------------------------- mat xich (khung cuc bo)
def link_local() -> cq.Shape:
    """x doc theo xich (chot dau x=0, chot cuoi x=c), z huong ra ngoai vong, y ngang."""
    c = G["c"]
    t = LK["plate_t"] / 2
    kr = LK["knuckle_d"] / 2
    ib, ob = LK["inner_band"], LK["outer_band"]
    kcl = kr + LK["knuckle_clear"]
    ch = LK["center_half"]
    eg = LK["center_end_gap"]
    hw = DT["track_width"] / 2
    parts = [box(eg, -ch, -t, c - eg, ch, t)]  # tam giua
    for s in (1, -1):
        parts.append(box(kcl, s * ch, -t, c, s * ib[0], t))          # cau noi tam -> dai trong
        parts.append(box(kcl, s * ib[0], -t, c, s * ib[1], t))       # dai trong
        parts.append(box(kcl, s * ib[1], -t, c - kcl, s * ob[0], t))  # cau noi trong -> ngoai
        parts.append(box(0, s * ob[0], -t, c - kcl, s * ob[1], t))   # dai ngoai
        y0 = ib[0] if s > 0 else -ib[1]
        parts.append(cyl(kr, ib[1] - ib[0], (c, y0, 0), (0, 1, 0)))  # khop cuoi (dai trong)
        y0 = ob[0] if s > 0 else -ob[1]
        parts.append(cyl(kr, ob[1] - ob[0], (0, y0, 0), (0, 1, 0)))  # khop dau (dai ngoai)
    gl = LK["grouser_len"] / 2
    parts.append(box(c / 2 - gl, -hw, t, c / 2 + gl, hw, t + LK["grouser_h"]))
    link = union_all(parts)
    sh = LK["socket_half_len"]
    sock = box(c / 2 - sh, -ch - 0.01, -t - 0.01, c / 2 + sh, ch + 0.01, -t + LK["center_notch"])
    holes = [cyl(LK["pin_hole_d"] / 2, 2 * hw + 2, (x, -hw - 1, 0), (0, 1, 0)) for x in (0.0, c)]
    return cut_all(link, [sock] + holes)


def loop_pins():
    """Diem chot (x, z) theo chieu nguoc kim dong ho (nhin tu +y): bat dau chot day nhong sau."""
    g = G
    dt = DT
    xf, zf, R1 = axle("front")
    xr, zr, R2 = axle("rear")
    phi = g["phi"]
    t2b = -math.pi / 2 + phi
    P2b = (xr + R2 * math.cos(t2b), zr + R2 * math.sin(t2b))
    P1b = (xf, zf - R1)
    t1t = -math.pi / 2 + dt["k_front"] * g["alpha_front"]
    P1t = (xf + R1 * math.cos(t1t), zf + R1 * math.sin(t1t))
    t2t = t2b - dt["k_rear"] * g["alpha_rear"]
    P2t = (xr + R2 * math.cos(t2t), zr + R2 * math.sin(t2t))
    pts = []
    nb, nt = dt["n_bottom"], dt["n_top"]
    for i in range(nb):
        pts.append((P2b[0] + (P1b[0] - P2b[0]) * i / nb, P2b[1] + (P1b[1] - P2b[1]) * i / nb))
    for j in range(dt["k_front"]):
        th = -math.pi / 2 + j * g["alpha_front"]
        pts.append((xf + R1 * math.cos(th), zf + R1 * math.sin(th)))
    for i in range(nt):
        pts.append((P1t[0] + (P2t[0] - P1t[0]) * i / nt, P1t[1] + (P2t[1] - P1t[1]) * i / nt))
    for j in range(dt["k_rear"]):
        th = t2t + 2 * math.pi + j * g["alpha_rear"]
        pts.append((xr + R2 * math.cos(th), zr + R2 * math.sin(th)))
    return pts


# ---------------------------------------------------------------- nhong
def tooth_ring(which: str, yc) -> cq.Shape:
    """Rang hinh thang quanh truc // Y; rang nam giua 2 chot (an vao hoc mat xich)."""
    xc, zc, R = axle(which)
    n = DT["front_teeth"] if which == "front" else DT["rear_teeth"]
    step = 360.0 / n
    phase = -90.0 + step / 2 + (0.0 if which == "front" else math.degrees(G["phi"]))
    th = SP["tooth_half_w"]
    r0, r1 = R - SP["tooth_root_inset"], R - SP["tooth_tip_inset"]
    w0, w1 = SP["tooth_w_root"] / 2, SP["tooth_w_tip"] / 2
    prof = [(xc + r0, zc - w0), (xc + r1, zc - w1), (xc + r1, zc + w1), (xc + r0, zc + w0)]
    tooth = cq.Workplane("XZ", origin=(0, yc + th, 0)).polyline(prof).close().extrude(2 * th).val()
    return union_all([rot_y(tooth, (xc, zc), phase + step * k) for k in range(n)])


def sprocket(which: str, side: int, driven: bool) -> cq.Shape:
    """side=+1 ben trai (y>0), -1 ben phai. Hub phu het be rong xich; 2 vanh chan xich 2 ben."""
    xc, zc, R = axle(which)
    yc = side * G["yc"]
    hw = G["w"] / 2
    y_in = yc - side * hw  # mat trong (sat vach)
    hub = cyl(R - SP["hub_inset"], 2 * hw, (xc, yc - hw, zc), (0, 1, 0))
    body = union_all([hub, tooth_ring(which, yc)])
    n = C["n20"]
    if driven:
        r = n["shaft_d"] / 2 + SP["drive_bore_fit"] / 2
        key = "motor_L" if side > 0 else "motor_R"
        shaft_end = abs(D["layout"][key]["shaft_y"]) + n["shaft_len"]
        depth = shaft_end + 0.3 - abs(y_in)
        bore = cyl(r, depth + 0.01, (xc, y_in - side * 0.01, zc), (0, side, 0))
        flat_z = zc + (n["shaft_flat"] - n["shaft_d"] / 2) + SP["drive_bore_fit"] / 2
        bore = bore.cut(box(xc - 3, min(y_in, y_in + side * depth) - 1, flat_z, xc + 3, max(y_in, y_in + side * depth) + 1, zc + 3))
        return body.cut(bore).clean()
    y_sh = side * (SP["idler_stub_end_y"] - 0.2)
    bore = cyl(SP["idler_bore_d"] / 2, abs(y_sh - y_in) + 0.01, (xc, y_in - side * 0.01, zc), (0, side, 0))
    cb = cyl(SP["idler_cbore_d"] / 2, abs(yc + side * hw - y_sh) + 0.01, (xc, y_sh, zc), (0, side, 0))
    return cut_all(body, [bore, cb])


def washer(which: str, side) -> cq.Shape:
    xc, zc, _ = axle(which)
    y0 = side * SP["idler_stub_end_y"]
    w = cyl(SP["washer_d"] / 2, SP["washer_t"], (xc, y0, zc), (0, side, 0))
    return w.cut(cyl(M2["clear_d"] / 2, SP["washer_t"] + 1, (xc, y0 - side * 0.5, zc), (0, side, 0)))


# ---------------------------------------------------------------- lap rap bo truyen dong
def build() -> dict:
    """Tra ve dict name -> {shape, color, (loc)}."""
    out = {}
    lk = link_local()
    pins = loop_pins()
    assert len(pins) == DT["n_bottom"] + DT["n_top"] + DT["k_front"] + DT["k_rear"]
    c = G["c"]
    pin = cyl(DT["pin_d"] / 2, G["w"], (0, -G["w"] / 2, 0), (0, 1, 0))
    for side, tag in ((1, "L"), (-1, "R")):
        yc = side * G["yc"]
        drv = DT["driven"]["left" if side > 0 else "right"]
        idl = "rear" if drv == "front" else "front"
        out[f"sprocket_drive_{tag}"] = {"shape": sprocket(drv, side, True), "color": "sprocket"}
        out[f"sprocket_idler_{tag}"] = {"shape": sprocket(idl, side, False), "color": "sprocket"}
        out[f"washer_{tag}"] = {"shape": washer(idl, side), "color": "metal"}
        for i, (px, pz) in enumerate(pins):
            qx, qz = pins[(i + 1) % len(pins)]
            L_ = math.hypot(qx - px, qz - pz)
            dx, dz = (qx - px) / L_, (qz - pz) / L_
            out[f"link_{tag}_{i:02d}"] = {"shape": lk, "loc": frame_loc((px, yc, pz), (dx, 0, dz), (dz, 0, -dx)), "color": "track"}
            out[f"pin_{tag}_{i:02d}"] = {"shape": pin, "loc": cq.Location(cq.Vector(px, yc, pz)), "color": "black"}
    return out


if __name__ == "__main__":
    lk = link_local()
    print("link valid", lk.isValid(), "solids", len(lk.Solids()), "vol", round(lk.Volume(), 2))
    bb = lk.BoundingBox()
    print("link bb", [round(v, 2) for v in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)])
    dtb = build()
    for k in ("sprocket_drive_L", "sprocket_idler_L", "washer_L", "link_L_00", "link_L_13"):
        s = dtb[k]["shape"].moved(dtb[k]["loc"]) if "loc" in dtb[k] else dtb[k]["shape"]
        bb = s.BoundingBox()
        print(k, s.isValid(), len(s.Solids()), [round(v, 2) for v in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)])
    # do tiep dat: z min cua xich
    zmin = min(v["shape"].moved(v["loc"]).BoundingBox().zmin for k, v in dtb.items() if k.startswith("link"))
    print("track zmin", round(zmin, 3))
