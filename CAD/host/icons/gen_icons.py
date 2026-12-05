"""Generate a parametric-CAD timeline icon set (32x32 SVG, tuned for dark UI)."""
import math, os

OUT = "/home/claude/cad_timeline_icons"
os.makedirs(OUT, exist_ok=True)

# ---------- palette (dark UI) ----------
LN   = "#DCE6F0"   # outline
TOP  = "#A3CFEC"   # iso top face
LEFT = "#629FCB"   # iso left face
RGT  = "#3F7BAA"   # iso right face
ACC  = "#F29B38"   # feature accent (orange)
CUT  = "#E8574A"   # remove / cut
OK   = "#4CC38A"   # add / join
CON  = "#E8C94A"   # construction geometry
SK   = "#7FD1FF"   # sketch curves
PAP  = "#F4EEDC"   # paper
GRD  = "#9DB9D4"   # paper grid
DK   = "#1A222D"   # dark interior
SW   = 1.1

C30 = math.cos(math.radians(30))

def P(x, y, z, s=1.0):
    return ((x - y) * C30 * s, (x + y) * 0.5 * s - z * s)

class Iso:
    """Isometric projector that is auto-centred on a box of interest."""
    def __init__(self, dims, cx=16, cy=16, s=1.0):
        dx, dy, dz = dims
        pts = [P(x, y, z, s) for x in (0, dx) for y in (0, dy) for z in (0, dz)]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.ox = cx - (min(xs) + max(xs)) / 2
        self.oy = cy - (min(ys) + max(ys)) / 2
        self.s = s
    def __call__(self, x, y, z):
        px, py = P(x, y, z, self.s)
        return (round(px + self.ox, 2), round(py + self.oy, 2))

def pts(lst):
    return " ".join(f"{x},{y}" for x, y in lst)

def poly(lst, fill, stroke=LN, sw=SW, extra=""):
    return (f'<polygon points="{pts(lst)}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{sw}" stroke-linejoin="round" {extra}/>')

def pline(lst, stroke=LN, sw=SW, extra=""):
    return (f'<polyline points="{pts(lst)}" fill="none" stroke="{stroke}" '
            f'stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round" {extra}/>')

def box(T, x0, y0, z0, dx, dy, dz, top=TOP, left=LEFT, right=RGT, stroke=LN, sw=SW, extra=""):
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    f_top = [T(x0, y0, z1), T(x1, y0, z1), T(x1, y1, z1), T(x0, y1, z1)]
    f_rgt = [T(x1, y0, z0), T(x1, y1, z0), T(x1, y1, z1), T(x1, y0, z1)]
    f_lft = [T(x0, y1, z0), T(x1, y1, z0), T(x1, y1, z1), T(x0, y1, z1)]
    return (poly(f_rgt, right, stroke, sw, extra) + poly(f_lft, left, stroke, sw, extra)
            + poly(f_top, top, stroke, sw, extra))

def ghost_box(T, x0, y0, z0, dx, dy, dz, color=CUT):
    d = 'stroke-dasharray="1.6 1.2"'
    return box(T, x0, y0, z0, dx, dy, dz, "none", "none", "none", color, 1.0, d)

def arrow(x1, y1, x2, y2, color=ACC, sw=1.6, head=4.2):
    a = math.atan2(y2 - y1, x2 - x1)
    bx, by = x2 - head * 0.8 * math.cos(a), y2 - head * 0.8 * math.sin(a)
    hl = (x2 - head * math.cos(a) + head * 0.55 * math.sin(a),
          y2 - head * math.sin(a) - head * 0.55 * math.cos(a))
    hr = (x2 - head * math.cos(a) - head * 0.55 * math.sin(a),
          y2 - head * math.sin(a) + head * 0.55 * math.cos(a))
    return (f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{bx:.2f}" y2="{by:.2f}" stroke="{color}" '
            f'stroke-width="{sw}" stroke-linecap="round"/>'
            f'<polygon points="{x2:.2f},{y2:.2f} {hl[0]:.2f},{hl[1]:.2f} {hr[0]:.2f},{hr[1]:.2f}" fill="{color}"/>')

def head_at(x, y, ang_deg, color=ACC, size=4.0):
    a = math.radians(ang_deg)
    hl = (x - size * math.cos(a) + size * 0.55 * math.sin(a), y - size * math.sin(a) - size * 0.55 * math.cos(a))
    hr = (x - size * math.cos(a) - size * 0.55 * math.sin(a), y - size * math.sin(a) + size * 0.55 * math.cos(a))
    return f'<polygon points="{x:.2f},{y:.2f} {hl[0]:.2f},{hl[1]:.2f} {hr[0]:.2f},{hr[1]:.2f}" fill="{color}"/>'

def dot(x, y, r=1.5, fill="#FFFFFF"):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>'

def badge(sym, color):
    s = f'<circle cx="25.5" cy="25.5" r="5.6" fill="{color}" stroke="#10161E" stroke-width="1"/>'
    w = 'stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round" fill="none"'
    if sym == "+":
        s += f'<path d="M22.6 25.5h5.8M25.5 22.6v5.8" {w}/>'
    elif sym == "-":
        s += f'<path d="M22.6 25.5h5.8" {w}/>'
    elif sym == "n":
        s += f'<path d="M23 28.4v-3a2.5 2.5 0 0 1 5 0v3" {w}/>'
    elif sym == "x":
        s += f'<path d="M23.3 23.3l4.4 4.4M27.7 23.3l-4.4 4.4" {w}/>'
    elif sym == "!":
        s += f'<path d="M25.5 22.4v3.8" {w}/><circle cx="25.5" cy="28.4" r="1" fill="#fff"/>'
    return s

