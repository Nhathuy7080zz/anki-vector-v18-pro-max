"""GD4 — sinh PCB carrier mainboard (file mode, KHONG dung SWIG/pcbnew).

Chay sau gen_schematic.py:
    .venv/Scripts/python.exe pcb/v2/tools/gen_pcb.py
Ket qua: pcb/v2/vector_mainboard/vector_mainboard.kicad_pcb (zone chua fill -> kicad-cli drc --refill-zones --save-board).

He toa do: CAD (x truoc, y trai, mm) -> PCB: X = 100 + x, Y = 100 - y.
Chi la script dung hinh ECAD, khong phai firmware.
"""
from __future__ import annotations

import copy
import heapq
import math
import os
import subprocess
import sys
import tempfile
import uuid as _uuid

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from sexp import Sym, dump, find, find_all, parse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, "..", "vector_mainboard"))
KFP = r"C:/Program Files/KiCad/10.0/share/kicad/footprints"
KCLI = r"C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
OUT = os.path.join(PRJ, "vector_mainboard.kicad_pcb")
_UNS = _uuid.UUID("6b1f0c2e-6a55-4d0e-9a59-6c6f6d000004")


def U(*key) -> str:
    """UUID co dinh theo khoa -> file on dinh giua cac lan chay."""
    return str(_uuid.uuid5(_UNS, "/".join(map(str, key))))


def P(x, y):
    return (round(100.0 + x, 4), round(100.0 - y, 4))


# ------------------------------------------------------------------------------------------------
# Quy tac (JLCPCB 2 lop) — ghi vao .kicad_pro boi ensure_project_rules() moi lan chay (ban dau dat qua Konnect
# set_design_rules/create_netclass; KiCad GUI dang mo tung ghi de file nay ve mac dinh)
# ------------------------------------------------------------------------------------------------
CLR = 0.20          # khe dong-dong
EDGE_CLR = 0.30     # dong - mep board (JLC routed edge >= 0.3)
VIA_D, VIA_H = 0.6, 0.3
W_SIG = 0.25
# Rail nguon 0.8 mm (yeu cau 0.8-1.2; 1oz ngoai ~2.4 A @ +10 C, dinh thuc te ~2 A), day pha motor N20 0.6 mm
# (dong ket <= 0.75 A), 3V3 0.5 mm. GND chi dung de tra cuu (route rieng GND_ROUTE_W + do dong 2 mat).
NET_W = {"+VBAT": 0.8, "+5V_ACT": 0.8, "GND": 1.0, "+5V_LOGIC": 0.8, "+5V_BOARD": 0.8,
         "MOT_L_A": 0.6, "MOT_L_B": 0.6, "MOT_R_A": 0.6, "MOT_R_B": 0.6, "+3V3_LOGIC": 0.5}
W_NECK = 0.4        # thu hep vao pad nho (JST-SH pitch 1.0)
GND_ROUTE_W = 0.4   # GND: route cay noi rong 0.4 cho chac lien thong, pour 2 mat phu them
NECK_R = 1.6        # ban kinh vung cho phep thu hep quanh pad cua chinh net do

# ------------------------------------------------------------------------------------------------
# Vien board (CAD). Xem docs/06 + cad/dimensions.json["carrier_pcb"].
# ------------------------------------------------------------------------------------------------
COL_C, COL_R = (-40.5, 17.0), 3.1          # cot vit goc sau (thu nho con O5.6) -> khoet r3.1
SLOT_X0, SLOT_X1, SLOT_Y = -37.459, -34.4, 16.4   # khe luon cap cliff canh cot goc
SLOT_R = 1.25


def _arc_pt(c, r, deg):
    return (c[0] + r * math.cos(math.radians(deg)), c[1] + r * math.sin(math.radians(deg)))


def outline_cad():
    """Danh sach primitive: ('L', p0, p1) | ('A', p0, pm, p1) theo CAD."""
    a0 = math.degrees(math.atan2(13.98 - COL_C[1], -41.2 - COL_C[0]))
    a1 = math.degrees(math.atan2(SLOT_Y - COL_C[1], SLOT_X0 - COL_C[0]))
    sc = (SLOT_X1 - SLOT_R, SLOT_Y + SLOT_R)
    prim = []
    prim.append(("L", (-41.2, -13.98), (-41.2, 13.98)))
    prim.append(("A", (-41.2, 13.98), _arc_pt(COL_C, COL_R, (a0 + a1) / 2), (SLOT_X0, SLOT_Y)))
    prim.append(("L", (SLOT_X0, SLOT_Y), (sc[0], SLOT_Y)))
    prim.append(("A", (sc[0], SLOT_Y), _arc_pt(sc, SLOT_R, -45), (SLOT_X1, sc[1])))
    prim.append(("L", (SLOT_X1, sc[1]), (SLOT_X1, 18.9)))
    for a, b in [((SLOT_X1, 18.9), (33.5, 18.9)), ((33.5, 18.9), (33.5, 9.8)), ((33.5, 9.8), (24.0, 9.8)),
                 ((24.0, 9.8), (24.0, 14.0)), ((24.0, 14.0), (10.5, 14.0)), ((10.5, 14.0), (10.5, -14.0)),
                 ((10.5, -14.0), (21.0, -14.0)), ((21.0, -14.0), (21.0, -18.9)), ((21.0, -18.9), (SLOT_X1, -18.9))]:
        prim.append(("L", a, b))
    cm = (COL_C[0], -COL_C[1])
    scm = (sc[0], -sc[1])
    prim.append(("L", (SLOT_X1, -18.9), (SLOT_X1, scm[1])))
    prim.append(("A", (SLOT_X1, scm[1]), _arc_pt(scm, SLOT_R, 45), (scm[0], -SLOT_Y)))
    prim.append(("L", (scm[0], -SLOT_Y), (SLOT_X0, -SLOT_Y)))
    prim.append(("A", (SLOT_X0, -SLOT_Y), _arc_pt(cm, COL_R, -(a0 + a1) / 2), (-41.2, -13.98)))
    return prim


def outline_poly(step_deg=6.0):
    """Da giac xap xi (CAD) de tinh trong/ngoai va khoang cach mep."""
    pts = []
    for pr in outline_cad():
        if pr[0] == "L":
            pts.append(pr[1])
        else:
            p0, pm, p1 = pr[1:]
            c, r = _circle3(p0, pm, p1)
            a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
            am = math.atan2(pm[1] - c[1], pm[0] - c[0])
            a1 = math.atan2(p1[1] - c[1], p1[0] - c[0])
            # chon chieu di qua am
            def norm(a):
                while a < a0:
                    a += 2 * math.pi
                return a
            ccw = norm(am) < norm(a1)
            span = (norm(a1) - a0) if ccw else -((a0 - a1) % (2 * math.pi))
            n = max(2, int(abs(math.degrees(span)) / step_deg))
            for k in range(n):
                a = a0 + span * k / n
                pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return pts


def _circle3(p0, p1, p2):
    ax, ay = p0
    bx, by = p1
    cx, cy = p2
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return (ux, uy), math.hypot(ax - ux, ay - uy)


# Vung cam dong duoi anten ESP32-S3 (module ket thuc x=17.6; them 6 mm phia truoc)
ANT_KEEPOUT = [(10.0, -13.9), (24.0, -13.9), (24.0, 13.9), (10.0, 13.9)]

# ------------------------------------------------------------------------------------------------
# Dat linh kien tay (CAD x, y, goc file KiCad, mat). Ly do tung vi tri: docs/06 muc "Bo tri".
# ------------------------------------------------------------------------------------------------
SH_Y = 16.5         # pad ngoai cung cach mep 0.30
PLACE = {
    # --- mat tren ---
    "U1": (-15.18, 0.0, 0, "F"),                 # tam 2 hang header (CAD x -15.18), hang +Y o y=+12.7
    "J10": (-29.8, SH_Y, 0, "F"),                # SPK  (MAX98357 nam tren khay +y)
    "J13": (-20.3, SH_Y, 0, "F"),                # CLIFF_L
    "J11": (-9.3, SH_Y, 0, "F"),                 # ADS1115 (gu tren)
    "H1": (-1.35, 16.45, 0, "F"),
    "J8": (2.55, 16.45, 90, "F"),                # SRV_LIFT, vung cao 17 mm; tu x 9.4 -> 24 de trong lam hanh lang
                                                 # cho +VBAT/MOT_R_x di ra nhanh +y (anten chan |y|<=13.9)
    # dai -y mat tren chua cho [-32.6,-29.4] tren 2 pad THT cua J6 (than J6 o mat duoi, Zone B)
    "J14": (-24.4, -SH_Y, 180, "F"),             # CLIFF_R
    "J9": (-12.4, -SH_Y, 180, "F"),              # HEAD_BUS
    "J1": (-3.5, -16.45, 0, "F"),                # PWR_IN (day tu SS-12D06/TP4056)
    "H2": (5.1, -16.45, 0, "F"),
    "D2": (8.98, -17.4, 0, "F"),
    "R1": (8.98, -15.2, 0, "F"),
    "H3": (12.86, -16.45, 0, "F"),
    # --- mat duoi ---
    "J6": (-32.0, -16.9, 0, "B"),                # M_L  (Zone B, sau 13 mm, sat dau day motor trai y=-6.6)
    "J7": (20.1, 15.6, 0, "B"),                  # M_R  (Zone F, ngay tren dau day motor phai y=+6.6)
    "C1": (27.25, 14.4, 0, "B"),                 # 470uF Zone F (silk tron cach mep >= 0.38)
    "J2": (-18.4, -16.45, 0, "B"),               # BOOST_ACT  (MT3608 phia -y)
    "J3": (-18.4, 16.45, 0, "B"),                # BOOST_LOGIC (MT3608 phia +y)
    "J4": (-17.6, 9.9, 0, "B"),                  # DRV_IN  (DRV8833 trong dai giua)
    "J5": (-17.6, -9.9, 0, "B"),                 # DRV_OUT
    "J12": (1.0, -9.9, 0, "B"),                  # IMU
}

# Vung cho phep dat linh kien nho mat duoi (CAD, x0, x1, y0, y1) — tren khay (sau 4.4) / tren motor_L (2.9)
BOT_REGIONS = [
    (-19.0, 6.0, 14.2, 18.6), (-19.0, 6.0, 13.75, 14.2),
    (-19.0, 19.0, -18.6, -14.2), (-19.0, 10.3, -14.2, -13.75),
    (-34.0, -19.6, 13.75, 18.6), (-27.9, -19.8, -18.6, -13.6),
    (-19.0, 0.5, 8.25, 11.6), (0.5, 9.8, 9.25, 11.6),
    (-19.0, 0.5, -11.6, -8.25), (0.5, 9.8, -11.6, -9.25),
    (-36.8, -19.6, -11.6, 11.6),
]
STANDOFF_R = 2.75   # tru do M2 duoi H1..H3 (O5) + khe
# Muc tieu dat tu dong: ref -> (ref_dich, pad_dich)
AUTO_TARGET = [
    ("D1", "J3", "3"), ("C7", "J9", "1"), ("C10", "U1", "1"), ("C11", "U1", "20"), ("C8", "J4", "1"), ("C12", "J9", "1"), ("C13", "J11", "1"),
    ("R4", "U1", "3"), ("R5", "U1", "4"), ("R2", "U1", "23"), ("R3", "U1", "23"), ("C9", "U1", "23"),
    ("R14", "J4", "7"), ("R6", "U1", "19"), ("R7", "U1", "37"), ("R8", "U1", "36"), ("R9", "U1", "24"),
    ("Q1", "U1", "34"), ("R10", "U1", "12"), ("R11", "U1", "13"), ("R12", "Q1", "1"), ("R13", "Q1", "1"),
    ("R15", "J13", "1"), ("R16", "J13", "2"), ("R17", "J14", "1"), ("R18", "J14", "2"),
    ("R19", "J11", "5"), ("R21", "J11", "6"), ("R20", "J11", "7"), ("R22", "J11", "8"),
    ("TP1", "J1", "2"), ("TP4", "J1", "1"), ("TP2", "D1", "1"), ("TP3", "U1", "1"), ("TP5", "J2", "3"),
]

