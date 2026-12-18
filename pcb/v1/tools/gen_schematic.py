"""Sinh 4 sheet con cua schematic carrier mainboard (GD4) tu mot bang netlist duy nhat.

- KHONG phai firmware: day la script dung hinh ECAD (schematic KiCad 10).
- Nguon su that: docs/02_bom.md (linh kien), docs/03_hardware_architecture.md §4 (GPIO), cad/dimensions.json.
- Moi chan noi bang global label (tin hieu) hoac power symbol (ray nguon) dat o dau stub 2.54 mm;
  chan khong dung cua board ESP32 duoc gan co no-connect.
Chay:  python pcb/v1/tools/gen_schematic.py
"""
from __future__ import annotations

import math
import os
import uuid as _uuid
import sys

sys.path.insert(0, os.path.dirname(__file__))
from sexp import Sym, dump, find, find_all, parse, uid  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, "..", "vector_mainboard"))
KLIB = r"C:/Program Files/KiCad/10.0/share/kicad/symbols"
PROJECT = "vector_mainboard"
ROOT_UUID = "19a552ab-dcc2-4de8-877f-5d2f8873de91"
SHEETS = {  # file -> (sheet uuid in root, paper)
    "power.kicad_sch": ("afb8e922-bbdd-46bb-ac53-126b588169d1", "A3"),
    "mcu.kicad_sch": ("2a8ff274-1291-4f46-8c1d-7d994bb66f14", "A3"),
    "motion.kicad_sch": ("a9507330-71c1-4d03-a509-721a8e2b7e02", "A4"),
    "sensors.kicad_sch": ("dd872683-fbaa-46f5-a2db-09695c89e33c", "A3"),
}
RAILS = {"GND": "power:GND", "+VBAT": "vector_mainboard:+VBAT", "+5V_ACT": "vector_mainboard:+5V_ACT",
         "+5V_LOGIC": "vector_mainboard:+5V_LOGIC", "+5V_BOARD": "vector_mainboard:+5V_BOARD",
         "+3V3_LOGIC": "vector_mainboard:+3V3_LOGIC"}

FP = {
    "R": "Resistor_SMD:R_0805_2012Metric",
    "C": "Capacitor_SMD:C_0805_2012Metric",
    "CP470": "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm",
    "CP100": "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm",
    "TANT100": "Capacitor_Tantalum_SMD:CP_EIA-3528-21_Kemet-B",
    "SMA": "Diode_SMD:D_SMA",
    "LED": "LED_SMD:LED_0805_2012Metric",
    "SOT23": "Package_TO_SOT_SMD:SOT-23",
    "PH2": "vector_mainboard:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk",
    "HDR3": "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
    "WIRE2": "Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm",
    "PAD4": "vector_mainboard:WirePad_SMD_1x04_P2.54mm",
    "PAD7": "vector_mainboard:WirePad_SMD_1x07_P2.54mm",
    "TP": "TestPoint:TestPoint_Pad_D1.5mm",
    "MH": "MountingHole:MountingHole_2.2mm_M2_ISO7380",
    "ESP": "vector_mainboard:ESP32-S3-CAM_Carrier_2x20_P2.54_Row25.4",
}


def sh(n: int) -> str:
    return f"Connector_JST:JST_SH_BM{n:02d}B-SRSS-TB_1x{n:02d}-1MP_P1.00mm_Vertical"


# ---------------------------------------------------------------------------------------------
# Netlist + vi tri. Moi phan tu: (ref, lib_id, value, footprint, x, y, rot, {pin: net}, note)
# net None = no-connect.  Toa do theo luoi 2.54 mm.
# ---------------------------------------------------------------------------------------------
def C2(ref, val, fp, x, y, top, bot, lib="Device:C"):
    return (ref, lib, val, fp, x, y, 0, {"1": top, "2": bot})


