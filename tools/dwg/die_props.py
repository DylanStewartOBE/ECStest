"""Section properties of every die block in a LibreDWG JSON dump.

Each die is a block holding closed LWPOLYLINEs (bulges = arcs). Area is exact
(shoelace + circular segments); centroid and inertia use arcs discretised finely.
Usage: python3 -I die_props.py <dwg.json> <out.json>
"""
import json
import math
import sys

ARC_STEPS_PER_RAD = 200  # discretisation for inertia


def loop_points(verts):
    """Discretise a closed bulged polyline into a point loop."""
    pts = []
    n = len(verts)
    for i in range(n):
        a, b = verts[i], verts[(i + 1) % n]
        x1, y1, x2, y2, bu = a["x"], a["y"], b["x"], b["y"], a.get("bulge", 0) or 0
        pts.append((x1, y1))
        if abs(bu) > 1e-12:
            theta = 4 * math.atan(bu)  # signed included angle
            c = math.hypot(x2 - x1, y2 - y1)
            if c < 1e-12:
                continue
            r = c / (2 * math.sin(abs(theta) / 2))
            # centre: perpendicular offset from chord midpoint
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            d = r * math.cos(abs(theta) / 2)
            ux, uy = (x2 - x1) / c, (y2 - y1) / c
            # left normal
            nx, ny = -uy, ux
            sgn = 1 if theta > 0 else -1
            # for CCW arc (theta>0) centre lies to the left of chord when |theta|<pi
            # d is negative for arcs over 180 degrees, which puts the centre on the other side
            cx, cy = mx + sgn * nx * d, my + sgn * ny * d
            a0 = math.atan2(y1 - cy, x1 - cx)
            steps = max(4, int(abs(theta) * ARC_STEPS_PER_RAD))
            for k in range(1, steps):
                t = a0 + theta * k / steps
                pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts


def poly_props(pts):
    """Signed area, first and second moments of a closed point loop."""
    A = Sx = Sy = Ixx = Iyy = Ixy = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        cr = x0 * y1 - x1 * y0
        A += cr
        Sx += (x0 + x1) * cr
        Sy += (y0 + y1) * cr
        Ixx += (y0 * y0 + y0 * y1 + y1 * y1) * cr  # integral y^2 dA
        Iyy += (x0 * x0 + x0 * x1 + x1 * x1) * cr  # integral x^2 dA
        Ixy += (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * cr
    return {"A": A / 2, "Qx": Sx / 6, "Qy": Sy / 6, "Ixx": Ixx / 12, "Iyy": Iyy / 12, "Ixy": Ixy / 24}


def exact_area(verts):
    n = len(verts)
    a = 0.0
    for i in range(n):
        p, q = verts[i], verts[(i + 1) % n]
        a += p["x"] * q["y"] - q["x"] * p["y"]
    a /= 2
    for i in range(n):
        p, q = verts[i], verts[(i + 1) % n]
        bu = p.get("bulge", 0) or 0
        if abs(bu) > 1e-12:
            c = math.hypot(q["x"] - p["x"], q["y"] - p["y"])
            th = 4 * math.atan(abs(bu))
            r = c / (2 * math.sin(th / 2))
            seg = r * r / 2 * (th - math.sin(th))
            a += math.copysign(seg, bu)
    return a


def inside(pt, loop):
    x, y = pt
    c = False
    n = len(loop)
    for i in range(n):
        x0, y0 = loop[i]
        x1, y1 = loop[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            c = not c
    return c


def die_section(entities):
    loops = []
    for e in entities:
        if e["type"] in ("LWPOLYLINE", "POLYLINE2D") and len(e.get("vertices", [])) >= 3:
            pts = loop_points(e["vertices"])
            p = poly_props(pts)
            loops.append({"pts": pts, "p": p, "exact": exact_area(e["vertices"])})
    if not loops:
        return None
    loops.sort(key=lambda l: -abs(l["p"]["A"]))
    total = {"A": 0, "Qx": 0, "Qy": 0, "Ixx": 0, "Iyy": 0, "Ixy": 0}
    exact = 0.0
    kinds = []
    for i, l in enumerate(loops):
        hole = any(inside(l["pts"][0], o["pts"]) for o in loops[:i])
        s = -1 if hole else 1
        kinds.append("void" if hole else "solid")
        sign = 1 if l["p"]["A"] > 0 else -1  # normalise orientation
        for k in total:
            total[k] += s * sign * l["p"][k]
        exact += s * abs(l["exact"])
    A = total["A"]
    cx, cy = total["Qx"] / A, total["Qy"] / A  # Qx = integral x dA, Qy = integral y dA
    xs = [x for l in loops for x, _ in l["pts"]]
    ys = [y for l in loops for _, y in l["pts"]]
    Ixc = total["Ixx"] - A * cy * cy
    Iyc = total["Iyy"] - A * cx * cx
    return {
        "area_in2": exact,
        "area_discretised_in2": A,
        "loops": kinds,
        "bbox_in": [max(xs) - min(xs), max(ys) - min(ys)],
        "centroid_in": [cx, cy],
        "Ix_centroid_in4": Ixc,
        "Iy_centroid_in4": Iyc,
        "_raw": total,
        "_bbox": [min(xs), min(ys), max(xs), max(ys)],
    }


def main(src, out):
    db = json.load(open(src))
    blocks = {b["name"]: b for b in db["tables"]["BLOCK_RECORD"]["entries"]}
    res = {}
    for name, b in sorted(blocks.items()):
        low = name.lower()
        if not (low.startswith(("fg", "mo", "rs", "ac1"))) or low.endswith("_dyn") or "-fp" in low:
            continue
        s = die_section(b.get("entities") or [])
        if s:
            res[name] = s
    json.dump(res, open(out, "w"), indent=1)
    for n, s in res.items():
        print(f"{n:10s} A={s['area_in2']:.4f} (disc {s['area_discretised_in2']:.4f}) loops={s['loops']} "
              f"bbox={s['bbox_in'][0]:.3f}x{s['bbox_in'][1]:.3f} Ix={s['Ix_centroid_in4']:.3f} Iy={s['Iy_centroid_in4']:.3f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