def pencil(x, y, ang=-45, scale=1.0):
    return (f'<g transform="translate({x} {y}) rotate({ang}) scale({scale})">'
            f'<polygon points="0,0 4.5,-2.3 4.5,2.3" fill="#EBC38D" stroke="#2A2A2A" stroke-width="0.6"/>'
            f'<polygon points="0,0 1.6,-0.82 1.6,0.82" fill="#333"/>'
            f'<rect x="4.5" y="-2.3" width="10.5" height="4.6" fill="#F5C242" stroke="#2A2A2A" stroke-width="0.6"/>'
            f'<line x1="4.5" y1="0" x2="15" y2="0" stroke="#D9A21E" stroke-width="0.8"/>'
            f'<rect x="15" y="-2.3" width="1.8" height="4.6" fill="#C9CED6" stroke="#2A2A2A" stroke-width="0.6"/>'
            f'<rect x="16.8" y="-2.3" width="2.6" height="4.6" rx="0.8" fill="#E88A9A" stroke="#2A2A2A" stroke-width="0.6"/>'
            f'</g>')

def ell(cx, cy, rx, ry, fill="none", stroke=LN, sw=SW, extra=""):
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'

SKS = f'fill="none" stroke="{SK}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"'
DASH = 'stroke-dasharray="1.8 1.4"'
DASHDOT = 'stroke-dasharray="4 1.5 1 1.5"'

ICONS = {}
def icon(name, title):
    def deco(fn):
        ICONS[name] = (title, fn)
        return fn
    return deco

# =====================================================================
# SKETCH
# =====================================================================
@icon("sketch", "Sketch")
def _():
    g = '<rect x="3" y="5" width="21" height="21" rx="1" fill="%s" stroke="#B9AE8E" stroke-width="0.8"/>' % PAP
    for i in range(1, 6):
        v = 3 + i * 3.5
        g += f'<line x1="{v}" y1="5.4" x2="{v}" y2="25.6" stroke="{GRD}" stroke-width="0.5"/>'
        h = 5 + i * 3.5
        g += f'<line x1="3.4" y1="{h}" x2="23.6" y2="{h}" stroke="{GRD}" stroke-width="0.5"/>'
    g += '<polyline points="6.5,22.5 6.5,12 17,12" fill="none" stroke="#2F6FA8" stroke-width="1.4" stroke-linecap="round"/>'
    g += pencil(17, 12, -45)
    return g

@icon("line", "Line")
def _():
    return f'<path d="M6 25L26 7" {SKS}/>' + dot(6, 25) + dot(26, 7)

@icon("rectangle", "Rectangle")
def _():
    return (f'<rect x="5.5" y="8.5" width="21" height="15" {SKS}/>' + dot(5.5, 8.5) + dot(26.5, 8.5)
            + dot(5.5, 23.5) + dot(26.5, 23.5))

@icon("circle", "Circle")
def _():
    return (f'<circle cx="16" cy="16" r="10" {SKS}/>'
            f'<path d="M16 13v6M13 16h6" stroke="{CON}" stroke-width="1.1" stroke-linecap="round"/>'
            + dot(26, 16))

@icon("arc", "Arc")
def _():
    return (f'<path d="M16 24L5.6 18M16 24L26.4 18" stroke="{CON}" stroke-width="1" {DASH} fill="none"/>'
            f'<path d="M5.6 18A12 12 0 0 1 26.4 18" {SKS}/>'
            + dot(5.6, 18) + dot(26.4, 18) + dot(16, 12) + dot(16, 24, 1.2, CON))

@icon("polygon", "Polygon")
def _():
    vs = [(16 + 10 * math.cos(math.radians(a)), 16 + 10 * math.sin(math.radians(a))) for a in range(-90, 270, 60)]
    s = f'<circle cx="16" cy="16" r="10" fill="none" stroke="{CON}" stroke-width="0.9" {DASH}/>'
    s += f'<polygon points="{pts([(round(x,2),round(y,2)) for x,y in vs])}" {SKS}/>'
    for x, y in vs:
        s += dot(round(x, 2), round(y, 2), 1.3)
    return s + dot(16, 16, 1.1, CON)

@icon("spline", "Spline")
def _():
    return (f'<polyline points="5,25 10,6 20,27 27,7" fill="none" stroke="{CON}" stroke-width="0.9" {DASH}/>'
            f'<path d="M5 25C10 6 20 27 27 7" {SKS}/>'
            + dot(5, 25) + dot(27, 7) + dot(10, 6, 1.3, CON) + dot(20, 27, 1.3, CON))

@icon("fillet2d", "Sketch Fillet")
def _():
    return (f'<path d="M6 13V6H13" fill="none" stroke="{LN}" stroke-width="1" {DASH} opacity="0.7"/>'
            f'<path d="M6 27V13M13 6H27" {SKS}/>'
            f'<path d="M6 13A7 7 0 0 1 13 6" fill="none" stroke="{ACC}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<path d="M13 13L8.05 8.05" stroke="{CON}" stroke-width="0.9"/>'
            + dot(13, 13, 1.1, CON) + dot(6, 13, 1.4) + dot(13, 6, 1.4))

@icon("trim", "Trim")
def _():
    s = f'<path d="M3 9H8M8 3V15" {SKS}/>'
    s += f'<path d="M8 9H29" stroke="{CUT}" stroke-width="1.7" stroke-linecap="round" {DASH}/>'
    s += dot(8, 9, 1.5)
    blade = 'fill="#E3EAF1" stroke="#10161E" stroke-width="0.9" stroke-linejoin="round"'
    s += '<g transform="translate(14.5 19) rotate(-54) scale(0.92)">'
    s += f'<path d="M-2 0.6L2 -2.6L13.4 -7.2L13.8 -6L2.2 2.4Z" {blade}/>'
    s += f'<path d="M-2 -0.6L2 2.6L13.4 7.2L13.8 6L2.2 -2.4Z" {blade}/>'
    s += f'<path d="M0 0L-6 3.8M0 0L-6 -3.8" stroke="{ACC}" stroke-width="2.4" stroke-linecap="round"/>'
    s += f'<circle cx="-8.4" cy="5" r="2.8" fill="none" stroke="{ACC}" stroke-width="2.2"/>'
    s += f'<circle cx="-8.4" cy="-5" r="2.8" fill="none" stroke="{ACC}" stroke-width="2.2"/>'
    s += '<circle cx="0" cy="0" r="1.3" fill="#10161E" stroke="#E3EAF1" stroke-width="0.7"/>'
    s += '</g>'
    return s

