"""The architect's sheets: cover, list, basis, specification, site, plans, elevations, sections, doors and windows, details.

make(model, results) adds them to sheet.SHEETS; draw.py explains `results` and binds them.
"""

import collections
import json
import math
import os
import pathlib
import re

import numpy as np
import plan as P
import sheets_details
from draw import GREY, HERE, INK, PHOTO, RED, X, Y, Z, Draw, Words, chain, folder_of, load, neg, new, notes, paragraph, title, table_pages, wrap_table, SERVICES
from shapely.geometry import box
from shapely.ops import unary_union

mm = lambda v: f"{v * 1000:.0f}"
lvl = lambda z: f"{z:+.2f}".replace("-", "−")
LAND_FILE = HERE.parent / "standards" / "australia.json"
NOT_SEEN = ("12", *SERVICES)  # below the ground, and services, which have sheets of their own


def make(model, results):
    home = load(results) if model is None else _home(model, results)
    photo = results.get("photo") if isinstance(results, dict) else None
    openings = find_openings(home)
    if not os.environ.get("FIRST_PAGES"):  # bind.py: the book has a cover of its own, with pictures
        cover(home, photo or PHOTO)
    contents()
    basis(home)
    specification(home)
    site(home)
    ground_floor(home, openings, "A-02", "Ground floor, street half", (5.6, 25.0))
    ground_floor(home, openings, "A-03", "Ground floor, sea half", (23.0, 42.6))
    upper_floor(home, openings)
    uses(results, home, openings)
    elevations(home)
    sections(home)
    schedule(home, openings)
    sheets_details.make()


def _home(model, results):
    from draw import Home

    return Home(model, folder_of(results))


# ---- rooms
def walls_shape(floor=None):
    out = []
    for w in P.WALLS:
        if floor is None or abs(w.floor - floor) < 0.01 or True:
            out.append(box(w.a, w.lo, w.b, w.lo + w.t) if w.way == "x" else box(w.lo, w.a, w.lo + w.t, w.b))
    return out


def net_area(name):
    """The floor of a room between the faces of its walls"""
    x0, x1, y0, y1, floor = P.ROOMS[name]
    here = [box(w.a, w.lo, w.b, w.lo + w.t) if w.way == "x" else box(w.lo, w.a, w.lo + w.t, w.b) for w in P.WALLS if (w.floor > 1) == (floor > 1)]
    return box(x0, y0, x1, y1).difference(unary_union(here)).area


def room_at(x, y, floor):
    for n, (x0, x1, y0, y1, z) in P.ROOMS.items():
        if x0 < x < x1 and y0 < y < y1 and (z > 1) == (floor > 1):
            return n
    a, b, c, d = P.COOL_WAY
    if floor < 1 and a < x < b and c < y < d:
        return "way along the court"
    a, b, c, d = P.COURT_AT
    if floor < 1 and a < x < b and c < y < d:
        return "court"
    if floor < 1 and P.E1 - 0.01 < x < P.E2 + 0.1 and P.FRONT < y < P.BACK:
        return "way beside the stream"
    return "outside"


# ---- doors and windows, read from the model
KIND = {
    "front door": ("FD", "Front door, solid timber, swings"),
    "door": ("D", "Door, swings"),
    "slide": ("S", "Door that slides into the wall"),
    "glass": ("G", "Glass doors, sliding"),
    "louvre": ("L", "Louvre window with pane behind"),
    "high": ("H", "High louvre window with pane behind"),
    "vent": ("V", "Louvres for air, no pane"),
    "servery": ("SW", "Servery window, three sliding panes"),
    "storm": ("ST", "Louvre window with steel shutters inside, no pane"),
    "gap": ("O", "Opening without a door"),
    "pane": ("F", "Fixed glass"),
}


def kind_of(what):
    return "front door" if what == "front door" else "door" if "door" in what else what


def find_openings(home):
    """Every opening of plan.py with the things that the model hangs in it"""
    things = []
    for i in home.data["instances"]:
        m = re.match(r"(Door|Sliding glass|Shutter) (\d+) x (\d+)", i["comp"])
        if m:
            things.append((np.array(i["M"])[:3, 3], np.array(i["M"])[:3, 0], m.group(1), int(m.group(2)) / 1000, int(m.group(3)) / 1000, i["name"]))
    out = []
    for n, w in enumerate(P.WALLS, 1):
        for a, b, sill, head, what in w.openings:
            along, across = (0, 1) if w.way == "x" else (1, 0)
            here = [
                t
                for t in things
                if a - 0.07 <= t[0][along] <= b + 0.07 and w.lo - 0.12 <= t[0][across] <= w.lo + w.t + 0.12 and abs(t[0][2] - w.floor - sill) < 0.09
            ]
            k = kind_of(what)
            if k in ("door", "front door", "slide"):
                here = here[:1]
            if k in ("louvre", "high", "vent", "storm", "glass", "servery", "pane"):
                high = max((t[4] for t in here), default=head - sill)
            else:
                high = head - sill
            unit = collections.Counter(f"{t[2].replace('Door', 'leaf')} {t[3] * 1000:.0f} x {t[4] * 1000:.0f}" for t in here)
            out.append(
                dict(
                    wall=n,
                    w=w,
                    a=a,
                    b=b,
                    sill=sill,
                    high=high,
                    kind=k,
                    what=what,
                    things=here,
                    made=", ".join(f"{c} x {u.lower()}" for u, c in unit.items()) or "-",
                )
            )
    types = {}
    for o in out:
        types.setdefault((o["kind"], round(o["b"] - o["a"], 2), round(o["high"], 2), round(o["sill"], 2), o["made"]), []).append(o)
    count = collections.Counter()
    for key in sorted(types, key=lambda q: (list(KIND).index(q[0]), q[1], q[2], q[3], q[4])):
        letter = KIND[key[0]][0]
        count[letter] += 1
        for o in types[key]:
            o["code"] = f"{letter}{count[letter]:02d}"
    return out


# ---- cover and list
def cover(home, photo):
    sh = new("G-00", "Cover", "-", "everybody")
    photo = pathlib.Path(photo)
    if photo.exists():
        from PIL import Image

        im = Image.open(photo).convert("RGB")
        w, h = 396, 396 * im.height / im.width
        if h > 213:
            h, w = 213, 213 * im.width / im.height
        sh.ax.imshow(np.asarray(im), extent=(12 + (396 - w) / 2, 12 + (396 - w) / 2 + w, 285 - h, 285), interpolation="none", zorder=0.5)
        sh.ax.set_xlim(0, 420)
        sh.ax.set_ylim(0, 297)
        sh.ax.set_aspect("auto")
        low = 285 - h
        sh.text(
            12,
            low - 4,
            "Rendered from the model that is drawn here. Furniture and light are one example; the drawings lead where the two differ.",
            2.0,
            c=GREY,
        )
    sh.text(12, 56, "The stream house", 9, bold=True)
    sh.text(12, 45, "Drawings of a family home by the sea: street at the front, 100 m of coast and then the sea behind.", 3.0)
    sh.text(12, 37, "A draft for discussion. It is not for building, its costs are a first estimate, and nobody has approved it.", 3.0, c=RED)
    faces = json.loads((HERE / "project.json").read_text(encoding="utf-8"))["plot"]["size"]["value"]
    inside = sum(net_area(n) for n in P.ROOMS if n not in ("Dining, half outside", "Balcony"))
    sh.text(408, 50, f"Plot {faces[0]:.0f} x {faces[1]:.0f} m", 3.0, ha="right", bold=True)
    sh.text(408, 43, f"Rooms inside walls: {inside:.0f} m² (from plan.py)", 2.6, ha="right")
    sh.text(408, 37, "Ground floor on three levels, one room above", 2.6, ha="right")


