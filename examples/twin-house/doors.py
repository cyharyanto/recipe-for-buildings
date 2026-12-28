"""The hinged doors of ONE unit (left), as data: what each is made of, its real leaf and frame, and how it swings.

Standard sizes first: openings are 800 or 900 wide as in SNI 03-0675-1989, and windows have its widths and heights. What leaves the
standard says why in `because`, and a check refuses it otherwise.
Opening in the wall = leaf + 2 frames of 45 mm + 10 mm play; height = leaf + 45 mm frame + 5 mm. house.py cuts that hole and
builds frame, leaf, hinges and handle; house_checks sweeps the leaf through its whole arc against everything else in the house.
ax: axis across the wall (0 = x). w: the two wall faces. o: opening along the wall. hinge: which end. way: side it opens to.
"""

import math
from shapely.geometry import Polygon, box

from levels import F1, F2

FR, PLAY = 0.045, 0.010
SOLID, ENG, WET, ALU = "Kayu solid", "Engineered", "Tahan air", "Aluminium"
SPEC = {
    SOLID: ("kayu keras (mis. merbau) kering oven, panel, cat luar; kusen kayu solid; engsel 4 bh, kunci tanam 3 titik", 0.040, "Door solid wood"),
    ENG: ("rangka kayu laminasi, isi honeycomb/tubular, muka HDF atau veneer; kusen engineered; engsel 3 bh", 0.036, "Door engineered"),
    WET: ("WPC/PVC tahan air seluruhnya, termasuk kusen; celah bawah 20 mm untuk udara masuk; kunci bisa dibuka dari luar", 0.035, "Door waterproof"),
    ALU: ("Aluminium powder coating, kaca tempered 5 mm buram, karet cuaca, ambang bawah; kunci tanam", 0.040, "Frame dark"),
}

# When a door hangs: A left unit, B right unit; t today, s after the split
ALL = {"At", "As", "Bt", "Bs"}

# The standard counts openings of 2000, 2100 and 2400; shops sell leaves by their own height, and frame and play come on top
TALLER = "shops sell leaves of 2000 and 2100, and the frame with its play comes on top"


def D(id, name, label, room, ax, w, o, z, hinge, way, kind, h=2.10, use=ALL, upto=90, because=""):
    lw = round(o[1] - o[0] - 2 * FR - PLAY, 3)
    return dict(
        id=id,
        name=name,
        label=label,
        room=room,
        ax=ax,
        w=w,
        o=o,
        z=z,
        hinge=hinge,
        way=way,
        kind=kind,
        lw=lw,
        lh=h,
        t=SPEC[kind][1],
        top=round(z + h + FR + 0.005, 3),
        use=set(use),
        upto=upto,
        because=because,
    )


DOORS = [
    D(
        "P1",
        "Front door",
        "Pintu utama",
        "R. keluarga",
        1,
        (5.0, 5.15),
        (3.10, 4.10),
        F1,
        "hi",
        1,
        SOLID,
        use=("At", "As", "Bs"),
        because="a leaf of 900 is what shops sell for a front door, and furniture has to come in",
    ),
    D("P3", "Front bedroom door", "Pintu K. tidur 1", "R. depan", 0, (2.85, 2.95), (5.30, 6.20), F1, "hi", -1, ENG, use=("As", "Bt", "Bs")),
    D("P4", "Bathroom door", "Pintu K. mandi 1", "K. mandi 1", 0, (2.85, 2.95), (8.83, 9.73), F1, "hi", 1, WET),
    D("P5", "Upper front bedroom door", "Pintu K. tidur 2", "K. tidur 2", 0, (2.85, 2.95), (5.30, 6.20), F2, "hi", -1, ENG),
    D("P6", "Upper back bedroom door", "Pintu K. tidur 3", "K. tidur 3", 0, (2.85, 2.95), (8.42, 9.32), F2, "lo", -1, ENG),
    D("P7", "Upper garden bedroom door", "Pintu K. tidur 4", "K. tidur 4", 1, (9.30, 9.40), (2.97, 3.87), F2, "lo", 1, ENG),
    D("P8", "Upper bath door", "Pintu K. mandi 2", "K. mandi 2", 0, (3.875, 3.975), (6.05, 6.95), F2, "lo", -1, WET, upto=180),
    D("P10", "Under-stair door", "Pintu bawah tangga / gudang", "R. keluarga", 0, (2.85, 2.95), (7.27, 8.07), F1, "hi", 1, ENG, h=1.95),
    D("P11", "Hall balcony door", "Pintu balkon depan", "Selasar", 1, (5.0, 5.15), (3.075, 3.875), F2 + 0.05, "lo", -1, ALU, h=2.00),
]
BY = {d["name"]: d for d in DOORS}


def hole(name):
    d = BY[name]
    return (*d["o"], d["top"])


