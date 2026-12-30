"""The sheets of the garden, of the ways one walks, and of what was measured against which rule.

make(model, results) adds them to sheet.SHEETS. The plants come from planting.py, the ways from walk.py, the measurements from dimensions.py,
each run on the model that is drawn.
"""

import collections
import json
import re
import textwrap

import plan as P
import planting
from draw import INK, X, Y, Z, Draw, Words, folder_of, load, neg, new, notes, run, title, wrap_table, table_pages
from shapely.geometry import box
from sheets_arch import CUT_UP, LAND_FILE, NOT_SEEN, POCHE, ZONES, _home, cut_height

GREENS = dict(
    pandanus=("PA", "#2f6b3a"),
    palm=("AP", "#1f7a4a"),
    **{"tree fern": ("TF", "#3c8c5a")},
    **{"fan palm": ("FP", "#4c9a4c")},
    ginger=("GI", "#7aa843"),
    cordyline=("CO", "#8a5d9a"),
    **{"swamp lily": ("SL", "#d08a30")},
    **{"nest fern": ("NF", "#5b9a6b")},
    **{"Cardwell lily": ("CL", "#b8b030")},
    **{"weevil lily": ("WL", "#9a9a2a")},
    **{"mat rush": ("MR", "#6c8c2a")},
    **{"flax lily": ("FL", "#3f7fb0")},
    **{"beach cabbage": ("BC", "#4fa3a3")},
    **{"morning glory": ("MG", "#b0609a")},
    violet=("VI", "#8f7fd0"),
    frangipani=("FR", "#c04040"),
    **{"native gardenia": ("GA", "#d9a7c0")},
    **{"water chestnut": ("WC", "#2f8f8f")},
    **{"water lily": ("NY", "#4f6fd0")},
)
GROUND_COVER = ("violet", "morning glory", "water chestnut")


def walls(v, home, window_y, window_x):
    """The walls of the plan, cut as on the floor plans, so that one can tell inside from outside"""
    cuttable = [i for i in range(len(home.tag)) if home.tag[i] in POCHE]
    for x0, x1, y0, y1, floor in ZONES:
        zone = box(y0, -x1, y1, -x0)
        if zone.intersects(box(window_y[0], -window_x[1], window_y[1], -window_x[0])):
            v.poche(v.cut(cuttable, floor + CUT_UP, clip=zone), w=0.1)


def make(model, results):
    home = load(results) if model is None else _home(model, results)
    plants(home)
    ways(home, folder_of(results))
    measured(home)


