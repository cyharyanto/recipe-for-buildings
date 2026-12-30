"""The details: twelve joints, each with every layer from outside to inside in the order in which it is built.

A detail is drawn here in two dimensions, in millimetres of the real thing. details_checks.py asks of each drawing that its parts are carried and its water runs out. Sizes of what the model holds are taken from plan.py and from the
design constants of the structure, and their layers carry a star. Everything else is a detail of the drawing only, after how such a joint is
commonly built where cyclones come; no standard was read for it, and the sheet says so once.
"""

import textwrap

import details_checks as C
import matplotlib.patches as patches
import plan as P
from draw import BODY, INK, new
from shapely.geometry import LineString, Polygon
from structure import design as S

BLUE = "#1f5fa8"
# what is cut: fill, hatch
KIND = dict(
    block=("#e4ddd0", "////"),
    concrete=("#dcdcd8", ".."),
    stone=("#cfc8b8", None),
    timber=("#e6cba4", "//"),
    board=("#efe0c6", None),
    steel=("#5c6268", None),
    tile=("#b9c6c9", None),
    screed=("#eceae2", ".."),
    soil=("#d8c8a8", "xx"),
    gravel=("#d9d5cb", "oo"),
    insulation=("#f4ecb8", "xx"),
    render=("#ded4c2", None),
    water=("#cde6f0", None),
    glass=("#9cc9e6", None),
    seal=("#222222", None),
    plain=("#f4f1ea", None),
)
NOTE = "A star marks a layer that is in the model. Every other line is detail, not in the model: how such a joint is commonly built in cyclone regions, not checked against a standard. The engineer, the waterproofer and the supplier confirm it."


class Joint:
    """A detail: millimetres of the real thing, its corner (u0, v0) at (ox, oy) on the paper, at 1:scale"""

    def __init__(s, sh, ox, oy, scale, u0, v0):
        s.sh, s.ox, s.oy, s.k, s.u0, s.v0 = sh, ox, oy, 1 / scale, u0, v0
        # the record that details_checks asks
        s.solids, s.lines, s.keys, s.waters, s.claims = [], [], [], [], []
        s.layers, s.said = 0, ""

    def P(s, u, v):
        return s.ox + (u - s.u0) * s.k, s.oy + (v - s.v0) * s.k

    def water(s, name, *pts, fall=None):
        """The layer that water runs on, from where it is highest to its outlet; fall: the 1:n that the words state"""
        s.waters.append(dict(name=name, pts=list(pts), fall=fall))

    def claim(s, text, holds):
        s.claims.append((text, holds))

    def poly(s, pts, kind, w=0.25, name=None, held=None, base=False, bedded=None, drain=False, lining=False):
        """A part that is cut. base: what the detail stands on; held: where it is held out of the cut; bedded: (u0, u1) over which
        it lies on a bed; drain: water may end in it; lining: it is carried but carries nothing"""
        name = name or f"{kind} at {min(p[0] for p in pts):.0f}, {min(p[1] for p in pts):.0f}"
        s.solids.append(dict(shape=Polygon(pts), kind=kind, name=name, held=held, base=base, bedded=bedded, drain=drain, lining=lining))
        fill, hatch = KIND[kind]
        q = [s.P(*p) for p in pts]
        if hatch:
            s.sh.ax.add_patch(patches.Polygon(q, closed=True, fc=fill, ec="#8d877c", hatch=hatch, lw=0, zorder=1))
            fill = "none"
        s.sh.ax.add_patch(patches.Polygon(q, closed=True, fc=fill, ec=INK, lw=w * 2.835, zorder=1.2))

    def box(s, u0, v0, u1, v1, kind, w=0.25, **kw):
        s.poly([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], kind, w, **kw)

    def line(s, *pts, w=0.35, c=INK):
        s.sh.pl([s.P(*p) for p in pts], w=w, c=c)

    def thin(s, pts):
        s.lines.append(dict(shape=LineString(pts)))

    def membrane(s, *pts):
        s.thin(pts)
        s.line(*pts, w=1.0, c="#111111")

    def flashing(s, *pts):
        s.thin(pts)
        s.line(*pts, w=0.6, c="#7a3f12")

    def mesh(s, a, b, n=24):
        """Insect or termite mesh: a fine saw line"""
        s.thin((a, b))
        pts = []
        for k in range(n + 1):
            u, v = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            off = 4 if k % 2 else -4
            pts.append((u + off, v) if abs(b[1] - a[1]) > abs(b[0] - a[0]) else (u, v + off))
        s.line(*pts, w=0.2)

    def screw(s, a, b, head=9):
        """A screw, bolt or anchor from its head at a to its point at b"""
        s.line(a, b, w=0.55, c="#333a40")
        du, dv = b[0] - a[0], b[1] - a[1]
        n = max((du * du + dv * dv) ** 0.5, 1e-9)
        s.line((a[0] - dv / n * head, a[1] + du / n * head), (a[0] + dv / n * head, a[1] - du / n * head), w=0.9, c="#333a40")

    def flow(s, *pts):
        """Where the water goes"""
        s.line(*pts[:-1], w=0.5, c=BLUE) if len(pts) > 2 else None
        a, b = s.P(*pts[-2]), s.P(*pts[-1])
        du, dv = b[0] - a[0], b[1] - a[1]
        n = max((du * du + dv * dv) ** 0.5, 1e-9)
        du, dv = du / n, dv / n
        base = (b[0] - 2.6 * du, b[1] - 2.6 * dv)
        s.sh.line(*a, *base, w=0.5, c=BLUE)
        head = [b, (base[0] - 1.0 * dv, base[1] + 1.0 * du), (base[0] + 1.0 * dv, base[1] - 1.0 * du)]
        s.sh.ax.add_patch(patches.Polygon(head, closed=True, fc=BLUE, ec="none", zorder=3))

    def cut_line(s, u0, u1, v):
        """A break: the drawing leaves out what lies between"""
        m = (u0 + u1) / 2
        s.line((u0, v), (m - 20, v), (m - 8, v + 24), (m + 8, v - 24), (m + 20, v), (u1, v), w=0.18)

    def say(s, u, v, text, c="#444444", ha="center", h=BODY):
        s.sh.text(*s.P(u, v), text, h, c=c, ha=ha, bg=True)

    def key(s, n, at, ball):
        """The number of a layer in a ring, with a line to what it names"""
        s.keys.append((n, at))
        a, b = s.P(*at), s.P(*ball)
        far = max(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5, 1e-9)
        k = max(0.0, (far - 3.1) / far)
        s.sh.line(*a, a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, w=0.18)
        s.sh.circ(*a, 0.55, fill=INK, w=0.05)
        s.sh.ax.add_patch(patches.Circle(b, 3.0, fc="white", ec=INK, lw=0.6, zorder=4))
        s.sh.ax.text(*b, str(n), fontsize=BODY * 2.45, ha="center", va="center", zorder=5)


# ---- the sheet: two details side by side, each its drawing above and its layers below
DRAW_LOW = 126  # the drawing stands between here and the title, 144 mm high and 194 wide


