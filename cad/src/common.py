"""Dung chung: doc cad/dimensions.json, hinh hoc co ban, bien doi, mau.

Quy uoc: X tien, Y trai, Z len, goc = tam robot tren mat ban. Don vi mm.
Moi kich thuoc linh kien doc tu dimensions.json (khong hard-code o day).
"""
from __future__ import annotations

import json
import math
import pathlib

import cadquery as cq

ROOT = pathlib.Path(__file__).resolve().parents[2]
CAD = ROOT / "cad"
EXPORT = CAD / "export" / "step"
REPORTS = CAD / "export" / "reports"
RENDERS = CAD / "renders"

D = json.loads((CAD / "dimensions.json").read_text(encoding="utf-8"))
C = D["components"]
FIT = D["tolerances"]["fit"]
FIT_IMG = D["tolerances"]["fit_image_measured"]
MOVE = D["tolerances"]["moving_clearance"]
M2 = D["fasteners"]["m2"]
WALL = D["print"]["wall"]


def fit_of(comp_key: str) -> float:
    """Dung sai lap: mon do tu anh duoc noi rong hon."""
    conf = C[comp_key].get("confidence", "")
    return FIT_IMG if conf.startswith("image") else FIT


# ---------------------------------------------------------------- primitives
def box(x0, y0, z0, x1, y1, z1) -> cq.Solid:
    """Hop theo 2 goc (khong phu thuoc thu tu)."""
    xa, xb = sorted((x0, x1))
    ya, yb = sorted((y0, y1))
    za, zb = sorted((z0, z1))
    return cq.Solid.makeBox(xb - xa, yb - ya, zb - za, cq.Vector(xa, ya, za))


def cbox(cx, cy, cz, sx, sy, sz) -> cq.Solid:
    """Hop theo tam + kich thuoc."""
    return box(cx - sx / 2, cy - sy / 2, cz - sz / 2, cx + sx / 2, cy + sy / 2, cz + sz / 2)


def cyl(r, h, base=(0, 0, 0), axis=(0, 0, 1)) -> cq.Solid:
    return cq.Solid.makeCylinder(r, h, cq.Vector(*base), cq.Vector(*axis))


def cyl_between(p0, p1, r) -> cq.Solid:
    v = cq.Vector(*p1) - cq.Vector(*p0)
    return cq.Solid.makeCylinder(r, v.Length, cq.Vector(*p0), v.normalized())


def rrect_prism(cx, cy, sx, sy, r, z0, z1) -> cq.Solid:
    """Lang tru chu nhat bo goc (canh dung bo R)."""
    r = min(r, sx / 2 - 1e-3, sy / 2 - 1e-3)
    wp = cq.Workplane("XY", origin=(cx, cy, z0)).rect(sx, sy)
    s = wp.extrude(z1 - z0)
    if r > 0.05:
        s = s.edges("|Z").fillet(r)
    return s.val()


def poly_prism_xz(pts, y0, y1) -> cq.Solid:
    """Da giac trong mat XZ, dun theo Y tu y0 den y1."""
    wp = cq.Workplane("XZ", origin=(0, y1, 0)).polyline([(x, z) for x, z in pts]).close()
    return wp.extrude(y1 - y0).val()  # mat XZ co phap tuyen -Y


def poly_prism_yz(pts, x0, x1) -> cq.Solid:
    """Da giac trong mat YZ, dun theo X tu x0 den x1."""
    wp = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline([(y, z) for y, z in pts]).close()
    return wp.extrude(x1 - x0).val()


def union_all(shapes) -> cq.Shape:
    shapes = [s for s in shapes if s is not None]
    out = shapes[0]
    if len(shapes) > 1:
        out = out.fuse(*shapes[1:]).clean()
    return out


def cut_all(base, tools) -> cq.Shape:
    tools = [t for t in tools if t is not None]
    if not tools:
        return base
    return base.cut(*tools).clean()


def compound(shapes) -> cq.Compound:
    return cq.Compound.makeCompound([s for s in shapes if s is not None])


def largest_solid(shape: cq.Shape) -> cq.Shape:
    sols = shape.Solids()
    if len(sols) <= 1:
        return shape
    return max(sols, key=lambda s: s.Volume())


# ---------------------------------------------------------------- transforms
def frame_loc(origin, xdir, zdir) -> cq.Location:
    """Location bien he truc cuc bo (x->xdir, z->zdir, y = z cross x) sang the gioi."""
    return cq.Location(cq.Plane(cq.Vector(*origin), cq.Vector(*xdir), cq.Vector(*zdir)))


