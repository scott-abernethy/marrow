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


def fullest(hollow, sizes, gap, seed, tries=12):
    """Random packing leaves holes, so this keeps the fullest of several tries."""
    packs = [pack(hollow.depth, (300, 300), sizes, gap, gap, seed + i) for i in range(tries)]
    return max(packs, key=lambda t: sum(r * r for _, _, r, _ in t))


def mark(hollow, sizes, gap, seed, edge=None):
    cells = fullest(hollow, sizes, gap, seed)
    def slab(grow, color):
        return "".join(f'<path d="{SHELL.path(grow)}" transform="translate(0 {y})" fill="{color}"/>'
                       for y in range(THICK, -1, -11))
    return (f'<g transform="translate(0 {-THICK // 2})">{slab(9, edge) if edge else ""}{slab(0, SIDE)}'
            f'<path d="{SHELL.path()}" fill="{BONE}"/><path d="{hollow.path(9)}" fill="{LIP}"/>'
            f'<path d="{hollow.path()}" fill="{CAVITY}"/>{dots(cells)}</g>')


FINE = [(23, 1500), (17, 2500), (12, 4000), (8, 6000), (5, 6000)]
MEDIUM = [(33, 1500), (25, 2500), (17, 4000), (11, 5000)]
COARSE = [(38, 1500), (29, 1500), (21, 2000)]
BEADS = [(52, 600), (40, 1500), (29, 2500), (19, 4000), (12, 4000)]


def svg(view, body, defs=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}">{defs}{body}</svg>\n'


def tile():
    """The shape macOS cuts icons to, 824 wide in 1024: its corners ease into the sides, where arcs meet them abruptly."""
    r, d = 213, ""
    def at(x, y, k):
        x, y = x - 412, y - 412
        for _ in range(k): x, y = -y, x
        return f"{x + 512:.1f} {y + 512:.1f}"
    for k in range(4):
        def p(*xy): return " ".join(at(824 - x * r, y * r, k) for x, y in xy)
        d += (("L" if k else "M") + p((1.5287, 0)) + "C" + p((1.0885, 0), (.8684, 0), (.6315, .0749))
              + "C" + p((.3728, .1691), (.1691, .3728), (.0749, .6315)) + "C" + p((0, .8684), (0, 1.0885), (0, 1.5287)))
    return d + "Z"


def mix(a, b, t):
    """The color a fraction t of the way from a to b."""
    a, b = (([int(c[i:i + 2], 16) for i in (1, 3, 5)]) for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


def fade(id, stops, kind="linear", at='x1="0" y1="0" x2="0" y2="1"'):
    body = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
    return f'<{kind}Gradient id="{id}" {at}>{body}</{kind}Gradient>'


def icon(hollow, cells, scale=1.0, back=("#66738F", "#2C3448"), beads=False):
    """The slice on a tile, lit from above. macOS adds the tile's own shadow and bright edge, so neither is drawn."""
    ball = 'cx="0.38" cy="0.3" r="0.75"'
    defs = [fade("back", [(0, back[0], 1), (1, back[1], 1)]),
            fade("face", [(0, "#FFFCF5", 1), (.55, BONE, 1), (1, "#E6D6BA", 1)], at='x1="0.35" y1="0" x2="0.65" y2="1"'),
            fade("side", [(0, "#A98C62", 1), (.35, "#D3BC96", 1), (1, "#94774F", 1)], at='x1="0" y1="0" x2="1" y2="0"'),
            fade("lip", [(0, "#BFA57C", 1), (1, "#FFF9EC", 1)]),
            fade("cavity", [(0, "#3A0912", 1), (1, "#7E1D2C", 1)])]
    for i, c in enumerate(dict.fromkeys(CELLS)):
        lit, dark = (.55, .42) if beads else (.22, .14)
        defs.append(fade(f"c{i}", [(0, mix(c, "#FFFFFF", lit), 1), (.45, c, 1), (1, mix(c, "#5E0A1C", dark), 1)], "radial", ball))
    fill = {c: f"url(#c{i})" for i, c in enumerate(dict.fromkeys(CELLS))}
    # A soft shadow, as a stack of faint outlines: not every SVG renderer can blur.
    shadow = "".join(f'<path d="{SHELL.path(g)}" transform="translate(0 {THICK + 20})" fill="#0A0408" fill-opacity="0.02"/>'
                     for g in range(-24, 45, 3))
    slab = "".join(f'<path d="{SHELL.path()}" transform="translate(0 {y})" fill="url(#side)"/>' for y in range(THICK, -1, -4))
    body = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:g}" fill="{fill[c]}"/>' for x, y, r, c in cells)
    if beads:
        body += "".join(f'<ellipse cx="{x - r * .3:.1f}" cy="{y - r * .42:.1f}" rx="{r * .3:.1f}" ry="{r * .19:.1f}" '
                        f'transform="rotate(-32 {x - r * .3:.1f} {y - r * .42:.1f})" fill="#FFFFFF" fill-opacity="0.75"/>'
                        for x, y, r, _ in cells if r > 20)
    return svg("0 0 1024 1024", f'<path d="{tile()}" fill="url(#back)"/><g transform="translate(503 514) scale({scale})">'
               f'<g transform="translate(0 {-THICK // 2})">{shadow}{slab}<path d="{SHELL.path()}" fill="url(#face)"/>'
               f'<path d="{hollow.path(10)}" fill="url(#lip)"/><path d="{hollow.path()}" fill="url(#cavity)"/>{body}</g></g>',
               f'<defs>{"".join(defs)}</defs>')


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
    fine, mid, wide = mark(marrow(166), FINE, 4, 7), marrow(176), marrow(200)
    # The icons use fewer, larger cells than the logo, and the small ones fewer still.
    cells, coarse = fullest(mid, MEDIUM, 5, 21, 40), fullest(wide, COARSE, 7, 90)
    beads, red = fullest(wide, BEADS, 4, 30, 80), ("#E8505B", "#7A1226")
    # Ivory vanishes on white, so the logo for light backgrounds has a dark edge.
    edged = mark(marrow(166), FINE, 4, 7, INK_DARK)
    art = {"icon": icon(mid, cells, .94), "icon-small": icon(wide, coarse),
           "icon-stylized": icon(wide, beads, .94, red, True), "icon-stylized-small": icon(wide, coarse, 1, red, True),
           "mark": svg("-360 -360 720 720", fine),
           "logo-dark": logo(fine, INK_LIGHT), "logo-light": logo(edged, INK_DARK)}
    for name, text in art.items():
        (OUT / f"{name}.svg").write_text(text)
