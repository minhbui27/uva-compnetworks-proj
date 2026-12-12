"""Parking-lot figure for the 'A networking approach?' slide.
Numbers are the simulator's measured values (results/parking.csv):
round-robin 0.25 / 0.25 / 0.50, virtual clock 1/3 each."""

from diagram import BLUE, GREY, ORANGE, PURPLE, RED, WHITE, YELLOW, Diagram

d = Diagram(1260, 440)
d.text(20, 8, 700, 30, "The Parking-Lot Problem", size=18, bold=True, align="left")

FLOW = [("A", BLUE), ("B", ORANGE), ("C", PURPLE)]
RX = [40, 240, 440, 640]          # router x positions
RY, RS = 140, 56                  # router y, size
UNIT = 104                        # px per 1.0 packet/cycle on the link bars

# Routers and exit
for i, x in enumerate(RX):
    d.rect(x, RY, RS, RS, RED, f"R{i}", size=14, bold=True, rounded=True)
d.rect(830, RY, 70, RS, GREY, "exit", size=14, rounded=True)

# Links with stacked load bars: (link index, [(tenant, share)])
loads = [[("A", 0.25)], [("A", 0.25), ("B", 0.25)],
         [("A", 0.25), ("B", 0.25), ("C", 0.5)]]
colors = dict(FLOW)
for i in range(4):
    x0 = RX[i] + RS
    x1 = RX[i + 1] if i < 3 else 830
    d.arrow([(x0, RY + RS / 2), (x1, RY + RS / 2)], width=2)
    if i < 3:
        bx = x0 + 18
        for tenant, share in loads[i]:
            w = share * UNIT
            label = {0.25: "¼", 0.5: "½"}[share]
            d.rect(bx, RY - 34, w, 22, colors[tenant], f"{tenant} {label}", size=11)
            bx += w
d.text(RX[0] + RS + 14, RY - 66, 330, 26, "traffic on each link (flits/cycle):",
       size=11, align="left", color="#444444")

# Sources (tenants injecting at R0, R1, R2)
for i, (tenant, col) in enumerate(FLOW):
    x = RX[i]
    d.rect(x - 7, 300, RS + 14, 50, col, f"Tenant {tenant}\nsends to exit", size=11,
           rounded=True)
    d.arrow([(x + RS / 2, 300), (x + RS / 2, RY + RS)], width=2)

# Merge notes at R1 and R2
for i, up in ((1, "A"), (2, "A+B")):
    d.rect(RX[i] + RS + 10, 214, 128, 62, YELLOW,
           f"round-robin at R{i}:\n½ upstream ({up})\n½ local ({FLOW[i][0]})",
           size=11, rounded=True)

# Right panel: exit-link share under two policies
px, pw = 935, 305
d.text(px, 60, pw, 24, "Share of the exit link", size=13, bold=True, align="left")
bars = [("Round-robin (fair per input port)", [("A", .25), ("B", .25), ("C", .5)],
         ["¼", "¼", "½"]),
        ("Virtual clock (fair per flow)", [("A", 1 / 3), ("B", 1 / 3), ("C", 1 / 3)],
         ["⅓", "⅓", "⅓"])]
y = 90
for title, parts, labels in bars:
    d.text(px, y, pw, 20, title, size=11, align="left")
    bx = px + 4
    for (tenant, share), lab in zip(parts, labels):
        w = share * (pw - 8)
        d.rect(bx, y + 22, w, 28, colors[tenant], f"{tenant} {lab}", size=12)
        bx += w
    y += 64

d.rect(px, 232, pw, 62, RED,
       "Fair at every router, unfair per flow:\neach merge halves everything\n"
       "that comes from upstream.", size=12, rounded=True, align="left")
d.rect(px, 304, pw, 62, YELLOW,
       "k flows → ½, ¼, …, 1/2^(k−1)\n8 routers: 32× gap between flows\n"
       "[Abts & Weisser, SC'07; Lee+ GSF, ISCA'08]", size=12, rounded=True,
       align="left")

d.text(20, 392, 900, 40,
       "Name: cars leaving a parking lot through one exit road; rows near the exit "
       "merge in more often.\nMeasured in our simulator: 0.25 / 0.25 / 0.50 "
       "(round-robin), 0.33 each (virtual clock).", size=11, align="left",
       color="#444444")

d.save("parking_lot")