@icon("offset_curve", "Offset Curve")
def _():
    return (f'<path d="M4 23C9 23 10 13 16 13S23 18 28 14" {SKS}/>'
            f'<path d="M4 16C8 16 10 6 16 6S23 11 28 7" fill="none" stroke="{ACC}" stroke-width="1.7" stroke-linecap="round"/>'
            + arrow(9.2, 20.5, 9.2, 13.8, LN, 1.1, 3.2) + arrow(22, 16.5, 22, 10.3, LN, 1.1, 3.2))

@icon("project", "Project / Include")
def _():
    s = poly([(3, 23), (17, 16), (29, 22), (15, 29)], "#33465C", LN, 1)
    s += f'<path d="M11.5 4.5v15M20.5 4.5v15" stroke="{CON}" stroke-width="0.9" {DASH}/>'
    T = Iso((6, 6, 6), 16, 7, 1.0)
    s += box(T, 0, 0, 0, 6, 6, 6)
    s += poly([(11, 22), (16, 19.5), (21, 22), (16, 24.5)], "none", ACC, 1.6)
    return s

@icon("dimension", "Dimension")
def _():
    return (f'<path d="M6 24H26" {SKS}/>' + dot(6, 24) + dot(26, 24)
            + f'<path d="M6 21V9M26 21V9" stroke="{LN}" stroke-width="1" stroke-linecap="round"/>'
            + arrow(16, 12, 6.6, 12, ACC, 1.3, 3.6) + arrow(16, 12, 25.4, 12, ACC, 1.3, 3.6)
            + f'<path d="M14 7.5h4" stroke="{ACC}" stroke-width="1.4" stroke-linecap="round"/>')

@icon("constraint", "Constraint")
def _():
    return (f'<path d="M6 26H26M6 26V6" {SKS}/>'
            f'<path d="M6 20.5h5.5V26" fill="none" stroke="{ACC}" stroke-width="1.5"/>'
            '<g transform="translate(19 7)">'
            f'<path d="M1.5 4.5V2.8a2.5 2.5 0 0 1 5 0v1.7" fill="none" stroke="{CON}" stroke-width="1.4"/>'
            f'<rect x="0" y="4.5" width="8" height="6" rx="1" fill="{CON}"/>'
            f'<circle cx="4" cy="7.5" r="1" fill="{DK}"/></g>'
            + dot(6, 26))

@icon("text", "Sketch Text")
def _():
    return (f'<path d="M6 25L13 7L20 25M8.8 18.5H17.2" {SKS}/>'
            f'<path d="M22 13c2-1.6 5-1 5 1.6V25M27 18.5c-3-0.6-5.5 0.4-5.5 3.2 0 2.6 3.4 3.4 5.5 0.8" {SKS}/>'
            f'<path d="M4 28H28" stroke="{CON}" stroke-width="0.9" {DASH}/>')

@icon("point", "Sketch Point")
def _():
    return (f'<path d="M16 5v8M16 19v8M5 16h8M19 16h8" stroke="{SK}" stroke-width="1.5" stroke-linecap="round"/>'
            f'<circle cx="16" cy="16" r="3.2" fill="{ACC}" stroke="{LN}" stroke-width="1"/>')

@icon("sketch_on_face", "Sketch on Face")
def _():
    T = Iso((14, 14, 7), 15, 18, 1.0)
    s = box(T, 0, 0, 0, 14, 14, 7)
    for i in (3.5, 7, 10.5):
        a, b = T(i, 0, 7), T(i, 14, 7)
        s += f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="#6E93B4" stroke-width="0.6"/>'
        a, b = T(0, i, 7), T(14, i, 7)
        s += f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="#6E93B4" stroke-width="0.6"/>'
    s += poly([T(3.5, 3.5, 7), T(10.5, 3.5, 7), T(10.5, 10.5, 7), T(3.5, 10.5, 7)], "none", ACC, 1.5)
    tip = T(10.5, 3.5, 7)
    s += pencil(tip[0], tip[1], -50, 0.85)
    return s

# =====================================================================
# SOLID
# =====================================================================
@icon("body", "Solid Body")
def _():
    T = Iso((14, 14, 14), 16, 16, 1.0)
    return box(T, 0, 0, 0, 14, 14, 14)

@icon("extrude", "Extrude")
def _():
    T = Iso((14, 12, 8), 15, 20, 1.0)
    s = poly([T(0, 0, 0), T(14, 0, 0), T(14, 12, 0), T(0, 12, 0)], "none", ACC, 1.2, DASH)
    s += box(T, 0, 0, 0, 14, 12, 8)
    base = poly([T(0, 12, 0), T(14, 12, 0), T(14, 0, 0)], "none", ACC, 1.6)
    c = T(7, 6, 8)
    return s + pline([T(0, 12, 0), T(14, 12, 0), T(14, 0, 0)], ACC, 1.8) + arrow(c[0], c[1], c[0], 2.2, ACC, 2, 5)