# ---- planting
def plants(home):
    got = planting.plants(home.data)
    bad = planting.climbable(got)
    every = collections.Counter(k for k, *_ in got)
    for no, name, window in (("L-01", "Planting plan, street half", (-0.4, 25.6)), ("L-02", "Planting plan, sea half", (24.4, 50.4))):
        sh = new(no, name, "1:100", "family, nursery")
        v = Draw(sh, home, 14, 55, 100, (*window, -20.3, 0.3), U=Y, V=neg(X), D=Z)
        ids = home.pick(without=(*NOT_SEEN, "06", "10", "14"), keep=lambda i: home.lo[i][2] < P.A + 1.9)
        v.see(ids, near=cut_height, far=-3.2, pale=0.72)
        walls(v, home, window, (-0.3, 20.3))
        words = Words(sh)
        here = [q for q in got if window[0] < q[2] < window[1]]
        for kind, x, y, high, turn in sorted(here, key=lambda q: -q[3]):
            code, colour = GREENS[kind]
            px, py = v.P(y, -x)
            wide = planting.KINDS[kind][3]
            # a spread ends at the edge of the drawing
            room = min(px - v.ox, v.ox + v.w - px, py - v.oy, v.oy + v.h - py)
            if room < 0.6:
                continue
            if kind in GROUND_COVER:
                sh.circ(px, py, 0.55, fill=colour, w=0.02, c=colour)
            elif high > 1.3:
                sh.circ(px, py, min(wide * 5, room), w=0.3, c=colour)
                sh.circ(px, py, 0.6, fill=colour, w=0.05, c=colour)
            else:
                sh.circ(px, py, min(max(0.9, wide * 3.2), room), fill=colour + "55" if len(colour) == 7 else colour, w=0.15, c=colour)
        for kind, x, y, high, turn in sorted(here, key=lambda q: -q[3]):
            if high > 1.3:
                px, py = v.P(y, -x)
                words.put(px, py + 2.4, GREENS[kind][0], 1.7, tries=[(0, 0), (0, -4.6), (3.5, -2.4), (-3.5, -2.4)], force=False, c=INK)
        for n, (x, y, t) in enumerate(
            (
                (10.0, 3.0, "Front garden"),
                (8.8, 22.0, "Court"),
                (18.5, 14.0, "Stream"),
                (7.0, 45.6, "Pool"),
                (17.0, 44.5, "Pond"),
                (7.0, 48.65, "End of the garden"),
            )
        ):
            if window[0] + 1 < y < window[1] - 1:
                words.put(*v.P(y, -x), t, 2.0, tries=[(0, 0), (0, 5), (0, -5)], force=False)
        rows = []
        onsheet = collections.Counter(k for k, *_ in here)
        for kind, about in planting.KINDS.items():
            if not onsheet[kind]:
                continue
            rows.append((kind, about))
        x0 = 14 + v.w + 8
        title(sh, x0, 281, "For the nursery")
        cols = [("Code", 10), ("Plant", 60), ("m high", 12), ("Here", 10), ("All", 10)]
        y = wrap_table(
            sh,
            x0,
            274,
            cols,
            [(GREENS[k][0], f"{a[1]} ({a[0]})", f"{a[2]:.1f}", str(onsheet[k]), str(every[k])) for k, a in rows],
            size=1.75,
        )
        for n, (k, a) in enumerate(rows):
            pass
        sh.text(x0, y - 4, "Colour of each code", 1.9, bold=True)
        for n, (k, a) in enumerate(rows):
            cx, cy = x0 + 2 + (n % 6) * 17, y - 9 - (n // 6) * 4.4
            sh.circ(cx, cy, 1.1, fill=GREENS[k][1], w=0.05, c=GREENS[k][1])
            sh.text(cx + 2.3, cy, GREENS[k][0], 1.9)
        y -= 9 + ((len(rows) - 1) // 6 + 1) * 4.4 + 3
        notes(
            sh,
            x0,
            y,
            [
                "Places, numbers and heights from planting.py on this model. A circle is the spread after some years; heights are a guess for the nursery to confirm.",
                f"{len(got)} plants in all; {len(bad)} that a child could climb near the pool fence (planting.py).",
                "Native to the Wet Tropics by the species lists of the native plants society at Cairns, except the frangipani.",
                "Palms and tall ferns stand clear of eaves. Within 0.9 m of the glass of the pool stands nothing that a child could climb.",
            ],
            102,
            1.9,
        )
    sh = new("L-03", "Planting list and what each plant does", "-", "family, nursery")
    wrap_table(
        sh,
        14,
        278,
        [("Code", 14), ("Common name", 40), ("Botanic name", 70), ("High", 14), ("Wide", 14), ("No.", 12), ("Carries a child", 36), ("What it does here", 194)],
        [(GREENS[k][0], a[1], a[0], f"{a[2]:.1f}", f"{a[3]:.1f}", str(every[k]), "yes" if a[4] else "no", a[5]) for k, a in planting.KINDS.items() if every[k]],
        size=3.8,
    )
    title(sh, 14, 90, "Where the names come from")
    notes(sh, 14, 81, [f"{n}: {u}" for n, u in planting.SOURCES.items()], 390, 3.2)


# ---- the ways one walks
def ways(home, folder):
    model_file = folder / "adults.json"
    routes, text = folder / "routes.json", folder / "walk.txt"
    # walked anew when the model is younger than the last walk
    if not routes.exists() or not text.exists() or text.stat().st_mtime < model_file.stat().st_mtime:
        run("walk.py", model_file, routes, out=text)
    got = {n: (w, m) for n, w, m in json.loads(routes.read_text(encoding="ascii"))}
    report = text.read_text(encoding="utf-8")
    sh = new("W-01", "The ways one walks, drawn on the model", "1:150", "family, council")
    v = Draw(sh, home, 14, 103, 150, (-2.0, 50.4, -20.5, 0.5), U=Y, V=neg(X), D=Z)
    v.see(home.pick(without=(*NOT_SEEN, "06", "10", "14"), keep=lambda i: home.lo[i][2] < P.A + 1.9), near=cut_height, far=-3.2, pale=0.7)
    walls(v, home, (-2.0, 50.4), (-0.5, 20.5))
    shown = [
        ("street to: Dining table", "street to the table", "#c0281c"),
        ("street to: Bed of the grandparents", "to the grandparents' bed", "#c27a10"),
        ("street to: Bed of the parents", "to the parents' bed", "#7a3fa0"),
        ("street to: Side way, at the door of suite 1", "suite 1 by its own door", "#2c7a3f"),
        ("street to: Bed of the guests", "to the guests' bed", "#0f7f86"),
        ("Driver's door, car 1 to: Second kitchen", "shopping: car to second kitchen", "#8a5a2b"),
        ("Family sofa to: Swimming pool", "from the sofa to the pool", "#1f5fa8"),
        ("Front door to: Upper room", "visitor to the upper room", "#444444"),
        ("street to: Kitchen", "to the kitchen", "#b0478a"),
        ("street to: Seat over the stream", "to the seat over the stream", "#5a8f2a"),
        ("street to: Pond", "to the pond", "#2aa3b8"),
    ]
    rows, missing = [], []
    table = {m.group(1).strip(): m for m in re.finditer(r"^(.{58}) +([\d.]+) +([\d.]+) +(\d+) +([\d.]+)  (.{0,14})", report, re.M)}
    k = 0
    for key, name, colour in shown:
        if key not in got or not got[key][0]:
            missing.append(name)
            continue
        way, m = got[key]
        sh.pl([v.P(max(y, -1.8), -x - 0.05 * (k - 5)) for x, y in way], w=0.5, c=colour)
        x, y = way[-1]
        sh.circ(*v.P(y, -x - 0.05 * (k - 5)), 1.0, fill=colour, w=0.05, c=colour)
        chair = f"{m[3]:.0f} m" if m[3] else "no"
        rows.append((name, f"{m[0]:.0f}", f"{int(m[1])}", f"{m[2]:.2f}", chair, colour))
        k += 1
    y = wrap_table(sh, 18, 98, [("Way (colour as drawn)", 72), ("m", 11), ("Steps", 15), ("Width, m", 20), ("Wheelchair", 26)], [r[:5] for r in rows], size=3.0)
    top = 98 - (3.0 * 1.45 + 1.6)
    for i, r in enumerate(rows):
        sh.line(12.6, top - (i + 0.5) * (3.0 * 1.45 + 1.2), 17.0, top - (i + 0.5) * (3.0 * 1.45 + 1.2), w=1.1, c=r[5])
    title(sh, 176, 96, "How it was walked")
    notes(
        sh,
        176,
        89,
        [
            "A body 0.60 m wide and 1.90 m tall walks through the solids of the model: walls, furniture, open doors, rails, beams, water. It climbs steps of up to 0.20 m (walk.py).",
            "The narrowest width is what the widest body still gets through, in steps of 0.10 m.",
            "Wheelchair: a body of 0.70 m without any step; 'no' means a step or the stair is on every way.",
        ],
        226,
        3.2,
    )
    # the whole result
    sh = new("W-02", "The ways one walks: every way tested, and what was found", "-", "family, council, certifier")
    lines = [m for m in table.items()]
    every = [
        (n, m.group(2), m.group(3), m.group(4), m.group(5), (re.match(r"(yes, \d+ m|no)\b", m.group(6).strip()) or [m.group(6).strip()])[0]) for n, m in lines
    ]
    cols = [("Way", 92), ("m", 11), ("straight", 18), ("steps", 15), ("width", 15), ("wheelchair", 40)]
    half = (len(every) + 1) // 2
    wrap_table(sh, 14, 283, cols, every[:half], size=3.0)
    wrap_table(sh, 213, 283, cols, every[half:], size=3.0)
    sh = new("W-03", "The ways one walks: what was found", "-", "family, council, certifier")

    def block(head):
        m = re.search(rf"^{re.escape(head)}.*?:(.*?)(?=^[A-Z]{{3,}}|\Z)", report, re.M | re.S)
        return [q.strip() for q in m.group(1).split("\n") if q.strip()] if m else None

    found = [
        (plain, block(head) or ["not reported"])
        for head, plain in (
            ("NO WAY TO", "No way to"),
            ("DIFFICULT", "Difficult: narrow (under 0.70 m) or a long way round"),
            ("THINGS that nobody can stand before", "Things nobody can stand before"),
            ("STEPS with less than 2.0 m above them", "Steps with less than 2.0 m above"),
            ("EDGES of more than 0.6 m", "Edges over 0.6 m without a rail"),
            ("WATER that a small child", "Water that a small child reaches with all water gates shut"),
        )
    ]
    seen = re.search(r"SHARE of the upper storey.*?: (\{.*\}|none)", report)
    if seen and seen.group(1) != "none":
        vals = [float(q) for q in re.findall(r": ([\d.]+)", seen.group(1))]
        said = f"Up to {max(vals):.0%} of it shows from some points of a walk past (walk.py). The brief asks for it to stay hidden: open, to be decided."
        found.append(("Upper storey seen from the far side of the street", [said]))
    x, y = 14, 281
    for plain, lines_ in found:
        parts = [p for q in lines_ for p in textwrap.wrap(q, 100)]
        if y - 6 - 4.6 * len(parts) < 36 and x == 14:
            x, y = 213, 281
        sh.text(x, y, plain, 3.6, bold=True)
        y -= 6
        for part in parts:
            sh.text(x + 2, y, part, 3.0)
            y -= 4.6
        y -= 5


# ---- what was measured
TOPIC = dict(
    siting="Siting",
    stairs="Stairs, ramps, paths",
    rails="Rails and water fences",
    glass="Windows and glass",
    doors="Doors",
    walls="Walls",
    rooms="Rooms: height, light, air",
    bath="Bathrooms and WC",
    kitchen="Kitchens",
    furniture="Furniture",
    structure="Timber and paving",
    machines="Machines",
    cars="Cars and gate",
)


def measured(home):
    import dimensions

    got = dimensions.look(home.data)
    std = json.loads(LAND_FILE.read_text(encoding="utf-8"))
    known = {}
    for v in std["values"].values():
        known[f"{v['document']}, {v['clause']}"] = v.get("known", "")
    for v in std["sold"].values():
        known[v["shop"]] = v.get("known", "shop listing")
    groups = collections.defaultdict(list)
    for topic, what, value, ok, limit, source in got:
        kind = what.split(":")[-1].strip() if ":" in what else re.sub(r"(,? (at )?[\d.]+)+$", "", what)
        kind = re.sub(r"^wall \d+, ", "", kind)
        kind = re.sub(r" \d+(\.\d+)?$", "", kind)
        sold = limit.startswith("nearest sold") or topic in ("furniture", "kitchen", "machines", "cars", "structure")
        groups[(topic, kind if not sold else kind, source)].append((value, ok, limit, what))
    rows = []
    for (topic, kind, source), lines in groups.items():
        numbers = []
        for v, *_ in lines:
            try:
                numbers.append(float(v))
            except ValueError:
                pass
        if len(numbers) == len(lines):
            value = f"{numbers[0]:g}" if len(set(numbers)) == 1 else f"{min(numbers):g} to {max(numbers):g}"
        else:
            distinct = list(dict.fromkeys(v for v, *_ in lines))
            value = "; ".join(distinct[:3]) + (f" and {len(distinct) - 3} more" if len(distinct) > 3 else "")
        limits = list(dict.fromkeys(re.sub(r"; made:.*", "", q[2]) for q in lines))
        limit = limits[0] if len(limits) == 1 else "the sizes of the shops" if limits[0].startswith("nearest sold") else "; ".join(limits[:2])
        made = next((q[2].split("; made: ")[1] for q in lines if "; made: " in q[2]), "")
        if made:
            limit = f"made to measure: {made}"
        bad = sum(not q[1] for q in lines)
        rows.append((TOPIC.get(topic, topic), kind, str(len(lines)), value, limit, f"{source} [{known.get(source, '?')}]", "no" if bad else "yes"))
    wrong = sum(not q[3] for q in got)
    cols = [("Subject", 30), ("Measured", 76), ("No.", 9), ("Found (m or mm)", 56), ("Limit or size", 72), ("Source [how known]", 140), ("Fits", 9)]
    size = 3.0
    pages = table_pages(rows, cols, size, 236)
    for k, page in enumerate(pages, 1):
        no = f"R-{k:02d}"  # R as in rules. M is the cooling, in the sheets of power and light
        sh = new(no, f"Measured on the model against rules and shop sizes, {k} of {len(pages)}", "-", "council, certifier, builder")
        title(
            sh,
            14,
            281,
            f"{len(got)} dimensions measured by dimensions.py on this model; {wrong} do not fit" if k == 1 else "Measured, continued",
            "Figures in metres or millimetres as each line was measured. 'quoted' = from a page that quotes the rule; the texts of the standards were not read."
            if k == 1
            else "",
        )
        wrap_table(sh, 14, 268, cols, page, size=size)
