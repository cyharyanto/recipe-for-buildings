"""Electrical, network, water and drainage of ONE unit (left), as data in metres. The right unit is the mirror image: each has
its own meters, panel, tank, pump, septic unit and network box, so nothing has to be cut or shared when the units part.

house.py turns this into solids, house_checks.py tests it, sheets draws it, quantities.py counts it.
Device: (id, kind, room, x, y, z, faces, circuit, controls/notes). `faces` is the direction the device looks: +x -x +y -y up down.
"""

import math
from project import PLOT

F1, F2, C1, C2 = 0.20, 3.30, 2.84, 6.07  # finished floors; undersides of the two ceilings. Ground floor: 2.64 m clear
SW, SO, KT = 1.20, 0.30, 1.15  # heights above floor: switches, sockets, sockets over a worktop

D = []


def dev(i, k, room, x, y, z, f, c="", n=""):
    D.append(dict(id=i, kind=k, room=room, x=x, y=y, z=z, f=f, circuit=c, note=n))


# ---- lights: S.. is the switch (and gang) that works them; a slash means two-way
L = lambda i, room, x, y, z, c, sw, k="downlight": dev(i, k, room, x, y, z, "down", c, sw)
W = lambda i, room, x, y, z, f, c, sw: dev(i, "wall light", room, x, y, z, f, c, sw)
L("L1", "R. depan", 1.0, 3.3, C1, "C1", "S1/S15/S22")
L("L2", "R. depan", 2.3, 3.9, C1, "C1", "S1/S15/S22")
L("L3", "R. depan", 1.3, 5.44, C1, "C1", "S1/S15/S22")
W("L4", "Tangga", 2.10, 8.20, F2 + 1.90, "-y", "C2", "S3/S9a")
dev("L37", "night light", "Tangga", 0.375, 6.95, 1.95, "+x", "C2", "sensor gerak, lampu malam di belokan")
W("L38", "Pintu utama", 4.21, 5.0, 2.12, "-y", "C1", "S2c")
W("L34", "Dapur", 1.35, 12.35, 2.50, "-y", "C1", "S5a")
L("L39", "R. makan", 4.95, 10.78, C1, "C1", "S2b/S5b")
L("L5", "K. mandi 1", 1.55, 9.25, C1, "C1", "S4")
L("L6", "Dapur", 1.35, 11.35, C1, "C1", "S5a")
L("L7", "Dapur", 2.1, 10.6, C1, "C1", "S5a")
L("L8", "R. keluarga", 3.8, 6.0, C1, "C1", "S2a")
L("L9", "R. keluarga", 5.0, 6.3, C1, "C1", "S2a")
L("L10", "R. keluarga", 3.8, 7.6, C1, "C1", "S2a")
L("L11", "R. keluarga", 5.0, 7.6, C1, "C1", "S2a")
L("L12", "R. makan", 4.35, 9.2, C1, "C1", "S2b/S5b")
L("L13", "R. makan", 3.45, 11.2, C1, "C1", "S2b/S5b")
L("L14", "Carport", 3.60, 3.00, 2.528, "C1", "S2c", "outdoor")
W("L15", "Halaman", 2.95, 12.5, 2.25, "+y", "C1", "S6")
L("L16", "K. tidur 2", 1.0, 3.0, C2, "C2", "S7/S17/S23")
L("L17", "K. tidur 2", 2.4, 3.9, C2, "C2", "S7/S17/S23")
L("L18", "K. tidur 2", 1.3, 5.44, C2, "C2", "S7/S17/S23")
L("L19", "K. tidur 3", 1.3, 9.25, C2, "C2", "S8/S18/S24")
L("L20", "K. tidur 3", 2.45, 10.6, C2, "C2", "S8/S18/S24")
L("L21", "K. tidur 3", 1.3, 12.0, C2, "C2", "S8/S18/S24")
L("L22", "K. tidur 4", 3.5, 10.6, C2, "C2", "S10/S19/S25")
L("L23", "K. tidur 4", 4.9, 9.2, C2, "C2", "S10/S19/S25")
L("L24", "K. tidur 4", 4.35, 12.0, C2, "C2", "S10/S19/S25")
L("L25", "K. mandi 2", 4.85, 6.35, C2, "C2", "S11")
L("L26", "Selasar", 3.4, 6.1, C2, "C2", "S9b/S16/S12b")
L("L27", "Selasar", 4.9, 7.6, C2, "C2", "S9b/S16/S12b")
L("L30", "Selasar", 3.50, 8.75, C2, "C2", "S9b/S16/S12b")
W("L28", "Balkon depan", 5.42, 5.0, F2 + 1.85, "-y", "C2", "S12a")
W("L29", "Balkon belakang", 2.90, 12.5, F2 + 1.95, "+y", "C2", "S13/S20")
W("L31", "Bawah tangga", 1.80, 8.20, 1.95, "-y", "C1", "sensor pintu")
W("L32", "K. mandi 1", 2.20, 8.30, 2.02, "+y", "C1", "S4")
W("L33", "K. mandi 2", 4.85, 7.05, F2 + 1.84, "-y", "C2", "S11")