@icon("revolve", "Revolve")
def _():
    # lathe-turned barbell
    prof = [(3.5, 7), (8, 7), (11, 3.2), (21, 3.2), (24, 7), (28.5, 7)]
    top = " ".join(f"L{x} {16 - r}" for x, r in prof)
    bot = " ".join(f"L{x} {16 + r}" for x, r in reversed(prof))
    d = "M" + top[1:] + " " + bot + " Z"
    s = ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
         '<stop offset="0" stop-color="#3F7BAA"/><stop offset="0.3" stop-color="#CFE7F7"/>'
         '<stop offset="0.55" stop-color="#7DB4DC"/><stop offset="1" stop-color="#2B5A82"/>'
         '</linearGradient></defs>')
    s += f'<path d="{d}" fill="url(#g)" stroke="{LN}" stroke-width="{SW}" stroke-linejoin="round"/>'
    s += ell(28.5, 16, 2.2, 7, "#5E9BC9", LN, SW)
    for x in (8, 11, 21, 24):
        r = dict(prof)[x]
        s += f'<path d="M{x} {16 - r}A{r * 0.3:.2f} {r} 0 0 1 {x} {16 + r}" fill="none" stroke="{LN}" stroke-width="0.6" opacity="0.7"/>'
    s += f'<path d="M1 16H31" stroke="{ACC}" stroke-width="1.1" {DASHDOT}/>'
    s += f'<path d="M15 26.8A3.4 10.8 0 0 0 15 5.2" fill="none" stroke="{ACC}" stroke-width="1.6" stroke-linecap="round"/>'
    s += head_at(15.9, 5.3, 8, ACC, 3.8)
    return s

@icon("sweep", "Sweep")
def _():
    path = "M7 26C7 13 14 8 25 8"
    s = f'<path d="{path}" fill="none" stroke="{LN}" stroke-width="10.4" stroke-linecap="butt"/>'
    s += ('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
          '<stop offset="0" stop-color="#3F7BAA"/><stop offset="0.5" stop-color="#A3CFEC"/>'
          '<stop offset="1" stop-color="#3F7BAA"/></linearGradient></defs>')
    s += f'<path d="{path}" fill="none" stroke="url(#g)" stroke-width="8.2" stroke-linecap="butt"/>'
    s += ell(25.2, 8, 1.8, 4.6, TOP, LN, SW)
    s += f'<path d="{path}" fill="none" stroke="{ACC}" stroke-width="1" {DASH}/>'
    s += poly([(2.5, 27.6), (7, 25.4), (11.5, 27.6), (7, 29.8)], "#F29B38", LN, 1)
    return s

@icon("loft", "Loft")
def _():
    s = ('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0">'
         '<stop offset="0" stop-color="#629FCB"/><stop offset="0.5" stop-color="#A3CFEC"/>'
         '<stop offset="1" stop-color="#3F7BAA"/></linearGradient></defs>')
    s += poly([(5, 24), (16, 18.5), (27, 24), (16, 29.5)], "none", ACC, 1, DASH)
    s += f'<path d="M5 24L16 29.5L27 24L23 8A7 3.5 0 0 1 9 8Z" fill="url(#g)" stroke="{LN}" stroke-width="{SW}" stroke-linejoin="round"/>'
    s += f'<path d="M16 29.5L16 11.5" stroke="{LN}" stroke-width="0.7" opacity="0.6"/>'
    s += ell(16, 8, 7, 3.5, TOP, ACC, 1.6)
    s += pline([(5, 24), (16, 29.5), (27, 24)], ACC, 1.6)
    return s

@icon("rail", "Loft with Rails")
def _():
    s = ('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0">'
         '<stop offset="0" stop-color="#629FCB"/><stop offset="0.5" stop-color="#A3CFEC"/>'
         '<stop offset="1" stop-color="#3F7BAA"/></linearGradient></defs>')
    L = "M8 25C3 18 12 13 9 7"
    R = "M24 25C29 18 20 13 23 7"
    s += f'<path d="M8 25C3 18 12 13 9 7L23 7C20 13 29 18 24 25Z" fill="url(#g)" stroke="none"/>'
    s += ell(16, 25, 8, 3.2, "#3F7BAA", ACC, 1.4)
    s += ell(16, 16.3, 8.3, 2.6, "none", ACC, 1, DASH)
    s += ell(16, 7, 7, 2.8, TOP, ACC, 1.4)
    s += f'<path d="{L}" fill="none" stroke="{CON}" stroke-width="1.8" stroke-linecap="round"/>'
    s += f'<path d="{R}" fill="none" stroke="{CON}" stroke-width="1.8" stroke-linecap="round"/>'
    return s + dot(8, 25, 1.3, CON) + dot(24, 25, 1.3, CON) + dot(9, 7, 1.3, CON) + dot(23, 7, 1.3, CON)

@icon("press_pull", "Press / Pull")
def _():
    T = Iso((14, 14, 8), 14, 20, 1.0)
    s = box(T, 0, 0, 0, 14, 14, 8, top=ACC)
    c = T(7, 7, 8)
    s += arrow(c[0], c[1], c[0], 1.5, LN, 1.6, 4.2)
    s += arrow(26.5, 6, 26.5, 16, LN, 1.6, 4.2) + arrow(26.5, 16, 26.5, 5, LN, 1.6, 4.2)
    return s

@icon("hole", "Hole")
def _():
    T = Iso((16, 16, 7), 16, 19, 1.0)
    s = box(T, 0, 0, 0, 16, 16, 7)
    c = T(8, 8, 7)
    s += ell(c[0], c[1], 4.6, 2.65, DK, LN, SW)
    s += f'<path d="M{c[0]-4.6} {c[1]}A4.6 2.65 0 0 0 {c[0]+4.6} {c[1]}" fill="none" stroke="none"/>'
    s += f'<path d="M{c[0]-4.6} {c[1]}A4.6 2.65 0 0 1 {c[0]+4.6} {c[1]}L{c[0]+4.6} {c[1]+2.6}A4.6 2.65 0 0 0 {c[0]-4.6} {c[1]+2.6}Z" fill="#26425E"/>'
    s += f'<path d="M{c[0]} 1.5V{c[1]+7}" stroke="{ACC}" stroke-width="1.1" {DASHDOT}/>'
    return s + arrow(c[0], 1.5, c[0], c[1] - 4.2, ACC, 1.6, 3.6)

