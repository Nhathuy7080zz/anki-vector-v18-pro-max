"""Cot co (neck post) - thuoc than, xuyen vao dau qua khe sau-duoi dau (an trong hoc lung).

Moi cot: dia quanh truc gat + than xien (stem_deg) chui qua khe ho giua dau va hoc lung + chan dung xuong vach than.
Cot trai mang sung servo dau (sung bat vit vao cot), cot phai mang chot truc (vit M2 qua vau dau).
grow > 0: phong to (lam dao cat khe cho dau).
"""
from __future__ import annotations

import math

from common import D, box, cyl, head_geom, rot_y, union_all

NP = D["body"]["neck_post"]


def stem_end():
    px, pz = head_geom()["pivot"]
    a = math.radians(NP["stem_deg"])
    return px + NP["stem_len"] * math.cos(a), pz + NP["stem_len"] * math.sin(a)


def post(side: int, grow: float = 0.0):
    """side=+1 cot trai (y>0), -1 cot phai."""
    px, pz = head_geom()["pivot"]
    y0, y1 = NP["y_inner"] - grow, NP["y_inner"] + NP["t"] + grow
    if side < 0:
        y0, y1 = -y1, -y0
    disk = cyl(NP["disk_r"] + grow, y1 - y0, (px, y0, pz), (0, 1, 0))
    hw = NP["stem_w"] / 2 + grow
    stem = rot_y(box(px, y0, pz - hw, px + NP["stem_len"], y1, pz + hw), (px, pz), NP["stem_deg"])
    ex, ez = stem_end()
    lw = NP["leg_w"] / 2 + grow
    leg = box(ex - lw, y0, NP["leg_bottom_z"], ex + lw, y1, ez + hw * 0.5)
    return union_all([disk, stem, leg])
