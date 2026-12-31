"""Do two things share the same place? A rafter cannot pass through a beam of concrete, nor a step through the track of a door.

    through.py MODEL.json ...        what shares a place, and should not
    through.py MODEL.json --planted  does it notice a rafter in a beam, a cupboard in a wall, a lamp in a toilet ...?

Every pair of solids in the model is asked, and no list of names decides which. Some things do lie inside others: a rod in the concrete, a pipe
in its wall. allowed() says which, each with its reason. Whatever finds no reason there is a fault.
"""

import collections
import json
import re
import sys

import manifold3d
import numpy as np
import plan as P
from held import Solids, moved

DEPTH = 0.006  # metres: what a joiner planes off, or a joint takes up
JOINT = 0.15  # two timbers that are cut to each other share at most this part of the smaller one
NOTCH = 0.075  # metres: and no notch is deeper than this, or what is left of the timber does not hold
GROUND, BODY, FRAME, TIMBER = ("01", "07"), ("01", "02", "03"), ("12", "13"), "14"
METAL = ("Steel", "Stainless", "Dark metal", "Bronze green")
CAST = ("Concrete", "Reinforced concrete", "Grout", "Block")  # what is poured round something that stands there already


def service(tag):
    return "20" <= tag[:2] <= "39"


def extent(s, i):
    """The box round the whole thing of which part i is one"""
    mine = [k for k, n in enumerate(s.piece) if n == s.piece[i]]
    return s.lo[mine].min(0), s.hi[mine].max(0)


def ends_at(s, i, j):
    """Whether the pipe or duct of part j begins or ends at the thing of part i: its first or last length reaches it"""
    run = re.sub(r"[.]\d+$", "", s.piece[j])
    lengths = {int(m.group(1)): k for k, n in enumerate(s.piece) if (m := re.fullmatch(re.escape(run) + r"[.](\d+)", n))}
    if not lengths:
        return False
    lo, hi = extent(s, i)
    return any(np.all(s.lo[k] < hi + 0.03) and np.all(s.hi[k] > lo - 0.03) for k in (lengths[min(lengths)], lengths[max(lengths)]))


def ends_inside(s, i, j):
    """Whether the cable of part j has one end within the whole thing of part i. One that only passes through it goes out on the other side"""
    lo, hi = extent(s, i)
    way = int(np.argmax(s.hi[j] - s.lo[j]))
    return bool((lo[way] - 0.03 < s.lo[j][way] < hi[way] + 0.03) != (lo[way] - 0.03 < s.hi[j][way] < hi[way] + 0.03)) or bool(
        np.all(s.lo[j] > lo - 0.03) and np.all(s.hi[j] < hi + 0.03)
    )


def served(thing, lo, hi, pipe):
    """'Kitchen row' and 'C to Sink of the kitchen': the plan puts that sink within the row"""
    if thing.startswith("Small kitchen") and "Sink of the small kitchen" in pipe:  # its sink is the only one of that name
        return True
    return any(
        name in pipe
        and lo[0] - 0.1 <= at[0] <= hi[0] + 0.1
        and lo[1] - 0.1 <= at[1] <= hi[1] + 0.1
        and (thing.endswith(("row", "cupboards")) or "Cooking place" in thing)
        for name, at in P.SPOTS.items()
    )


def connects(thing, pipe):
    """'Toilet of the guests' and 'Trap of Toilet of the guests'"""
    if len(thing.split()) > 1 and thing.lower() in pipe.lower():  # "Toilet 1" and "Trap of Toilet 1"
        return True
    words = re.sub(r"[\d.,]+", "", thing).split()
    return len(words) > 1 and " ".join(words[: 2 if len(words) == 2 else 3]).lower() in re.sub(r"[\d.,]+", "", pipe).lower()


LINE = re.compile(r"(DP|SW|WS|RW|RM|VT|C|H|HR|PL|ST|AIR)\b.*\.\d+$")  # one length of a pipe, by the kind of its water
MEET = [  # kinds of water of which one leads into the other somewhere. Waste and storm water never do, and nothing reaches drinking water but its mixers
    *({"WS", other} for other in ("VT", "RM")),
    *({"SW", other} for other in ("DP", "PL", "RW", "ST", "RM")),
    *({"ST", other} for other in ("RM", "C", "RW", "PL")),
    *({"C", other} for other in ("H", "RW", "PL")),
    {"H", "HR"},
    {"RW", "DP"},
]


