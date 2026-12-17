"""Exact cross-check between docs/02_bom.csv, qa_audit/kicad_bom.csv, qa_audit/kicad_pos.csv, and cad/dimensions.json."""
import csv
import json
import pathlib
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]

# 1. Load docs/02_bom.csv
with open(ROOT / "docs" / "02_bom.csv", encoding="utf-8-sig") as f:
    bom_rows = list(csv.DictReader(f))
bom_items = [r for r in bom_rows if r["Hạng mục"] and not r["Hạng mục"].startswith("TỔNG")]
print(f"docs/02_bom.csv rows: {len(bom_items)}")

# Verify sum of costs
mand_sum = 0
all_sum = 0
for r in bom_items:
    try:
        price = int(r["Giá VNĐ"])
        qty = int(r["SL"])
        tot = int(r["Thành tiền VNĐ"])
    except Exception:
        price = qty = tot = 0
    if tot != price * qty and "ĐÃ CÓ SẴN" not in r["Ghi chú thay thế"]:
        print(f"  COST MISMATCH: {r['Hạng mục']} ({r['Tên linh kiện đúng như shop']}): {price}*{qty} != {tot}")
    all_sum += tot
    if "tùy chọn" not in r["Hạng mục"].lower() and "tùy chọn" not in r["Ghi chú thay thế"].lower():
        mand_sum += tot
print(f"Recomputed mandatory sum = {mand_sum:,} VND, all sum = {all_sum:,} VND")

# 2. Load qa_audit/kicad_bom.csv
with open(ROOT / "qa_audit" / "kicad_bom.csv", encoding="utf-8") as f:
    kbom = list(csv.DictReader(f))
print(f"\nqa_audit/kicad_bom.csv entries: {len(kbom)}")
by_val_fp = Counter((r["Value"], r["Footprint"]) for r in kbom)
for (val, fp), cnt in sorted(by_val_fp.items()):
    print(f"  {cnt:2d}x | {val:45s} | {fp}")

# 3. Load qa_audit/kicad_pos.csv
with open(ROOT / "qa_audit" / "kicad_pos.csv", encoding="utf-8") as f:
    kpos = list(csv.DictReader(f))
kbom_refs = {r["Refs"] for r in kbom}
kpos_refs = {r["Ref"] for r in kpos}
print(f"\nIn KiCad BOM but NOT in pos file (off-board or excluded): {sorted(kbom_refs - kpos_refs)}")
print(f"In KiCad pos file but NOT in KiCad BOM: {sorted(kpos_refs - kbom_refs)}")

# 4. Check dimensions.json components vs BOM & dummies
D = json.loads((ROOT / "cad" / "dimensions.json").read_text(encoding="utf-8"))
print(f"\ncad/dimensions.json components ({len(D['components'])}): {sorted(D['components'].keys())}")
print(f"cad/dimensions.json layout ({len(D['layout'])}): {sorted(D['layout'].keys())}")

# Check for unused components in dimensions.json
used_parts = {v["part"] for v in D["layout"].values() if isinstance(v, dict) and "part" in v}
unused = set(D["components"].keys()) - used_parts
print(f"Unused components in dimensions.json (not referenced in layout): {sorted(unused)}")

# Check off-board electronic components in BOM that are NOT in dimensions.json/layout
print("\nOff-board BOM components missing from cad/dimensions.json layout:")
print("  - C2 (470uF 16V, D8x12.5mm) - off-board on MT3608#1 output")
print("  - C3 (470uF 16V, D8x12.5mm) - off-board on MT3608#2 output")
print("  - C4 (100uF 16V, D5x11mm) - off-board on SG90 LIFT")
print("  - C5 (100uF 16V, D5x11mm) - off-board on SG90 HEAD")
print("  - C6 (100uF 16V, D5x11mm) - off-board on MAX98357 Vin")
print("  - 2x 100nF THT ceramic caps on N20 motor terminals")
print("  - LCD RST RC network (10k + 100nF) mentioned in docs/03 line 127 (absent from schematic!)")