# ---- switches: on the latch side of the door, within reach before you walk into the dark
S = lambda i, room, x, y, fl, f, c, n, h=SW: dev(i, "switch", room, x, y, fl + h, f, c, n)
S("S1", "R. depan", 2.85, 4.90, F1, "-x", "C1", "2 arah dengan S15")
S(
    "S2",
    "R. keluarga",
    3.075,
    5.225,
    F1,
    "+x",
    "C1",
    "4 gang di samping pintu utama, kotak tempel (kolom tidak dibobok), a dan d juga mengendalikan sisi kanan lewat sakelar nirkabel: a keluarga, b makan, c carport + sensor senja, d kipas",
)
S("S3", "Tangga", 2.95, 6.255, F1, "+x", "C2", "2 arah dengan S9")
S("S4", "K. mandi 1", 2.95, 8.775, F1, "+x", "C1", "1 gang; kipas menyala terus 10 menit")
S("S5", "Dapur", 2.55, 9.90, F1, "+y", "C1", "3 gang: a dapur, b makan, c kipas")
S("S6", "Halaman", 3.24, 12.35, F1, "-y", "C1", "1 gang, di samping pintu kaca halaman")
S("S7", "K. tidur 2", 2.85, 4.90, F2, "-x", "C2", "2 arah dengan S17")
S("S8", "K. tidur 3", 2.85, 9.40, F2, "-x", "C2", "2 arah dengan S18")
S("S9", "Selasar", 3.875, 7.02, F2, "-x", "C2", "2 gang, 2 arah: a tangga, b selasar", 1.34)
S("S10", "K. tidur 4", 3.93, 9.40, F2, "+y", "C2", "2 arah dengan S19")
S("S11", "K. mandi 2", 3.875, 7.02, F2, "-x", "C2", "1 gang, sisi kunci; kipas menyala terus 10 menit")
S("S12", "Selasar", 3.075, 5.225, F2, "+x", "C2", "2 gang: a balkon depan, b selasar; kotak tempel")
S("S13", "K. tidur 3", 2.60, 12.35, F2, "-y", "C2", "2 arah dengan S20, balkon belakang")
S("S16", "Selasar", 3.93, 9.30, F2, "-y", "C2", "2 arah dengan S9b")
S("S20", "K. tidur 4", 5.10, 12.35, F2, "-y", "C2", "2 arah dengan S13")
for i, room, x, y, fl, f, c in (
    ("S15", "R. depan", 0.225, 3.10, F1, "+x", "C1"),
    ("S22", "R. depan", 0.225, 4.85, F1, "+x", "C1"),
    ("S17", "K. tidur 2", 0.225, 3.10, F2, "+x", "C2"),
    ("S23", "K. tidur 2", 0.225, 4.85, F2, "+x", "C2"),
    ("S18", "K. tidur 3", 0.225, 9.50, F2, "+x", "C2"),
    ("S24", "K. tidur 3", 0.225, 11.42, F2, "+x", "C2"),
    ("S19", "K. tidur 4", 5.775, 9.92, F2, "-x", "C2"),
    ("S25", "K. tidur 4", 5.775, 11.90, F2, "-x", "C2"),
):
    S(i, room, x, y, fl, f, c, "di samping tempat tidur, 2 arah", 0.90)

# ---- sockets (double, earthed, shuttered)
P = lambda i, room, x, y, z, f, c, n="": dev(i, "socket", room, x, y, z, f, c, n)
for i, room, fl, c, pts in (
    ("a", "R. depan", F1, "C3", ((0.225, 3.10, "+x"), (0.225, 4.85, "+x"), (2.85, 3.3, "-x"))),
    ("b", "K. tidur 2", F2, "C4", ((0.225, 3.10, "+x"), (0.225, 4.85, "+x"), (2.85, 3.3, "-x"))),
    ("c", "K. tidur 3", F2, "C4", ((0.225, 9.50, "+x"), (0.225, 11.42, "+x"), (2.85, 10.2, "-x"))),
    ("d", "K. tidur 4", F2, "C4", ((5.775, 9.92, "-x"), (5.775, 11.90, "-x"), (2.95, 11.2, "+x"))),
):
    for k, (x, y, f) in enumerate(pts, 1):
        P(f"P{i}{k}", room, x, y, fl + (0.70 if k < 3 else 0.45), f, c)  # beside a bed: above the mattress
