"""GD4 — sinh trang review carrier PCB cho QA doc lap (agy-minion): pcb/v2/export/review.html.
So lieu doc thang tu file KiCad (khong nhap tay): ERC/DRC json, vector_mainboard.kicad_pcb, .kicad_pro,
cad/dimensions.json, docs/03 (bang GPIO), cad/export/reports/checks.json (va cham carrier trong CAD).

    .venv/Scripts/python.exe pcb/v2/tools/qa_page.py
    python -m http.server 8765 --bind 127.0.0.1 (tai thu muc goc du an) -> http://127.0.0.1:8765/pcb/v2/export/review.html
"""
import fnmatch
import html
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sexp  # noqa: E402

PCB = os.path.normpath(os.path.join(HERE, ".."))          # thu muc phien ban: pcb/v1 hoac pcb/v2
ROOT = os.path.normpath(os.path.join(PCB, "..", ".."))
PRJ = os.path.join(PCB, "vector_mainboard")
OUT = os.path.join(PCB, "export", "review.html")
KEEP = (10.0, 24.0, -13.9, 13.9)   # vung cam dong anten (CAD x0, x1, y0, y1)
REQUIRED_SILK = ["M_L", "M_R", "SRV_HEAD", "SRV_LIFT", "CLIFF_L", "CLIFF_R", "SPK", "HEAD_BUS"]


def cad(x, y):
    return round(x - 100, 2), round(100 - y, 2)


def kids(e, name):
    return [q for q in e if isinstance(q, list) and q and str(q[0]) == name]


def one(e, name, default=None):
    k = kids(e, name)
    return k[0] if k else default


def load_board():
    b = sexp.parse(open(os.path.join(PRJ, "vector_mainboard.kicad_pcb"), encoding="utf-8").read())
    segs, vias, pads, fps, texts, edge = [], [], [], [], [], []
    for s in kids(b, "segment"):
        a, c = one(s, "start"), one(s, "end")
        segs.append(dict(layer=str(one(s, "layer")[1]), net=str(one(s, "net")[1]), w=float(one(s, "width")[1]),
                         a=(float(a[1]), float(a[2])), b=(float(c[1]), float(c[2]))))
    for v in kids(b, "via"):
        at = one(v, "at")
        vias.append(dict(net=str(one(v, "net")[1]), at=(float(at[1]), float(at[2])), d=float(one(v, "size")[1]),
                         drill=float(one(v, "drill")[1])))
    for t in kids(b, "gr_text"):
        at = one(t, "at")
        texts.append(dict(text=str(t[1]), layer=str(one(t, "layer")[1]), at=(float(at[1]), float(at[2]))))
    for g in kids(b, "gr_line") + kids(b, "gr_arc"):
        if str(one(g, "layer")[1]) == "Edge.Cuts":
            for k in ("start", "mid", "end"):
                p = one(g, k)
                if p:
                    edge.append((float(p[1]), float(p[2])))
    for fp in kids(b, "footprint"):
        at = one(fp, "at")
        X, Y = float(at[1]), float(at[2])
        A = float(at[3]) if len(at) > 3 else 0.0
        ref = next((str(p[2]) for p in kids(fp, "property") if str(p[1]) == "Reference"), "?")
        val = next((str(p[2]) for p in kids(fp, "property") if str(p[1]) == "Value"), "")
        layer = str(one(fp, "layer")[1])
        fps.append(dict(ref=ref, val=val, layer=layer, at=(X, Y), a=A, lib=str(fp[1])))
        ca, sa = math.cos(math.radians(A)), math.sin(math.radians(A))
        for p in kids(fp, "pad"):
            pat = one(p, "at")
            px, py = float(pat[1]), float(pat[2])
            net = one(p, "net")
            pads.append(dict(ref=ref, num=str(p[1]), net=str(net[1]) if net else "",
                             at=(X + px * ca + py * sa, Y - px * sa + py * ca),
                             size=tuple(float(q) for q in one(p, "size")[1:3]), kind=str(p[2])))
    return segs, vias, pads, fps, texts, edge


