"""head_housing v2: dau sau kieu CRT / mu phi hanh gia, lung cong dong tam truc gat (R back_r) de "long" vao
hoc lung cua than; mat truoc phu tam visor den cong nhe (visor) gan het be ngang.

Chi tiet: head_shell (vo truoc), head_back_cover (nap lung, tach tai split_x), visor (tam mat den).
Servo SG90 dung thang trong dau, truc +Y tai pivot; sung bat vao cot co trai (than). Ben phai: vit M2 qua vau dau
vao cot co phai. Camera + ToF doi xung o 2 goc duoi visor (cam), man hinh o giua.
Khe cot co = quet cot co (neck.post, phong to sweep_clear) qua toan bo hanh trinh gat.
Hinh dung o tu the trung tinh (goc gat 0); lap rap quay quanh truc // Y qua pivot.
"""
from __future__ import annotations

import math
from functools import lru_cache

import cadquery as cq

import neck
from common import C, D, FIT, M2, WALL, box, cbox, cut_all, cyl, head_geom, profile_prism, rot_y, rrect_prism, union_all

H = D["head"]
G = head_geom()
PX, PZ = G["pivot"]
L = D["layout"]


# ---------------------------------------------------------------- bien dang
def _arc(c, r, a0, a1):
    """Cung tron tam c (x, z), ban kinh r, tu goc a0 den a1 (deg) - tra ve Edge trong mat XZ (y=0)."""
    am = (a0 + a1) / 2
    P = lambda a: cq.Vector(c[0] + r * math.cos(math.radians(a)), 0, c[1] + r * math.sin(math.radians(a)))
    return cq.Edge.makeThreePointArc(P(a0), P(am), P(a1))


def side_wire() -> cq.Wire:
    """Bien dang nhin ngang (XZ): mat truoc phang, day phang, lung = cung R quanh truc gat, doan doc len
    tiep tuyen + bo goc tren-sau, nap phang."""
    xf, zb, zt = H["x_face"], H["z_bottom"], H["z_bottom"] + H["H"]
    R, rf, rbb, rtb = H["back_r"], H["front_r"], H["bottom_back_r"], H["top_back_r"]
    at = math.radians(H["back_arc_top_deg"])
    V = lambda x, z: cq.Vector(x, 0, z)
    E = []
    # bo goc truoc-duoi
    E.append(_arc((xf - rf, zb + rf), rf, 0, -90))
    # bo goc day-lung (tiep xuc day va cung R)
    cbz = zb + rbb
    cbx = PX - math.sqrt((R - rbb) ** 2 - (PZ - cbz) ** 2)
    E.append(cq.Edge.makeLine(V(xf - rf, zb), V(cbx, zb)))
    ab = math.degrees(math.atan2(cbz - PZ, cbx - PX))  # huong tam goc bo -> tiep diem tren cung R
    E.append(_arc((cbx, cbz), rbb, -90, ab - 360 if ab > 0 else ab))
    # cung lung R quanh truc gat: tu ab (duoi-sau) len back_arc_top_deg
    a_start = ab + 360 if ab < 0 else ab
    E.append(_arc((PX, PZ), R, a_start, H["back_arc_top_deg"]))
    # doan tiep tuyen huong len-truoc + bo goc tren-sau
    T = (PX + R * math.cos(at), PZ + R * math.sin(at))
    d = (math.sin(at), -math.cos(at))
    n_in = (d[1], -d[0])  # phap tuyen vao trong
    s = (zt - rtb - T[1] - rtb * n_in[1]) / d[1]
    Lp = (T[0] + s * d[0], T[1] + s * d[1])
    Ct = (Lp[0] + rtb * n_in[0], Lp[1] + rtb * n_in[1])
    E.append(cq.Edge.makeLine(V(*T), V(*Lp)))
    a_l = math.degrees(math.atan2(Lp[1] - Ct[1], Lp[0] - Ct[0]))
    E.append(_arc(Ct, rtb, a_l, 90))
    E.append(cq.Edge.makeLine(V(Ct[0], zt), V(xf - rf, zt)))
    E.append(_arc((xf - rf, zt - rf), rf, 90, 0))
    E.append(cq.Edge.makeLine(V(xf, zt - rf), V(xf, zb + rf)))
    return cq.Wire.assembleEdges(E)