def line(name):
    """(what runs there, which of them): a pipe, a refrigerant line, a condensate, a duct, cables, the sleeve of one of these, a casing, or a thing"""
    if m := re.match(r"Sleeve \d+ for (.*) through ", name):
        return "sleeve", m[1].split()[0]
    if LINE.match(name):
        return "pipe", name.split()[0]
    if m := re.match(r"Refrigerant (\d)", name):
        return "refrigerant", m[1]
    for start, what in (
        ("Sleeve of the pipes", "sleeve of the cooling"),
        ("Condensate", "condensate"),
        ("Duct of", "duct"),
        ("Data conduit|Conduit|Solar cable|Bonding", "cable"),
        ("Box of hoop|Boxed|Casing|Concrete casing", "casing"),
    ):
        if re.match(start, name):
            return what, name.split(",")[0] if what == "duct" else ""
    return "thing", name


IN_LINE = re.compile(  # what sits in or on a pipe wherever that runs
    r"Valve|Check |Stop valve|Trap of|Clip of|Leak |Flap |Screen at the inlet|Flushing point|Riser |Float valve|Tundish|Air gap|Sediment|Manifold|Spreader|"
    r"Upstand of the membrane|Return inlet|Air diffuser|Irrigation valve|Post of the outdoor shower|Overflow spout"
)
STANDS_IN = {  # what stands in a box or a shaft that is drawn as its whole body, because it is made for it
    "Pumps for the waste water": "Grinder pump|Check and isolating valve of pump|High level float|Air gap of the sludge line|Lock of the lid of the waste",
    "Machines of the swimming pool, in a box": "Cartridge filter of the pool|Chlorinator of the pool|Pump of the pool|Valve |Tundish|Lining of the box",
    "Rainwater tank under the cars": "First flush pit|Submersible pressure pump|Screen at the inlet|Float valve",
}


def belongs(m, n):
    """Whether one of two things is a part of the other, by what they are called: a breaker names its board, a spindle its valve"""
    a, b = m.lower(), n.lower()
    if re.sub(r"^(the |a )", "", a) in b or re.sub(r"^(the |a )", "", b) in a or a.split(",")[0] == b.split(",")[0]:
        return True
    for x, y in ((m, n), (n, m)):
        if (q := re.match(r"Board (\S+)", x)) and y.startswith("Breaker ") and f" on {q[1]}" in y:
            return True
        if x.startswith("Downrod of the fan") and y == x.replace("Downrod", "Canopy"):
            return True
        if x.startswith("Flashed boot of the solar cable") and y.startswith("Solar cable"):
            return True
    return False


def in_place(s, i, j):
    """Whether two parts of the services, one of them a thing, may share a place: one belongs to the other, the thing sits in a pipe, or the line ends
    at it. A pipe that goes in on one side of a thing and out on the other has no business there"""
    m, n = s.piece[i], s.piece[j]
    (a, _), (b, _) = line(m), line(n)
    if "thing" not in (a, b) or "casing" in (a, b) or belongs(m, n):
        return True
    if a == b:
        return False
    if a != "thing":
        i, j, m, n, b = j, i, n, m, a
    if b == "condensate" and m.startswith("Trap of the condensate"):
        return True
    if b in ("cable", "duct", "refrigerant", "condensate"):
        return ends_at(s, i, j) or ends_inside(s, i, j) or m.startswith(("Board", "Communications", "Exhaust", "Rangehood", "Light", "Post of the step light"))
    return bool(IN_LINE.match(m)) or ends_at(s, i, j) or b == "sleeve" and m.startswith(("Channel drain", "Skimmer of the pool"))