# Tu hoa khong co cho tren carrier (khoang sau duoi carrier chi du cho C1 D8, xem docs/06):
# BOM ghi "sat MAX98357 Vin, servo" -> han tai dau tai/nguon, KHONG dat tren PCB (on_board = no).
OFF_BOARD = {
    "C2": "Ngoai board: han song song pad VOUT+/VOUT- cua MT3608#1 (+5V_ACT)",
    "C3": "Ngoai board: han song song pad VOUT+/VOUT- cua MT3608#2 (+5V_LOGIC)",
    "C4": "Ngoai board: han tai dau day servo nang SG90 (canh jack 3 chan)",
    "C5": "Ngoai board: han tai dau day servo dau (dau kia cua HEAD_BUS)",
    "C6": "Ngoai board: han tai chan Vin/GND module MAX98357",
}


# Khong phai linh kien mua rieng: lo bat vit, test point, pad han day nguon (khop attr footprint exclude_from_bom)
NOT_IN_BOM = {"H1", "H2", "H3", "TP1", "TP2", "TP3", "TP4", "TP5", "J1"}

ESP_NC = ["2", "5", "6", "7", "8", "9", "10", "11", "14", "15", "16", "17", "18",
          "21", "22", "30", "31", "32", "35", "38", "39"]

PARTS = {
    "power.kicad_sch": [
        ("J1", "Connector_Generic:Conn_01x02", "PWR_IN (SS-12D06 / TP4056 OUT-)", FP["WIRE2"], 71.12, 55.88, 0,
         {"1": "+VBAT", "2": "GND"}),
        ("J2", "Connector_Generic:Conn_01x04", "BOOST_ACT (MT3608#1 -> 5.0V)", FP["PAD4"], 71.12, 91.44, 0,
         {"1": "+VBAT", "2": "GND", "3": "+5V_ACT", "4": "GND"}),
        ("J3", "Connector_Generic:Conn_01x04", "BOOST_LOGIC (MT3608#2 -> 5.2V)", FP["PAD4"], 71.12, 132.08, 0,
         {"1": "+VBAT", "2": "GND", "3": "+5V_LOGIC", "4": "GND"}),
        C2("C1", "470uF 16V", FP["CP470"], 116.84, 55.88, "+VBAT", "GND", "Device:C_Polarized"),
        C2("C2", "470uF 16V", FP["CP470"], 116.84, 91.44, "+5V_ACT", "GND", "Device:C_Polarized"),
        C2("C4", "100uF 16V", FP["CP100"], 132.08, 91.44, "+5V_ACT", "GND", "Device:C_Polarized"),
        ("D1", "Diode:SS14", "SS14 (1N5819 SMA)", FP["SMA"], 129.54, 132.08, 0, {"2": "+5V_LOGIC", "1": "+5V_BOARD"}),
        C2("C3", "470uF 16V", FP["CP470"], 154.94, 132.08, "+5V_LOGIC", "GND", "Device:C_Polarized"),
        ("R2", "Device:R", "100k", FP["R"], 195.58, 55.88, 0, {"1": "+VBAT", "2": "VBAT_SENSE"}),
        ("R3", "Device:R", "100k", FP["R"], 210.82, 86.36, 0, {"1": "VBAT_SENSE", "2": "GND"}),
        C2("C9", "100nF", FP["C"], 226.06, 86.36, "VBAT_SENSE", "GND"),
        ("R1", "Device:R", "1k", FP["R"], 246.38, 55.88, 0, {"1": "+3V3_LOGIC", "2": "LED_PWR_A"}),
        ("D2", "Device:LED", "LED PWR (do)", FP["LED"], 261.62, 86.36, 90, {"2": "LED_PWR_A", "1": "GND"}),
        ("TP1", "Connector:TestPoint", "TP_GND", FP["TP"], 289.56, 60.96, 0, {"1": "GND"}),
        ("TP2", "Connector:TestPoint", "TP_5V", FP["TP"], 304.8, 60.96, 180, {"1": "+5V_BOARD"}),
        ("TP3", "Connector:TestPoint", "TP_3V3", FP["TP"], 320.04, 60.96, 180, {"1": "+3V3_LOGIC"}),
        ("TP4", "Connector:TestPoint", "TP_VBAT", FP["TP"], 335.28, 60.96, 180, {"1": "+VBAT"}),
        ("TP5", "Connector:TestPoint", "TP_5V_ACT", FP["TP"], 350.52, 60.96, 180, {"1": "+5V_ACT"}),
        ("H1", "Mechanical:MountingHole", "M2", FP["MH"], 289.56, 106.68, 0, {}),
        ("H2", "Mechanical:MountingHole", "M2", FP["MH"], 304.8, 106.68, 0, {}),
        ("H3", "Mechanical:MountingHole", "M2", FP["MH"], 320.04, 106.68, 0, {}),
    ],
    "mcu.kicad_sch": [
        ("U1", "vector_mainboard:ESP32-S3-CAM_N16R8_Board", "ESP32-S3-CAM N16R8 (thegioiic)", FP["ESP"],
         200.66, 142.24, 0,
         {**{p: None for p in ESP_NC},
          "1": "+3V3_LOGIC", "20": "+5V_BOARD", "40": "GND",
          "3": "I2C_SDA", "4": "I2C_SCL", "12": "SRV_LIFT_PWM", "13": "SRV_HEAD_PWM", "19": "MOT_L_IN1",
          "23": "VBAT_SENSE", "24": "MOT_R_IN2", "25": "I2S_LRCK", "26": "I2S_BCLK", "27": "I2S_DOUT",
          "28": "LCD_SCLK", "29": "LCD_MOSI", "33": "LCD_DC", "34": "IR_EMIT_EN", "36": "MOT_R_IN1",
          "37": "MOT_L_IN2"}),
        C2("C10", "100nF", FP["C"], 96.52, 101.6, "+3V3_LOGIC", "GND"),
        C2("C7", "100uF 6.3V tantal", FP["TANT100"], 111.76, 101.6, "+3V3_LOGIC", "GND", "Device:C_Polarized"),
        C2("C11", "100nF", FP["C"], 96.52, 172.72, "+5V_BOARD", "GND"),
        ("R4", "Device:R", "10k", FP["R"], 304.8, 101.6, 0, {"1": "+3V3_LOGIC", "2": "I2C_SDA"}),
        ("R5", "Device:R", "10k", FP["R"], 320.04, 101.6, 0, {"1": "+3V3_LOGIC", "2": "I2C_SCL"}),
    ],
    "motion.kicad_sch": [
        ("J4", "Connector_Generic:Conn_01x07", "DRV_IN (DRV8833 module)", FP["PAD7"], 109.22, 63.5, 0,
         {"1": "+VBAT", "2": "GND", "3": "MOT_L_IN1", "4": "MOT_L_IN2", "5": "MOT_R_IN1", "6": "MOT_R_IN2",
          "7": "DRV_nSLEEP"}),
        ("J5", "Connector_Generic:Conn_01x04", "DRV_OUT (AOUT1 AOUT2 BOUT1 BOUT2)", FP["PAD4"], 109.22, 114.3, 0,
         {"1": "MOT_L_A", "2": "MOT_L_B", "3": "MOT_R_A", "4": "MOT_R_B"}),
        ("J6", "Connector_Generic:Conn_01x02", "M_L (N20 trai)", FP["PH2"], 109.22, 142.24, 0,
         {"1": "MOT_L_A", "2": "MOT_L_B"}),
        ("J7", "Connector_Generic:Conn_01x02", "M_R (N20 phai)", FP["PH2"], 109.22, 162.56, 0,
         {"1": "MOT_R_A", "2": "MOT_R_B"}),
        C2("C8", "100nF", FP["C"], 162.56, 50.8, "+VBAT", "GND"),
        ("R14", "Device:R", "10k", FP["R"], 177.8, 50.8, 0, {"1": "+3V3_LOGIC", "2": "DRV_nSLEEP"}),
        ("R6", "Device:R", "10k", FP["R"], 162.56, 91.44, 0, {"1": "MOT_L_IN1", "2": "GND"}),
        ("R7", "Device:R", "10k", FP["R"], 177.8, 91.44, 0, {"1": "MOT_L_IN2", "2": "GND"}),
        ("R8", "Device:R", "10k", FP["R"], 193.04, 91.44, 0, {"1": "MOT_R_IN1", "2": "GND"}),
        ("R9", "Device:R", "10k", FP["R"], 208.28, 91.44, 0, {"1": "MOT_R_IN2", "2": "GND"}),
        ("J8", "Connector_Generic:Conn_01x03", "SRV_LIFT (SG90: S + -)", FP["HDR3"], 236.22, 139.7, 0,
         {"1": "SRV_LIFT_PWM", "2": "+5V_ACT", "3": "GND"}),
        ("R10", "Device:R", "10k", FP["R"], 177.8, 142.24, 0, {"1": "SRV_LIFT_PWM", "2": "GND"}),
    ],
    "sensors.kicad_sch": [
        ("J9", "Connector_Generic:Conn_01x10", "HEAD_BUS (LCD+ToF+SRV_HEAD) JST-SH", sh(10), 99.06, 71.12, 0,
         {"1": "+3V3_LOGIC", "2": "GND", "3": "LCD_SCLK", "4": "LCD_MOSI", "5": "LCD_DC", "6": "I2C_SDA",
          "7": "I2C_SCL", "8": "+5V_ACT", "9": "SRV_HEAD_PWM", "10": "GND"}),
        ("R11", "Device:R", "10k", FP["R"], 129.54, 71.12, 0, {"1": "SRV_HEAD_PWM", "2": "GND"}),
        C2("C5", "100uF 16V", FP["CP100"], 144.78, 71.12, "+5V_ACT", "GND", "Device:C_Polarized"),
        C2("C12", "100nF", FP["C"], 160.02, 71.12, "+3V3_LOGIC", "GND"),
        ("J10", "Connector_Generic:Conn_01x05", "SPK (MAX98357 module) JST-SH", sh(5), 99.06, 114.3, 0,
         {"1": "+5V_ACT", "2": "GND", "3": "I2S_BCLK", "4": "I2S_LRCK", "5": "I2S_DOUT"}),
        C2("C6", "100uF 16V", FP["CP100"], 129.54, 114.3, "+5V_ACT", "GND", "Device:C_Polarized"),
        ("J11", "Connector_Generic:Conn_01x08", "ADS (ADS1115 module, ADDR->GND tai module) JST-SH", sh(8),
         99.06, 157.48, 0,
         {"1": "+3V3_LOGIC", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA", "5": "CLIFF_FL", "6": "CLIFF_FR",
          "7": "CLIFF_RL", "8": "CLIFF_RR"}),
        C2("C13", "100nF", FP["C"], 129.54, 157.48, "+3V3_LOGIC", "GND"),
        ("J12", "Connector_Generic:Conn_01x04", "IMU (GY-BMI160)", FP["PAD4"], 99.06, 213.36, 0,
         {"1": "+3V3_LOGIC", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"}),
        ("J13", "Connector_Generic:Conn_01x06", "CLIFF_L (TCRT5000 FL+RL) JST-SH", sh(6), 279.4, 66.04, 0,
         {"1": "IR_A_FL", "2": "IR_A_RL", "3": "IR_SW", "4": "+3V3_LOGIC", "5": "CLIFF_FL", "6": "CLIFF_RL"}),
        ("J14", "Connector_Generic:Conn_01x06", "CLIFF_R (TCRT5000 FR+RR) JST-SH", sh(6), 279.4, 111.76, 0,
         {"1": "IR_A_FR", "2": "IR_A_RR", "3": "IR_SW", "4": "+3V3_LOGIC", "5": "CLIFF_FR", "6": "CLIFF_RR"}),
        ("R15", "Device:R", "180", FP["R"], 309.88, 63.5, 0, {"1": "+5V_BOARD", "2": "IR_A_FL"}),
        ("R16", "Device:R", "180", FP["R"], 325.12, 63.5, 0, {"1": "+5V_BOARD", "2": "IR_A_RL"}),
        ("R17", "Device:R", "180", FP["R"], 340.36, 63.5, 0, {"1": "+5V_BOARD", "2": "IR_A_FR"}),
        ("R18", "Device:R", "180", FP["R"], 355.6, 63.5, 0, {"1": "+5V_BOARD", "2": "IR_A_RR"}),
        ("R19", "Device:R", "10k", FP["R"], 309.88, 116.84, 0, {"1": "CLIFF_FL", "2": "GND"}),
        ("R20", "Device:R", "10k", FP["R"], 325.12, 116.84, 0, {"1": "CLIFF_RL", "2": "GND"}),
        ("R21", "Device:R", "10k", FP["R"], 340.36, 116.84, 0, {"1": "CLIFF_FR", "2": "GND"}),
        ("R22", "Device:R", "10k", FP["R"], 355.6, 116.84, 0, {"1": "CLIFF_RR", "2": "GND"}),
        ("Q1", "Transistor_BJT:MMBT2222A", "MMBT2222A", FP["SOT23"], 330.2, 172.72, 0,
         {"1": "Q1_B", "2": "GND", "3": "IR_SW"}),
        ("R12", "Device:R", "1k", FP["R"], 292.1, 172.72, 90, {"1": "IR_EMIT_EN", "2": "Q1_B"}),
        ("R13", "Device:R", "10k", FP["R"], 307.34, 190.5, 0, {"1": "Q1_B", "2": "GND"}),
    ],
}

TEXTS = {
    "power.kicad_sch": [
        (25.4, 25.4, 3.0, "1. POWER & PROTECTION — pin LiPo 1S -> TP4056(DW01) -> SS-12D06 -> +VBAT; 2x MT3608 tach ray"),
        (25.4, 33.02, 1.8, "+VBAT: VM DRV8833 (dong motor khong qua boost). +5V_ACT: servo + ampli. +5V_LOGIC -> 1N5819 -> +5V_BOARD -> chan 5V ESP32 -> LDO -> +3V3_LOGIC"),
        (25.4, 38.1, 1.8, "Dat hinh sao: tai pad GND cua J1 (OUT- TP4056). C1 470uF tren carrier (VM DRV). C2/C3 470uF han tai pad VOUT cua MT3608#1/#2 (ngoai board). TP1..TP5."),
        (279.4, 99.06, 1.8, "Lo bat vit M2 (H1..H3) - toa do trong cad/dimensions.json -> carrier_pcb"),
    ],
    "mcu.kicad_sch": [
        (25.4, 25.4, 3.0, "2. ESP32-S3 CORE — board ESP32-S3-CAM N16R8 han len carrier qua header 2x20 (2.54, hang cach 25.4)"),
        (25.4, 33.02, 1.8, "CAM: 35/36/37 (Octal PSRAM), 19/20 (USB native, de trong cho cong USB-C sau), 43/44 (UART0-CH340), 48 (WS2812), camera DVP -> no-connect tren carrier."),
        (25.4, 38.1, 1.8, "Strap: GPIO0 (LCD_DC, input tro khang cao), GPIO3/46 (servo, 10k keo xuong), GPIO45 (IR_EMIT_EN, 1k+10k xuong GND -> muc thap luc boot)."),
        (25.4, 43.18, 1.8, "I2C: R4/R5 10k keo len 3V3 (song song voi pull-up tren module GY -> ~2.5k hieu dung). Bus: OV2640 0x30, VL53L0X 0x29, BMI160 0x69, ADS1115 0x48."),
    ],
    "motion.kicad_sch": [
        (20.32, 22.86, 2.5, "3. MOTION — DRV8833 (VM = +VBAT) + 2x N20 + servo LIFT"),
        (20.32, 29.21, 1.5, "nSLEEP noi cung len 3V3 qua R14; 4 chan IN co 10k keo xuong (R6..R9) -> motor coast luc boot. 100nF han tai cuc moi motor (ngoai carrier)."),
        (20.32, 33.02, 1.5, "J4/J5: pad han day 26AWG tu module DRV8833 (mat duoi carrier). J6/J7: JST-PH 2.0 cho motor. J8: header 2.54 cho day servo SG90."),
    ],
    "sensors.kicad_sch": [
        (25.4, 25.4, 3.0, "4. SENSORS & HEAD UMBILICAL — 1 bo day mem duy nhat qua co (JST-SH 10P) + cap FPC camera"),
        (25.4, 33.02, 1.8, "HEAD_BUS: 3V3, GND, SCLK, MOSI, DC, SDA, SCL, 5V_ACT, SRV_HEAD, GND. LCD CS->GND, RST->RC tai dau. ToF + LCD + servo dau chung 1 bo."),
        (25.4, 38.1, 1.8, "CLIFF: 4x TCRT5000 tran. LED IR: 5V_BOARD -> 180R -> LED -> IR_SW (MMBT2222A SOT-23 low-side, GPIO45). Phototransistor: C->3V3, E->10k->GND, E->ADS1115 A0..A3."),
    ],
}


# ---------------------------------------------------------------------------------------------
# Thu vien symbol
# ---------------------------------------------------------------------------------------------
_lib_cache: dict = {}


def _load_lib(nick: str):
    if nick not in _lib_cache:
        path = os.path.join(PRJ, "lib", "vector_mainboard.kicad_sym") if nick == "vector_mainboard" \
            else os.path.join(KLIB, f"{nick}.kicad_sym")
        tree = parse(open(path, encoding="utf-8").read())
        _lib_cache[nick] = {s[1]: s for s in find_all(tree, "symbol")}
    return _lib_cache[nick]


def _flatten(nick: str, name: str):
    lib = _load_lib(nick)
    s = lib[name]
    ext = find(s, "extends")
    if not ext:
        return [x for x in s]
    parent = _flatten(nick, ext[1])
    pname = parent[1]
    out = [Sym("symbol"), name]
    child_props = {p[1]: p for p in find_all(s, "property")}
    for x in parent[2:]:
        if isinstance(x, list) and x and x[0] == "property":
            out.append(child_props.pop(x[1], x))
        elif isinstance(x, list) and x and x[0] == "symbol":
            y = list(x); y[1] = y[1].replace(pname, name, 1); out.append(y)
        else:
            out.append(x)
    for p in child_props.values():
        out.append(p)
    return out


def lib_symbol(lib_id: str):
    nick, name = lib_id.split(":", 1)
    s = _flatten(nick, name)
    s = list(s)
    s[1] = lib_id
    return s


def pins_of(lib_id: str):
    s = lib_symbol(lib_id)
    res = {}
    for u in find_all(s, "symbol"):
        for p in find_all(u, "pin"):
            at = find(p, "at"); num = find(p, "number")[1]; nm = find(p, "name")[1]
            res[num] = (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0, nm, str(p[1]))
    return res


def xform(px, py, rot):
    a = math.radians(rot)
    rx = px * math.cos(a) - py * math.sin(a)
    ry = px * math.sin(a) + py * math.cos(a)
    return rx, -ry


def away_dir(pin_angle, rot):
    """Huong (tren man hinh, do; 0=dong, 90=bac) di ra xa than symbol tai dau chan."""
    d = (pin_angle + 180 + rot) % 360
    return round(d) % 360


def r127(v):
    return round(v / 1.27) * 1.27


# ---------------------------------------------------------------------------------------------
def prop(name, val, x, y, rot=0, hide=False, justify=None, size=1.27):
    eff = [Sym("effects"), [Sym("font"), [Sym("size"), size, size]]]
    if justify:
        eff.append([Sym("justify"), Sym(justify)])
    p = [Sym("property"), name, val, [Sym("at"), x, y, rot]]
    if hide:
        p.append([Sym("hide"), Sym("yes")])
    p.append(eff)
    return p


def symbol_inst(lib_id, ref, val, fp, x, y, rot, sheet_uuid, pins, desc="", ds="", ref_at=None, val_at=None):
    """UUID co dinh theo (sheet, ref) -> PCB (gen_pcb.py) giu duoc lien ket path voi schematic."""
    ref_at = ref_at or (x + 2.54, y - 1.27, 0, "left")
    val_at = val_at or (x + 2.54, y + 1.27, 0, "left")
    hidden_ref = ref.startswith("#")
    e = [Sym("symbol"), [Sym("lib_id"), lib_id], [Sym("at"), x, y, rot], [Sym("unit"), 1],
         [Sym("exclude_from_sim"), Sym("no")], [Sym("in_bom"), Sym("no" if (hidden_ref or ref in NOT_IN_BOM) else "yes")],
         [Sym("on_board"), Sym("no" if (hidden_ref or ref in OFF_BOARD) else "yes")], [Sym("dnp"), Sym("no")],
         [Sym("uuid"), str(_uuid.uuid5(_uuid.NAMESPACE_URL, f"vector_mainboard/{sheet_uuid}/{ref}")) if not hidden_ref else uid()],
         prop("Reference", ref, ref_at[0], ref_at[1], ref_at[2], hide=hidden_ref, justify=ref_at[3]),
         prop("Value", val, val_at[0], val_at[1], val_at[2], justify=val_at[3]),
         prop("Footprint", fp or "", x, y, 0, hide=True),
         prop("Datasheet", ds, x, y, 0, hide=True),
         prop("Description", desc, x, y, 0, hide=True)]
    if ref in OFF_BOARD:
        e.append(prop("Lap_dat", OFF_BOARD[ref], x, y, 0, hide=True))
    for n in pins:
        e.append([Sym("pin"), n, [Sym("uuid"), uid()]])
    e.append([Sym("instances"), [Sym("project"), PROJECT,
                                 [Sym("path"), f"/{ROOT_UUID}/{sheet_uuid}", [Sym("reference"), ref], [Sym("unit"), 1]]]])
    return e


def wire(x1, y1, x2, y2):
    return [Sym("wire"), [Sym("pts"), [Sym("xy"), x1, y1], [Sym("xy"), x2, y2]],
            [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]], [Sym("uuid"), uid()]]


def glabel(name, x, y, d):
    rot, just = {0: (0, "left"), 180: (180, "right"), 90: (90, "left"), 270: (270, "right")}[d]
    return [Sym("global_label"), name, [Sym("shape"), Sym("passive")], [Sym("at"), x, y, rot],
            [Sym("fields_autoplaced"), Sym("yes")],
            [Sym("effects"), [Sym("font"), [Sym("size"), 1.27, 1.27]], [Sym("justify"), Sym(just)]],
            [Sym("uuid"), uid()],
            prop("Intersheetrefs", "${INTERSHEET_REFS}", x, y, 0, hide=True)]


def text(x, y, size, s):
    return [Sym("text"), s, [Sym("exclude_from_sim"), Sym("no")], [Sym("at"), x, y, 0],
            [Sym("effects"), [Sym("font"), [Sym("size"), size, size], [Sym("bold"), Sym("yes")] if size >= 2.5 else [Sym("thickness"), 0.2]],
             [Sym("justify"), Sym("left"), Sym("bottom")]],
            [Sym("uuid"), uid()]]


def build_sheet(fname, pwr_counter):
    sheet_uuid, paper = SHEETS[fname]
    items, used = [], {}
    flg_needed = []
    for (ref, lib_id, val, fp, x, y, rot, conn) in PARTS[fname]:
        used[lib_id] = True
        pins = pins_of(lib_id)
        sym = lib_symbol(lib_id)
        desc = next((p[2] for p in find_all(sym, "property") if p[1] == "Description"), "")
        ds = next((p[2] for p in find_all(sym, "property") if p[1] == "Datasheet"), "")
        if lib_id.startswith("vector_mainboard:ESP32"):
            ref_at, val_at = (x, y - 33.02, 0, "left"), (x, y + 33.02, 0, "left")
        elif lib_id.startswith("Connector_Generic"):
            top = y - max(v[1] for v in pins.values()); bot = y - min(v[1] for v in pins.values())
            ref_at, val_at = (x - 2.54, top - 3.81, 0, "left"), (x - 2.54, bot + 3.81, 0, "left")
        elif rot in (90, 270) and lib_id in ("Device:R", "Device:C"):
            ref_at, val_at = (x, y - 2.54, 0, None), (x, y + 2.54, 0, None)
        elif lib_id.startswith("Mechanical"):
            ref_at, val_at = (x, y - 3.81, 0, "left"), (x, y + 3.81, 0, "left")
        elif lib_id.startswith("Connector:TestPoint"):
            ref_at, val_at = (x + 1.27, y - 7.62 if rot == 0 else y + 7.62, 0, "left"), (x + 1.27, y - 5.08 if rot == 0 else y + 5.08, 0, "left")
        else:
            ref_at = val_at = None
        items.append(symbol_inst(lib_id, ref, val, fp, x, y, rot, sheet_uuid, list(pins), desc, ds, ref_at, val_at))
        for num, (px, py, pa, pname, ptype) in pins.items():
            if num not in conn:
                if lib_id.startswith(("Device", "Connector", "Diode", "Transistor", "vector_mainboard:ESP")):
                    raise SystemExit(f"{fname}: {ref} pin {num} ({pname}) chua noi")
                continue
            net = conn[num]
            dx, dy = xform(px, py, rot)
            ex, ey = round(x + dx, 2), round(y + dy, 2)
            if net is None:
                items.append([Sym("no_connect"), [Sym("at"), ex, ey], [Sym("uuid"), uid()]])
                continue
            d = away_dir(pa, rot)
            vx, vy = {0: (1, 0), 180: (-1, 0), 90: (0, -1), 270: (0, 1)}[d]
            sx, sy = round(ex + 2.54 * vx, 2), round(ey + 2.54 * vy, 2)
            items.append(wire(ex, ey, sx, sy))
            if net in RAILS:
                if d in (90, 270):
                    if net == "GND":
                        prot = 0 if d == 270 else 180
                    else:
                        prot = 0 if d == 90 else 180
                    pwr_counter[0] += 1
                    pr = f"#PWR{pwr_counter[0]:03d}"
                    vy_txt = sy - 3.81 if (prot == 0) != (net == "GND") else sy + 3.81
                    items.append(symbol_inst(RAILS[net], pr, net, "", sx, sy, prot, sheet_uuid, ["1"],
                                             ref_at=(sx, sy, 0, None), val_at=(sx, vy_txt, 0, None)))
                    used[RAILS[net]] = True
                else:
                    items.append(glabel(net, sx, sy, d))
            else:
                items.append(glabel(net, sx, sy, d))
    if fname == "power.kicad_sch":
        # PWR_FLAG cho moi ray nguon khong co chan power_out dieu khien
        fx = 365.76
        for i, net in enumerate(["+VBAT", "GND", "+5V_ACT", "+5V_LOGIC", "+5V_BOARD"]):
            y0 = 152.4 + i * 15.24
            pwr_counter[0] += 1
            items.append(symbol_inst("power:PWR_FLAG", f"#FLG{i + 1:02d}", "PWR_FLAG", "", fx, y0, 0, sheet_uuid, ["1"],
                                     ref_at=(fx, y0, 0, None), val_at=(fx, y0 - 3.81, 0, None)))
            used["power:PWR_FLAG"] = True
            items.append(wire(fx, y0, fx, y0 + 5.08))
            prot = 180 if net != "GND" else 0
            pwr_counter[0] += 1
            items.append(symbol_inst(RAILS[net], f"#PWR{pwr_counter[0]:03d}", net, "", fx, y0 + 5.08, prot, sheet_uuid, ["1"],
                                     ref_at=(fx, y0 + 5.08, 0, None), val_at=(fx + 2.54, y0 + 8.89, 0, "left")))
            used[RAILS[net]] = True
    for (x, y, size, s) in TEXTS.get(fname, []):
        items.append(text(x, y, size, s))
    libs = [Sym("lib_symbols")] + [lib_symbol(l) for l in sorted(used)]
    doc = [Sym("kicad_sch"), [Sym("version"), 20250610], [Sym("generator"), "konnect"], [Sym("generator_version"), "10.0"],
           [Sym("uuid"), _sheet_file_uuid(fname)], [Sym("paper"), paper],
           [Sym("title_block"), [Sym("title"), "Vector v18 Pro Max — Carrier Mainboard"],
            [Sym("date"), "2026-12-16"], [Sym("rev"), "A"], [Sym("company"), "GD4 (khong firmware)"],
            [Sym("comment"), 1, "Nguon: docs/02_bom.md, docs/03 §4, cad/dimensions.json"]],
           libs] + items + [[Sym("embedded_fonts"), Sym("no")]]
    path = os.path.join(PRJ, fname)
    open(path, "w", encoding="utf-8", newline="\n").write(dump(doc) + "\n")
    return path


def _sheet_file_uuid(fname):
    path = os.path.join(PRJ, fname)
    try:
        t = parse(open(path, encoding="utf-8").read())
        return find(t, "uuid")[1]
    except Exception:
        return uid()


if __name__ == "__main__":
    cnt = [0]
    for f in SHEETS:
        print("wrote", build_sheet(f, cnt))
