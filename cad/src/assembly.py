"""Gom chi tiet, dat tu the (goc gat dau, goc tay nang), xuat STEP (giu cay linh kien + mau).

Nhom: fixed (de, xich, than, linh kien co dinh), head (quay quanh truc gat), lift (quay quanh truc nang).
Tu the mac dinh: dau 0 deg, tay nang ha thap nhat (lift.angle_deg.min).
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # tranh loi cap phat bo nho OpenBLAS (numpy)

import cadquery as cq

import body
import chassis
import drivetrain
import dummies
import head
import lift
from common import COLORS, D, EXPORT, head_geom, lift_geom

DEFAULT_TILT = 0.0
DEFAULT_LIFT = D["lift"]["angle_deg"]["min"]

# file STEP -> (module, nhom)
FILES = {
    "chassis_base": (chassis, "fixed"),
    "drive_train": (drivetrain, "fixed"),
    "body_shell": (body, "fixed"),
    "head_housing": (head, "head"),
    "lift_arm": (lift, "lift"),
}


def pivot_loc(center_xz, deg) -> cq.Location:
    """Quay quanh truc // Y qua (x, z); deg > 0: dau truoc (+X) ngang len (+Z). Khop common.rot_y."""
    x, z = center_xz
    return (cq.Location(cq.Vector(x, 0, z)) * cq.Location(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), -deg)
            * cq.Location(cq.Vector(-x, 0, -z)))


def build_parts() -> dict:
    """name -> {shape, rgb, group, file}. Hinh o he toa do trung tinh cua nhom."""
    P = {}
    for fname, (mod, grp) in FILES.items():
        for name, v in mod.build().items():
            loc = v.get("loc")
            P[name] = {"shape": v["shape"].moved(loc) if loc is not None else v["shape"], "base": v["shape"], "loc": loc,
                       "rgb": COLORS[v["color"]], "group": grp, "file": fname}
    for name, v in dummies.build().items():
        P["dummy_" + name] = {"shape": v["shape"], "rgb": v["color"], "group": v["group"], "file": "dummy_electronics"}
    return P


def group_loc(group: str, tilt=DEFAULT_TILT, lift_deg=DEFAULT_LIFT) -> cq.Location:
    if group == "head":
        return pivot_loc(head_geom()["pivot"], tilt)
    if group == "lift":
        return pivot_loc(lift_geom()["pivot"], lift_deg)
    return cq.Location()


def posed(P: dict, tilt=DEFAULT_TILT, lift_deg=DEFAULT_LIFT) -> dict:
    out = {}
    for n, v in P.items():
        loc = group_loc(v["group"], tilt, lift_deg)
        out[n] = v["shape"].moved(loc) if v["group"] != "fixed" else v["shape"]
    return out


def _color(rgb):
    return cq.Color(*rgb, 1.0)


def _add(asm: cq.Assembly, n: str, v: dict, gloc: cq.Location):
    """Them chi tiet; chi tiet lap lai (mat xich, chot) dung chung 1 hinh goc + Location -> STEP gon."""
    if v.get("loc") is not None:
        asm.add(v["base"], name=n, color=_color(v["rgb"]), loc=gloc * v["loc"])
    else:
        asm.add(v["shape"], name=n, color=_color(v["rgb"]), loc=gloc)


def export_all(P: dict, tilt=DEFAULT_TILT, lift_deg=DEFAULT_LIFT) -> dict:
    """Xuat 7 file STEP. File chi tiet o toa do lap rap (tu the mac dinh) de import vao Fusion la khop nhau."""
    EXPORT.mkdir(parents=True, exist_ok=True)
    paths = {}
    by_file = {}
    for n, v in P.items():
        by_file.setdefault(v["file"], []).append(n)
    for fname, names in by_file.items():
        a = cq.Assembly(name=fname)
        for n in sorted(names):
            v = P[n]
            _add(a, n, v, group_loc(v["group"], tilt, lift_deg))
        p = EXPORT / f"{fname}.step"
        a.export(str(p), "STEP")
        paths[fname] = p

    # full_assembly: cay linh kien theo cum, cum dau/tay nang la sub-assembly co Location rieng
    top = cq.Assembly(name="vector_v18_pro_max")
    subs = {
        "chassis_base": cq.Assembly(name="chassis_base"),
        "drive_train": cq.Assembly(name="drive_train"),
        "body_shell": cq.Assembly(name="body_shell"),
        "electronics": cq.Assembly(name="electronics"),
        "head": cq.Assembly(name="head", loc=group_loc("head", tilt, lift_deg)),
        "lift": cq.Assembly(name="lift", loc=group_loc("lift", tilt, lift_deg)),
    }
    for n in sorted(P):
        v = P[n]
        if v["group"] == "head":
            key = "head"
        elif v["group"] == "lift":
            key = "lift"
        elif v["file"] == "dummy_electronics":
            key = "electronics"
        else:
            key = v["file"]
        _add(subs[key], n, v, cq.Location())
    for s in subs.values():
        top.add(s)
    p = EXPORT / "full_assembly.step"
    top.export(str(p), "STEP")
    paths["full_assembly"] = p
    return paths


if __name__ == "__main__":
    import time
    t = time.time()
    P = build_parts()
    print("parts", len(P), "build", round(time.time() - t, 1), "s")
    for k, v in export_all(P).items():
        print(k, v.stat().st_size // 1024, "KB")
    print("total", round(time.time() - t, 1), "s")