def strangers(m, n):
    """Whether two parts of the services have nothing to do with each other: then they share no place. Two lines touch only where one leads into the
    other. "Each trade checks its own" once excused a downpipe through a power board, and cables drawn inside the lines of the cooling"""
    (a, which_a), (b, which_b) = sorted((line(m), line(n)))
    both, pipes = {a, b}, {which_a, which_b}
    if "casing" in both:  # pipes and cables lie in it or are led through its board; what somebody has to see and reach does not
        return bool(re.match("Switch|Socket|Sensor|Light|Data |Board|Call", which_b if b == "thing" else ""))
    if both <= {"pipe", "sleeve"}:
        return which_a != which_b and pipes not in MEET
    if a == b:
        return a in ("refrigerant", "duct") and which_a != which_b
    if "thing" in both:
        return (a if b == "thing" else b) in ("pipe", "refrigerant", "condensate") and bool(re.match("Board|Switch|Socket|Exhaust|Data |Sensor", which_b))
    if "condensate" in both:
        return not ("pipe" in both and pipes & {"SW", "WS"} or "sleeve" in both and pipes & {"SW", "WS"} or "sleeve of the cooling" in both)
    return both != {"refrigerant", "sleeve of the cooling"}


LIFTED = re.compile("Hatch |Cover |Lid ")  # a floor holds pipes; what somebody lifts out of it does not


def buried(s, i, j, tag):
    """A lamp or a plate that ends within a wall or within what covers it: nobody could reach it. The cable to it does lie in the wall"""
    if tag not in ("31", "32") or not s.piece[i].startswith(("Lining ", "Wall ")) or re.search("Conduit|Cable", s.piece[j]):
        return False
    lo, hi = extent(s, i)
    way = int(np.argmin(hi - lo))
    if s.piece[i].startswith("Wall "):  # a wall is drawn as its whole body: what comes out of neither side, or hardly, is lost in it
        size = s.hi[j] - s.lo[j]
        thin = size[way]
        inside = min(hi[way], s.hi[j][way]) - max(lo[way], s.lo[j][way])
        on_the_next = size[way] > 2 * size[1 - way] and way < 2  # it hangs on the wall round the corner and runs into this one with its side
        return bool(inside > (0.004 if on_the_next else 0.5 * thin))
    return bool(s.lo[j][way] < hi[way] - 0.002 and s.hi[j][way] > lo[way] + 0.002)


def thick(s, i):
    """How thick a rod is across its own axis, whatever way it runs: a plate is as thick as it is wide"""
    v = np.asarray(s.all[i].mesh.vertices, float)
    v = v - v.mean(0)
    across = v @ np.linalg.svd(v, full_matrices=False)[2].T
    return float(np.sort(np.ptp(across, axis=0))[1])


def truss(name):
    return name.startswith("Truss ")


LEFT = 0.02  # metres of wood above and below a hole in a rafter, a hip or a joist. Assumed: AS 1684 was not read


def may_be_drilled(s, i, j):
    """A truss from the factory is never drilled, a batten is not cut in two, and a rafter only across, in the middle of its height"""
    name = s.piece[i]
    if name.startswith(("Truss ", "Batten ")):
        return False
    if not name.startswith(("Rafter ", "Hip or ridge ", "Floor joist ")):
        return True
    hole = s.manifold(i) ^ s.manifold(j)
    box = hole.bounding_box()
    middle = [(box[k] + box[k + 3]) / 2 for k in range(3)]
    size = (0.004, 0.004, s.hi[i][2] - s.lo[i][2] + 1)
    here = s.manifold(i) ^ manifold3d.Manifold.cube(size, True).translate((middle[0], middle[1], (s.lo[i][2] + s.hi[i][2]) / 2))
    if here.is_empty():  # the line only grazes its side
        return True
    low, high = here.bounding_box()[2], here.bounding_box()[5]
    return box[2] - low > LEFT and high - box[5] > LEFT