def _side_prism(offset=0.0, span=60.0):
    w = side_wire()
    if offset:
        w = w.offset2D(offset, "arc")[0]
    f = cq.Face.makeFromWires(w).translate(cq.Vector(0, -span, 0))
    return cq.Solid.extrudeLinear(f, cq.Vector(0, 2 * span, 0))


def _plan_pts():
    hw, pl = H["W"] / 2, H["plan"]
    xf, xb = H["x_face"], G["x_back"] - 2.0
    return ([(xf, -hw), (xf, hw), (pl["taper_from_x"], hw), (xb, pl["back_half_w"]), (xb, -pl["back_half_w"]),
             (pl["taper_from_x"], -hw)], [pl["front_r"], pl["front_r"], 25.0, 0, 0, 25.0])


def _front_pts():
    hw, zb, zt = H["W"] / 2, H["z_bottom"], H["z_bottom"] + H["H"]
    r = H["front_view_r"]
    return [(-hw, zb), (hw, zb), (hw, zt), (-hw, zt)], [r, r, r, r]


@lru_cache(maxsize=None)
def outer_solid(grow: float = 0.0, fillet: bool = True) -> cq.Shape:
    """Khoi ngoai dau = giao 3 lang tru bo goc (ngang, bang, dien); grow > 0 phong to (dao cat hoc lung)."""
    side = _side_prism(grow)
    pp, pr = _plan_pts()
    plan = profile_prism("XY", pp, pr, (H["z_bottom"] - 10, H["z_bottom"] + H["H"] + 10), offset=grow)
    fp, fr = _front_pts()
    front = profile_prism("YZ", fp, fr, 80.0, offset=grow)
    s = side.intersect(plan).intersect(front).clean()
    if fillet and not grow and H.get("edge_fillet", 0) > 0:
        try:
            f = s.fillet(H["edge_fillet"], s.Edges())
            if f.isValid():
                s = f
        except Exception:
            pass
    return s


def inner_solid() -> cq.Shape:
    side = _side_prism(-WALL)
    pp, pr = _plan_pts()
    plan = profile_prism("XY", pp, pr, (H["z_bottom"] - 10, H["z_bottom"] + H["H"] + 10), offset=-WALL)
    fp, fr = _front_pts()
    front = profile_prism("YZ", fp, fr, 80.0, offset=-WALL)
    cut_front = box(-50, -50, 0, G["inner_front"], 50, 120)
    return side.intersect(plan).intersect(front).intersect(cut_front).clean()


@lru_cache(maxsize=None)
def sweep_envelope(grow: float, step: float = 5.0) -> cq.Shape:
    """Hop cac vi tri dau (phong to grow) tren toan hanh trinh gat -> dao cat hoc lung cua than."""
    t0, t1 = H["tilt_deg"]["min"], H["tilt_deg"]["max"]
    n = max(1, int(math.ceil((t1 - t0) / step)))
    base = outer_solid(grow, False)
    return union_all([rot_y(base, (PX, PZ), t0 + (t1 - t0) * k / n) for k in range(n + 1)])


