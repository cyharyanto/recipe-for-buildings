#!/usr/bin/env python3
"""The drawings as one PDF: python3 sheets.py OUT.pdf DESIGN [PICTURE]. In Indonesian, for people on site there.

Plans, elevations and sections are cut out of the solids; the reinforcement is drawn from the list of bars; every number in a table comes from the
calculation. So a drawing cannot show another home than the model.
"""

import datetime
import functools
import pathlib
import sys

import bars
import climate
import concrete as rc
import frame as fr
import furnish
import house
import layers as ly
import matplotlib.pyplot as plt
import numpy as np
import plan
import plot
import quantities
import read_model
import services
import sheet as sh
import sheets_more
import units
from levels import BACK, BALCONY, BORDER, COL, DEPTH, EDGE, F1, F2, FRONT, GAP, LINES, ROOF, ROWS, SLAB1, SLAB2, STAIR, WIDTH, x_of
from matplotlib.backends.backend_pdf import PdfPages
from project import CHOICE, DATA, HERE, PLOT, REVISION
from shapely.geometry import MultiPoint, Polygon
from sheet import BLUE, BROWN, GREEN, GREY, INK, RED, Sheet, View
from trimesh.path.polygons import projected
from units import AFTER, TODAY

DESIGN = sys.argv[2] if len(sys.argv) > 2 else "?"
sh.BLOCK.update(
    project="RUMAH SKYLIGHT",
    about="Satu rumah di dua kavling 6 x 15 m, dapat dipisah tepat di batas",
    note=f"Desain {DESIGN}. Ukuran dalam mm, level dalam m dari jalan",
    mark="DRAF UNTUK REVIEW",
    limit="BUKAN UNTUK PELAKSANAAN",
    checked="Belum diperiksa insinyur",
    scale="Skala (A3)",
    revision="Revisi",
    number="Lembar",
    rev=REVISION,
    date=datetime.date(2026, 12, 28).strftime("%d-%m-%Y"),
)
SOFT = "#9aa0a4"


@functools.lru_cache(maxsize=1)
def solids():
    return read_model.from_data(house.build()).solids


def shown(state, halves="LRS", hide=()):
    gone = {*(ly.ONLY_AFTER if state == "today" else ly.ONLY_TODAY), *ly.numbers(ly.SITE), *hide}
    return [s for s in solids() if s.tag[:2] not in gone and s.group in halves and not (state != "today" and s.group == "S" and s.tag != ly.COVER)]


def colour(s, pale=0.55):
    c = np.array([q ** (1 / 2.2) for q in s.look["pbrMetallicRoughness"]["baseColorFactor"][:3]])
    return tuple(c * (1 - pale) + pale)


FLOOR_HIDE = ly.numbers(ly.CEIL, ly.ROOF, ly.RAIN, ly.COVER, ly.STORM, ly.WASTE, ly.WATER, ly.LIGHT, ly.SWITCH, ly.POWER, ly.NET, ly.AIR, ly.SKIN)


@functools.lru_cache(maxsize=8)
def plan_shapes(state, floor):
    """[(z, outline, is it cut, colour)]: seen from above, cut 1.15 m over the floor"""
    cut, out = floor + 1.15, []
    for s in shown(state, hide=FLOOR_HIDE):
        lo, hi = s.lo, s.hi
        if hi[2] < floor - (0.4 if floor == F1 else 0.06) or lo[2] >= cut:
            continue
        if hi[2] > cut:
            sec = s.mesh.section(plane_origin=[0, 0, cut], plane_normal=[0, 0, 1])
            rings = [Polygon(r[:, :2]) for r in sec.discrete] if sec is not None else []
            out += [(9, r, s.tag in (ly.FRAME, ly.WALLS) or s.name.startswith("Penutup bukaan"), colour(s, 0.2)) for r in rings if r.is_valid and r.area > 1e-6]
        else:
            q = projected(s.mesh, (0, 0, 1)) if s.tag in (ly.FLOOR, ly.LAND) else MultiPoint(s.mesh.vertices[:, :2]).convex_hull
            if q is not None and q.geom_type in ("Polygon", "MultiPolygon"):
                out.append((hi[2], q, False, colour(s, 0.75)))
    return sorted(out, key=lambda q: q[0])


def draw_plan(v, state, floor, only_walls=False):
    for _, g, cut, c in plan_shapes(state, floor):
        if cut:
            v.shape(g, fill="#5a5f63" if not only_walls else "#c9cdd0", w=0.12, c=INK if not only_walls else SOFT)
        elif not only_walls:
            v.shape(g, fill=c, w=0.06, c=GREY)


def grids(v, y0=0.0, y1=DEPTH, off=0.55):
    names = {"B": x_of("L", LINES["B"]), "A": x_of("L", LINES["A"]), "A'": x_of("R", LINES["A"]), "B'": x_of("R", LINES["B"])}
    v.grid(names, {str(k): y for k, y in ROWS.items()}, (-off, WIDTH + off), (y0 - off + 0.3, y1 + off), r=2.6)


def two_plans(no, title, state, extra=None, only_walls=False, scale=75, labels=True):
    s = Sheet(no, title, f"1:{scale}")
    views = []
    for ox, floor, name in ((22, F1, "LANTAI BAWAH"), (217, F2, "LANTAI ATAS")):
        v = View(s, ox, 46, scale)
        draw_plan(v, state, floor, only_walls)
        grids(v)
        v.text(0, DEPTH + 1.55, f"{name}, lantai jadi {floor:+.2f}", 3.2, bold=True)
        v.dim([0, GAP, 2.65, 6, 9.35, 12 - GAP, 12], 39, size=1.9)
        if labels:
            for r in plan.ROOMS:
                if r.floor != floor or r.id in ("upper bay", "wash", "bay"):
                    continue
                for h in "LR":
                    a, b, c, d = max(r.parts, key=lambda p: (p[1] - p[0]) * (p[3] - p[2]))
                    u, y = (a + b) / 2, (c + d) / 2
                    v.text(x_of(h, u), y + 0.18, r.name, 1.9, ha="center", bold=True, bg=True)
                    v.text(x_of(h, u), y - 0.18, f"{r.area:.1f} m2", 1.8, ha="center", bg=True)
        if extra:
            extra(v, floor)
        views.append(v)
    return s, views