def seg_rect_hit(a, b, r):
    """doan thang [a,b] (toa do CAD) co cat hinh chu nhat r=(x0,x1,y0,y1) khong (lay mau day)."""
    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05))
    for k in range(n + 1):
        x = a[0] + (b[0] - a[0]) * k / n
        y = a[1] + (b[1] - a[1]) * k / n
        if r[0] <= x <= r[1] and r[2] <= y <= r[3]:
            return True
    return False


def netclass_width():
    p = json.load(open(os.path.join(PRJ, "vector_mainboard.kicad_pro"), encoding="utf-8"))
    ns = p["net_settings"]
    cls = {c["name"]: c for c in ns["classes"]}
    pats = ns.get("netclass_patterns", [])

    def f(net):
        for q in pats:
            if fnmatch.fnmatchcase(net, q["pattern"]):
                return q["netclass"], cls[q["netclass"]]["track_width"]
        return "Default", cls["Default"]["track_width"]
    return f, cls, p["board"]["design_settings"]["rules"]


def gpio_table():
    lines = open(os.path.join(ROOT, "docs", "03_hardware_architecture.md"), encoding="utf-8").read().splitlines()
    s = next(i for i, l in enumerate(lines) if l.startswith("| GPIO |"))
    rows = []
    for l in lines[s:]:
        if not l.startswith("|"):
            break
        if set(l.replace("|", "").strip()) <= {"-", " "}:
            continue
        rows.append([c.strip() for c in l.strip("|").split("|")])
    return rows