@icon("thread", "Thread")
def _():
    s = ('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0">'
         '<stop offset="0" stop-color="#3F7BAA"/><stop offset="0.4" stop-color="#CFE7F7"/>'
         '<stop offset="1" stop-color="#2B5A82"/></linearGradient></defs>')
    s += f'<path d="M10.5 7V26A5.5 2 0 0 0 21.5 26V7Z" fill="url(#g)" stroke="{LN}" stroke-width="{SW}"/>'
    for y in range(10, 27, 3):
        s += f'<path d="M10.5 {y+1.4}Q16 {y+2.6} 21.5 {y-1.2}" fill="none" stroke="#1F3550" stroke-width="1.1"/>'
    s += ell(16, 7, 5.5, 2, TOP, LN, SW)
    s += f'<path d="M16 2v28" stroke="{ACC}" stroke-width="1" {DASHDOT}/>'
    return s

@icon("fillet", "Fillet")
def _():
    D, H, r = 14, 12, 5
    T = Iso((D, D, H), 16, 16, 1.0)
    n = 8
    arc_t = [T(D - r + r * math.sin(math.pi / 2 * i / n), D - r + r * math.cos(math.pi / 2 * i / n), H) for i in range(n + 1)]
    arc_b = [T(D - r + r * math.sin(math.pi / 2 * i / n), D - r + r * math.cos(math.pi / 2 * i / n), 0) for i in range(n + 1)]
    right = [T(D, 0, 0), T(D, D - r, 0), T(D, D - r, H), T(D, 0, H)]
    left = [T(0, D, 0), T(D - r, D, 0), T(D - r, D, H), T(0, D, H)]
    s = poly(right, RGT) + poly(left, LEFT)
    s += ('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0">'
          '<stop offset="0" stop-color="#C46A16"/><stop offset="0.5" stop-color="#FFC47A"/>'
          '<stop offset="1" stop-color="#B85F12"/></linearGradient></defs>')
    s += poly(arc_t + list(reversed(arc_b)), "url(#g)")
    s += poly([T(0, 0, H), T(D, 0, H)] + list(reversed(arc_t)) + [T(0, D, H)], TOP)
    return s

@icon("chamfer", "Chamfer")
def _():
    D, H, r = 14, 12, 5
    T = Iso((D, D, H), 16, 16, 1.0)
    right = [T(D, 0, 0), T(D, D - r, 0), T(D, D - r, H), T(D, 0, H)]
    left = [T(0, D, 0), T(D - r, D, 0), T(D - r, D, H), T(0, D, H)]
    cham = [T(D - r, D, 0), T(D, D - r, 0), T(D, D - r, H), T(D - r, D, H)]
    s = poly(right, RGT) + poly(left, LEFT) + poly(cham, ACC)
    s += poly([T(0, 0, H), T(D, 0, H), T(D, D - r, H), T(D - r, D, H), T(0, D, H)], TOP)
    return s

@icon("shell", "Shell")
def _():
    D, H, t = 16, 10, 2.2
    T = Iso((D, D, H), 16, 16, 1.0)
    s = box(T, 0, 0, 0, D, D, H)
    floor = [T(t, t, t), T(D - t, t, t), T(D - t, D - t, t), T(t, D - t, t)]
    wx = [T(t, t, t), T(t, D - t, t), T(t, D - t, H), T(t, t, H)]      # wall facing +x
    wy = [T(t, t, t), T(D - t, t, t), T(D - t, t, H), T(t, t, H)]      # wall facing +y
    s += poly(floor, "#1F3954", "#7E9AB5", 0.6) + poly(wx, "#2C5479", "#7E9AB5", 0.6) + poly(wy, "#3A6C98", "#7E9AB5", 0.6)
    outer = [T(0, 0, H), T(D, 0, H), T(D, D, H), T(0, D, H)]
    inner = [T(t, t, H), T(D - t, t, H), T(D - t, D - t, H), T(t, D - t, H)]
    d = "M" + " L".join(f"{x} {y}" for x, y in outer) + " Z M" + " L".join(f"{x} {y}" for x, y in inner) + " Z"
    s += f'<path d="{d}" fill="{TOP}" fill-rule="evenodd" stroke="{LN}" stroke-width="{SW}" stroke-linejoin="round"/>'
    return s

@icon("draft", "Draft")
def _():
    D, H, d = 16, 12, 3.2
    T = Iso((D, D, H), 15, 16, 1.0)
    right = [T(D, 0, 0), T(D, D, 0), T(D - d, D - d, H), T(D - d, d, H)]
    left = [T(0, D, 0), T(D, D, 0), T(D - d, D - d, H), T(d, D - d, H)]
    top = [T(d, d, H), T(D - d, d, H), T(D - d, D - d, H), T(d, D - d, H)]
    s = poly(right, ACC) + poly(left, LEFT) + poly(top, TOP)
    a = T(D, D / 2, 0)
    b = T(D, D / 2, H)
    s += f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{CON}" stroke-width="1" {DASH}/>'
    return s

@icon("combine_join", "Combine - Join")
def _():
    T = Iso((14, 10, 13), 14, 15, 1.0)
    s = box(T, 0, 0, 0, 14, 10, 5) + box(T, 0, 0, 5, 5, 10, 8)
    return s + badge("+", OK)