def cover(picture):
    s = Sheet("G-00", "Sampul dan daftar lembar", "-")
    if picture:
        s.ax.imshow(plt.imread(picture), extent=(14, 262, 104, 269.3), aspect="auto", zorder=0)
        s.ax.set_xlim(0, 420)
        s.ax.set_ylim(0, 297)
        s.text(
            14,
            100,
            "Ilustrasi dari model yang sama. Bahan, perabot, dan tampilan adalah satu contoh di atas bangunan dasar; pilihannya pada pemilik",
            2.2,
            c=GREY,
        )
    s.text(14, 276, "Rumah untuk beberapa generasi, di dua kavling", 7, bold=True)
    s.text(278, 262, "Hari ini", 3.4, bold=True)
    y = s.notes(
        278,
        255,
        [
            "Satu rumah. Ruang tamu, ruang tengah, dapur dan makan menjadi satu ruang dari jalan sampai taman.",
            "Kakek dan nenek tidur di bawah, dekat kamar mandi yang dapat dipakai dengan kursi roda.",
            "Satu tangga. Di tempat tangga kedua keluarga duduk di ruang setinggi dua lantai, di bawah cahaya dari atap.",
        ],
        2.5,
        116,
    )
    s.text(278, y - 4, "Nanti", 3.4, bold=True)
    y = s.notes(
        278,
        y - 11,
        [
            "Dua rumah lengkap. Tangga kedua dipasang, tiga bukaan ditutup, pipa dan listrik dilepas dari sambungannya.",
            "Tidak ada kolom, balok atau pelat yang disentuh.",
        ],
        2.5,
        116,
    )
    s.head(14, 92, "Daftar lembar")
    s.index_at = (14, 82)
    return s


def basis():
    s = Sheet("G-01", "Dasar desain dan yang masih terbuka", "-")
    about, over = plot.look(HERE)
    s.head(14, 281, "Data kavling yang belum diukur siapa pun", "Setiap nilai dugaan diganti begitu ada pengukuran")
    rows = []
    names = dict(
        SDS="Percepatan gempa SDS",
        SD1="Percepatan gempa SD1",
        soil_class="Kelas situs",
        soil_pressure="Tekanan tanah izin",
        soil_spring="Pegas tanah",
        ground_water="Muka air tanah",
        infiltration="Resapan",
        design_rain="Hujan rencana",
        street_drain="Dasar saluran jalan",
        faces="Arah hadap",
    )
    known = dict(told="dari pemilik", typical="dari standar, tanpa data", assumed="dugaan kami", chosen="dipilih", **{"made up": "dikarang untuk contoh ini"})
    for k, n in names.items():
        w = about[k]
        rows.append((n, str(w["value"]).replace("unknown", "tidak diketahui"), w.get("unit", "")[:34], known.get(plot.word(w), plot.word(w))))
    y = s.table(14, 272, [("Hal", 48), ("Nilai", 26), ("Satuan", 62), ("Asalnya", 48)], rows, h=5, size=2.3)
    s.head(14, y - 9, "Beban")
    y = s.notes(
        14,
        y - 17,
        [
            f"Mati: pelat {fr.SLAB * 1000:.0f} mm, lantai dan plafon {fr.G_FLOOR:.2f} kPa, partisi {fr.PARTITIONS:.1f}, atap dengan panel surya {fr.G_ROOF:.1f} kPa, dinding {fr.WALL:.1f} kPa.",
            f"Hidup: lantai {fr.L_FLOOR}, balkon dan tangga {fr.L_BALCONY}, atap {fr.L_ROOF} kPa (SNI 1727:2020, dari makalah yang mengutipnya).",
            f"Gempa: statik ekuivalen SNI 1726:2019, SRPMK, R {fr.R_:.0f}, Cd {fr.CD}, I {fr.IE:.0f}, rho {fr.RHO}. Arah 100 % dan 30 %, eksentrisitas 5 %.",
            f"Beton fc {CHOICE['concrete_strength']:.0f} MPa, besi {CHOICE['steel_yield']:.0f} MPa. Tiap unit berdiri sendiri, {GAP * 1000:.0f} mm dari setiap garis batas.",
        ],
        2.5,
        184,
    )
    s.head(214, 281, "Belum terpenuhi, dan diberitahukan kepada pemilik")
    y = s.notes(
        214,
        272,
        [
            "Terang langit di dapur dan kamar bawah kurang bila tetangga belakang membangun setinggi 8 m: hanya pantulan dinding, kira-kira 2 %. Dengan tetangga satu lantai cukup.",
            "Hujan: pintu penumpang mobil kiri terbuka di depan garis 2,5 m, tempat atap tidak boleh dibangun.",
            "Halaman belakang tidak punya jalan keluar selain lewat rumah.",
            "Talang depan, kaca atap, dan panel surya hanya terjangkau dengan tangga panjang: pekerjaan dua orang terlatih.",
            "Pintu KM bawah membuka ke dekat tempat duduk. Bila saringannya tersumbat, air mengalir ke ruang tengah, karena lantainya tanpa ambang untuk kursi roda.",
        ],
        2.5,
        180,
    )
    s.head(214, y - 5, "Belum dihitung siapa pun")
    m = fr.Frame().solve()
    told = rc.answers(rc.design(m))
    y = s.notes(
        214,
        y - 13,
        [
            "Gaya di bidang pelat lantai saat gempa, juga di sekitar lubang tangga.",
            "Retak kolom, dan sudut pelat yang ingin terangkat.",
            "Penurunan tanah jangka panjang, dan geser di bawah rakit.",
            "Tangga baja, kanopi, pagar, tembok halaman, rangka atap, dan angin pada atap.",
            "Tekanan pipa, dan panjang kabel terhadap penurunan tegangan.",
        ],
        2.5,
        188,
    )
    s.head(214, y - 5, "Tambahan perancang: hanya contoh, sampai pemilik menjawab")
    s.notes(
        214,
        y - 13,
        [
            "Enam kamar tidur. Kamar depan atas dapat dibagi dua.",
            "Dapur di unit kiri; pipa dapur kedua sudah siap di unit kanan.",
            "Kedua pintu depan dipasang sejak awal; yang kanan menjadi jalan keluar kedua.",
            "Tiga pendingin udara tiap unit digambar; kipas, teduh, dan tarikan udara lewat tangga lebih dulu.",
            "Tidak ada gerbang di jalan; bila diinginkan, ia mengambil 0,12 m dari 5 m tempat mobil.",
            "Jendela tanpa teralis, dengan kasa baja halus. Bangku, pohon kecil, dan kayu di sekitar tangki.",
            "Tidak ada kamar khusus pembantu.",
        ],
        2.5,
        188,
    )
    assert told
    return s


def specification_sheet():
    from specification import SPECIFICATION

    s = Sheet("G-02", "Spesifikasi: yang tidak terlihat di gambar", "-")
    x, y = 14, 281
    for part, lines in SPECIFICATION.items():
        if y - 14 - 9 * len(lines) < 36:
            x, y = 214, 281
        s.head(x, y, part)
        y = s.notes(x, y - 8, lines, 2.5, 186) - 5
    return s


