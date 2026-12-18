"""S-expression doc/ghi toi gian cho file KiCad (.kicad_sym / .kicad_mod / .kicad_sch / .kicad_pcb).

Chi dung cho script dung hinh ECAD (GD4). Khong phai firmware.
"""
from __future__ import annotations

import re
import uuid as _uuid

_TOK = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))', re.S)


class Sym(str):
    """Atom khong dat trong ngoac kep."""


def parse(text: str):
    stack, cur = [], []
    pos, n = 0, len(text)
    while pos < n:
        m = _TOK.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError(f"parse error at {pos}: {text[pos:pos+40]!r}")
        pos = m.end()
        if m.group(1):
            stack.append(cur); cur = []
        elif m.group(2):
            done = cur; cur = stack.pop(); cur.append(done)
        elif m.group(3) is not None:
            cur.append(m.group(3).replace('\\"', '"').replace("\\\\", "\\"))
        else:
            cur.append(Sym(m.group(4)))
    return cur[0] if len(cur) == 1 else cur


def _atom(a) -> str:
    if isinstance(a, Sym):
        return str(a)
    if isinstance(a, bool):
        return "yes" if a else "no"
    if isinstance(a, (int, float)):
        return fmt(a)
    s = str(a).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{s}"'


def fmt(v: float) -> str:
    if isinstance(v, int):
        return str(v)
    s = f"{v:.10f}".rstrip("0").rstrip(".")   # 10 so le: giu nguyen so thu vien (vd roundrect_rratio 0.1388888889)
    return "0" if s in ("-0", "") else s


def dump(e, ind: int = 0) -> str:
    if not isinstance(e, list):
        return _atom(e)
    simple = all(not isinstance(x, list) for x in e)
    if simple:
        return "(" + " ".join(_atom(x) for x in e) + ")"
    pad = "\t" * (ind + 1)
    head = []
    i = 0
    while i < len(e) and not isinstance(e[i], list):
        head.append(_atom(e[i])); i += 1
    out = "(" + " ".join(head)
    for x in e[i:]:
        out += "\n" + pad + dump(x, ind + 1)
    return out + "\n" + "\t" * ind + ")"


def find(e, key):
    for x in e:
        if isinstance(x, list) and x and x[0] == key:
            return x
    return None


def find_all(e, key):
    return [x for x in e if isinstance(x, list) and x and x[0] == key]


def uid() -> str:
    return str(_uuid.uuid4())