def words(sh, x, title, scale, layers, water, fixing, keep, beside=False):
    sh.text(x, 279, title, 4.2, bold=True)
    sh.text(x, 273.5, f"Scale 1:{scale} at A3. Built in the order of the numbers.", BODY, c="#555555")
    y = DRAW_LOW - 4
    if beside:  # the only detail of its sheet: the list stands beside the drawing
        x, y = x + 208, 262
    for n, t in enumerate(layers, 1):
        for j, line in enumerate(textwrap.wrap(t, 112 if beside else 122)):
            sh.text(x, y, f"{n}." if j == 0 else "", BODY, bold=True)
            sh.text(x + 8, y, line, BODY)
            y -= 4.15
    for head, t in (("Water", water), ("Fixing", fixing), ("Insects, salt, termites", keep)):
        y -= 1.2
        lines = textwrap.wrap(f"{head}: {t}", 116 if beside else 130)
        for j, line in enumerate(lines):
            sh.text(x, y, line, BODY, bold=False)
            y -= 4.15


def mm(x):
    return f"{x * 1000:.0f}"


# ---- the joints
def louvre(j):
    """Louvre window with sashes and fly screen: a section through sill and head, outside at the left"""
    wall = P.STONE * 1000
    j.box(0, 0, wall, 200, "block", base=True)
    j.screw((100, 0), (100, 185), 0)
    j.box(0, 430, wall, 600, "concrete", base=True)
    j.line((14, 430), (14, 441), (28, 441), (28, 430), w=0.3)
    j.poly([(0, 196), (178, 214), (178, 200), (0, 184)], "screed")
    j.flashing((-28, 172), (-28, 184), (0, 198), (172, 217), (172, 242))
    j.poly([(1, 196.1), (61, 202.2), (61, 252), (1, 252)], "timber")
    j.box(1, 380, 61, 430, "timber")
    for v in (262, 318, 346):
        j.poly([(3, v), (59, v + 26), (59, v + 33), (3, v + 7)], "timber", 0.2, held="pivots in the jambs")
    for u0, lift in ((62, 0), (88, 0)):
        j.box(u0, 222 + lift, u0 + 24, 257, "timber", 0.2, held="tracks in the jambs")
        j.box(u0 + 9, 257, u0 + 15, 300, "glass", 0.15)
        j.box(u0, 378, u0 + 24, 412, "timber", 0.2, held="tracks in the jambs")
        j.box(u0 + 9, 340, u0 + 15, 378, "glass", 0.15)
    j.box(61, 208, 112, 222, "board")
    j.box(61, 412, 112, 430, "board")
    for v0, v1 in ((214, 244), (400, 428)):
        j.box(148, v0, 170, v1, "steel", 0.15, held="hinged on the jamb")
    j.mesh((159, 244), (159, 400))
    j.box(170, 204, 198, 214, "board", held="blind bracket on the jamb")
    j.box(176, 214, 190, 244, "plain")
    j.screw((31, 405), (31, 480), 10)
    j.cut_line(-20, 230, 322)
    j.flow((-2, 330), (-14, 270), (-28, 140))
    j.water("sill flashing", (172, 242), (172, 217), (0, 198), (-28, 184))
    j.water("sill bed", (178, 214), (0, 196), fall=10)
    j.say(-150, 300, "outside")
    j.say(330, 300, "room")
    j.key(1, (40, 80), (-110, 80))
    j.key(2, (20, 190), (-110, 140))
    j.key(3, (-28, 176), (-110, 205))
    j.key(4, (20, 235), (-110, 250))
    j.key(5, (30, 333), (-110, 380))
    j.key(6, (74, 245), (290, 245))
    j.key(7, (159, 232), (290, 195))
    j.key(8, (183, 240), (290, 135))
    j.key(9, (100, 500), (290, 500))
    j.key(10, (21, 434), (-110, 450))


LOUVRE = (
    "Louvre window with sliding sashes and fly screen",
    5,
    [
        f"* Block wall {mm(P.STONE)} mm, cores grouted, N12 bar at each jamb; bagged and limewashed outside and in.",
        "Sill bed of mortar, falling 1:10 outwards.",
        "Sill flashing of 316 steel or EPDM, turned up 25 behind the frame and at both ends, drip 28 mm clear of the render.",
        "* Frame of hardwood 50 x 60, set 1 mm behind the face, on the flashing; sealant on a backing rod at jambs and head only.",
        "* Blades of hardwood or aluminium, turned by one winder inside.",
        "* Two sashes, frames 35 x 24, 6 mm glass, sliding past each other on two tracks behind the blades.",
        "* Fly screen, frame 22 mm, fine mesh of 316 wire, hinged so that one reaches the sashes; brush seal all round.",
        "Linen blind drawn up from below (in the model in bedrooms), 14 mm head rail.",
        "Lintel or bond beam of reinforced concrete over the opening, size by the engineer.",
        "Drip groove 14 x 10 under the head, so that rain falls before it reaches the frame.",
    ],
    "runs off the blades, then off the flashing clear of the wall. What the sashes let by lands on the flashing and runs out.",
    "frame to block with 10 g screws of 316 steel, 65 mm into plugs, at the jambs and head at 300 centres, none down through the sill flashing; blades and screen by their maker for wind region C.",
    "screen closes the whole opening; all metal 316; no timber touches the ground; hardwood of durability class 1 or 2.",
)


def threshold(j):
    """Threshold of a glass door with a channel drain before it, outside at the left. Membrane and paving fall away from the house"""
    lip = P.LIP * 1000
    j.poly([(0, -270), (640, -270), (640, -100), (340, -100), (340, -131), (0, -137)], "concrete", base=True)
    j.poly([(0, -137), (340, -131), (340, -108), (240, -108), (240, -35), (0, -38)], "screed")
    j.poly([(0, -38), (240, -35), (240, -lip), (0, -lip - 3)], "stone", bedded=(0, 240))
    j.box(240, -108, 340, -22, "plain", drain=True)
    j.box(254, -100, 326, -22, "water", 0.15)
    for k in range(6):
        j.box(243 + 17 * k, -22, 254 + 17 * k, -lip, "steel", 0.1)
    j.box(340, -100, 470, -52, "screed")
    j.box(345, -52, 460, 0, "steel")
    for u0 in (357, 415):
        j.box(u0 + 10, 0, u0 + 24, 4, "seal", 0.1)
        j.box(u0, 4, u0 + 34, 78, "timber")
        j.box(u0 + 12, 78, u0 + 22, 230, "glass", 0.15)
    j.box(470, -100, 640, -40, "screed")
    j.box(470, -40, 640, 0, "stone", bedded=(470, 640))
    j.box(480, 0, 505, 8, "steel", 0.1)
    j.membrane((640, -100), (338, -100))
    j.membrane((338, -6), (338, -131), (0, -137))
    j.flashing((345, -26), (340, -26), (332, -40))
    j.screw((377, -12), (377, -90), 7)
    j.screw((440, -12), (440, -90), 7)
    j.flow((200, 4), (60, 1))
    j.flow((320, -127), (60, -131))
    j.water("paving", (240, -lip), (0, -lip - 3), fall=80)
    j.water("membrane to the terrace drain", (338, -6), (338, -131), (0, -137))
    j.cut_line(330, 500, 235)
    j.say(60, 190, "terrace")
    j.say(590, 190, "room")
    j.say(10, -190, "to the terrace drain", ha="left")
    j.key(1, (80, -200), (80, -330))
    j.key(2, (170, -134), (170, -330))
    j.key(3, (290, -105), (290, -330))
    j.key(4, (120, -70), (40, 80))
    j.key(5, (100, -18), (120, 80))
    j.key(6, (260, -10), (220, 80))
    j.key(7, (460, -30), (560, -330))
    j.key(8, (391, 40), (300, 160))
    j.key(9, (560, -15), (580, 80))
    j.key(10, (495, 4), (520, 160))


