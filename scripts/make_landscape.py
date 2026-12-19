#!/usr/bin/env python3
"""Make the homepage banner: a search on a rugged fitness landscape.

The drawing shows basin hopping, a real optimization run on a landscape that
has many local peaks and one highest peak. The search jumps to a new point,
climbs to the nearest peak, then accepts or rejects that peak.

Output: themes/tufte/assets/img/landscape.svg
Run:    python3 scripts/make_landscape.py

The SVG has no colors. The classes get their colors from tufte.css, so the
banner changes with light and dark mode.
"""
import math
import random
from bisect import bisect
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent.parent / "themes/tufte/assets/img/landscape.svg"

# Size of the drawing in SVG units.
WIDTH, HEIGHT = 1100, 360

# Search settings. This seed gives a short run that moves from left to right.
# Most seeds give runs that are harder to read.
SEARCH_SEED = 6707
SEARCH_START = (505.0, 70.0)

# ---- Landscape ----------------------------------------------------------

HIGHEST_AT = (845, 168)
# A weak, wide hill that makes the region around the highest peak a little higher.
TREND_HEIGHT, TREND_WIDTH = .16, 300
# A peak has no effect farther away than this.
REACH = 260


def make_peaks():
    """Place many small peaks at random, then add one clearly higher peak."""
    rng = random.Random(21)
    peaks = []
    for _ in range(4000):
        x, y = rng.uniform(-90, 1190), rng.uniform(-40, 400)
        if math.dist((x, y), HIGHEST_AT) < 100 or any(math.dist((x, y), p[:2]) < 78 for p in peaks):
            continue
        angle = rng.uniform(0, math.pi)
        peaks.append((x, y, rng.uniform(.18, .74), rng.uniform(26, 44), rng.uniform(19, 29), angle))
    peaks.append((*HIGHEST_AT, 1.22, 40, 33, -.5))
    return [(x, y, h, sa, sb, math.cos(a), math.sin(a)) for x, y, h, sa, sb, a in peaks]


PEAKS = make_peaks()


def height(x, y):
    """The fitness at one point."""
    total = TREND_HEIGHT * math.exp(-((x - HIGHEST_AT[0]) ** 2 + (y - HIGHEST_AT[1]) ** 2) / (2 * TREND_WIDTH ** 2))
    for px, py, h, sa, sb, cos, sin in PEAKS:
        dx, dy = x - px, y - py
        if abs(dx) > REACH or abs(dy) > REACH:
            continue
        u, w = dx * cos + dy * sin, -dx * sin + dy * cos
        total += h * math.exp(-.5 * ((u / sa) ** 2 + (w / sb) ** 2))
    return total


# ---- Search -------------------------------------------------------------

def climb(start):
    """Gradient ascent with a step length that decreases when a step fails."""
    x, y = start
    step, value, path = 4.0, height(*start), [start]
    while step > .25 and len(path) < 400:
        gx = height(x + .5, y) - height(x - .5, y)
        gy = height(x, y + .5) - height(x, y - .5)
        norm = math.hypot(gx, gy) or 1
        candidate = (x + step * gx / norm, y + step * gy / norm)
        new_value = height(*candidate)
        if new_value > value:
            (x, y), value = candidate, new_value
            path.append(candidate)
        else:
            step /= 2
    return path


def basin_hop(seed, start):
    """Basin hopping with the Metropolis rule.

    Returns a list of accepted moves: (old peak, jump point, climb path).
    """
    highest = climb(HIGHEST_AT)[-1]
    rng = random.Random(seed)
    here = climb(start)[-1]
    moves = []
    for _ in range(160):
        angle, distance = rng.uniform(0, 2 * math.pi), rng.uniform(75, 150)
        jump = (round(here[0] + distance * math.cos(angle)), round(here[1] + distance * math.sin(angle)))
        outside = not (40 < jump[0] < 1060 and 25 < jump[1] < 335)
        behind_title = jump[0] < 470 and jump[1] > 205
        if outside or behind_title:
            continue
        path = climb(jump)
        end = path[-1]
        gain = height(*end) - height(*here)
        is_new_peak = math.dist(end, here) > 14
        if is_new_peak and (gain > 0 or rng.random() < math.exp(gain / .15)):
            moves.append((here, jump, path))
            here = end
            if math.dist(here, highest) < 14:
                return moves
    raise SystemExit("This seed does not reach the highest peak. Select a different seed.")


# ---- Projection ---------------------------------------------------------

# The part of the landscape that the drawing shows. It is wider than the frame.
X0, X1, Y0, Y1 = -80, 1180, -42, 402
COLUMNS, ROWS = 110, 44
CELL_X, CELL_Y = (X1 - X0) / COLUMNS, (Y1 - Y0) / ROWS

# The viewpoint. A larger DEPTH and a smaller RELIEF look more from above.
TOP, DEPTH, RELIEF = 68, 314, 78
SHADES = 15


