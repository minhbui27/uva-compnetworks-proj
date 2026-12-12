"""WVC at one router output port: the same scenario as the round-robin
diagram on the 'Networking Problem' slide (A and B both rent 4 slices; B's
flits arrive on N and E, A's on W), with the WVC arbiter instead.

Checked in the simulator (3x4 mesh, saturated, router (1,1) output S):
round-robin A 0.333 / B 0.667, WVC A 0.500 / B 0.500. Real stamps step by
the same increment for both tenants and alternate B(N), A, B(E), A, ...
with ties going to the older flit; shown here in units of that increment."""

from diagram import BLUE, GREEN, GREY, ORANGE, RED, SLATE, WHITE, YELLOW, Diagram

d = Diagram(1320, 560)
COL = {"A": BLUE, "B": ORANGE, None: WHITE}

# ---- router panel ---------------------------------------------------------
d.text(250, 0, 600, 30, "WVC Arbitration at a Router Output Port", size=16, bold=True)
d.rect(20, 40, 880, 300, ("none", "#000000"), "", dashed=True, rounded=True)
d.text(30, 44, 400, 22, "Router (one output port shown)", size=12, bold=True, align="left")

FW, FH = 42, 38                         # flit box size
QX = 90                                 # queue left edge
rows = [("N in", "B", [7, 5, 3, 1]), ("E in", "B", [8, 6, 4, 2]),
        ("W in", "A", [4, 3, 2, 1]), ("Local in", None, [None] * 4)]
ROWY = [80, 145, 210, 275]
for (label, tenant, stamps), y in zip(rows, ROWY):
    d.text(28, y, 60, FH, label, size=12, bold=True, align="right")
    for j, s in enumerate(stamps):
        text = f"{tenant}\n{s}" if tenant else ""
        d.rect(QX + j * FW, y, FW, FH, COL[tenant], text, size=11)
    d.arrow([(QX + 4 * FW, y + FH / 2), (330, y + FH / 2)], width=1.2)
d.text(QX - 10, 318, 220, 18, "input buffers (head flit on right)", size=10,
       color="#444444")

# Arbiter with a small comparator tree (as in rtl/min_arbiter.sv)
d.rect(330, 62, 280, 262, YELLOW, "", rounded=True)
d.text(330, 66, 280, 22, "WVC arbiter: smallest stamp wins", size=12, bold=True)
d.rect(350, 112, 110, 44, WHITE, "min(N, E)\n→ 1 (N)", size=11, rounded=True)
d.rect(350, 238, 110, 44, WHITE, "min(W, L)\n→ 1 (W)", size=11, rounded=True)
d.rect(488, 168, 110, 58, WHITE, "min\n1 vs 1: tie\n→ older flit", size=11,
       rounded=True)
d.arrow([(460, 134), (488, 186)], width=1.2)
d.arrow([(460, 260), (488, 210)], width=1.2)
d.text(340, 290, 260, 30, "no per-tenant state in the router", size=10,
       color="#444444", italic=True)

# Crossbar and output
d.trapezoid(650, 70, 46, 250, SLATE, "Crossbar / mux", size=11, inset=0.12)
d.arrow([(598, 197), (650, 197)], color="#b85450", width=1.5)
d.text(598, 200, 60, 20, "grant", size=10, color="#b85450")
d.arrow([(696, 197), (800, 197)], width=2.5)
d.text(706, 160, 120, 34, "S out", size=13, bold=True, align="left")
d.text(706, 204, 140, 20, "1 flit / cycle", size=11, align="left")

# ---- right-hand notes -------------------------------------------------------
def note(x, y, w, h, colors, title, body):
    """Callout box with a bold heading, like the boxes on the slides."""
    d.rect(x, y, w, h, colors, "", rounded=True)
    d.text(x, y + 4, w, 22, title, size=12, bold=True, align="left")
    d.text(x, y + 28, w, h - 32, body, size=12, align="left", valign="top")


NX, NW = 930, 370
note(NX, 40, NW, 150, GREY, "Policy",
     "The network interface stamps each flit:\n"
     "VC_j ← max(now, VC_j) + C / k_j\n\n"
     "The router grants the smallest stamp.\n"
     "Weights live only in the NI; routers\nkeep no per-tenant state.")
note(NX, 204, NW, 136, GREEN, "Fair per tenant",
     "A and B both rent 4 slices: same increment.\n"
     "B's two ports share one virtual clock:\n"
     "N gets stamps 1, 3, 5, ...  E gets 2, 4, 6, ...\n"
     "so B as a whole gets ½ of the link, like A.")

# ---- grant timeline -----------------------------------------------------------
d.text(30, 362, 400, 22, "Grants on S out over time", size=12, bold=True, align="left")
seq = [("B", "N", 1), ("A", "W", 1), ("B", "E", 2), ("A", "W", 2),
       ("B", "N", 3), ("A", "W", 3), ("B", "E", 4), ("A", "W", 4)]
TX, TW = 110, 88
d.text(30, 392, 70, 36, "winner", size=11, align="right")
d.text(30, 434, 70, 24, "cycle", size=11, align="right")
for i, (t, port, s) in enumerate(seq):
    d.rect(TX + i * TW, 392, TW, 36, COL[t], f"{t} ({port}), stamp {s}", size=11)
    d.text(TX + i * TW, 434, TW, 24, str(i + 1), size=11)
d.arrow([(TX, 432), (TX + 8 * TW + 30, 432)], width=1)

note(NX, 372, NW, 96, YELLOW, "Link share",
     "Tenant A: 4 / 8 = 50%\nTenant B: 4 / 8 = 50%\n(round-robin: A 33%, B 67%)")

# Legend
d.rect(110, 486, 22, 18, BLUE)
d.text(136, 482, 110, 26, "Tenant A flit", size=11, align="left")
d.rect(260, 486, 22, 18, ORANGE)
d.text(286, 482, 110, 26, "Tenant B flit", size=11, align="left")
d.text(410, 482, 500, 26, "number = stamp, in units of C/k (both tenants: k = 4)",
       size=11, align="left")
d.text(110, 512, 800, 26, "Simulator check (saturated): round-robin A 0.333 / B 0.667;"
       " WVC A 0.500 / B 0.500.", size=11, align="left", color="#444444")

d.save("wvc_router")