def table(head, rows, cls=""):
    h = "".join(f"<th>{html.escape(str(x))}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{html.escape(str(x))}</td>" for x in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><tr>{h}</tr>{b}</table>'


def main():
    segs, vias, pads, fps, texts, edge = load_board()
    erc = json.load(open(os.path.join(PCB, "export", "erc_report.json"), encoding="utf-8"))
    drc = json.load(open(os.path.join(PCB, "export", "drc_report.json"), encoding="utf-8"))
    D = json.load(open(os.path.join(ROOT, "cad", "dimensions.json"), encoding="utf-8"))
    cw, classes, rules = netclass_width()

    ex = [cad(x, y) for x, y in edge]
    bx0, bx1 = min(p[0] for p in ex), max(p[0] for p in ex)
    by0, by1 = min(p[1] for p in ex), max(p[1] for p in ex)

    # ---- do rong track theo net
    per = {}
    for s in segs:
        if s["layer"] not in ("F.Cu", "B.Cu"):
            continue
        L = math.hypot(s["b"][0] - s["a"][0], s["b"][1] - s["a"][1])
        q = per.setdefault(s["net"], dict(L=0.0, full=0.0, wmin=9, wmax=0, far=0.0, row=0.0))
        cname, req = cw(s["net"])
        q["L"] += L
        q["wmin"], q["wmax"] = min(q["wmin"], s["w"]), max(q["wmax"], s["w"])
        if s["w"] >= req - 1e-6:
            q["full"] += L
        else:
            mid = ((s["a"][0] + s["b"][0]) / 2, (s["a"][1] + s["b"][1]) / 2)
            # khoang cach toi MEP pad gan nhat cung net (xap xi: tam - nua canh lon)
            dmin = min((math.hypot(mid[0] - p["at"][0], mid[1] - p["at"][1]) - max(p["size"]) / 2
                        for p in pads if p["net"] == s["net"]), default=99)
            # via cung net: chinh via (O0.6) da la cho thu hep -> doan cuong vao via tinh nhu chan pad
            dmin = min([dmin] + [math.hypot(mid[0] - v["at"][0], mid[1] - v["at"][1]) - 0.3
                                 for v in vias if v["net"] == s["net"]])
            mx, my = cad(*mid)
            if abs(abs(my) - 12.7) <= 1.3 and -40.7 <= mx <= 10.4:
                q["row"] += L          # bang qua hang chan ESP (khe 0.94 mm giua pad) - bat buoc thu hep
            elif dmin > 1.7:
                q["far"] += L
    wrows = []
    for net in sorted(per, key=lambda n: (-cw(n)[1], n)):
        q = per[net]
        cname, req = cw(net)
        if req < 0.3 and net != "GND":
            continue
        wrows.append([net, cname, req, round(q["wmin"], 2), round(q["wmax"], 2), round(q["L"], 1),
                      f"{100 * q['full'] / q['L']:.0f}%" if q["L"] else "-", round(q["L"] - q["full"], 1),
                      round(q["row"], 1), round(q["far"], 1)])
    sig_w = sorted({s["w"] for s in segs if cw(s["net"])[1] < 0.3 and s["net"] != "GND"})

    # ---- vung cam anten
    ko_tr = [s for s in segs if seg_rect_hit(cad(*s["a"]), cad(*s["b"]), KEEP)]
    ko_via = [v for v in vias if KEEP[0] <= cad(*v["at"])[0] <= KEEP[1] and KEEP[2] <= cad(*v["at"])[1] <= KEEP[3]]
    ko_pad = [p for p in pads if KEEP[0] <= cad(*p["at"])[0] <= KEEP[1] and KEEP[2] <= cad(*p["at"])[1] <= KEEP[3]]

    # ---- co khi
    cp = D["carrier_pcb"]
    holes = [f for f in fps if f["ref"] in ("H1", "H2", "H3")]
    mrows = [["Board (Edge.Cuts bbox, CAD mm)", f"x {bx0}..{bx1}, y {by0}..{by1}  =>  {bx1 - bx0:.1f} x {by1 - by0:.1f} mm",
              f"dimensions.json carrier_pcb.bbox_xy = {cp['bbox_xy']}"],
             ["Day / lop", f"{cp['t']} mm, {cp['layers']} lop (FR4)", f"z {cp['z_bottom']}..{cp['z_bottom'] + cp['t']:.1f}"]]
    for h in sorted(holes, key=lambda f: f["ref"]):
        mrows.append([f"Lo vit {h['ref']} (M2, {h['lib'].split(':')[-1]})", str(cad(*h["at"])),
                      f"dimensions.json holes_m2: {cp['holes_m2']}"])
    u1 = next(f for f in fps if f["ref"] == "U1")
    mrows.append(["Tam 2 hang chan ESP32 (U1)", str(cad(*u1["at"])), cp["esp_header"]])
    esp = D["components"]["esp32s3_cam_board"]
    mrows.append(["Cong USB-C cua ESP32 (2 cong, tren mat board ESP z>=25)",
                  f"y = {esp['usb_c']['y_centers']}, nho {esp['usb_c']['overhang']} mm qua mep sau board ESP (x -40.5)",
                  f"Carrier mep sau x {bx0}; carrier o z {cp['z_bottom']}..{cp['z_bottom'] + cp['t']:.1f} (duoi board ESP 2.5 mm) -> khong che cong"])
    for k in ("tp4056", "switch"):
        if k in D["layout"]:
            mrows.append([f"{k} (layout, khong nam tren carrier)", json.dumps(D["layout"][k], ensure_ascii=False)[:160], "kiem tra va cham trong bang CAD ben duoi"])

    # ---- silk
    silk = [(t["text"], t["layer"], cad(*t["at"])) for t in texts if "SilkS" in t["layer"]]
    have = " ".join(t[0] for t in silk)
    srows = [[k, "CO" if k in have else "THIEU"] for k in REQUIRED_SILK]
    srows.append(["TOUCH", "KHONG AP DUNG - TTP223 da bo khoi du an (khong co cong cam ung)"])

    # ---- CAD
    crows, cad_note = [], "chua co cad/export/reports/checks.json"
    rdir = os.path.join(ROOT, "cad", "export", "reports")
    if os.path.exists(os.path.join(rdir, "checks.json")):
        rep = json.load(open(os.path.join(rdir, "checks.json"), encoding="utf-8"))
        st = rep["static"]
        cad_note = (f"checks.py (toan bo robot, co carrier): PASS={rep['PASS']}; dam xuyen tinh {st['pairs_tested']} cap, "
                    f"{len(st['clashes'])} cap giao; quet gat dau {sum(len(r['clashes']) for r in rep['head_tilt_sweep'])} va cham; "
                    f"quet tay nang {sum(len(r['clashes']) for r in rep['lift_sweep'])} va cham")
        for c in st["clashes"]:
            crows.append(["checks.py giao", json.dumps(c, ensure_ascii=False)[:200], "", ""])
    fj = os.path.join(rdir, "carrier_fit.json")
    if os.path.exists(fj):
        fit = json.load(open(fj, encoding="utf-8"))
        cad_note += f" | carrier_fit.py: PASS={fit['PASS']}, {fit['n_blocks']} khoi carrier, chi tiet trong {fit['near_mm']} mm: {len(fit['parts'])}"
        for r in fit["parts"]:
            crows.append([r["part"], r["min_mm"], r["common_mm3"], r["carrier_block_bbox_xyz"]])

    v = drc.get("violations", [])
    body = [
        "<h1>Vector v18 Pro Max — Carrier Mainboard: trang review GD4</h1>",
        f"<p>Tao tu file thiet ke (khong nhap tay). KiCad {drc.get('kicad_version', '')}. Toa do theo he CAD: X tien, Y trai (mm).</p>",
        "<h2>1. ERC / DRC</h2>",
        table(["Kiem tra", "Ket qua"], [
            ["ERC (schematic, 4 sheet)", f"{erc.get('errors', len(erc.get('violations', [])))} loi, {erc.get('warnings', 0)} canh bao"],
            ["DRC vi pham (moi muc do)", len(v)],
            ["DRC chua noi (unconnected)", len(drc.get("unconnected_items", []))],
            ["DRC lech schematic (parity)", len(drc.get("schematic_parity", []))],
            ["Luat JLCPCB 2 lop", f"clearance {rules.get('min_clearance')} mm, track min {rules.get('min_track_width')} mm, "
                                  f"via {rules.get('min_via_diameter')}/{rules.get('min_through_hole_diameter')} mm, "
                                  f"dong-mep {rules.get('min_copper_edge_clearance')} mm"],
        ]),
        "<h2>2. Bang GPIO cuoi cung (docs/03)</h2>", table(gpio_table()[0], gpio_table()[1:], "small"),
        "<h2>3. So do nguyen ly</h2>",
        *[f'<figure><img src="../renders/{n}.png"><figcaption>{n}</figcaption></figure>' for n in
          ("sch_1_power", "sch_2_esp32_core", "sch_3_motion", "sch_4_sensors_headbus")],
        '<p><a href="schematic.pdf">schematic.pdf</a> · <a href="pcb_layers.pdf">pcb_layers.pdf</a></p>',
        "<h2>4. PCB</h2>",
        '<figure><img class="svg" src="pcb_top.svg"><figcaption>Mat tren: F.Cu + mask + silk + Edge.Cuts</figcaption></figure>',
        '<figure><img class="svg" src="pcb_bottom.svg"><figcaption>Mat duoi (lat guong): B.Cu + mask + silk</figcaption></figure>',
        *[f'<figure><img src="../renders/{n}.png"><figcaption>{n}</figcaption></figure>' for n in
          ("pcb_3d_top", "pcb_3d_bottom", "pcb_3d_iso")],
        "<h2>5. Do rong track nguon (do tu .kicad_pcb)</h2>",
        "<p>Quy tac router: net nguon chi duoc thu hep (0.4 mm) o (1) trong ban kinh 1.6 mm quanh pad cua chinh net "
        "(vao pad JST-SH buoc 1.0 mm, pad 0805) va (2) khi bang qua 2 hang chan ESP32 |y| = 12.7: khe giua 2 pad O1.6 buoc 2.54 "
        "chi 0.94 mm (track 0.6/0.8 + 2 x khe 0.2 &gt; 0.94), 2 dau hang la vung cam anten / mep board nen bat buoc thu hep. "
        "Doan cuong noi vao via cung net (O0.6) cung tinh la chan. "
        "Cot 'hep cho khac' (cach mep pad / via cung net &gt; 1.7 mm, ngoai dai hang chan) phai = 0.</p>",
        table(["Net", "Netclass", "Yeu cau (mm)", "W min", "W max", "Tong dai (mm)", "% du rong", "Hep tong (mm)",
               "Hep qua hang chan ESP (mm)", "Hep cho khac (mm)"], wrows),
        f"<p>Do rong track tin hieu dang dung: {sig_w} mm. GND: do dong 2 mat (F.Cu + B.Cu) + via khau; "
        f"tong via {len(vias)} (GND {sum(1 for x in vias if x['net'] == 'GND')}), via {vias[0]['d']}/{vias[0]['drill']} mm.</p>",
        "<h2>6. Vung cam dong anten (CAD x 10..24, |y| &lt;= 13.9)</h2>",
        table(["Loai dong trong vung cam", "So luong"], [["Track", len(ko_tr)], ["Via", len(ko_via)], ["Pad", len(ko_pad)],
                                                       ["Zone GND", "bi cat boi zone keepout ANTENNA_KEEPOUT"]]),
        "<h2>7. Co khi / khop CAD</h2>", table(["Hang muc", "Gia tri", "Doi chieu"], mrows),
        f"<p>{html.escape(cad_note)}</p>",
        table(["Chi tiet CAD", "Khe ho nho nhat toi carrier (mm)", "The tich giao (mm3)",
               "Khoi carrier gan nhat: bbox x0,x1,y0,y1,z0,z1 (CAD)"], crows or [["(chua co)", "", "", ""]], "small"),
        "<p>Khe 0 + giao 0 = tiep xuc mat co chu dich (carrier ngoi tren gia do sau z 19.7 va 3 tru vit M2).</p>",
        '<figure><img src="../../../cad/renders/carrier_fit.png" onerror="this.parentNode.style.display=\'none\'">'
        '<figcaption>carrier trong khung CAD</figcaption></figure>',
        "<h2>8. Silkscreen</h2>", table(["Nhan bat buoc", "Trang thai"], srows),
        table(["Text", "Lop", "Vi tri CAD"], [[t[0], t[1], t[2]] for t in silk], "small"),
        "<h2>9. Danh sach linh kien tren carrier</h2>",
        table(["Ref", "Gia tri", "Mat", "Vi tri CAD", "Footprint"],
              [[f["ref"], f["val"], "tren" if f["layer"] == "F.Cu" else "duoi", cad(*f["at"]), f["lib"]]
               for f in sorted(fps, key=lambda f: (f["ref"][0], int("".join(c for c in f["ref"] if c.isdigit()) or 0)))], "small"),
    ]
    css = ("body{font-family:Segoe UI,Arial,sans-serif;margin:24px;max-width:1500px}table{border-collapse:collapse;margin:8px 0 18px}"
           "td,th{border:1px solid #bbb;padding:3px 8px;text-align:left;vertical-align:top}th{background:#eee}"
           "table.small{font-size:12px}figure{margin:10px 0}img{max-width:100%;border:1px solid #ccc}"
           "img.svg{background:#1a1a1a;width:100%}figcaption{font-size:13px;color:#555}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(f"<!doctype html><html><head><meta charset='utf-8'><link rel='icon' href='data:,'><title>Carrier PCB review</title>"
                                           f"<style>{css}</style></head><body>{''.join(body)}</body></html>")
    print("ghi", OUT)
    print("antenna keepout: track", len(ko_tr), "via", len(ko_via), "pad", len(ko_pad))
    for r in wrows:
        print("  ", r)


if __name__ == "__main__":
    main()