def allowed(s, i, j, size, share):
    """Why these two may share a place, or None. size: of what they share, smallest first; share: the part of the smaller thing"""
    (a, b), (m, n) = sorted((s.tags[k][:2], k) for k in (i, j)), (i, j)
    (a, i), (b, j) = a, b
    m, n = (s.all[k].look["name"] for k in (i, j))
    if s.piece[i] == s.piece[j]:
        return "parts of one thing"
    if a in GROUND and b in GROUND:
        return "stones, soil and water lie in each other"
    if "Water" in (m, n) and {a, b} & {"05", "07"} == {"05", "07"}:
        return "a post stands in the water: how it meets the shell below is asked on its own"
    if a in BODY and b in BODY and size[0] < 0.21:
        return "walls and floors are built into each other as deep as a wall is thick"
    if a in BODY and b in FRAME:
        return "a wall or floor is drawn as its whole body, with its frame inside"
    if (
        a in BODY
        and service(b)
        and not LIFTED.match(s.piece[i])
        and not buried(s, i, j, b)
        and not (s.piece[i].startswith("Wall ") and "filter" in s.piece[j] and share > 0.5)
    ):
        return "pipes and cables run in walls, floors and ground, and what is exchanged does not"
    if a == "11" and service(b) and ends_at(s, i, j):
        return "the pipe begins or ends at this machine"
    if a == "07" and service(b) and not s.piece[i].startswith("Stone "):  # a loose boulder is nothing that a pipe is laid in
        return "bedded or sleeved in the shell, the rim or the gravel bed of a pool"
    if a == "09" and service(b) and served(s.piece[i], *extent(s, i), s.piece[j]):
        return "into the cupboard under the sink or around the appliance that it serves"
    if a == "08" and s.all[i].look["name"] in ("Wall", "Stone") and service(b):
        return "pipes run in the masonry of the walls at the street and along the sides"
    if a == "08" and s.piece[i].startswith("Meter box, water") and service(b):
        return "the meter and its valve in the box that is kept for them"
    if a == "11" and service(b) and any(s.piece[i].startswith(k) and (line(s.piece[j])[0] == "cable" or re.match(v, s.piece[j])) for k, v in STANDS_IN.items()):
        return "a box or shaft is drawn as its whole body, with what stands in it and on it"
    if a == "06" and b[:1] == "2" and ("VT " in s.piece[j] or "cowl of vent" in s.piece[j]):
        return "a vent goes out through ceiling and roof, in its flashing"
    if a == "06" and b[:1] == "3" and "Ceiling" in s.piece[i].title() and size[1] < 0.05 and size[2] < 0.1:
        return "a cable or a thin pipe passes through the lining, in a hole of its own size"
    if a == "06" and s.piece[j].startswith("Solar cable") and size[1] < 0.03 and size[2] < 0.1:
        return "the cable of the panels goes in through the roof, in its flashing"
    if a == "08" and service(b) and s.piece[i].startswith("Hand rail beside the ramps, post"):
        return "the posts of this rail are tubes, and the cable of the lamp in the rail runs inside"
    if a == "09" and b[:1] == "3" and size[1] < 0.045 and ends_inside(s, i, j):
        return "the cable ends at the socket in this very unit"
    if service(a) and b == "40" and s.piece[j].startswith("Tiles ") and size[0] < 0.012 and size[2] < 0.06:
        return "a pipe comes through the tiles to its tap or its trap"
    if a == "06" and b == "11" and size[1] < 0.03:
        return "a thin rod goes up through the ceiling to what carries it in the roof"
    if a in GROUND and b in ("05", "08", "09", "11"):
        return "set into the ground"
    if a in FRAME and b in FRAME and (m in CAST or n in CAST):
        return "poured in one, or a rod in the concrete"
    if a in ("08", "11") and m in CAST and (service(b) or b in FRAME) and not (s.piece[i].endswith(", shaft") or re.match("Valve|Spindle|RW drip", s.piece[j])):
        return "a base of concrete, poured round what stands in it; what is turned or exchanged is not cast in"
    if a in FRAME and service(b) and m in CAST:
        return "a sleeve in the concrete: the trade checks that it is there"
    if service(a) and service(b) and not strangers(s.piece[i], s.piece[j]) and in_place(s, i, j):
        return "lines of one kind joined, cables in one duct, or a thing with the line that it sits in or that ends there"
    if b in FRAME and n in METAL and m in METAL:
        return "steel welded to steel"
    if b in FRAME and n in METAL and thick(s, j) < 0.026:
        return "a bolt or a rod through what it holds"
    if service(b) and connects(s.piece[i], s.piece[j]):
        return "the pipe or cable that serves this very thing"
    if a == b and a in ("08", "40", "41") and share < JOINT:
        return "bars let into their rail, a lining cut to the next one"
    if a == "02" and b == "05" and m == n and share < JOINT:
        return "treads let into the beams of a stair"
    if a in ("05", *FRAME, TIMBER) and service(b) and min(size[1], thick(s, j)) < 0.045 and size[2] < 0.30:  # aslant the cut is longer, not the drill
        return "a hole drilled through a timber" if may_be_drilled(s, i, j) else None
    if (
        a in ("05", *FRAME, TIMBER)
        and b in ("05", *FRAME, TIMBER)
        and m not in CAST
        and n not in CAST
        and share < JOINT
        and (size[1] < NOTCH or truss(s.piece[i]) and truss(s.piece[j]))
    ):
        return "two timbers cut to each other, or joined by the plates of one truss"
    fitting = lambda q: re.search(r"hinge|latch|, lock|wheel|winder", q)
    pair = (s.names[i], s.names[j])
    either = lambda what: any(what in q for q in pair)
    if a in ("04", "08", "41") and b in ("04", "08", "41") and (fitting(pair[0]) or fitting(pair[1])):
        return "a hinge, a latch, a lock or a wheel is let into what it moves or holds"
    if a == "03" and (either("pleated screen") or either("track at the head")) and size[0] < 0.035:
        return "the track of a screen is let into the end of the partition that meets the glass"
    if a in ("05", "08") and b in ("05", "08") and either("ost") and (either(", rail") or either(", foot")) and size[1] < 0.075:
        return "the rails of a fence are let into their posts"
    if either("Umbrella at the pool, pole") and either("Umbrella at the pool, canvas"):
        return "the canvas is sleeved on its pole"
    if either("Rug of") and either("Low table"):
        return "a rug gives way under a leg"
    if either("base plate") and a in ("05", "08") and b in ("05", "08", "13") and size[0] < 0.009:
        return "a base plate is let into the timber that it is screwed to"
    if either("Glass fence") and size[0] < 0.013 and (a in ("02", "11", "12") or b in ("02", "11", "12")):
        return "glass stands in its channel, let into the concrete"
    if a in ("03", "06") and b in ("13", "14") and (either("Boards up to the roof") or either("Small gable")):
        return "boards and a gable are scribed round the timbers of the roof"
    if {a, b} in ({"03", "05"}, {"05", "06"}) and either("Fascia ") and share < JOINT:
        return "boards and lining are cut to the fascia that closes the eave"
    if a in ("05", "06") and b in ("05", "06") and either("Beam ") and either("Ceiling ") and size[1] <= 0.08:
        return "the lining is cut round the beam that passes up through it"
    if a == "06" and b in ("13", "14") and either("Ceiling ") and size[1] <= 0.05:
        return "the lining is cut round a timber that passes through it"
    if a == "07" and b in FRAME and n in CAST:
        return "stones bedded into the concrete shell of a pool"
    if a == "05" and b == "13" and m == "Timber" and n in ("Steel", "Stainless"):
        return "a core of steel, or its foot, let into a post of timber"
    return None