THRESHOLD = (
    "Threshold of a glass door, with channel drain",
    5,
    [
        "* Suspended slab of reinforced concrete, stepped down at the door and cast to fall away from the house outside.",
        "Waterproof membrane on the slab, up behind the track, falling 1:80 or more to the terrace drain at the slab edge; it runs on under the channel.",
        "* Channel drain 100 wide at the door, standing on a bed of drainage mortar over the membrane, falling 1:100 to its own outlet.",
        "Screed, or drainage mortar under the channel, on the membrane; porous enough to let water through to it.",
        f"* Stone paving of the terrace, 30 mm, {P.LIP * 1000:.0f} mm below the room floor, falling 1:80 away from the door.",
        "* Grate of stone or 316 bars, lifts out for cleaning.",
        "Sill of anodised or 316 track, 115 x 52, bedded solid, its top flush with the floor, weep slots every 600 into the channel, flashing lip over them.",
        "* Sliding panels in timber frames, laminated safety glass rated for region C; brush and bulb seals.",
        "* Floor of the room: tile or stone 10 to 30 mm on screed.",
        "Flush rail of the pleated fly screen.",
    ],
    "rain on the terrace runs away from the door. The channel takes what the wind blows against the glass and what the track lets out by its weep slots. What soaks through paving and screed runs on the membrane, under the channel, to the terrace drain.",
    "track to slab with 316 screws of 8 x 90 at 400 centres through sealant; frames and glass by their maker for the pressure of region C and water entry.",
    "screen runs in its own rail; 316 or marine aluminium only; aluminium never touches bare steel or wet concrete (isolating tape).",
)


def wet_ground(j):
    """Wet room on the ground floor: wall with the shower at the right, floor falling to a line of grate at the wall"""
    t = P.T * 1000
    j.box(0, -60, 10, 360, "board")
    j.box(10, -70, t - 10, -25, "timber", name="bottom plate")
    j.box(t - 10, -60, t, 360, "board")
    j.thin(((12, -25), (12, 360)))
    j.sh.line(*j.P(12, -25), *j.P(12, 360), w=0.15)
    j.box(-40, -240, 560, -70, "concrete", base=True)
    j.box(t, 8, t + 14, 360, "tile")
    j.box(128, -70, 202, -18, "plain", drain=True)
    j.box(133, -18, 207, -6, "steel", 0.15, drain=True)
    j.poly([(202, -70), (560, -70), (560, -22), (215, -44), (202, -60)], "screed", 0.1)
    j.poly([(207, -44), (560, -22), (560, -10), (207, -16)], "screed")
    j.poly([(207, -16), (560, -10), (560, 0), (207, -6)], "tile", name="floor tiles", bedded=(207, 560))
    j.membrane((t + 2, 300), (t + 2, -52), (125, -64), (205, -60), (215, -44), (560, -22))
    j.box(145, -295, 225, -70, "plain", drain=True)
    j.box(120, -76, 128, -64, "steel", 0.15)
    j.box(t, -2, t + 16, 10, "seal", 0.1)
    j.screw((55, -25), (55, -150), 9)
    j.cut_line(-20, 160, 355)
    j.flow((470, 14), (240, 2))
    j.flow((185, -120), (185, -275))
    j.water("tiles", (560, 0), (207, -6), (170, -6), fall=60)
    j.water("membrane floor", (560, -22), (215, -44), (205, -60), (165, -62))
    j.water("membrane wall", (t + 2, 300), (t + 2, -52), (125, -64), (145, -64))
    j.say(420, 170, "shower")
    j.say(-135, 170, "next room")
    j.key(1, (400, -160), (400, -270))
    j.key(2, (55, -48), (-120, -48))
    j.key(3, (5, 120), (-120, 120))
    j.key(4, (t - 5, 330), (290, 340))
    j.key(5, (330, -56), (320, -270))
    j.key(6, (t + 2, 190), (290, 200))
    j.key(7, (165, -12), (290, 80))
    j.key(8, (200, -200), (80, -270))
    j.key(9, (520, -4), (520, 80))
    j.key(10, (t + 9, 270), (290, 270))
    j.key(11, (t + 8, 5), (290, 135))


WET = (
    "Wet room on the ground floor: fall, grate, membrane",
    5,
    [
        "* Suspended slab, its top 70 mm below the finished floor of the room.",
        "Bottom plate of the stud wall, treated H2, on a damp-proof strip.",
        f"* Stud wall {mm(P.T)} mm: 90 mm studs, 10 mm board each side.",
        "Moisture-resistant board or 6 mm fibre cement on the wet side, joints taped.",
        "Screed bed on the slab, shaping the fall under the membrane.",
        "Membrane (liquid, two coats, with reinforcing tape in the corners) on the floor, up the walls to 2100 in the shower and 150 elsewhere.",
        "Line of grate at the wall, 70 wide, over a channel that drains to the waste.",
        "* Waste pipe 80 mm with puddle flange clamped to the membrane, trap below, reached from under the slab.",
        "* Floor tiles with slip resistance for bare wet feet, falling 1:60 to the grate.",
        "Wall tiles on flexible adhesive.",
        "Flexible sealant at every change of plane, not grout.",
    ],
    "falls over the tiles into the grate; what passes the grout runs on the membrane into the same waste through the flange.",
    "plate to slab with 316 screw anchors M8 at 600; studs and boards by the maker's table; grate frame bedded in epoxy.",
    "epoxy or sealed grout against mould; termites meet a concrete slab with sealed collars round every pipe (see detail 11).",
)


def wet_upper(j):
    """Upper bath on the timber floor: a tray and membrane under tiles"""
    j.box(0, -55, 10, 300, "board")
    j.box(10, -55, 100, -10, "timber", name="bottom plate")
    j.box(100, -55, 110, 300, "board")
    for u0, u1 in ((-30, 15), (280, 325), (560, 605)):
        j.box(u0, -296, u1, -80, "timber", base=True)
    j.box(-30, -80, 620, -61, "board")
    j.box(-30, -61, 620, -55, "board")
    j.box(128, -55, 215, -23, "plain", drain=True)
    j.box(133, -23, 215, -11, "steel", 0.15, drain=True)
    j.poly([(215, -55), (620, -55), (620, -12), (215, -19)], "screed")
    j.poly([(215, -19), (620, -12), (620, -2), (215, -9)], "tile", name="floor tiles", bedded=(215, 620))
    j.box(110, -55, 126, 300, "tile")
    j.membrane((113, 140), (113, -46), (128, -52), (175, -53))
    j.membrane((175, -53), (205, -50), (215, -19), (620, -12))
    j.box(145, -300, 205, -55, "plain", drain=True)
    j.box(205, -61, 225, -55, "steel", 0.15)
    j.box(-30, -310, 620, -296, "board")
    j.mesh((-20, -240), (270, -240), 30)
    j.screw((470, -61), (470, -140), 7)
    j.screw((55, -10), (55, -75), 9)
    j.box(110, -2, 126, 10, "seal", 0.1)
    j.cut_line(-20, 180, 295)
    j.flow((480, 14), (240, -1))
    j.flow((175, -100), (175, -280))
    j.water("tiles", (620, -2), (215, -9), (175, -11), fall=60)
    j.water("membrane floor", (620, -12), (215, -19), (205, -50), (175, -53))
    j.water("membrane wall", (113, 140), (113, -46), (128, -52), (175, -53))
    j.say(430, 180, "upper bath")
    j.say(-150, 180, "stair side")
    j.key(1, (300, -200), (370, -360))
    j.key(2, (450, -70), (460, -360))
    j.key(3, (540, -58), (550, -360))
    j.key(4, (520, -40), (700, -60))
    j.key(5, (400, -16), (700, 40))
    j.key(6, (118, 90), (300, 120))
    j.key(7, (165, -17), (300, 60))
    j.key(8, (175, -200), (80, -360))
    j.key(9, (500, -5), (700, 140))
    j.key(10, (60, -240), (-130, -240))
    j.key(11, (300, -303), (260, -360))