P("P20", "R. depan", 1.20, 6.20, F1 + 0.95, "-y", "C3", "meja kerja")
P("P23", "Balkon belakang", 4.88, 12.50, F2 + 0.50, "+y", "C9", "IP55")
P("P1", "R. makan", 5.775, 10.62, F1 + 0.50, "-x", "C3", "TV")
P("P2", "R. keluarga", 4.20, 5.15, F1 + SO, "+y", "C3")
P("P3", "R. makan", 2.95, 8.57, F1 + SO, "+x", "C3")
P("P4", "R. makan", 5.50, 12.35, F1 + SO, "-y", "C3")
P("P5", "Selasar", 3.875, 7.02, F2 + SO, "-x", "C4")
P("P6", "Bawah tangga", 2.42, 8.20, F1 + 1.25, "-y", "C3", "kotak jaringan")
P("P7", "Dapur", 2.25, 12.35, F1 + KT, "-y", "C5")
P("P8", "Dapur", 0.50, 12.35, F1 + KT, "-y", "C5")
P("P19", "Dapur", 2.60, 12.35, F1 + KT, "-y", "C5")
P("P16", "Dapur", 0.225, 11.90, F1 + KT, "+x", "C5")
P("P9", "Dapur", 0.225, 10.27, F1 + 1.98, "+x", "C5", "kulkas")
P("P10", "Dapur", 0.225, 11.70, F1 + 2.05, "+x", "C5", "penghisap asap")
P("P17", "Dapur", 0.225, 12.07, F1 + KT, "+x", "C10", "sakelar pemisah kompor induksi; sambungan kompor di bawah meja")
P("P11", "K. mandi 1", 2.60, 8.30, F1 + 1.30, "+y", "C3", "IP44")
P("P12", "K. mandi 2", 5.35, 7.05, F2 + 1.30, "-y", "C4", "IP44")
P("P13", "Carport", 3.00, 3.05, 0.50, "+x", "C9", "IP55")
P("P14", "Halaman", 1.81, 12.50, 0.75, "+y", "C9", "IP55, pompa")
P("P15", "Halaman", 2.92, 12.50, 1.45, "+y", "C9", "IP55, mesin cuci")
P("P18", "Balkon depan", 4.00, 5.0, F2 + 0.50, "-y", "C9", "IP55")
# ---- fixed equipment
dev("AC1", "ac", "R. depan", 2.20, 2.65, 2.555, "+y", "C7", "1/2 PK")
dev("AC2", "ac", "K. tidur 2", 2.32, 6.20, F2 + 2.47, "-y", "C6", "1/2 PK")
dev("AC3", "ac", "K. tidur 3", 2.85, 11.78, F2 + 2.15, "-x", "C6", "1/2 PK")
dev("AC4", "ac", "K. tidur 4", 5.775, 11.78, F2 + 2.15, "-x", "C6", "1/2 PK")
dev("AC5", "ac", "R. makan", 4.40, 12.35, 2.55, "-y", "C7", "1,5 PK, ruang terbuka")
dev("WH1", "heater", "K. mandi 1", 2.20, 8.30, 2.42, "+y", "C8", "pemanas listrik 15 L, 350 W, di luar pancuran, saklar pemisah")
dev("WH2", "heater 30 L", "K. mandi 2", 4.75, 7.05, F2 + 2.22, "-y", "C8", "pemanas listrik 30 L, 500 W, saklar pemisah")
dev("FN1", "ceiling fan", "R. tamu", 4.35, 6.80, C1, "down", "C1", "S2d, kipas datar, daun 2,4 m di atas lantai")
dev("FN2", "ceiling fan", "R. makan", 3.70, 10.0, C1, "down", "C1", "S5c, kipas datar")
dev("EF1", "fan", "K. mandi 1", 0.95, 9.00, C1, "down", "C1", "ke luar atap lewat pipa sendiri")
dev("EF2", "fan", "K. mandi 2", 4.35, 5.95, C2, "down", "C2", "ke luar atap lewat pipa sendiri")
dev("MDP", "panel", "R. makan", 2.95, 8.57, F1 + 1.62, "+x", "", "panel 16 modul")
dev("KWH", "meter", "Carport", 3.00, 3.60, 1.55, "+x", "", "kWh meter PLN unit ini")
dev("EV", "ev", "Carport", 3.00, 4.05, 1.10, "+x", "cadangan", "pipa D32 kosong untuk pengisi mobil listrik")
# ---- network and signals: every point is its own Cat6 run to the box
N = lambda i, room, x, y, z, f, n: dev(i, "data", room, x, y, z, f, "Cat6", n)
dev(
    "NET",
    "netbox",
    "Bawah tangga",
    2.10,
    8.20,
    F1 + 1.25,
    "-y",
    "",
    "kotak jaringan 400 x 500 berventilasi: ONT, router, switch, panel sambung; dicapai dari pintu bawah tangga",
)
N("D1", "R. makan", 5.775, 11.15, F1 + 0.50, "-x", "2 port, TV")
N("D2", "R. depan", 2.85, 3.45, F1 + 0.45, "-x", "2 port")
N("D3", "K. tidur 2", 2.85, 3.45, F2 + 0.45, "-x", "2 port")
N("D4", "K. tidur 3", 2.85, 10.05, F2 + 0.45, "-x", "2 port")
N("D5", "K. tidur 4", 2.95, 11.55, F2 + 0.45, "+x", "2 port")
dev("W1", "wifi", "R. keluarga", 4.35, 8.60, C1, "down", "Cat6", "titik akses, daya lewat kabel (PoE)")
dev("W2", "wifi", "Selasar", 3.95, 7.60, C2, "down", "Cat6", "titik akses, daya lewat kabel (PoE)")
dev("V1", "camera", "Carport", 3.00, 2.95, 2.40, "+x", "Cat6", "PoE, di bawah kanopi, arah carport dan jalan")
dev("V2", "camera", "Halaman", 3.05, 12.50, 2.62, "+y", "Cat6", "PoE, arah halaman")
dev("BEL", "bell", "Pintu depan", 4.17, 5.00, F1 + 1.35, "-y", "Cat6", "bel video, PoE")
for i, room, x, y, z in (
    ("SD1", "R. keluarga", 3.35, 8.4, C1),
    ("SD2", "Selasar", 3.4, 6.85, C2),
    ("SD3", "R. depan", 1.6, 4.0, C1),
    ("SD4", "K. tidur 2", 1.7, 4.0, C2),
    ("SD5", "K. tidur 3", 1.7, 10.6, C2),
    ("SD6", "K. tidur 4", 4.35, 10.6, C2),
    ("SD7", "Dapur", 2.2, 11.6, C1),
):
    dev(i, "smoke", room, x, y, z, "down", "baterai", "saling terhubung; dapur: panas dan gas" if i == "SD7" else "saling terhubung")