def post_slot_tool() -> cq.Shape:
    """Quet 2 cot co (phong to sweep_clear) trong he toa do dau qua hanh trinh gat."""
    t0, t1 = H["tilt_deg"]["min"], H["tilt_deg"]["max"]
    g = D["body"]["neck_post"]["sweep_clear"]
    # sung servo dau gan co dinh tren cot trai -> cung quet (phong to g)
    sg = C["sg90"]
    hn = sg["horn"]
    y0 = H["servo_case_y_top"] + sg["dome_h"] + 0.2 - g
    y1 = y0 + hn["hub_h"] + 2 * g
    horn = union_all([cyl(hn["hub_d"] / 2 + g, y1 - y0, (PX, y0, PZ), (0, 1, 0)),
                      rot_y(box(PX, y0, PZ - hn["arm_w_root"] / 2 - g, PX + hn["arm_len"] + g, y1, PZ + hn["arm_w_root"] / 2 + g),
                            (PX, PZ), D["body"]["neck_post"]["stem_deg"])])
    posts = union_all([neck.post(1, g), neck.post(-1, g), horn])
    step = 2.5
    n = max(1, int(math.ceil((t1 - t0) / step)))
    return union_all([rot_y(posts, (PX, PZ), -(t0 + (t1 - t0) * k / n)) for k in range(n + 1)])


# ---------------------------------------------------------------- chi tiet
def _sensor_z():
    return H["lcd_center_z"] + H["sensor_dz"]


def visor_profile_tool(t0, t1, grow=0.0):
    v = H["visor"]
    return rrect_prism_x(0.0, H["lcd_center_z"], v["W"] + 2 * grow, v["H"] + 2 * grow, v["r"] + grow, t0, t1)


def rrect_prism_x(yc, zc, sy, sz, r, x0, x1) -> cq.Shape:
    """Lang tru chu nhat bo goc nam trong mat YZ, dun theo X tu x0 den x1."""
    r = min(r, sy / 2 - 1e-3, sz / 2 - 1e-3)
    s = cq.Workplane("YZ", origin=(x0, yc, zc)).rect(sy, sz).extrude(x1 - x0)
    if r > 0.05:
        s = s.edges("|X").fillet(r)
    return s.val()


