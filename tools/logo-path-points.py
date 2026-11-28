#!/usr/bin/env python3
"""Puntos equidistantes del trazo del logo de Omnia (SVG «M44 87a36 36 0 0 1 57-42l14-8-1 26-25-9 10-4a29 29 0 1 0-12 49»).

La bienvenida de Big Mode (OmniaIntro.qml) los usa para llevar el cometa justo por la punta del trazo que se dibuja: QML no
tiene getPointAtLength. Imprime la longitud total y la lista JS de puntos (unidades del viewBox) para pegarla en el QML.
"""
import math

SEGMENTS = [("arc", (44, 87), (101, 45), 36, False, True), ("line", (101, 45), (115, 37)), ("line", (115, 37), (114, 63)),
            ("line", (114, 63), (89, 54)), ("line", (89, 54), (99, 50)), ("arc", (99, 50), (87, 99), 29, True, False)]


def arc_points(p0, p1, r, large, sweep, n=400):
    """Arco SVG (radios iguales, sin rotación) en n+1 puntos: conversión de extremos a centro (SVG 1.1, F.6.5)."""
    (x1, y1), (x2, y2) = p0, p1
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    r = max(r, math.hypot(dx, dy))
    sq = max(0.0, (r * r * r * r - r * r * dy * dy - r * r * dx * dx) / (r * r * dy * dy + r * r * dx * dx))
    coef = (-1 if large == sweep else 1) * math.sqrt(sq)
    cxp, cyp = coef * dy, -coef * dx
    cx, cy = cxp + (x1 + x2) / 2, cyp + (y1 + y2) / 2
    a1 = math.atan2((y1 - cy) / r, (x1 - cx) / r)
    a2 = math.atan2((y2 - cy) / r, (x2 - cx) / r)
    da = a2 - a1
    if sweep and da < 0:
        da += 2 * math.pi
    if not sweep and da > 0:
        da -= 2 * math.pi
    return [(cx + r * math.cos(a1 + da * i / n), cy + r * math.sin(a1 + da * i / n)) for i in range(n + 1)]


def polyline():
    pts = []
    for seg in SEGMENTS:
        part = arc_points(*seg[1:]) if seg[0] == "arc" else [seg[1], seg[2]]
        pts += part if not pts else part[1:]
    return pts


def resample(pts, count):
    lengths = [0.0]
    for a, b in zip(pts, pts[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    total, out, j = lengths[-1], [], 0
    for i in range(count):
        target = total * i / (count - 1)
        while j < len(lengths) - 2 and lengths[j + 1] < target:
            j += 1
        seg = lengths[j + 1] - lengths[j] or 1
        k = (target - lengths[j]) / seg
        out.append((pts[j][0] + (pts[j + 1][0] - pts[j][0]) * k, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * k))
    return total, out


if __name__ == "__main__":
    total, pts = resample(polyline(), 121)
    print("longitud", round(total, 2), "grosores", round(total / 8, 2))
    print("[" + ",".join(f"{x:.2f},{y:.2f}" for x, y in pts) + "]")