def place(shape: cq.Shape, origin, xdir, zdir) -> cq.Shape:
    return shape.moved(frame_loc(origin, xdir, zdir))


AXIS = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


def rot_y(shape: cq.Shape, center_xz, deg) -> cq.Shape:
    """Quay quanh truc song song Y di qua (x, z). deg > 0 = dau truoc (+X) ngang len (+Z)."""
    x, z = center_xz
    # quay quanh +Y voi goc duong dua +Z ve +X, nen dung -deg de +X di len
    return shape.rotate(cq.Vector(x, 0, z), cq.Vector(x, 1, z), -deg)


def axes_box(center, dims, axes: str) -> cq.Solid:
    """Hop module (L, W, T) dat theo hoan vi truc, vd 'xzy' = L->X, W->Z, T->Y."""
    size = {"x": 0.0, "y": 0.0, "z": 0.0}
    for d_, a in zip(dims, axes):
        size[a] = d_
    return cbox(center[0], center[1], center[2], size["x"], size["y"], size["z"])


def aabb(shape: cq.Shape):
    bb = shape.BoundingBox()
    return (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)


# ---------------------------------------------------------------- derived geometry
def head_geom():
    """Toa do dau o the trung tinh (goc gat 0) + truc quay, doc truc tiep tu JSON."""
    h = D["head"]
    x_face = h["x_face"]
    z_bot = h["z_bottom"]
    z_top = z_bot + h["H"]
    return {
        "x_face": x_face, "x_back": h["pivot"][0] - h["back_r"], "z_bot": z_bot, "z_top": z_top,
        "half_w": h["W"] / 2, "pivot": tuple(h["pivot"]), "z_center": h["lcd_center_z"],
        "inner_front": x_face - h["front_t"],
    }


def lift_geom():
    l = D["lift"]
    px, pz = l["pivot_x"], l["pivot_z"]
    tx, tz = l["tip"]
    kx, kz = l["knee"]
    return {"pivot": (px, pz), "tip": (tx, tz), "R": math.hypot(tx - px, tz - pz),
            "horn_dir": math.atan2(kz - pz, kx - px)}  # sung nam doc doan thang dau cua tay


def _solve_track(dt):
    """Giai vong xich 2 nhong khac co: tim khoang truc a va pha phi cua nhong sau sao cho
    nhanh duoi = n_bottom*p, nhanh tren = n_top*p (chot dung tren duong tron chia cua ca 2 nhong)."""
    p = dt["pitch"]
    N1, N2 = dt["front_teeth"], dt["rear_teeth"]
    R1, R2 = p / (2 * math.sin(math.pi / N1)), p / (2 * math.sin(math.pi / N2))
    a1, a2 = 2 * math.pi / N1, 2 * math.pi / N2
    z1, z2 = dt["ground_pin_z"] + R1, dt["ground_pin_z"] + R2
    k1, k2 = dt["k_front"], dt["k_rear"]

    def pins(a, phi):
        P1b = (a / 2, z1 - R1)
        t2b = -math.pi / 2 + phi
        P2b = (-a / 2 + R2 * math.cos(t2b), z2 + R2 * math.sin(t2b))
        t1t = -math.pi / 2 + k1 * a1
        P1t = (a / 2 + R1 * math.cos(t1t), z1 + R1 * math.sin(t1t))
        t2t = t2b - k2 * a2
        P2t = (-a / 2 + R2 * math.cos(t2t), z2 + R2 * math.sin(t2t))
        return P1b, P2b, P1t, P2t

    def bis(f, lo, hi):
        flo = f(lo)
        for _ in range(80):
            mid = (lo + hi) / 2
            fm = f(mid)
            if (fm > 0) == (flo > 0):
                lo, flo = mid, fm
            else:
                hi = mid
        return (lo + hi) / 2

    def a_of(phi):
        return bis(lambda a: math.dist(*pins(a, phi)[:2]) - dt["n_bottom"] * p, 20.0, 140.0)

    def top_err(phi):
        P = pins(a_of(phi), phi)
        return math.dist(P[2], P[3]) - dt["n_top"] * p

    phi = bis(top_err, math.radians(-10), math.radians(10))
    a = a_of(phi)
    return {"p": p, "R1": R1, "R2": R2, "z1": z1, "z2": z2, "a": a, "phi": phi, "a1": a1, "a2": a2}


_TRACK = None