def pairs(s):
    """[(i, j, size of what they share, smallest first, volume, middle)] for all solids that share a place"""
    a, b = s.near(0.0)
    deep = (np.minimum(s.hi[a], s.hi[b]) - np.maximum(s.lo[a], s.lo[b])).min(1)
    out = []
    for i, j in zip(a[deep > DEPTH].tolist(), b[deep > DEPTH].tolist()):
        if s.is_box[i] and s.is_box[j]:
            lo, hi = np.maximum(s.lo[i], s.lo[j]), np.minimum(s.hi[i], s.hi[j])
            out.append((i, j, np.sort(hi - lo), float(np.prod(hi - lo)), (lo + hi) / 2))
            continue
        both = manifold3d.Manifold.batch_boolean([s.manifold(i), s.manifold(j)], manifold3d.OpType.Intersect)
        v = both.volume()
        if v < 1e-8 or 2 * v / both.surface_area() < DEPTH / 2:  # as thick as this, however long: a graze
            continue
        q = np.array(both.bounding_box())
        size = np.sort(q[3:] - q[:3])
        if size[0] > DEPTH:
            out.append((i, j, size, float(v), (q[:3] + q[3:]) / 2))
    return out


def faults(s):
    """[(name, name, size, middle)]: pairs that share a place without a reason, the deepest first"""
    out = []
    for i, j, size, v, mid in pairs(s):
        small = min(s.volume(i), s.volume(j))
        if not allowed(s, i, j, size, v / max(small, 1e-9)):
            out.append((s.piece[i], s.piece[j], size, mid, s.tags[i][:2], s.tags[j][:2], v))
    return sorted(out, key=lambda q: -q[2][0])