WET_UP = (
    "Upper bath: a tray on the timber floor",
    5,
    [
        f"* Floor joists of LVL at the upper room, floor zone 280 mm (top of floor {P.U:+.2f}).",
        "Structural plywood 19 mm, glued and screwed to the joists.",
        "Fibre-cement underlay 6 mm, screwed at 200, joints taped.",
        "Mortar bed 20 to 45 mm, falling 1:60 to the grate.",
        "* Membrane on the bed, turned up 100 mm at all walls (150 at the door and in the shower), shower walls to 2100.",
        "Wall tiles on moisture-resistant board.",
        "Line of grate at the wall.",
        "* Waste 80 mm with puddle flange; trap between the joists, reached by a hatch in the ceiling below.",
        "* Floor tiles with slip resistance.",
        "Insulation between the joists against noise to the room below.",
        "* Flat ceiling of the kitchen below, hung under the joists.",
    ],
    "to the grate; the membrane is a tray that holds a leak until it reaches the waste. A flood test of 24 hours before tiling.",
    "ply to joists with 10 g x 50 screws at 150 on edges; studs to floor with 14 g screws into joists at 450.",
    "LVL treated H2 against termites and borers; all screws in wet zones 316.",
)


def balcony(j):
    """Balcony: open boards over a membrane tray that falls away from the door, which is at the right, to the open sea edge"""
    j.box(-20, -280, 640, -115, "timber", base=True)
    j.box(640, -280, 760, -19, "timber", base=True)
    j.poly([(0, -115), (640, -115), (640, -93), (0, -101)], "board")
    j.box(-20, -115, 0, -60, "timber")
    j.box(-75, -97, 0, -76, "steel", 0.2, name="spout", drain=True)
    j.box(6, -200, 70, -100, "steel", drain=True)
    j.box(20, -360, 56, -200, "plain", drain=True)
    j.membrane((-20, -108), (-20, -60), (0, -60), (0, -101))
    j.membrane((0, -101), (640, -93), (652, -88), (652, 45), (668, 50))
    j.flashing((-20, -108), (-34, -118), (-34, -140))
    for u in (130, 360, 600):
        j.box(u - 25, -101, u + 25, -72, "steel", 0.15)
    j.box(4, -72, 646, -47, "timber", 0.2, name="batten")
    for k in range(7):
        j.box(4 + 92 * k, -47, 94 + 92 * k, -25, "timber", 0.2)
    j.box(650, -19, 760, 0, "board")
    j.box(656, 0, 752, 52, "steel", name="door sill")
    for u in (668, 715):
        j.box(u, 52, u + 30, 130, "timber")
        j.box(u + 10, 130, u + 20, 300, "glass", 0.15)
    j.box(195, -96, 285, -25, "timber", 0.2, name="packer")
    j.box(200, -25, 280, -17, "steel", 0.15)
    j.box(218, -17, 262, 420, "timber")
    j.screw((225, -6), (225, -200), 10)
    j.screw((258, -6), (258, -200), 10)
    j.cut_line(190, 300, 390)
    j.cut_line(655, 770, 290)
    j.flow((520, -90), (80, -95))
    j.flow((38, -220), (38, -350))
    j.flow((-60, -87), (-150, -130))
    j.water("membrane tray", (668, 50), (652, 45), (652, -88), (640, -93), (38, -100.5), fall=80)
    j.claim("the spout lies above the door sill: it would not warn before water stands at the door", C.below("spout", "door sill"))
    j.say(440, 250, "balcony")
    j.say(880, 250, "upper room")
    j.say(-330, -40, "spouts clear,\nwhere it is seen")
    j.key(1, (400, -200), (400, -380))
    j.key(2, (500, -102), (520, -380))
    j.key(3, (300, -97), (290, -380))
    j.key(4, (30, -150), (-100, -240))
    j.key(5, (-45, -86), (-160, 60))
    j.key(6, (360, -85), (370, 120))
    j.key(7, (450, -36), (480, 120))
    j.key(8, (652, 20), (560, 60))
    j.key(9, (690, 30), (860, 30))
    j.key(10, (685, 90), (860, 110))
    j.key(11, (240, 100), (100, 100))


BALCONY = (
    "Balcony: membrane tray under open boards",
    10,
    [
        "* Joists and floor of the balcony, hardwood or LVL.",
        "Structural plywood 19 mm on firrings that give the fall.",
        "* Membrane tray, falling 1:80 away from the door to the sea edge, up over a kerb there and dressed to a drip.",
        "* Outlet of brass 100 mm at the low sea corner, with leaf guard, into the downpipe.",
        "* Overflow spout 80 x 20 through the kerb at the sea edge, just above the low point and far below the door sill: if the outlet blocks, water spouts out where it is seen.",
        "Adjustable pads on a protection mat: nothing is screwed through the membrane here.",
        "Battens and open boards 90 x 22 with 4 mm gaps, lifted to sweep below.",
        "Membrane turned up 150 mm under the sill and lapped behind the wall wrap.",
        "Sill track on a sill bed, weep slots over the tray.",
        "* Sliding glass panels rated for region C.",
        "* Post of the rail, on a base plate and a hardwood packer through to the joist, the boards cut round it; a collar of membrane bonded round its bolts.",
    ],
    "falls through the boards onto the tray and runs away from the door to the outlet at the sea edge; if that blocks, out of the spout long before it reaches the sill.",
    "plywood with 316 screws; rail posts with two M12 through bolts in 316 into solid blocking, load by the engineer.",
    "boards and joists of durability class 1; a mesh guard at the outlet keeps frogs and leaves out; all metal 316.",
)