def doors_and_windows():
    s = Sheet("A-06", "Pintu, jendela, dan ruang yang diperlukan", "-")
    s.head(14, 281, "Daftar kusen satu unit; unit lain cerminannya", "Bukaan dinding menurut SNI 03-0675-1989")
    kinds = dict(
        entrance="Pintu masuk, dua daun",
        hinged="Pintu ayun",
        sliding="Pintu geser",
        garden="Pintu kaca",
        window="Jendela geser + kasa baja",
        high="Jendela jungkit",
        tall="Kaca tetap + jalusi",
    )
    rows = []
    for w in plan.WALLS:
        for o in w.openings:
            if o.kind in kinds:
                clear = furnish.CLEAR.get(o.name)
                rows.append(
                    (
                        o.name,
                        kinds[o.kind],
                        f"{(o.b - o.a) * 1000:.0f} x {(o.z1 - o.z0) * 1000:.0f}",
                        f"{o.z0 * 1000:.0f}",
                        f"{clear * 1000:.0f}" if clear else "-",
                        plan.ROOM[o.rooms[0]].name,
                    )
                )
    y = s.table(14, 272, [("Kode", 14), ("Jenis", 50), ("Bukaan (mm)", 30), ("Ambang", 18), ("Bersih", 18), ("Ruang", 44)], rows, h=5, size=2.3)
    s.notes(
        14,
        y - 7,
        [
            "Pintu geser menggantung di depan dinding: bukaan standar 900 menyisakan 860 mm, cukup untuk kursi roda.",
            "Pintu kaca memakai engsel yang membawa daun keluar dari bukaan.",
            "Jendela lantai atas: ambang 900 mm; kasa baja halus di dalam rangka menahan nyamuk, tangan dari luar, dan anak dari dalam.",
        ],
        2.4,
        180,
    )
    s.head(204, 281, "Yang diminta tiap barang dari sekelilingnya", "Contoh dari daftar yang diperiksa untuk setiap barang, hari ini dan setelah dipisah")
    rows, seen = [], set()
    for u in units.UNITS:
        if (
            u.kind.comp in seen
            or not u.kind.spaces
            or u.kind.comp.startswith(("Door", "Sliding", "Glass", "Front", "Inspection", "Rain", "Sofa", "Concrete", "Low table"))
        ):
            continue
        seen.add(u.kind.comp)
        ports = {
            "cold": "air",
            "hot": "air panas",
            "waste": "buangan",
            "soil": "buangan",
            "power": "listrik",
            "data": "data",
            "gas": "gas",
            "air": "udara",
            "refrigerant": "pipa AC",
            "condensate": "tetes AC",
            "main": "PAM",
            "suction": "isap",
            "overflow": "luapan",
            "rain": "hujan",
        }
        free = max((max(b[3] - b[2], 0) for what, _, b in u.kind.spaces if what != "wet"), default=0)
        rows.append(
            (
                u.name[:32],
                " x ".join(f"{q * 1000:.0f}" for q in u.kind.size),
                f"{free * 1000:.0f}",
                ", ".join(dict.fromkeys(ports.get(k, k) for k, _ in u.kind.ports))[:40],
            )
        )
    s.table(204, 272, [("Barang", 58), ("Ukuran (mm)", 44), ("Ruang di depan", 28), ("Tersambung ke", 70)], rows[:44], h=4.7, size=2.1)
    return s


def outline(state, axis, at=None, back=True, hide=()):
    """Silhouettes along an axis, far ones first. axis 1: seen from the street; -1: from the garden; 0: a cut at x = at, looking to the border side"""
    out = []
    for s in shown(state, hide=(*ly.numbers(ly.POWER, ly.NET, ly.SWITCH), *hide)):
        lo, hi = s.lo, s.hi
        if abs(axis) == 1:
            depth = -lo[1] if axis == 1 else hi[1]
            q = projected(s.mesh, (0, 1, 0)) if s.tag in (ly.WALLS, ly.OPEN, ly.ROOF, ly.SKIN) and len(s.mesh.faces) > 14 else None
            pts = s.mesh.vertices[:, [0, 2]]
            g = MultiPoint(pts).convex_hull
            if q is not None and q.geom_type == "Polygon":
                # projected() turns its axes; take the outline again from the faces that look along y
                f = s.mesh.faces[np.abs(s.mesh.face_normals[:, 1]) > 0.9]
                from shapely.ops import unary_union

                g = unary_union([Polygon(s.mesh.vertices[t][:, [0, 2]]) for t in f if Polygon(s.mesh.vertices[t][:, [0, 2]]).area > 1e-8]) if len(f) else g
            depth += 0.25 if s.tag == ly.OPEN else 0  # frames sit deeper than the face of their wall, and are seen through its opening
            out.append((depth, g, False, colour(s, 0.35)))
        else:
            if hi[0] < at - 3.2 or lo[0] > at + 1e-6:
                continue
            if lo[0] < at < hi[0]:
                sec = s.mesh.section(plane_origin=[at, 0, 0], plane_normal=[1, 0, 0])
                for r in sec.discrete if sec is not None else ():
                    q = Polygon(r[:, 1:3])
                    if q.is_valid and q.area > 1e-6:
                        out.append((99 + q.area * 1e-6, q, s.tag in (ly.FRAME, ly.WALLS, ly.FLOOR, ly.LAND), colour(s, 0.2)))
            elif back:
                out.append((hi[0], MultiPoint(s.mesh.vertices[:, 1:3]).convex_hull, False, colour(s, 0.75)))
    return sorted(out, key=lambda q: q[0])


def elevations():
    s = Sheet("A-03", "Tampak depan dan belakang", "1:75")
    for ox, axis, name in ((22, 1, "TAMPAK DARI JALAN, dengan contoh tampilan"), (217, -1, "TAMPAK DARI TAMAN")):
        v = View(s, ox, 90, 75, v0=-0.6)
        flip = (lambda x: x) if axis == 1 else (lambda x: WIDTH - x)
        hide = ly.numbers(ly.STORM, ly.WASTE, ly.WATER, ly.GEAR) if axis == 1 else ()
        for depth, g, _, c in outline("today", axis, hide=hide):
            if axis == -1 and depth > 14.85:
                continue
            for q in g.geoms if hasattr(g, "geoms") else [g]:
                if q.geom_type == "Polygon" and q.area > 2e-4:
                    v.s.poly([v.P(flip(x), max(z, -0.05)) for x, z in q.exterior.coords[:-1]], c, 0.06, GREY)
        v.line((-0.2, 0), (WIDTH + 0.2, 0), w=0.5)
        v.text(0, 9.3, name, 3.2, bold=True)
        for z, n in ((0, "jalan"), (F1, "lantai bawah"), (F2, "lantai atas"), (ROOF, "ring balok")):
            x = WIDTH + 0.25
            v.line((x, z), (x + 0.5, z), w=0.15)
            v.text(x + 0.05, z + (0.17 if z else -0.2), f"{z:+.2f}", 1.9)
        v.dim([0, 6, 12], 84, size=2.1)
    s.notes(
        22,
        72,
        [
            "Atap jatuh ke jalan. Bila talang tersumbat, air tumpah ke depan, bukan ke dalam rumah.",
            "Dinding ke tetangga tidak berjendela. Celah 100 mm ke setiap garis batas ditutup pelat yang lepas di satu sisi.",
            "Kisi kayu di depan balkon berada di lapisan sendiri dan dapat diganti tanpa mengubah bangunan.",
        ],
        2.5,
        180,
    )
    s.notes(
        217,
        72,
        [
            "Lemari pipa di belakang dapur: pipa tegak, katup utama, dan pipa AC di belakang pintu.",
            "Dua unit luar AC di rangka 0,3 dan 1,0 m; pompa dan tangki di dinding belakang.",
        ],
        2.5,
        180,
    )
    return s