# Nhan silkscreen (CAD x, y, mat, chu, goc, co chu). Mat tren: dat giua 2 hang header (silk duoi ESP, nhin thay
# khi lap rap) vi dai ngoai da kin pad; mat duoi: canh connector/pad day.
LABELS = [
    (-29.8, 10.6, "F", "SPK", 0, 1.0), (-20.3, 10.6, "F", "CLIFF_L", 0, 1.0), (-9.3, 10.6, "F", "ADS1115", 0, 1.0),
    (5.1, 10.6, "F", "SRV_LIFT", 0, 1.0), (-24.4, -10.6, "F", "CLIFF_R", 0, 1.0),
    (-12.4, -10.6, "F", "HEAD_BUS+SRV_HEAD", 0, 0.9), (-1.2, -10.6, "F", "PWR_IN", 0, 1.0),
    (-3.5, -14.45, "F", "+", 0, 0.8), (1.1, -14.45, "F", "-", 0, 0.8),
    (-26.0, -17.8, "B", "M_L", 0, 1.0), (16.3, 17.2, "B", "M_R", 0, 1.0),
]
for _k, _s in enumerate(("B+", "G", "5A", "G")):
    LABELS.append((-18.4 + 2.54 * _k, -14.3, "B", _s, 0, 0.8))
for _k, _s in enumerate(("B+", "G", "5L", "G")):
    LABELS.append((-18.4 + 2.54 * _k, 14.3, "B", _s, 0, 0.8))
for _k, _s in enumerate(("VM", "G", "IN1", "IN2", "IN3", "IN4", "SLP")):
    LABELS.append((-17.6 + 2.54 * _k, 7.7, "B", _s, 0, 0.8))
for _k, _s in enumerate(("LA", "LB", "RA", "RB")):
    LABELS.append((-17.6 + 2.54 * _k, -7.7, "B", _s, 0, 0.8))
for _k, _s in enumerate(("3V3", "G", "SCL", "SDA")):
    LABELS.append((1.0 + 2.54 * _k, -7.7, "B", _s, 0, 0.8))


def label_box(lb, pad=0.25):
    """Hop bao gan dung (PCB) cua 1 nhan, de bo tri tranh."""
    x, y, side, s, ang, size = lb
    X, Y = P(x, y)
    hw = 0.5 * len(s) * size * 0.85 + pad
    hh = 0.5 * size + pad
    return (X - hw, X + hw, Y - hh, Y + hh)



# ------------------------------------------------------------------------------------------------
# Footprint tu tao: ESP32-S3-CAM (board con han bang header 2x20)
# ------------------------------------------------------------------------------------------------
ESP_FP = "ESP32-S3-CAM_Carrier_2x20_P2.54_Row25.4"
# Chan khong dung tren carrier (camera/PSRAM/USB/UART/EN/WS2812): van han (giu co khi) nhung pad nho O1.3
# (khoan 1.0, vanh 0.15 >= JLC 0.13) -> mo khe 1.24 mm cho duong nguon di xuyen hang header.
ESP_NC_PINS = {2, 5, 6, 7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 21, 22, 30, 31, 32, 35, 38, 39}
ESP_PAD_USED, ESP_PAD_NC = 1.6, 1.3


PH_VAR = "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk"


def write_ph_variant():
    """Ban sao JST PH 2P dung cua thu vien KiCad, chi giu silk ben trong than (x -1.5..3.5, y -1.25..2.35) + cham pin 1:
    J6/J7 nam sat mep board/khe (than chia ra ngoai mep 0.1 mm o J7) -> silk vien ngoai bi cat."""
    src = os.path.join(KFP, "Connector_JST.pretty", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical.kicad_mod")
    t = parse(open(src, encoding="utf-8").read())
    out = []
    for g in t:
        if isinstance(g, list) and g and str(g[0]).startswith("fp_") and find(g, "layer") and "SilkS" in str(find(g, "layer")[1]):
            pts = [(float(find(g, k)[1]), float(find(g, k)[2])) for k in ("start", "mid", "end", "center") if find(g, k)]
            if not all(-1.5 <= x <= 3.5 and -1.25 <= y <= 2.35 for x, y in pts):
                continue
        out.append(g)
    out[1] = PH_VAR
    out.append([Sym("fp_circle"), [Sym("center"), -1.0, 1.75], [Sym("end"), -0.82, 1.75],
                [Sym("stroke"), [Sym("width"), 0.12], [Sym("type"), Sym("solid")]], [Sym("fill"), Sym("yes")],
                [Sym("layer"), "F.SilkS"]])
    for k, g in enumerate(out):
        if isinstance(g, list) and g and g[0] == "descr":
            out[k] = [Sym("descr"), "JST PH B2B-PH-K 2P (ban sao KiCad, silk vien ngoai bo do sat mep board). " + str(g[1])]
    path = os.path.join(PRJ, "lib", "vector_mainboard.pretty", PH_VAR + ".kicad_mod")
    open(path, "w", encoding="utf-8", newline="\n").write(dump(out) + "\n")


def write_esp_fp():
    """Goc = tam 2 hang header = CAD (-15.18, 0). Pad k (hang +Y CAD) o local (24.13-2.54(k-1), -12.7).
    Vien board ESP (CAD x -40.5..18.6, |y|<=13.9) = Fab + Courtyard (khong chua linh kien cao duoi board ESP)."""
    def ln(layer, w, a, b):
        return [Sym("fp_line"), [Sym("start"), *a], [Sym("end"), *b], [Sym("stroke"), [Sym("width"), w], [Sym("type"), Sym("solid")]],
                [Sym("layer"), layer]]

    def rect(layer, w, a, b):
        return [Sym("fp_rect"), [Sym("start"), *a], [Sym("end"), *b], [Sym("stroke"), [Sym("width"), w], [Sym("type"), Sym("solid")]],
                [Sym("fill"), Sym("no")], [Sym("layer"), layer]]

    def txt(kind, s, at, layer, hide=False):
        e = [Sym("property"), kind, s, [Sym("at"), at[0], at[1], 0], [Sym("layer"), layer]]
        if hide:
            e.append([Sym("hide"), Sym("yes")])
        e.append([Sym("effects"), [Sym("font"), [Sym("size"), 1, 1], [Sym("thickness"), 0.15]]])
        return e
    x0, x1, hy = -25.32, 33.78, 13.9
    fp = [Sym("footprint"), ESP_FP, [Sym("version"), 20241229], [Sym("generator"), "gd4_gen_pcb"], [Sym("layer"), "F.Cu"],
          [Sym("descr"), "Board ESP32-S3-CAM N16R8 (thegioiic) han len carrier qua header 2x20 P2.54, 2 hang cach 25.4. "
                         "Vien board ESP: 59.1x27.8 (do anh +-0.5). Module 25.5x18 cach dau truoc 1 mm, anten o dau truoc."],
          [Sym("tags"), "ESP32-S3 carrier header 2x20"],
          txt("Reference", "REF**", (0, -8.0), "F.Fab"), txt("Value", ESP_FP, (0, 8.0), "F.Fab"),
          txt("Datasheet", "", (0, 0), "F.Fab", True), txt("Description", "", (0, 0), "F.Fab", True),
          [Sym("attr"), Sym("through_hole")],
          rect("F.Fab", 0.1, (x0, -hy), (x1, hy)),
          rect("F.Fab", 0.1, (7.28, -9.0), (32.78, 9.0)),
          ln("F.Fab", 0.1, (26.78, -9.0), (26.78, 9.0)),
          rect("F.CrtYd", 0.05, (x0, -hy), (x1, hy)),
          rect("F.SilkS", 0.12, (-22.86, -13.97), (25.4, -11.43)),   # dau sau dung giua chan 19/20 (tranh pad + goc vat)
          rect("F.SilkS", 0.12, (-22.86, 11.43), (25.4, 13.97)),
          [Sym("fp_circle"), [Sym("center"), 24.13, -10.6], [Sym("end"), 24.43, -10.6],
           [Sym("stroke"), [Sym("width"), 0.12], [Sym("type"), Sym("solid")]], [Sym("fill"), Sym("yes")], [Sym("layer"), "F.SilkS"]],
          [Sym("fp_text"), Sym("user"), "ANTENNA ->", [Sym("at"), 29.5, 0, 90], [Sym("layer"), "F.Fab"],
           [Sym("effects"), [Sym("font"), [Sym("size"), 1, 1], [Sym("thickness"), 0.15]]]]]
    for k in range(1, 21):
        x = round(24.13 - 2.54 * (k - 1), 3)
        for num, y in ((k, -12.7), (k + 20, 12.7)):
            dia = ESP_PAD_NC if num in ESP_NC_PINS else ESP_PAD_USED
            fp.append([Sym("pad"), str(num), Sym("thru_hole"), Sym("rect" if num == 1 else "circle"), [Sym("at"), x, y],
                       [Sym("size"), dia, dia], [Sym("drill"), 1.0], [Sym("layers"), "*.Cu", "*.Mask"],
                       [Sym("remove_unused_layers"), Sym("no")]])
    path = os.path.join(PRJ, "lib", "vector_mainboard.pretty", ESP_FP + ".kicad_mod")
    open(path, "w", encoding="utf-8", newline="\n").write(dump(fp) + "\n")

# ------------------------------------------------------------------------------------------------
# Netlist
# ------------------------------------------------------------------------------------------------
def load_netlist():
    tmp = os.path.join(tempfile.gettempdir(), "vector_mainboard_gd4.net")
    subprocess.run([KCLI, "sch", "export", "netlist", "-o", tmp, os.path.join(PRJ, "vector_mainboard.kicad_sch")],
                   check=True, capture_output=True)
    t = parse(open(tmp, encoding="utf-8").read())
    comps = {}
    for c in find_all(find(t, "components"), "comp"):
        ref = find(c, "ref")[1]
        sp = find(c, "sheetpath")
        comps[ref] = {
            "value": find(c, "value")[1],
            "fp": find(c, "footprint")[1],
            "path": find(sp, "tstamps")[1] + find(c, "tstamps")[1],
            "sheetname": find(sp, "names")[1],
            "sheetfile": next((p[2][1] for p in find_all(c, "property") if p[1][1] == "Sheetfile"), ""),
            "description": (find(c, "description") or [None, ""])[1],
            "datasheet": next((f[2] for f in find_all(find(c, "fields"), "field")
                               if find(f, "name")[1] == "Datasheet" and len(f) > 2), ""),
        }
    nets, pin2net = {}, {}
    for n in find_all(find(t, "nets"), "net"):
        name = find(n, "name")[1]
        nodes = [(find(x, "ref")[1], find(x, "pin")[1]) for x in find_all(n, "node")]
        nets[name] = nodes
        for nd in nodes:
            pin2net[nd] = name
    return comps, nets, pin2net


# ------------------------------------------------------------------------------------------------
# Footprint
# ------------------------------------------------------------------------------------------------
def fp_path(libid):
    lib, name = libid.split(":")
    if lib == "vector_mainboard":
        return os.path.join(PRJ, "lib", "vector_mainboard.pretty", name + ".kicad_mod")
    return os.path.join(KFP, lib + ".pretty", name + ".kicad_mod")


_fp_cache = {}


def load_fp(libid):
    if libid in _fp_cache:
        return _fp_cache[libid]
    t = parse(open(fp_path(libid), encoding="utf-8").read())
    pads = []
    for p in find_all(t, "pad"):
        at = find(p, "at")
        size = find(p, "size")
        layers = [str(x) for x in find(p, "layers")[1:]]
        rr = find(p, "roundrect_rratio")
        dr = find(p, "drill")
        drill = None
        if dr is not None:
            nums = [float(x) for x in dr[1:] if not isinstance(x, list) and str(x) != "oval"]
            drill = nums[0] if nums else None
        pads.append({"num": str(p[1]), "type": str(p[2]), "shape": str(p[3]),
                     "x": float(at[1]), "y": float(at[2]), "a": float(at[3]) if len(at) > 3 else 0.0,
                     "w": float(size[1]), "h": float(size[2]), "rr": float(rr[1]) if rr else 0.0,
                     "layers": layers, "drill": drill})
    xs, ys = [], []
    for g in t:
        if not (isinstance(g, list) and g and str(g[0]).startswith("fp_")):
            continue
        lay = find(g, "layer")
        if not lay or lay[1] not in ("F.CrtYd", "F.SilkS"):   # silk cung tinh: tranh silk de len pad linh kien khac
            continue
        if g[0] == "fp_circle":
            c, e = find(g, "center"), find(g, "end")
            r = math.hypot(float(e[1]) - float(c[1]), float(e[2]) - float(c[2]))
            xs += [float(c[1]) - r, float(c[1]) + r]
            ys += [float(c[2]) - r, float(c[2]) + r]
        else:
            for k in ("start", "end", "mid"):
                q = find(g, k)
                if q:
                    xs.append(float(q[1])); ys.append(float(q[2]))
            pts = find(g, "pts")
            if pts:
                for q in find_all(pts, "xy"):
                    xs.append(float(q[1])); ys.append(float(q[2]))
    crt = (min(xs), max(xs), min(ys), max(ys)) if xs else None
    _fp_cache[libid] = {"tree": t, "pads": pads, "crt": crt}
    return _fp_cache[libid]


def xf(pl, lx, ly):
    """Toa do local footprint -> PCB tuyet doi. pl = (X, Y, phi, side)."""
    X, Y, phi, side = pl
    if side == "B":
        ly = -ly
    c, s = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    return (X + lx * c + ly * s, Y - lx * s + ly * c)


def pad_abs(pl, pad):
    X, Y, phi, side = pl
    x, y = xf(pl, pad["x"], pad["y"])
    a = (phi + pad["a"]) if side == "F" else (phi - pad["a"])
    layers = pad["layers"]
    cu = []
    for L in layers:
        if L == "*.Cu":
            cu = ["F.Cu", "B.Cu"]
            break
        if L in ("F.Cu", "B.Cu"):
            cu.append(L if side == "F" else ("B.Cu" if L == "F.Cu" else "F.Cu"))
    if pad["shape"] == "circle":
        rr = pad["w"] / 2
    elif pad["shape"] == "oval":
        rr = min(pad["w"], pad["h"]) / 2
    elif pad["shape"] == "roundrect":
        rr = pad["rr"] * min(pad["w"], pad["h"])
    else:
        rr = 0.0
    return {"x": x, "y": y, "a": a, "w": pad["w"], "h": pad["h"], "rr": rr, "cu": cu,
            "type": pad["type"], "drill": pad["drill"]}


def crt_abs(pl, crt, pad=0.0):
    pts = [xf(pl, x, y) for x in (crt[0], crt[1]) for y in (crt[2], crt[3])]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad)


