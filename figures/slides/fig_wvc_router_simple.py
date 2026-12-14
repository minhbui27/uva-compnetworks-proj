"""Report figure: a column-width version of wvc_router (the slide version).
Same scenario: A and B both rent 4 slices; B's flits arrive on N and E, A's
on W. The arbiter grants the smallest stamp, so the output alternates B, A,
B, A and each tenant gets half the link (round-robin: A 1/3, B 2/3).
Writes figures/report/wvc_router.*

    cd figures/slides && python3 fig_wvc_router_simple.py
"""

from diagram import BLUE, ORANGE, SLATE, YELLOW, Diagram

COL = {"A": BLUE, "B": ORANGE}
d = Diagram(560, 250)

FW, FH = 38, 38                       # flit box size
QX = 70                               # queue left edge
QEND = QX + 3 * FW                    # head flit's right edge
AX, AW = 220, 120                     # arbiter box
MX = 380                              # mux left edge
rows = [("N in", "B", [5, 3, 1]), ("E in", "B", [6, 4, 2]), ("W in", "A", [3, 2, 1])]
ROWY = [40, 106, 172]

for (label, t, stamps), y in zip(rows, ROWY):
    d.text(0, y, QX - 8, FH, label, size=15, bold=True, align="right")
    for j, s in enumerate(stamps):
        d.rect(QX + j * FW, y, FW, FH, COL[t], f"{t}{s}", size=14)
    d.arrow([(QEND, y + FH / 2), (AX, y + FH / 2)], width=1.2)

# Arbiter: grants the smallest head stamp
d.rect(AX, 30, AW, 190, YELLOW, "WVC arbiter\n\nsmallest\nstamp wins\n\n(tie: older)",
       size=14, rounded=True)
d.arrow([(AX + AW, 125), (MX, 125)], color="#b85450", width=1.5)
d.text(AX + AW, 128, MX - AX - AW, 20, "grant", size=12, color="#b85450")

# Mux and output with the resulting grant order
d.trapezoid(MX, 40, 34, 170, SLATE, "", inset=0.15)
d.arrow([(MX + 34, 125), (556, 125)], width=2.5)
d.text(MX + 40, 88, 120, 24, "S out", size=15, bold=True, align="left")
for i, (t, s) in enumerate([("A", 2), ("B", 2), ("A", 1), ("B", 1)]):
    d.rect(MX + 44 + i * 30, 134, 30, 26, COL[t], f"{t}{s}", size=12)
d.text(MX + 40, 164, 170, 22, "A 1/2, B 1/2", size=13, align="left")

d.save("../report/wvc_router")
