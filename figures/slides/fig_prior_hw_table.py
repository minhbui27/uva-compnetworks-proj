"""Simplified hardware comparison with prior virtual-clock NoCs.
Facts verified in the papers: see docs/related_work.md section 5."""

from diagram import GREY, WHITE, YELLOW, Diagram

rows = [
    ("Per-flow state in router", "none", "yes (counters per flow)", "none"),
    ("Tag carried per packet", "small frame number", "flow ID", "full stamp (16–32 bits)"),
    ("Global coordination", "barrier network", "chip-wide counter reset",
     "synchronized reset (needed)"),
    ("Synthesized area / timing reported", "no", "no", "yes (this work)"),
]
header = ("", "GSF [ISCA'08]", "PVC [MICRO'09]", "WVC (ours)")

COLW = [290, 210, 230, 250]
ROWH, HEADH = 46, 44
X0, Y0 = 10, 10
d = Diagram(X0 * 2 + sum(COLW), Y0 * 2 + HEADH + ROWH * len(rows))

x = X0
for c, (text, w) in enumerate(zip(header, COLW)):
    colors = YELLOW if c == 3 else (GREY if c else ("#ffffff", "#ffffff"))
    if c:
        d.rect(x, Y0, w, HEADH, colors, text, size=15, bold=True)
    x += w

for r, row in enumerate(rows):
    y = Y0 + HEADH + r * ROWH
    x = X0
    for c, (text, w) in enumerate(zip(row, COLW)):
        if c == 0:
            d.rect(x, y, w, ROWH, GREY, text, size=14, bold=True, align="left")
        else:
            colors = (("#fffbea", "#d6b656") if c == 3 else WHITE)
            bold = c == 3 and r == len(rows) - 1
            d.rect(x, y, w, ROWH, colors, text, size=14, bold=bold)
        x += w

d.save("prior_hw_table")
