"""Khoi gia lap linh kien (dummy) dat tai toa do lap rap that.

Moi dummy: {"shape", "color", "group"}; group:
  fixed  = gan voi de/than (khong di chuyen)
  head   = quay theo dau (goc gat)
  lift   = quay theo tay nang
"""
from __future__ import annotations

import math

import cadquery as cq

from common import (AXIS, C, COLORS, D, ROOT, aabb, axes_box, box, cbox, compound, cyl, drivetrain_geom,
                    head_geom, lift_geom, place, union_all)

L = D["layout"]


# ---------------------------------------------------------------- local-frame component builders
def n20_local() -> cq.Shape:
    """Truc theo +x, goc = tam truc tai mat hop so."""
    n = C["n20"]
    w, h = n["W"], n["H"]
    gear = box(-n["gearbox_len"], -w / 2, -h / 2, 0, w / 2, h / 2)
    can = cyl(w / 2, n["body_len"] - n["gearbox_len"], (-n["body_len"], 0, 0), (1, 0, 0))
    can = can.intersect(box(-n["body_len"], -w / 2, -h / 2, -n["gearbox_len"], w / 2, h / 2))
    term = box(-n["body_len"] - n["terminal_len"], -3, -2, -n["body_len"], 3, 2)
    boss = cyl(n["boss_d"] / 2, n["boss_h"], (0, 0, 0), (1, 0, 0))
    shaft = cyl(n["shaft_d"] / 2, n["shaft_len"], (0, 0, 0), (1, 0, 0))
    flat = box(0, -2, n["shaft_flat"] - n["shaft_d"] / 2, n["shaft_len"] + 1, 2, 2)
    shaft = shaft.cut(flat)
    return union_all([gear, can, term, boss, shaft])


def sg90_local(with_tabs=True) -> cq.Shape:
    """Goc = truc tai mat tren vo; truc theo +z; vo keo dai theo +x (truc gan dau -x)."""
    s = C["sg90"]
    so = s["shaft_offset"]
    case = box(-so, -s["W"] / 2, -s["H"], s["L"] - so, s["W"] / 2, 0)
    parts = [case]
    if with_tabs:
        ext = (s["tab_span"] - s["L"]) / 2
        tz0 = -s["H"] + s["tab_z"]
        tab = box(-so - ext, -s["W"] / 2, tz0, s["L"] - so + ext, s["W"] / 2, tz0 + s["tab_t"])
        for hx in (-so - ext + s["tab_hole_from_end"], s["L"] - so + ext - s["tab_hole_from_end"]):
            tab = tab.cut(cyl(s["tab_hole_d"] / 2, s["tab_t"] + 1, (hx, 0, tz0 - 0.5)))
        parts.append(tab)
    parts.append(cyl(s["dome_d"] / 2, s["dome_h"], (0, 0, 0)))
    parts.append(cyl(s["spline_d"] / 2, s["spline_h"], (0, 0, s["dome_h"])))
    return union_all(parts)


def horn_local(arm_dir: float = 1.0) -> cq.Shape:
    """Sung servo 1 canh; truc theo +z, canh huong +x (arm_dir=-1: huong -x)."""
    s = C["sg90"]
    hn = s["horn"]
    z0 = s["dome_h"] + 0.2
    z1 = z0 + hn["hub_h"]
    hub = cyl(hn["hub_d"] / 2, hn["hub_h"], (0, 0, z0))
    pts = [(0, -hn["arm_w_root"] / 2), (hn["arm_len"] * arm_dir, -hn["arm_w_tip"] / 2),
           (hn["arm_len"] * arm_dir, hn["arm_w_tip"] / 2), (0, hn["arm_w_root"] / 2)]
    arm = cq.Workplane("XY", origin=(0, 0, z1 - hn["arm_t"])).polyline(pts).close().extrude(hn["arm_t"]).val()
    bore = cyl(s["spline_d"] / 2, s["dome_h"] + s["spline_h"] - z0 + 0.01, (0, 0, z0 - 0.01))  # lo then (truc servo)
    return union_all([hub, arm]).cut(bore)