def head_parts() -> dict:
    xf = H["x_face"]
    zs = _sensor_z()
    v = H["visor"]
    outer = outer_solid()
    shell = outer.cut(inner_solid())
    add, sub = [], []

    # --- hoc lap visor + cua so man hinh + lo camera/ToF qua vach truoc
    floor_x = xf - v["recess"]
    sub.append(visor_profile_tool(floor_x, xf + 5, v["fit"]))
    w = H["window"]
    we = H["window_shell_extra"]
    sub.append(rrect_prism_x(0, H["lcd_center_z"], w["W"] + 2 * we, w["H"] + 2 * we, w["r"] + we, G["inner_front"] - 1, xf + 1))
    cy = L["camera"]["y"]
    sub.append(cyl(H["camera_lens_hole_d"] / 2, 8, (G["inner_front"] - 3, cy, zs), (1, 0, 0)))
    tof = C["vl53l0x_gy530"]
    tw = H["tof_window"]
    sub.append(rrect_prism_x(L["tof"]["y"], zs, tw["W"], tw["H"], tw["r"], G["inner_front"] - 1, xf + 1))
    # --- hoc nap truc 2 ben (che vit truc phai / lo vao vit servo trai)
    pc = H["pivot_cap"]
    for sgn in (1, -1):
        sub.append(cyl(pc["d"] / 2 + FIT, pc["recess"] + 1, (PX, sgn * (H["W"] / 2 + 1), PZ), (0, -sgn, 0)))

    # --- kep LCD (moc sau PCB, tren va duoi)
    m = C["lcd_154"]
    lc = H["lcd_clips"]
    pcb_back = G["inner_front"] - H["lcd_front_gap"] - m["module_T"]
    zc = H["lcd_center_z"]
    z_lo, z_hi = zc - m["pcb"]["W"] / 2, zc + m["pcb"]["W"] / 2
    zin_b, zin_t = H["z_bottom"] + WALL, H["z_bottom"] + H["H"] - WALL
    for (y0, y1) in lc["y"]:
        add.append(box(pcb_back - 2.0, y0, zin_b - 0.5, pcb_back - FIT + 0.29, y1, z_lo + lc["overlap"]))
        add.append(box(pcb_back - 2.0, y0, z_hi - lc["overlap"], pcb_back - FIT + 0.29, y1, zin_t + 0.5))
        # gan chan PCB (tranh truot ra truoc qua cua so) - nam ngoai vung panel
        add.append(box(pcb_back + m["pcb"]["T"] + FIT, y0, zin_b - 0.5, G["inner_front"] + 0.1, y1, z_lo - FIT))
        add.append(box(pcb_back + m["pcb"]["T"] + FIT, y0, z_hi + FIT, G["inner_front"] + 0.1, y1, zin_t + 0.5))

    # --- vau giu tai servo dau (tai nam o y = y_top - H + tab_z)
    sg = C["sg90"]
    se = H["servo_ears"]
    yt = H["servo_case_y_top"]
    y_tab1 = yt - sg["H"] + sg["tab_z"] + sg["tab_t"]
    ext = (sg["tab_span"] - sg["L"]) / 2
    z_tab_lo = PZ - sg["shaft_offset"] - ext
    z_tab_hi = PZ + sg["L"] - sg["shaft_offset"] + ext
    for zh, za, zb_ in ((z_tab_lo + sg["tab_hole_from_end"], zin_b - 0.5, PZ - sg["shaft_offset"] - FIT),
                        (z_tab_hi - sg["tab_hole_from_end"], PZ + sg["L"] - sg["shaft_offset"] + FIT, zin_t + 0.5)):
        add.append(box(PX - se["w"] / 2, y_tab1 + FIT, za, PX + se["w"] / 2, y_tab1 + FIT + se["t"], zb_))
        sub.append(cyl(M2["pilot_d"] / 2, se["t"] + 1, (PX, y_tab1 + FIT - 0.5, zh), (0, 1, 0)))

    # --- vau truc phai (vit M2 vao cot co phai) + lo vao vit truc servo ben trai
    NP = D["body"]["neck_post"]
    hw_in = H["W"] / 2 - WALL
    y_post = -(NP["y_inner"] + NP["t"])
    add.append(cyl(H["pivot_boss_d"] / 2, hw_in + 0.5 - (-y_post) - FIT, (PX, -(hw_in + 0.5), PZ), (0, 1, 0)))
    sub.append(cyl(M2["clear_d"] / 2, 20, (PX, -40, PZ), (0, 1, 0)))
    sub.append(cyl(M2["cbore_d"] / 2, 2.2, (PX, -(H["W"] / 2 + 1), PZ), (0, 1, 0)))
    sub.append(cyl(H["side_access_d"] / 2, 6, (PX, hw_in - 1, PZ), (0, 1, 0)))

    # --- tru vit nap lung (vit M2 theo X tu nap vao vo truoc)
    sx = H["split_x"]
    for (y, z) in H["cap_screws"]:
        sgn = 1 if y > 0 else -1
        x0b = G["x_back"] - 1
        add.append(cyl(H["cap_boss_d"] / 2, sx + H["cap_boss_len"] - x0b, (x0b, y, z), (1, 0, 0)))
        add.append(box(x0b, y + sgn * 1.0, z - 1.5, sx + H["cap_boss_len"], sgn * (hw_in + 0.5), z + 1.5))
        sub.append(cyl(M2["pilot_d"] / 2, H["cap_boss_len"] + 0.5, (sx - 0.01, y, z), (1, 0, 0)))

    # --- lo day xuong than (cap LCD + camera)
    wh = H["wire_hole"]
    sub.append(box(wh["x"][0], wh["y"][0], H["z_bottom"] - 1, wh["x"][1], wh["y"][1], H["z_bottom"] + WALL + 1))

    body = union_all([shell] + add).intersect(outer)
    body = cut_all(body, sub + [post_slot_tool()])

    split = box(sx, -60, 0, 100, 60, 120)
    front = body.intersect(split)
    back = body.cut(split)
    # lo vit + ho dau vit tren nap
    csub = []
    for (y, z) in H["cap_screws"]:
        csub.append(cyl(M2["clear_d"] / 2, 30, (sx - 29.9, y, z), (1, 0, 0)))
        csub.append(cyl(M2["cbore_d"] / 2, sx - 6.0 - (G["x_back"] - 20), (G["x_back"] - 20, y, z), (1, 0, 0)))
    back = cut_all(back, csub)
    # vau ho tro dau vit tren nap
    return {"head_shell": front, "head_back_cover": back}


