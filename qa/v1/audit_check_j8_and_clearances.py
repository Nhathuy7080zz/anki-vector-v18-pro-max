"""Quick targeted check for exact closest points of tight clearances (carrier vs body, ads1115 vs body, J8 vs upper_tray)."""
import os, sys, pathlib
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "src"))
import cadquery as cq
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
import dummies
from common import D, aabb

step_dir = ROOT / "cad" / "export" / "step"
body = cq.importers.importStep(str(step_dir / "body_shell.step")).val()
dm = dummies.build()

for name in ("carrier_pcb", "ads1115", "esp32_board"):
    ext = BRepExtrema_DistShapeShape(dm[name]["shape"].wrapped, body.wrapped)
    ext.Perform()
    p1 = ext.PointOnShape1(1)
    p2 = ext.PointOnShape2(1)
    print(f"{name:12s} <-> body_shell: dist={ext.Value():.3f} mm | p1=({p1.X():.2f},{p1.Y():.2f},{p1.Z():.2f}) | p2=({p2.X():.2f},{p2.Y():.2f},{p2.Z():.2f})")

# Check upper_tray solid separately from body_shell.step (body_shell.step has 3 solids: outer shell, upper_tray, back_strip)
for idx, s in enumerate(body.Solids()):
    bb = aabb(s)
    print(f"body_shell solid #{idx}: vol={s.Volume():.1f} mm3, bbox={[round(x,2) for x in bb]}")