def eave(j):
    """Eave with gutter and tie-down on the block wall of the suites, where the ceiling is flat: a truss heel. Outside at the left"""
    wall = P.STONE * 1000
    over = (P.W0 - P.GUTTER) * 1000
    cw, ch = (q * 1000 for q in S.RAFTER["truss"])
    bw, bh = (q * 1000 for q in S.BATTEN)
    u0 = 55  # the outer face of the wall plate
    under = lambda u: 45 + P.SLOPE * (u - u0)  # underside of the top chord
    top = lambda u: under(u) + ch + bh
    ua, ub = -over + 40, 620
    heel = u0 + ch / P.SLOPE
    j.box(0, -700, wall, -200, "block", base=True)
    j.box(0, -200, wall, 0, "concrete")
    j.box(u0, 0, u0 + 90, 45, "timber", name="wall plate")
    j.poly([(u0, 45), (640, 45), (640, 45 + ch), (heel, 45 + ch)], "timber", name="truss bottom chord")
    j.poly([(ua, under(ua)), (ub, under(ub)), (ub, under(ub) + ch), (ua, under(ua) + ch)], "timber", name="truss top chord")
    for u in (ua + 20, 260, 560):
        j.poly([(u, under(u) + ch), (u + bw, under(u + bw) + ch), (u + bw, top(u + bw)), (u, top(u))], "timber", 0.2)
    j.membrane((ua - 45, top(ua - 45)), (ub, top(ub)))
    j.poly([(ua - 60, top(ua - 60)), (ub, top(ub)), (ub, top(ub) + 12), (ua - 60, top(ua - 60) + 12)], "steel", 0.15, name="roof sheet")
    for u in (ua + 55, 295, 595):
        j.screw((u, top(u) + 47), (u, top(u) - 45), 12)
    j.line((40, -90), (40, under(40) + ch + 4), (170, under(170) + ch + 4), (172, -90), w=0.8, c="#333a40")
    j.thin(((40, -90), (40, under(40) + ch + 4), (170, under(170) + ch + 4), (172, -90)))
    j.screw((132, 58), (132, -120), 11)
    j.screw((85, -15), (85, -690), 14)
    base = under(ua) - 10
    j.box(ua - 20, base - 40, ua, base + ch + 10, "board", name="fascia", lining=True)
    j.line((ua - 20, base + 40), (ua - 140, base + 40), (ua - 140, base - 60), (ua - 20, base - 60), (ua - 20, base), w=0.7)
    j.thin(((ua - 20, base + 40), (ua - 140, base + 40), (ua - 140, base - 60), (ua - 20, base - 60), (ua - 20, base)))
    j.box(ua - 138, base - 58, ua - 22, base - 25, "water", 0.1)
    j.mesh((ua - 140, base + 48), (ua - 20, base + 48), 18)
    j.poly([(0, -20), (ua, base - 40), (ua, base - 48), (0, -28)], "board", name="soffit", lining=True)
    j.mesh((ua + 40, base - 30), (ua + 140, base - 22), 12)
    j.box(wall, 35, 640, 45, "board", name="ceiling", lining=True)
    j.poly([(320, 45 + ch), (640, 45 + ch), (640, 240), (540, 240)], "insulation", 0.15)
    j.cut_line(-20, 230, -640)
    j.flow((330, top(330) + 70), (ua - 30, top(ua - 30) + 48))
    j.flow((ua - 80, base - 70), (ua - 80, base - 200))
    j.water("roof sheet", (ub, top(ub) + 12), (ua - 60, top(ua - 60) + 12))
    j.water("foil under the roof", (ub, top(ub)), (ua - 45, top(ua - 45)))
    j.say(-420, -400, "outside")
    j.say(440, -250, "room")
    j.key(1, (50, -420), (-170, -420))
    j.key(2, (150, -150), (330, -200))
    j.key(3, (85, -330), (330, -330))
    j.key(4, (80, 20), (-150, -190))
    j.key(5, (450, 90), (640, -80))
    j.key(6, (40, 40), (-250, -20))
    j.key(7, (285, under(285) + ch + 18), (100, 420))
    j.key(8, (380, top(380) + 1), (270, 470))
    j.key(9, (500, top(500) + 8), (430, 500))
    j.key(10, (ua - 140, base - 10), (-330, -280))
    j.key(11, (ua - 20, base + 60), (-480, 90))
    j.key(12, (560, 200), (620, 120))


EAVE = (
    "Eave, gutter and tie-down: a truss on its wall plate",
    10,
    [
        f"* Block wall {mm(P.STONE)} mm, cores grouted.",
        "* Bond beam of reinforced concrete 190 x 190 on top of the wall.",
        "* Tie-down: M12 rod or N12 bar from slab to bond beam in a grouted core, at 1800 centres at most.",
        "Wall plate 90 x 45 treated timber on a damp-proof strip, M12 anchors into the bond beam at 900 at most.",
        f"* Truss {S.RAFTER['truss'][0] * 1000:.0f} x {S.RAFTER['truss'][1] * 1000:.0f} at {S.RAFTER_S * 1000:.0f}: bottom chord seated flat on the plate, top chord bearing on it, nail plates both sides of the heel. Where the roof is open below, a rafter {S.RAFTER['exposed'][0] * 1000:.0f} x {S.RAFTER['exposed'][1] * 1000:.0f} ({S.RAFTER['exposed deep'][1] * 1000:.0f} over 4 m span), birdsmouthed onto the same plate.",
        "* Strap of 316 steel 40 x 2 over each truss or rafter, both legs anchored in the bond beam.",
        f"* Battens {S.BATTEN[0] * 1000:.0f} x {S.BATTEN[1] * 1000:.0f} at {S.BATTEN_S * 1000:.0f} centres.",
        "Breathable reflective foil on safety mesh, lapped 150, carried down into the gutter.",
        f"* Matte standing-seam steel roof, slope {P.SLOPE:.2f}, hidden clips or crest-fixed with cyclone washers.",
        "* Gutter with leaf guard on brackets at 600; downpipe.",
        f"Fascia board and soffit lining ({(P.W0 - P.GUTTER) * 1000:.0f} mm eave) with a vent strip backed by fine mesh.",
        "* Ceiling board with R2.5 insulation or more, kept 25 mm clear of the top chord and foil at the eave.",
    ],
    "off the steel into the gutter and by downpipe to the tank; condensation on the foil runs down into the same gutter.",
    "roof to battens with 14 g screws of the maker's table for region C; battens to chords two 14 g x 100 screws; strap ends by the maker's nail pattern. The engineer of the structure confirms plate, anchors and straps.",
    "vent mesh keeps wasps, birds and embers out; straps and screws 316 near the sea; timber treated H2, the plate kept off the concrete by its strip.",
)


def pool_glass(j):
    """Glass of the pool in its sunk channel; the pool at the left"""
    j.box(-60, -350, 280, -130, "concrete", base=True)
    j.box(-200, -130, -30, -40, "screed")
    j.box(-200, -40, -30, 0, "stone")
    j.box(30, -130, 220, -40, "screed")
    j.box(30, -40, 220, 0, "stone")
    for u0, u1, v0, v1 in ((-30, -8, -120, 0), (8, 30, -120, 0), (-8, 8, -120, -100)):
        j.box(u0, v0, u1, v1, "steel", 0.15)
    j.box(-36, -130, 36, -120, "screed", 0.1)
    j.box(-6, -100, 6, 230, "glass", 0.2)
    j.box(-8, -30, -6, -0, "seal", 0.1)
    j.box(6, -30, 8, -0, "seal", 0.1)
    j.box(-8, -100, 8, -96, "seal", 0.1)
    j.box(-3, -350, 3, -120, "plain", 0.15, drain=True)
    j.box(-70, -440, 70, -350, "gravel", 0.15, drain=True)
    j.screw((-19, -108), (-19, -230), 8)
    j.screw((19, -108), (19, -230), 8)
    j.cut_line(-30, 30, 215)
    j.flow((-120, 14), (-20, 6))
    j.flow((0, -125), (0, -390))
    j.water("weep through channel and beam", (3, -120), (3, -350))
    j.say(-160, 190, "pool side")
    j.say(160, 190, "outside")
    j.key(1, (150, -250), (320, -250))
    j.key(2, (19, -70), (200, 100))
    j.key(3, (0, -110), (-200, -200))
    j.key(4, (5, -98), (200, 40))
    j.key(5, (0, 150), (200, 150))
    j.key(6, (-7, -15), (-150, 90))
    j.key(7, (-120, -20), (-240, -70))
    j.key(8, (0, -250), (-200, -280))
    j.key(9, (40, -400), (200, -400))


