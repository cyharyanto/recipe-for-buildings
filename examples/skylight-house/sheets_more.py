"""Sheets that an engineer and a builder ask for beside the plans: the other section, doors as they look, every bar of the slabs, joints, forces, cutting
list, materials, and each kind of electric point by itself. Called by sheets.py, whose drawing tools come in as `base`.

Everything is taken from the solids, the list of bars, the calculation and the quantities.
"""

import collections
import math
import textwrap

import bars
import concrete as rc
import frame as fr
import layers as ly
import matplotlib.pyplot as plt
import numpy as np
import plan
import quantities
import services
import units
from levels import BACK, BALCONY, BORDER, COL, DEPTH, EDGE, F1, F2, FRONT, GAP, LINES, ROOF, ROWS, SLAB1, SLAB2, STAIR, WIDTH, x_of
from shapely.geometry import LineString, MultiPoint, Polygon, box
from sheet import BLUE, BROWN, GREEN, GREY, INK, RED, Sheet, View
from units import AFTER


class Front:
    """The first page: one picture, and what this is"""

    no, title = "0", "Sampul"

    def __init__(s, picture, design, date):
        img = plt.imread(picture)
        s.fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
        ax = s.fig.add_axes((0, 0, 1, 1))
        ax.set_xlim(0, 420)
        ax.set_ylim(0, 297)
        ax.axis("off")
        h, w = img.shape[:2]
        k = max(420 / w, (297 - 22) / h)  # it fills the page, and what is too much is cut off above and at the sides
        ax.imshow(img, extent=(210 - w * k / 2, 210 + w * k / 2, 22, 22 + h * k), aspect="auto", zorder=0)
        ax.set_xlim(0, 420)
        ax.set_ylim(0, 297)
        ax.add_patch(plt.Rectangle((0, 0), 420, 22, fc="#1c2a35", ec="none"))
        t = lambda x, q, size, **k: ax.text(x, 11, q, fontsize=size, color="white", va="center", **k)
        t(20, "Rumah Skylight, 2 x (6 x 15 m)", 15, fontweight="bold")
        t(210, f"Gambar bangunan dasar, desain {design}, {date}", 10, ha="center")
        ax.text(400, 11, "Draf untuk review, bukan untuk pelaksanaan", fontsize=10.5, color="#f0a08c", va="center", ha="right", fontweight="bold")