# ------------------------------------------------------------------------------------------------
# Tu dat linh kien nho (mat duoi)
# ------------------------------------------------------------------------------------------------
def rect_overlap(a, b, gap=0.0):
    return not (a[1] + gap <= b[0] or b[1] + gap <= a[0] or a[3] + gap <= b[2] or b[3] + gap <= a[2])


def auto_place(comps, placed, pads_abs):
    bot_crt = [label_box(lb) for lb in LABELS if lb[2] == "B"]
    for ref, pl in placed.items():
        if pl[3] == "B":
            bot_crt.append(crt_abs(pl, load_fp(comps[ref]["fp"])["crt"]))
    tht = [p for ps in pads_abs.values() for p in ps if p["type"] == "thru_hole"]
    holes = [(placed[h][0], placed[h][1]) for h in ("H1", "H2", "H3")]
    regions = [(100 + x0, 100 + x1, 100 - y1, 100 - y0) for (x0, x1, y0, y1) in BOT_REGIONS]
    GXX, GYY = np.meshgrid(np.arange(58.5, 134.0, 0.25), np.arange(81.0, 119.0, 0.25), indexing="ij")
    cand = np.stack([GXX.ravel(), GYY.ravel()], 1)
    tht_r = [(p["x"] - p["w"] / 2 - 0.2, p["x"] + p["w"] / 2 + 0.2, p["y"] - p["h"] / 2 - 0.2, p["y"] + p["h"] / 2 + 0.2)
             for p in tht]
    for ref, tref, tpad in AUTO_TARGET:
        if ref not in comps:
            continue
        fpd = load_fp(comps[ref]["fp"])
        tgt = next(p for p in pads_abs[tref] if p["num"] == tpad)
        order = np.argsort(np.hypot(cand[:, 0] - tgt["x"], cand[:, 1] - tgt["y"]))
        best = None
        for k in order:
            gx, gy = float(cand[k, 0]), float(cand[k, 1])
            for phi in (0, 90):
                pl = (gx, gy, phi, "B")
                cr = crt_abs(pl, fpd["crt"])
                if not any(r[0] <= cr[0] and cr[1] <= r[1] and r[2] <= cr[2] and cr[3] <= r[3] for r in regions):
                    continue
                if any(rect_overlap(cr, o, 0.05) for o in bot_crt):
                    continue
                if any(rect_overlap(cr, r) for r in tht_r):
                    continue
                if any(_rect_circle(cr, h, STANDOFF_R) for h in holes):
                    continue
                best = (0, pl, cr)
                break
            if best:
                break
        if not best:
            raise SystemExit(f"auto_place: khong co cho cho {ref}")
        placed[ref] = best[1]
        bot_crt.append(best[2])
        pads_abs[ref] = [dict(pad_abs(best[1], p), num=p["num"], ref=ref) for p in fpd["pads"]]


def _rect_circle(r, c, rad):
    cx = min(max(c[0], r[0]), r[1])
    cy = min(max(c[1], r[2]), r[3])
    return math.hypot(cx - c[0], cy - c[1]) < rad


# ------------------------------------------------------------------------------------------------
# Router luoi 2 lop (A*), truong khoang cach chinh xac theo hinh hoc
# ------------------------------------------------------------------------------------------------
G = 0.254
X0 = 108.95 - G * 198          # luoi trung chan header ESP (pitch 2.54 = 10 G)
Y0 = 100.0 - G * 75
NX, NY = 296, 151
BIG = 9.0
GX = X0 + G * np.arange(NX)
GY = Y0 + G * np.arange(NY)
LAYERS = ("F.Cu", "B.Cu")
M_STRAIGHT, M_DIAG = 0.03, 0.06


class Field:
    def __init__(self):
        self.d1 = np.full((2, NX, NY), BIG)
        self.d2 = np.full((2, NX, NY), BIG)
        self.n1 = np.full((2, NX, NY), -1, dtype=np.int32)
        self.smd = np.full((2, NX, NY), BIG)   # khoang cach toi pad SMD bat ky (cam via-in-pad)
        self.drill = np.full((NX, NY), BIG)     # khoang cach toi mep lo khoan bat ky

    def add(self, li, i0, i1, j0, j1, d, net):
        sl = (li, slice(i0, i1), slice(j0, j1))
        d1, d2, n1 = self.d1[sl], self.d2[sl], self.n1[sl]
        same = n1 == net
        closer = (d < d1) & ~same
        nd2 = np.where(same, d2, np.where(closer, d1, np.minimum(d2, d)))
        nd1 = np.where(same, np.minimum(d1, d), np.where(closer, d, d1))
        nn1 = np.where(closer, net, n1)
        self.d1[sl], self.d2[sl], self.n1[sl] = nd1, nd2, nn1

    def foreign(self, li, net):
        return np.where(self.n1[li] == net, self.d2[li], self.d1[li])


def _win(x0, x1, y0, y1, R=1.3):
    i0 = max(0, int(math.floor((x0 - R - X0) / G)))
    i1 = min(NX, int(math.ceil((x1 + R - X0) / G)) + 1)
    j0 = max(0, int(math.floor((y0 - R - Y0) / G)))
    j1 = min(NY, int(math.ceil((y1 + R - Y0) / G)) + 1)
    return i0, i1, j0, j1


def dist_pad(p, XX, YY):
    c, s = math.cos(math.radians(p["a"])), math.sin(math.radians(p["a"]))
    dx, dy = XX - p["x"], YY - p["y"]
    u = dx * c - dy * s
    v = dx * s + dy * c
    rr = p["rr"]
    qx = np.abs(u) - (p["w"] / 2 - rr)
    qy = np.abs(v) - (p["h"] / 2 - rr)
    out = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
    ins = np.minimum(np.maximum(qx, qy), 0)
    return out + ins - rr


def dist_seg(ax, ay, bx, by, XX, YY):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    t = np.clip(((XX - ax) * vx + (YY - ay) * vy) / L2, 0, 1) if L2 > 0 else 0
    return np.hypot(XX - (ax + t * vx), YY - (ay + t * vy))


def add_pad(F, p, net):
    hw = max(p["w"], p["h"]) / 2 + 0.1
    i0, i1, j0, j1 = _win(p["x"] - hw, p["x"] + hw, p["y"] - hw, p["y"] + hw)
    XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
    d = dist_pad(p, XX, YY)
    for L in p["cu"]:
        li = LAYERS.index(L)
        F.add(li, i0, i1, j0, j1, d, net)
        if p["type"] == "smd":
            F.smd[li, i0:i1, j0:j1] = np.minimum(F.smd[li, i0:i1, j0:j1], d)
    if p.get("drill"):
        F.drill[i0:i1, j0:j1] = np.minimum(F.drill[i0:i1, j0:j1], np.hypot(XX - p["x"], YY - p["y"]) - p["drill"] / 2)


def add_seg(F, li, a, b, w, net):
    i0, i1, j0, j1 = _win(min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]))
    XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
    F.add(li, i0, i1, j0, j1, dist_seg(a[0], a[1], b[0], b[1], XX, YY) - w / 2, net)


def add_via(F, c, net):
    i0, i1, j0, j1 = _win(c[0], c[0], c[1], c[1])
    XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
    d = np.hypot(XX - c[0], YY - c[1]) - VIA_D / 2
    for li in (0, 1):
        F.add(li, i0, i1, j0, j1, d, net)
    F.drill[i0:i1, j0:j1] = np.minimum(F.drill[i0:i1, j0:j1], np.hypot(XX - c[0], YY - c[1]) - VIA_H / 2)


def _poly_inside(poly, XX, YY):
    inside = np.zeros(XX.shape, dtype=bool)
    n = len(poly)
    for k in range(n):
        x1, y1 = poly[k]
        x2, y2 = poly[(k + 1) % n]
        cond = ((y1 > YY) != (y2 > YY))
        xint = (x2 - x1) * (YY - y1) / ((y2 - y1) if y2 != y1 else 1e-12) + x1
        inside ^= cond & (XX < xint)
    return inside


