"""Report Fig. 1: fragmented vs contiguous allocation, 4x4 mesh, two tenants.
Same draw.io style as the router-contention figure (tiles with a router at
the bottom-right corner, dashed XY route). Writes figures/report/allocation.*

    cd figures/slides && python3 fig_allocation.py
"""

from diagram import BLUE, GREY, ORANGE, RED, WHITE, Diagram

TILE, PITCH, RS = 64, 96, 18          # tile size, tile pitch, router size
FREE = ("#ffffff", "#999999")
COL = {"A": BLUE, "B": ORANGE}

FRAGMENTED = {"A": [(0, 0), (3, 1), (1, 3), (3, 3)],
              "B": [(2, 0), (0, 1), (1, 1), (2, 1), (1, 2), (3, 2), (0, 3), (2, 3)]}
CONTIGUOUS = {"A": [(0, 0), (1, 0), (0, 1), (1, 1)],
              "B": [(0, 2), (1, 2), (2, 2), (3, 2), (0, 3), (1, 3), (2, 3), (3, 3)]}

d = Diagram(900, 560)


def router_center(px, py, x, y):
    return (px + x * PITCH + TILE + 6 + RS / 2, py + y * PITCH + TILE + 6 + RS / 2)


def xy_route(src, dst):
    """Routers visited by XY routing (x first, then y)."""
    (x, y), path = src, [src]
    while x != dst[0]:
        x += 1 if dst[0] > x else -1
        path.append((x, y))
    while y != dst[1]:
        y += 1 if dst[1] > y else -1
        path.append((x, y))
    return path


def panel(px, py, title, owners, note, note_colors):
    d.text(px - 10, py - 48, 4 * PITCH, 28, title, size=17, bold=True)
    owner = {pos: (t, i) for t, cells in owners.items() for i, pos in enumerate(cells)}
    # links between routers
    for y in range(4):
        a, b = router_center(px, py, 0, y), router_center(px, py, 3, y)
        d.arrow([a, b], color="#666666", width=1.5, head=False)
    for x in range(4):
        a, b = router_center(px, py, x, 0), router_center(px, py, x, 3)
        d.arrow([a, b], color="#666666", width=1.5, head=False)
    # tenant A route, rank 0 -> rank 3
    pts = [router_center(px, py, *p) for p in xy_route(owners["A"][0], owners["A"][3])]
    d.arrow([(x - 4, y - 4) for x, y in pts], color="#3b6bb5", width=3, dashed=True)
    # tiles and routers
    for y in range(4):
        for x in range(4):
            tx, ty = px + x * PITCH, py + y * PITCH
            t = owner.get((x, y))
            colors, label = (COL[t[0]], f"{t[0]}{t[1]}") if t else (FREE, "")
            d.arrow([(tx + TILE, ty + TILE), (tx + TILE + 7, ty + TILE + 7)],
                    color="#666666", width=1.2, head=False)
            d.rect(tx, ty, TILE, TILE, colors, label, size=16, bold=True,
                   stroke_width=2 if t else 1)
            cx, cy = router_center(px, py, x, y)
            d.rect(cx - RS / 2, cy - RS / 2, RS, RS, RED, "R", size=10, rounded=True)
    d.rect(px - 10, py + 4 * PITCH + 4, 4 * PITCH + 10, 46, note_colors, note,
           size=12, rounded=True)


panel(40, 70, "Fragmented", FRAGMENTED,
      "A0 → A3 passes the routers of B0 and B5:\nA and B share links and arbiters",
      RED)
panel(500, 70, "Contiguous", CONTIGUOUS,
      "A0 → A3 stays inside A's own block:\nno other tenant on the path",
      ("#d5e8d4", "#82b366"))

# legend
ly, items = 530, [(BLUE, "Tenant A (4 slices)"), (ORANGE, "Tenant B (8 slices)"),
                  (FREE, "Free slice"), (RED, "Router + NI")]
x = 70
for colors, label in items:
    d.rect(x, ly - 9, 18, 18, colors, "R" if colors == RED else "", size=9,
           rounded=colors == RED)
    d.text(x + 24, ly - 12, 170, 24, label, size=13, align="left")
    x += 165
d.arrow([(x - 10, ly), (x + 24, ly)], color="#3b6bb5", width=3, dashed=True, head=False)
d.text(x + 28, ly - 12, 160, 24, "XY route", size=13, align="left")

d.save("../report/allocation")