POOL_GLASS = (
    "Glass of the pool in a sunk channel",
    5,
    [
        "* Footing beam of reinforced concrete on short piles, 40 MPa, 45 mm cover, with a rebate for the channel.",
        "* Channel of duplex 2205 or 316 steel, 60 x 120, set level on grout; no foot shows above the paving.",
        "Drain holes 20 mm through the bed of the channel at 500 centres.",
        "Setting blocks of EPDM under the glass.",
        "* Toughened laminated glass 12 mm, standing 100 mm deep in the channel, 1200 above the ground on both sides.",
        "Wedges that hold each pane, with a gasket flush at the top; gaps between panes under 100 mm (35 drawn).",
        "Granite strip and paving laid flush with the channel, movement joint 5 mm each side.",
        "Weep pipe from each drain hole through the beam.",
        "Gravel pocket under the beam that takes the water away from the footing.",
    ],
    "rain and splash run down the channel, out of the holes and into gravel: the channel never holds water. Brush it out at every pool service.",
    "channel to beam with M12 bolts or chemical anchors of 316, at the maker's spacing for barrier load and region C wind; the maker certifies the whole barrier.",
    "chlorine and salt: 2205 or 316 only, washed down; no contact with plain steel; no timber in this joint.",
)


def coping(j):
    """Coping of the swimming pool; water at the right. The movement joint stands over the gap between deck slab and shell"""
    water = -80
    j.box(0, -520, 200, -60, "concrete", base=True, name="shell")
    j.thin(((200, -60), (200, -520)))
    j.membrane((200, -60), (200, -520))
    j.box(200, -520, 215, -40, "tile")
    j.box(0, -60, 200, -40, "screed")
    j.poly([(0, -40), (235, -40), (235, -3), (0, 0)], "stone", name="coping", bedded=(0, 215))
    j.box(-360, -130, -12, -60, "concrete", base=True, name="deck slab")
    j.box(-12, -130, 0, -60, "plain")
    j.poly([(-360, -60), (-12, -60), (-12, -30), (-360, -33)], "screed")
    j.poly([(-360, -33), (-12, -30), (-12, 0), (-360, -4)], "stone", bedded=(-360, -12))
    j.box(-12, -60, 0, 0, "seal", 0.1, name="movement joint")
    j.box(215, -520, 420, water, "water", 0.1)
    j.screw((40, -80), (40, -250), 0)
    j.screw((150, -80), (150, -250), 0)
    j.cut_line(-20, 230, -500)
    j.flow((-60, 14), (-300, 8))
    j.water("deck paving", (-12, 0), (-360, -4), fall=100)
    j.water("top of the coping", (0, 0), (235, -3), fall=80)
    j.claim("the movement joint is not over the gap between deck slab and shell: the paving will crack", C.over_the_gap("movement joint", "deck slab", "shell"))
    j.say(330, 80, "pool")
    j.say(-260, 80, "deck")
    j.key(1, (100, -300), (-120, -300))
    j.key(2, (200, -200), (-120, -220))
    j.key(3, (209, -140), (330, -140))
    j.key(4, (100, -50), (60, 90))
    j.key(5, (60, -18), (-20, 90))
    j.key(6, (-6, -20), (-150, 90))
    j.key(7, (-280, -16), (-320, -220))
    j.key(8, (300, water), (330, 0))


COPING = (
    "Coping of the swimming pool",
    5,
    [
        "* Shell of reinforced concrete 200 mm, 40 MPa, sprayed or poured in one piece, stainless or well covered bars.",
        "Waterproof render with a crystalline additive on the inner face, cured wet for 7 days.",
        "* Glass mosaic on flexible adhesive, epoxy grout.",
        "Mortar bed 20 mm on the top of the shell, keyed and primed.",
        "* Coping of honed granite 40 mm, wholly on the shell, its top falling 1:80 to the pool, rounded nose 20 mm over the water face.",
        "Movement joint 12 mm between coping and deck, right over the gap between deck slab and shell: soft filler below, marine sealant on top.",
        "* Deck paving on its own slab, falling 1:100 away from the pool.",
        "* Water 80 mm below the coping, held there by the skimmer.",
    ],
    "rain on the deck runs away from the pool to the garden drain; splash on the coping runs back over its nose.",
    "coping bedded full, no voids; pins of 316 in the joints where the stone overhangs, at the mason's spacing.",
    "salt and chlorine: seal the granite, rinse it; bars at 45 mm cover or stainless; no organic filler in any joint.",
)


def stream(j):
    """Bank of the stream and pond with its liner; water at the right, its surface at 0"""
    deep = P.DEEP_STREAM * 1000
    j.poly([(-500, -800), (-90, -800), (-90, -600), (0, 100), (-5, 140), (-60, 140), (-500, 75)], "soil", name="bank soil", base=True)
    j.poly([(-90, -800), (700, -800), (700, -640), (205, -640), (205, -590), (135, -590), (135, 100), (0, 100), (-90, -600)], "concrete", base=True)
    j.membrane((700, -640), (205, -640), (205, -590), (135, -590), (135, 100), (8, 100))
    geo = ((700, -630), (215, -630), (215, -580), (145, -580), (145, -20))
    j.thin(geo)
    j.line(*geo, w=0.2, c="#7a3f12")
    j.poly([(0, 100), (125, 100), (125, 135), (-5, 135)], "screed", 0.15)
    j.poly([(-45, 135), (155, 135), (140, 215), (-20, 205)], "stone", name="top stone")
    j.box(220, -640, 300, -430, "stone", name="shelf stone")
    j.poly([(150, -430), (260, -430), (235, 105), (160, 125)], "stone", name="bank stone")
    j.box(300, -640, 700, -600, "gravel", 0.1)
    j.box(145, -590, 220, -430, "gravel", 0.1)
    j.line((145, 0), (700, 0), w=0.5, c=BLUE)
    j.box(-330, 0, -180, 101, "gravel", 0.15, drain=True)
    j.mesh((-340, 108), (-170, 108), 20)
    j.water("bank soil, away from the pond", (-60, 140), (-500, 75))
    j.claim("the soil of the bank is not above the water: the garden drains into the pond", C.higher("bank soil", 0, 80))
    j.claim("the liner does not stand 100 mm above the water", lambda q: max(v for line in q.lines for _, v in line["shape"].coords) >= 100)
    j.say(430, -250, f"water {deep:.0f} deep", c=BLUE)
    j.say(-330, 270, "planted bank")
    j.flow((-200, 190), (-430, 150))
    j.key(1, (400, -720), (400, -950))
    j.key(2, (300, -640), (540, -950))
    j.key(3, (135, -200), (330, -120))
    j.key(4, (145, -520), (330, -760))
    j.key(5, (500, -615), (660, -480))
    j.key(6, (260, -500), (660, -340))
    j.key(7, (80, 180), (330, 220))
    j.key(8, (20, 100), (-130, 260))
    j.key(9, (-260, 50), (-260, -950))
    j.key(10, (-300, -500), (-440, -500))