def project(x, y, z=None):
    """Change a landscape point into a point on the screen."""
    near = (y - Y0) / (Y1 - Y0)
    z = height(x, y) if z is None else z
    return (550 + (x - 550) * (.94 + .13 * near), TOP + near * DEPTH - RELIEF * z)


def path_data(points):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


# ---- Drawing ------------------------------------------------------------

def quad_data(points):
    """A closed four-sided shape with relative coordinates, to keep the file small."""
    tenths = [(round(x * 10), round(y * 10)) for x, y in points]
    steps = [f"{(b[0] - a[0]) / 10:g} {(b[1] - a[1]) / 10:g}" for a, b in zip(tenths, tenths[1:])]
    return f"M{tenths[0][0] / 10:g} {tenths[0][1] / 10:g}l{' '.join(steps)}z"


def mesh_rows():
    """The surface, one row at a time from back to front."""
    top = max(height(x, y) for x in range(0, WIDTH + 1, 6) for y in range(0, HEIGHT + 1, 6))
    cuts = [top * (i + .6) / (SHADES + .2) for i in range(SHADES)]
    z = {(i, j): height(X0 + i * CELL_X, Y0 + j * CELL_Y)
         for i in range(COLUMNS + 1) for j in range(ROWS + 1)}
    rows = []
    for j in range(ROWS):
        by_shade = {}
        for i in range(COLUMNS):
            corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            points = [project(X0 + a * CELL_X, Y0 + b * CELL_Y, z[a, b]) for a, b in corners]
            xs, ys = zip(*points)
            if max(xs) < 0 or min(xs) > WIDTH or min(ys) > HEIGHT:
                continue  # Not in the frame.
            shade = bisect(cuts, sum(z[c] for c in corners) / 4)
            by_shade[shade] = by_shade.get(shade, "") + quad_data(points)
        rows.append("".join(f'<path class="q l{s}" d="{d}"/>' for s, d in sorted(by_shade.items())))
    return rows


def line(points, css_class, opacity, width):
    return (f'<path class="{css_class}" d="{path_data(points)}" opacity="{opacity:.2f}" '
            f'style="stroke-width:{width}"/>')


def dot(point, radius, css_class, opacity):
    x, y = project(*point)
    return f'<circle class="{css_class}" cx="{x:.1f}" cy="{y:.1f}" r="{radius:.1f}" opacity="{opacity:.2f}"/>'


def jump_arc(start, end, lift):
    """Points of an arc above the surface, low enough to stay in the frame."""
    z0, z1 = height(*start), height(*end)

    def points(lift):
        result = []
        for k in range(29):
            u = k / 28
            x = start[0] + (end[0] - start[0]) * u
            y = start[1] + (end[1] - start[1]) * u
            result.append(project(x, y, z0 + (z1 - z0) * u + 4 * u * (1 - u) * lift / RELIEF))
        return result

    while lift > 5 and min(y for _, y in points(lift)) < 20:
        lift *= .92
    return points(lift)


def climb_on_surface(path, opacity, rows):
    """Add a climb path to the rows, so that near peaks can hide parts of it."""
    def row_of(y):
        return min(ROWS - 1, max(0, int((y - Y0) / CELL_Y) + 1))

    run, current = [], None
    for a, b in zip(path, path[1:]):
        pieces = max(1, int(math.dist(a, b) / 5) + 1)
        for k in range(pieces):
            p, q = [(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
                    for u in (k / pieces, (k + 1) / pieces)]
            row = row_of(max(p[1], q[1]))
            if row != current:
                if len(run) > 1:
                    rows[current] += line(run, "zm", opacity, 2.6)
                run, current = [project(*p)], row
            run.append(project(*q))
    if len(run) > 1:
        rows[current] += line(run, "zm", opacity, 2.6)


def make_svg():
    moves = basin_hop(SEARCH_SEED, SEARCH_START)
    rows = mesh_rows()
    above, dots = [], []
    for i, (peak, jump, path) in enumerate(moves):
        opacity = .55 + .45 * (i + 1) / len(moves)  # Later moves are darker.
        above.append(line(jump_arc(peak, jump, 20 + .2 * math.dist(peak, jump)), "zjump", opacity, 1.7))
        # A faint copy on top shows the parts of the climb that are behind a peak.
        above.append(line([project(*p) for p in path], "zm", .3 * opacity, 2.6))
        climb_on_surface(path, opacity, rows)
        dots.append(dot(jump, 2.6, "zdm", opacity))
        dots.append(dot(peak, 6 if i == 0 else 4.4, "zr", 1 if i == 0 else opacity))
    dots.append(dot(moves[-1][2][-1], 7.5, "zg", 1))
    print(f"{len(moves)} accepted moves")
    return (f'<svg viewBox="0 0 {WIDTH} {HEIGHT}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">'
            + "".join(rows + above + dots) + "</svg>\n")


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(make_svg())
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size // 1024} KB)")
