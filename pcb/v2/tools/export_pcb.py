"""GD4 — xuat file san xuat / review tu vector_mainboard.kicad_pcb bang kicad-cli (khong SWIG).

    .venv/Scripts/python.exe pcb/v2/tools/export_pcb.py
Ket qua:
  pcb/v2/export/mainboard.step            STEP co linh kien, goc user (100,100) = goc CAD (x_cad = X-100, y_cad = 100-Y)
  pcb/v2/export/pcb_top.svg / pcb_bottom.svg  dong + silk + mask + vien (mat duoi da lat guong)
  pcb/v2/export/pcb_layers.pdf            moi lop 1 trang
  pcb/v2/export/gerber/                   Gerber + khoan (JLCPCB)
  pcb/v2/renders/pcb_3d_top.png, pcb_3d_bottom.png, pcb_3d_iso.png
"""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PCB_DIR = os.path.normpath(os.path.join(HERE, ".."))
BOARD = os.path.join(PCB_DIR, "vector_mainboard", "vector_mainboard.kicad_pcb")
EXP = os.path.join(PCB_DIR, "export")
REN = os.path.join(PCB_DIR, "renders")
KCLI = r"C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"


def run(*args):
    r = subprocess.run([KCLI, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = (r.stdout + r.stderr).strip().splitlines()[-1:] if (r.stdout or r.stderr) else []
    print(("OK  " if r.returncode == 0 else "ERR ") + " ".join(args[:3]), tail)
    if r.returncode != 0:
        sys.exit(r.returncode)


def main():
    os.makedirs(EXP, exist_ok=True)
    os.makedirs(REN, exist_ok=True)
    gdir = os.path.join(EXP, "gerber")
    os.makedirs(gdir, exist_ok=True)
    for f in glob.glob(os.path.join(gdir, "vector_mainboard-*")):   # xoa bo cu (chi file do script nay sinh)
        os.remove(f)
    run("pcb", "export", "step", "--user-origin", "100x100mm", "--subst-models", "-f",
        "-o", os.path.join(EXP, "mainboard.step"), BOARD)
    svg_common = ["--mode-single", "--page-size-mode", "2", "--exclude-drawing-sheet", "--drill-shape-opt", "2"]
    run("pcb", "export", "svg", *svg_common, "--layers", "F.Cu,F.Mask,F.Silkscreen,Edge.Cuts",
        "-o", os.path.join(EXP, "pcb_top.svg"), BOARD)
    run("pcb", "export", "svg", *svg_common, "--mirror", "--layers", "B.Cu,B.Mask,B.Silkscreen,Edge.Cuts",
        "-o", os.path.join(EXP, "pcb_bottom.svg"), BOARD)
    run("pcb", "export", "pdf", "--mode-multipage", "--layers",
        "F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,F.Fab,B.Fab,Edge.Cuts",
        "--cl", "Edge.Cuts", "-o", os.path.join(EXP, "pcb_layers.pdf"), BOARD)
    run("pcb", "export", "gerbers", "--layers",
        "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts",
        "-o", gdir + os.sep, BOARD)   # chi cac lop JLCPCB can
    run("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "-o", gdir + os.sep, BOARD)
    rq = ["--quality", "high", "--width", "2400", "--height", "1400", "--background", "opaque"]
    run("pcb", "render", *rq, "--side", "top", "-o", os.path.join(REN, "pcb_3d_top.png"), BOARD)
    run("pcb", "render", *rq, "--side", "bottom", "-o", os.path.join(REN, "pcb_3d_bottom.png"), BOARD)
    run("pcb", "render", *rq, "--side", "top", "--rotate", "-45,0,30", "--perspective",
        "-o", os.path.join(REN, "pcb_3d_iso.png"), BOARD)


if __name__ == "__main__":
    main()