dev("SD9", "smoke", "Bawah tangga", 2.55, 8.20, 2.30, "-y", "baterai", "panas; saling terhubung")
N("D8", "R. depan", 1.42, 6.20, F1 + 0.95, "-y", "2 port, meja kerja")
DEV = D
RIGHT_TODAY = [
    dict(
        id="S21",
        kind="switch",
        room="R. TV",
        x=2.95,
        y=9.84,
        z=F1 + SW,
        f="+x",
        circuit="C1",
        note="lampu ruang TV (L6, L7, L13) sampai pemisahan; S5 kosong sampai itu",
    ),
    dict(id="SD8", kind="smoke", room="R. TV", x=4.35, y=11.6, z=C1, f="down", circuit="baterai", note="asap, selama ruang ini ruang TV; saling terhubung"),
]
CIRCUITS = [  # id, use, breaker A, wire mm2, design load W
    ("C1", "Lampu dan kipas lantai 1, luar", 6, 1.5, 320),
    ("C2", "Lampu lantai 2", 6, 1.5, 150),
    ("C3", "Stop kontak lantai 1", 16, 2.5, 1200),
    ("C4", "Stop kontak lantai 2", 16, 2.5, 1200),
    ("C5", "Dapur", 16, 2.5, 2200),
    ("C6", "AC lantai 2 (3 x 1/2 PK)", 16, 2.5, 1200),
    ("C7", "AC lantai 1 (1/2 + 1,5 PK)", 16, 2.5, 1550),
    ("C8", "Pemanas air (2 x 350 W)", 10, 2.5, 700),
    ("C9", "Pompa, carport, halaman, mesin cuci", 16, 2.5, 1100),
    ("C10", "Kompor induksi", 20, 4.0, 2800),
]
RCD = {
    "C1": "A",
    "C3": "A",
    "C5": "A",
    "C7": "A",
    "C10": "A",
    "C2": "B",
    "C4": "B",
    "C6": "B",
    "C8": "B",
    "C9": "B",
}  # which 30 mA earth-leakage switch guards it
DIVERSITY = dict(C1=0.8, C2=0.6, C3=0.3, C4=0.3, C5=0.45, C6=0.8, C7=0.6, C8=0.5, C9=0.5, C10=0.5)

# ---- pipes: (name, system, outer diameter, [points]). Falls are real: z drops along the way.
RAIN = PLOT["design_rain"]  # mm/h. ITB study of Kemayoran and Citeko shows about 160-185 at 10 years
fall = lambda z, p, q, s: z - s * math.dist(p, q)
PIPES = []


def pipe(n, sy, d, pts):
    PIPES.append(dict(name=n, sys=sy, d=d, pts=pts))