def visor() -> cq.Shape:
    """Tam mat den: phang sau, mat truoc cong tru R lon (phong 'bulge' o giua), lo man hinh/camera/ToF."""
    v = H["visor"]
    xf = H["x_face"]
    floor_x = xf - v["recess"]
    plate = visor_profile_tool(floor_x, xf + v["bulge"] + 1)
    xc = xf + v["bulge"] - v["R"]
    cylr = cyl(v["R"], 120, (xc, 0, 0), (0, 0, 1))
    s = plate.intersect(cylr)
    zs = _sensor_z()
    w = H["window"]
    sub = [rrect_prism_x(0, H["lcd_center_z"], w["W"], w["H"], w["r"], floor_x - 1, xf + 5)]
    sub.append(cyl(H["camera_lens_hole_d"] / 2, 8, (floor_x - 1, L["camera"]["y"], zs), (1, 0, 0)))
    # vat mieng lo camera theo goc nhin (FOV)
    fl = math.radians(H["camera_flare_half_angle_deg"])
    r0 = H["camera_lens_hole_d"] / 2
    h = 3.0
    cone = cq.Solid.makeCone(r0, r0 + h * math.tan(fl), h, cq.Vector(xf, L["camera"]["y"], zs), cq.Vector(1, 0, 0))
    sub.append(cone)
    tof = C["vl53l0x_gy530"]
    tw = H["tof_window"]
    sub.append(rrect_prism_x(L["tof"]["y"], zs, tw["W"], tw["H"], tw["r"], floor_x - 1, xf + 5))
    return cut_all(s, sub)


def pivot_cap(side: int) -> cq.Shape:
    """Nap tron truc gat (2 ben dau) - lap ep vao hoc tren vach dau."""
    pc = H["pivot_cap"]
    y0 = side * (H["W"] / 2 - pc["recess"])
    c = cyl(pc["d"] / 2, pc["t"], (PX, y0, PZ), (0, side, 0))
    try:
        c = cq.Workplane().add(c).faces(">Y" if side > 0 else "<Y").edges().fillet(0.3).val()
    except Exception:
        pass
    return c


def build() -> dict:
    hp = head_parts()
    return {
        "head_shell": {"shape": hp["head_shell"], "color": "head"},
        "head_back_cover": {"shape": hp["head_back_cover"], "color": "head"},
        "visor": {"shape": visor(), "color": "face"},
        "pivot_cap_L": {"shape": pivot_cap(1), "color": "strip"},
        "pivot_cap_R": {"shape": pivot_cap(-1), "color": "strip"},
    }


if __name__ == "__main__":
    import time
    t = time.time()
    o = outer_solid()
    print("outer valid", o.isValid(), "vol", round(o.Volume(), 1), [round(v, 2) for v in (o.BoundingBox().xmin, o.BoundingBox().xmax, o.BoundingBox().zmin, o.BoundingBox().zmax)], round(time.time() - t, 1))
    for k, v in build().items():
        s = v["shape"]
        bb = s.BoundingBox()
        print(k, s.isValid(), len(s.Solids()), round(s.Volume(), 1),
              [round(q, 2) for q in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)], round(time.time() - t, 1))