def horn_outer_z() -> float:
    s = C["sg90"]
    return s["dome_h"] + 0.2 + s["horn"]["hub_h"]


def lcd_local() -> dict:
    """Goc = tam vung hien thi tren mat kinh; +z ra ngoai; +x ve phia duoi PCB (hang chan)."""
    m = C["lcd_154"]
    pl, pw = m["panel"]["L"], m["panel"]["W"]
    pcb_l, pcb_w, pcb_t = m["pcb"]["L"], m["pcb"]["W"], m["pcb"]["T"]
    T = m["module_T"]
    x0 = -pl / 2
    pcb = box(x0, -pcb_w / 2, -T, x0 + pcb_l, pcb_w / 2, -T + pcb_t)
    panel = box(-pl / 2, -pw / 2, -T + pcb_t, pl / 2, pw / 2, -0.02)
    aa = box(-m["aa"]["L"] / 2, -m["aa"]["W"] / 2, -0.02, m["aa"]["L"] / 2, m["aa"]["W"] / 2, 0)
    return {"pcb": pcb, "panel": panel, "aa": aa}


def camera_local() -> cq.Shape:
    """Goc = tam mat truoc ong kinh, +z ra phia truoc; +y len tren. Cap FPC: chi doan ra khoi than (fpc_stub),
    phan con lai cua cap 75 mm gap uon theo duong day, khong dung khoi cung."""
    k = C["ov2640_75mm"]
    stub = L["camera"]["fpc_stub"]
    bh = k["barrel"]["H"]
    barrel = cyl(k["barrel"]["D"] / 2, bh, (0, 0, -bh))
    body = box(-k["body"]["L"] / 2, -k["body"]["W"] / 2, -bh - k["body"]["H"], k["body"]["L"] / 2, k["body"]["W"] / 2, -bh)
    fpc = box(-k["fpc"]["W"] / 2, -k["body"]["W"] / 2 - stub, -bh - k["body"]["H"], k["fpc"]["W"] / 2,
              -k["body"]["W"] / 2, -bh - k["body"]["H"] + k["fpc"]["T"])
    return union_all([barrel, body, fpc])