def hinge(d):
    """The point the leaf turns about: at the wall face it opens towards. Returns ((x, y), direction of the closed leaf along the wall)."""
    e = d["o"][0] + FR + PLAY / 2 if d["hinge"] == "lo" else d["o"][1] - FR - PLAY / 2
    f = d["w"][1] if d["way"] > 0 else d["w"][0]
    return ((f, e) if d["ax"] == 0 else (e, f)), (1 if d["hinge"] == "lo" else -1)


def sweep(d, upto=None, grow=0.0):
    """Plan of everything the leaf passes over, from the hinge: a quarter circle, or a half where it folds flat against the wall."""
    upto = upto or d["upto"]
    steps = upto // 3
    (hx, hy), s = hinge(d)
    r = d["lw"] + grow
    pts = [(hx, hy)]
    for i in range(steps + 1):
        a = math.radians(upto * i / steps)
        u, v = s * r * math.cos(a), d["way"] * r * math.sin(a)
        pts.append((hx + v, hy + u) if d["ax"] == 0 else (hx + u, hy + v))
    return Polygon(pts)


def leaf_open(d):
    """Plan of the leaf standing fully open: at 90 degrees, or folded flat against the wall."""
    if d["upto"] == 180:
        (hx, hy), s = hinge(d)
        L, T_ = -s * d["lw"], d["way"] * d["t"]
        return (
            box(min(hx, hx + T_), min(hy, hy + L), max(hx, hx + T_), max(hy, hy + L))
            if d["ax"] == 0
            else box(min(hx, hx + L), min(hy, hy + T_), max(hx, hx + L), max(hy, hy + T_))
        )
    (hx, hy), s = hinge(d)
    a, b = (0, s * d["t"]), (0, d["way"] * d["lw"])
    return (
        box(min(hx, hx + b[1]), min(hy, hy + a[1]), max(hx, hx + b[1]), max(hy, hy + a[1]))
        if d["ax"] == 0
        else box(min(hx, hx + a[1]), min(hy, hy + b[1]), max(hx, hx + a[1]), max(hy, hy + b[1]))
    )


# Windows and sliding glass doors: outer face of the wall, x0, x1, z0, z1, panes, kind. Widths from SNI 03-0675-1989 (600, 900, 1500, 2100 ...)
WINDOWS = {
    "Front bedroom window": (2.5, 0.75, 2.25, 0.85, 2.35, 2, "Window, sliding"),
    "Living window": (5.0, 4.28, 5.18, 0.85, 2.35, 1, "Window, casement"),
    "Kitchen window": (12.35, 0.60, 2.10, 1.30, 2.20, 2, "Window, sliding"),
    "Glass doors to the garden": (12.35, 3.32, 5.42, F1, F1 + 2.1, 3, "Glass door, sliding, two of three panes open"),
    "Upper front bedroom window": (2.5, 0.75, 2.25, F2 + 0.90, F2 + 2.10, 2, "Window, sliding"),
    "Upper bath window": (5.0, 4.35, 5.25, F2 + 1.50, F2 + 2.10, 1, "Window, fixed, obscured glass"),
    "Upper glass doors, back bedroom": (12.35, 0.85, 2.35, F2 + 0.05, F2 + 2.15, 2, "Glass door, sliding"),
    "Upper glass doors, garden bedroom": (12.35, 3.25, 4.75, F2 + 0.05, F2 + 2.15, 2, "Glass door, sliding"),
}


def gap(name, below=0):
    y, x0, x1, z0, z1, *_ = WINDOWS[name]
    return box(x0, z0 - below - (0.01 if z0 in (F1,) or below else 0), x1, z1)


# room -> (unit, floor, rectangles, places a person must be able to reach from the door)
ROOMS = {
    "R. depan (kiri)": ("A", F1, [(0.225, 2.85, 2.65, 6.20)], [(2.3, 3.4)]),
    "K. tidur 1 (kanan)": ("B", F1, [(0.225, 2.85, 2.65, 6.20)], [(2.5, 3.4), (1.2, 5.1)]),
    "K. mandi 1": ("A", F1, [(0.225, 2.85, 8.30, 9.80)], [(1.2, 8.95), (2.2, 9.05), (1.2, 9.40)]),
    "R. TV (kanan)": ("B", F1, [(0.225, 2.85, 9.90, 12.35), (2.85, 5.775, 9.90, 12.35)], [(4.4, 12.0), (4.4, 10.7), (1.5, 11.2), (4.4, 9.95)]),
    "K. tidur 2": ("A", F2, [(0.225, 2.85, 2.65, 6.20)], [(2.5, 3.4), (1.2, 5.1)]),
    "K. tidur 3": ("A", F2, [(0.225, 2.85, 8.30, 12.35)], [(1.2, 9.4), (2.5, 11.0), (1.6, 12.1)]),
    "K. tidur 4": ("A", F2, [(2.95, 5.775, 9.40, 12.35), (4.075, 5.775, 8.15, 9.40)], [(4.9, 9.3), (3.4, 11.5), (4.0, 12.1)]),
    "K. mandi 2": ("A", F2, [(3.975, 5.775, 5.15, 7.05)], [(4.35, 5.55), (4.85, 6.3), (4.75, 6.2)]),
}