def _poly_dist(poly, XX, YY):
    d = np.full(XX.shape, BIG)
    n = len(poly)
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        d = np.minimum(d, dist_seg(a[0], a[1], b[0], b[1], XX, YY))
    return d


def build_static(F, pads_abs, pin2net, net_id, placed):
    XX, YY = np.meshgrid(GX, GY, indexing="ij")
    poly = [P(*q) for q in outline_poly(3.0)]
    inside = _poly_inside(poly, XX, YY)
    de = np.where(inside, _poly_dist(poly, XX, YY), 0.0) - (EDGE_CLR - CLR)
    ko = [P(*q) for q in ANT_KEEPOUT]
    # vung cam chi cam dong NAM TRONG vung (khong can khe) -> cong CLR de duong di sat bien
    dk = np.where(_poly_inside(ko, XX, YY), 0.0, _poly_dist(ko, XX, YY) + CLR - 0.02)
    for li in (0, 1):
        F.add(li, 0, NX, 0, NY, de, -2)
        F.add(li, 0, NX, 0, NY, dk, -3)
    for h in ("H1", "H2", "H3"):
        X, Y = placed[h][0], placed[h][1]
        for li, r in ((0, 1.95), (1, 1.6)):   # dau vit tren / tru do duoi: khong de dong ho
            i0, i1, j0, j1 = _win(X - r, X + r, Y - r, Y + r)
            xx, yy = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            F.add(li, i0, i1, j0, j1, np.hypot(xx - X, yy - Y) - r, -4)
    for ref, ps in pads_abs.items():
        for p in ps:
            if not p["cu"]:
                continue
            add_pad(F, p, net_id.get(pin2net.get((ref, p["num"])), -10 - hash((ref, p["num"])) % 100000))


def astar(F, net, starts, targets, half_w, neck_mask, via_ok=True, reduce=False):
    """A* 2 lop. Node qua duoc neu du khe cho do rong day du; neu khong, duoc phep thu hep ve W_NECK
    (mien phi trong vung neck quanh pad cua net, phat x2.5 o noi khac khi reduce=True). Tra ve (path, fl)."""
    fl = [F.foreign(0, net), F.foreign(1, net)]
    req = half_w + CLR
    reqn = min(half_w, W_NECK / 2) + CLR
    VIA_REQ = VIA_D / 2 + CLR + M_STRAIGHT
    tgt_xy = np.array([(GX[i], GY[j]) for (_, i, j) in targets])
    tx0, tx1 = tgt_xy[:, 0].min(), tgt_xy[:, 0].max()
    ty0, ty1 = tgt_xy[:, 1].min(), tgt_xy[:, 1].max()

    def h(i, j):
        x, y = GX[i], GY[j]
        dx = max(tx0 - x, 0, x - tx1)
        dy = max(ty0 - y, 0, y - ty1)
        return math.hypot(dx, dy)

    def cls(li, i, j, m):
        """0 = du rong, 1 = thu hep (mien phi), 2 = thu hep (phat), 3 = cam."""
        v = fl[li][i, j]
        if v >= req + m:
            return 0
        if v >= reqn + m:
            if neck_mask[i, j]:
                return 1
            if reduce:
                return 2
        return 3

    openq = []
    g = {}
    prev = {}
    for s in starts:
        g[s] = 0.0
        heapq.heappush(openq, (h(s[1], s[2]), 0.0, s))
        prev[s] = None
    tset = set(targets)
    DIRS = [(1, 0, G, False), (-1, 0, G, False), (0, 1, G, False), (0, -1, G, False),
            (1, 1, G * 1.4142, True), (1, -1, G * 1.4142, True), (-1, 1, G * 1.4142, True), (-1, -1, G * 1.4142, True)]
    VIA_COST = 1.6
    n = 0
    while openq:
        f, gc, cur = heapq.heappop(openq)
        if gc > g.get(cur, 1e18) + 1e-9:
            continue
        if cur in tset:
            path = []
            while cur is not None:
                path.append(cur)
                cur = prev[cur]
            return path[::-1], fl
        n += 1
        if n > 400000:
            return None, fl
        li, i, j = cur
        is_start = prev[cur] is None
        for di, dj, cost, diag in DIRS:
            ni, nj = i + di, j + dj
            if not (0 <= ni < NX and 0 <= nj < NY):
                continue
            m = M_DIAG if diag else M_STRAIGHT
            nxt = (li, ni, nj)
            c2 = 0 if nxt in tset else cls(li, ni, nj, m)
            if c2 == 3:
                continue
            c1 = 0 if is_start else cls(li, i, j, m)
            if c1 == 3:
                continue
            ng = gc + cost * (2.5 if (c1 == 2 or c2 == 2) else 1.0)
            if ng < g.get(nxt, 1e18):
                g[nxt] = ng
                prev[nxt] = cur
                heapq.heappush(openq, (ng + h(ni, nj), ng, nxt))
        if via_ok:
            o = 1 - li
            if (fl[0][i, j] >= VIA_REQ and fl[1][i, j] >= VIA_REQ and F.drill[i, j] >= VIA_H / 2 + 0.3
                    and F.smd[0, i, j] > VIA_D / 2 + 0.15 and F.smd[1, i, j] > VIA_D / 2 + 0.15):
                nxt = (o, i, j)
                ng = gc + VIA_COST
                if ng < g.get(nxt, 1e18):
                    g[nxt] = ng
                    prev[nxt] = cur
                    heapq.heappush(openq, (ng + h(i, j), ng, nxt))
    return None, fl


def pad_nodes(p, shrink=0.06):
    hw = max(p["w"], p["h"]) / 2
    i0, i1, j0, j1 = _win(p["x"] - hw, p["x"] + hw, p["y"] - hw, p["y"] + hw, R=0.3)
    XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
    d = dist_pad(p, XX, YY)
    out = set()
    for L in p["cu"]:
        li = LAYERS.index(L)
        for a, b in zip(*np.nonzero(d <= -shrink)):
            out.add((li, i0 + a, j0 + b))
    return out


def path_to_items(path, net, width, fl):
    """Gop node thanh doan thang (cung lop, huong, do rong) + via. Do rong tung buoc: day du neu ca 2 dau
    du khe cho do rong day du, nguoc lai W_NECK (A* da kiem tra khe cho W_NECK)."""
    segs, vias = [], []
    cur = None   # (li, p0, p1, dir, w)
    for a, b in zip(path, path[1:]):
        if a[0] != b[0]:
            if cur:
                segs.append(cur); cur = None
            vias.append((GX[a[1]], GY[a[2]]))
            continue
        d = (b[1] - a[1], b[2] - a[2])
        m = M_DIAG if (d[0] and d[1]) else M_STRAIGHT
        li = a[0]
        full = fl[li][a[1], a[2]] >= width / 2 + CLR + m and fl[li][b[1], b[2]] >= width / 2 + CLR + m
        w = width if (full or width <= W_NECK) else W_NECK
        if cur and cur[0] == li and cur[3] == d and cur[4] == w and cur[2] == a:
            cur = (li, cur[1], b, d, w)
        else:
            if cur:
                segs.append(cur)
            cur = (li, a, b, d, w)
    if cur:
        segs.append(cur)
    out = [(LAYERS[li], (GX[p0[1]], GY[p0[2]]), (GX[p1[1]], GY[p1[2]]), w) for li, p0, p1, d, w in segs]
    return out, vias


INF = float("inf")
# Dai 2 hang chan ESP (|y| = 12.7, pad 1.6 buoc 2.54 -> khe 0.94 mm): track nguon 0.8/1.0 khong the chui qua,
# hai dau hang la vung cam anten va mep board -> chi o dai nay (va quanh pad cua chinh net) duoc thu hep W_NECK.
_XX, _YY = np.meshgrid(GX, GY, indexing="ij")
ROW_BAND = (np.abs(np.abs(100.0 - _YY) - 12.7) <= 1.2) & (_XX - 100.0 >= -40.6) & (_XX - 100.0 <= 10.3)
VIOL = []
HINC = 1.0       # tang history moi vong cho node vi pham
NXY = NX * NY


def _astar_flat(starts, targets, cs, cd, cv, node_limit=900000):
    """A* tren luoi phang. node = li*NXY + i*NY + j. cs/cd: chi phi buoc thang/cheo theo lop (list),
    cv: chi phi via theo o (list). Tra ve list node hoac None."""
    tset = set(targets)
    txy = [divmod(q % NXY, NY) for q in targets]
    ti0 = min(a for a, _ in txy); ti1 = max(a for a, _ in txy)
    tj0 = min(b for _, b in txy); tj1 = max(b for _, b in txy)

    def h(idx):
        i, j = divmod(idx, NY)
        di = ti0 - i if i < ti0 else (i - ti1 if i > ti1 else 0)
        dj = tj0 - j if j < tj0 else (j - tj1 if j > tj1 else 0)
        return G * math.hypot(di, dj)

    g = {}
    prev = {}
    openq = []
    for s_ in starts:
        g[s_] = 0.0
        prev[s_] = -1
        heapq.heappush(openq, (h(s_ % NXY), 0.0, s_))
    SD = (1, -1, NY, -NY)
    DD = (NY + 1, NY - 1, -NY + 1, -NY - 1)
    GD = G * 1.41421356
    n = 0
    while openq:
        f, gc, u = heapq.heappop(openq)
        if gc > g[u] + 1e-9:
            continue
        if u in tset:
            path = []
            while u != -1:
                path.append(u)
                u = prev[u]
            return path[::-1]
        n += 1
        if n > node_limit:
            return None
        li = 1 if u >= NXY else 0
        idx = u - li * NXY
        base = li * NXY
        csl, cdl = cs[li], cd[li]
        for d in SD:
            vi = idx + d
            v = base + vi
            c = 1.0 if v in tset else csl[vi]
            if c == INF:
                continue
            ng = gc + G * c
            if ng < g.get(v, INF):
                g[v] = ng
                prev[v] = u
                heapq.heappush(openq, (ng + h(vi), ng, v))
        for d in DD:
            vi = idx + d
            v = base + vi
            c = 1.0 if v in tset else cdl[vi]
            if c == INF:
                continue
            ng = gc + GD * c
            if ng < g.get(v, INF):
                g[v] = ng
                prev[v] = u
                heapq.heappush(openq, (ng + h(vi), ng, v))
        c = cv[idx]
        if c != INF:
            v = (NXY - base) + idx
            ng = gc + c
            if ng < g.get(v, INF):
                g[v] = ng
                prev[v] = u
                heapq.heappush(openq, (ng + h(idx), ng, v))
    return None


def _flat_nodes(nodes):
    return [li * NXY + i * NY + j for (li, i, j) in nodes]


def add_fixed(F, fixed, net_id):
    for (L, a, b, w, name) in fixed[0]:
        add_seg(F, LAYERS.index(L), a, b, w, net_id[name])
    for (v, name) in fixed[1]:
        add_via(F, v, net_id[name])