def contents():
    sh = new("G-01", "Sheets, and who finds what", "-", "everybody")
    title(sh, 14, 112, "Who finds what")
    wrap_table(
        sh,
        14,
        104,
        [("You are", 38), ("Start with", 130), ("Then", 196)],
        [
            ("The family", "A-02, A-03, A-04: the floors with furniture", "A-05 three ways to live; W ways one walks; L planting; the cover"),
            (
                "A builder",
                "A-02 to A-04 plans, A-08 to A-11 sections, A-12 and A-13 doors and windows",
                "D details; the sheets of structure, water and power that are bound with these",
            ),
            (
                "A council officer or certifier",
                "G-02 basis, A-01 site with setbacks and levels, A-06 and A-07 elevations",
                "R what was measured against which rule, and what is still open",
            ),
        ],
        size=4.0,
    )
    y = 50
    paragraph(
        sh,
        14,
        y,
        "Every plan, elevation and section is cut out of the three-dimensional model of the house. Words marked 'assumed' or 'specified' are not "
        "measured on it. Metres for levels, millimetres for sizes. x counts from the left neighbour, y from the street. The mark at the foot of some sheets "
        "names the model of everyday life that they were cut from. The page of what was checked names the whole design, with all three ways to live in it.",
        390,
        3.2,
    )


# ---- what the design stands on
def basis(home):
    sh = new("G-02", "Basis of design: known, quoted, assumed", "-", "council, engineer, family")
    plot = json.loads((HERE / "project.json").read_text(encoding="utf-8"))["plot"]
    names = dict(
        size="Plot",
        coast="Coast strip behind the plot",
        country="Place",
        fall="Fall of the ground",
        strip="Highest sea level",
        soil_pressure="Allowable ground pressure",
        soil_class="Site class of the ground",
        setbacks="Setbacks of low parts",
        faces="Compass",
    )
    rows = []
    for key, v in plot.items():
        val = v["value"]
        if key == "size":
            val = f"{val[0]:.0f} x {val[1]:.0f}"
        elif isinstance(val, dict):
            val = ", ".join(f"{a.replace('_', ' ')} {b}" for a, b in val.items())
        rows.append((names.get(key, key), f"{val} {v.get('unit', '')}"[:120], v["known"], v.get("superseded_by", "-")))
    title(sh, 14, 281, "The plot")
    y = wrap_table(sh, 14, 275, [("Item", 34), ("Value taken", 52), ("How it is known", 66), ("Replaced by", 50)], rows, size=3.2)
    regions = json.loads((HERE / "regions.json").read_text(encoding="utf-8"))["Cairns, northern Queensland"]
    title(sh, 14, y - 7, "What the place decides (Cairns)")
    y = wrap_table(
        sh,
        14,
        y - 13,
        [("Item", 34), ("Value taken", 100), ("How it is known", 68)],
        [(k.replace("_", " "), f"{v['value']} {v.get('unit', '')}", v["known"]) for k, v in regions.items()],
        size=3.2,
    )
    std = json.loads(LAND_FILE.read_text(encoding="utf-8"))
    title(sh, 230, 281, "Rules the sizes are held against")
    y = wrap_table(
        sh,
        230,
        275,
        [("Document", 46), ("Covers", 56), ("How it was seen", 76)],
        [(k, v["about"], v.get("seen", "-") + (f". Replaced by: {v['superseded_by']}" if "superseded_by" in v else "")) for k, v in std["documents"].items()],
        size=3.2,
    )
    title(sh, 230, y - 7, "Open: for survey, engineer, council and certifier")
    notes(
        sh,
        230,
        y - 14,
        [
            "A survey with levels, boundaries and the official level of the highest sea, storm surge and tsunami. Levels on these sheets rest on an assumed fall of 3 m.",
            "A soil investigation: ground water, acid sulfate soil, hollows in limestone. Piles and footings are sized on an assumed ground.",
            "Cairns may set other limits in its planning scheme than the state code quoted here, or have adopted the newer housing code of the state.",
            "Energy: a new house needs 7 stars, and 60 of 100 for the whole home. Nobody has calculated either. Walls, glass and roof may have to change for it.",
            "Termites: the details show collars and edges that stay in sight. The system by AS 3660.1 is still to be named, with its lasting notice in the meter box.",
            "Bushfire: not asked yet. The maps of the council say whether the plot lies in such an area.",
            "The pond is for fish and lilies. The pool laws leave such a pond out, as long as nobody swims in it. Small children need somebody with them there.",
            "A roof over the cars within 6 m of the street needs the council. The cars stand open here.",
            "The two suites can be closed off as rooms for relatives. Ask the council whether this counts as a second dwelling.",
            "Sewer level, and a lawful point of discharge for rain and overflow.",
            "The texts of the Australian Standards were not read. A certifier confirms every limit.",
        ],
        178,
        3.2,
    )


def specification(home):
    sh = new("G-03", "Short specification", "-", "builder, family")
    piles = sum(1 for n in home.name if n.startswith("Concrete pile"))
    slabs = sum(1 for n in home.name if n.startswith("Suspended slab"))
    count = lambda s: sum(1 for i in home.data["instances"] if i["comp"].startswith(s))
    M = "in the model"
    A = "specified, not modelled"
    rows = [
        ("Ground", f"{piles} concrete piles and {slabs} suspended slabs under the floors, ground beams. Sizes on the structure sheets; ground untested.", M),
        (
            "Outer walls",
            f"{mm(P.STONE)} mm: concrete block 190, core filled, bagged and limewashed. Upper storey {mm(P.LIGHT)} mm: timber frame with boards, tied to the slab.",
            M,
        ),
        ("Inner walls", f"{mm(P.T)} mm: 90 studs with 10 mm board each side; moisture proof board in wet rooms.", M),
        (
            "Floors",
            f"Levels {lvl(P.A)} arriving, {lvl(P.M)} sleeping, {lvl(P.D)} living, {lvl(P.U)} upper room. Stone-look tiles or polished concrete, hardwood boards upstairs.",
            M,
        ),
        (
            "Roofs",
            f"Hipped, matte standing-seam steel, slope {P.SLOPE:.2f} (1 in {1 / P.SLOPE:.1f}), ridge vents, cyclone tie-down of every roof to the slab.",
            M,
        ),
        ("Roof: vapour and insulation", "Reflective foil, R2.5 ceiling insulation or more; bird and vermin mesh at eaves.", A),
        ("Ceilings", "Flat, moisture proof in wet rooms, above the cooled rooms; open roof lined with hoop pine in the dining place.", M),
        ("Louvre windows", f"{count('Shutter')} timber or aluminium louvre bays with a glass pane behind; 316 stainless or bronze fittings; flyscreens.", M),
        ("Glass doors", f"{count('Sliding glass')} sliding panels in timber frames. Glazing and frames rated for wind region C by the maker.", M),
        (
            "Doors",
            f"{count('Door ')} swing and sliding doors, solid core, 870 x 2040 leaf (front door 1200 x 2340), clear way 820 or more; handles brushed 316, lever.",
            M,
        ),
        ("Timber", "Spotted gum outside, oiled and left to grey; termite resistant class 1 for anything near soil.", A),
        ("Metal near the sea", "316 stainless or marine aluminium only; 40 MPa concrete with 45 mm cover or more; stainless bars near pool and pond.", A),
        (
            "Walls for a rail later",
            "12 mm structural plywood behind the board, as a preview of the livable housing standard of 2025 draws it: beside the toilet from 0.60 to 1.50 m "
            "above the floor and 0.60 m past the front of the pan; at the shower from 0.60 to 1.85 m, 0.90 m wide on each wall. In the bath of the helper, "
            "on the level of the entrance (walls 3, 4, 5, 6), and in that of the grandparents. A wall of block carries a rail as it is.",
            A,
        ),
        ("Wet rooms", "Waterproof membrane to AS 3740, falls of 1 in 80 to the waste, showers without a step for parents and grandparents.", A),
        (
            "Pool",
            "Concrete shell, mosaic inside, honed granite coping with a round edge, frameless glass fence 1.2 m high, standing in a channel sunk into the paving.",
            M,
        ),
        ("Stream and pond", "Stones over a liner, no pipe shared with the pool. Liner: 1.0 mm EPDM on geotextile (assumed, confirm with supplier).", A),
        ("Fences and gates", "Stainless rods 12 mm with flat rails; all gates to water close and latch by themselves.", M),
        ("Outside", "Pale granite or sandstone paving, rough; timber deck over the pond room; native planting of the Wet Tropics (L sheets).", M),
        ("Furniture", "As drawn, in sizes that shops sell. Joinery made to measure where a shop size would waste room.", M),
        ("Tone", "Quiet and grounded: no marble, gloss, gold, chandelier or lit palms. Quality one finds by living with it.", A),
        ("Services", "Water, waste, rain, stream and pool, power, light, data, alarms, cooling: on the sheets of those trades.", M),
    ]
    wrap_table(sh, 14, 283, [("Part", 64), ("What it is", 250), ("Where it stands", 76)], rows, size=4.1)