YR_, XR, XY, XS, XW = 12.95, 4.22, 4.48, 1.57, 1.73  # corridors: roof storm, yard storm, soil, water
z0 = -0.115
z1 = fall(z0, (0.50, YR_), (XR, YR_), 0.01)
z2 = fall(z1, (XR, YR_), (XR, -0.20), 0.01)
Z_ = F2 - 0.19  # cold water under the slab, above the ceiling
pipe(
    "Talang tegak belakang",
    "storm",
    0.089,
    [(0.50, 13.165, F2 + 2.53), (0.50, 13.165, F2 + 2.42), (0.50, 12.57, F2 + 2.20), (0.50, 12.57, 0.02), (0.50, YR_, z0)],
)
pipe("Storm atap belakang", "storm", 0.110, [(0.50, YR_, z0), (XR, YR_, z1), (XR, -0.20, z2)])
pipe("Storm halaman", "storm", 0.110, [(XY, 14.55, -0.130), (XY, -0.20, fall(-0.130, (XY, 14.55), (XY, -0.20), 0.01))])
pipe(
    "Talang tegak kamar depan",
    "storm",
    0.089,
    [
        (0.33, 1.835, F2 + 2.53),
        (0.33, 1.835, F2 + 2.42),
        (0.33, 2.445, F2 + 2.20),
        (0.33, 2.445, -0.20),
        (0.33, 1.90, -0.215),
        (0.21, 1.70, -0.22),
        (0.21, -0.20, -0.245),
    ],
)
pipe(
    "Talang tegak carport",
    "storm",
    0.089,
    [(3.10, 4.335, F2 + 3.70), (3.10, 4.335, F2 + 3.55), (3.10, 4.22, F2 + 3.35), (3.10, 4.22, -0.08), (3.14, 4.05, -0.20), (3.14, -0.20, -0.245)],
)
pipe("Talang kanopi", "storm", 0.060, [(3.12, 0.045, 2.36), (3.12, 0.045, -0.06)])
# balconies: a grated channel along the low edge, a gully in it, and a pipe under the slab into the downpipe
pipe("Saringan balkon belakang", "storm", 0.075, [(0.50, 13.75, F2 - 0.048), (0.50, 13.75, F2 - 0.235), (0.50, 12.57, F2 - 0.255)])
pipe("Saringan balkon depan", "storm", 0.075, [(3.30, 3.75, F2 - 0.048), (3.30, 3.75, F2 - 0.225), (3.30, 4.22, F2 - 0.235), (3.10, 4.22, F2 - 0.240)])
pipe("Saringan balkon belakang 2", "storm", 0.060, [(5.45, 13.75, F2 - 0.048), (5.45, 13.75, 0.02), (5.45, 14.46, 0.005)])
sz = lambda y: fall(-0.100, (XS, 11.95), (XS, y), 0.015)
pipe("Air kotor utama", "soil", 0.110, [(XS, 12.05, 0.10), (XS, 11.95, -0.100), (XS, 1.40, sz(1.40))])
pipe("Air kotor K. mandi 1", "soil", 0.110, [(0.53, 9.39, F1 - 0.05), (0.53, 9.39, -0.075), (XS, 9.39, -0.09)])
pipe("Pipa tegak K. mandi 2", "soil", 0.110, [(5.45, 5.45, F2 - 0.16), (5.45, 5.45, -0.055), (5.45, 6.65, -0.073), (XS, 6.65, -0.131)])
pipe("Ven K. mandi 1", "vent", 0.060, [(0.53, 9.39, -0.070), (0.445, 8.475, -0.055), (0.445, 8.475, F2 + 5.15)])
pipe("Ven K. mandi 2", "vent", 0.060, [(5.45, 5.45, F2 - 0.16), (5.45, 5.45, F2 + 4.55)])
pipe("Bekas bak dapur", "waste", 0.060, [(1.17, 12.05, 1.05), (1.17, 12.05, 0.45)])  # into the grease trap ...
pipe("Keluar perangkap lemak", "waste", 0.060, [(1.37, 12.05, 0.36), (1.47, 12.05, 0.355), (1.47, 12.05, 0.18)])  # ... and out of it on the other side
pipe("Sambungan buangan dapur, tertutup", "waste", 0.060, [(1.47, 12.05, 0.19), (1.47, 12.05, 0.12), (XS, 12.05, 0.11)])  # laid and capped in both units today
pipe("Pembersih kaki pipa K. mandi 2", "soil", 0.060, [(5.45, 5.45, 0.45), (5.345, 5.45, 0.45)])
pipe("Pembersih belokan K. mandi 2", "soil", 0.060, [(5.45, 6.65, -0.073), (5.45, 6.65, F1 - 0.012)])
pipe("Saringan lantai K. mandi 1", "waste", 0.060, [(1.21, 8.86, F1 - 0.05), (1.21, 8.86, -0.115), (XS, 8.86, -0.125)])
pipe("Wastafel K. mandi 1", "waste", 0.048, [(2.20, 8.42, 0.85), (2.20, 8.42, -0.100), (XS, 8.42, -0.120)])
pipe("Kloset K. mandi 2", "soil", 0.110, [(5.47, 6.20, F2 - 0.03), (5.47, 6.20, F2 - 0.270), (5.45, 5.45, F2 - 0.285)])
pipe("Saringan lantai K. mandi 2", "waste", 0.060, [(4.41, 5.56, F2 - 0.03), (4.41, 5.56, F2 - 0.345), (5.45, 5.45, F2 - 0.370)])
pipe("Wastafel K. mandi 2", "waste", 0.048, [(4.70, 6.98, F2 + 0.65), (4.70, 6.98, F2 - 0.330), (5.45, 5.45, F2 - 0.376)])
pipe("Mesin cuci buang", "waste", 0.048, [(3.30, 12.53, 0.85), (3.30, 12.53, -0.045), (XS, 12.53, -0.072), (XS, 11.95, -0.082)])
pipe("Buangan septik", "soil", 0.110, [(1.0, 0.34, -0.30), (1.0, -0.20, -0.306)])
pipe("Air bersih dari meter", "cold", 0.032, [(XW, 0.17, -0.25), (XW, 12.84, -0.25), (XW, 12.84, 1.34), (1.40, 12.84, 1.34)])
pipe("Hisap pompa", "cold", 0.032, [(1.30, 12.74, 0.27), (1.60, 12.62, 0.27), (1.60, 12.62, 0.55)])
pipe("Luapan tangki", "spout", 0.048, [(1.0, 13.28, 1.20), (1.0, 13.40, 1.195), (1.0, 13.40, 0.13)])
pipe(
    "Air bersih rumah",
    "cold",
    0.032,
    [
        (1.62, 12.60, 0.55),
        (1.62, 12.42, 0.55),
        (1.62, 12.42, 0.125),
        (1.62, 12.20, 0.125),
        (XW, 12.20, 0.125),
        (XW, 9.0, 0.125),
        (5.45, 9.0, 0.125),
        (5.38, 5.38, 0.125),
        (5.38, 5.38, Z_),
        (5.0, 5.38, Z_),
        (5.0, 7.10, Z_),
        (5.0, 7.10, F2 + 0.35),
    ],
)
pipe("Dingin K. mandi 1", "cold", 0.025, [(XW, 9.0, 0.125), (XW, 8.27, 0.125), (XW, 8.27, 2.0), (2.10, 8.27, 2.0), (2.10, 8.27, 2.38), (2.10, 8.36, 2.38)])
pipe("Panas wastafel K. mandi 1", "hot", 0.025, [(2.30, 8.36, 2.38), (2.30, 8.27, 2.38), (2.30, 8.27, 0.80)])
pipe("Panas pancuran K. mandi 1", "hot", 0.025, [(2.30, 8.27, 2.38), (2.30, 8.27, 2.52), (1.16, 8.27, 2.52), (1.16, 8.27, 1.15)])
pipe("Dingin pancuran K. mandi 1", "cold", 0.025, [(XW, 8.27, 1.15), (1.32, 8.27, 1.15)])
pipe("Dingin wastafel K. mandi 1", "cold", 0.025, [(XW, 8.27, 0.80), (2.13, 8.27, 0.80)])
pipe(
    "Dingin kloset K. mandi 1",
    "cold",
    0.025,
    [(XW, 9.72, 0.125), (XW, 9.85, 0.125), (0.20, 9.85, 0.125), (0.20, 9.85, 0.60), (0.20, 9.64, 0.60), (0.24, 9.64, 0.60)],
)
pipe("Sambungan air dapur, tertutup", "cold", 0.025, [(1.62, 12.42, 0.55), (1.50, 12.42, 0.55)])
pipe("Dingin bak dapur", "cold", 0.025, [(1.50, 12.42, 0.55), (1.50, 12.30, 0.55), (1.32, 12.30, 0.60), (1.32, 12.30, 1.04)])
pipe("Keran halaman", "cold", 0.025, [(1.62, 12.42, 0.55), (2.05, 12.42, 0.55), (2.05, 12.42, 0.75), (2.05, 12.53, 0.75)])
pipe("Dingin wastafel K. mandi 2", "cold", 0.025, [(5.0, 7.10, F2 + 0.80), (4.93, 7.10, F2 + 0.80)])
pipe("Dingin mesin cuci", "cold", 0.025, [(XW, 12.10, 0.125), (3.16, 12.10, 0.125), (3.16, 12.42, 0.125), (3.16, 12.42, 1.03), (3.16, 12.53, 1.03)])
pipe("Keran taman depan", "cold", 0.025, [(XW, 1.90, -0.25), (2.60, 1.90, -0.25), (2.60, 2.46, -0.25), (2.60, 2.46, 0.55)])
pipe("Semprotan kloset K. mandi 1", "cold", 0.025, [(0.55, 9.85, 0.125), (0.55, 9.85, 0.62), (0.55, 9.79, 0.62)])
pipe("Semprotan kloset K. mandi 2", "cold", 0.025, [(5.82, 6.50, F2 + 0.26), (5.82, 6.50, F2 + 0.35), (5.76, 6.50, F2 + 0.35)])
pipe("Lubang pembersih dapur", "soil", 0.110, [(XS, 12.05, 0.10), (XS, 12.05, 0.195)])
pipe(
    "Dingin K. mandi 2",
    "cold",
    0.025,
    [(5.0, 7.10, F2 + 0.35), (5.0, 7.10, F2 + 1.90), (4.85, 7.10, F2 + 1.90), (4.85, 7.10, F2 + 2.14), (4.85, 6.99, F2 + 2.14)],
)
pipe(
    "Panas K. mandi 2",
    "hot",
    0.025,
    [(4.65, 6.99, F2 + 2.14), (4.65, 7.10, F2 + 2.14), (4.65, 7.10, F2 + 2.35), (3.925, 7.10, F2 + 2.35), (3.925, 5.62, F2 + 2.35), (3.925, 5.62, F2 + 1.10)],
)
pipe("Panas wastafel K. mandi 2", "hot", 0.025, [(4.65, 7.10, F2 + 2.14), (4.65, 7.10, F2 + 0.80)])
pipe(
    "Dingin pancuran K. mandi 2",
    "cold",
    0.025,
    [(5.0, 7.10, F2 + 1.90), (5.0, 7.10, F2 + 2.42), (3.925, 7.10, F2 + 2.42), (3.925, 5.48, F2 + 2.42), (3.925, 5.48, F2 + 1.10)],
)
pipe("Dingin kloset K. mandi 2", "cold", 0.025, [(5.0, 7.10, F2 + 0.35), (5.82, 7.10, F2 + 0.35), (5.82, 6.43, F2 + 0.25), (5.76, 6.43, F2 + 0.25)])
# air out: each bathroom fan and the range hood has its own duct to the open
pipe("Udara kipas K. mandi 1", "air", 0.100, [(0.95, 9.00, C1 + 0.02), (0.95, 9.00, C1 + 0.09), (0.565, 8.595, C1 + 0.09), (0.565, 8.595, F2 + 5.05)])
pipe("Udara kipas K. mandi 2", "air", 0.100, [(4.35, 5.95, C2 + 0.02), (4.35, 5.95, F2 + 4.80)])
pipe("Udara penghisap asap", "air", 0.110, [(0.635, 11.20, 2.04), (0.635, 11.20, 2.735), (0.635, 12.62, 2.72)])
# AC line sets with their condensate drain: straight through the wall and down to the outdoor unit
pipe(
    "Pipa AC1",
    "ac",
    0.060,
    [
        (2.50, 2.78, 2.62),
        (2.72, 2.87, 2.62),
        (3.09, 2.87, 2.62),
        (3.09, 2.87, 2.95),
        (3.09, 3.86, 2.95),
        (4.10, 3.86, 2.95),
        (4.10, 4.90, 2.95),
        (4.10, 4.90, F2 + 0.30),
        (4.26, 4.80, F2 + 0.30),
    ],
)
pipe(
    "Pipa AC2",
    "ac",
    0.060,
    [
        (2.68, 6.06, F2 + 2.40),
        (2.735, 5.90, F2 + 2.385),
        (2.735, 4.00, F2 + 2.385),
        (3.06, 4.00, F2 + 2.385),
        (3.09, 4.00, F2 + 2.20),
        (3.09, 4.00, F2 - 0.42),
        (4.97, 4.00, F2 - 0.42),
        (4.97, 4.90, F2 - 0.42),
        (4.97, 4.90, F2 + 0.30),
        (5.06, 4.80, F2 + 0.30),
    ],
)
pipe("Pipa AC3", "ac", 0.060, [(2.73, 12.00, F2 + 2.12), (2.73, 12.54, F2 + 2.12), (2.73, 12.54, F2 + 0.58)])
pipe(
    "Pipa AC4", "ac", 0.060, [(5.66, 12.05, F2 + 2.12), (5.55, 12.15, F2 + 2.12), (5.55, 12.54, F2 + 2.12), (5.40, 12.54, F2 + 2.12), (5.40, 12.54, F2 + 0.58)]
)
pipe("Pipa AC5", "ac", 0.060, [(4.76, 12.30, 2.50), (4.76, 12.58, 2.49)])
# AC water: one falling pipe each, from the tray of the indoor unit to a drain; nothing drips on a wall or a path
pipe("Kondensat AC1", "cond", 0.025, [(2.58, 2.76, 2.44), (2.70, 2.86, 2.435), (3.08, 2.88, 2.42), (3.08, 2.88, -0.12), (3.14, 2.88, -0.215)])
pipe(
    "Kondensat AC2",
    "cond",
    0.025,
    [(2.70, 6.02, F2 + 2.335), (2.74, 5.90, F2 + 2.33), (2.74, 4.08, F2 + 2.30), (3.03, 4.08, F2 + 2.29), (3.03, 4.08, F2 + 0.03), (3.03, 3.78, F2 - 0.012)],
)
pipe("Kondensat AC3", "cond", 0.025, [(2.76, 11.90, F2 + 2.02), (2.70, 12.00, F2 + 2.015), (2.62, 12.54, F2 + 2.00), (2.62, 12.54, 0.03), (2.62, 14.46, 0.005)])
pipe("Kondensat AC4", "cond", 0.025, [(5.68, 11.95, F2 + 2.02), (5.60, 12.10, F2 + 2.015), (5.58, 12.54, F2 + 2.00), (5.58, 12.54, 0.03), (5.58, 14.46, 0.005)])
pipe(
    "Kondensat AC5",
    "cond",
    0.025,
    [(4.60, 12.28, 2.42), (4.60, 12.52, 2.415), (4.52, 12.52, 2.405), (4.52, 12.52, 2.36), (5.50, 12.52, 2.33), (5.50, 12.52, 0.03), (5.50, 14.46, 0.005)],
)
# empty conduits that cannot be added later without breaking floors
pipe(
    "Pipa kabel serat optik dari jalan",
    "duct",
    0.032,
    [(2.21, 0.12, -0.12), (2.21, 0.12, -0.21), (2.21, 7.90, -0.21), (2.21, 7.90, 0.125), (2.21, 8.25, 0.125), (2.21, 8.25, 1.45), (2.21, 8.16, 1.45)],
)
pipe(
    "Pipa kabel utama meter ke panel",
    "duct",
    0.032,
    [
        (2.925, 3.60, 1.45),
        (2.925, 3.60, 0.125),
        (2.60, 3.60, 0.125),
        (2.60, 7.70, 0.125),
        (3.20, 7.70, 0.125),
        (3.20, 8.60, 0.125),
        (2.90, 8.60, 0.125),
        (2.90, 8.60, 1.70),
    ],
)  # never under the wet floor
pipe(
    "Pipa kabel cadangan mobil listrik",
    "duct",
    0.032,
    [
        (2.90, 8.50, 1.70),
        (2.90, 8.50, 0.085),
        (3.14, 8.50, 0.085),
        (3.14, 7.80, 0.085),
        (2.50, 7.80, 0.085),
        (2.50, 4.05, 0.085),
        (2.925, 4.05, 0.085),
        (2.925, 4.05, 1.10),
    ],
)
# overflow spouts: if a drain clogs, the balcony spills outside, never into the room
pipe("Pancuran luapan balkon belakang", "spout", 0.048, [(1.60, 13.80, F2 + 0.015), (1.60, 14.05, F2 - 0.015)])
pipe("Pancuran luapan balkon depan", "spout", 0.048, [(4.60, 3.70, F2 + 0.015), (4.60, 3.45, F2 - 0.015)])
COLOUR = dict(
    storm="Pipe storm",
    soil="Pipe soil",
    vent="Pipe vent",
    waste="Pipe soil",
    cold="Pipe cold",
    hot="Pipe hot",
    spout="Pipe storm",
    ac="Steel",
    duct="Data",
    air="Steel",
    cond="Pipe cold",
)
KITCHEN = {
    "Bekas bak dapur",
    "Keluar perangkap lemak",
    "Dingin bak dapur",
    "Udara penghisap asap",
}  # on the right side these come with the kitchen, at the split