def drivetrain_geom():
    """Hinh hoc xich: nhong truoc (front) to R1 tai x=+a/2, nhong sau R2 tai x=-a/2."""
    global _TRACK
    dt = D["drivetrain"]
    if _TRACK is None:
        _TRACK = _solve_track(dt)
    t = _TRACK
    return {"c": t["p"], "a": t["a"], "x_front": t["a"] / 2, "x_rear": -t["a"] / 2,
            "R_front": t["R1"], "R_rear": t["R2"], "z_front": t["z1"], "z_rear": t["z2"], "phi": t["phi"],
            "alpha_front": t["a1"], "alpha_rear": t["a2"], "yc": dt["track_center_y"], "w": dt["track_width"],
            "outer": dt["ground_pin_z"]}


def axle(which: str):
    """(x, z, R) cua nhong 'front' / 'rear'."""
    g = drivetrain_geom()
    return (g["x_front"], g["z_front"], g["R_front"]) if which == "front" else (g["x_rear"], g["z_rear"], g["R_rear"])


COLORS = {
    "chassis": (0.10, 0.10, 0.11),
    "tray_dark": (0.12, 0.12, 0.13),
    "body": (0.27, 0.28, 0.30),
    "tray": (0.30, 0.55, 0.85),
    "head": (0.27, 0.28, 0.30),
    "face": (0.025, 0.025, 0.03),
    "lift": (0.17, 0.18, 0.19),
    "track": (0.07, 0.07, 0.08),
    "sprocket": (0.55, 0.57, 0.60),
    "pcb": (0.10, 0.45, 0.20),
    "pcb_blue": (0.15, 0.30, 0.70),
    "pcb_purple": (0.45, 0.15, 0.60),
    "metal": (0.75, 0.75, 0.78),
    "battery": (0.85, 0.55, 0.15),
    "motor": (0.80, 0.80, 0.82),
    "servo": (0.15, 0.35, 0.85),
    "lcd": (0.02, 0.02, 0.03),
    "aa": (0.10, 0.70, 0.95),
    "black": (0.05, 0.05, 0.05),
    "speaker": (0.25, 0.25, 0.28),
    "red": (0.80, 0.15, 0.15),
    "strip": (0.62, 0.64, 0.67),
}


# ---------------------------------------------------------------- 2D profile bo goc
def rounded_profile(plane: str, pts, radii, origin=(0, 0, 0)) -> cq.Workplane:
    """Da giac kin trong mat phang `plane`, moi dinh co ban kinh bo goc rieng (0 = sac)."""
    n = len(pts)
    P = [cq.Vector(p[0], p[1], 0) for p in pts]
    E, X, M = [], [], []
    for i in range(n):
        r = radii[i]
        p = P[i]
        if r <= 0:
            E.append(p)
            X.append(p)
            M.append(None)
            continue
        u1 = (P[i - 1] - p).normalized()
        u2 = (P[(i + 1) % n] - p).normalized()
        ang = math.acos(max(-1.0, min(1.0, u1.dot(u2))))
        t = r / math.tan(ang / 2)
        bis = (u1 + u2).normalized()
        cen = p + bis * (r / math.sin(ang / 2))
        E.append(p + u1 * t)
        X.append(p + u2 * t)
        M.append(cen - bis * r)
    wp = cq.Workplane(plane, origin=origin).moveTo(X[0].x, X[0].y)
    cur = X[0]
    for i in list(range(1, n)) + [0]:
        if i == 0 and M[0] is None:
            break
        if (E[i] - cur).Length > 1e-6:
            wp = wp.lineTo(E[i].x, E[i].y)
        if M[i] is not None:
            wp = wp.threePointArc((M[i].x, M[i].y), (X[i].x, X[i].y))
        cur = X[i]
    return wp.close()


def profile_prism(plane: str, pts, radii, span, offset=0.0) -> cq.Shape:
    """Dun profile 2D (co the offset) doi xung qua mat phang, be day 2*span.
    plane 'XZ': (x,z) dun theo Y; 'YZ': (y,z) dun theo X; 'XY': (x,y) dun theo Z tu span[0]..span[1]."""
    if plane == "XZ":
        wp = rounded_profile("XZ", pts, radii, origin=(0, span, 0))
        if offset:
            wp = wp.offset2D(offset, "arc")
        return wp.extrude(2 * span).val()
    if plane == "YZ":
        wp = rounded_profile("YZ", pts, radii, origin=(-span, 0, 0))
        if offset:
            wp = wp.offset2D(offset, "arc")
        return wp.extrude(2 * span).val()
    z0, z1 = span
    wp = rounded_profile("XY", pts, radii, origin=(0, 0, z0))
    if offset:
        wp = wp.offset2D(offset, "arc")
    return wp.extrude(z1 - z0).val()