# ---- site and roof
def site(home):
    sh = new("A-01", "Site and roof plan, setbacks and levels", "1:150", "council, builder")
    ids = home.pick(without=NOT_SEEN)
    v = Draw(sh, home, 40, 135, 150, (-0.6, 50.6, -20.6, 0.6), U=Y, V=neg(X), D=Z)
    v.see(ids)
    words = Words(sh)
    at = lambda x, y: v.P(y, -x)
    sh.pl([at(0, 0), at(P.WIDE, 0), at(P.WIDE, P.DEEP), at(0, P.DEEP)], w=0.6, c=RED, st="-.", close=True)
    fall = json.loads((HERE / "project.json").read_text(encoding="utf-8"))["plot"]["fall"]["value"]
    for k in range(1, int(fall * P.DEEP / 0.5) + 1):  # the ground as it lies today
        y = k * 0.5 / fall
        if y < P.DEEP:
            sh.line(*at(-0.3, y), *at(P.WIDE + 0.3, y), w=0.12, c="#7a5a32", st=(0, (4, 4)))
            words.put(*at(-1.05, y), f"{lvl(-0.5 * k)}", 1.7, c="#7a5a32")
    for r in ("Drive", "Court", "Deck of the swimming pool", "Lawn to the pond"):
        pass
    roofs = [i for i in range(len(home.name)) if home.tag[i] == "06" and re.match(r"Roof \w+, side to the (\w+)", home.name[i])]
    for i in roofs:
        side = re.search(r"side to the (\w+)", home.name[i]).group(1)
        c = home.solids[i].mesh.centroid
        d = dict(street=(0, -1), stream=(1, 0), sea=(0, 1), left=(-1, 0))[side]
        if np.ptp(home.lo[i][:2]) + (home.hi[i] - home.lo[i])[:2].min() < 0 or (home.hi[i] - home.lo[i])[:2].min() < 1.3:
            continue
        a = at(c[0] - d[0] * 0.6, c[1] - d[1] * 0.6)
        b = at(c[0] + d[0] * 0.6, c[1] + d[1] * 0.6)
        sh.ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", lw=0.5, color="#333333"))
    for x, y, t in (
        (9.0, 12.0, "front roof"),
        (4.5, 20.0, "suites roof"),
        (13.0, 20.0, "stream wing roof"),
        (13.0, 35.0, "dining roof"),
        (8.8, 34.5, "upper roof"),
        (4.0, 36.5, "parents roof"),
    ):
        words.put(*at(x, y), t, 1.9)
    for x, y, t in (
        (10.0, 3.0, f"front garden, path level {lvl(0.0)} to {lvl(0.2)}"),
        (4.5, 3.5, "2 cars, open"),
        (7.0, 46.0, f"swimming pool, water {lvl(P.SWIM_LEVEL)}"),
        (16.8, 44.0, f"pond, water {lvl(P.POOLS[-1][2])}"),
        (18.4, 6.0, f"spring {lvl(P.POOLS[0][2])}"),
        (8.8, 22.0, f"court, soil {lvl(P.COURT)}"),
        (5.0, 49.6, f"garden {lvl(P.GARDEN)}"),
    ):
        words.put(*at(x, y), t, 1.9, tries=((0, 0), (0, -4), (0, 4), (12, 0)))
    for y, t in ((-1.3, "QUIET STREET  level 0.00"), (52.9, "100 m OF COAST, THEN THE SEA")):
        sh.text(*at(10, y), t, 2.4, rot=90, ha="center", c=GREY)
    # setbacks: from the outermost projection of a roof to the boundary
    every = [
        i for i in range(len(home.name)) if home.tag[i] == "06" and home.name[i].startswith(("Roof ", "Porch", "Glass roof")) and "gate" not in home.name[i]
    ]
    lo, hi = home.lo[every].min(0), home.hi[every].max(0)
    left = min(every, key=lambda i: home.lo[i][0])
    right = max(every, key=lambda i: home.hi[i][0])

    def setback(p, q, value, where):
        a, b = at(*p), at(*q)
        sh.line(*a, *b, w=0.25, c=RED)
        for q_ in (a, b):
            sh.circ(*q_, 0.5, fill=RED, w=0.05, c=RED)
        words.put((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, mm(value), 2.0, c=RED, tries=where)

    y = (home.lo[left][1] + home.hi[left][1]) / 2
    setback((0, y), (lo[0], y), lo[0], ((-5, 0), (5, 0), (0, 3)))
    y = home.lo[right][1] + 1.5
    setback((hi[0], y), (P.WIDE, y), P.WIDE - hi[0], ((7, 0), (-7, 0)))
    setback((10.5, 0), (10.5, lo[1]), lo[1], ((0, 2.5), (0, -2.5)))
    setback((9.0, hi[1]), (9.0, P.DEEP), P.DEEP - hi[1], ((0, 2.5), (0, -2.5)))
    for x, t in ((0.0, "y 0"), (P.WIDE, "")):
        pass
    chain(sh, v.P(0, -P.WIDE - 1.2)[1], [v.P(0, 0)[0], v.P(P.DEEP, 0)[0]], [0, P.DEEP], side=-1)
    chain(sh, v.P(P.DEEP + 1.9, 0)[0], [v.P(0, -P.WIDE)[1], v.P(0, 0)[1]], [-P.WIDE, 0], axis="y", side=-1)
    # north, assumed
    sh.ax.annotate("", (20, 278), (20, 264), arrowprops=dict(arrowstyle="-|>", lw=1.0, color=INK))
    sh.text(20, 281, "N", 3, ha="center", bold=True)
    sh.text(20, 261, "assumed", 1.7, ha="center", c=GREY)
    import dimensions

    lines = dimensions.look(home.data)
    rows = [(w, f"{val}", lim, src.split(",")[0]) for t, w, val, ok, lim, src in lines if t == "siting"]
    title(sh, 14, 122, "Setbacks, roof cover and heights", "Measured on the model; limits quoted from council summaries. The survey confirms the ground.")
    wrap_table(sh, 14, 113, [("What", 106), ("Here, m", 20), ("Limit", 30), ("Source", 30)], rows, size=2.2)
    title(sh, 214, 122, "Levels and roof")
    notes(
        sh,
        214,
        115,
        [
            f"Floors: arriving {lvl(P.A)}, sleeping {lvl(P.M)}, living {lvl(P.D)}, upper room {lvl(P.U)}; garden {lvl(P.GARDEN)}; court soil {lvl(P.COURT)}.",
            f"Dashed brown: natural ground, assumed to fall {fall:.2f} m for each metre from the street, 0.5 m steps.",
            f"Roofs: hipped, slope {P.SLOPE:.2f} rise for each metre ({math.degrees(math.atan(P.SLOPE)):.0f} degrees), arrows point down the slope.",
            "Red chain-dot: the boundary. Red figures: from the outermost roof edge to the boundary, mm.",
            "Walls along the side boundaries step down with the land and stay under 2.0 m above the natural ground.",
        ],
        190,
        2.2,
    )


# ---- plans
ZONES = [  # x0, x1, y0, y1, floor: what the cut of a plan stands on
    (-1, P.WIDE + 1, -5, P.F1, P.A),
    (-1, P.W2, P.F1, P.WEST2, P.M),
    (-1, P.W2, P.WEST2, 99, P.D),
    (P.W2, P.E0, P.F1, P.KITCHEN, P.M),
    (P.W2, P.E0, P.KITCHEN, 99, P.D),
    (P.E0, P.E1, P.F1, P.EAST2, P.M),
    (P.E0, P.E1, P.EAST2, 99, P.D),
    (P.E1, P.WIDE + 1, P.F1, P.RAMPS[1], P.A),
    (P.E1, P.WIDE + 1, P.RAMPS[1], P.RAMPS[3], P.M),
    (P.E1, P.WIDE + 1, P.RAMPS[3], 99, P.D),
]
CUT_UP = 1.2
POCHE = ("03", "04", "05", "08", "13")


def cut_height(uu, vv):
    """For a plan with u = y and v = -x: how high the cut runs at each point"""
    out = np.full(uu.shape, P.A + CUT_UP)
    x, y = -vv, uu
    for x0, x1, y0, y1, floor in ZONES:
        out[(x >= x0) & (x < x1) & (y >= y0) & (y < y1)] = floor + CUT_UP
    return out


def plan_view(sh, home, ox, oy, scale, window_y, window_x, upper=False, names=()):
    """A plan: cut 1.2 m above the floor of each terrace, or above the upper floor. Returns the view and the solids shown"""
    v = Draw(sh, home, ox, oy, scale, (*window_y, -window_x[1], -window_x[0]), U=Y, V=neg(X), D=Z)
    drop = (*NOT_SEEN, "06", "10", "14")
    if upper:
        ids = home.pick(without=("12", "10", "14", *SERVICES), box_=(window_x[0], window_x[1], window_y[0], window_y[1], -9, 9))
        ids = [i for i in ids if not (home.lo[i][2] > P.U + 2.0) and not (home.tag[i] == "06" and home.lo[i][2] > P.U)]
        v.see(ids, near=P.U + CUT_UP)
        got = v.cut([i for i in ids if home.tag[i] in POCHE], P.U + CUT_UP)
        v.poche(got)
    else:
        ids = home.pick(without=drop, box_=(window_x[0], window_x[1], window_y[0], window_y[1], -9, 9))
        ids = [i for i in ids if home.lo[i][2] < P.A + 1.9]
        v.see(ids, near=cut_height, far=-2.6)
        cuttable = [i for i in ids if home.tag[i] in POCHE]
        for x0, x1, y0, y1, floor in ZONES:
            zone = box(y0, -x1, y1, -x0)
            if zone.intersects(box(window_y[0], -window_x[1], window_y[1], -window_x[0])):
                v.poche(v.cut(cuttable, floor + CUT_UP, clip=zone))
    return v, ids


def swings(sh, v, openings, words, floor_over):
    for o in openings:
        w = o["w"]
        if (w.floor > 1) != floor_over or o["kind"] not in ("door", "front door") or not o["things"]:
            continue
        at, ex, _, leaf, _, _ = o["things"][0]
        if not (v.window[0] + 0.3 < at[1] < v.window[1] - 0.3 and -v.window[3] < at[0] < -v.window[2]):
            continue
        along = 0 if w.way == "x" else 1
        closed = np.zeros(2)
        closed[along] = 1 if abs(at[along] - o["a"]) < abs(at[along] - o["b"]) else -1
        opened = ex[:2]
        a0, a1 = math.atan2(closed[1], closed[0]), math.atan2(opened[1], opened[0])
        d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        pts = [at[:2] + leaf * np.array([math.cos(a0 + d * k / 16), math.sin(a0 + d * k / 16)]) for k in range(17)]
        if any(not (v.window[0] <= p[1] <= v.window[1] and v.window[2] <= -p[0] <= v.window[3]) for p in pts):
            continue
        sh.pl([v.P(p[1], -p[0]) for p in pts], w=0.13, c="#555555")
        sh.line(*v.P(at[1], -at[0]), *v.P(pts[-1][1], -pts[-1][0]), w=0.13, c="#555555")


def tags(sh, v, openings, words, floor_over, window_y):
    for o in openings:
        w = o["w"]
        if (w.floor > 1) != floor_over or o["kind"] == "gap":
            continue
        mid = (o["a"] + o["b"]) / 2
        line = w.lo + w.t / 2
        x, y = (mid, line) if w.way == "x" else (line, mid)
        if not window_y[0] + 0.3 < y < window_y[1] - 0.3:
            continue
        px, py = v.P(y, -x)
        off = 3.0 + w.t * v.k / 2
        if w.way == "x":  # the wall runs up and down the paper
            tries = [(off, 0), (-off, 0), (off, 4), (-off, 4), (off, -4), (-off, -4), (off + 4, 0), (-off - 4, 0), (off, 8), (-off, 8), (off, -8), (-off, -8)]
        else:
            tries = [
                (0, off),
                (0, -off),
                (5, off),
                (-5, off),
                (5, -off),
                (-5, -off),
                (0, off + 3.6),
                (0, -off - 3.6),
                (9, off),
                (-9, off),
                (9, -off),
                (-9, -off),
            ]
        words.put(px, py, o["code"], 3.0, tries=tries, c="#12476e")


def room_labels(sh, v, words, names, window_y):
    short = {
        "Parents' bath, dressing": "Parents' bath,\ndressing",
        "Dining, half outside": "Dining,\nhalf outside",
        "WC at the dining place": "WC",
        "Laundry, technical": "Laundry,\nplant",
    }
    for n in names:
        x0, x1, y0, y1, floor = P.ROOMS[n]
        y, x = (y0 + y1) / 2, (x0 + x1) / 2
        if not window_y[0] < y < window_y[1]:
            continue
        narrow = (y1 - y0) * v.k < 24
        t = f"{short.get(n, n)}\n{net_area(n):.1f} m²  {lvl(floor)}"
        px, py = v.P(y, -x)
        words.put(px, py, t, 3.1 if narrow else 3.5, tries=[(0, 0), (0, 7), (0, -7), (0, 12), (0, -12), (8, 0), (-8, 0), (8, 8), (-8, -8)])


def chains(sh, v, window_y, window_x, openings, upper=False):
    """Dimension chains: along y above and below, along x at the street end and the sea end"""
    top = v.P(0, -window_x[0])[1]
    bottom = v.P(0, -window_x[1])[1]
    inside = lambda values: [q for q in values if window_y[0] + 0.05 < q < window_y[1] - 0.05]

    def lines(xa, xb):
        """The y of the walls across the house between these x, and its ends"""
        out = {round(w.at, 3) for w in P.WALLS if w.way == "x" and (w.floor > 1) == upper and w.a < xb - 0.05 and w.b > xa + 0.05}
        return sorted(out)

    left = (1.9, P.W2) if not upper else (P.W2, P.E0)
    right = (P.E0, P.E1) if not upper else (P.W2, P.E0)
    for edge, (xa, xb), side, pos in ((top, left, 1, 1), (bottom, right, -1, -1)):
        grid = inside(lines(xa, xb))
        outer = (P.W0,) if pos > 0 else (P.E0 if upper else P.E1,)
        ends = [q for o in openings if o["w"].way == "y" and abs(o["w"].at - outer[0]) < 0.01 and (o["w"].floor > 1) == upper for q in (o["a"], o["b"])]
        ends = inside(ends)
        if ends:
            vals = sorted({round(q, 3) for q in ends + grid})
            chain(sh, edge + side * 4, [v.P(q, 0)[0] for q in vals], vals, side=side)
        if len(grid) > 1:
            chain(sh, edge + side * 14, [v.P(q, 0)[0] for q in grid], grid, side=side)
            sh.text(v.P(grid[0], 0)[0] - 3, edge + side * 14, "walls", 1.6, ha="right", c=GREY)
    for end, side, yy in ((v.P(window_y[0], 0)[0], -1, window_y[0]), (v.P(window_y[1], 0)[0], 1, window_y[1])):
        xs = sorted({round(w.at, 3) for w in P.WALLS if w.way == "y" and (w.floor > 1) == upper and w.a < window_y[1] - 0.3 and w.b > window_y[0] + 0.3})
        ends = [
            q
            for o in openings
            if o["w"].way == "x" and (o["w"].floor > 1) == upper and abs(o["w"].at - (window_y[0] if side < 0 else window_y[1])) < 1.9
            for q in (o["a"], o["b"])
        ]
        for k, vals in enumerate((sorted({round(q, 3) for q in ends + xs}) if ends else None, xs)):
            if vals and len(vals) > 1:
                # no slivers between two walls that all but line up: such a figure cannot be read, and the span absorbs it
                kept = [vals[0]]
                for q in vals[1:]:
                    if q - kept[-1] >= 0.13:
                        kept.append(q)
                vals = kept
                chain(sh, end + side * (4 + 9.5 * k), [v.P(0, -q)[1] for q in vals], vals, axis="y", side=side)


def room_table(sh, x, y, names, extra=()):
    rows = [(n, lvl(P.ROOMS[n][4]), f"{net_area(n):.1f}", "cooled" if n in P.COOL else "open to the air") for n in names]
    return wrap_table(sh, x, y, [("Room", 38), ("Floor", 13), ("m²", 11), ("Air", 30)], rows + list(extra), size=3.2)


def ground_floor(home, openings, no, name, window_y):
    sh = new(no, name, "1:75", "family, builder")
    window_x = (1.3, 16.6)
    sc = 75
    ox, oy = 34, 158 - (window_x[1] - window_x[0]) * 500 / sc
    v, ids = plan_view(sh, home, ox, oy, sc, window_y, window_x)
    words = Words(sh)
    for o in (0,):
        swings(sh, v, openings, words, False)
    chains(sh, v, window_y, window_x, [o for o in openings], False)
    words.boxes += [words.extent(t) for t in sh.ax.texts]  # no tag or label on a dimension
    names = [n for n, r in P.ROOMS.items() if r[4] < 1 and window_y[0] < (r[2] + r[3]) / 2 < window_y[1]]
    room_labels(sh, v, words, names, window_y)
    tags(sh, v, openings, words, False, window_y)
    for x, y, t in (
        (8.8, 22.3, "Court"),
        (15.65, 17.5, "Ramp 1:12 down"),
        (6.0, 18, "Way"),
        (15.65, 36.0, "Dining veranda"),
    ):
        if window_y[0] + 1 < y < window_y[1] - 1 and x < window_x[1] - 0.4:
            words.put(*v.P(y, -x), t, 1.8, tries=[(0, 0), (6, 0), (-6, 0), (0, 5)], force=False)
    for k, (yy, x) in enumerate(((window_y[0], 8.0), (window_y[1], 8.0))):
        pass
    # where the sections cut
    for label, y in (("C", 35.8), ("E", 25.7), ("F", 12.0)):
        if window_y[0] + 0.3 < y < window_y[1] - 0.3:
            px = v.P(y, 0)[0]
            for py, d in ((v.P(0, -window_x[0])[1] + 21.5, 1), (v.P(0, -window_x[1])[1] - 19.5, -1)):
                sh.line(px, py, px, py - d * 2.5, w=0.6, c=RED)
                words.put(px, py + d * 1.4, label, 3.5, c=RED, bold=True, tries=[(0, 0), (4, 0), (-4, 0), (7, 0), (-7, 0), (10, 0), (-10, 0)])
    rx = 315
    title(sh, rx, 281, "Rooms")
    y = room_table(sh, rx, 275, names)
    notes(
        sh,
        rx,
        y - 6,
        [
            "Cut 1.2 m above the floor of each terrace. The stream side steps down by ramps.",
            "Areas are between wall faces. Codes: see A-12 and A-13.",
            "'walls' chains: centre lines of the walls; the street and sea walls end on theirs.",
            "Furniture and door swings as in the model. Levels are floor levels in metres.",
        ],
        408 - rx,
        3.1,
    )


def upper_floor(home, openings):
    sh = new("A-04", "Upper floor", "1:50", "family, builder")
    window_y, window_x = (28.0, 40.0), (5.9, 11.7)
    v, ids = plan_view(sh, home, 40, 130, 50, window_y, window_x, upper=True)
    words = Words(sh)
    swings(sh, v, openings, words, True)
    chains(sh, v, window_y, window_x, openings, True)
    names = [n for n, r in P.ROOMS.items() if r[4] > 1]
    for n in names:
        x0, x1, y0, y1, floor = P.ROOMS[n]
        words.put(*v.P((y0 + y1) / 2, -(x0 + x1) / 2), f"{n}\n{net_area(n):.1f} m²  {lvl(floor)}", 3.6, tries=[(0, 0), (0, 10), (0, -10), (12, 0)])
    tags(sh, v, openings, words, True, window_y)
    words.put(*v.P(29.0, -9.3), "stair from the court,\nsee A-08", 1.9, tries=[(0, 0), (0, -6), (-6, 0)])
    rx = 312
    title(sh, rx, 281, "Rooms")
    y = room_table(sh, rx - 4, 275, names)
    x0, x1, y0, n, going = P.STAIR
    base = P.COURT + P.PAVED
    notes(
        sh,
        rx - 4,
        y - 6,
        [
            f"Stair: {n + 1} risers of {(P.U - base) / (n + 1) * 1000:.0f}, goings of {going * 1000:.0f}, {(x1 - x0) * 1000:.0f} wide, a roof of its own.",
            "Built as a shell with the home; the inside can follow. Study, guests or a place to sleep (A-05).",
            "Below the floor: structure and a ceiling to the kitchen and living room.",
        ],
        100,
        2.1,
    )
    title(sh, 40, 106, "The same floor in the section", "Upper room above kitchen and living: see A-08 (long) and A-10 (across).")
    w = Draw(sh, home, 40, 38, 150, (27.0, 41.0, -1.6, 6.4), U=Y, V=Z, D=X)
    ids = home.pick(without=(*SERVICES,), box_=(6.0, 11.5, 27, 41, -1.6, 7))
    w.see(ids, near=8.8)
    w.poche(w.cut(ids, 8.8))
    for t, z in (("upper floor", P.U), ("living", P.D)):
        a = w.P(40.9, z)
        sh.line(a[0], a[1], a[0] + 8, a[1], w=0.15)
        sh.text(a[0] + 9, a[1], f"{lvl(z)} {t}", 2.0)


def uses(results, home, openings):
    sh = new("A-05", "The same floor in three ways: home, apartment, home office", "1:75", "family")
    homes = [("Two grown children who come and go; the upper room is a study", home)]
    homes.append(("Relatives for months: the two suites closed off as an apartment", load(results, "family")))
    homes.append(("Work at home, with visitors by the side way", load(results, "work")))
    wx, wy = (1.6, 7.1), (14.4, 27.3)
    ux, uy = (6.3, 11.2), (28.8, 40.0)
    for k, (text, h) in enumerate(homes):
        top = 280 - k * 81
        sh.text(14, top + 0.5, ["A  Home", "B  Apartment for relatives", "C  Home office"][k], 3.2, bold=True)
        sh.text(70, top + 0.5, text, 2.2, c="#555555")
        v, _ = plan_view(sh, h, 22, top - 76, 75, wy, wx)
        words = Words(sh)
        swings(sh, v, openings, words, False)
        for n in ("Suite 1", "Suite 2", "Bath 1", "Bath 2"):
            x0, x1, y0, y1, floor = P.ROOMS[n]
            label = {"Suite 1": ["Suite 1", "Living with small kitchen", "Office and meetings"][k], "Suite 2": ["Suite 2", "Sleeping", "Suite 2"][k]}.get(n, n)
            words.put(
                *v.P((y0 + y1) / 2, -(x0 + x1) / 2 - (0.9 if n.startswith("Suite") else 0)),
                f"{label}\n{net_area(n):.1f} m²",
                1.8,
                tries=[(0, 0), (0, -5), (0, 5), (8, 0), (-8, 0)],
            )
        u, _ = plan_view(sh, h, 232, top - 71, 75, uy, ux, upper=True)
        words.put(*u.P(34.4, -9.9), ["study", "a place to sleep, own bath", "study for work"][k], 1.9, tries=[(0, 0), (0, -6), (6, 0)])
        sh.text(232, top - 74.5, "Upper room", 2.0, c=GREY)
    title(sh, 388 - 8, 281, "")
    notes(
        sh,
        14,
        36,
        [
            "Nothing structural moves between A, B and C: only furniture and two doors at the ends of the way along the court, which make both suites one apartment in B. Water and drain for the small kitchen lie ready (water sheets).",
        ],
        380,
        2.2,
    )


# ---- elevations and sections
VIEWS = dict(
    street=(X, neg(Y)),  # U, D: seen from the street, looking to the sea
    sea=(neg(X), Y),
    stream=(Y, X),
    left=(neg(Y), neg(X)),
)
STREET_WALL = (
    "Wall to the street",
    "Gate",
    "Pier of the gate",
    "Roof over the gate",
    "Seams over the gate",
    "Letters",
    "Bell",
    "Garden wall",
    "Meter box",
    "Car",
)
RIDGE = lambda home: max(home.hi[i][2] for i in range(len(home.name)) if home.tag[i] == "06")


def levels(sh, v, words, x, marks):
    """Level marks at paper x; marks: (z, name). Levels that lie close keep their line where it is and have their words moved apart"""
    said = -1e9
    for z, t in sorted(marks):
        y = v.P(0, z)[1]
        at = max(y + 0.3, said + 2.9)
        said = at
        sh.line(x, y, x + 5, y, w=0.2)
        if at - y < 1.0:
            sh.line(x + 1, y + 1.2, x + 2.5, y, w=0.2)
            sh.line(x + 4, y + 1.2, x + 2.5, y, w=0.2)
        else:
            sh.line(x + 5, y, x + 7.4, at, w=0.12)
        words.put(x + 8, at, f"{lvl(z)} {t}", 1.7, ha="left", tries=[(0, 0), (24, 0)], bg=True)


def elevation(sh, home, which, ox, oy, scale, window, drop=(), layers=NOT_SEEN):
    U, D = VIEWS[which]
    v = Draw(sh, home, ox, oy, scale, window, U=U, V=Z, D=D)
    ids = home.pick(without=layers, names=drop)
    v.see(ids)
    return v


def below_ground(v, along):
    """What lies under the ground is not seen: a tone over it, from a hand under the natural ground (assumed) down"""
    us = np.linspace(v.window[0], v.window[1], 60)
    edge = [(u, max(P.land(min(max(along(u), 0), P.DEEP)) - 0.35, v.window[2])) for u in us]
    pts = [v.P(u, z) for u, z in edge] + [v.P(v.window[1], v.window[2]), v.P(v.window[0], v.window[2])]
    from matplotlib.patches import Polygon as Patch

    v.s.ax.add_patch(Patch(pts, closed=True, fc="#e9e1cf", ec="none", zorder=0.8))


def natural(sh, v, along):
    """The ground before anything is built, assumed; along: model y for a u"""
    us = np.linspace(v.window[0], v.window[1], 60)
    pts = [v.P(u, P.land(min(max(along(u), 0), P.DEEP))) for u in us]
    sh.pl(pts, w=0.3, c="#7a5a32", st=(0, (5, 3)))


def elevations(home):
    sh = new("A-06", "Elevations: from the street and from the sea", "1:100 and 1:150", "council, family")
    ridge = RIDGE(home)
    window = (-0.3, 20.3, -1.4, 6.6)
    v = elevation(sh, home, "street", 14, 188, 100, window, drop=STREET_WALL)
    words = Words(sh)
    below_ground(v, lambda u: P.FRONT)
    natural(sh, v, lambda u: P.FRONT)
    levels(sh, v, words, 222, [(P.A, "floor"), (P.EAVES[P.A], "eaves"), (ridge, "highest roof"), (0.0, "street")])
    sh.text(14, 274, "From the street side, without wall, gate and cars", 3.0, bold=True)
    window = (-20.3, 0.3, -3.2, 6.6)
    v2 = elevation(sh, home, "sea", 14, 52, 100, window, drop=("Glass at the end", "Foot of the glass", "Glass fence", "Gate to the water, pool"))
    below_ground(v2, lambda u: P.DEEP)
    natural(sh, v2, lambda u: P.DEEP)
    levels(sh, v2, words, 222, [(P.D, "living"), (P.U, "upper floor"), (P.GARDEN, "garden"), (P.EAVES[P.U], "eaves"), (ridge, "highest roof")])
    sh.text(14, 156, "From the sea side", 3.0, bold=True)
    v3 = elevation(sh, home, "street", 265, 195, 150, (-0.3, 20.3, -0.9, 5.4))
    sh.text(265, 244, "As the street sees it: wall, gate, roofs", 2.6, bold=True)
    below_ground(v3, lambda u: 0.0)
    natural(sh, v3, lambda u: 0.0)
    levels(sh, v3, words, 366, [(0.0, "street")]) if False else None
    notes(
        sh,
        265,
        170,
        [
            "Dashed brown: natural ground (assumed) under the front or the back wall of the home.",
            "Planting, people and services are left out, and from the sea also the glass fences. Roof seams as modelled.",
            "Materials: bagged and limewashed block, spotted gum, matte standing-seam steel, stainless rods, glass.",
            "Glass doors to the sea and louvres take wind region C by the maker's rating (to be confirmed).",
        ],
        140,
        2.2,
    )
    sh = new("A-07", "Elevations: from the stream and from the left neighbour", "1:150", "council, builder")
    words = Words(sh)
    for k, (which, label, window, drop, along) in enumerate(
        (
            (
                "stream",
                "From the stream side (stream and stones before the house; garden wall left out)",
                (-0.3, 50.3, -3.3, 6.6),
                ("Garden wall", "Meter box"),
                lambda u: u,
            ),
            ("left", "From the left boundary (garden wall left out)", (-50.3, 0.3, -3.3, 6.6), ("Garden wall", "Meter box", "Bed along"), lambda u: -u),
        )
    ):
        oy = 188 - k * 108
        v = elevation(sh, home, which, 14, oy, 150, window, drop=drop)
        sh.text(14, oy + v.h + 5, label, 2.8, bold=True)
        below_ground(v, along)
        natural(sh, v, along)
        levels(sh, v, words, 354, [(P.A, "arriving"), (P.M, "sleeping"), (P.D, "living"), (P.U, "upper"), (ridge, "top")])
    notes(sh, 14, 52, ["Street at the left of the upper view and at the right of the lower one. Dashed brown: natural ground, assumed."], 380, 2.2)


def room_heights(home):
    """The lowest clear height of each room, as dimensions.py measured it on this model"""
    import dimensions

    got = {}
    for _, what, value, *_ in dimensions.look(home.data):
        name, _, kind = what.partition(": ")
        if kind.startswith("height, lowest"):
            got[name] = float(value)
    return got


def section(sh, home, ox, oy, scale, window, U, D, at, rooms=(), label="", marks=(), words=None, along=None, drop=(), mark_x=None, heights=None):
    """A cut through the model at depth `at` along D, looking against D"""
    heights = heights or {}
    v = Draw(sh, home, ox, oy, scale, window, U=U, V=Z, D=D)
    ids = home.pick(without=SERVICES, names=("Garden wall", "Bored pier of a boundary", "Footing beam, Garden", *drop))
    v.see(ids, near=at, far=at - 60)
    got = v.cut(ids, at)
    v.poche(got)
    if label:
        sh.text(ox, oy + v.h + 4.5, label, 3.0, bold=True)
    if along:
        natural(sh, v, along)
    for n in rooms:
        x0, x1, y0, y1, floor = P.ROOMS[n]
        u = (y0 + y1) / 2 if abs(v.U[1]) else (x0 + x1) / 2 * v.U[0]
        if not window[0] + 0.3 < u < window[1] - 0.3:
            continue
        high = heights.get(n)
        name = {
            "Parents' bath, dressing": "Parents' bath",
            "Dining, half outside": "Dining",
            "WC at the dining place": "WC",
            "Laundry, technical": "Laundry",
        }.get(n, n)
        t = name + (f"\nlowest {high * 1000:.0f}" if high else "")
        words.put(*v.P(u, floor + 1.45), t, 1.8, tries=[(0, 0), (0, 4), (0, -4), (6, 0), (-6, 0)])
    if marks:
        levels(sh, v, words, mark_x or ox + v.w + 2, marks)
    return v


def rooms_cut(axis, at):
    """Names of the rooms that a section plane x = at or y = at goes through"""
    k = 0 if axis == "x" else 2
    return [n for n, r in P.ROOMS.items() if r[k] + 0.05 < at < r[k + 1] - 0.05]


def sections(home):
    ridge = RIDGE(home)
    high = room_heights(home)
    for no, x, name, label in (
        ("A-08", 8.8, "Section A-A: through reception, court, upper room, living and pool", "A"),
        ("A-09", 17.9, "Section B-B: along the stream", "B"),
    ):
        sh = new(no, name, "1:100", "builder, council")
        words = Words(sh)
        for k, (y0, y1) in enumerate(((2.5, 27.5), (26.5, 50.5))):
            oy = 158 - k * 122
            v = section(
                sh,
                home,
                14,
                oy,
                100,
                (y0, y1, -4.2, 6.8),
                Y,
                X,
                x,
                rooms=rooms_cut("x", x),
                label=f"{label}-{label}  x = {x:.1f} m, {'street' if k == 0 else 'sea'} part, looking to the left side",
                words=words,
                heights=high,
                along=lambda u: u,
            )
            if no == "A-08":
                marks = [
                    [(P.A, "arriving"), (P.M, "sleeping"), (P.COURT, "court soil"), (P.EAVES[P.M], "eaves")],
                    [(P.D, "living"), (P.U, "upper floor"), (P.GARDEN, "garden"), (ridge, "top"), (P.SWIM_LEVEL, "pool")],
                ][k]
            else:
                marks = [
                    [(P.POOLS[0][2], "spring"), (P.POOLS[1][2], "pool 2"), (P.POOLS[2][2], "pool 3"), (P.POOLS[3][2], "pool 4")],
                    [(P.POOLS[4][2], "pool 5"), (P.POOLS[5][2], "pool 6"), (P.POOLS[6][2], "pond"), (P.A, "floor +0.20")],
                ][k]
            levels(sh, v, words, 14 + v.w + 4, marks)
        rx = 300
        title(sh, rx, 281, "Read with")
        if no == "A-08":
            x0, x1, y0, n, going = P.STAIR
            text = [
                "Dark: cut masonry. Grey: concrete. Brown: timber. Blue: glass and water. Pale: seen beyond.",
                "Below the floors: piles and beams as modelled; their sizes rest on an assumed ground (structure sheets).",
                "Floors step: arriving +0.20, sleeping −0.55, living −1.30; kitchen and living carry the upper room.",
                f"Court stair: {n + 1} risers. Over the way across the court: a roof of glass.",
                "'lowest': the lowest clear height in the room, mm, as dimensions.py measured it.",
            ]
        else:
            falls = ", ".join(f"{q * 1000:.0f}" for q in P.FALLS)
            text = [
                f"Seven pools. Falls of {falls} mm from the spring at the gate to the pond.",
                f"Water {P.DEEP_STREAM * 1000:.0f} mm deep in the stream, {P.DEEP_POND * 1000:.0f} mm in the pond (model).",
                "Return pipe, pumps and filters: water sheets. No pipe joins stream and swimming pool.",
                "Beyond the cut: the fence, the posts and the windows of the home along the stream.",
            ]
        notes(sh, rx, 272, text, 108, 2.0)
    for no, name, cuts in (
        (
            "A-10",
            "Sections C-C and E-E: across the home",
            (("C", 35.8, "parents, living, dining place, stream"), ("E", 25.7, "suite 2, court, grandparents, stream")),
        ),
        (
            "A-11",
            "Sections D-D and F-F: pool and pond; the front part",
            (("D", 44.8, "swimming pool, pond, the home behind"), ("F", 12.0, "laundry, helper, reception, entrance, stream")),
        ),
    ):
        sh = new(no, name, "1:100", "builder, council")
        words = Words(sh)
        for k, (letter, y, what) in enumerate(cuts):
            oy = 160 - k * 122
            back = letter == "D"
            U, D, at, window = (neg(X), Y, y, (-20.4, 0.4, -4.4, 6.8)) if back else (X, neg(Y), -y, (-0.4, 20.4, -4.4, 6.8))
            v = section(
                sh,
                home,
                14,
                oy,
                100,
                window,
                U,
                D,
                at,
                rooms=rooms_cut("y", y) if not back else (),
                label=f"{letter}-{letter}  y = {y:.1f} m, {what}" + (", looking to the street" if back else ", looking to the sea"),
                words=words,
                heights=high,
                along=lambda u, y=y: y,
            )
            marks = (
                [(P.GARDEN, "garden"), (P.SWIM_LEVEL, "pool water"), (P.POOLS[-1][2], "pond water"), (P.D, "living"), (ridge, "top")]
                if back
                else [(P.M, "sleeping"), (P.D, "living"), (P.U, "upper floor"), (P.A, "arriving"), (ridge, "top")]
                if letter == "C"
                else [(P.A, "arriving"), (P.M, "sleeping"), (P.D, "living"), (P.COURT, "court soil")]
                if letter == "E"
                else [(P.A, "floor"), (0.0, "street"), (P.EAVES[P.A], "eaves")]
            )
            levels(sh, v, words, 14 + v.w + 6, marks)
        rx = 300
        title(sh, rx, 281, "Read with")
        notes(
            sh,
            rx,
            272,
            [
                "Dark: cut masonry. Grey: concrete. Brown: timber. Blue: glass and water. Tan: soil.",
                f"Water: stream and pond are apart from the swimming pool by a kerb; pool water {lvl(P.SWIM_LEVEL)}, pond {lvl(P.POOLS[-1][2])}.",
                "Sizes of walls, roofs and floors: A-02 to A-04 and the details.",
            ],
            108,
            2.0,
        )


# ---- doors and windows
def schedule(home, openings):
    types = collections.defaultdict(list)
    for o in openings:
        types[o["code"]].append(o)
    codes = sorted(types, key=lambda c: (list(KIND[k][0] for k in KIND).index(re.sub(r"\d", "", c)), c))
    # drawn: one example of each type, face on, at 1:50, set in shelves from the top of the sheet
    scale = 50
    sizes = {c: (max((types[c][0]["b"] - types[c][0]["a"]) * 1000 / scale + 6, 36.0), types[c][0]["high"] * 1000 / scale + 13) for c in codes if c[0] != "O"}
    # the tallest first, each into the first shelf that has room: the fewest shelves
    shelves = []
    for code in sorted(sizes, key=lambda c: -sizes[c][1]):
        width = sizes[code][0]
        shelf = next((q for q in shelves if sum(sizes[c][0] for c in q) + width <= 398), None)
        if shelf is None:
            shelves.append([code])
        else:
            shelf.append(code)
    number, sh, top = 11, None, 0.0
    for shelf in shelves:
        high = max(sizes[c][1] for c in shelf)
        if sh is None or top - high < 33:
            number += 1
            sh, top = new(f"A-{number:02d}", "Door and window types, seen from outside", "1:50", "builder, joiner"), 283.0
        top -= high
        x = 13.0
        for code in sorted(shelf, key=codes.index):
            drawn_type(sh, home, types[code][0], code, x + sizes[code][0] / 2, top, scale)
            x += sizes[code][0]
    rows = []
    for c in codes:
        o = types[c][0]
        floors = sorted({lvl(q["w"].floor) for q in types[c]})
        rows.append((c, KIND[o["kind"]][1], f"{mm(o['b'] - o['a'])} x {mm(o['high'])}", mm(o["sill"]), o["made"], str(len(types[c])), ", ".join(floors)))
    cols_ = [("Code", 16), ("What", 110), ("Opening w x h", 46), ("Sill", 22), ("Units in the model", 118), ("No.", 16), ("Floor", 62)]
    for page in table_pages(rows, cols_, 3.15, 236):
        number += 1
        sh = new(f"A-{number:02d}", "Door and window schedule: types and sizes", "-", "builder, joiner")
        y = wrap_table(sh, 14, 282, cols_, page, size=3.15)
    notes(
        sh,
        14,
        y - 7,
        [
            "Sizes are openings in the wall; a swing door takes a leaf of 870 x 2040 (front door 1200 x 2340) so that 820 mm or more stay clear. Sold sizes and suppliers: R sheets.",
            "Heads lie at the given height or at the underside of the beam above (see the structure sheets for lintels).",
        ],
        390,
        3.0,
    )
    places = []
    for o in sorted(openings, key=lambda q: (q["w"].floor, q["code"])):
        w = o["w"]
        mid = (o["a"] + o["b"]) / 2
        line = w.lo + w.t / 2
        p = (mid, line) if w.way == "x" else (line, mid)
        off = (0, 0.4) if w.way == "x" else (0.4, 0)
        a, b = room_at(p[0] - off[0], p[1] - off[1], w.floor), room_at(p[0] + off[0], p[1] + off[1], w.floor)
        short = lambda s: (
            s.replace("Parents' bath, dressing", "Parents' bath")
            .replace("WC at the dining place", "WC (dining)")
            .replace("Dining, half outside", "Dining")
            .replace("Laundry, technical", "Laundry")
        )
        places.append((o["code"], f"{'y' if w.way == 'x' else 'x'} {w.at:.2f}", f"{o['a']:.2f}–{o['b']:.2f}", lvl(w.floor), f"{short(a)} / {short(b)}"))
    cols_ = [("Code", 14), ("Wall line", 22), ("From–to, m", 34), ("Floor", 18), ("Between", 102)]
    pages = table_pages(places, cols_, 3.0, 246)
    for k in range(0, len(pages), 2):
        number += 1
        sh = new(f"A-{number:02d}", "Door and window schedule: where each one is", "-", "builder")
        for n, page in enumerate(pages[k : k + 2]):
            wrap_table(sh, 14 + n * 200, 283, cols_, page, size=3.0)
        sh.text(14, 33.5, "Wall lines and ends: metres from the left boundary (x) and from the street (y). 'From–to' is measured along the wall.", 3.0)


def drawn_type(sh, home, o, code, cx, cy, scale):
    """One type of opening, face on, its foot 11 mm above cy"""
    wide, high = o["b"] - o["a"], o["high"]
    w, foot = o["w"], cy + 11
    along = 0 if w.way == "x" else 1
    x0, wmm, hmm = cx - wide * 500 / scale, wide * 1000 / scale, high * 1000 / scale
    names = {t[5] for t in o["things"]}
    ids = [i for i in range(len(home.name)) if home.inst[i] and home.inst[i].split("|")[1] in names]
    if o["kind"] == "slide":
        sh.rect(x0, foot, wmm, hmm, w=0.35)
        sh.text(cx, foot + hmm / 2, "leaf\nin the wall", 3.0, ha="center", c=GREY, bg=True)
    elif o["kind"] in ("glass", "servery") and o["things"]:
        n = len(o["things"])
        each = wmm / n
        for i in range(n):
            sh.rect(x0 + i * each, foot, each, hmm, fill="#b08a68", w=0.3)
            sh.rect(x0 + i * each + 1.2, foot + 1.2, each - 2.4, hmm - 2.4, fill="#d4e6ee", w=0.15)
            sh.text(x0 + (i + 0.5) * each, foot + hmm / 2, "→" if i < n / 2 else "←", 4.0, ha="center")
    elif o["kind"] in ("door", "front door"):
        # a leaf stands open in the model: draw it shut, from its own size
        _, _, _, lw, lh, _ = o["things"][0]
        sh.rect(x0, foot, wmm, hmm, w=0.35)
        at = x0 + (wide - lw) * 500 / scale
        sh.rect(at, foot, lw * 1000 / scale, lh * 1000 / scale, fill="#e3d3bd", w=0.2)
        sh.circ(at + (lw - 0.09) * 1000 / scale, foot + 1000 / scale, 1.0, w=0.3)
    elif ids:
        z = w.floor + o["sill"]
        U = (1, 0, 0) if along == 0 else (0, 1, 0)
        D = (0, -1, 0) if along == 0 else (1, 0, 0)
        v = Draw(sh, home, x0, foot, scale, (o["a"], o["b"], z, z + high), U=U, V=Z, D=D)
        v.see(ids, pale=0.3)
        sh.rect(v.ox, v.oy, v.w, v.h, w=0.35)
    sh.text(cx, cy + 7.2, f"{code}  {mm(wide)} x {mm(high)}", 3.2, ha="center", bold=True)
    sh.text(cx, cy + 2.6, f"sill {mm(o['sill'])}", 2.9, ha="center", c=GREY)