# ---------------------------------------------------------------- placements
def build() -> dict:
    out: dict = {}

    def add(name, shape, color, group="fixed"):
        out[name] = {"shape": shape, "color": COLORS[color], "group": group}

    # pin
    b = L["battery"]
    lp = C["lipo_603450"]
    add("battery", axes_box(b["center"], (lp["L"], lp["W"], lp["T_swell"]), b["axes"]), "battery")

    # motor N20 (vi tri X lay tu hinh hoc xich)
    from chassis import cliff_positions, motor_axis
    for key in ("motor_L", "motor_R"):
        mx, mz, _, y_face, _ = motor_axis(key)
        add(key, place(n20_local(), (mx, y_face, mz), AXIS[L[key]["shaft_dir"]], (0, 0, 1)), "motor")

    # cliff TCRT5000 (cua so cam bien nhin xuong, than di len)
    t = C["tcrt5000"]
    cl = D["chassis"]["cliff"]
    for i, (x, y) in enumerate(cliff_positions()):
        sx, sy = (t["W"], t["L"]) if cl["long_axis"] == "y" else (t["L"], t["W"])
        add(f"cliff_{i}", box(x - sx / 2, y - sy / 2, cl["face_z"], x + sx / 2, y + sy / 2, cl["face_z"] + t["H"]), "black")

    # board ESP32-S3 CAM
    e = C["esp32s3_cam_board"]
    lb = L["esp32_board"]
    xr = lb["pcb_rear_x"]
    pcb_len = e["L"] - e["usb_c"]["overhang"]
    xf = xr + pcb_len
    z0 = lb["pcb_bottom_z"]
    zt = z0 + e["pcb_t"]
    hw = e["W"] / 2
    yc = lb["y_center"]
    board = [box(xr, yc - hw, z0, xf, yc + hw, zt)]
    mod = e["module"]
    board.append(box(xf - mod["offset_from_front_end"] - mod["L"], yc - mod["W"] / 2, zt,
                     xf - mod["offset_from_front_end"], yc + mod["W"] / 2, zt + mod["H"]))
    u = e["usb_c"]
    usbs = [box(xr - u["overhang"], yc + uy - u["W"] / 2, zt, xr - u["overhang"] + u["L"], yc + uy + u["W"] / 2, zt + u["H"])
            for uy in u["y_centers"]]
    f = e["fpc_conn"]
    fx = xf - f["x_from_front_end"]
    board.append(box(fx - f["L"] / 2, yc - f["W"] / 2, zt, fx + f["L"] / 2, yc + f["W"] / 2, zt + f["H"]))
    # vung linh kien mat duoi (chua 3.5 mm moi dau, 0.6 mm moi canh cho gia do)
    board.append(box(xr + 3.5, yc - hw + 0.6, z0 - e["bottom_keepout_h"], xf - 3.5, yc + hw - 0.6, z0))
    add("esp32_board", union_all(board), "pcb")
    add("esp32_usb", union_all(usbs), "metal")

    # cac module hop
    for key, comp, color in (("ads1115", "ads1115", "pcb_blue"),
                             ("drv8833", "drv8833", "red"), ("bmi160", "bmi160", "pcb_purple"),
                             ("mt3608_act", "mt3608", "pcb_blue"), ("mt3608_logic", "mt3608", "pcb_blue"),
                             ("max98357", "max98357", "pcb_purple")):
        lay = L[key]
        cc = C[comp]
        dims = (cc["L"], cc["W"], cc.get("T", cc.get("H")))
        add(key, axes_box(lay["center"], dims, lay["axes"]), color)

    # GD4: carrier PCB (STEP xuat tu KiCad, goc user 100,100 -> trung goc CAD), dat mat duoi tai z_bottom
    cp = D["carrier_pcb"]
    stp = ROOT / cp["step"]
    if stp.exists():
        shp = cq.importers.importStep(str(stp)).val()
        # KiCad STEP: mat duoi board o z = step_board_bottom_z (kiem bang xuat --board-only)
        add("carrier_pcb", shp.translate(cq.Vector(0, 0, cp["z_bottom"] - cp["step_board_bottom_z"])), "pcb")

    # TP4056 + cong USB-C nho ra phia -x
    lt = L["tp4056"]
    tp = C["tp4056_typec"]
    tpb = axes_box(lt["center"], (tp["L"], tp["W"], tp["H"]), lt["axes"])
    bb = aabb(tpb)
    uz0 = bb[2] + tp["pcb_t"]
    usb = box(bb[0] - tp["usb_c"]["overhang"], -tp["usb_c"]["W"] / 2 + lt["center"][1], uz0,
              bb[0] + 7.0, tp["usb_c"]["W"] / 2 + lt["center"][1], uz0 + tp["usb_c"]["H"])
    add("tp4056", tpb, "pcb_blue")
    add("tp4056_usb", usb.cut(tpb), "metal")

    # loa: mat loa huong len, sat mat trong nap balo
    sp = C["spk204"]
    bsp = D["body"]["speaker"]
    add("speaker", cyl(sp["D"] / 2, sp["H"], (bsp["center_xy"][0], bsp["center_xy"][1], bsp["top_z"] - sp["H"])), "speaker")

    # cong tac truot sau lung
    sw = C["ss12d06g5"]
    bs = D["body"]["switch"]
    bay = D["body"]["bay"]
    x_in = D["body"]["hump_sections"][0][0] + bay["depth"] + bay["floor_t"] + bs["set_back"]
    swb = box(x_in, bs["center_yz"][0] - sw["L"] / 2, bs["center_yz"][1] - sw["H"] / 2,
              x_in + sw["W"], bs["center_yz"][0] + sw["L"] / 2, bs["center_yz"][1] + sw["H"] / 2)
    lev = box(x_in - sw["lever"]["H"], bs["center_yz"][0] - sw["lever"]["L"] / 2, bs["center_yz"][1] - sw["lever"]["W"] / 2,
              x_in, bs["center_yz"][0] + sw["lever"]["L"] / 2, bs["center_yz"][1] + sw["lever"]["W"] / 2)
    add("switch", union_all([swb, lev]), "black")

    # ------------------------------------------------ dau (quay theo goc gat)
    hg = head_geom()
    lcd = lcd_local()
    lo = (hg["inner_front"] - D["head"]["lcd_front_gap"], 0, hg["z_center"])
    tail = AXIS[L["lcd"]["tail_dir"]]
    add("lcd_pcb", place(lcd["pcb"], lo, tail, (1, 0, 0)), "pcb", "head")
    add("lcd_panel", place(lcd["panel"], lo, tail, (1, 0, 0)), "lcd", "head")
    add("lcd_aa", place(lcd["aa"], lo, tail, (1, 0, 0)), "aa", "head")

    zs = D["head"]["lcd_center_z"] + D["head"]["sensor_dz"]
    add("camera", place(camera_local(), (L["camera"]["front_x"], L["camera"]["y"], zs), (0, 1, 0), (1, 0, 0)), "black", "head")

    tof = C["vl53l0x_gy530"]
    chip_t = 1.0
    xb_front = hg["inner_front"] - chip_t
    # board ToF lat nguoc: chip o mep duoi, ngang tam camera (doi xung qua mat)
    zb_c = zs - tof["sensor"]["from_top_edge"] + tof["L"] / 2
    tofb = box(xb_front - (tof["T"] - chip_t), L["tof"]["y"] - tof["W"] / 2, zb_c - tof["L"] / 2,
               xb_front, L["tof"]["y"] + tof["W"] / 2, zb_c + tof["L"] / 2)
    chip_z = zs
    chip = cbox(hg["inner_front"] - chip_t / 2, L["tof"]["y"], chip_z, chip_t, tof["sensor"]["L"], tof["sensor"]["W"])
    add("tof", tofb, "pcb_purple", "head")
    add("tof_chip", chip, "black", "head")

    hx, hz = hg["pivot"]
    yt = D["head"]["servo_case_y_top"]
    add("servo_head", place(sg90_local(), (hx, yt, hz), (0, 0, 1), (0, 1, 0)), "servo", "head")
    # sung servo dau gan co dinh vao cot co trai (khong quay theo dau), canh doc theo than cot
    np_ = D["body"]["neck_post"]
    ang = math.radians(np_["stem_deg"])
    add("horn_head", place(horn_local(), (hx, yt, hz), (math.cos(ang), 0, math.sin(ang)), (0, 1, 0)), "metal", "fixed")

    # ------------------------------------------------ servo nang (than) + sung (quay theo tay)
    lg = lift_geom()
    lx, lz = lg["pivot"]
    ly = D["lift"]["servo_case_y_top"]
    add("servo_lift", place(sg90_local(), (lx, ly, lz), (-1, 0, 0), (0, 1, 0)), "servo", "fixed")
    ha = lg["horn_dir"]
    add("horn_lift", place(horn_local(), (lx, ly, lz), (math.cos(ha), 0, math.sin(ha)), (0, 1, 0)), "metal", "lift")
    return out


if __name__ == "__main__":
    dm = build()
    for k, v in dm.items():
        bb = aabb(v["shape"])
        print(f"{k:14s} {v['group']:6s} " + " ".join(f"{t:7.2f}" for t in bb))
