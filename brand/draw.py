#!/usr/bin/env python3
"""Draws Marrow's logo and icon as SVG. Needs only Python; the same input always gives the same art."""
import math, random, sys
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
CELLS = ["#F46E73", "#F46E73", "#E2525C", "#FF8F8C", "#FFB3A6", "#EDC478"]
CAVITY, BONE, INK_DARK, INK_LIGHT, LIP, SIDE = "#5E1622", "#F6EEDF", "#181B22", "#F6EEDF", "#DFCDB0", "#C4AC86"


class Ring:
    """A closed, slightly uneven outline round (cx, cy). Each wave is (bumps, height, angle in degrees)."""
    def __init__(s, r, waves, cx=0, cy=0, ridge=None):
        s.r, s.waves, s.cx, s.cy, s.ridge = r, waves, cx, cy, ridge
        s.rim = [s.at(math.tau * i / 360) for i in range(360)]

    def radius(s, t):
        r = s.r * (1 + sum(h * math.cos(n * (t - math.radians(a))) for n, h, a in s.waves))
        if s.ridge:
            height, angle, width = s.ridge
            off = math.degrees((t - math.radians(angle) + math.pi) % math.tau - math.pi)
            r += height * math.exp(-(off / width) ** 2)
        return r

    def at(s, t, grow=0):
        r = s.radius(t) + grow
        return s.cx + r * math.cos(t), s.cy + r * math.sin(t)

    def path(s, grow=0, n=48):
        """A smooth curve through n points (Catmull-Rom, written as Beziers)."""
        q = [s.at(math.tau * i / n, grow) for i in range(n)]
        d = f"M{q[0][0]:.1f} {q[0][1]:.1f}"
        for i in range(n):
            a, b, c, e = q[i - 1], q[i], q[(i + 1) % n], q[(i + 2) % n]
            d += "C" + " ".join(f"{v:.1f}" for v in (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6,
                                                     c[0] - (e[0] - b[0]) / 6, c[1] - (e[1] - b[1]) / 6, *c))
        return d + "Z"

    def depth(s, x, y):
        """How far inside the outline a point is; -1 outside."""
        if math.hypot(x - s.cx, y - s.cy) > s.radius(math.atan2(y - s.cy, x - s.cx)): return -1
        return min(math.hypot(x - a, y - b) for a, b in s.rim)


# The middle of a thigh bone: a rounded triangle with a ridge down the back (here, lower left).
SHELL = Ring(296, [(2, .03, -20), (3, .042, 8), (5, .008, 40)], ridge=(19, 126, 14))
THICK = 44  # how much of the slice's side shows below its face


def marrow(r):
    """The hollow. Walls are thinnest at the front, so it sits away from the ridge."""
    return Ring(r, [(2, .05, -20), (3, .035, 20), (5, .014, 60)], 12, -16)


def pack(depth, box, sizes, gap, wall, seed):
    """Fills a shape with cells, largest first, none touching."""
    rnd, cells = random.Random(seed), []
    for r, tries in sizes:
        for _ in range(tries):
            x, y = rnd.uniform(-box[0], box[0]), rnd.uniform(-box[1], box[1])
            if any(math.hypot(x - a, y - b) < r + q + gap for a, b, q, _ in cells): continue
            if depth(x, y) < wall + r: continue
            cells.append((x, y, r, rnd.choice(CELLS)))
    return cells


def dots(cells):
    return "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:g}" fill="{c}"/>' for x, y, r, c in cells)


def mark(hollow, sizes, gap, seed, edge=None):
    # Random packing leaves holes, so keep the fullest of several tries.
    tries = [pack(hollow.depth, (300, 300), sizes, gap, gap, seed + i) for i in range(12)]
    cells = max(tries, key=lambda t: sum(r * r for _, _, r, _ in t))
    def slab(grow, color):
        return "".join(f'<path d="{SHELL.path(grow)}" transform="translate(0 {y})" fill="{color}"/>'
                       for y in range(THICK, -1, -11))
    return (f'<g transform="translate(0 {-THICK // 2})">{slab(9, edge) if edge else ""}{slab(0, SIDE)}'
            f'<path d="{SHELL.path()}" fill="{BONE}"/><path d="{hollow.path(9)}" fill="{LIP}"/>'
            f'<path d="{hollow.path()}" fill="{CAVITY}"/>{dots(cells)}</g>')


FINE = [(23, 1500), (17, 2500), (12, 4000), (8, 6000), (5, 6000)]
COARSE = [(38, 1500), (29, 1500), (21, 2000)]


def svg(view, body, defs=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}">{defs}{body}</svg>\n'


def icon(mark, scale=1.0):
    defs = ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2B303B"/>'
            '<stop offset="1" stop-color="#0F1116"/></linearGradient></defs>')
    return svg("0 0 1024 1024", '<rect x="100" y="100" width="824" height="824" rx="185" fill="url(#g)"/>'
               f'<g transform="translate(512 512) scale({scale})">{mark}</g>', defs)


def wordmark(color, x):
    """"marrow" drawn as single round-ended strokes, so no font is needed. Letters are 100 high."""
    r, d, body = 50, 100, []
    for ch in "marrow":
        if ch == "m":
            body.append(f"M{x} 100V0M{x} 38a38 38 0 0 1 76 0V100M{x+76} 38a38 38 0 0 1 76 0V100"); w = 152
        elif ch == "a":
            body.append(f"M{x+d} 50a{r} {r} 0 1 0 -{d} 0a{r} {r} 0 1 0 {d} 0M{x+d} 0V100"); w = d
        elif ch == "r":
            body.append(f"M{x} 100V0M{x} 46a46 46 0 0 1 46 -46"); w = 46
        elif ch == "o":
            body.append(f"M{x+d} 50a{r} {r} 0 1 0 -{d} 0a{r} {r} 0 1 0 {d} 0"); w = d
        else:
            body.append(f"M{x} 0L{x+36} 100L{x+72} 0L{x+108} 100L{x+144} 0"); w = 144
        x += w + (34 if ch == "r" else 46)
    path = "".join(body)
    return f'<path d="{path}" fill="none" stroke="{color}" stroke-width="24" stroke-linecap="round" stroke-linejoin="round"/>', x - 46


def logo(mark, color):
    word, end = wordmark(color, 0)
    return svg(f"0 0 {end * 1.7 + 820:.0f} 680", f'<g transform="translate(340 340)">{mark}</g>'
               f'<g transform="translate(780 255) scale(1.7)">{word}</g>')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fine, coarse = mark(marrow(166), FINE, 4, 7), mark(marrow(194), COARSE, 7, 90)
    # Ivory vanishes on white, so the logo for light backgrounds has a dark edge.
    edged = mark(marrow(166), FINE, 4, 7, INK_DARK)
    art = {"icon": icon(fine), "icon-small": icon(coarse, 1.08), "mark": svg("-360 -360 720 720", fine),
           "logo-dark": logo(fine, INK_LIGHT), "logo-light": logo(edged, INK_DARK)}
    for name, text in art.items():
        (OUT / f"{name}.svg").write_text(text)
