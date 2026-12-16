"""lift_arm v2: 2 tay manh cong luon (sweep B-Rep: doan thang tu vai -> khuyu, cung tron tiep tuyen om banh truoc
-> mui thanh xuc thap truoc mui xe) + thanh xuc ngang + 2 nap tron che truc (hub cap).

Tu the goc 0 = ha thap nhat. Lap rap quay quanh truc nang lift.pivot (// Y).
Tay trai: tru (boss) xuyen lo vach than, bat vit vao sung servo; tay phai: chot D6 xoay trong lo vach.
Hub tron D16 che kin lo vach than (khong lo servo / sung); nap D12 dong kin lo vit o mat ngoai hub.
"""
from __future__ import annotations

import math

import cadquery as cq

from common import C, D, FIT, box, cut_all, cyl, lift_geom, rot_y, union_all

LF = D["lift"]


def _arm(y0, y1) -> cq.Shape:
    px, pz = lift_geom()["pivot"]
    kx, kz = LF["knee"]
    tx, tz = LF["tip"]
    yc = (y0 + y1) / 2
    path = cq.Workplane("XZ", origin=(0, yc, 0)).moveTo(px, pz).lineTo(kx, kz).tangentArcPoint((tx, tz), relative=False)
    d = cq.Vector(kx - px, 0, kz - pz).normalized()
    prof = (cq.Workplane(cq.Plane(cq.Vector(px, yc, pz), cq.Vector(0, 1, 0), d))
            .sketch().rect(y1 - y0, LF["arm_h"]).vertices().fillet(LF["arm_r"]).finalize())
    return prof.sweep(path, transition="round").val()


def _paddle(r_hub, length, half_w, r_end, y0, y1, ha) -> cq.Shape:
    """Hinh 'mai cheo' quanh truc: tron r_hub + than thuon doc huong ha, dun theo Y tu y0 den y1."""
    px, pz = lift_geom()["pivot"]
    hub = cyl(r_hub, y1 - y0, (px, y0, pz), (0, 1, 0))
    pts = [(px, pz - half_w), (px + length, pz - r_end), (px + length, pz + r_end), (px, pz + half_w)]
    body = cq.Workplane("XZ", origin=(0, y1, 0)).polyline(pts).close().extrude(y1 - y0).val()
    tip = cyl(r_end, y1 - y0, (px + length, y0, pz), (0, 1, 0))
    return rot_y(union_all([hub, body, tip]), (px, pz), math.degrees(ha))


def horn_pocket() -> cq.Shape:
    """Hoc chua sung servo (sung that + FIT) mo ve phia vach than."""
    hn = C["sg90"]["horn"]
    y_horn_top = LF["servo_case_y_top"] + C["sg90"]["dome_h"] + 0.2 + hn["hub_h"]
    return _paddle(hn["hub_d"] / 2 + FIT, hn["arm_len"], hn["arm_w_root"] / 2 + FIT, hn["arm_w_tip"] / 2 + FIT,
                   LF["hub_y_in"] - 2.0, y_horn_top + FIT, lift_geom()["horn_dir"])


def lift_frame() -> cq.Shape:
    lg = lift_geom()
    px, pz = lg["pivot"]
    tx, tz = lg["tip"]
    ya, yb = LF["arm_y"]
    cs = LF["cross"]
    sh = LF["shroud"]
    parts = []
    for s in (1, -1):
        y0, y1 = (ya, yb) if s > 0 else (-yb, -ya)
        parts.append(_arm(y0, y1))
        hy0, hy1 = (LF["hub_y_in"], yb) if s > 0 else (-yb, -LF["hub_y_in"])
        hub = cq.Workplane("XZ", origin=(0, hy1, 0)).center(px, pz).circle(LF["hub_d"] / 2).extrude(hy1 - hy0)
        hub = hub.faces("<Y" if s < 0 else ">Y").edges().chamfer(0.8).val()
        parts.append(hub)
        # bau vai (shroud) che kin sung servo, nam giua vach than va tam tay
        sy0, sy1 = (LF["hub_y_in"], ya + 0.01) if s > 0 else (-ya - 0.01, -LF["hub_y_in"])
        parts.append(_paddle(sh["r"], sh["len"], sh["half_w"], sh["half_w"] - 1.2, sy0, sy1, lg["horn_dir"]))
    # chot phai (xoay trong lo vach than + vau trong)
    rb = LF["right_boss"]
    hw_body = D["body"]["hump_sections"][4][1]
    y_start = -LF["hub_y_in"] - 0.5
    y_end = -(hw_body - D["print"]["wall"] - rb["len"]) - 0.3
    parts.append(cyl(LF["pin_d"] / 2, y_end - y_start, (px, y_start, pz), (0, 1, 0)))
    cross = cq.Workplane("XY").box(cs["w"], 2 * yb, cs["h"]).translate((tx, 0, tz)).edges().fillet(cs["r"]).val()
    parts.append(cross)
    frame = union_all(parts)
    sub = [horn_pocket()]
    # vay hub trai lun vao hoc vach than (them sau khi cat hoc sung)
    sk = LF["skirt"]
    y_sk0 = D["body"]["hump_sections"][4][1] - sk["depth"]
    skirt = cyl(sk["od"] / 2, LF["hub_y_in"] - y_sk0 + 0.01, (px, y_sk0, pz), (0, 1, 0)).cut(
        cyl(sk["id"] / 2, LF["hub_y_in"] - y_sk0 + 1, (px, y_sk0 - 0.5, pz), (0, 1, 0)))
    for s in (1, -1):
        y_out = s * yb
        sub.append(cyl(LF["cap_d"] / 2 + FIT, LF["cap_recess"] + 0.01, (px, y_out - s * LF["cap_recess"], pz), (0, s, 0)))
    y_horn_top = LF["servo_case_y_top"] + C["sg90"]["dome_h"] + 0.2 + C["sg90"]["horn"]["hub_h"]
    sub.append(cyl(LF["center_hole_d"] / 2, yb - y_horn_top + 1, (px, y_horn_top - 0.5, pz), (0, 1, 0)))
    ha = lg["horn_dir"]
    for r in LF["horn_screw_r"]:
        sub.append(cyl(LF["horn_screw_d"] / 2, yb - y_horn_top + 1,
                       (px + r * math.cos(ha), y_horn_top - 0.5, pz + r * math.sin(ha)), (0, 1, 0)))
    return union_all([cut_all(frame, sub), skirt])


def hub_cap(side: int) -> cq.Shape:
    px, pz = lift_geom()["pivot"]
    yb = LF["arm_y"][1]
    y0 = side * (yb - LF["cap_recess"])
    c = cyl(LF["cap_d"] / 2, LF["cap_t"], (px, y0, pz), (0, side, 0))
    try:
        c = cq.Workplane().add(c).faces(">Y" if side > 0 else "<Y").edges().fillet(0.5).val()
    except Exception:
        pass
    return c


def build() -> dict:
    return {"lift_frame": {"shape": lift_frame(), "color": "lift"},
            "hub_cap_L": {"shape": hub_cap(1), "color": "strip"},
            "hub_cap_R": {"shape": hub_cap(-1), "color": "strip"}}


if __name__ == "__main__":
    from common import aabb
    for k, v in build().items():
        s = v["shape"]
        print(k, s.isValid(), len(s.Solids()), round(s.Volume(), 1), [round(q, 2) for q in aabb(s)])
