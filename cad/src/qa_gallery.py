"""Sinh trang HTML tong hop (anh render + ket qua kiem tra + kich thuoc) de QA doc lap soi truc tiep.
Ghi ra cad/renders/qa_gallery.html (duong dan anh tuong doi -> mo qua http.server tai thu muc cad/)."""
from __future__ import annotations

import html
import json

from common import CAD, D, REPORTS, RENDERS

IMAGES = ["iso_front_left", "iso_rear_right", "front", "rear", "side_left", "top", "exploded", "section_y0",
          "section_x_headpivot", "pose_head_up", "pose_head_down", "pose_lift_up", "pose_lift_down"]


def main(overall: dict | None = None):
    rep = json.loads((REPORTS / "checks.json").read_text(encoding="utf-8"))
    tilt = rep["head_tilt_sweep"]
    lift = rep["lift_sweep"]
    g = rep["lift_x_tilt_grid"]
    rows = [
        ("Ket qua tong checks.py", "PASS" if rep["PASS"] else "FAIL"),
        ("Chi tiet / loi hinh hoc", f"{rep['geometry']['n_parts']} / {len(rep['geometry']['bad'])}"),
        ("The tich vo than lo ngoai bao hinh (mm3)", rep["envelope"]["body_volume_outside_envelope_mm3"]),
        ("Dam xuyen tinh: so cap kiem tra / so cap giao", f"{rep['static']['pairs_tested']} / {len(rep['static']['clashes'])}"),
        ("Quet gat dau (buoc 2.5 deg): so dam xuyen / khe ho dau-than nho nhat (mm)",
         f"{sum(len(r['clashes']) for r in tilt)} / {min(r['head_to_body_min_mm'] for r in tilt)}"),
        ("Quet tay nang: dam xuyen / khe ho min toi than, dau, xich (mm)",
         f"{sum(len(r['clashes']) for r in lift)} / {min(r['to_body_min_mm'] for r in lift)}, "
         f"{min(r['to_head_min_mm'] for r in lift)}, {min(r['to_track_min_mm'] for r in lift)}"),
        ("Luoi cheo tay nang x gat dau", f"{g['n']} tu the, {len(g['clashes'])} dam xuyen, khe ho min {g['min_clearance_mm']} mm tai {g['at']}"),
        ("Doc lai STEP", ", ".join(f"{s['file']}: {s['solids']}/{s['expected_solids']} solid, valid={s['all_valid']}" for s in rep["step_reimport"])),
    ]
    if overall:
        rows.insert(0, ("Kich thuoc tong (D x R x C, mm)", overall["text"]))
    hd, ld = D["head"]["tilt_deg"], D["lift"]["angle_deg"]
    rows.append(("Hanh trinh", f"gat dau {hd['min']}..{hd['max']} deg (duong = ngang len); tay nang {ld['min']}..{ld['max']} deg (0 = ha thap nhat)"))
    t = "".join(f"<tr><td>{html.escape(str(a))}</td><td>{html.escape(str(b))}</td></tr>" for a, b in rows)
    imgs = "".join(f'<figure><img src="{n}.png" alt="{n}"><figcaption>{n}.png</figcaption></figure>' for n in IMAGES if (RENDERS / f"{n}.png").exists())
    dims = html.escape(json.dumps({k: D[k] for k in ("layout", "head", "lift", "drivetrain")}, indent=1, ensure_ascii=False)[:20000])
    page = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><link rel="icon" href="data:,"><title>QA robot Vector v2</title>
<style>body{{font-family:system-ui,sans-serif;margin:16px;background:#f4f5f7;color:#111}}table{{border-collapse:collapse;background:#fff}}
td{{border:1px solid #ccc;padding:4px 8px;vertical-align:top}}figure{{display:inline-block;margin:8px;background:#fff;padding:6px}}
img{{width:640px;max-width:100%}}pre{{background:#fff;max-height:400px;overflow:auto;font-size:11px}}</style></head><body>
<h1>Robot kieu Anki Vector - ban v2 (thiet ke lai "chibi")</h1>
<p>He toa do: X tien (mat robot), Y trai, Z len; don vi mm. Anh side_left / pose_head_* nhin tu ben TRAI robot (+Y) -> mat robot o ben TRAI anh.
Dau gat am (pose_head_down) = mat cui xuong; duong (pose_head_up) = mat ngang len. Mat (mat mau xanh) chi la trang tri render tren LCD.</p>
<h2>Ket qua kiem tra tu dong (checks.py)</h2><table>{t}</table>
<h2>13 anh render</h2>{imgs}
<h2>Trich dimensions.json (layout / head / lift / drivetrain)</h2><pre>{dims}</pre></body></html>"""
    (RENDERS / "qa_gallery.html").write_text(page, encoding="utf-8")
    print("wrote", RENDERS / "qa_gallery.html")


if __name__ == "__main__":
    import sys
    main({"text": sys.argv[1]} if len(sys.argv) > 1 else None)
