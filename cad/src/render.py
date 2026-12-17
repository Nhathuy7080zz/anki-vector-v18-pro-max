"""Render offscreen bang VTK: iso, truoc, canh, tren, sau, mat cat, no roi, tu the nang tay.
Anh luu cad/renders/*.png. "Mat" tren LCD chi la trang tri khi render (khong co trong STEP).
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # tranh loi cap phat bo nho OpenBLAS (numpy)

import math

import cadquery as cq
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
import numpy as np

from assembly import DEFAULT_LIFT, DEFAULT_TILT, build_parts, group_loc, posed
from common import D, RENDERS, box, head_geom

W, H = 1600, 1200
BG_TOP, BG_BOT = (0.97, 0.97, 0.98), (0.80, 0.83, 0.87)


def polydata(shape: cq.Shape, tol=0.05, ang=0.2):
    verts, tris = shape.tessellate(tol, ang)
    if not tris:
        return None
    pts = np.array([(v.x, v.y, v.z) for v in verts], dtype=np.float64)
    t = np.array(tris, dtype=np.int64)
    cells = np.hstack([np.full((len(t), 1), 3, dtype=np.int64), t]).ravel()
    pd = vtk.vtkPolyData()
    vp = vtk.vtkPoints()
    vp.SetData(numpy_to_vtk(pts, deep=True))
    pd.SetPoints(vp)
    ca = vtk.vtkCellArray()
    ca.SetCells(len(t), numpy_to_vtkIdTypeArray(cells, deep=True))
    pd.SetPolys(ca)
    nf = vtk.vtkPolyDataNormals()
    nf.SetInputData(pd)
    nf.SetFeatureAngle(35)
    nf.SplittingOn()
    nf.ConsistencyOn()
    nf.Update()
    return nf.GetOutput()


def eyes_decor(tilt=0.0) -> list:
    """2 mat bo goc mau xanh ngoc ngay tren vung hien thi (trang tri render)."""
    hg = head_geom()
    x0 = hg["inner_front"] - D["head"]["lcd_front_gap"] + 0.02
    out = []
    for yy in (-6.8, 6.8):
        e = (cq.Workplane("YZ", origin=(x0, yy, hg["z_center"] + 0.5)).rect(9.0, 13.0).extrude(0.05)
             .edges("|X").fillet(3.4).val())
        out.append(e.moved(group_loc("head", tilt=tilt)))
    return out


def scene(items, view, fname, parallel=False, zoom=1.25, edges=True, up=(0, 0, 1)):
    ren = vtk.vtkRenderer()
    ren.GradientBackgroundOn()
    ren.SetBackground(*BG_BOT)
    ren.SetBackground2(*BG_TOP)
    for shape, rgb, spec in items:
        pd = polydata(shape)
        if pd is None:
            continue
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(pd)
        a = vtk.vtkActor()
        a.SetMapper(m)
        p = a.GetProperty()
        p.SetColor(*rgb)
        p.SetSpecular(spec)
        p.SetSpecularPower(30)
        p.SetDiffuse(0.85)
        p.SetAmbient(0.18)
        ren.AddActor(a)
        if edges:
            fe = vtk.vtkFeatureEdges()
            fe.SetInputData(pd)
            fe.BoundaryEdgesOn()
            fe.FeatureEdgesOn()
            fe.SetFeatureAngle(40)
            fe.ManifoldEdgesOff()
            fe.NonManifoldEdgesOff()
            fe.ColoringOff()
            em = vtk.vtkPolyDataMapper()
            em.SetInputConnection(fe.GetOutputPort())
            ea = vtk.vtkActor()
            ea.SetMapper(em)
            ea.GetProperty().SetColor(0.05, 0.05, 0.06)
            ea.GetProperty().SetLineWidth(1.2)
            ea.GetProperty().SetOpacity(0.55)
            ren.AddActor(ea)
    lk = vtk.vtkLightKit()
    lk.SetKeyLightIntensity(0.95)
    lk.AddLightsToRenderer(ren)
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(0, 0, 40)
    v = np.array(view, dtype=float)
    v /= np.linalg.norm(v)
    cam.SetPosition(*(np.array([0, 0, 40]) + v * 400))
    cam.SetViewUp(*up)
    if parallel:
        cam.ParallelProjectionOn()
    else:
        cam.SetViewAngle(22)
    ren.ResetCamera()
    cam.Zoom(zoom)
    ren.UseFXAAOn()
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(W, H)
    rw.AddRenderer(ren)
    rw.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.Update()
    wr = vtk.vtkPNGWriter()
    RENDERS.mkdir(parents=True, exist_ok=True)
    wr.SetFileName(str(RENDERS / fname))
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    rw.Finalize()
    del rw, ren, w2i, wr
    print("render", fname, flush=True)


def _items(P, S, skip=(), override=None):
    out = []
    for n, s in S.items():
        if any(n.startswith(k) for k in skip):
            continue
        rgb = P[n]["rgb"]
        if override and n in override:
            rgb = override[n]
        spec = 0.35 if P[n]["file"] != "dummy_electronics" else 0.15
        out.append((s, rgb, spec))
    return out


AA_DARK = {"dummy_lcd_aa": (0.02, 0.03, 0.05)}
EYE = (0.25, 0.95, 1.0)


def run(groups=("views", "sections", "exploded", "poses", "carrier")):
    P = build_parts()
    S = posed(P)
    if "views" in groups:
        _views(P, S)
    if "sections" in groups:
        _sections(P, S)
    if "exploded" in groups:
        _exploded(P, S)
    if "poses" in groups:
        _poses(P)
    if "carrier" in groups:
        _carrier(P, S)


def _views(P, S):
    base = _items(P, S, override=AA_DARK) + [(e, EYE, 0.6) for e in eyes_decor()]
    scene(base, (1.0, 0.85, 0.62), "iso_front_left.png")
    scene(base, (-1.0, -0.9, 0.7), "iso_rear_right.png")
    scene(base, (1, 0, 0), "front.png", parallel=True, zoom=1.15)
    scene(base, (0, 1, 0), "side_left.png", parallel=True, zoom=1.15)
    scene(base, (0, 0, 1), "top.png", parallel=True, zoom=1.15, up=(1, 0, 0))
    scene(base, (-1, 0, 0), "rear.png", parallel=True, zoom=1.15)


def _sections(P, S):
    # mat cat doc y=0 (giu nua y<=0, nhin tu +y) va mat cat ngang qua truc gat dau
    for nm, keep, view, up in (("section_y0.png", box(-200, -200, -10, 200, 0.0, 200), (0, 1, 0), (0, 0, 1)),
                               ("section_x_headpivot.png", box(-200, -200, -10, head_geom()["pivot"][0], 200, 200), (1, 0, 0), (0, 0, 1))):
        items = []
        kb = keep.BoundingBox()
        for n, s in S.items():
            b = s.BoundingBox()
            if b.ymin > kb.ymax or b.xmin > kb.xmax:
                continue
            if b.ymax <= kb.ymax and b.xmax <= kb.xmax:
                cut = s
            else:
                cut = s.intersect(keep)
                if cut is None or cut.Volume() < 1e-6:
                    continue
            rgb = AA_DARK.get(n, P[n]["rgb"])
            items.append((cut, rgb, 0.25))
        scene(items, view, nm, parallel=True, zoom=1.2, up=up)


def _exploded(P, S):
    off = {"chassis_base": (0, 0, -34), "drive_train": (0, 0, -34), "body_shell": (0, 0, 24), "head_housing": (16, 0, 66),
           "lift_arm": (18, 0, 96)}
    special = {"module_tray": (0, 0, -14), "upper_tray": (0, 0, 10), "back_strip": (0, 0, 44),
               "head_back_cover": (-8, 0, 66), "visor": (36, 0, 66), "hub_cap_L": (18, 10, 96), "hub_cap_R": (18, -10, 96)}
    dummy_off = {"fixed": (0, 0, 0), "head": (16, 0, 66), "lift": (18, 0, 96)}
    items = []
    for n, s in S.items():
        v = P[n]
        if n in special:
            o = special[n]
        elif v["file"] == "drive_train":
            o = (0, 22 if s.BoundingBox().ymin > 0 else -22, -34)
        elif v["file"] == "dummy_electronics":
            o = dummy_off[v["group"]]
            bb = s.BoundingBox()
            if v["group"] == "fixed":
                if bb.zmin > 38.5:
                    o = (0, 0, 10)
                elif bb.zmax < 21.0:
                    o = (0, 0, -34) if bb.zmax < 14.0 or n.startswith(("dummy_motor", "dummy_cliff")) else (0, 0, -14)
        else:
            o = off[v["file"]]
        items.append((s.moved(cq.Location(cq.Vector(*o))), AA_DARK.get(n, v["rgb"]), 0.3))
    items += [(e.moved(cq.Location(cq.Vector(16, 0, 66))), EYE, 0.6) for e in eyes_decor()]
    scene(items, (1.0, 0.95, 0.55), "exploded.png", zoom=1.1)


def _carrier(P, S):
    """GD4: carrier PCB trong thung de: an vo than / dau / tay nang / xich / module tang tren."""
    items = [(s, AA_DARK.get(n, P[n]["rgb"]), 0.3) for n, s in S.items()
             if P[n]["file"] == "chassis_base"
             or (P[n]["file"] == "dummy_electronics" and P[n]["group"] == "fixed" and s.BoundingBox().zmax < 38.0)]
    scene(items, (0.9, 0.75, 1.0), "carrier_fit.png", zoom=1.35)
    scene(items, (0, 0, 1), "carrier_fit_top.png", parallel=True, zoom=1.3, up=(1, 0, 0))


def _poses(P):
    """4 tu the cuc dai: dau ngang len / cui xuong (nhin ngang tu ben trai), tay nang len / ha (iso)."""
    hd, ld = D["head"]["tilt_deg"], D["lift"]["angle_deg"]
    for nm, t, a, view, par in (("pose_head_up.png", hd["max"], DEFAULT_LIFT, (0, 1, 0), True),
                                ("pose_head_down.png", hd["min"], DEFAULT_LIFT, (0, 1, 0), True),
                                ("pose_lift_up.png", DEFAULT_TILT, ld["max"], (1.0, 0.85, 0.5), False),
                                ("pose_lift_down.png", DEFAULT_TILT, ld["min"], (1.0, 0.85, 0.5), False)):
        Sp = posed(P, tilt=t, lift_deg=a)
        items = _items(P, Sp, override=AA_DARK) + [(e, EYE, 0.6) for e in eyes_decor(tilt=t)]
        scene(items, view, nm, parallel=par, zoom=1.15 if par else 1.25)


if __name__ == "__main__":
    import sys
    run(tuple(sys.argv[1:]) or ("views", "sections", "exploded", "poses", "carrier"))
