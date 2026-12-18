"""Read-only helper to print clean slices from qa/v2/full_route_plan.json for live MCP Konnect execution."""
import json
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parent / "full_route_plan.json"
data = json.loads(PLAN.read_text(encoding="utf-8"))
key = sys.argv[1]
start = int(sys.argv[2])
end = int(sys.argv[3])
items = data[key]
print(f"TOTAL {key}={len(items)}, SLICE [{start}:{min(end, len(items))}]")
for idx, it in enumerate(items[start:end], start):
    if isinstance(it, str):
        print(f"{idx}:{it}")
    elif key == "add_vias":
        print(f"{idx}|{it['net']}|{it['x']}|{it['y']}|{it['size']}|{it['drill']}")
    elif key == "route_traces":
        print(f"{idx}|{it['layer']}|{it['net']}|{it['width']}|{it['x1']}|{it['y1']}|{it['x2']}|{it['y2']}")
    else:
        print(f"{idx}|{json.dumps(it)}")
