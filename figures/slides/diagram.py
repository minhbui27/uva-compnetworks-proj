"""Tiny diagram helper: one list of shapes -> SVG (rendered to PNG with
Inkscape) and an editable draw.io file. Colours are draw.io's defaults so the
figures match slides drawn in draw.io."""

import html
import subprocess
from pathlib import Path

# draw.io default palette: (fill, stroke)
BLUE = ("#dae8fc", "#6c8ebf")      # tenant A
ORANGE = ("#ffe6cc", "#d79b00")    # tenant B
PURPLE = ("#e1d5e7", "#9673a6")    # tenant C
GREEN = ("#d5e8d4", "#82b366")
RED = ("#f8cecc", "#b85450")       # routers, problem callouts
YELLOW = ("#fff2cc", "#d6b656")    # arbiters, notes
GREY = ("#f5f5f5", "#666666")      # legends, panels
SLATE = ("#bac8d3", "#23445d")     # crossbar
WHITE = ("#ffffff", "#000000")
NONE = ("none", "none")
FONT = "Helvetica, Arial, 'Liberation Sans', sans-serif"


class Diagram:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.items = []

    # ---- shapes -----------------------------------------------------------
    def rect(self, x, y, w, h, colors=WHITE, text="", size=12, bold=False,
             rounded=False, dashed=False, align="center", valign="middle",
             stroke_width=1, text_color="#000000"):
        self.items.append(dict(kind="rect", x=x, y=y, w=w, h=h, fill=colors[0],
                               stroke=colors[1], text=text, size=size, bold=bold,
                               rounded=rounded, dashed=dashed, align=align,
                               valign=valign, sw=stroke_width, tc=text_color))

    def text(self, x, y, w, h, text, size=12, bold=False, align="center",
             valign="middle", color="#000000", italic=False):
        self.items.append(dict(kind="text", x=x, y=y, w=w, h=h, text=text,
                               size=size, bold=bold, align=align, valign=valign,
                               tc=color, italic=italic))

    def arrow(self, points, color="#000000", width=1.5, dashed=False, head=True):
        self.items.append(dict(kind="line", pts=points, stroke=color, sw=width,
                               dashed=dashed, head=head))

    def trapezoid(self, x, y, w, h, colors=SLATE, text="", size=12, inset=0.25):
        """Vertical trapezoid narrowing to the right (a crossbar / mux)."""
        self.items.append(dict(kind="trap", x=x, y=y, w=w, h=h, fill=colors[0],
                               stroke=colors[1], text=text, size=size, inset=inset))

    # ---- SVG --------------------------------------------------------------
    def _svg_text(self, it, out, rotate=False):
        lines = it["text"].split("\n") if it["text"] else []
        if not lines:
            return
        lh = it["size"] * 1.25
        anchor = {"left": "start", "center": "middle", "right": "end"}[it["align"]]
        tx = {"left": it["x"] + 6, "center": it["x"] + it["w"] / 2,
              "right": it["x"] + it["w"] - 6}[it["align"]]
        total = lh * len(lines)
        top = {"top": it["y"] + 6, "middle": it["y"] + (it["h"] - total) / 2,
               "bottom": it["y"] + it["h"] - total - 6}[it["valign"]]
        weight = "bold" if it.get("bold") else "normal"
        style = "italic" if it.get("italic") else "normal"
        transform = ""
        if rotate:
            cx, cy = it["x"] + it["w"] / 2, it["y"] + it["h"] / 2
            transform = f' transform="rotate(-90 {cx} {cy})"'
        out.append(f'<g{transform}>')
        for i, line in enumerate(lines):
            y = top + lh * i + it["size"] * 0.95
            out.append(f'<text x="{tx}" y="{y:.1f}" font-family="{FONT}" '
                       f'font-size="{it["size"]}" font-weight="{weight}" '
                       f'font-style="{style}" fill="{it["tc"]}" '
                       f'text-anchor="{anchor}">{html.escape(line)}</text>')
        out.append('</g>')

    def svg(self):
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" '
               f'height="{self.h}" viewBox="0 0 {self.w} {self.h}">',
               '<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" '
               'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
               '<path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker>'
               '</defs>',
               f'<rect width="{self.w}" height="{self.h}" fill="#ffffff"/>']
        for it in self.items:
            if it["kind"] == "rect":
                r = 6 if it["rounded"] else 0
                dash = ' stroke-dasharray="6 4"' if it["dashed"] else ""
                out.append(f'<rect x="{it["x"]}" y="{it["y"]}" width="{it["w"]}" '
                           f'height="{it["h"]}" rx="{r}" fill="{it["fill"]}" '
                           f'stroke="{it["stroke"]}" stroke-width="{it["sw"]}"{dash}/>')
                self._svg_text(it, out)
            elif it["kind"] == "text":
                self._svg_text(it, out)
            elif it["kind"] == "line":
                pts = " ".join(f"{x},{y}" for x, y in it["pts"])
                dash = ' stroke-dasharray="6 4"' if it["dashed"] else ""
                head = ' marker-end="url(#ah)"' if it["head"] else ""
                out.append(f'<polyline points="{pts}" fill="none" stroke="{it["stroke"]}" '
                           f'stroke-width="{it["sw"]}"{dash}{head}/>')
            elif it["kind"] == "trap":
                x, y, w, h, d = it["x"], it["y"], it["w"], it["h"], it["h"] * it["inset"]
                out.append(f'<polygon points="{x},{y} {x + w},{y + d} {x + w},{y + h - d} '
                           f'{x},{y + h}" fill="{it["fill"]}" stroke="{it["stroke"]}"/>')
                self._svg_text(dict(it, align="center", valign="middle", bold=True,
                                    tc="#000000"), out, rotate=True)
        out.append("</svg>")
        return "\n".join(out)

    # ---- draw.io ----------------------------------------------------------
    def drawio(self):
        cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
        for n, it in enumerate(self.items, start=2):
            value = html.escape(it.get("text", "")).replace("\n", "&lt;br&gt;")
            font = f"fontSize={it.get('size', 12)};fontFamily=Helvetica;"
            if it.get("bold"):
                font += "fontStyle=1;"
            if it["kind"] in ("rect", "text"):
                if it["kind"] == "rect":
                    style = (f"rounded={int(it['rounded'])};whiteSpace=wrap;html=1;"
                             f"fillColor={it['fill']};strokeColor={it['stroke']};"
                             f"strokeWidth={it['sw']};"
                             + ("dashed=1;" if it["dashed"] else ""))
                else:
                    style = "text;html=1;strokeColor=none;fillColor=none;whiteSpace=wrap;"
                style += (f"align={it['align']};verticalAlign={it['valign']};"
                          f"fontColor={it['tc']};" + font)
                cells.append(f'<mxCell id="c{n}" value="{value}" style="{style}" '
                             f'vertex="1" parent="1"><mxGeometry x="{it["x"]}" '
                             f'y="{it["y"]}" width="{it["w"]}" height="{it["h"]}" '
                             f'as="geometry"/></mxCell>')
            elif it["kind"] == "trap":
                style = (f"shape=trapezoid;perimeter=trapezoidPerimeter;direction=south;"
                         f"fixedSize=0;size={it['inset']};whiteSpace=wrap;html=1;"
                         f"fillColor={it['fill']};strokeColor={it['stroke']};"
                         f"horizontal=0;fontStyle=1;" + font)
                cells.append(f'<mxCell id="c{n}" value="{value}" style="{style}" '
                             f'vertex="1" parent="1"><mxGeometry x="{it["x"]}" '
                             f'y="{it["y"]}" width="{it["w"]}" height="{it["h"]}" '
                             f'as="geometry"/></mxCell>')
            elif it["kind"] == "line":
                (x0, y0), (x1, y1) = it["pts"][0], it["pts"][-1]
                mids = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in it["pts"][1:-1])
                style = (f"endArrow={'classic' if it['head'] else 'none'};html=1;"
                         f"strokeColor={it['stroke']};strokeWidth={it['sw']};"
                         + ("dashed=1;" if it["dashed"] else ""))
                pts = f'<Array as="points">{mids}</Array>' if mids else ""
                cells.append(f'<mxCell id="c{n}" style="{style}" edge="1" parent="1">'
                             f'<mxGeometry relative="1" as="geometry">'
                             f'<mxPoint x="{x0}" y="{y0}" as="sourcePoint"/>'
                             f'<mxPoint x="{x1}" y="{y1}" as="targetPoint"/>{pts}'
                             f'</mxGeometry></mxCell>')
        body = "".join(cells)
        return (f'<mxfile host="generated"><diagram name="Page-1">'
                f'<mxGraphModel dx="{self.w}" dy="{self.h}" grid="0" gridSize="10" '
                f'page="0" pageWidth="{self.w}" pageHeight="{self.h}">'
                f'<root>{body}</root></mxGraphModel></diagram></mxfile>')

    def save(self, stem, dpi=220):
        stem = Path(stem)
        stem.with_suffix(".svg").write_text(self.svg())
        stem.with_suffix(".drawio").write_text(self.drawio())
        subprocess.run(["inkscape", str(stem.with_suffix(".svg")), "--export-type=png",
                        f"--export-dpi={dpi}", f"--export-filename={stem.with_suffix('.png')}"],
                       check=True, capture_output=True)
        print("wrote", stem.with_suffix(".png"), "and .drawio")