@icon("combine_cut", "Combine - Cut")
def _():
    D, H = 14, 11
    T = Iso((D, D, H), 14, 15, 1.0)
    s = box(T, 0, 0, 0, D, D, H)
    a, z = 7, 5
    s += poly([T(a, a, z), T(D, a, z), T(D, D, z), T(a, D, z)], TOP)
    s += poly([T(a, a, z), T(a, D, z), T(a, D, H), T(a, a, H)], RGT)
    s += poly([T(a, a, z), T(D, a, z), T(D, a, H), T(a, a, H)], LEFT)
    s += ghost_box(T, a, a, z, D - a, D - a, H - z + 3)
    return s + badge("-", CUT)

@icon("combine_intersect", "Combine - Intersect")
def _():
    T = Iso((16, 16, 12), 14, 15, 1.0)
    s = ghost_box(T, 0, 0, 0, 11, 16, 8, LN)
    s += ghost_box(T, 0, 5, 4, 16, 11, 8, LN)
    s += box(T, 0, 5, 4, 11, 11, 4)
    return s + badge("n", ACC)

@icon("split_body", "Split Body")
def _():
    T = Iso((14, 16, 10), 16, 16, 1.0)
    s = box(T, 0, 0, 0, 14, 6.5, 10)
    pl = [T(-1.5, 8, -2), T(15.5, 8, -2), T(15.5, 8, 12), T(-1.5, 8, 12)]
    s += poly(pl, ACC, ACC, 1, 'fill-opacity="0.35"')
    s += box(T, 0, 9.5, 0, 14, 6.5, 10)
    return s

@icon("mirror", "Mirror")
def _():
    s = f'<path d="M16 3V29" stroke="{CON}" stroke-width="1.3" {DASHDOT}/>'
    s += poly([(4, 24), (4, 9), (9, 9), (9, 18), (13, 18), (13, 24)], LEFT)
    s += poly([(28, 24), (28, 9), (23, 9), (23, 18), (19, 18), (19, 24)], "none", ACC, 1.4, DASH)
    s += f'<path d="M10 6.5Q16 2.5 22 6.5" fill="none" stroke="{ACC}" stroke-width="1.3"/>' + head_at(22.2, 6.7, 35, ACC, 3.4)
    return s

@icon("pattern_rect", "Rectangular Pattern")
def _():
    T = Iso((24, 15, 6), 16, 17, 0.88)
    cells = sorted([(i * 9, j * 9) for i in range(3) for j in range(2)], key=lambda c: c[0] + c[1])
    s = ""
    for x, y in cells:
        if (x, y) == (0, 0):
            s += box(T, 0, 0, 0, 6, 6, 6)
        else:
            s += box(T, x, y, 0, 6, 6, 6, "#577E9E", "#3D5F7D", "#2F4B66", "#9FB4C8", 0.8)
    a, b, c = T(3, 3, 6), T(21, 3, 6), T(3, 12, 6)
    return (s + arrow(a[0], a[1], b[0], b[1] - 0.5, ACC, 1.3, 3.4)
            + arrow(a[0], a[1], c[0], c[1] - 0.5, ACC, 1.3, 3.4))

@icon("pattern_circ", "Circular Pattern")
def _():
    s = f'<circle cx="16" cy="16" r="9.5" fill="none" stroke="{ACC}" stroke-width="1" {DASH}/>'
    s += f'<path d="M16 13v6M13 16h6" stroke="{CON}" stroke-width="1.1"/>'
    for k in range(6):
        a = math.radians(-90 + k * 60)
        x, y = 16 + 9.5 * math.cos(a), 16 + 9.5 * math.sin(a)
        fill = TOP if k == 0 else "#577E9E"
        s += f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3.2" fill="{fill}" stroke="{LN}" stroke-width="{SW if k == 0 else 0.8}"/>'
    s += f'<path d="M20.5 3.2A13 13 0 0 1 28.6 11" fill="none" stroke="{ACC}" stroke-width="1.5"/>' + head_at(29, 12, 70, ACC, 3.6)
    return s

@icon("move", "Move / Copy")
def _():
    T = Iso((10, 10, 10), 13, 18, 1.0)
    s = box(T, 0, 0, 0, 10, 10, 10)
    o = T(10, 10, 10)
    o = T(5, 5, 10)
    s += arrow(o[0], o[1], o[0], 1.8, "#5BC25B", 1.6, 3.6)
    s += arrow(o[0], o[1], o[0] + 13.5, o[1] + 7.8, "#E8574A", 1.6, 3.6)
    s += arrow(o[0], o[1], o[0] - 10.5, o[1] + 6, "#4E8EF2", 1.6, 3.6)
    return s

@icon("scale", "Scale")
def _():
    T = Iso((18, 18, 18), 16, 16, 1.0)
    s = ghost_box(T, 0, 0, 0, 18, 18, 18, LN)
    s += box(T, 0, 0, 0, 9, 9, 9)
    a, b = T(9, 9, 9), T(18, 18, 18)
    return s + arrow(a[0], a[1] - 1, b[0] + 0.3, b[1] + 2.5, ACC, 1.5, 3.8)

@icon("delete_face", "Delete Face")
def _():
    T = Iso((14, 14, 12), 14, 16, 1.0)
    s = box(T, 0, 0, 0, 14, 14, 12)
    s += poly([T(14, 0, 0), T(14, 14, 0), T(14, 14, 12), T(14, 0, 12)], CUT, LN, SW, 'fill-opacity="0.8"')
    return s + badge("x", CUT)