plain = lambda n: re.sub(r"[\d.,()x-]+", "#", n).strip()


def told(got):
    """The same kind of fault in one line"""
    kinds = collections.defaultdict(list)
    for q in got:
        kinds[plain(q[0]), plain(q[1])].append(q)
    lines = []
    for (a, b), v in sorted(kinds.items(), key=lambda t: -t[1][0][2][0]):
        q = v[0]
        lines.append(f"{len(v):4} x {q[4]} {a} / {q[5]} {b}: {q[2][0] * 1000:.0f} x {q[2][1] * 1000:.0f} x {q[2][2] * 1000:.0f} mm at {q[3].round(2).tolist()}")
    return lines


PLANTED = (  # what somebody moves by mistake, and by how much; or onto the nearest thing of which name, wherever that lies in this design
    ("a bed pushed into the wall", "Bed of the parents", (0, -0.15, 0)),
    ("an island in the way of the stove", "Kitchen island", (0, -1.4, 0)),
    ("a rafter that dips into what is below it", "Rafter ", (0, 0, -0.15)),
    ("a post in the track of a door", "Post ", (-0.10, 0, 0)),
    ("a car that stands in its gate", "Car", (0, -1.5, 0)),
    ("a toilet that sinks into its wall", "Toilet of the guests", (0.25, 0, 0)),
    ("a duct pushed up into the roof sheet", "Duct of ", (0, 0, 0.45)),
    ("a wardrobe higher than its ceiling", "Wardrobe of the guests", (0, 0, 0.35)),
    ("a boulder rolled onto the skimmer", "Skimmer of the pond", "Stone "),
    ("a lamp let into a timber", "Light 001", (0, 0, 0.06)),
    ("a socket behind the boards of its wall", "Socket 055", (-0.03, 0, 0)),
    ("a power board hung where a downpipe runs", "Board DB-P", "DP D"),
    ("a cable drawn inside the lines of the cooling", "Conduit ", "Refrigerant "),
    ("a truss drilled for the cable of the panels", "Solar cable", "Truss bottom chord "),
    ("a lamp screwed onto a switch", "Light ", "Switch "),
    ("a strip of light longer than its wall", "Light 159 [N11] Court", (-0.06, 0, 0)),
    ("a small lid laid over the hatch beside it", "Lid over the spindle of bottom drain 2", (-0.15, 0, 0)),
    ("a water main led through a pit of the storm water", "RW main up the side way.5", "Pit of the side way "),
)


def notices(data, s, before):
    """Faults that somebody could make, each on a copy of the model: does the check notice them?"""
    old, good = {q[:2] for q in before}, True
    for what, start, by in PLANTED:
        k = next((k for k, n in enumerate(s.names) if n.startswith(start)), None)
        if k is None:
            raise SystemExit(f"through.py: nothing is called {start!r}. Name one that is in the model.")
        if isinstance(by, str):
            middle = lambda q: (s.lo[q] + s.hi[q]) / 2
            by = tuple(min((middle(q) - middle(k) for q, n in enumerate(s.piece) if n.startswith(by)), key=lambda v: float(np.linalg.norm(v))))
        new = [q for q in faults(Solids(moved(data, s.piece[k], by))) if q[:2] not in old and s.piece[k] in q[:2]]
        good &= bool(new)
        print("noticed" if new else "MISSED ", what, "|", "; ".join(f"{q[0]} / {q[1]}" for q in new[:2]))
    return good


if __name__ == "__main__":
    ok = True
    for path in [q for q in sys.argv[1:] if not q.startswith("--")]:
        data = json.load(open(path))
        s = Solids(data)
        got = faults(s)
        print(f"=> {len(s.names)} solids, {len(got)} pairs share a place without a reason", *told(got), sep="\n")
        ok &= notices(data, s, got) if "--planted" in sys.argv else not got
    sys.exit(not ok)