def section():
    s = Sheet("A-04", "Potongan membujur lewat tangga", "1:50")
    v = View(s, 40, 62, 50, v0=-0.75)
    for depth, g, cut, c in outline("today", 0, at=2.9):
        for q in g.geoms if hasattr(g, "geoms") else [g]:
            if q.geom_type != "Polygon" or q.area < 1e-4:
                continue
            v.s.poly([v.P(y, max(z, -0.72)) for y, z in q.exterior.coords[:-1]], "#5a5f63" if cut else c, 0.25 if cut else 0.05, INK if cut else GREY)
    v.line((-0.3, 0), (0, 0), w=0.4)
    for z, n in ((F1, "+0,25"), (F2, "+3,49"), (ROOF, "+6,64")):
        v.line((DEPTH + 0.1, z), (DEPTH + 0.5, z), w=0.15)
        v.text(DEPTH + 0.12, z + 0.14, n, 2.2)
    v.dim([0, 2.5, FRONT, plan.HOOD, STAIR[1], STAIR[2], BACK, DEPTH], 52, size=2.1)
    v.dim([F1, F1 + 2.6, SLAB2, plan.CEIL2, ROOF], 33, axis="v", size=2.1)
    v.text(0, 8.75, "POTONGAN unit kiri pada x = 2,90 m, melihat ke dinding tetangga", 3.2, bold=True)
    s.notes(40, 46, ["Cahaya masuk lewat kaca di atas tangga; kisi di bawah kacanya melepas udara panas."], 2.5, 300)
    return s


def site():
    s = Sheet("A-08", "Tapak, atap, dan air hujan", "1:75")
    v = View(s, 22, 46, 75)
    items = [
        q
        for q in shown("today", hide=ly.numbers(ly.CEIL, ly.WASTE, ly.WATER, ly.POWER, ly.NET, ly.SWITCH, ly.LIGHT, ly.AIR))
        if q.tag in (ly.LAND, ly.ROOF, ly.RAIN, ly.COVER, ly.GEAR, ly.STORM)
    ]
    for q in sorted(items, key=lambda q: q.hi[2]):
        g = MultiPoint(q.mesh.vertices[:, :2]).convex_hull
        if g.geom_type == "Polygon" and g.area > 1e-3:
            v.shape(g, fill=colour(q, 0.5), w=0.06, c=GREY)
    grids(v)
    v.text(0, DEPTH + 1.55, "ATAP DAN HALAMAN", 3.2, bold=True)
    for x in (1.5, 10.5):
        v.s.ax.annotate("", v.P(x, 3.2), v.P(x, 6.6), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.6))
        v.text(x, 6.9, f"miring {fr.ROOF_RISE * 100:.1f} %", 2.1, ha="center", c=BLUE, bg=True)
    v.dim([0, BORDER, WIDTH], 39, size=2.1)
    r = climate.rain()
    gives, asked = climate.tank()
    s.head(214, 281, "Air hujan", f"Hujan rencana {PLOT['design_rain']:.0f} mm/jam selama lima menit")
    y = s.table(
        214,
        270,
        [("Bagian, satu unit", 80), ("Datang (l/s)", 34), ("Sanggup (l/s)", 34)],
        [
            ("Talang depan 160 x 140", f"{r['roof']:.1f}", f"{r['gutter']:.1f}"),
            ("Dua pipa tegak 100 mm", f"{r['roof']:.1f}", f"{r['pipes']:.1f}"),
            ("Pipa halaman 110 mm di bawah rumah", f"{r['yard']:.1f}", f"{r['under']:.1f}"),
        ],
        h=5.4,
        size=2.4,
    )
    y = s.notes(
        214,
        y - 8,
        [
            "Atap jatuh ke depan, sehingga halaman belakang hanya menerima hujannya sendiri.",
            f"Bila kedua pipa halaman tersumbat, taman menahan air {r['minutes_blocked']:.0f} menit sebelum teras basah. Lantai dalam 150 mm lebih tinggi dari taman.",
            f"Satu pipa tegak mengisi tangki hujan 700 liter: kira-kira {gives:.0f} m3 setahun untuk taman, mobil, dan lantai (diminta {asked:.0f}).",
            "Pasang katup balik di ujung pipa halaman bila air di jalan pernah lebih tinggi dari +0,05 m. Tinggi banjir belum diketahui.",
        ],
        2.5,
        186,
    )
    s.head(214, y - 5, "Luas")
    cover_ = 2 * (6 - 2 * GAP) * (BACK - FRONT)
    gross = cover_ + 2 * ((6 - 2 * GAP) * (BACK - plan.HOOD) + 2.78 * 0.5)
    s.table(
        214,
        y - 12,
        [("Hal", 80), ("Rumah ini", 34), ("Batas", 34)],
        [
            ("Tertutup bangunan", f"{cover_:.1f} m2, {cover_ / 180:.1%}", "60 %"),
            ("Lantai, dua lantai, dua unit", f"{gross:.0f} m2", "kira-kira 200"),
            ("Garis depan bangunan", f"{BALCONY:.2f} m", "2,50 m"),
            ("Balkon menggantung", f"{FRONT - BALCONY:.2f} m", "< 1,50 m"),
        ],
        h=5.4,
        size=2.4,
    )
    return s


def spaces_plan():
    def extra(v, floor):
        for u in units.UNITS:
            if u.when == AFTER:
                continue
            for what, _, b in u.kind.spaces:
                q = u.box(b)
                if what == "wet" or not floor - 0.35 < q[4] < floor + 1.9 or (u.room == "outside" and q[2] < 3):
                    continue
                v.rect(q[0], q[1], q[2], q[3], fill="none", w=0.12, c={"use": GREEN, "move": RED, "care": BLUE}[what])

    s, _ = two_plans("A-09", "Ruang untuk memakai, membuka, dan merawat", "today", extra, labels=False)
    s.text(217, 34.5, "Hijau: orang memakainya, kursi terisi. Merah: daun atau pintu bergerak. Biru: untuk membersihkan, memperbaiki, mengganti", 2.2)
    return s