def places(pictures):
    """What it is like to be there. pictures: [(file, title, words)]"""
    s = Sheet("G-03", "Suasana rumah", "-")
    w, h = 128, 85.4
    for i, (f, title, words) in enumerate(pictures[:6]):
        x, y = 14 + (i % 3) * (w + 5), 194 - (i // 3) * (h + 26)
        s.ax.imshow(plt.imread(f), extent=(x, x + w, y, y + h), aspect="auto", zorder=0)
        s.text(x, y - 4.5, title, 3, bold=True)
        for j, q in enumerate(textwrap.wrap(words, 88)):
            s.text(x, y - 9.5 - 4 * j, q, 2.3, c=GREY)
    s.ax.set_xlim(0, 420)
    s.ax.set_ylim(0, 297)
    s.text(
        14,
        50,
        "Ilustrasi dari model yang sama: ruang, ukuran, jendela, dan letak perabot benar. Bahan, kain, tanaman, dan barang kecil adalah contoh. Digambar tanpa rumah tetangga;",
        2.4,
    )
    s.text(14, 45.5, "bila ketiga sisi terbangun setinggi 8 m, dapur dan kamar bawah lebih gelap daripada gambar ini (lihat G-01).", 2.4)
    return s


# ---- architecture
def cross_section(base, at=8.25):
    """Both halves cut across, through the stair and the family room, looking to the garden"""
    s = Sheet("A-05", "Potongan melintang lewat tangga dan ruang keluarga", "1:50")
    v = View(s, 60, 62, 50, v0=-0.75)
    out = []
    for q in base.shown("today", hide=ly.numbers(ly.POWER, ly.NET, ly.SWITCH, ly.STORM, ly.WASTE, ly.WATER)):
        if q.lo[1] < at < q.hi[1]:
            sec = q.mesh.section(plane_origin=[0, at, 0], plane_normal=[0, 1, 0])
            for r in sec.discrete if sec is not None else ():
                g = Polygon(np.asarray(r)[:, [0, 2]])
                if g.is_valid and g.area > 1e-6:
                    out.append((99 + g.area * 1e-6, g, q.tag in (ly.FRAME, ly.WALLS, ly.FLOOR, ly.LAND), base.colour(q, 0.2)))
        elif at < q.lo[1] < at + 4.3:
            out.append((-q.lo[1], MultiPoint(q.mesh.vertices[:, [0, 2]]).convex_hull, False, base.colour(q, 0.75)))
    for _, g, cut, c in sorted(out, key=lambda q: q[0]):
        if g.geom_type == "Polygon" and g.area > 1e-4:
            v.s.poly([v.P(x, max(z, -0.72)) for x, z in g.exterior.coords[:-1]], "#5a5f63" if cut else c, 0.25 if cut else 0.05, INK if cut else GREY)
    for z, n in ((F1, "+0,25"), (F2, "+3,49"), (ROOF, "+6,64")):
        v.line((WIDTH + 0.1, z), (WIDTH + 0.5, z), w=0.15)
        v.text(WIDTH + 0.12, z + 0.14, n, 2.2)
    v.dim([0, GAP, 6 - GAP, 6 + GAP, WIDTH - GAP, WIDTH], 52, size=2.1)
    v.dim([F1, F1 + 2.6, SLAB2, plan.CEIL2, ROOF], 53, axis="v", size=2.1)
    v.text(0, 8.75, f"POTONGAN pada y = {at:.2f} m dari jalan, melihat ke taman", 3.2, bold=True)
    s.head(322, 262, "Yang terlihat")
    s.notes(
        322,
        250,
        [
            "Kiri: tangga rumah hari ini.",
            "Kanan: ruang keluarga setinggi dua lantai di bawah kaca atap. Tangga kedua kelak naik tepat di sini; tidak ada lantai yang harus dibuka.",
            f"Di antara kedua unit celah {2 * GAP * 1000:.0f} mm untuk gempa, ditutup panel yang lepas di satu sisi.",
            "Lubang di lantai atas dijaga pagar 1,10 m dengan jeruji rapat.",
        ],
        2.5,
        84,
    )
    return s


def doors_drawn(base):
    """Every door and window as it looks from the side where one stands before it"""
    s = Sheet("A-07", "Tampak pintu dan jendela", "1:40")
    x, y, n = 22, 196, 0
    for w in plan.WALLS:
        for o in w.openings:
            if o.kind in ("gap", "wardrobe", "duct", "vent"):
                continue
            own = [q for q in base.shown("today", "L") if q.name == o.name or q.name.startswith(o.name + " ")]
            k = 0 if w.along == "u" else 1
            wide = o.b - o.a
            step = max(wide, 0.9) * 25 + (38 if o.kind == "sliding" else 15)
            if x + step > 405:
                x, y = 22, y - 92
            floor = F1 if w.z[0] < 1 else F2
            c = x_of("L", (o.a + o.b) / 2) if k == 0 else (o.a + o.b) / 2
            v = View(s, x, y, 40, u0=c - wide / 2, v0=floor)
            v.line((c - max(wide, 0.9) / 2 - 0.1, floor), (c + max(wide, 0.9) / 2 + 0.1, floor), w=0.35)
            for q in sorted(own, key=lambda q: q.mesh.volume, reverse=True):
                a, b = q.lo[k], q.hi[k]
                if o.kind in ("entrance", "hinged", "garden") and " leaf" in f" {q.name}":  # drawn shut, though the model has it open
                    if q.name not in (f"{o.name} leaf", f"{o.name} second leaf") and " mark " not in q.name:
                        continue
                    r = 0.90 if o.kind == "entrance" and "second" not in q.name else wide - 0.08 if o.kind != "entrance" else wide - 0.98
                    a = c - wide / 2 + 0.045 if "second" not in q.name else c + wide / 2 - 0.045 - r
                    b = a + r
                if o.kind == "sliding" and "lock" in q.name or "handle 2" in q.name:
                    continue
                if o.kind == "sliding" and q.name == f"{o.name} leaf":
                    a, b = c - wide / 2 - 0.02, c + wide / 2 + 0.02
                if b - a < 0.004 or q.name.endswith(("mesh", "screen")):
                    continue
                v.rect(a, b, q.lo[2], q.hi[2], fill=base.colour(q, 0.35), w=0.12)
            v.dim([c - wide / 2, c + wide / 2], y - 6, size=1.9)
            s.text(x + wide * 12.5, y + (o.z1) * 25 + 5, o.name, 3.2, ha="center", bold=True)
            s.text(x + wide * 12.5, y - 12, f"{wide * 1000:.0f} x {(o.z1 - o.z0) * 1000:.0f}", 2.1, ha="center")
            s.text(x + wide * 12.5, y - 16, f"bawah {o.z0 * 1000:+.0f}" if o.z0 else "dari lantai", 1.9, ha="center", c=GREY)
            x += step
            n += 1
    s.notes(
        22,
        62,
        [
            "Unit kiri; unit kanan cerminannya. Daun digambar tertutup, dilihat dari jalan ke arah taman.",
            "Semua jendela: kaca di luar, kasa baja halus di dalam rangka. Kasa itu menahan nyamuk, tangan dari luar, dan anak dari dalam; kekuatannya harus dinyatakan pembuatnya. Pada J8 separuhnya terbuka dari dalam tanpa kunci.",
            "Ukuran lubang menurut SNI 03-0675-1989; daftar dan ruang bersihnya di A-06.",
        ],
        2.5,
        370,
    )
    return s


# ---- structure
def mesh_plan(no, title, member, z_mid, y_rng, notes, holes=(), scale=50):
    """The bars of a slab, layer by layer, as they lie"""
    s = Sheet(no, title, f"1:{scale}")
    for ox, up, name in ((34, False, "TULANGAN BAWAH"), (190, True, "TULANGAN ATAS")):
        v = View(s, ox, 46, scale, v0=y_rng[0])
        a, b = (fr.EDGE_OF_RAFT[0], 6 - fr.EDGE_OF_RAFT[0]) if member == "PR1" else (GAP, 6 - GAP)
        v.rect(a, b, *y_rng, fill="#f6f6f4", w=0.4)
        for u in LINES.values():
            for y in ROWS.values():
                v.rect(u - COL / 2, u + COL / 2, y - COL / 2, y + COL / 2, fill="#4a4f52", w=0.2)
        for u0, y0, u1, y1 in holes:
            v.rect(u0, u1, y0, y1, fill="white", w=0.3, c=RED)
        for q in bars.bars:
            if q["member"] != member or (np.mean([p[2] for p in q["pts"]]) > z_mid) != up:
                continue
            v.pl([(p[0], p[1]) for p in q["pts"]], w=0.13, c=BLUE if q["label"] == "arah y" else BROWN)
        v.grid({k: u for k, u in LINES.items()}, {str(k): y for k, y in ROWS.items()}, (-0.15, 6.05), (y_rng[0] - 0.15, y_rng[1] + 0.2), r=2.6)
        v.text(0.1, y_rng[1] + 0.75, name, 3.2, bold=True)
        v.dim([a, LINES["A"], LINES["B"], b], 38, size=1.9)
    s.head(336, 281, "Tulangan")
    y = s.notes(336, 270, notes, 2.4, 70)
    for i, (t, c) in enumerate((("sepanjang lebar unit (x)", BROWN), ("dari jalan ke taman (y)", BLUE), ("lubang", RED))):
        s.line(336, y - 6 - 5 * i, 346, y - 6 - 5 * i, w=0.6, c=c)
        s.text(349, y - 6 - 5 * i, t, 2.3)
    return s


def slab_bars():
    P = rc.PLAT
    return mesh_plan(
        "S-03",
        "Penulangan pelat lantai 2",
        "P1",
        SLAB2 - fr.SLAB / 2,
        (BALCONY, BACK),
        [
            f"Pelat {P['h']} mm, D{P['d']}-{P['s']} dua arah, atas dan bawah, setiap batang dari model.",
            "Batang bawah masuk ke balok sampai lewat tengahnya.",
            "Di lubang pipa batang berhenti, dan di sampingnya ada batang tambahan. Tambahan di keempat sisi lubang tangga dipikul balok di sana; insinyur memutuskan apakah sudutnya perlu lebih.",
            "Balkon menggantung dari batang atas: injakan saat mengecor menurunkannya. Pakai kaki ayam, periksa selimut 20 mm.",
        ],
        [(bars.HOLE[0], bars.HOLE[2], bars.HOLE[1], bars.HOLE[3]), *services.HOLES_FLOOR.values()],
    )


def raft_bars():
    R = rc.RAKIT
    y = (FRONT - fr.EDGE_OF_RAFT[1], BACK + fr.EDGE_OF_RAFT[1])
    return mesh_plan(
        "S-04",
        "Penulangan pelat rakit",
        "PR1",
        SLAB1 - fr.RAFT / 2,
        y,
        [
            f"Pelat {fr.RAFT * 1000:.0f} mm, D{R['d']}-{R['s']} dua arah, atas dan bawah.",
            "Tulangan rusuk di S-07; rusuk dicor bersama pelat.",
            "Lubang pipa: batang berhenti di depannya, dan di sampingnya ada batang tambahan.",
            "Lantai kerja 50 mm; selimut bawah 75 mm bila langsung di tanah.",
        ],
        list(services.HOLES_RAFT.values()),
    )


def frame_across():
    s = Sheet("S-06", "Portal as 2, setiap batang dari model", "1:40")
    v = View(s, 60, 42, 40, v0=-0.62)
    y2 = ROWS[2]
    rib = min((q for q in bars.solids if q["name"].startswith("RR1 melintang")), key=lambda q: abs((q["b"][2] + q["b"][3]) / 2 - y2))["name"]
    names = (rib, "K1 A2", "K1 B2", "B1 as 2", "RB1 as 2")
    slab = next(q for q in bars.solids if q["name"] == "PR1")["b"]
    v.rect(slab[0], slab[1], slab[4], slab[5], fill="#f2f3f2", w=0.3)
    for q in bars.solids:
        x0, x1, _, _, z0, z1 = q["b"]
        if q["name"] in names:
            v.rect(x0, x1, z0, z1, fill="#f2f3f2", w=0.3)
    tone = {"Kolom": BROWN, "Balok lantai": BLUE, "Balok atap": BLUE, "Rusuk rakit": GREEN}
    for name in names:
        for q in (b for b in bars.bars if b["member"] == name):
            p = [(a[0], a[2]) for a in q["pts"]]
            p += p[:1] if q["closed"] else []
            if q["kind"].startswith("Sengkang"):
                a, b = np.min(p, 0), np.max(p, 0)
                v.line(a, b, w=0.05, c=GREY)
            else:
                v.pl(p, w=0.25, c=tone[q["kind"]])
    v.dim([LINES["A"], LINES["B"]], 36, size=2.1)
    v.dim([SLAB1 - fr.RIB[1], SLAB1, SLAB2, ROOF], 50, axis="v", size=2.1)
    v.text(0.1, ROOF + 0.55, "PORTAL AS 2, melihat ke taman", 3.2, bold=True)
    s.head(240, 281, "Balok dan kolom")
    F = rc.FAM
    rows = [
        (
            n,
            f"{F[k]['b']} x {F[k]['h']}",
            f"{F[k]['top'][0]}D{F[k]['top'][1]}",
            f"{F[k]['bot'][0]}D{F[k]['bot'][1]}",
            "-".join(map(str, (f"{F[k]['side'][0]}D{F[k]['side'][1]}",))) if F[k].get("side") and F[k]["side"][0] else "-",
            f"D10-{F[k]['s1']} / {F[k]['s2']}",
        )
        for n, k in (("B1", "B"), ("RB1", "R"), ("BA1", "A"), ("BA2", "T"), ("RR1", "rib"))
        if k in F
    ]
    y = s.table(
        240, 270, [("Tanda", 20), ("Ukuran (mm)", 32), ("Atas", 20), ("Bawah", 20), ("Pinggang", 24), ("Sengkang ujung / tengah", 48)], rows, h=5.6, size=2.4
    )
    K = rc.KOL
    y = s.table(
        240,
        y - 8,
        [("Kolom", 20), ("Ukuran (mm)", 32), ("Utama", 24), ("Sengkang dan kait silang", 88)],
        [("K1", f"{K['b']} x {K['b']}", f"{K['n']}D{K['d']}", f"D10-{K['s1']} sepanjang {K['lo']} mm di ujung dan di joint; D10-{K['s2']} di tengah")],
        h=5.6,
        size=2.4,
    )
    s.notes(
        240,
        y - 8,
        [
            "As 1 dan 3 bertulangan sama dengan as 2; panjang batang ada di S-11.",
            "Kait di dalam kolom, 90 derajat, di balik inti.",
            "Celah tiap portal ke batas kavling 100 mm. Tidak ada balok yang melintasi batas.",
            "Merah bata: kolom. Biru: balok. Hijau: rusuk rakit. Garis tipis: sengkang.",
        ],
        2.5,
        160,
    )
    return s


def zoom(s, ox, oy, scale, axis, at, a, b, z0, z1, names, title, notes=()):
    """A piece of the frame at a large scale; every bar as thick as it is"""
    v = View(s, ox, oy, scale, u0=a, v0=z0)
    win = box(a, z0, b, z1)
    k = 1 - axis  # which coordinate runs along the paper
    for q in bars.solids:
        c = q["b"]
        if q["name"] in (*names, "PR1", "P1"):
            g = box(c[2 * k], c[4], c[2 * k + 1], c[5]).intersection(win)
            if not g.is_empty:
                v.shape(g, fill="#eceeed", w=0.35)
    for q in bars.bars:
        if q["member"] not in names:
            continue
        pts = [p for p in q["pts"]]
        if q["closed"]:
            pts = pts + pts[:1]
            p = np.array([(c[k], c[2]) for c in pts])
            line = LineString([p.min(0), p.max(0)]) if np.ptp(p, 0).max() > 0 else None
        else:
            line = LineString([(c[k], c[2]) for c in pts]) if len({(round(c[k], 4), round(c[2], 4)) for c in pts}) > 1 else None
            if line is None:  # it runs away from who looks
                p = pts[0]
                if a < p[k] < b and z0 < p[2] < z1:
                    v.s.circ(*v.P(p[k], p[2]), q["d"] / 2000 * v.k, fill=INK, w=0.05)
                continue
        g = line.intersection(win) if line is not None else None
        tone = GREY if q["kind"].startswith("Sengkang") else BROWN if q["kind"] == "Kolom" else GREEN if q["kind"] == "Rusuk rakit" else BLUE
        for r in getattr(g, "geoms", [g]) if g is not None and not g.is_empty else []:
            if r.geom_type == "LineString":
                v.pl(list(r.coords), w=q["d"] / 1000 * v.k * (0.75 if tone == GREY else 0.9), c=tone)
    v.rect(a, b, z0, z1, w=0.2, c=GREY)
    s.text(ox, oy + (z1 - z0) * v.k + 5, title, 2.8, bold=True)
    for i, t in enumerate(notes):
        s.text(ox, oy - 5 - 4 * i, t, 2.2)
    return v


def details():
    s = Sheet("S-08", "Detail joint, kaki kolom, dan celah", "1:12,5")
    y2 = ROWS[2]
    K = rc.KOL
    zoom(
        s,
        20,
        178,
        12.5,
        0,
        LINES["A"],
        y2 - 0.75,
        y2 + 0.75,
        SLAB2 - 0.85,
        SLAB2 + 0.35,
        ("K1 A2", "B1 as A", "B1 as 2"),
        "Joint A2 di lantai 2, dilihat dari samping",
        (f"Sengkang kolom D10-{K['s1']} terus lewat joint", "Titik: tulangan balok as 2, melintas di antara tulangan kolom"),
    )
    zoom(
        s,
        154,
        178,
        12.5,
        0,
        LINES["A"],
        y2 - 0.75,
        y2 + 0.75,
        ROOF - 0.75,
        ROOF + 0.45,
        ("K1 A2", "RB1 as A", "RB1 as 2"),
        "Joint A2 di ring balok",
        (f"Kolom berakhir {bars.STUB * 1000:.0f} mm di atas balok, agar kait muat",),
    )
    zoom(
        s,
        20,
        58,
        12.5,
        0,
        LINES["A"],
        y2 - 0.75,
        y2 + 0.75,
        SLAB1 - 0.80,
        SLAB1 + 0.45,
        ("K1 A2", "RR1 as A"),
        "Kaki kolom A2 di rusuk rakit",
        ("Stek kolom berdiri di atas tulangan bawah rusuk", f"Lewatan {rc.LAP} mm di tengah tinggi lantai bawah"),
    )
    # the gap between the two buildings, seen from above
    ox, oy, k = 168, 84, 80
    P = lambda x, y: (ox + x * k, oy + y * k)
    a = LINES["A"] - COL / 2
    for sgn in (-1, 1):
        c = 0.75 + sgn * (a + COL / 2)
        s.rect(*P(c - COL / 2, 0.15), COL * k, COL * k, fill="#d9dddf", w=0.5)
        for i in range(3):
            for j in range(3):
                if i != 1 or j != 1:
                    s.circ(*P(c + (i - 1) * 0.14, 0.35 + (j - 1) * 0.14), 0.0095 * k, fill=INK, w=0.05)
    s.rect(*P(0.61, 0.60), 0.28 * k, 0.012 * k, fill="#8d9396", w=0.2)
    s.line(*P(0.75, 0.02), *P(0.75, 0.74), w=0.3, c=RED, st=(0, (8, 2, 2, 2)))
    s.text(*P(0.75, 0.79), "batas kavling", 2.2, ha="center", c=RED)
    sh_ = lambda x0, x1, y, t: (s.line(*P(x0, y), *P(x1, y), w=0.15), s.text(*P((x0 + x1) / 2, y - 0.045), t, 2.1, ha="center", bg=True))
    sh_(0.75 - a, 0.75 + a, 0.06, f"{2 * GAP * 1000:.0f} mm")
    s.text(154, 58 + 100 + 5, "Celah antara kedua unit, dilihat dari atas", 2.8, bold=True)
    d = fr.Frame().solve().drift()
    s.text(154, 74, "Pelat penutup dibaut ke unit kiri dan bergeser di atas unit kanan", 2.2)
    s.text(154, 70, "Di atas atap, di dinding depan dan belakang, dan di tiga bukaan hari ini", 2.2)
    s.head(290, 281, "Mengapa begini")
    s.notes(
        290,
        270,
        [
            f"Atap satu unit bergerak {max(d['x']['roof'], d['y']['roof']) * 1000:.0f} mm dalam gempa rencana. Dua unit dapat bergerak berlawanan, maka celahnya {2 * GAP * 1000:.0f} mm.",
            "Tidak ada besi, pipa kaku, atau dinding yang melintasi celah. Tiga sambungan air, listrik, dan data memakai selang dan kabel lentur.",
            "Dinding berhenti 20 mm di bawah balok dan 20 mm di samping kolom diisi busa dan sealant lentur, sehingga rangka bergerak tanpa mendorong dinding.",
            "Batang digambar setebal aslinya. Bila di gambar tampak sesak, di lapangan juga sesak: rakit satu joint contoh dulu.",
            "Angkur dinding ke kolom dan sambungan baja tangga belum dirancang.",
        ],
        2.4,
        104,
    )
    return s


def forces():
    s = Sheet("S-09", "Model dan gaya dalam", "-")
    m = fr.Frame().solve()
    P = lambda p, d=(0, 0, 0): (
        30 + ((p[0] + d[0]) * 0.82 + (p[1] + d[1]) * 0.42) * 13.5,
        128 + ((p[2] + d[2]) + (p[1] + d[1]) * 0.30 - (p[0] + d[0]) * 0.16) * 13.5,
    )
    U = m.U["Ex"]
    big = 0.45 / max(abs(U[6 * i]) for i in m.level)
    for i, (a, b, kind) in enumerate(m.el):
        raft = isinstance(kind, tuple)
        p, q = m.nodes[a], m.nodes[b]
        s.line(*P(p), *P(q), w=0.12 if raft else 0.35, c="#b9c0c4" if raft else INK)
        if not raft:
            e = lambda n: tuple(U[6 * n + j] * big for j in range(3))
            s.line(*P(p, e(a)), *P(q, e(b)), w=0.25, c=RED)
    s.text(22, 281, "Model 3D satu unit", 3.6, bold=True)
    s.text(22, 275, f"Hitam: diam. Merah: bergeser oleh gempa arah x, diperbesar {big / 1:.0f} kali. Abu-abu: rakit di atas pegas tanah", 2.3, c=GREY)
    combos = m.combos()
    env = {}

    def envelope(names):
        rows, base = [], 0.0
        for name in names:
            hi = lo = V = None
            for _, comb, _ in combos:
                st, L = m.stations(name, m.forces(comb))
                M = np.array([q[1] for q in st])
                hi = M if hi is None else np.maximum(hi, M)
                lo = M if lo is None else np.minimum(lo, M)
                V = np.maximum(V, np.abs([q[2] for q in st])) if V is not None else np.abs([q[2] for q in st])
            rows.append((base + np.array([q[0] for q in st]), hi, lo))
            env[name] = (hi.max(), lo.min(), V.max())
            base += L
        return rows, base

    def diagram(ox, oy, title, names, kx=11.0, km=0.16):
        rows, L = envelope(names)
        s.text(ox, oy + 21, title, 2.7, bold=True)
        s.line(ox, oy, ox + L * kx, oy, w=0.3)
        for t, hi, lo in rows:
            s.poly([(ox + t[0] * kx, oy), *[(ox + a * kx, oy - b * km) for a, b in zip(t, hi)], (ox + t[-1] * kx, oy)], "#cfe0ee", 0.2, BLUE)
            s.poly([(ox + t[0] * kx, oy), *[(ox + a * kx, oy - b * km) for a, b in zip(t, lo)], (ox + t[-1] * kx, oy)], "#f1d5d2", 0.2, RED)
            for v_, c, sg in ((hi, BLUE, -1), (lo, RED, 1)):
                i = int(np.argmax(np.abs(v_)))
                s.text(ox + t[i] * kx, oy + sg * (abs(v_[i]) * km + 2.6), f"{abs(v_[i]):.0f}", 2.1, ha="center", c=c, bg=True)

    s.text(206, 281, "Momen lentur terbesar dari semua kombinasi (kNm)", 3.6, bold=True)
    s.text(206, 275, "Merah di atas garis: tarik di sisi atas. Biru di bawah: tarik di sisi bawah. Di antara muka kolom", 2.3, c=GREY)
    diagram(214, 236, "Balok lantai as A", ("B-A12", "B-A23"))
    diagram(330, 236, "Balok lantai as 2", ("B-2",))
    diagram(214, 178, "Ring balok as A", ("R-A12", "R-A23"), km=0.3)
    diagram(330, 178, "Ring balok as 2", ("R-2",), km=0.3)
    for n in ("B-B12", "B-B23", "B-1", "B-3", "R-1", "R-3", "A-1", "T-1"):
        envelope((n,))
    s.head(22, 116, "Balok: gaya terbesar")
    rows = [(n, f"{a:.0f}", f"{-b:.0f}", f"{v:.0f}") for n, (a, b, v) in sorted(env.items())]
    cols = [("Balok", 26), ("M bawah (kNm)", 32), ("M atas (kNm)", 32), ("V (kN)", 24)]
    s.table(22, 107, cols, rows[: len(rows) // 2 + 1], h=5, size=2.2)
    s.table(146, 107, cols, rows[len(rows) // 2 + 1 :], h=5, size=2.2)
    s.head(276, 146, "Dasar hitungan")
    s.notes(
        276,
        135,
        [
            f"Rangka ruang {m.n} titik dengan rakit di atas pegas {fr.P['KS']:.0f} kN/m3; pegas yang tertarik dilepas.",
            f"Gempa statik ekivalen: SDS {fr.P['SDS']:.2f} g, R 8, Cs {m.Cs:.3f}, gaya geser dasar {m.V:.0f} kN; 100 % satu arah dan 30 % arah lain, dengan puntir tak terduga 5 %.",
            f"{len(combos)} kombinasi beban. Penampang retak: balok 0,35 dan kolom 0,70 dari inersia utuh.",
            "OpenSees diberi bentuk dan beban yang sama dan memberi angka yang sama; ia tidak dapat menemukan salah di beban.",
            "Belum dihitung: gaya di bidang pelat sekitar lubang tangga, tangga baja, kanopi, pagar, dan angin pada atap.",
        ],
        2.4,
        128,
    )
    return s


def cutting_list():
    """Bars of one kind and one shape together: how many, how long, and how they are bent"""
    s = Sheet("S-11", "Daftar potong dan bengkok tulangan (BBS), satu unit", "-")
    G = collections.OrderedDict()
    for b in sorted(bars.bars, key=lambda b: (b["kind"], b["label"], b["d"])):
        p = np.array(b["pts"] + (b["pts"][:1] if b["closed"] else []))
        legs = tuple(round(float(x) / 0.02) * 20 for x in np.linalg.norm(np.diff(p, axis=0), axis=1))
        key = (b["kind"], b["label"], b["d"], min(legs, legs[::-1]))
        g = G.setdefault(key, [0, 0.0, p])
        g[0] += 1
        g[1] += b["cut"]
    slabs = lambda k: k[0].startswith("Pelat")
    many = collections.OrderedDict()
    for k, g in G.items():  # the straight bars of the slabs have as many lengths as there are holes and edges: they stand together
        q = (k[0], k[1], k[2], ("bermacam",)) if slabs(k) or len([1 for j in G if j[:3] == k[:3]]) > 5 else k
        h = many.setdefault(q, [0, 0.0, g[2], []])
        h[0] += g[0]
        h[1] += g[1]
        h[3].append(g[1] / g[0])
    rows = list(many.items())
    half = math.ceil(len(rows) / 2)
    cols = [("No", 9), ("Bagian", 40), ("Letak", 21), ("D", 9), ("Bentuk", 33), ("Potong (m)", 27), ("Batang", 15), ("Berat (kg)", 20)]
    hgt = min(6.4, 226 / (half + 1))
    n = 0
    for x, part in ((14, rows[:half]), (208, rows[half:])):
        body = []
        for (kind, label, d, legs), (count, total, p, cut) in part:
            n += 1
            body.append(
                (
                    n,
                    kind,
                    label,
                    d,
                    "",
                    f"{min(cut):.2f} - {max(cut):.2f}" if max(cut) - min(cut) > 0.02 else f"{total / count:.2f}",
                    count,
                    f"{total * d**2 * 0.006165:.0f}",
                )
            )
        s.table(x, 270, cols, body, h=hgt, size=2.05)
        for i, ((kind, label, d, legs), (count, total, p, cut)) in enumerate(part):  # its shape, seen where it shows most
            q = p - p.mean(0)
            _, _, V = np.linalg.svd(q, full_matrices=False)
            f = q @ V[:2].T
            w = np.ptp(f[:, 0]) or 1
            k = min(25 / w, (hgt - 2.0) / max(np.ptp(f[:, 1]), 1e-6))
            kx = 25 / w if len(p) < 5 else k  # long bars are squeezed: their hooks would vanish
            c = (x + 79 + 15.5, 270 - hgt * (i + 1.5))
            s.pl([(c[0] + a * kx, c[1] + (b - (f[:, 1].max() + f[:, 1].min()) / 2) * min(k, (hgt - 2.0) / 0.2)) for a, b in f], w=0.35, c=BLUE)
    s.head(14, 281, "Setiap bentuk", "Panjang potong menurut garis sumbu, dengan kait. Bentuk tidak berskala")
    T = collections.defaultdict(float)
    for b in bars.bars:
        T[b["d"]] += b["cut"] * b["d"] ** 2 * 0.006165
    s.text(
        14,
        38,
        "Berat satu unit:  "
        + "   ".join(f"D{d} {w:.0f} kg" for d, w in sorted(T.items()))
        + f"   jumlah {sum(T.values()):.0f} kg.  Batang {len(bars.bars)}.  Kedua unit {2 * sum(T.values()):.0f} kg",
        2.4,
    )
    s.text(14, 34, "Tambahkan 3 sampai 5 % untuk sisa potongan. Setiap batang, dengan tempatnya, ada di berkas SketchUp struktur", 2.4)
    return s


UNIT = {"pcs": "bh", "set": "set", "ls": "ls", "m2 of front": "m2 muka", "kW": "kW"}


def totals(s, now, later, build):
    """What each trade costs, and what the home costs while it stands"""
    P = quantities.PRICES["items"]
    a, _ = quantities.over_years(now, later)
    rows = [
        (name, f"{sum(now.get(k, 0) * P[k][0] for k in items) / 1e6:,.0f}".replace(",", "."), f"{sum(now.get(k, 0) * P[k][0] for k in items) / build:.0%}")
        for name, items in quantities.GROUPS
    ]
    y = s.table(214, 274, [("Kelompok", 96), ("Rp juta", 34), ("Bagian", 24)], rows, h=6, size=2.4)
    s.head(214, y - 10, "Selama 50 tahun", "Dalam uang hari ini, tanpa bunga. Umur setiap bagian dugaan kami")
    named_ = {
        "build": "Membangun, dengan 10 % cadangan",
        "split": "Memisahkan menjadi dua rumah, pada tahun ke-20",
        "renew": "Mengganti yang aus",
        "power": "Listrik",
        "water": "Air",
        "care": "Perawatan, tangki septik",
    }
    s.table(
        214,
        y - 20,
        [("Hal", 96), ("Rp juta", 34)],
        [(t, f"{a[k] / 1e6:,.0f}".replace(",", ".")) for k, t in named_.items()] + [("Jumlah", f"{sum(a[k] for k in named_) / 1e6:,.0f}".replace(",", "."))],
        h=6,
        size=2.4,
    )


def materials(base):
    """Quantities out of the model, by trade. Prices are mostly our own guesses, and say so"""
    now, later = quantities.take()
    P = quantities.PRICES["items"]
    out = []
    rows = []
    for name, items in quantities.GROUPS:
        rows.append((name.upper(), "", "", "", ""))
        for k in items:
            if now.get(k) or later.get(k):
                rate, unit, how = P[k]
                rows.append(
                    (
                        quantities.NAMES[k],
                        UNIT.get(unit, unit),
                        f"{now.get(k, 0):,.1f}".replace(",", ".").removesuffix(".0") if now.get(k) else "-",
                        f"{later.get(k, 0):,.1f}".replace(",", ".").removesuffix(".0") if later.get(k) else "-",
                        f"{now.get(k, 0) * rate / 1e6:,.1f}" + ("" if how.startswith("quoted") else " *"),
                    )
                )
    per = 41
    cols = [("Bahan dan pekerjaan", 92), ("Satuan", 22), ("Hari ini, dua unit", 30), ("Saat dipisah", 24), ("Rp juta", 22)]
    pages = [rows[i : i + 2 * per] for i in range(0, len(rows), 2 * per)]
    build = sum(now[k] * P[k][0] for k in now)
    for i, page in enumerate(pages):
        s = Sheet(f"S-{12 + i}", f"Rekap bahan dan pekerjaan (BOQ){', lanjutan' if i else ''}", "-")
        s.head(14, 281, "Jumlah dari model, bukan diketik")
        if i == len(pages) - 1 and len(page) <= per:
            totals(s, now, later, build)
        for x, part in ((14, page[:per]), (214, page[per:])):
            if part:
                s.table(x, 274, cols, part, h=5.55, size=2.15, colour=lambda t, v: BLUE if isinstance(v, str) and v.isupper() and len(v) > 4 else INK)
        s.text(
            14,
            36.5,
            f"* harga dugaan kami, bukan penawaran. Jumlah tanpa cadangan Rp {build / 1e6:,.0f} juta; dengan 10 % untuk yang belum diketahui Rp {build * 1.1 / 1e6:,.0f} juta. Rumus, asal harga, biaya 50 tahun, dan karbon di quantities.xlsx".replace(
                ",", "."
            ),
            2.4,
        )
        out.append(s)
    return out


# ---- electricity
CONTROLS = {  # which switch turns on what: words that begin the names of the lamps
    "Saklar masuk": ("Lampu front", "Kipas dan lampu front", "Lampu teras"),
    "Saklar tengah": ("Kipas dan lampu middle", "Lampu ruang keluarga", "Kipas dinding"),
    "Saklar dapur": ("Lampu kitchen", "Kipas dan lampu kitchen", "Lampu bawah kabinet"),
    "Saklar dapur dari taman": ("Lampu kitchen", "Lampu halaman"),
    "Saklar KM bawah": ("Lampu bath", "Kipas buang KM bawah"),
    "Saklar kamar bawah": ("Kipas dan lampu bedroom",),
    "Saklar tidur bawah": ("Kipas dan lampu bedroom",),
    "Saklar selasar": ("Lampu hall", "Lampu tangga"),
    "Saklar cuci": ("Lampu wash", "Kipas buang jemuran"),
    "Saklar KM atas": ("Lampu upper bath", "Kipas buang KM atas"),
    "Saklar kamar depan": ("Lampu upper front", "Kipas dan lampu upper front"),
    "Saklar tidur depan": ("Kipas dan lampu upper front",),
    "Saklar kamar belakang": ("Kipas dan lampu upper back",),
    "Saklar tidur belakang": ("Kipas dan lampu upper back",),
}
SENSOR = ("Lampu malam", "Lampu mobil")  # these see somebody coming


def points(base, no, title, signs, rows, cols, legend, links=False):
    """One kind of electric point on the plans of the left half, with its list"""
    s = Sheet(no, title, "1:75")
    where = {}
    for ox, floor, name in ((18, F1, "LANTAI BAWAH"), (104, F2, "LANTAI ATAS")):
        v = View(s, ox, 46, 75)
        for _, g, cut, c in base.plan_shapes("today", floor):
            q = g.intersection(box(0, 0, BORDER, DEPTH))
            if cut and not q.is_empty:
                v.shape(q, fill="#c9cdd0", w=0.12, c="#9aa0a4")
            elif not q.is_empty and floor == F1 or cut is False and q.area > 0.2:
                v.shape(q, fill="none", w=0.04, c="#c5cacc")
        v.line((BORDER, 0.1), (BORDER, DEPTH - 0.1), w=0.2, c=RED, st=(0, (8, 3, 2, 3)))
        v.text(0, DEPTH + 0.45, f"{name}, unit kiri", 3, bold=True)
        taken = []
        for u in units.UNITS:
            if u.half != "L" or u.when == AFTER:
                continue
            x, y, z = u.at((0, 0.08, 0))
            hit = next((q for k, q in signs.items() if u.kind.comp.startswith(k)), None)
            if hit is None or (z < 3.35) != (floor == F1):
                continue
            while any(abs(x - a) < 0.27 and abs(y - b) < 0.27 for a, b in taken):
                y += 0.09
            taken.append((x, y))
            where[u.name] = (v, x, y, hit)
    if links:
        for k, lamps in CONTROLS.items():
            for a, (v, x, y, _) in where.items():
                if a.startswith(k):
                    for b, (w, p, q, _) in where.items():
                        if b.startswith(lamps) and w is v and (k + " " in a + " " or a == k):
                            v.pl([(x, y), ((x + p) / 2 + 0.12, (y + q) / 2 + 0.12), (p, q)], w=0.12, c=GREY, st=(0, (3, 2)))
    for v, x, y, (t, c) in where.values():
        s.circ(*v.P(x, y), 1.8, fill="white", w=0.25, c=c)
        s.text(*v.P(x, y), t, 1.8, ha="center", va="center", c=c, bold=True, bg=True)
    s.head(196, 281, "Daftar titik, unit kiri", "Unit kanan cerminannya; perbedaan hari ini ada di model")
    per = 40
    for i in range(0, len(rows), per):
        s.table(196 + (i // per) * (sum(w for _, w in cols) + 4), 270, cols, rows[i : i + per], h=5.4, size=2.15)
    s.text(18, 36, legend, 2.2)
    return s


def of(*starts):
    return [u for u in units.UNITS if u.half == "L" and u.when != AFTER and u.kind.comp.startswith(starts)]


TOLD = {
    "upper front": "kamar depan",
    "upper back": "kamar belakang",
    "upper bath": "KM atas",
    "bedroom": "kamar bawah",
    "kitchen": "dapur",
    "middle": "ruang tengah",
    "front": "ruang tamu",
    "bath": "KM bawah",
    "hall": "selasar atas",
    "wash": "ruang cuci",
}


def named(u):
    """The name on the drawing: rooms in the language of the people on site"""
    for k, t in TOLD.items():
        if f" {k}" in f" {u.name}" and not u.name.startswith("Stop"):
            return u.name.replace(k, t)
    return u.name


ROOM = lambda u: plan.ROOM[u.room].name if u.room in plan.ROOM else "Luar"
HIGH = lambda u: f"{(u.at((0, 0, 0))[2] - (F1 if u.at((0, 0, 0))[2] < 3.35 else F2)):.2f}"


def lights(base):
    lamps = [u for u in of("LED", "Wall light", "Ceiling fan", "Exhaust")]
    lost = [u.name for u in lamps if not u.name.startswith(SENSOR) and not any(u.name.startswith(v) for v in CONTROLS.values())]
    if lost:
        raise SystemExit(f"no switch turns these on: {', '.join(lost)}")
    rows = [
        (
            named(u),
            ROOM(u),
            f"{u.kind.watts:.0f}",
            "sensor gerak" if u.name.startswith(SENSOR) else ", ".join(k.removeprefix("Saklar ") for k, v in CONTROLS.items() if u.name.startswith(v)),
        )
        for u in lamps
    ]
    return points(
        base,
        "E-01",
        "Lampu, kipas, dan saklar",
        {"LED": ("L", RED), "Wall light": ("D", RED), "Ceiling fan": ("K", RED), "Exhaust": ("X", BROWN), "Switch": ("S", BLUE)},
        rows,
        [("Titik", 58), ("Ruang", 36), ("W", 12), ("Saklar", 92)],
        "L lampu   D lampu dinding   K kipas dengan lampu   X kipas buang   S saklar, 1,00 m dari lantai. Garis putus-putus: saklar dan yang dinyalakannya",
        links=True,
    )


def sockets(base):
    u_ = [u for u in of("Socket", "Isolator", "AC ", "Water heater")]
    rows = [
        (
            named(u),
            ROOM(u),
            HIGH(u) if not u.kind.comp.startswith("AC") else "-",
            {"sockets": "stopkontak", "kitchen": "dapur", "car": "mobil", "AC": "AC", "water heaters": "pemanas air"}.get(
                u.kind.circuit, "cuci" if "cuci" in u.name else "pompa" if "pompa" in u.name else "-"
            ),
        )
        for u in u_
    ]
    return points(
        base,
        "E-02",
        "Stopkontak, AC, dan pemanas air",
        {"Socket": ("T", GREEN), "Isolator": ("T", GREEN), "AC indoor": ("ac", BLUE), "AC outdoor": ("AC", BLUE), "Water heater": ("P", RED)},
        rows,
        [("Titik", 66), ("Ruang", 38), ("Tinggi (m)", 24), ("Sirkuit", 32)],
        "T stopkontak berpenutup anak   ac unit dalam   AC unit luar   P pemanas air 15 liter. Di luar dan di ruang cuci IP44",
    )


def signals(base):
    rows = [
        (
            named(u),
            ROOM(u),
            HIGH(u),
            textwrap.shorten(
                {
                    "Data": "kotak data, kabel kategori 6 ke router",
                    "Router": "router dan panel sambung",
                    "Smoke": "asap; baterai, saling memanggil lewat radio",
                    "Heat": "panas; baterai, saling memanggil lewat radio",
                    "Call": "tombol panggil",
                    "Chime": "penerima panggilan",
                }[u.kind.comp.split()[0]],
                60,
            ),
        )
        for u in of("Data", "Router", "Smoke", "Heat", "Call", "Chime")
    ]
    return points(
        base,
        "E-03",
        "Data, alarm, dan tombol panggil",
        {"Data": ("N", BROWN), "Router": ("R", BROWN), "Smoke": ("A", INK), "Heat": ("Ah", INK), "Call": ("!", RED), "Chime": ("!", RED)},
        rows,
        [("Titik", 62), ("Ruang", 38), ("Tinggi (m)", 24), ("Apa", 74)],
        "N data   R router   A alarm asap   Ah alarm panas   ! tombol panggil dan penerimanya",
    )


def panel_diagram():
    s = Sheet("E-04", "Diagram satu garis dan sirkuit, satu unit", "-")
    C = [(k[2:], a, w) for k, (h, a, w) in services.CIRCUITS.items() if h == "L"]
    names = {
        "lights": "Lampu dan kipas",
        "sockets": "Stopkontak",
        "kitchen": "Dapur",
        "laundry": "Mesin cuci",
        "water heaters": "Pemanas air",
        "pump": "Pompa",
        "car": "Mobil listrik, cadangan",
        "AC": "AC",
    }

    def told(k):
        n = next(v for q, v in names.items() if k.startswith(q))
        return n + k[len(next(q for q in names if k.startswith(q))) :]

    y0, y1 = 262, 262 - 13.5 * (len(C) - 1)
    mid = (y0 + y1) / 2
    s.head(14, 281, "Dari jaringan sampai titik")
    for x, w, t in ((16, 34, "Meter PLN\n1 fasa, 10 A"), (62, 30, "Pemutus\nutama 2P"), (104, 32, "Panel\n18 modul")):
        s.rect(x, mid - 8, w, 16, fill="#eef2f4", w=0.4)
        s.text(x + w / 2, mid, t, 2.4, ha="center", va="center")
    for a, b in ((50, 62), (92, 104), (136, 150)):
        s.line(a, mid, b, mid, w=0.5)
    s.line(150, y0, 150, y1, w=0.8)
    for i, (k, a, w) in enumerate(C):
        y = y0 - 13.5 * i
        s.line(150, y, 160, y, w=0.4)
        s.rect(160, y - 4.5, 34, 9, fill="#e6f0e8", w=0.35)
        s.text(177, y, f"RCBO {a} A, 30 mA", 2.1, ha="center", va="center")
        s.line(194, y, 206, y, w=0.4)
        s.text(208, y + 1.6, told(k), 2.6, bold=True)
        s.text(208, y - 2.8, f"NYM 3 x {2.5 if a > 10 else 1.5} mm2, {w:.0f} W, {w / (230 * a):.0%} dari pemutusnya", 2.1, c=GREY)
    s.rect(62, mid - 40, 72, 16, fill="#fdf3df", w=0.4)
    s.text(98, mid - 32, "Panel surya 1,76 kWp, inverter,\npemutus sendiri", 2.3, ha="center", va="center")
    s.line(134, mid - 32, 150, mid - 32, w=0.4)
    s.head(290, 281, "Aturan panel")
    total = sum(w for *_, w in C)
    s.notes(
        290,
        270,
        [
            f"Semua beban bersama {total:.0f} W. Biaya dihitung dengan sambungan 2.200 VA; tiga AC, dapur, dan mesin cuci bersamaan melewatinya. Daya yang pas belum dihitung.",
            "Setiap sirkuit punya pemutus arus bocor 30 mA sendiri: satu kerusakan tidak memadamkan rumah.",
            "Hari ini kedua panel terhubung satu sambungan di celah, dengan saklar; setelah dipisah kabel itu dilepas.",
            "Pembumian diukur sebelum rumah dihuni.",
            "Ukuran kabel menurut kebiasaan untuk pemutus itu. Panjang, jatuh tegangan, dan arus hubung singkat belum dihitung. Pemasang bersertifikat menghitungnya.",
        ],
        2.4,
        106,
    )
    return s


def build(base, pictures):
    cross_section(base)
    doors_drawn(base)
    slab_bars()
    raft_bars()
    frame_across()
    details()
    forces()
    cutting_list()
    materials(base)
    lights(base)
    sockets(base)
    signals(base)
    panel_diagram()
    if pictures:
        places(pictures)


assert EDGE and STAIR and FRONT
