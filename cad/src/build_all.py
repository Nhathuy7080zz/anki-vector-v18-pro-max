"""Chay toan bo Giai doan 3: dung CAD -> xuat 7 file STEP -> kiem tra dam xuyen/hanh trinh -> render.

    python build_all.py            # tat ca
    python build_all.py --no-render
    python build_all.py --no-check

Moi kich thuoc doc tu cad/dimensions.json. Ket qua: cad/export/step/*.step, cad/export/reports/checks.{json,md},
cad/renders/*.png
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # tranh loi cap phat bo nho OpenBLAS (numpy)

import sys
import time

import assembly
import checks
import render


def main(argv):
    t = time.time()
    P = assembly.build_parts()
    paths = assembly.export_all(P)
    for k, p in paths.items():
        print(f"STEP {k:18s} {p.stat().st_size // 1024:6d} KB  {p}")
    ok = True
    if "--no-check" not in argv:
        ok = checks.run()["PASS"]
    if "--no-render" not in argv:
        render.run()
    print(f"Xong trong {time.time() - t:.0f} s - kiem tra: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