# ---- structure
def raft():
    s = Sheet("S-01", "Rakit dengan rusuk", "1:75")
    v = View(s, 40, 48, 75)
    (u0, u1), (y0, y1) = (fr.EDGE_OF_RAFT[0], 6 - fr.EDGE_OF_RAFT[0]), (FRONT - fr.EDGE_OF_RAFT[1], BACK + fr.EDGE_OF_RAFT[1])
    w = fr.RIB[0] / 2
    for h in "LR":
        X = lambda u: x_of(h, u)
        v.rect(X(u0), X(u1), y0, y1, fill="#eef0f0", w=0.4)
        for u in LINES.values():
            v.rect(X(u - w), X(u + w), y0, y1, fill="#d3d8da", w=0.15)
        for y in (*ROWS.values(), *fr.RIBS):
            v.rect(X(u0), X(u1), y - w, y + w, fill="#d3d8da", w=0.15)
        for u in LINES.values():
            for y in ROWS.values():
                v.rect(X(u - COL / 2), X(u + COL / 2), y - COL / 2, y + COL / 2, fill="#4a4f52", w=0.2)
        for name, (a, b, c, d) in services.HOLES_RAFT.items():
            v.rect(X(a), X(c), b, d, fill="white", w=0.25, c=RED)
    grids(v, y1=DEPTH - 0.6)
    v.dim([0, u0, LINES["A"], 6, 12 - u0, 12], 41, size=1.9)
    v.dim([y0, *sorted((*ROWS.values(), *fr.RIBS)), y1], 31, axis="v", size=1.9)
    F, m = rc.FAM["rib"], fr.Frame().solve()
    D = rc.design(m)
    soil = D["soil"][0]
    s.head(226, 281, "Rakit satu unit")
    y = s.notes(
        226,
        273,
        [
            f"Pelat {fr.RAFT * 1000:.0f} mm, atas {SLAB1:+.2f}; tulangan D{rc.RAKIT['d']}-{rc.RAKIT['s']} dua arah, atas dan bawah.",
            f"Rusuk {fr.RIB[0] * 1000:.0f} x {fr.RIB[1] * 1000:.0f} mm: {F['top'][0]}D{F['top'][1]} atas, {F['bot'][0]}D{F['bot'][1]} bawah, {F['side'][0]}D{F['side'][1]} pinggang, sengkang D10-{F['s1']}.",
            "Selimut 75 mm ke tanah, 50 mm ke bekisting sisi, 40 mm atas. Lantai kerja 50 mm di atas urugan padat 350 mm.",
            "Merah: lubang untuk pipa. Tulangan berhenti di depannya dan ditambah di sampingnya. Pipa di bawah rakit lurus, dalam selongsong lewat rusuk, terbuka di kedua ujung.",
            "Jangan membuat lubang lain tanpa insinyur.",
        ],
        2.5,
        176,
    )
    s.head(226, y - 5, "Mengapa rakit")
    total = (
        sum(m.at["D"].values()) + sum(q * m.k[i][2] for i, q in m.w["D"].items()) + sum(m.at["L"].values()) + sum(q * m.k[i][2] for i, q in m.w["L"].items())
    )
    y = s.notes(
        226,
        y - 13,
        [
            f"Tanah belum diuji, maka dipakai {PLOT['soil_pressure']:.0f} kPa. Beban satu unit {total:.0f} kN; di bawah rakit rata-rata {total / sum(m.soil.values()):.0f} kPa.",
            f"Telapak setempat perlu sedikitnya {total / PLOT['soil_pressure']:.0f} m2 dari {(6 - 2 * GAP) * (BACK - FRONT):.0f} m2 luas bangunan, dan tidak boleh melewati garis batas.",
        ],
        2.5,
        176,
    )
    s.table(
        226,
        y - 6,
        [("Tekanan tanah terbesar", 74), ("Nilai (kPa)", 34), ("Izin (kPa)", 34)],
        [("Beban biasa", f"{soil['usual']:.0f}", f"{PLOT['soil_pressure']:.0f}"), ("Gempa", f"{soil['quake']:.0f}", f"{1.33 * PLOT['soil_pressure']:.0f}")],
        h=5.4,
        size=2.4,
    )
    return s


def beams_plan():
    s = Sheet("S-02", "Balok dan pelat lantai 2, ring balok", "1:75")
    for ox, k, tag, name in ((40, "B", "B1", f"LANTAI 2, atas beton {SLAB2:+.2f}"), (228, "R", "RB1", f"RING BALOK, atas {ROOF:+.2f}")):
        v = View(s, ox, 48, 75, v0=1.6)
        for h in "LR":
            X = lambda u: x_of(h, u)
            if k == "B":
                v.rect(X(GAP), X(6 - GAP), BALCONY, BACK, fill="#f1f3f3", w=0.25)
                a, b, c, d = bars.HOLE
                v.rect(X(a), X(b), c, d, fill="white", w=0.3)
                v.line((X(a), c), (X(b), d), w=0.12)
                v.line((X(a), d), (X(b), c), w=0.12)
            w = fr.SECTIONS[k][0] / 2
            for u in LINES.values():
                v.rect(X(u - w), X(u + w), ROWS[1], ROWS[3], fill="#cfd6da", w=0.15)
            for y in ROWS.values():
                v.rect(X(LINES["A"]), X(LINES["B"]), y - w, y + w, fill="#cfd6da", w=0.15)
            if k == "B":
                v.rect(X(LINES["A"] + w), X(LINES["B"] - w), EDGE - 0.125, EDGE + 0.125, fill="#dfe4e6", w=0.15)
                v.rect(X(STAIR[0] - 0.25), X(STAIR[0]), ROWS[2] + w, EDGE - 0.125, fill="#dfe4e6", w=0.15)
                v.text(X(3.9), EDGE + 0.42, "BA1 250 x 400", 2, ha="center", bg=True)
                v.text(X(1.2), 8.3, "BA2 250 x 400", 2, ha="center", bg=True)
                v.text(X(4.0), 8.3, "lubang tangga", 2, ha="center", bg=True)
                v.text(X(3.0), 10.9, f"pelat {rc.PLAT['h']}, D{rc.PLAT['d']}-{rc.PLAT['s']} dua arah, dua lapis", 1.9, ha="center", bg=True)
            for u in LINES.values():
                for y in ROWS.values():
                    v.rect(X(u - COL / 2), X(u + COL / 2), y - COL / 2, y + COL / 2, fill="#4a4f52", w=0.2)
            b, d, _ = fr.SECTIONS[k]
            v.text(X(3.0), ROWS[1] + 0.42, f"{tag} {b * 1000:.0f} x {d * 1000:.0f}", 2.1, ha="center", bg=True)
        grids(v, y0=2.1, y1=BACK + 0.4)
        v.text(0, BACK + 1.95, name, 3.2, bold=True)
        v.dim([0, LINES["A"], LINES["B"], 6, 12], 41, size=1.9)
    return s


def bars_of(member):
    return [b for b in bars.bars if b["member"] == member]