# Every fixture and what must reach it: (name, box x0 x1 y0 y1 z0 z1, systems). house_checks.py measures the distance.
FIXTURES = [
    ("Kloset K. mandi 1", (0.225, 0.925, 9.20, 9.58, 0.17, 0.95), ("cold", "soil")),
    ("Wastafel K. mandi 1", (1.95, 2.45, 8.30, 8.72, 0.85, 1.05), ("cold", "hot", "waste")),
    ("Pancuran K. mandi 1", (1.15, 1.35, 8.27, 8.31, 1.1, 1.2), ("cold", "hot")),
    ("Saringan lantai K. mandi 1", (1.15, 1.27, 8.80, 8.92, 0.16, 0.18), ("waste",)),
    ("Kloset K. mandi 2", (5.075, 5.775, 6.01, 6.39, F2 - 0.03, F2 + 0.77), ("cold", "soil")),
    ("Wastafel K. mandi 2", (4.60, 5.10, 6.63, 7.05, F2 + 0.65, F2 + 0.85), ("cold", "hot", "waste")),
    ("Pancuran K. mandi 2", (3.905, 3.985, 5.47, 5.63, F2 + 1.05, F2 + 1.15), ("cold", "hot")),
    ("Saringan lantai K. mandi 2", (4.35, 4.47, 5.50, 5.62, F2 - 0.04, F2 - 0.02), ("waste",)),
    ("Semprotan K. mandi 1", (0.52, 0.58, 9.74, 9.80, 0.55, 0.70), ("cold",)),
    ("Semprotan K. mandi 2", (5.71, 5.775, 6.47, 6.53, F2 + 0.28, F2 + 0.42), ("cold",)),
    ("Bak dapur", (0.92, 1.45, 11.88, 12.30, 1.05, 1.10), ("cold", "waste")),
    ("Mesin cuci", (2.76, 3.36, 12.58, 13.16, 0.10, 0.95), ("cold", "waste")),
    ("Pemanas air WH1", (2.02, 2.38, 8.30, 8.62, 2.24, 2.60), ("cold", "hot")),
    ("Pemanas air WH2", (4.525, 4.975, 6.68, 7.05, F2 + 1.995, F2 + 2.445), ("cold", "hot")),
    ("Tangki air", (0.70, 1.44, 12.60, 13.34, 0.20, 1.40), ("cold",)),
    ("Kanal balkon belakang", (0.1, 5.9, 13.70, 13.80, F2 - 0.06, F2 - 0.03), ("storm",)),
    ("Kanal balkon depan", (3.0, 5.9, 3.70, 3.80, F2 - 0.06, F2 - 0.03), ("storm",)),
]