def route_all(pads_abs, nets, pin2net, net_id, placed, fixed=((), ()), max_iter=int(os.environ.get("GD4_ITER", 40))):
    """Negotiated congestion (PathFinder): moi vong rip-up + reroute tung net; vi pham khe voi net khac
    bi phat (present) + tich luy (history) den khi khong con vi pham."""
    S = Field()
    build_static(S, pads_abs, pin2net, net_id, placed)
    add_fixed(S, fixed, net_id)      # fanout GND dat truoc: net khac phai chua loi thoat cho pad GND
    padmap = {(ref, p["num"]): p for ref, ps in pads_abs.items() for p in ps}
    order = []
    for name, nodes in nets.items():
        if name.startswith("unconnected") or len(nodes) < 2:
            continue
        nodes = [n for n in nodes if n in padmap]
        if len(nodes) < 2:
            continue
        xs = [padmap[n]["x"] for n in nodes]
        ys = [padmap[n]["y"] for n in nodes]
        span = (max(xs) - min(xs)) + (max(ys) - min(ys))
        pri = 3 if name == "GND" else (0 if NET_W.get(name, 0) >= 0.8 else (1 if name in NET_W else 2))
        order.append((pri, span, name, nodes))
    order.sort()
    names = [o[2] for o in order]
    k_of = {nm: k for k, nm in enumerate(names)}
    NN = len(names)
    stack = np.full((NN, 2, NX, NY), BIG, dtype=np.float32)
    hist = np.zeros((2, NX, NY), dtype=np.float32)
    border = np.zeros((NX, NY), dtype=bool)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    VIA_REQ = VIA_D / 2 + CLR + M_STRAIGHT
    via_static = (S.drill >= VIA_H / 2 + 0.3) & (S.smd[0] > VIA_D / 2 + 0.15) & (S.smd[1] > VIA_D / 2 + 0.15)
    info = {}
    for pri, span, name, nodes in order:
        nid = net_id[name]
        width = GND_ROUTE_W if name == "GND" else NET_W.get(name, W_SIG)
        neck = np.zeros((NX, NY), dtype=bool)
        for nd in nodes:
            p = padmap[nd]
            i0, i1, j0, j1 = _win(p["x"], p["x"], p["y"], p["y"], R=NECK_R + max(p["w"], p["h"]) / 2)
            XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            neck[i0:i1, j0:j1] |= dist_pad(p, XX, YY) <= NECK_R
        neck |= ROW_BAND
        sf = [S.foreign(0, nid), S.foreign(1, nid)]
        vs = via_static & (sf[0] >= VIA_REQ) & (sf[1] >= VIA_REQ)
        info[name] = dict(nid=nid, width=width, nodes=nodes, neck=neck, sf=sf, vs=vs,
                          pads=[_flat_nodes(pad_nodes(padmap[nd])) for nd in nodes], items=None, steps=None)

    def dyn_foreign(k):
        keep = stack[k].copy()
        stack[k] = BIG
        df = stack.min(axis=0)
        stack[k] = keep
        return df

    def rebuild(k, segs, vias):
        a = np.full((2, NX, NY), BIG, dtype=np.float32)
        for (L, p0, p1, w) in segs:
            li = LAYERS.index(L)
            i0, i1, j0, j1 = _win(min(p0[0], p1[0]), max(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[1], p1[1]))
            XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            a[li, i0:i1, j0:j1] = np.minimum(a[li, i0:i1, j0:j1], dist_seg(p0[0], p0[1], p1[0], p1[1], XX, YY) - w / 2)
        for c in vias:
            i0, i1, j0, j1 = _win(c[0], c[0], c[1], c[1])
            XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            d = np.hypot(XX - c[0], YY - c[1]) - VIA_D / 2
            for li in (0, 1):
                a[li, i0:i1, j0:j1] = np.minimum(a[li, i0:i1, j0:j1], d)
        stack[k] = a

    def route_net(name, pres_fac):
        I = info[name]
        k = k_of[name]
        df = dyn_foreign(k)
        hwf = I["width"] / 2
        hwn = min(I["width"], W_NECK) / 2
        red = False   # QA GD4: net nguon chi duoc thu hep trong vung NECK_R quanh pad cua chinh no (khong thu hep doc duong)
        cs, cd, fullok, fullok_s = [], [], [], []
        for li in (0, 1):
            sfl, dfl = I["sf"][li], df[li]
            hm = 1.0 + hist[li]
            for m, dest in ((M_STRAIGHT, cs), (M_DIAG, cd)):
                okSf = sfl >= hwf + CLR + m
                okSn = sfl >= hwn + CLR + m
                nk = okSn & (I["neck"] | red)
                okDf = dfl >= hwf + CLR + m
                okDn = dfl >= hwn + CLR + m
                nkc = np.where(I["neck"], 1.0, 2.5)
                c = np.where(okSf & okDf, 1.0,
                             np.where(nk & okDn, nkc,
                                      np.where(okSf, 1.0 + pres_fac,
                                               np.where(nk, nkc * (1.0 + pres_fac), INF))))
                c = c * hm
                c[border] = INF
                dest.append(c.ravel().tolist())
                # do rong ve theo khe TINH (bien rieng cho buoc thang/cheo): du khe tinh -> ve du rong (xung dot
                # dong lo ra o count_viol); khong du khe tinh -> A* chi cho phep o vung neck -> ve hep
                (fullok if m == M_DIAG else fullok_s).append(okSf.ravel())
        okDv = (df[0] >= VIA_REQ) & (df[1] >= VIA_REQ)
        cvv = np.where(I["vs"], 1.6 * np.where(okDv, 1.0, 1.0 + pres_fac) * (1.0 + (hist[0] + hist[1]) / 2), INF)
        cvv[border] = INF
        cv = cvv.ravel().tolist()
        # cay noi
        pads = I["pads"]
        order_p = list(range(len(pads)))
        tree = set(pads[0])
        rest = order_p[1:]
        segs_all, vias_all, steps_all, fail = [], [], [], []
        while rest:
            cx = np.mean([GX[(q % NXY) // NY] for q in tree]); cy = np.mean([GY[(q % NXY) % NY] for q in tree])
            rest.sort(key=lambda r: math.hypot(padmap[I["nodes"][r]]["x"] - cx, padmap[I["nodes"][r]]["y"] - cy))
            r = rest.pop(0)
            if not pads[r]:
                fail.append(I["nodes"][r]); continue
            path = _astar_flat(tree, pads[r], cs, cd, cv)
            if path is None:
                fail.append(I["nodes"][r]); continue
            # tach thanh doan + via
            nodes3 = [(1 if q >= NXY else 0, (q % NXY) // NY, (q % NXY) % NY) for q in path]
            cur = None
            for a, b in zip(nodes3, nodes3[1:]):
                if a[0] != b[0]:
                    if cur:
                        segs_all.append(cur); cur = None
                    vias_all.append((GX[a[1]], GY[a[2]]))
                    steps_all.append(("v", a[1], a[2], 0.0, 0.0))
                    continue
                d = (b[1] - a[1], b[2] - a[2])
                li = a[0]
                fo = fullok if (d[0] and d[1]) else fullok_s
                fa = fo[li][a[1] * NY + a[2]]
                fb = fo[li][b[1] * NY + b[2]]
                w = I["width"] if (I["width"] <= W_NECK or (fa and fb)) else W_NECK
                steps_all.append((li, b[1], b[2], w / 2, M_DIAG if (d[0] and d[1]) else M_STRAIGHT))
                if cur and cur[0] == li and cur[3] == d and cur[4] == w and cur[2] == a:
                    cur = (li, cur[1], b, d, w)
                else:
                    if cur:
                        segs_all.append(cur)
                    cur = (li, a, b, d, w)
            if cur:
                segs_all.append(cur)
            tree |= set(path) | set(pads[r])
        segs = [(LAYERS[li], (float(GX[p0[1]]), float(GY[p0[2]])), (float(GX[p1[1]]), float(GY[p1[2]])), w)
                for li, p0, p1, d, w in segs_all if p0[1:] != p1[1:]]
        I["items"] = (segs, vias_all)
        I["steps"] = steps_all
        I["fail"] = fail
        rebuild(k, segs, vias_all)

    def count_viol(lst):
        nv, bn = 0, []
        VIOL.clear()
        for name in lst:
            I = info[name]
            df = dyn_foreign(k_of[name])
            bad = 0
            for st in I["steps"]:
                if st[0] == "v":
                    _, i, j, _, _ = st
                    if df[0, i, j] < VIA_REQ or df[1, i, j] < VIA_REQ:
                        hist[0, i, j] += HINC; hist[1, i, j] += HINC; bad += 1
                        VIOL.append((name, 2, i, j))
                else:
                    li, i, j, hw, m = st
                    if df[li, i, j] < hw + CLR + m:
                        hist[li, i, j] += HINC; bad += 1
                        VIOL.append((name, li, i, j))
            if bad:
                bn.append(name)
            nv += bad
        return nv, bn

    # GND thuong luong cung cac net khac (cay rong 0.4, uu tien thap nhat) -> moi pad GND co duong ra that;
    # 2 mat do dong + via khau phu them
    sig = list(names)
    pres_fac = 0.6
    redo = list(sig)
    best = (10 ** 9, None)
    rng = np.random.default_rng(7)
    for it in range(max_iter):
        # 12 vong dau: rip-up toan bo; sau do chi rip-up net con vi pham
        for name in (sig if it < 12 else redo):
            route_net(name, pres_fac)
        nviol, bad_nets = count_viol(sig)
        nfail = sum(len(info[nm]["fail"]) for nm in sig)
        print(f"  vong {it + 1:2d}: vi pham {nviol:4d} node, net loi {len(bad_nets):2d}, that bai {nfail}  {bad_nets[:8]}",
              flush=True)
        if nviol < best[0]:
            best = (nviol, {nm: (info[nm]["items"], info[nm]["steps"], info[nm]["fail"]) for nm in sig})
        if nviol == 0:
            break
        # rip-up cuc bo: net vi pham + moi net co dong trong ban kinh RIP o quanh diem vi pham; xao thu tu
        vij = [(i, j) for _, _, i, j in VIOL]
        RIP = int(round(1.5 / G))
        near = set(bad_nets)
        if vij:
            va = np.array(vij)
            for nm in sig:
                st = info[nm]["steps"]
                if nm in near or not st:
                    continue
                sa = np.array([(s[1], s[2]) for s in st])
                if (np.abs(sa[:, None, :] - va[None, :, :]).max(axis=2) <= RIP).any():
                    near.add(nm)
        redo = [nm for nm in sig if nm in near]
        rng.shuffle(redo)
        pres_fac = min(pres_fac * 1.5, 200.0)
    if nviol > best[0]:
        for nm, (items, steps, fail) in best[1].items():
            info[nm]["items"], info[nm]["steps"], info[nm]["fail"] = items, steps, fail
            rebuild(k_of[nm], *items)
        nviol = best[0]
        print(f"  khoi phuc ket qua tot nhat: {best[0]} node vi pham", flush=True)
    F = Field()
    build_static(F, pads_abs, pin2net, net_id, placed)
    add_fixed(F, fixed, net_id)
    tracks, vias, failed = [], [], []
    for name in names:
        I = info[name]
        segs, vs = I["items"]
        for (L, a, b, w) in segs:
            add_seg(F, LAYERS.index(L), a, b, w, I["nid"])
            tracks.append((L, a, b, w, name))
        for v in vs:
            add_via(F, v, I["nid"])
            vias.append((v, name))
        for nd in I["fail"]:
            failed.append((name, nd, "A* that bai"))
    if nviol:
        failed.append(("*", None, f"con {nviol} node vi pham khe sau {max_iter} vong"))
    return F, tracks, vias, failed


def gnd_fanout(F, pads_abs, pin2net, net_id):
    """Moi pad SMD GND: doan ngan (A*, rong 0.4) toi 1 via GND -> noi 2 mat dong."""
    gid = net_id["GND"]
    tracks, vias, miss = [], [], []
    VREQ = VIA_D / 2 + CLR + M_STRAIGHT
    nomask = np.zeros((NX, NY), dtype=bool)
    for ref, ps in sorted(pads_abs.items()):
        for p in ps:
            if pin2net.get((ref, p["num"])) != "GND" or p["type"] != "smd":
                continue
            li = LAYERS.index(p["cu"][0])
            fl0, fl1 = F.foreign(0, gid), F.foreign(1, gid)
            ci = int(round((p["x"] - X0) / G)); cj = int(round((p["y"] - Y0) / G))
            i0, i1 = max(0, ci - 9), min(NX, ci + 10)
            j0, j1 = max(0, cj - 9), min(NY, cj + 10)
            ok = (fl0[i0:i1, j0:j1] >= VREQ) & (fl1[i0:i1, j0:j1] >= VREQ) & (F.drill[i0:i1, j0:j1] >= VIA_H / 2 + 0.3) \
                & (F.smd[0, i0:i1, j0:j1] > VIA_D / 2 + 0.15) & (F.smd[1, i0:i1, j0:j1] > VIA_D / 2 + 0.15)
            tg = {(li, i0 + a, j0 + b) for a, b in zip(*np.nonzero(ok))}
            st = pad_nodes(p)
            st = {q for q in st if q[0] == li}
            if not tg or not st:
                miss.append(f"{ref}.{p['num']}")
                continue
            path, fl = astar(F, gid, st, tg, 0.2, nomask, via_ok=False)
            if not path:
                miss.append(f"{ref}.{p['num']}")
                continue
            segs, _ = path_to_items(path, gid, 0.4, fl)
            for (L, a, b, w) in segs:
                add_seg(F, LAYERS.index(L), a, b, w, gid)
                tracks.append((L, a, b, w, "GND"))
            v = (GX[path[-1][1]], GY[path[-1][2]])
            add_via(F, v, gid)
            vias.append((v, "GND"))
    if miss:
        print("  GND fanout thieu:", miss)
    return tracks, vias


def stitch(F, net_id, pitch=3.0):
    gid = net_id["GND"]
    fl0, fl1 = F.foreign(0, gid), F.foreign(1, gid)
    vias = []
    step = int(round(pitch / G))
    for i in range(2, NX - 2, step):
        for j in range(2, NY - 2, step):
            need = VIA_D / 2 + CLR + 0.35      # chua cho pour bao quanh
            if fl0[i, j] >= need and fl1[i, j] >= need and F.smd[0, i, j] > 1.0 and F.smd[1, i, j] > 1.0 \
                    and F.drill[i, j] > 0.8:
                v = (GX[i], GY[j])
                add_via(F, v, gid)
                vias.append((v, "GND"))
                fl0, fl1 = F.foreign(0, gid), F.foreign(1, gid)
    return vias


def widen_pass(pads_abs, pin2net, placed, tracks, vias):
    """Sau route: doan net nguon dang hep (W_NECK) ma du cho cho do rong netclass -> noi rong.
    Khoang cach tinh CHINH XAC (khong qua luoi) toi dong khac net cung lop, mep board, vung cam anten, dau vit."""
    poly = [P(*q) for q in outline_poly(3.0)]
    ko = [P(*q) for q in ANT_KEEPOUT]
    screws = []
    for h in ("H1", "H2", "H3"):
        X, Y = placed[h][0], placed[h][1]
        screws += [(0, X, Y, 1.95), (1, X, Y, 1.6)]
    allpads = [(pin2net.get((ref, p["num"])), p) for ref, ps in pads_abs.items() for p in ps if p["cu"]]
    out = list(tracks)
    n_w = 0
    for k, (L, a, b, w, name) in enumerate(out):
        full = NET_W.get(name)
        if name == "GND" or full is None or w >= full - 1e-9:
            continue
        li = LAYERS.index(L)
        n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05) + 1)
        xs = np.linspace(a[0], b[0], n)
        ys = np.linspace(a[1], b[1], n)
        need = full / 2 + CLR + 0.03
        x0, x1, y0, y1 = min(a[0], b[0]) - 3, max(a[0], b[0]) + 3, min(a[1], b[1]) - 3, max(a[1], b[1]) + 3
        ok = bool(_poly_inside(poly, xs, ys).all()) and _poly_dist(poly, xs, ys).min() >= full / 2 + EDGE_CLR + 0.03
        ok = ok and not _poly_inside(ko, xs, ys).any() and _poly_dist(ko, xs, ys).min() >= full / 2 + 0.03
        for (sl, X, Y, r) in screws:
            if ok and sl == li:
                ok = np.hypot(xs - X, ys - Y).min() - r >= need
        for nm, p in allpads:
            if not ok:
                break
            if nm == name or L not in p["cu"] or not (x0 <= p["x"] <= x1 and y0 <= p["y"] <= y1):
                continue
            ok = dist_pad(p, xs, ys).min() >= need
        for j, (L2, a2, b2, w2, nm2) in enumerate(out):
            if not ok:
                break
            if nm2 == name or L2 != L or max(a2[0], b2[0]) < x0 or min(a2[0], b2[0]) > x1 \
                    or max(a2[1], b2[1]) < y0 or min(a2[1], b2[1]) > y1:
                continue
            ok = dist_seg(a2[0], a2[1], b2[0], b2[1], xs, ys).min() - w2 / 2 >= need
        for (c, nm2) in vias:
            if not ok:
                break
            if nm2 != name and x0 <= c[0] <= x1 and y0 <= c[1] <= y1:
                ok = np.hypot(xs - c[0], ys - c[1]).min() - VIA_D / 2 >= need
        if ok:
            out[k] = (L, a, b, full, name)
            n_w += 1
    print(f"  noi rong: {n_w} doan nguon hep -> do rong netclass")
    return out


def join_gnd_islands(F, net_id, pads_abs, pin2net, tracks, vias, stitch_vias=()):
    """Mo phong 2 mat do dong GND (phan loi chac chan lien thong: cach dong khac >= clearance + min_thickness/2
    + nua o luoi), gan nhan tung dao, gop dao qua pad/track/via GND co san; con dao nao chua dinh vao nhom chinh
    thi them via GND tai o ma ca 2 lop deu co dong (Kruskal), cuoi cung A* cho pad GND bi bao kin."""
    from scipy import ndimage
    gid = net_id["GND"]
    CORE = CLR + 0.1 + G / 2 + 0.02
    fl = [F.foreign(0, gid), F.foreign(1, gid)]
    lab = []
    for li in (0, 1):
        l, _ = ndimage.label(fl[li] >= CORE)
        lab.append(l)
    off = [0, int(lab[0].max())]
    parent = list(range(off[1] + int(lab[1].max()) + 1))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[b] = a

    def node():
        parent.append(len(parent))
        return len(parent) - 1

    def touch(nd, li, i0, i1, j0, j1, mask):
        for v in np.unique(lab[li][i0:i1, j0:j1][mask]):
            if v > 0:
                union(nd, off[li] + int(v))

    pad_nodes_ = {}
    for ref, ps in pads_abs.items():
        for pd in ps:
            if pin2net.get((ref, pd["num"])) != "GND" or not pd["cu"]:
                continue
            nd = node()
            pad_nodes_[(ref, pd["num"])] = (nd, pd)
            reach = (0.3 if pd.get("drill") else 0.0) + 1.5 * G
            hw = max(pd["w"], pd["h"]) / 2 + reach
            i0, i1, j0, j1 = _win(pd["x"] - hw, pd["x"] + hw, pd["y"] - hw, pd["y"] + hw, R=0.3)
            XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
            m = dist_pad(pd, XX, YY) <= reach
            for L in pd["cu"]:
                touch(nd, LAYERS.index(L), i0, i1, j0, j1, m)
    tr_nodes = []
    for (L, a, b, w, name) in tracks:
        if name != "GND":
            continue
        nd = node()
        tr_nodes.append((nd, (L, a, b)))
        i0, i1, j0, j1 = _win(min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]))
        XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
        touch(nd, LAYERS.index(L), i0, i1, j0, j1, dist_seg(a[0], a[1], b[0], b[1], XX, YY) <= w / 2 + 1.5 * G)
        # track cung noi cac pad/track khac ma no cham (dong GND lien tuc)
        for key, (pn, pd) in pad_nodes_.items():
            if L in pd["cu"] and min(math.hypot(pd["x"] - a[0], pd["y"] - a[1]), math.hypot(pd["x"] - b[0], pd["y"] - b[1])) <= max(pd["w"], pd["h"]) / 2 + 0.05:
                union(nd, pn)
    via_nodes = []
    for (c, name) in vias:
        if name != "GND":
            continue
        nd = node()
        via_nodes.append((nd, c))
        i0, i1, j0, j1 = _win(c[0], c[0], c[1], c[1])
        XX, YY = np.meshgrid(GX[i0:i1], GY[j0:j1], indexing="ij")
        m = np.hypot(XX - c[0], YY - c[1]) <= VIA_D / 2 + 1.5 * G
        touch(nd, 0, i0, i1, j0, j1, m)
        touch(nd, 1, i0, i1, j0, j1, m)
    # via/track/pad GND trung diem nhau (dau track tren via / dau track khac / trong pad) -> cung 1 khoi dong
    ends = {}
    for nd, c in via_nodes:
        ends.setdefault((round(c[0], 2), round(c[1], 2), None), []).append(nd)
        for key, (pn, pd) in pad_nodes_.items():
            if math.hypot(pd["x"] - c[0], pd["y"] - c[1]) <= max(pd["w"], pd["h"]) / 2:
                union(nd, pn)
    for nd, (L, a, b) in tr_nodes:
        for q in (a, b):
            ends.setdefault((round(q[0], 2), round(q[1], 2), L), []).append(nd)
    for (x, y, L), lst in list(ends.items()):
        same = lst + (ends.get((x, y, None), []) if L is not None else [])
        for nd in same[1:]:
            union(same[0], nd)

    def pad_groups():
        gs = {}
        for key, (pn, pd) in pad_nodes_.items():
            gs.setdefault(find(pn), []).append(key)
        return gs

    before = len(pad_groups())
    # via khau: giu khi o ca 2 lop deu nam trong manh do dong thuoc nhom co pad (KiCad xoa manh khong pad -> via treo)
    pg = set(pad_groups())
    kept = []
    for (c, name) in stitch_vias:
        i = int(round((c[0] - X0) / G)); j = int(round((c[1] - Y0) / G))
        l0, l1 = int(lab[0][i, j]), int(lab[1][i, j])
        if l0 and l1 and find(off[0] + l0) in pg and find(off[1] + l1) in pg:
            kept.append((c, name))
            union(off[0] + l0, off[1] + l1)
            pg = set(pad_groups())
    new_vias = []
    need = VIA_D / 2 + CLR + 0.05
    cand = np.argwhere((fl[0] >= need) & (fl[1] >= need) & (lab[0] > 0) & (lab[1] > 0)
                       & (F.smd[0] > VIA_D / 2 + 0.15) & (F.smd[1] > VIA_D / 2 + 0.15))
    cand = sorted(cand.tolist(), key=lambda q: -min(fl[0][q[0], q[1]], fl[1][q[0], q[1]]))
    has_pad = {g for g in pad_groups()}
    for i, j in cand:
        a, b = find(off[0] + int(lab[0][i, j])), find(off[1] + int(lab[1][i, j]))
        if a == b or not (a in has_pad and b in has_pad):   # dao khong pad bi KiCad xoa -> via se treo
            continue
        if F.drill[i, j] < VIA_H / 2 + 0.3:
            continue
        v = (float(GX[i]), float(GY[j]))
        add_via(F, v, gid)
        new_vias.append((v, "GND"))
        union(a, b)
        has_pad = {find(g) for g in has_pad} | {find(a)}
    gs = pad_groups()
    main_g = max(gs, key=lambda g: len(gs[g]))
    new_tracks, left = [], []
    for g, keys in gs.items():
        if g == main_g:
            continue
        starts = set()
        for key in keys:
            starts |= pad_nodes(pad_nodes_[key][1])
        tg = set()
        for li in (0, 1):
            lbl = [v - off[li] for v in range(off[li] + 1, off[li] + 1 + int(lab[li].max())) if find(v) == main_g]
            if lbl:
                for i, j in np.argwhere(np.isin(lab[li], lbl)).tolist():
                    tg.add((li, i, j))
        for key, (pn, pd) in pad_nodes_.items():
            if find(pn) == main_g:
                tg |= pad_nodes(pd)
        path, flp = astar(F, gid, list(starts), list(tg), GND_ROUTE_W / 2, np.ones((NX, NY), dtype=bool))
        if path is None:
            left.extend(keys)
            continue
        segs, vs = path_to_items(path, gid, GND_ROUTE_W, flp)
        for (L, a, b, w) in segs:
            add_seg(F, LAYERS.index(L), a, b, w, gid)
            new_tracks.append((L, a, b, w, "GND"))
        for v in vs:
            add_via(F, v, gid)
            new_vias.append((v, "GND"))
        union(main_g, g)
    print(f"  dao GND: {before} nhom co pad; via khau giu {len(kept)}/{len(stitch_vias)}; them {len(new_vias)} via noi dao, "
          f"{len(new_tracks)} doan; con lai {len(left)} pad co lap {left}")
    return new_tracks, new_vias, left, kept


# ------------------------------------------------------------------------------------------------
# Ghi file
# ------------------------------------------------------------------------------------------------
def _mirror_y(e):
    if not isinstance(e, list):
        return e
    if e and e[0] in ("start", "end", "mid", "center", "xy") and len(e) >= 3:
        return [e[0], e[1], -float(e[2])] + e[3:]
    return [_mirror_y(x) for x in e]


def _swap_layer(name):
    if name.startswith("F."):
        return "B." + name[2:]
    if name.startswith("B."):
        return "F." + name[2:]
    return name


def _swap_layers(e):
    if not isinstance(e, list):
        return e
    if e and e[0] == "layer":
        return [e[0], _swap_layer(str(e[1]))] + e[2:]
    if e and e[0] == "layers":
        return [e[0]] + [_swap_layer(str(x)) for x in e[1:]]
    return [_swap_layers(x) for x in e]


def _text_fix(node, phi, side, to_fab=False):
    """property/fp_text: goc tuyet doi; mat duoi -> mirror; ref -> lop Fab."""
    at = find(node, "at")
    if at is not None:
        a = float(at[3]) if len(at) > 3 else 0.0
        y = float(at[2])
        if side == "B":
            y = -y
        at[:] = [Sym("at"), float(at[1]), y, (phi + a) % 360 if side == "F" else (phi - a) % 360]
    lay = find(node, "layer")
    if to_fab and lay is not None and str(lay[1]).endswith("SilkS"):
        lay[1] = ("F" if side == "F" else "B") + ".Fab"
    elif lay is not None and side == "B":
        lay[1] = _swap_layer(str(lay[1]))
    if side == "B":
        eff = find(node, "effects")
        if eff is not None and find(eff, "justify") is None:
            eff.append([Sym("justify"), Sym("mirror")])


# Model 3D thu vien khong dung chieu cao linh kien that trong BOM -> keo gian truc z cho STEP/kiem tra va cham CAD
MODEL_SCALE_Z = {"C1": 12.6 / 8.09}   # BOM: tu hoa 470uF 16V 8x12.5mm; model CP_Radial_D8.0mm cao ~8.09mm


def footprint_node(ref, comp, pl, pin2net, net_id):
    fpd = load_fp(comp["fp"])
    t = copy.deepcopy(fpd["tree"])     # KHONG sua cay thu vien dung chung (bug: goc/lop cong don)
    X, Y, phi, side = pl
    node = [Sym("footprint"), comp["fp"], [Sym("layer"), "F.Cu" if side == "F" else "B.Cu"],
            [Sym("uuid"), U("fp", ref)], [Sym("at"), X, Y, phi]]
    for k in ("descr", "tags"):
        q = find(t, k)
        if q:
            node.append(q)
    props = {"Reference": ref, "Value": comp["value"], "Footprint": comp["fp"], "Datasheet": comp["datasheet"],
             "Description": comp["description"]}
    seen = set()
    for q in t:
        if isinstance(q, list) and q and q[0] == "property" and q[1] in props:
            q = [x for x in q]
            q[2] = props[q[1]]
            q = _mirror_y_text(q)
            _text_fix(q, phi, side, to_fab=(q[1] == "Reference"))
            node.append(q)
            seen.add(q[1])
        elif isinstance(q, list) and q and q[0] == "fp_text" and str(q[1]) in ("reference", "value"):
            kind = "Reference" if str(q[1]) == "reference" else "Value"
            pr = [Sym("property"), kind, props[kind]] + [x for x in q[3:]]
            _text_fix(pr, phi, side, to_fab=(kind == "Reference"))
            node.append(pr)
            seen.add(kind)
    for k in ("Datasheet", "Description"):
        if k not in seen:
            node.append([Sym("property"), k, props[k], [Sym("at"), 0, 0, 0], [Sym("layer"), "F.Fab" if side == "F" else "B.Fab"],
                         [Sym("hide"), Sym("yes")], [Sym("effects"), [Sym("font"), [Sym("size"), 1, 1], [Sym("thickness"), 0.15]]]])
    node += [[Sym("path"), comp["path"]], [Sym("sheetname"), comp["sheetname"]], [Sym("sheetfile"), comp["sheetfile"]]]
    attr = find(t, "attr")
    if attr:
        node.append(attr)
    k = 0
    for q in t:
        if not (isinstance(q, list) and q):
            continue
        tag = q[0]
        if tag in ("fp_line", "fp_rect", "fp_circle", "fp_arc", "fp_poly"):
            g = q
            if side == "B":
                g = _swap_layers(_mirror_y(g))
            node.append(g)
        elif tag == "fp_text" and str(q[1]) not in ("reference", "value"):
            g = [x for x in q]
            _text_fix(g, phi, side)
            node.append(g)
        elif tag == "pad":
            g = [x for x in q]
            at = find(g, "at")
            a = float(at[3]) if len(at) > 3 else 0.0
            y = float(at[2])
            if side == "B":
                y = -y
                g = _swap_layers(g)
                at = find(g, "at")
            at[:] = [Sym("at"), float(at[1]), y, (phi + a) % 360 if side == "F" else (phi - a) % 360]
            nm = pin2net.get((ref, str(q[1])))
            g = [x for x in g if not (isinstance(x, list) and x and x[0] in ("net", "uuid"))]
            if nm is not None:
                g.append([Sym("net"), net_id[nm], nm])
            g.append([Sym("uuid"), U("pad", ref, q[1], k)])
            k += 1
            node.append(g)
        elif tag == "model":
            if ref in MODEL_SCALE_Z:
                q = [x if not (isinstance(x, list) and x and x[0] == "scale")
                     else [Sym("scale"), [Sym("xyz"), 1, 1, MODEL_SCALE_Z[ref]]] for x in q]
            node.append(q)
    return node


def _mirror_y_text(q):
    return q


def gr_text(x, y, s, layer, size=0.8, angle=0):
    X, Y = P(x, y)
    eff = [Sym("effects"), [Sym("font"), [Sym("size"), size, size], [Sym("thickness"), 0.15]]]
    if layer.startswith("B."):
        eff.append([Sym("justify"), Sym("mirror")])
    return [Sym("gr_text"), s, [Sym("at"), X, Y, angle], [Sym("layer"), layer], [Sym("uuid"), U("txt", s, layer, x, y)], eff]


def zone_gnd(layer, nid, poly):
    return [Sym("zone"), [Sym("net"), nid], [Sym("net_name"), "GND"], [Sym("layer"), layer],
            [Sym("uuid"), U("zone", layer)], [Sym("name"), f"GND_{layer[0]}"], [Sym("hatch"), Sym("edge"), 0.5],
            [Sym("connect_pads"), Sym("thru_hole_only"), [Sym("clearance"), CLR]], [Sym("min_thickness"), 0.2],
            [Sym("filled_areas_thickness"), Sym("no")],
            [Sym("fill"), Sym("yes"), [Sym("thermal_gap"), 0.3], [Sym("thermal_bridge_width"), 0.4],
             [Sym("island_removal_mode"), 0]],
            [Sym("polygon"), [Sym("pts")] + [[Sym("xy"), x, y] for x, y in poly]]]


def zone_keepout(name, poly):
    return [Sym("zone"), [Sym("net"), 0], [Sym("net_name"), ""], [Sym("layers"), "F.Cu", "B.Cu"],
            [Sym("uuid"), U("keepout", name)], [Sym("name"), name], [Sym("hatch"), Sym("full"), 0.5],
            [Sym("connect_pads"), [Sym("clearance"), 0]], [Sym("min_thickness"), 0.25],
            [Sym("filled_areas_thickness"), Sym("no")],
            [Sym("keepout"), [Sym("tracks"), Sym("not_allowed")], [Sym("vias"), Sym("not_allowed")],
             [Sym("pads"), Sym("not_allowed")], [Sym("copperpour"), Sym("not_allowed")],
             [Sym("footprints"), Sym("allowed")]],
            [Sym("placement"), [Sym("enabled"), Sym("no")], [Sym("sheetname"), ""]],
            [Sym("fill"), [Sym("thermal_gap"), 0.5], [Sym("thermal_bridge_width"), 0.5]],
            [Sym("polygon"), [Sym("pts")] + [[Sym("xy"), x, y] for x, y in poly]]]


def _lbl_box(x, y, s, size):
    return len(s) * size * 0.95 + 0.2, size + 0.2


def label_pos(lbl, vias):
    """QA GD4 (agy vong 1): via khoan de len nhan silk lam mat chu (B+ doc thanh 3+). Chi dich NGANG (doc theo hang
    nhan, song song hang pad) toi da 0.6 mm toi cho hop bao chu khong cham via va khong cham nhan khac cung mat;
    khong tim duoc thi giu nguyen. KiCad DRC (silk_overlap / silk_over_copper) la trong tai cuoi."""
    x, y, side, s, _, size = lbl
    w, h = _lbl_box(x, y, s, size)
    vc = [(c[0] - 100.0, 100.0 - c[1]) for c, _ in vias]
    others = [(o[0], o[1], *_lbl_box(*o[:2], o[3], o[5])) for o in LABELS if o is not lbl and o[2] == side]
    for dx in (0, 0.3, -0.3, 0.45, -0.45, 0.6, -0.6):
        cx = x + dx
        if all(abs(vx - cx) > w / 2 + VIA_D / 2 or abs(vy - y) > h / 2 + VIA_D / 2 for vx, vy in vc) and \
                all(abs(ox - cx) > (w + ow) / 2 + 0.15 or abs(oy - y) > (h + oh) / 2 for ox, oy, ow, oh in others):
            return cx, y
    return x, y


def write_board(comps, placed, nets, pin2net, net_id, tracks, vias):
    items = []
    for ref in sorted(placed, key=lambda r: (r[0], int(''.join(c for c in r if c.isdigit()) or 0))):
        if ref not in comps:
            continue
        items.append(footprint_node(ref, comps[ref], placed[ref], pin2net, net_id))
    for k, pr in enumerate(outline_cad()):
        st = [Sym("stroke"), [Sym("width"), 0.1], [Sym("type"), Sym("default")]]
        if pr[0] == "L":
            items.append([Sym("gr_line"), [Sym("start"), *P(*pr[1])], [Sym("end"), *P(*pr[2])], st,
                          [Sym("layer"), "Edge.Cuts"], [Sym("uuid"), U("edge", k)]])
        else:
            items.append([Sym("gr_arc"), [Sym("start"), *P(*pr[1])], [Sym("mid"), *P(*pr[2])], [Sym("end"), *P(*pr[3])], st,
                          [Sym("layer"), "Edge.Cuts"], [Sym("uuid"), U("edge", k)]])
    for lbl in LABELS:
        x, y, side, s, ang, size = lbl
        lx, ly = label_pos(lbl, vias)
        if (lx, ly) != (x, y):
            print(f"  nhan {side}.SilkS '{s}' dich {lx - x:+.2f} mm (ne via)")
        items.append(gr_text(lx, ly, s, f"{side}.SilkS", size, ang))
    for k, (L, a, b, w, name) in enumerate(tracks):
        items.append([Sym("segment"), [Sym("start"), round(a[0], 4), round(a[1], 4)], [Sym("end"), round(b[0], 4), round(b[1], 4)],
                      [Sym("width"), w], [Sym("layer"), L], [Sym("net"), net_id[name]], [Sym("uuid"), U("seg", k)]])
    for k, (v, name) in enumerate(vias):
        items.append([Sym("via"), [Sym("at"), round(v[0], 4), round(v[1], 4)], [Sym("size"), VIA_D], [Sym("drill"), VIA_H],
                      [Sym("layers"), "F.Cu", "B.Cu"], [Sym("net"), net_id[name]], [Sym("uuid"), U("via", k)]])
    poly = [P(*q) for q in outline_poly(6.0)]
    poly = [(round(x, 3), round(y, 3)) for x, y in poly]
    items.append(zone_gnd("F.Cu", net_id["GND"], poly))
    items.append(zone_gnd("B.Cu", net_id["GND"], poly))
    items.append(zone_keepout("ANTENNA_KEEPOUT", [P(*q) for q in ANT_KEEPOUT]))
    layers = [Sym("layers")] + [[i, n, Sym(t)] + ([u] if u else []) for i, n, t, u in [
        (0, "F.Cu", "signal", None), (2, "B.Cu", "signal", None), (9, "F.Adhes", "user", "F.Adhesive"),
        (11, "B.Adhes", "user", "B.Adhesive"), (13, "F.Paste", "user", None), (15, "B.Paste", "user", None),
        (5, "F.SilkS", "user", "F.Silkscreen"), (7, "B.SilkS", "user", "B.Silkscreen"), (1, "F.Mask", "user", None),
        (3, "B.Mask", "user", None), (17, "Dwgs.User", "user", "User.Drawings"), (19, "Cmts.User", "user", "User.Comments"),
        (21, "Eco1.User", "user", "User.Eco1"), (23, "Eco2.User", "user", "User.Eco2"), (25, "Edge.Cuts", "user", None),
        (27, "Margin", "user", None), (31, "F.CrtYd", "user", "F.Courtyard"), (29, "B.CrtYd", "user", "B.Courtyard"),
        (35, "F.Fab", "user", None), (33, "B.Fab", "user", None)]]
    setup = [Sym("setup"),
             [Sym("stackup"),
              [Sym("layer"), "F.SilkS", [Sym("type"), "Top Silk Screen"]],
              [Sym("layer"), "F.Paste", [Sym("type"), "Top Solder Paste"]],
              [Sym("layer"), "F.Mask", [Sym("type"), "Top Solder Mask"], [Sym("color"), "Green"], [Sym("thickness"), 0.01]],
              [Sym("layer"), "F.Cu", [Sym("type"), "copper"], [Sym("thickness"), 0.035]],
              [Sym("layer"), "dielectric 1", [Sym("type"), "core"], [Sym("thickness"), 1.11], [Sym("material"), "FR4"],
               [Sym("epsilon_r"), 4.5], [Sym("loss_tangent"), 0.02]],
              [Sym("layer"), "B.Cu", [Sym("type"), "copper"], [Sym("thickness"), 0.035]],
              [Sym("layer"), "B.Mask", [Sym("type"), "Bottom Solder Mask"], [Sym("color"), "Green"], [Sym("thickness"), 0.01]],
              [Sym("layer"), "B.Paste", [Sym("type"), "Bottom Solder Paste"]],
              [Sym("layer"), "B.SilkS", [Sym("type"), "Bottom Silk Screen"]],
              [Sym("copper_finish"), "HAL lead-free"], [Sym("dielectric_constraints"), Sym("no")]],
             [Sym("pad_to_mask_clearance"), 0.05], [Sym("allow_soldermask_bridges_in_footprints"), Sym("no")],
             [Sym("tenting"), Sym("front"), Sym("back")],
             [Sym("aux_axis_origin"), 100, 100], [Sym("grid_origin"), 100, 100]]
    netdefs = [[Sym("net"), 0, ""]] + [[Sym("net"), i, n] for n, i in sorted(net_id.items(), key=lambda kv: kv[1])]
    doc = [Sym("kicad_pcb"), [Sym("version"), 20241229], [Sym("generator"), "pcbnew"], [Sym("generator_version"), "9.0"],
           [Sym("general"), [Sym("thickness"), 1.2], [Sym("legacy_teardrops"), Sym("no")]], [Sym("paper"), "A4"],
           [Sym("title_block"), [Sym("title"), "Vector v18 Pro Max - Carrier Mainboard"], [Sym("date"), "2026-12-17"],
            [Sym("rev"), "A"], [Sym("company"), "GD4 (khong firmware)"],
            [Sym("comment"), 1, "Goc toa do CAD (0,0) = PCB (100,100); X=100+x, Y=100-y"]],
           layers, setup] + netdefs + items + [[Sym("embedded_fonts"), Sym("no")]]
    open(OUT, "w", encoding="utf-8", newline="\n").write(dump(doc) + "\n")


# ------------------------------------------------------------------------------------------------
NETCLASS = {"PWR_0.8mm": (0.8, ("+VBAT", "+5V_ACT", "+5V_LOGIC", "+5V_BOARD")),
            "PWR_3V3": (0.5, ("+3V3_LOGIC",)),
            "MOTOR_0.6mm": (0.6, ("MOT_?_A", "MOT_?_B"))}


def ensure_project_rules():
    """Ghi luat JLCPCB + netclass (tu NET_W) vao .kicad_pro de DRC/kicad-cli luon dung bo luat cua thiet ke."""
    import copy
    import json
    p = os.path.join(PRJ, "vector_mainboard.kicad_pro")
    d = json.load(open(p, encoding="utf-8"))
    for nc, (w, pats) in NETCLASS.items():
        assert all(NET_W[n] == w for n in NET_W if any(__import__("fnmatch").fnmatchcase(n, q) for q in pats)), nc
    ns = d["net_settings"]
    base = next(c for c in ns["classes"] if c["name"] == "Default")
    base.update(clearance=CLR, track_width=W_SIG, via_diameter=VIA_D, via_drill=VIA_H)
    cls = [base]
    for k, (nc, (w, _)) in enumerate(NETCLASS.items()):
        c = copy.deepcopy(base)
        c.update(name=nc, track_width=w)
        if "priority" in c:
            c["priority"] = k
        cls.append(c)
    ns["classes"] = cls
    ns["netclass_patterns"] = [{"netclass": nc, "pattern": q} for nc, (_, pats) in NETCLASS.items() for q in pats]
    d["board"]["design_settings"]["rules"].update(
        min_clearance=CLR, min_track_width=0.2, min_via_diameter=VIA_D, min_through_hole_diameter=VIA_H,
        min_hole_to_hole=0.25, min_copper_edge_clearance=EDGE_CLR)
    new = json.dumps(d, indent=2, ensure_ascii=False) + "\n"
    if new != open(p, encoding="utf-8").read():
        open(p, "w", encoding="utf-8").write(new)
        print("  .kicad_pro: ghi lai luat JLCPCB + netclass")


def main():
    ensure_project_rules()
    write_esp_fp()
    write_ph_variant()
    comps, nets, pin2net = load_netlist()
    net_id = {n: i + 1 for i, n in enumerate(sorted(nets))}
    missing = [r for r in comps if r not in PLACE and r not in {a for a, _, _ in AUTO_TARGET}]
    if missing:
        raise SystemExit(f"chua co vi tri: {missing}")
    placed = {r: (*P(x, y), phi, side) for r, (x, y, phi, side) in PLACE.items() if r in comps}
    pads_abs = {}
    for ref, pl in placed.items():
        pads_abs[ref] = [dict(pad_abs(pl, p), num=p["num"], ref=ref) for p in load_fp(comps[ref]["fp"])["pads"]]
    auto_place(comps, placed, pads_abs)
    for ref in sorted(placed):
        pl = placed[ref]
        print(f"  {ref:5s} CAD ({pl[0]-100:7.2f},{100-pl[1]:7.2f}) phi={pl[2]:3.0f} {pl[3]}")
    fixed = ([], [])
    cache = os.environ.get("GD4_ROUTE_CACHE")   # router mat ~25 phut: luu ket qua de sua buoc sau khong phai route lai
    if cache and os.path.exists(cache):
        import pickle
        tracks, vias, failed = pickle.load(open(cache, "rb"))
        F = Field()
        build_static(F, pads_abs, pin2net, net_id, placed)
        add_fixed(F, fixed, net_id)
        add_fixed(F, (tracks, vias), net_id)
        print(f"  doc ket qua route tu cache {cache}")
    else:
        F, tracks, vias, failed = route_all(pads_abs, nets, pin2net, net_id, placed, fixed)
        if cache:
            import pickle
            pickle.dump((tracks, vias, failed), open(cache, "wb"))
    tracks, vias = tracks + fixed[0], vias + fixed[1]
    tracks = widen_pass(pads_abs, pin2net, placed, tracks, vias)
    F = Field()     # dung lai truong khoang cach sau khi noi rong (cho via khau / noi dao GND)
    build_static(F, pads_abs, pin2net, net_id, placed)
    add_fixed(F, (tracks, vias), net_id)
    # GND: route cay la phu; pad nao A* khong toi duoc se duoc join_gnd_islands xu ly qua mat do dong
    failed = [f for f in failed if f[0] != "GND"]
    v3 = stitch(F, net_id)
    t2, v2, left, v3 = join_gnd_islands(F, net_id, pads_abs, pin2net, tracks, vias, v3)
    if left:   # mo hinh do dong o day bao thu (loi >= 0.45 mm): KiCad DRC 'unconnected' moi la phan quyet cuoi
        print(f"  CANH BAO: mo hinh bao thu chua chung minh duoc pad GND {left} noi vao do dong -> kiem bang DRC unconnected")
    write_board(comps, placed, nets, pin2net, net_id, tracks + t2, vias + v2 + v3)
    print(f"tracks={len(tracks)+len(t2)} vias={len(vias)+len(v2)+len(v3)} (stitch {len(v3)}, noi dao {len(v2)})")
    if failed:
        print("CHUA NOI:", failed)
    if os.environ.get("GD4_DEBUG"):
        import pickle
        pickle.dump({"viol": [(n, li, float(GX[i]), float(GY[j])) for n, li, i, j in VIOL], "pads": pads_abs, "tracks": tracks + t2, "vias": vias + v2 + v3, "failed": failed,
                     "pin2net": pin2net, "placed": placed}, open(os.environ["GD4_DEBUG"], "wb"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