def frame_elevation():
    s = Sheet("S-05", "Portal as A, setiap batang dari model", "1:50")
    v = View(s, 46, 42, 50, u0=2.6, v0=-0.6)
    for q in bars.solids:
        x0, x1, y0, y1, z0, z1 = q["b"]
        if q["name"] in ("B1 as A", "RB1 as A", "K1 A1", "K1 A2", "K1 A3", "RR1 as A"):
            v.rect(y0, y1, z0, z1, fill="#f2f3f2", w=0.3)
    tone = {"Kolom": BROWN, "Balok lantai": BLUE, "Balok atap": BLUE, "Rusuk rakit": GREEN}
    for name in ("RR1 as A", "K1 A1", "K1 A2", "K1 A3", "B1 as A", "RB1 as A"):
        for b in bars_of(name):
            p = [(q[1], q[2]) for q in b["pts"]]
            p += p[:1] if b["closed"] else []
            if b["kind"].startswith("Sengkang"):
                ys, zs = [q[0] for q in p], [q[1] for q in p]
                v.line((min(ys), min(zs)), (max(ys), max(zs)), w=0.05, c=GREY)
            else:
                v.pl(p, w=0.22, c=tone[b["kind"]])
    v.dim([FRONT - 0.6, *ROWS.values(), BACK + 0.6], 36, size=2.1)
    v.dim([SLAB1 - fr.RIB[1], SLAB1, SLAB2, ROOF], 38, axis="v", size=2.1)
    B, R, K = rc.FAM["B"], rc.FAM["R"], rc.KOL
    s.head(290, 281, "Tulangan")
    y = s.notes(
        290,
        273,
        [
            f"Kolom K1 {K['b']} x {K['b']}: {K['n']}D{K['d']}. Sengkang D10 dengan dua kait silang: {K['s1']} mm sepanjang {K['lo']} mm di ujung dan di sambungan, {K['s2']} mm di tengah.",
            f"Sambungan lewatan {rc.LAP} mm di tengah tinggi lantai bawah.",
            f"Balok B1 {B['b']} x {B['h']}: atas {B['top'][0]}D{B['top'][1]}, bawah {B['bot'][0]}D{B['bot'][1]}, pinggang {B['side'][0]}D{B['side'][1]}; sengkang D10-{B['s1']} sepanjang 2h, lalu {B['s2']}.",
            f"Ring balok RB1 {R['b']} x {R['h']}: {R['top'][0]}D{R['top'][1]} atas dan bawah; sengkang D10-{R['s1']} dan {R['s2']}.",
            f"Kolom berakhir {bars.STUB * 1000:.0f} mm di atas ring balok, agar kait biasa muat di atas tulangan balok.",
            f"Kait 90 derajat, {bars.TAIL(1):.1f} d dari sumbu.",
            f"{len(bars.bars)} batang satu unit diperiksa: tidak ada dua yang berada di tempat yang sama, dan tidak ada yang bertemu pipa.",
        ],
        2.5,
        104,
    )
    for i, (t, c) in enumerate((("kolom", BROWN), ("balok", BLUE), ("rusuk", GREEN), ("sengkang", GREY))):
        s.line(290, y - 6 - 5 * i, 300, y - 6 - 5 * i, w=0.6, c=c)
        s.text(303, y - 6 - 5 * i, t, 2.4)
    return s


