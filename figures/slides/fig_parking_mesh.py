"""Report figure: the parking-lot experiment's 4x4 layout (results/grids/
parking_B_weight4.txt). A0, B0, C0 send to A1, B3, C1 along XY routes that
merge on the top row; B1 and B2 are B's extra (idle) slices in the weighted
variant. Same draw.io style as fig_allocation.py. Writes figures/report/
parking_mesh.*

    cd figures/slides && python3 fig_parking_mesh.py
"""

from diagram import BLUE, ORANGE, PURPLE, RED, Diagram

TILE, PITCH, RS = 64, 96, 18
FREE = ("#ffffff", "#999999")
COL = {"A": BLUE, "B": ORANGE, "C": PURPLE}
LINE = {"A": "#6c8ebf", "B": "#d79b00", "C": "#9673a6"}

# (x, y) -> (label, tenant, idle)
TILES = {(0, 0): ("A0", "A", False), (1, 0): ("B0", "B", False), (2, 0): ("C0", "C", False),
         (0, 1): ("B1", "B", True), (1, 1): ("B2", "B", True), (3, 1): ("A1", "A", False),
         (3, 2): ("B3", "B", False), (3, 3): ("C1", "C", False)}
FLOWS = {"A": ((0, 0), (3, 1)), "B": ((1, 0), (3, 2)), "C": ((2, 0), (3, 3))}
OFFSET = {"A": -7, "B": 0, "C": 7}

PX, PY = 30, 50
d = Diagram(490, 540)


def rc(x, y):
    return (PX + x * PITCH + TILE + 6 + RS / 2, PY + y * PITCH + TILE + 6 + RS / 2)


def xy_route(src, dst):
    (x, y), path = src, [src]
    while x != dst[0]:
        x += 1
        path.append((x, y))
    while y != dst[1]:
        y += 1
        path.append((x, y))
    return path


# links
for i in range(4):
    d.arrow([rc(0, i), rc(3, i)], color="#666666", width=1.5, head=False)
    d.arrow([rc(i, 0), rc(i, 3)], color="#666666", width=1.5, head=False)

# shared link highlight: router (2,0) -> (3,0)
(x0, y0), (x1, _) = rc(2, 0), rc(3, 0)
d.rect(x0 + 12, y0 - 14, x1 - x0 - 24, 28, ("#f8cecc", "#b85450"), rounded=True,
       dashed=True, stroke_width=1.5)

# flows (offset so the three routes stay visible side by side)
for t, (src, dst) in FLOWS.items():
    o = OFFSET[t]
    pts = []
    for (x, y) in xy_route(src, dst):
        cx, cy = rc(x, y)
        pts.append((cx + o, cy + o))
    d.arrow(pts, color=LINE[t], width=3, dashed=True)

# tiles and routers
for y in range(4):
    for x in range(4):
        tx, ty = PX + x * PITCH, PY + y * PITCH
        label, t, idle = TILES.get((x, y), ("", None, False))
        colors = COL[t] if t else FREE
        d.arrow([(tx + TILE, ty + TILE), (tx + TILE + 7, ty + TILE + 7)],
                color="#666666", width=1.2, head=False)
        d.rect(tx, ty, TILE, TILE, colors, label + ("\n(idle)" if idle else ""),
               size=15 if not idle else 13, bold=True, stroke_width=2 if t else 1,
               dashed=idle)
        cx, cy = rc(x, y)
        d.rect(cx - RS / 2, cy - RS / 2, RS, RS, RED, "R", size=10, rounded=True)

# annotation for the shared link
d.rect(272, 0, 214, 44, ("#ffffff", "#b85450"), rounded=True,
       text="shared link, round-robin:\nA 0.25, B 0.25, C 0.50", size=12,
       text_color="#b85450")
d.arrow([(379, 44), (x0 + (x1 - x0) / 2, y0 - 14)], color="#b85450", width=1.2)

# legend
ly = 465
items = [(BLUE, "Tenant A"), (ORANGE, "Tenant B"), (PURPLE, "Tenant C")]
x = 30
for colors, label in items:
    d.rect(x, ly - 9, 18, 18, colors)
    d.text(x + 24, ly - 12, 100, 24, label, size=13, align="left")
    x += 100
d.rect(x, ly - 9, 18, 18, RED, "R", size=9, rounded=True)
d.text(x + 24, ly - 12, 100, 24, "Router", size=13, align="left")
d.text(30, ly + 18, 460, 44,
       "Dashed: XY route of each tenant's flow (rank 0 to its last rank).\n"
       "B1, B2 are rented only in the weighted variant and never send.",
       size=12, align="left", color="#444444")

d.save("../report/parking_mesh")