def hydraulics():
    """Rain and pipe capacity: rational method, Manning n = 0.011 for PVC; weir flow into the gutter outlet is left to the engineer."""
    q = lambda a: a * RAIN / 3.6e6 * 1000  # l/s from m2
    cap = lambda d, s, n=0.011: math.pi * d * d / 4 * (d / 4) ** (2 / 3) * s**0.5 / n * 1000
    w = 5.85
    back, wing, liv = w * (13.225 - 7.5), 2.925 * (7.5 - 1.77), 2.925 * (7.5 - 4.27)

    def gutter(b, h, s=0.005):
        a, p = b * h * 0.8, b + 1.6 * h
        return a * (a / p) ** (2 / 3) * s**0.5 / 0.011 * 1000

    stack = lambda d: 3.15e-5 * (d * 1000) ** (8 / 3) * (0.33) ** (5 / 3) * 10  # l/s at one third full (Wyly-Eaton form)
    yard = 5.85 * 2.4
    return [
        ("Talang belakang 125 x 110", back, q(back), gutter(0.125, 0.11)),
        ("Talang kamar depan 125 x 110", wing, q(wing), gutter(0.125, 0.11)),
        ("Talang ruang keluarga 125 x 110", liv, q(liv), gutter(0.125, 0.11)),
        ("Pipa tegak belakang D3 inci (89 mm)", back + 8.2, q(back + 8.2), stack(0.080)),
        ("Pipa tanah atap belakang D110, 1%", back + 8.2, q(back + 8.2), cap(0.103, 0.01)),
        ("Saringan balkon belakang D2,5 inci", 8.2, q(8.2), cap(0.068, 0.015)),
        ("Pipa tanah halaman D110, 1%", yard, q(yard), cap(0.103, 0.01)),
        ("Pipa tegak kamar depan D3 inci", wing, q(wing), stack(0.080)),
        ("Pipa tegak carport D3 inci", liv + 2.85 * 1.4, q(liv + 2.85 * 1.4), stack(0.080)),
    ]


def power():
    tot = sum(w * DIVERSITY[c] for c, _, _, _, w in CIRCUITS)
    rows = []
    for c, use, a, mm, w in CIRCUITS:
        i = w / 220 / 0.85
        drop = 2 * 22 * i * 0.0175 / mm / 220  # 22 m: the longest run in the house
        rows.append((c, use, a, mm, w, i, i / a, drop))
    return rows, tot / 0.85


if __name__ == "__main__":
    for r in hydraulics():
        print(f"{r[0]:42} {r[1]:5.1f} m2  {r[2]:4.2f} l/s of {r[3]:5.2f}  {r[2] / r[3]:.2f}")
    rows, va = power()
    print(*[tuple(round(q, 3) if isinstance(q, float) else q for q in r) for r in rows], sep="\n")
    print("demand", round(va), "VA", len(DEV), "devices")