def member_sections():
    s = Sheet("S-07", "Penampang kolom, balok, dan rusuk", "1:10")
    k = 0
    for name, title, b, h, z0, axis, at in (
        ("K1 A2", "Kolom K1", COL, COL, None, 2, 2.6),
        ("B1 as A", "Balok B1, dekat kolom", 0.30, 0.45, SLAB2 - 0.45, 1, 5.35),
        ("RB1 as A", "Ring balok RB1", 0.25, 0.40, ROOF - 0.40, 1, 5.35),
        ("BA1", "Balok anak BA1", 0.25, 0.40, SLAB2 - 0.40, 0, 3.0),
        ("BA2", "Balok anak BA2", 0.25, 0.40, SLAB2 - 0.40, 1, 8.2),
        ("RR1 as A", "Rusuk rakit RR1", 0.40, 0.70, SLAB1 - 0.70, 1, 6.2),
    ):
        ox, oy = 46 + (k % 3) * 122, 178 - (k // 3) * 118
        k += 1
        mid = {
            "K1 A2": (LINES["A"], ROWS[2]),
            "B1 as A": (LINES["A"],),
            "RB1 as A": (LINES["A"],),
            "BA1": (EDGE,),
            "BA2": (STAIR[0] - 0.125,),
            "RR1 as A": (LINES["A"],),
        }[name]
        v = View(s, ox, oy, 10 if h < 0.6 else 12.5, u0=-b / 2)
        v.rect(-b / 2, b / 2, 0, h, fill="#f4f4f2", w=0.5)
        near = [q for q in bars_of(name) if q["closed"]]
        if near:
            q = min(near, key=lambda q: abs(q["pts"][0][axis] - at))
            ring = [(p[0] - mid[0], p[1] - mid[1] + h / 2) if axis == 2 else (p[1 - axis] - mid[0], p[2] - z0) for p in q["pts"]]
            v.pl(ring, w=0.7, c=GREY, close=True)
        for q in bars_of(name):
            if q["closed"] or q["label"] in ("kait silang", "stek"):
                continue
            for a, c in zip(q["pts"], q["pts"][1:]):
                if min(a[axis], c[axis]) < at < max(a[axis], c[axis]):
                    t = (at - a[axis]) / (c[axis] - a[axis])
                    p = [a[i] + t * (c[i] - a[i]) for i in range(3)]
                    x, y = (p[0] - mid[0], p[1] - mid[1] + h / 2) if axis == 2 else (p[1 - axis] - mid[0], p[2] - z0)
                    v.s.circ(*v.P(x, y), q["d"] / 2000 * v.k, fill=INK, w=0.1)
        v.dim([-b / 2, b / 2], oy - 6, size=2.3)
        v.dim([0, h], ox - 5, axis="v", size=2.3)
        s.text(ox + b / 2 * v.k, oy + h * v.k + 6, title, 3, ha="center", bold=True)
    s.text(14, 36, "Digambar dari daftar batang pada potongan itu. Kait silang kolom dan stek tidak digambar", 2.3, c=GREY)
    return s


def rules_sheet():
    s = Sheet("S-10", "Hasil hitungan dan cek pasal", "-")
    m = fr.Frame().solve()
    D, R, bad = rc.broken(m)
    d = m.drift()
    s.head(14, 281, "Cek pasal", "SNI 2847:2019; yang bertanda 1726 dari SNI 1726:2019")
    cols = [("Pasal", 24), ("Yang diperiksa", 88), ("Nilai", 24), ("Batas", 28), ("", 10)]
    s.table(
        14,
        270,
        cols,
        [(c, w[:62], v, l.replace(">=", "min").replace("<=", "maks"), "ok" if ok else "TIDAK") for c, w, v, l, ok in R],
        h=4.9,
        size=2.05,
        colour=lambda t, v: RED if v == "TIDAK" else GREEN if v == "ok" else INK,
    )
    s.head(200, 281, "Kekuatan yang terpakai di tempat terberat")
    part = {"cols": "Kolom", "joints": "Joint", "slab": "Pelat lantai", "raft": "Pelat rakit", "soil": "Tanah"}
    what = {"": "lentur + aksial", "top": "lentur atas", "bot": "lentur bawah", "V": "geser", "T": "puntir", "j": "geser joint", "P": "pons", "E": "gempa"}
    rows = [(part.get(g, g.split(", ")[-1]), what.get(q[4:], q), f"{v:.0%}", n) for g, w in rc.worst_of(D).items() for q, (v, n) in w.items()]
    y = s.table(200, 273, [("Bagian", 44), ("Oleh", 36), ("Terpakai", 22), ("Letak", 24)], rows, h=4.7, size=2.1)
    s.head(200, y - 7, "Gempa")
    y = s.notes(
        200,
        y - 15,
        [
            f"Berat satu unit {sum(m.W.values()):.0f} kN, gaya geser dasar {m.V:.1f} kN ({m.Cs:.3f} W).",
            f"Atap bergerak {d['x']['roof'] * 1000:.0f} mm ke arah tetangga; celah {GAP * 1000:.0f} mm.",
            "OpenSees menghitung rangka yang sama dan memberi hasil yang sama. Ia diberi bentuk dan beban yang sama, jadi kesalahan di situ akan terulang.",
        ],
        2.4,
        128,
    )
    s.head(334, 281, "Bila dugaan salah")
    holds = lambda **kw: (
        "semua pasal masih terpenuhi"
        if not rc.broken(fr.Frame(**kw).solve())[2]
        else "TIDAK terpenuhi: "
        + ("tekanan tanah melewati izin" if all(b.startswith("soil") for b in rc.broken(fr.Frame(**kw).solve())[2]) else "lihat hitungan")
    )
    ks = fr.P["KS"]
    s.notes(
        334,
        273,
        [
            f"SDS 1,20 g: {holds(SDS=1.2)} (dipakai 0,80).",
            f"Tanah 45 kPa: {holds(QA=45, KS=5400)}.",
            f"Tanah 40 kPa: {holds(QA=40, KS=4800)}.",
            f"Pegas tanah setengahnya: {holds(KS=ks / 2)}.",
            f"Pegas dua kali lebih kaku, izin sama: {holds(KS=2 * ks)}.",
            "Uji tanah dan peta gempa resmi mengganti dugaan ini sebelum apa pun dibangun.",
        ],
        2.4,
        72,
    )
    assert not bad
    return s


# ---- services
def pipes_sheet(no, title, kinds, legend, notes):
    def extra(v, floor):
        for h, kind, d, pts, when in services.RUNS:
            if kind not in kinds or when == AFTER:
                continue
            for a, b in zip(pts, pts[1:]):
                low = min(a[2], b[2]) < 3.2
                if low != (floor == F1):
                    continue
                p, q = (x_of(h, a[0]), a[1]), (x_of(h, b[0]), b[1])
                if abs(p[0] - q[0]) + abs(p[1] - q[1]) < 0.02:
                    v.s.circ(*v.P(*p), 0.9, fill=kinds[kind], w=0.1, c=kinds[kind])
                else:
                    under = floor == F1 and max(a[2], b[2]) < 0.1
                    v.line(p, q, w=0.32 if d < 0.06 else 0.55, c=kinds[kind], st=(0, (4, 2)) if under else "-")

    s, _ = two_plans(no, title, "today", extra, only_walls=True, labels=False)
    x = 217
    for t, c in legend:
        s.line(x, 35, x + 7, 35, w=0.6, c=c)
        s.text(x + 9, 35, t, 2.1)
        x += 14 + len(t) * 1.45
    s.text(22, 34.5, notes, 2.1, c=GREY)
    return s


def circuits_sheet():
    s = Sheet("E-05", "Sirkuit, air, energi, dan perawatan", "-")
    s.head(14, 281, "Sirkuit satu unit", "Setiap sirkuit dengan pemutus arus bocor 30 mA")
    rows = [
        (
            k[2:]
            .replace("lights", "lampu")
            .replace("sockets", "stopkontak")
            .replace("kitchen", "dapur")
            .replace("laundry", "cuci")
            .replace("water heaters", "pemanas air")
            .replace("pump", "pompa")
            .replace("car", "mobil"),
            f"{a} A",
            f"{w:.0f}",
            f"{w / (230 * a):.0%}",
        )
        for k, (h, a, w) in services.CIRCUITS.items()
        if h == "L"
    ]
    y = s.table(14, 270, [("Sirkuit", 62), ("Pemutus", 24), ("Beban (W)", 28), ("Terpakai", 24)], rows, h=5.2, size=2.3)
    od, us, sun, floor = climate.energy()
    b, w, rn = climate.water()
    s.head(14, y - 8, "Energi dan air", "Perkiraan kami untuk delapan orang")
    s.table(
        14,
        y - 17,
        [("Hal", 74), ("Biasa", 30), ("Rumah ini", 34)],
        [
            ("Listrik (kWh per tahun)", f"{sum(od.values()):.0f}", f"{sum(us.values()):.0f}"),
            ("Dari panel surya 3,5 kW", "", f"{sun:.0f}"),
            ("Air (liter per orang per hari)", f"{b:.0f}", f"{w:.0f}"),
            ("dari hujan", "", f"{rn:.0f}"),
        ],
        h=5.2,
        size=2.3,
    )
    s.head(170, 281, "Merawat rumah ini", "Setiap barang punya ruang kosong untuk dicapai, dan diperiksa terhadap model")
    s.table(
        170,
        270,
        [("Apa", 58), ("Bagaimana dicapai", 116), ("Kapan", 40)],
        [
            ("Pompa, katup utama", "Di halaman, di bawah penutup; katup di lemari pipa", "tiap bulan"),
            ("Tangki air", "Berdiri di depannya, tutup setinggi 1,4 m", "2 x setahun"),
            ("Saringan lantai, leher angsa", "Kisi diangkat dari dalam kamar mandi", "tiap bulan"),
            ("Pipa di bawah rumah", "Tongkat dari bak belakang atau depan, dan dari tutup di pipa tegak; pipa lurus dapat ditarik", "bila tersumbat"),
            ("Tangki septik", "Dua tutup terkunci di taman depan, bukan di bawah mobil", "3 tahun"),
            ("AC", "Unit luar di rangka halaman dan di balkon; saringan dari tangga kecil", "3 bulan"),
            (
                "Talang depan",
                "Saringan daun di atasnya; dari balkon, terikat di angkur pada dinding. Pipa tegak lewat tutupnya di bawah",
                "sebelum musim hujan",
            ),
            ("Panel surya, kaca atap", "Tangga dan dua orang; tali di angkur atap. Bukan pekerjaan penghuni", "2 x setahun"),
            ("Panel listrik", "Di samping pintu masuk, uji tombol arus bocor", "6 bulan"),
            ("Pipa di atas plafon, ruang atap", "Pintu plafon di KM bawah, dapur, dan selasar atas", "bila bocor"),
            ("Kayu tangga dan pagar", "Minyak atau cat ulang; semua sambungan baut", "5 tahun"),
        ],
        h=6.2,
        size=2.2,
    )
    s.head(170, 189, "Kesalahan yang diperhitungkan")
    s.notes(
        170,
        181,
        [
            "Keran lupa ditutup: lantai kamar mandi dan ruang cuci jatuh ke saringan. Dapur tidak punya saringan: airnya keluar lewat pintu ke teras.",
            "Kompor lupa dimatikan: alarm panas di dapur membangunkan semua lewat radio; tabung gas di luar, terkunci dan berkisi.",
            "Anak memanjat: pagar 1,10 m tanpa pijakan di dekatnya, 2,20 m di sekitar unit AC; pintu anak di bawah dan di atas tangga; kait kedua setinggi 1,55 m di setiap pintu ke luar; tutup tangki terkunci. Tidak ada gerbang di jalan.",
            "Air panas: termostat berhenti di 38 derajat.",
            "Talang tersumbat: tumpah ke depan. Pelampung tangki rusak: air keluar terlihat di taman.",
            "Tukang salah 20 mm: celah ke tetangga 100 mm, atap memakai 54 mm.",
        ],
        2.4,
        220,
    )
    return s


def split_sheet():
    s = Sheet("C-01", "Dari satu rumah menjadi dua", "-")
    now, later = quantities.take()
    a, _ = quantities.over_years(now, later)
    s.head(14, 281, "Urutan pekerjaan", "Unit kiri tetap dihuni; struktur tidak disentuh")
    s.table(
        14,
        270,
        [("", 8), ("Langkah", 126), ("Di mana", 40), ("Hari", 16)],
        [
            ("1", "Kosongkan ruang keluarga; tutup debu ke ruang lain", "kanan, bawah", "1"),
            ("2", "Buka panel penutup di balik tempat lemari tangga", "kanan, bawah", "1"),
            ("3", "Rakit tangga baja dan kayu, sama dengan yang kiri; lepas pagar sementara di atasnya", "kanan", "3"),
            ("4", "Lemari dan gudang di bawah tangga", "kanan, bawah", "2"),
            ("5", "Dapur: buka penutup pipa, buka tutup selongsong gas dan udara, pasang kabinet, bak, kompor, penyedot", "kanan, belakang", "4"),
            ("6", "Tutup dua bukaan bawah dengan bata ringan di kedua sisi celah", "kedua unit", "4"),
            ("7", "Meter listrik kedua; lepas kabel, data, dan pipa antar unit di katupnya", "kedua unit", "2"),
            ("8", "Tembok batas di halaman dan pagar batas di depan", "luar", "4"),
            ("9", "Tutup bukaan atas paling akhir; plester dan cat", "kedua unit", "4"),
        ],
        h=6.2,
        size=2.4,
    )
    s.notes(
        14,
        200,
        [
            f"Perkiraan 25 hari kerja dan Rp {a['split'] / 1e6:.0f} juta, dengan harga dugaan.",
            "Selama langkah 1 sampai 5, penghuni atas kanan turun lewat tangga kiri.",
            "Air tidak pernah putus: tiap unit punya tangki, pompa, dan tangki septik sejak awal.",
            "Pemecahan sertifikat, izin, dan meter PAM kedua diurus di kantor setempat; belum ditanyakan.",
        ],
        2.5,
        190,
    )
    s.head(214, 281, "Yang berubah")
    s.table(
        214,
        270,
        [("Hal", 66), ("Hari ini", 58), ("Setelah dipisah, tiap unit", 62)],
        [
            ("Kamar tidur", "6", "3"),
            ("Kamar mandi", "4", "2"),
            ("Tangga", "1", "1"),
            ("Dapur", "1", "1"),
            ("Tempat makan", "8", "5"),
            ("Menjemur", "tali di dua tempat, 42 m", "tali di atas tangga, 21 m"),
            ("Tempat mobil", "2", "1"),
            ("Yang dilepas", "panel di celah, 3 sambungan", "-"),
        ],
        h=6.2,
        size=2.4,
    )
    return s


PLACES = [  # the pictures of render/, what they show, and what one may say about it
    (
        "family.jpg",
        "Ruang keluarga",
        "Setinggi dua lantai, di bawah kaca atap. Kipas, televisi kecil, dan meja di antara dua sofa. Kelak tangga kedua naik di sini.",
    ),
    ("dining.jpg", "Makan dan dapur", "Meja untuk delapan orang. Dari sini terlihat dapur, bangku, dan pohon di taman."),
    ("guests.jpg", "Masuk dan ruang tamu", "Dua kavling terasa sebagai satu ruang. Panel kayu di lantai dan dinding menutup celah gempa."),
    ("bedroom.jpg", "Kamar depan", "Di balik kisi kayu balkon, sehingga jalan tidak melihat ke dalam. Kasa baja halus menggantikan teralis."),
    ("garden.jpg", "Teras belakang", "Dua bangku di bawah pohon kecil. Tangki, pompa, dan lemari kebun berdiri di ujung-ujungnya."),
    ("bath.jpg", "Kamar mandi bawah", "Lantai rata, tempat duduk kayu, dan pegangan yang dapat dilipat."),
]


def pictures_of(folder):
    """The pictures that render/make.py made, when they show this very design. A folder of another design stops the job"""
    folder = pathlib.Path(folder)
    shows = (folder / "design.txt").read_text(encoding="utf-8").strip() if (folder / "design.txt").exists() else None
    if shows is None:
        return None, []
    if shows != DESIGN:
        raise SystemExit(f"the pictures in {folder} show design {shows}, and this is {DESIGN}. Make them again with render/make.py")
    return folder / "cover.jpg", [(folder / f, t, w) for f, t, w in PLACES]


def main(path, folder=None):
    bars.build()
    house.build()
    poster, pictures = pictures_of(folder) if folder else (None, [])
    first = cover(pictures[0][0] if pictures else None)
    basis()
    specification_sheet()
    two_plans("A-01", "Denah hari ini, satu rumah", "today")
    two_plans("A-02", "Denah setelah dipisah, dua rumah", "after")
    for make in (elevations, section, doors_and_windows, site, spaces_plan, raft, beams_plan, frame_elevation, member_sections, rules_sheet):
        make()
    pipes_sheet(
        "M-01",
        "Air bersih, air panas, air kotor, gas",
        {"cold": BLUE, "hot": RED, "waste": BROWN, "main": "#123f78", "gas": "#c9a400"},
        (("dingin", BLUE), ("panas", RED), ("kotor", BROWN), ("PAM", "#123f78"), ("gas", "#c9a400")),
        "Putus-putus: di bawah rumah, lurus dan terbuka di kedua ujung. Titik: pipa tegak",
    )
    pipes_sheet(
        "M-02",
        "Air hujan, pipa AC, saluran udara",
        {"rain": "#1c8c96", "refrigerant": BROWN, "condensate": BLUE, "air": GREY},
        (("hujan", "#1c8c96"), ("pipa AC", BROWN), ("tetes AC", BLUE), ("udara", GREY)),
        "Putus-putus: di bawah rumah. Penyedot dapur dan kipas kamar mandi membuang ke luar",
    )
    circuits_sheet()
    split_sheet()
    sheets_more.build(sys.modules[__name__], pictures)
    order = {n: i for i, n in enumerate(("G", "A", "S", "M", "E", "C"))}
    pages = sorted(sh.SHEETS, key=lambda s: (order[s.no[0]], s.no))
    x, y = first.index_at
    for i, p in enumerate(pages):
        first.text(x + 98 * (i // 9), y - 5.4 * (i % 9), f"{p.no}   {p.title}", 2.3)
    faults = [f for p in pages for f in sh.layout_faults(p)]
    with PdfPages(path, metadata=dict(Title=f"Rumah Skylight, desain {DESIGN}", CreationDate=None, ModDate=None)) as pdf:
        for p in ([sheets_more.Front(poster, DESIGN, sh.BLOCK["date"])] if poster else []) + pages:
            pdf.savefig(p.fig)
    print("\n".join(faults[:60]))
    print(f"=> {len(pages)} sheets, {len(faults)} faults in their layout")
    return bool(faults)


assert DATA and SLAB1 and TODAY
if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else None))
