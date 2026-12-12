"""Hardware block diagram for the hardware slide: where WVC adds logic.
Matches hw/rtl/: vc_stamper (NI), min_arbiter (router, one per output),
rr_arbiter (baseline)."""

from diagram import GREEN, GREY, RED, SLATE, WHITE, YELLOW, Diagram

TEAL = ("#b0e3e6", "#0e8088")
d = Diagram(1340, 560)
d.text(20, 6, 600, 32, "WVC in Hardware", size=18, bold=True, align="left")

# ---- compute slice -> NI ------------------------------------------------------
d.rect(20, 110, 110, 70, TEAL, "Compute\nslice", size=12, rounded=True)

d.rect(160, 60, 310, 340, GREY, "", rounded=True)
d.text(168, 64, 300, 24, "Network interface (NI)", size=13, bold=True, align="left")
d.arrow([(130, 145), (180, 145)], width=1.5)          # drawn after the NI box
d.rect(180, 125, 130, 40, WHITE, "injection queue", size=11)
d.rect(180, 190, 270, 130, YELLOW, "", rounded=True)
d.text(188, 194, 260, 22, "vc_stamper (1 per NI)", size=12, bold=True, align="left")
d.text(188, 220, 262, 96,
       "now : cycle counter (W bits)\n"
       "VC  : virtual clock (W bits)\n"
       "stamp = max(now, VC) + incr\n"
       "incr = C·S / w_j, set by software",
       size=11, align="left", valign="top")
d.arrow([(245, 165), (245, 190)], width=1.2)
d.text(250, 168, 120, 20, "on inject", size=10, align="left", color="#444444")
# NI -> router local input
d.arrow([(450, 300), (480, 300), (480, 349), (503, 349)], width=1.5)
d.text(300, 340, 175, 20, "stamped flit → router L", size=10, align="right",
       color="#444444")

# ---- router -------------------------------------------------------------------
d.rect(495, 60, 530, 340, ("none", "#000000"), "", dashed=True, rounded=True)
d.text(503, 64, 300, 24, "Router", size=13, bold=True, align="left")
SX, SW, SH = 545, 40, 34
rows = ["N", "E", "S", "W", "L"]
for i, name in enumerate(rows):
    y = 100 + i * 58
    d.text(505, y, 36, SH, name, size=12, bold=True, align="right")
    for j in range(4):
        x = SX + j * SW
        d.rect(x, y, SW, SH, WHITE, "")
        d.rect(x, y, 11, SH, YELLOW, "")          # stamp bits in every slot
    d.arrow([(SX + 4 * SW, y + SH / 2), (745, y + SH / 2)], width=1.1)
d.text(SX - 6, 382, 200, 18, "input FIFOs: 4 slots each;", size=10, color="#444444")
d.text(SX - 6, 368, 200, 16, "", size=10)
d.rect(SX + 195, 386, 11, 12, YELLOW)
d.text(SX + 208, 382, 120, 18, "= stamp bits", size=10, align="left", color="#444444")

d.rect(745, 92, 150, 290, YELLOW, "", rounded=True)
d.text(745, 98, 150, 40, "5 × min_arbiter\n(one per output)", size=12, bold=True)
d.text(752, 146, 140, 90, "smallest stamp wins\n3-level comparator\ntree, no state",
       size=11)
d.rect(757, 268, 126, 96, GREY,
       "baseline:\n5 × rr_arbiter\n(pointer, 3 flops\neach)", size=10, rounded=True)

d.trapezoid(920, 92, 44, 290, SLATE, "Crossbar", size=11, inset=0.1)
d.arrow([(895, 237), (920, 237)], color="#b85450", width=1.5)
d.arrow([(964, 237), (1015, 237)], width=2)
d.text(964, 244, 60, 34, "to N/E/S/W\nor NI", size=10, color="#444444")

# ---- right-hand notes -----------------------------------------------------------
def note(x, y, w, h, colors, title, body):
    d.rect(x, y, w, h, colors, "", rounded=True)
    d.text(x, y + 4, w, 22, title, size=12, bold=True, align="left")
    d.text(x, y + 28, w, h - 32, body, size=11, align="left", valign="top")


NX, NW = 1050, 275
note(NX, 60, NW, 128, YELLOW, "Added for WVC",
     "NI: 1 vc_stamper\n(2 W-bit registers, comparator, adder)\n"
     "Router: 5 min_arbiters replace\nthe 5 rr_arbiters (no state)\n"
     "Every flit: + W stamp bits")
note(NX, 200, NW, 92, GREEN, "Verified",
     "RTL vs. the Python model (cocotb):\n11 directed + random tests;\nplanted bugs all caught")
note(NX, 304, NW, 96, RED, "Bounded counters",
     "A busy tenant's VC runs ahead of\nnow forever: W-bit counters wrap.\n"
     "Needs a periodic reset (as in PVC).")

# ---- flit format ------------------------------------------------------------------
d.text(160, 428, 300, 22, "Flit format", size=12, bold=True, align="left")
fx = 160
for label, w, col in (("stamp (W bits)", 120, YELLOW), ("tenant", 80, WHITE),
                      ("dst (x, y)", 90, WHITE), ("pid, payload", 120, WHITE)):
    d.rect(fx, 454, w, 34, col, label, size=11)
    fx += w
d.text(fx + 20, 446, 700, 50,
       "The stamp rides on every link and sits in every buffer slot:\n"
       "5 ports × 4 slots × W = 640 extra flip-flops per router at W = 32.",
       size=11, align="left")

# legend
d.rect(160, 512, 20, 16, YELLOW)
d.text(184, 506, 300, 28, "added for WVC", size=11, align="left")
d.rect(320, 512, 20, 16, WHITE)
d.text(344, 506, 300, 28, "baseline router / NI", size=11, align="left")

d.save("hw_block")