# =====================================================================
# SURFACE
# =====================================================================
@icon("surface_patch", "Patch Surface")
def _():
    s = ('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
         '<stop offset="0" stop-color="#CFE7F7"/><stop offset="1" stop-color="#3F7BAA"/></linearGradient></defs>')
    d = "M4 20C6 12 11 6 18 6S29 10 28 16 21 27 13 27 3 25 4 20Z"
    s += f'<path d="{d}" fill="url(#g)" fill-opacity="0.85"/>'
    s += f'<path d="M6 19C12 14 20 22 27 15M9 11C14 14 18 25 13 27" fill="none" stroke="{LN}" stroke-width="0.6" opacity="0.6"/>'
    s += f'<path d="{d}" fill="none" stroke="{CON}" stroke-width="1.8" stroke-linejoin="round"/>'
    return s

@icon("surface_extrude", "Extrude Surface")
def _():
    s = f'<path d="M4 25C9 25 9 20 14 20S20 26 27 24V11C20 13 19 7 14 7S9 12 4 12Z" fill="{TOP}" fill-opacity="0.55" stroke="{LN}" stroke-width="{SW}"/>'
    s += f'<path d="M4 25C9 25 9 20 14 20S20 26 27 24" fill="none" stroke="{SK}" stroke-width="1.8"/>'
    return s + arrow(14, 19, 14, 3, ACC, 1.6, 4)

@icon("thicken", "Thicken")
def _():
    top = "M3 13C9 7 15 7 18 11S25 15 29 10"
    s = f'<path d="M3 13C9 7 15 7 18 11S25 15 29 10V17C25 22 21 18 18 18S9 14 3 20Z" fill="{RGT}" stroke="{LN}" stroke-width="{SW}" stroke-linejoin="round"/>'
    s += f'<path d="{top}" fill="none" stroke="{TOP}" stroke-width="2.4"/>'
    s += f'<path d="{top}" fill="none" stroke="{LN}" stroke-width="0.8"/>'
    return s + arrow(10, 13, 10, 27, ACC, 1.5, 3.8) + arrow(22, 16, 22, 29, ACC, 1.5, 3.8)

@icon("stitch", "Stitch")
def _():
    s = poly([(3, 10), (14, 6), (16, 22), (5, 26)], TOP, LN, SW, 'fill-opacity="0.75"')
    s += poly([(16, 22), (14, 6), (27, 9), (29, 25)], LEFT, LN, SW, 'fill-opacity="0.75"')
    s += f'<path d="M14 6L16 22" stroke="{ACC}" stroke-width="2"/>'
    for y in (9, 13, 17):
        x = 14 + (y - 6) * 2 / 16
        s += f'<path d="M{x-2.5} {y-1}l5 2" stroke="{ACC}" stroke-width="1.2" stroke-linecap="round"/>'
    return s

# =====================================================================
# CONSTRUCT
# =====================================================================
def plane(cx, cy, w=10, h=5, sk=4, fill=CON, op=0.35, stroke=CON, sw=1.2, extra=""):
    p = [(cx - w + sk, cy - h), (cx + w + sk, cy - h), (cx + w - sk, cy + h), (cx - w - sk, cy + h)]
    return poly([(round(x, 2), round(y, 2)) for x, y in p], fill, stroke, sw, f'fill-opacity="{op}" {extra}')

@icon("plane_offset", "Offset Plane")
def _():
    s = plane(15, 23, fill=LEFT, stroke=LN, op=0.6)
    s += plane(17, 9)
    return s + arrow(25, 22, 25, 11.5, ACC, 1.4, 3.6) + arrow(25, 11.5, 25, 22.5, ACC, 1.4, 3.6)

@icon("plane_angle", "Plane at Angle")
def _():
    s = plane(16, 22, fill=LEFT, stroke=LN, op=0.6, w=11, h=6)
    s += poly([(5, 28), (21, 28), (29, 10), (13, 10)], CON, CON, 1.2, 'fill-opacity="0.35"')
    s += f'<path d="M5 28H21" stroke="{ACC}" stroke-width="1.8" stroke-linecap="round"/>'
    s += f'<path d="M26.5 22A8 8 0 0 0 24.4 15.4" fill="none" stroke="{ACC}" stroke-width="1.3"/>'
    return s

@icon("plane_midplane", "Midplane")
def _():
    s = plane(16, 26, w=10, h=3.5, fill=LEFT, stroke=LN, op=0.6)
    s += plane(16, 6, w=10, h=3.5, fill=LEFT, stroke=LN, op=0.6)
    s += plane(16, 16, w=10, h=3.5)
    s += f'<path d="M28 7.5V24.5" stroke="{LN}" stroke-width="0.9" {DASH}/>'
    return s + dot(28, 16, 1.6, ACC)

@icon("plane_tangent", "Tangent Plane")
def _():
    s = ('<defs><radialGradient id="g" cx="0.35" cy="0.35" r="0.7">'
         '<stop offset="0" stop-color="#CFE7F7"/><stop offset="1" stop-color="#2B5A82"/></radialGradient></defs>')
    s += f'<circle cx="14" cy="18" r="9" fill="url(#g)" stroke="{LN}" stroke-width="{SW}"/>'
    s += poly([(20, 4), (28, 7), (28, 29), (20, 26)], CON, CON, 1.2, 'fill-opacity="0.4"')
    return s + dot(23, 18, 1.6, ACC)

@icon("axis", "Construction Axis")
def _():
    s = ('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0">'
         '<stop offset="0" stop-color="#3F7BAA"/><stop offset="0.4" stop-color="#A3CFEC"/>'
         '<stop offset="1" stop-color="#2B5A82"/></linearGradient></defs>')
    s += f'<path d="M10 11V24A6 2.4 0 0 0 22 24V11Z" fill="url(#g)" stroke="{LN}" stroke-width="{SW}"/>'
    s += ell(16, 11, 6, 2.4, TOP, LN, SW)
    s += f'<path d="M16 30V4" stroke="{CON}" stroke-width="1.6" {DASHDOT}/>'
    return s + head_at(16, 1.5, -90, CON, 3.6)