STREAM = (
    "Edge of the stream and pond, with liner",
    10,
    [
        "* Shell of reinforced concrete 120 to 150 mm that holds the bed and the bank.",
        "Geotextile on the shell, then EPDM liner 1.0 mm, fish safe, in one piece or with taped seams of its maker.",
        "Liner carried up the bank to 100 mm above the highest water and over the top of the shell, hidden behind the stones.",
        "Second geotextile over the liner where stones or gravel press on it.",
        "Pebbles on the bed, washed; no sharp stone on the liner.",
        "Shelf of stone for the marginal plants and as a way out for animals.",
        "* Stones at the bank: a face stone on the shelf, a top stone bedded in mortar over a protection mat.",
        "Flap of the liner lies on the top of the shell and is held by the mortar of the top stone; no soil over its end, so that it does not wick the pond dry.",
        "Gravel drain with a mesh over it, so that garden water and fertiliser do not run into the fish water.",
        "* Planting soil outside the liner, native plants.",
    ],
    "stays inside the liner. The bank stands above the water and falls away from it, and a gravel drain takes what still comes; the pond overflows at its spillway to the garden.",
    "nothing pierces the liner except flanged fittings of its maker; drains and returns are flanged through the shell and flood tested for 48 hours.",
    "no copper or zinc near the fish water; mosquitoes are eaten by the fish; lime in the mortar is cured and rinsed before fish go in.",
)


def post(j):
    """Foot of a timber post on a stainless shoe"""
    j.box(-300, -340, 300, -130, "concrete", base=True)
    j.poly([(-300, -130), (-90, -130), (-90, -30), (-300, -30)], "screed")
    j.poly([(90, -130), (300, -130), (300, -30), (90, -30)], "screed")
    j.poly([(-300, -30), (-90, -30), (-90, 0), (-300, -4)], "stone")
    j.poly([(90, -30), (300, -30), (300, -4), (90, 0)], "stone")
    j.box(-90, -130, 90, -5, "screed")
    j.box(-80, -5, 80, 5, "steel")
    j.box(-6, 5, 6, 50, "steel")
    j.box(-75, 50, 75, 60, "steel")
    j.box(-80, 60, -70, 200, "steel")
    j.box(70, 60, 80, 200, "steel")
    j.box(-70, 63, 70, 330, "timber")
    for v in (100, 165):
        j.screw((-88, v), (92, v), 14)
        j.box(80, v - 13, 90, v + 13, "steel", 0.15)  # washer and nut
    j.screw((-55, 12), (-55, -260), 12)
    j.screw((55, 12), (55, -260), 12)
    j.cut_line(-90, 90, 320)
    j.flow((-100, 14), (-260, 8))
    j.water("paving, left", (-90, 0), (-300, -4))
    j.water("paving, right", (90, 0), (300, -4))
    j.say(-220, 260, "paving falls away")
    j.key(1, (180, -250), (330, -250))
    j.key(2, (55, -220), (330, -180))
    j.key(3, (60, 0), (260, 60))
    j.key(4, (0, 30), (-180, 60))
    j.key(5, (75, 140), (220, 160))
    j.key(6, (0, 165), (-180, 165))
    j.key(7, (0, 62), (-180, 110))
    j.key(8, (30, 270), (220, 270))


POST = (
    "Foot of a timber post on its shoe",
    5,
    [
        "* Footing or pile cap of reinforced concrete.",
        "Two chemical anchors M16 in 316 steel, 200 mm deep, set with a template.",
        "Base plate 10 mm on a bed of grout that falls outwards.",
        "Stem of the shoe: the post ends 50 mm above the paving.",
        "Stirrup of 316 steel, 10 mm cheeks, welded to the stem.",
        "Two M16 through bolts in 316, head on one cheek, washer and nut on the other, tightened again after one season.",
        "End grain of the post sealed twice, with a 3 mm gap to the bed plate of the stirrup.",
        "* Post of hardwood 140 x 140, durability class 1 or 2.",
    ],
    "never stands on the end of the timber; the paving falls away from the plate.",
    "shoe, bolts and anchors are sized by the engineer for the worst uplift of region C (the calculation allows 56 kN a post).",
    "the 50 mm gap lets one see any termite gallery on the steel; 316 throughout; no plain steel against hardwood that bleeds tannin.",
)


def base(j):
    """Base of an outer wall against termites; outside at the left. Nothing covers the face from the soil to the render"""
    wall = P.STONE * 1000
    j.poly([(-440, -400), (0, -400), (0, -150), (-440, -163)], "soil", base=True)
    j.box(-200, -250, 0, -160, "gravel", 0.15)
    j.box(-150, -240, -90, -190, "plain", drain=True)
    j.box(0, -370, 350, -170, "concrete", base=True, name="ground beam")
    j.box(0, -170, 470, -20, "concrete")
    j.membrane((0, -18), (wall, -18), (wall + 4, -12), (470, -12))
    j.box(0, -16, wall, 290, "block")
    j.box(wall + 8, -12, 470, 0, "tile")
    j.box(-10, 60, 0, 290, "render")
    j.box(wall, 0, wall + 8, 290, "render")
    j.screw((100, 140), (100, -340), 10)
    j.box(395, -260, 440, -12, "plain", name="pipe", drain=True)
    j.mesh((380, -176), (455, -176), 10)
    j.line((-30, 60), (-30, -150), w=0.3, c="#c0281c")
    j.line((-45, 60), (-15, 60), w=0.3, c="#c0281c")
    j.line((-45, -150), (-15, -150), w=0.3, c="#c0281c")
    j.say(-150, -40, "210 to see", c="#c0281c")
    j.cut_line(-20, 230, 280)
    j.flow((-90, -130), (-140, -210))
    j.water("soil, away from the house", (0, -150), (-440, -163))
    j.claim("the band that shall be seen is covered: a termite gallery could pass unseen", C.bare(0, -150, 60))
    j.claim("the pipe meets the ground beam", C.apart("pipe", "ground beam"))
    j.say(-330, 190, "outside")
    j.say(380, 190, "room")
    j.key(1, (260, -300), (330, -430))
    j.key(2, (300, -90), (470, -240))
    j.key(3, (wall / 2, -18), (320, 90))
    j.key(4, (150, 190), (320, 220))
    j.key(5, (-5, 240), (-140, 240))
    j.key(6, (0, -90), (-220, 40))
    j.key(7, (-380, -250), (-380, -40))
    j.key(8, (-170, -215), (-260, -428))
    j.key(9, (385, -176), (470, -340))


BASE = (
    "Base of a wall against termites",
    5,
    [
        "* Ground beam of reinforced concrete 350 x 300 on piles.",
        "* Suspended slab, cast on the beam: the concrete itself is the barrier, its joints and cracks controlled.",
        "Damp-proof membrane under the wall, lapped with the floor, cut off flush at the face: never turned down over it.",
        f"* Block wall {mm(P.STONE)} mm on the slab, its first course grouted.",
        "Bagged render, stopped 60 mm above the floor level of the room: it never reaches the ground.",
        "Bare concrete and block from the soil up to the render, at least 75 mm, stay visible all round for the yearly inspection.",
        "Soil stays 150 mm below the floor, falling away from the house.",
        "Gravel strip with a slotted drain at the foot.",
        "Pipes pass through the slab clear of the ground beam (through a beam only in a sleeve agreed with the engineer of the structure), each with a collar of stainless mesh or graded stone.",
    ],
    "from the wall into the gravel strip and its drain, away from the footing; the membrane stops it rising into the wall.",
    "wall tied to the slab by the grouted bars of its cores; collars clamped to their pipes with 316 clips.",
    "termites must build a visible gallery over the concrete to get in; inspect every year; no timber or mulch against the wall.",
)


