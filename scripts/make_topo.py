#!/usr/bin/env python3
"""Make the interactive homepage banner: a map of a landscape to minimize.

The landscape is the one from make_landscape.py, turned upside down. Each peak
is now a valley, and the highest peak is now the global minimum. Darker ground
is lower ground.

Output: themes/tufte/assets/img/topo.svg
Run:    python3 scripts/make_topo.py

The SVG holds the contour map. Its data-terrain attribute holds the numbers that
assets/js/topo.js needs to roll a ball on the same landscape. Thus, change the
landscape in Python only, then run this script again.

depth(x, y) = -height(x, y)
"""
import html
import json
import math
from pathlib import Path

from make_landscape import (HEIGHT, HIGHEST_AT, PEAKS, REACH, TREND_HEIGHT, TREND_WIDTH, WIDTH,
                            height)

OUTPUT = Path(__file__).resolve().parent.parent / "themes/tufte/assets/img/topo.svg"

CELL = 5            # Size of one grid cell for the contour lines.
SHADES = 15         # Number of fill shades. Each shade has two contour lines.
INDEX_EVERY = 5     # Each fifth shade edge is heavier.
TOLERANCE = .35     # Remove points that move a line less than this.


def grid():
    """Height at each grid point, with one extra point on each side."""
    nx, ny = WIDTH // CELL, HEIGHT // CELL
    return nx, ny, {(i, j): height(i * CELL, j * CELL)
                    for i in range(-1, nx + 2) for j in range(-1, ny + 2)}


def contour(level, values, nx, ny):
    """Closed loops around the ground on one side of a level (marching squares).

    Points outside the grid count as very low, so every loop closes. Those
    closing edges are outside the frame.
    """
    point, links = {}, {}
    for i in range(-2, nx + 2):
        for j in range(-2, ny + 2):
            corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            crossed = []
            for a, b in zip(corners, corners[1:] + corners[:1]):
                va, vb = values.get(a, -1e9), values.get(b, -1e9)
                if (va < level) != (vb < level):
                    edge = (min(a, b), max(a, b))
                    t = (level - va) / (vb - va)
                    point[edge] = (CELL * (a[0] + t * (b[0] - a[0])), CELL * (a[1] + t * (b[1] - a[1])))
                    crossed.append(edge)
            for first, second in zip(crossed[::2], crossed[1::2]):
                links.setdefault(first, []).append(second)
                links.setdefault(second, []).append(first)

    loops = []
    while links:
        current = next(iter(links))
        loop = [current]
        while links.get(current):
            following = links[current].pop()
            links[following].remove(current)
            if not links[current]:
                del links[current]
            current = following
            loop.append(current)
        links.pop(current, None)
        loops.append(path_data(simplify([point[e] for e in loop])))
    return "".join(loops)


def simplify(points):
    """Remove points that are not necessary (Douglas-Peucker method)."""
    keep = {0, len(points) - 1, len(points) // 2}
    spans = [(0, len(points) // 2), (len(points) // 2, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        (ax, ay), (bx, by) = points[first], points[last]
        length = math.hypot(bx - ax, by - ay) or 1
        far, distance = None, TOLERANCE
        for i in range(first + 1, last):
            px, py = points[i]
            d = abs((bx - ax) * (py - ay) - (by - ay) * (px - ax)) / length
            if d > distance:
                far, distance = i, d
        if far is not None:
            keep.add(far)
            spans += [(first, far), (far, last)]
    return [points[i] for i in sorted(keep)]


def path_data(points):
    """A closed line with relative coordinates, to keep the file small."""
    tenths = [(round(x * 10), round(y * 10)) for x, y in points]
    steps = [f"{(b[0] - a[0]) / 10:g} {(b[1] - a[1]) / 10:g}" for a, b in zip(tenths, tenths[1:])]
    return f"M{tenths[0][0] / 10:g} {tenths[0][1] / 10:g}l{' '.join(steps)}z"


def terrain_data():
    """The numbers that the browser needs to calculate depth and slope."""
    return {
        "width": WIDTH,
        "height": HEIGHT,
        "trend": [*HIGHEST_AT, TREND_HEIGHT, TREND_WIDTH],
        "reach": REACH,
        # Each peak: x, y, height, width along, width across, cos and sin of its angle.
        "peaks": [[round(v, 5) for v in peak] for peak in PEAKS],
    }


def make_svg():
    nx, ny, values = grid()
    top = max(values.values())
    step = top / (SHADES + .2)

    shapes = [f'<rect class="l0" x="-10" y="-10" width="{WIDTH + 20}" height="{HEIGHT + 20}"/>']
    for k in range(SHADES):
        # The edge of each shade is a contour line. One thin line follows it.
        d = contour(step * (k + .6), values, nx, ny)
        if d:
            heavy = " major" if k % INDEX_EVERY == INDEX_EVERY - 1 else ""
            shapes.append(f'<path class="l{k + 1} iso{heavy}" fill-rule="evenodd" d="{d}"/>')
        d = contour(step * (k + 1.1), values, nx, ny)
        if d:
            shapes.append(f'<path class="iso between" d="{d}"/>')

    data = html.escape(json.dumps(terrain_data(), separators=(",", ":")), quote=True)
    return (f'<svg class="terrain" viewBox="0 0 {WIDTH} {HEIGHT}" preserveAspectRatio="xMidYMid slice" '
            f'aria-hidden="true" data-terrain="{data}">' + "".join(shapes) + "</svg>\n")


if __name__ == "__main__":
    OUTPUT.write_text(make_svg())
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size // 1024} KB)")