@icon("construct_point", "Construction Point")
def _():
    T = Iso((14, 14, 14), 15, 16, 1.0)
    s = box(T, 0, 0, 0, 14, 14, 14, "#4B7196", "#3B5E80", "#2F4B66", "#9FB4C8", 0.8)
    c = T(14, 14, 14)
    s += f'<path d="M{c[0]-6} {c[1]}h12M{c[0]} {c[1]-6}v12" stroke="{CON}" stroke-width="1.2" stroke-linecap="round"/>'
    return s + f'<circle cx="{c[0]}" cy="{c[1]}" r="2.6" fill="{CON}" stroke="{DK}" stroke-width="0.8"/>'

# =====================================================================
# INSPECT / UTILITY
# =====================================================================
@icon("measure", "Measure")
def _():
    s = '<g transform="rotate(-35 16 16)">'
    s += f'<rect x="2" y="12" width="28" height="8" rx="1" fill="{CON}" stroke="{DK}" stroke-width="0.8"/>'
    for i in range(13):
        x = 4 + i * 2
        h = 4 if i % 4 == 0 else 2.3
        s += f'<line x1="{x}" y1="12" x2="{x}" y2="{12 + h}" stroke="{DK}" stroke-width="0.7"/>'
    s += '</g>'
    return s + arrow(16, 27.5, 4.5, 27.5, ACC, 1.2, 3.2) + arrow(16, 27.5, 27.5, 27.5, ACC, 1.2, 3.2)

@icon("section_analysis", "Section Analysis")
def _():
    T = Iso((14, 14, 12), 16, 16, 1.0)
    s = box(T, 0, 0, 0, 14, 7, 12)
    s += poly([T(0, 7, 0), T(14, 7, 0), T(14, 7, 12), T(0, 7, 12)], "#E86A5A")
    for k in range(1, 6):
        a, b = T(0, 7, k * 2.4), T(min(14, k * 2.8), 7, 0)
        s += f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="#7A1F16" stroke-width="0.7"/>'
    s += poly([T(-2, 7, -2), T(16, 7, -2), T(16, 7, 14), T(-2, 7, 14)], "none", CON, 1, DASH)
    return s

@icon("component", "Component")
def _():
    s = f'<rect x="2.5" y="2.5" width="27" height="27" rx="3" fill="none" stroke="{ACC}" stroke-width="1.2" {DASH}/>'
    T = Iso((14, 14, 14), 16, 16.5, 1.0)
    s += box(T, 0, 0, 0, 14, 14, 7) + box(T, 0, 0, 7, 7, 7, 7, ACC, "#C9771F", "#A86214")
    return s

@icon("import", "Import")
def _():
    s = f'<path d="M5 18V27H27V18" fill="none" stroke="{LN}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
    T = Iso((7, 7, 7), 16, 21, 1.0)
    s += box(T, 0, 0, 0, 7, 7, 7)
    return s + arrow(16, 2, 16, 13.5, ACC, 2, 4.8)

@icon("export", "Export")
def _():
    s = f'<path d="M5 18V27H27V18" fill="none" stroke="{LN}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
    T = Iso((7, 7, 7), 16, 21, 1.0)
    s += box(T, 0, 0, 0, 7, 7, 7)
    return s + arrow(22, 14, 29, 3, ACC, 2, 4.8)

@icon("parameters", "Parameters")
def _():
    s = ""
    for y, k in ((8, 20), (16, 10), (24, 16)):
        s += f'<line x1="5" y1="{y}" x2="27" y2="{y}" stroke="{LN}" stroke-width="1.6" stroke-linecap="round"/>'
        s += f'<line x1="5" y1="{y}" x2="{k}" y2="{y}" stroke="{ACC}" stroke-width="1.6" stroke-linecap="round"/>'
        s += f'<circle cx="{k}" cy="{y}" r="2.8" fill="{TOP}" stroke="{DK}" stroke-width="0.9"/>'
    return s

@icon("status_error", "Feature Error (overlay)")
def _():
    return (f'<path d="M16 3L30 28H2Z" fill="{CUT}" stroke="#10161E" stroke-width="1.2" stroke-linejoin="round"/>'
            '<path d="M16 11v8" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/><circle cx="16" cy="23.5" r="1.6" fill="#fff"/>')

@icon("status_warning", "Feature Warning (overlay)")
def _():
    return (f'<path d="M16 3L30 28H2Z" fill="{CON}" stroke="#10161E" stroke-width="1.2" stroke-linejoin="round"/>'
            f'<path d="M16 11v8" stroke="{DK}" stroke-width="2.6" stroke-linecap="round"/><circle cx="16" cy="23.5" r="1.6" fill="{DK}"/>')

@icon("status_suppressed", "Suppressed (overlay)")
def _():
    return (f'<circle cx="16" cy="16" r="11" fill="none" stroke="#9AA6B2" stroke-width="2.6"/>'
            f'<path d="M8.2 23.8L23.8 8.2" stroke="#9AA6B2" stroke-width="2.6" stroke-linecap="round"/>')

@icon("rollback_marker", "Rollback Marker")
def _():
    return (f'<path d="M16 9V30" stroke="{ACC}" stroke-width="2.4" stroke-linecap="round"/>'
            f'<path d="M9 2H23V6L16 11L9 6Z" fill="{ACC}" stroke="#10161E" stroke-width="1" stroke-linejoin="round"/>')

# =====================================================================
def wrap(title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
            f'<title>{title}</title>{body}</svg>\n')

if __name__ == "__main__":
    for name, (title, fn) in ICONS.items():
        with open(os.path.join(OUT, f"{name}.svg"), "w") as f:
            f.write(wrap(title, fn()))
    print(len(ICONS), "icons")