def apron(j):
    """Where the timber upper storey meets the lower roof; the lower roof falls to the left, the wall stands at the right"""
    cw, ch = (q * 1000 for q in S.RAFTER["truss"])
    bw, bh = (q * 1000 for q in S.BATTEN)
    under = lambda u: -200 + P.SLOPE * (u - 255)  # underside of the rafter
    top = lambda u: under(u) + ch + bh  # top of the battens
    j.box(300, -290, 312, 330, "board", name="sheathing")
    j.box(312, -290, 402, 330, "timber", base=True, name="stud")
    j.box(402, -290, 415, 330, "board")
    j.box(255, -250, 300, -60, "timber", name="ledger")
    j.poly([(-150, under(-150)), (255, under(255)), (255, under(255) + ch), (-150, under(-150) + ch)], "timber", name="lower rafter")
    j.line((150, under(150) - 3), (255, under(255) - 3), (256, under(255) + 80), w=0.8, c="#333a40")
    for u in (-100, 40, 190):
        j.poly([(u, under(u) + ch), (u + bw, under(u + bw) + ch), (u + bw, top(u + bw)), (u, top(u))], "timber", 0.2)
    j.membrane((-150, top(-150)), (296, top(296)), (298, top(296) + 100))
    j.poly([(-150, top(-150)), (286, top(286)), (286, top(286) + 8), (-150, top(-150) + 8)], "steel", 0.15, name="roof sheet")
    j.line((286, top(286) + 8), (288, top(286) + 26), w=0.9, c="#333a40")  # the stop end
    j.poly([(120, top(120) + 8), (160, top(160) + 8), (160, top(160) + 24), (120, top(120) + 24)], "seal", 0.1, name="foam closure")
    a = top(295) + 24
    j.membrane((80, top(80) + 9), (86, top(86) + 26), (295, a), (295, a + 200))
    wrap = ((298, 330), (298, a + 215), (292, a + 205), (292, a + 60))
    j.thin(wrap)
    for p, q in zip(wrap, wrap[1:]):
        j.sh.line(*j.P(*p), *j.P(*q), w=0.5, c="#7a3f12")
    j.box(285, a + 110, 300, a + 150, "timber", name="cladding batten")
    j.box(268, a + 75, 285, 330, "board", name="cladding")
    j.mesh((268, a + 72), (300, a + 72), 8)
    j.screw((255, -90), (370, -90), 10)
    j.screw((255, -215), (370, -215), 10)
    j.screw((298, a + 180), (330, a + 180), 7)
    j.cut_line(255, 420, 300)
    j.flow((200, top(200) + 70), (-90, top(-90) + 44))
    j.water("cladding and wrap onto the apron", *wrap)
    j.claim("the wall wrap does not lap down outside the upstand of the apron", C.laps("cladding and wrap onto the apron", 295, a + 200, 100))
    j.water("apron onto the roof", (295, a + 200), (295, a), (86, top(86) + 26), (80, top(80) + 9))
    j.water("roof sheet", (286, top(286) + 8), (-150, top(-150) + 8))
    j.water("foil under the roof", (298, top(296) + 100), (296, top(296)), (-150, top(-150)))
    j.claim("the apron stands less than 150 mm up the wall", lambda q: a + 200 - a >= 150)
    j.say(20, 200, "outside, over the lower roof")
    j.say(470, 120, "upper room", ha="left")
    j.key(1, (355, 60), (470, 40))
    j.key(2, (277, -180), (250, -360))
    j.key(3, (60, under(60) + 40), (-60, -360))
    j.key(4, (225, top(225) - 15), (170, -360))
    j.key(5, (-40, top(-40)), (-190, -150))
    j.key(6, (-100, top(-100) + 8), (-190, -90))
    j.key(7, (140, top(140) + 18), (0, 60))
    j.key(8, (190, top(86) + 26 + (190 - 86) * (a - top(86) - 26) / 209), (60, 120))
    j.key(9, (292, a + 68), (170, 150))
    j.key(10, (276, 250), (130, 260))


APRON = (
    "Upper wall meets the lower roof: apron and wall wrap",
    5,
    [
        "* Timber stud wall of the upper storey, braced with plywood outside.",
        f"* Ledger {S.RAFTER['exposed'][0] * 1000:.0f} x {S.RAFTER['exposed'][1] * 1000:.0f} bolted through into the studs, two M12 at each, sized by the engineer of the structure.",
        "* Rafter or truss chord of the lower roof in a 316 hanger on the ledger, its strap taking uplift.",
        f"* Battens {S.BATTEN[0] * 1000:.0f} x {S.BATTEN[1] * 1000:.0f}.",
        "Reflective foil on safety mesh, turned 100 up the wall.",
        "* Steel roof sheet, its upper end turned up (stop end) against rain driven uphill.",
        "Foam closure to the profile of the sheet, under the lower edge of the apron.",
        "Apron flashing of the same metal: 200 along the sheet, turned down to its profile, 200 up the wall; fixed through the ribs and into the studs.",
        "Wall wrap, taped, lapped 100 down over the upstand of the apron.",
        "Cladding boards on battens, their foot clear above the apron, the gap closed with mesh against insects and embers.",
    ],
    "rain on the boards drops onto the apron; what gets behind them runs down the wrap onto it. Wind that drives water up the roof meets the closure, the stop end and the 200 mm upstand.",
    "apron to ribs with sealed 316 rivets or screws at every second rib and to studs at 450; sheet by its maker's cyclone washers; ledger and hangers as structure/ says.",
    "one metal throughout (no copper or lead on the zinc-coated sheet); mesh and closure keep out wasps and birds; timber treated H2.",
)


# (drawing, scale, u0, v0: the lower left corner of the window in mm) and its words
JOINTS = [
    (louvre, 5, -395, -70, LOUVRE),
    (threshold, 5, -165, -405, THRESHOLD),
    (wet_ground, 5, -275, -320, WET),
    (wet_upper, 5, -210, -395, WET_UP),
    (balcony, 10, -580, -710, BALCONY),
    (eave, 10, -900, -830, EAVE),
    (pool_glass, 5, -445, -515, POOL_GLASS),
    (coping, 5, -455, -570, COPING),
    (stream, 10, -870, -1070, STREAM),
    (post, 5, -470, -360, POST),
    (base, 5, -485, -430, BASE),
    (apron, 5, -300, -400, APRON),
]


def make(model=None, results=None):
    wrong = []
    for k, (draw_, scale, u0, v0, (name, s, layers, water, fixing, keep)) in enumerate(JOINTS):
        no = f"D-{k // 2 + 1:02d}"
        if k % 2 == 0:
            sh = new(no, f"Details {k + 1} and {k + 2}" if k + 1 < len(JOINTS) else f"Detail {k + 1}", "1:5, 1:10", "builder")
            sh.text(14, 33.5, NOTE, BODY, c="#a03020")
        x = 14 + (k % 2) * 200
        j = Joint(sh, x, DRAW_LOW, s, u0, v0)
        draw_(j)
        j.layers, j.said = len(layers), " ".join([*layers, water, fixing, keep])
        wrong += [f"detail {k + 1}, {name}: {p}" for p in C.problems(j)]
        words(sh, x, f"{k + 1}  {name}", s, layers, water, fixing, keep, beside=k % 2 == 0 and k + 1 == len(JOINTS))
    if wrong:
        raise SystemExit("sheets_details.py: mend these details, then draw again.\n  " + "\n  ".join(wrong))
