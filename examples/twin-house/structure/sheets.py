"""The drawing set, A3 landscape, vector PDF. Everything drawn is read from bars.py, concrete.py, frame.py, services.py and house.py."""

import json, math, os, sys
import numpy as np
import matplotlib

matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon as MP
from shapely.geometry import Polygon, LineString
import frame as fr, concrete as rc, bars, coord, quantities as bom

import sheet
from levels import C2, F2
from project import REVISION
from sheet import Sheet, View, layout_faults, SHEETS, INK, GREY, RED, BLUE, GREEN, BROWN

DATE, REV = "28-12-2026", REVISION
sheet.BLOCK.update(
    project="RUMAH KEMBAR 2 UNIT, 2 LANTAI",
    about=f"BANGUNAN DASAR (base building) - 2 kavling 6 x 15 m, Rev {REV}",
    note="Fasad dan detail desain: lihat permintaan pelanggan. Unit kanan = cermin",
    mark="DRAF UNTUK REVIEW",
    limit="BUKAN UNTUK PELAKSANAAN",
    checked="Belum diperiksa insinyur",
    scale="Skala (A3)",
    revision="Revisi",
    number="No. gambar",
    rev=REV,
    date=DATE,
)

XG = {"A": bars.X["A"], "B": bars.X["B"], "C": bars.X["C"]}
YG = {str(k): v for k, v in fr.YR.items()}
S = lambda kind: [s for s in bars.solids if s["kind"] == kind]


def cut(p, ax, at):
    """Section of a house solid with the plane axis=at, as a shapely polygon in the two other axes."""
    v, o = p["vec"], p["outline"]
    k = [i for i in range(3) if i != ax]
    w = max(range(3), key=lambda i: abs(v[i]))
    b = coord.bb(p)
    if not b[2 * ax] + 1e-6 < at < b[2 * ax + 1] - 1e-6:
        return None
    if w == ax:
        return Polygon([(q[k[0]], q[k[1]]) for q in o], [[(q[k[0]], q[k[1]]) for q in h] for h in p["holes"]])
    sloped = len({round(q[w], 4) for q in o}) > 1
    f = [i for i in range(3) if i != w]
    u = [i for i in f if i != ax][0]
    base = Polygon([(q[f[0]], q[f[1]]) for q in o], [[(q[f[0]], q[f[1]]) for q in h] for h in p["holes"]])
    ln = LineString([(at, -99), (at, 99)] if f[0] == ax else [(-99, at), (99, at)]).intersection(base)
    out = []
    if sloped:
        A = np.linalg.lstsq(np.c_[[q[u] for q in o], np.ones(len(o))], [q[w] for q in o], rcond=None)[0]
    for g in ln.geoms if hasattr(ln, "geoms") else [ln]:
        if g.geom_type != "LineString":
            continue
        c = [q[1] if f[0] == ax else q[0] for q in g.coords]
        c0, c1 = min(c), max(c)
        q = []
        for uu, top in ((c0, 0), (c1, 0), (c1, 1), (c0, 1)):
            z = (A[0] * uu + A[1]) if sloped else o[0][w]
            z += v[w] * top
            q.append((uu, z) if u == k[0] else (z, uu))
        out.append(Polygon(q))
    from shapely.ops import unary_union

    return unary_union(out) if out else None


def house_cut(v, parts, ax, at, skip=(), light=False, keep=()):
    """The house cut at a plane. light=True gives the pale background for the MEP sheets."""
    cls = lambda p: (
        "wall"
        if p["tag"][:2] in ("04", "07")
        else "frame"
        if p["tag"][:2] == "03" or p["name"].startswith(("Floor beam", "Roof beam", "Upper slab"))
        else "open"
        if p["tag"][:2] in ("05", "08")
        else "roof"
        if p["tag"][:2] in ("09", "10", "20")
        else "land"
        if p["tag"][:2] in ("01", "02", "06")
        else "other"
    )
    for p in sorted(parts, key=lambda p: ["land", "other", "wall", "open", "roof", "frame"].index(cls(p))):
        t, n, c = p["tag"], p["name"], cls(p)
        if t[:2] in ("15", "16", "17", "18", "19") and t[:2] not in keep or int(t[:2]) >= 30 or any(k in t for k in skip) or n.endswith("swing"):
            continue
        g = cut(p, ax, at)
        if g is None or g.is_empty:
            continue
        glass = "glass" in n.lower() and "frame" not in n or p["material"] == "Glass"
        st = dict(
            wall=("#b9b9b9", 0.3, INK),
            frame=("#6d7378", 0.3, INK),
            open=(BROWN, 0.1, BROWN),
            roof=("#d9a48f", 0.22, INK),
            land=("#efe9dc", 0.1, GREY),
            other=("#e8e3da", 0.12, GREY),
        )[c]
        if n == "Front garden":
            st = ("#dbe6cd", 0.1, GREY)
        if glass:
            st = ("#bcd9ea", 0.12, BLUE)
        if light and c in ("wall", "frame"):
            st = ("#d9d9d9" if c == "wall" else "#bdbdbd", 0.1, "#999999")
        v.shape(g, fill=st[0], w=st[1], c=st[2])


def front_page(path):
    """The illustration, uncropped and edge to edge, above a title strip that still says what the set is."""
    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
    fig.patch.set_facecolor("#20262b")
    ax = fig.add_axes([0, 17 / 297, 1, 280 / 297])
    ax.imshow(plt.imread(path), aspect="auto", interpolation="lanczos")
    ax.axis("off")
    t = fig.add_axes([0, 0, 1, 17 / 297])
    t.set_xlim(0, 420)
    t.set_ylim(0, 17)
    t.axis("off")
    t.text(21, 8.5, "Rumah kembar 2 x (6 x 15 m)", fontsize=12.5, color="white", va="center", fontweight="bold")
    t.text(125, 8.5, f"Gambar bangunan dasar, draf Rev {REV}, {DATE}", fontsize=9.5, color="white", va="center")
    t.text(399, 8.5, "Draf untuk review, bukan untuk pelaksanaan", fontsize=9.5, color="#ffb4a8", va="center", ha="right", fontweight="bold")
    return fig


def cover():
    s = Sheet("S-00", "Catatan umum, dasar desain, dan titik tahan", "-")
    s.head(14, 281, "DAFTAR GAMBAR")
    s.table(14, 275, [("No.", 12), ("Judul", 100)], [(q[0], q[1]) for q in LIST], h=2.95, size=1.95)
    s.head(14, 193, "DASAR DESAIN")
    m = M
    s.table(
        14,
        187,
        [("Besaran", 56), ("Nilai", 56)],
        [
            ("Sistem struktur", "SRPMK, tiap unit berdiri sendiri"),
            ("R / Cd / Omega0 / rho", "8 / 5,5 / 3 / 1,3"),
            ("SDS, SD1  (ASUMSI)", f"{fr.P['SDS']:.2f} g ; {fr.P['SD1']:.2f} g".replace(".", ",")),
            ("Daya dukung izin tanah  (ASUMSI)", f"{fr.P['QA']:.0f} kPa di -0,90"),
            ("Berat seismik W, 1 unit", f"{sum(m.W.values()):.0f} kN"),
            ("Gaya geser dasar V = Cs W", f"{m.Cs:.3f} W = {m.V:.0f} kN".replace(".", ",")),
            ("Mati lantai: pelat + penutup + partisi", f"{fr.SLAB * 24:.2f} + 1,20 + {fr.PART:.2f} kPa".replace(".", ",")),
            ("Hidup: lantai / balkon, tangga / atap", f"{fr.L_H} / {fr.L_BAL} / {fr.L_R} kPa".replace(".", ",")),
            ("Beton", "fc' 25 MPa (setara K-300)"),
            ("Baja tulangan", "BjTS 420B, D10 D13 D16"),
            ("Selimut beton", "fondasi 75, balok/kolom 40, RB 48, pelat 20 mm"),
            ("Standar", "SNI 1726:2019, 1727:2020, 2847:2019"),
        ],
        h=5,
        size=2.4,
    )
    s.head(
        132,
        281,
        "TITIK TAHAN: JANGAN MENGECOR SEBELUM INI SELESAI",
        "Boleh dikerjakan sekarang: review, harga, pengukuran, penandaan as, contoh rakitan tulangan.",
    )
    y = s.notes(
        132,
        269,
        [
            "Insinyur struktur bersertifikat memeriksa, mengoreksi, dan menandatangani gambar serta perhitungan. Gambar ini dibuat dengan bantuan AI dan belum diperiksa siapa pun.",
            "Penyelidikan tanah (sondir atau bor) memberi daya dukung, muka air, dan kelas situs. Periksa juga urugan, rongga, dan penurunan. Di bawah 100 kPa, fondasi harus diperbesar.",
            "SDS dan SD1 lokasi diambil dari peta gempa untuk koordinat kavling. Desain ini masih memenuhi sampai kira-kira SDS 0,83; di atas itu celah gempa dan simpangan melewati batas dan kolom harus lebih kaku.",
            f"Jarak {fr.P['GAP'] * 1000:.0f} mm dari kedua garis batas samping (dilatasi 150 mm antar unit) sudah digambar di denah; lihat S-07.",
            "Sleeve pipa menembus sloof (17 titik per unit, A-03 dan M-01) diperiksa insinyur; posisi tidak boleh bergeser di lapangan.",
            "Batas kavling, posisi saluran, dan elevasi diukur di lapangan. Ukuran jalan dan saluran di model adalah perkiraan.",
            "Aturan setempat untuk KDB, sempadan, tinggi, balkon, dan atap carport dikonfirmasi tertulis.",
        ],
        wrap=274,
        size=2.7,
    )
    s.head(132, y - 3, "CATATAN UMUM")
    s.notes(
        132,
        y - 12,
        [
            "Ukuran dalam milimeter, elevasi dalam meter. Elevasi 0,00 = 200 mm di bawah lantai jadi lt 1. Jalan -0,20; lt 1 +0,20; lt 2 +3,30. Jangan mengukur dari gambar.",
            "Semua sengkang memakai kait gempa 135 derajat dengan ekor minimal 75 mm. Sengkang pertama 50 mm dari muka tumpuan.",
            "Tulangan balok menerus tanpa sambungan (batang 12 m cukup). Kolom disambung lewatan hanya di tengah tinggi lantai 1.",
            "Balok arah y (as A, B, C) memakai lapis tulangan luar; balok arah x (as 1-4) satu lapis di dalamnya.",
            "Sengkang kolom juga dipasang menerus di dalam joint balok-kolom. Bagian ini sering terlewat dan paling menentukan saat gempa.",
            "Beton dirawat basah minimal 7 hari. Perancah balok dan kantilever dilepas hanya atas persetujuan insinyur.",
            "Dinding pengisi memakai bata ringan. Bata merah lebih berat dan mengubah hitungan. Pertemuan dinding dengan kolom perlu detail terpisah.",
            "Belum didesain: tangga, dek kayu, kolom praktis, balok latei, rangka atap, kanopi, pelat lantai 1 di atas tanah. MEP adalah tata letak dan ukuran awal; diperiksa teknisi berlisensi (listrik: SLO).",
            "Unit kanan adalah cermin unit kiri. Tidak ada tulangan, balok, atau fondasi yang melewati garis batas.",
        ],
        wrap=274,
        size=2.7,
    )
    s.head(
        14,
        112,
        "BANGUNAN DASAR DAN PERMINTAAN PELANGGAN",
        "Gambar ini hanya bangunan dasar. Fasad dan detail desain masuk lewat daftar permintaan pelanggan (customer requests), bukan lewat perubahan di lapangan.",
    )
    s.table(
        14,
        102,
        [("Tetap: bangunan dasar", 118), ("Terbuka: permintaan pelanggan", 128), ("Wajib dihitung ulang insinyur jika diminta", 144)],
        [
            (
                "Garis batas, sempadan, dilatasi 75 mm tiap sisi",
                "Fasad: bentuk, bahan, warna, tekstur, pencahayaan",
                "Batu alam, roster beton, bata merah, atau dinding tinggi di fasad",
            ),
            (
                "Fondasi, sloof, kolom, balok, pelat, dan tulangannya",
                "Kusen, pintu, jendela (di luar kolom dan balok)",
                "Toren air di atap, panel surya, taman atap (belum ada di beban)",
            ),
            (
                "Letak tangga, lubang tangga kanan, dan pintu selasar",
                "Lantai, plafon, cat, railing, kanopi carport",
                "Lubang baru di pelat; pipa melewati balok atau kolom",
            ),
            ("KDB 55%, balkon terbuka 1,40 m", "Dapur, sanitair, lampu, lemari tanam, taman", "Menghilangkan atau menggeser kolom; menutup balkon"),
            ("Dua sambungan utilitas terpisah", "Bentuk atap bagian depan, talang, lisplang", "Rangka atap berat; genteng di atas 0,5 kPa"),
        ],
        h=6.2,
        size=2.5,
    )
    s.text(
        14, 59, "Setiap permintaan dicatat di lembar 'Permintaan pelanggan' pada berkas BOM: nomor, isi, dampak ke struktur, persetujuan insinyur, status.", 2.5
    )


ar = lambda *q: f"{sum((b - a) * (d - c) for a, b, c, d in q):.1f} m2".replace(".", ",")
T1 = {
    False: [
        (1.5, 4.0, "R. depan"),
        (0.8, 7.75, "bawah tangga"),
        (1.0, 8.95, "K. mandi 1"),
        (1.75, 11.1, "Dapur"),
        (3.5, 8.9, "R. makan"),
        (4.5, 1.3, "Carport"),
        (1.5, 1.3, "Taman"),
        (4.4, 13.5, "Halaman"),
    ],
    True: [
        (1.5, 2.95, "K. tidur 1"),
        (1.55, 7.2, "Gudang\n(tangga kelak)"),
        (1.0, 8.95, "K. mandi 1"),
        (3.4, 11.1, "R. TV"),
        (4.5, 1.3, "Carport"),
        (1.5, 1.3, "Taman"),
        (4.4, 13.5, "Halaman"),
    ],
}
T2 = {
    False: [
        (2.45, 3.0, "K. tidur 2"),
        (2.45, 11.5, "K. tidur 3"),
        (3.4, 12.0, "K. tidur 4"),
        (4.95, 5.75, "K. mandi 2"),
        (4.6, 7.6, "Selasar"),
        (4.5, 4.3, "Balkon"),
        (3.0, 13.2, "Balkon"),
    ],
    True: [
        (1.55, 7.2, "R. santai\n(tangga kelak)"),
        (2.45, 3.0, "K. tidur 2"),
        (2.45, 11.5, "K. tidur 3"),
        (3.4, 12.0, "K. tidur 4"),
        (4.95, 5.75, "K. mandi 2"),
        (4.6, 7.6, "Selasar"),
        (4.5, 4.3, "Balkon"),
        (3.0, 13.2, "Balkon"),
    ],
}
F2_, RB_, RG_ = F2, C2, 8.57
dsp = lambda z: ("%+.2f" % z).replace(".", ",")


def floor(v, parts, up, after=False, units="AB", light=False, furniture=True, swings=True):
    """One storey cut 1.25 m above its floor, with what stands on it. after=True shows the day after the split."""
    z0 = F2_ if up else 0.20
    zc = z0 + 1.25
    off = ("15", "16", "17") if after else ("18", "19")
    here = [
        p
        for p in parts
        if p["tag"][:2] not in off and any(p["group"].startswith(f"Unit {u}") for u in units) or p["group"].endswith("(today)") and not after and units == "AB"
    ]
    low = []
    for p in here:
        t = p["tag"]
        b = coord.bb(p)
        if p["name"].startswith(("Car ", "Stair", "Canopy post")):
            continue
        if (
            t[:2] in ("30", "31", "32", "34", "35", "36", "37", "38", "40", "41", "42", "20", "10")
            or b[4] > zc
            or b[5] < z0 + 0.03
            or b[4] < z0 - 1.6
            and t[:2] not in ("14", "18")
        ):
            continue
        if (
            t[:2] in ("15", "16", "17", "18", "12", "13", "14", "33")
            and (furniture or t[:2] in ("12", "13", "14", "18"))
            and b[5] < zc
            and not p["name"].endswith("swing")
        ):
            low.append((b[5], p))
    for _, p in sorted(low, key=lambda q: q[0]):
        if "Kitchen cabinets" in p["name"]:
            continue
        o = [q[:2] for q in p["outline"]]
        k = max(range(3), key=lambda i: abs(p["vec"][i]))
        if k != 2:
            o = (
                list(Polygon([(x, y) for q in p["outline"] for x, y in ((q[0], q[1]), (q[0] + p["vec"][0], q[1] + p["vec"][1]))]).convex_hull.exterior.coords)[
                    :-1
                ]
                if len({(round(q[0], 3), round(q[1], 3)) for q in p["outline"]}) > 1
                else []
            )
        if len(o) > 2 and Polygon(o).area > 1e-4:
            v.shape(Polygon(o), w=0.1, c="#aaaaaa" if light else GREY, fill="white")
    house_cut(v, [p for p in here if not p["name"].startswith(("Stair", "Wardrobe"))], 2, zc, (), light, keep=("17", "18", "19"))
    for u in units:  # the stair as a plan shows it: edges of the steps and an arrow up
        if u == "B" and not after:
            continue
        f = (lambda q: (12 - q[0], q[1])) if u == "B" else (lambda q: q)
        c = "#999999" if light else INK
        L = lambda a, b, w=0.13: v.line(f(a), f(b), w=w, c=c)
        fl = [(0.375, 6.30, 2.80, 7.155)] + ([(0.375, 7.255, 2.80, 8.10)] if up else [])
        for a, b, d, e in fl:
            v.shape(Polygon([f(q) for q in ((a, b), (d, b), (d, e), (a, e))]), w=0.13, c=c, fill="white")
        for i in range(7):
            L((1.30 + 0.25 * i, 6.30), (1.30 + 0.25 * i, 7.155))
            up and L((1.30 + 0.25 * i, 7.255), (1.30 + 0.25 * i, 8.10))
        L((1.30, 7.205), (0.375, 6.30))
        up and (L((1.30, 7.205), (0.375, 7.205)), L((1.30, 7.205), (0.375, 8.10)))
        L((1.30, 7.205), (2.80, 7.205), 0.3)
        way = [(2.70, 6.73), (0.85, 6.73)] if not up else [(2.70, 6.73), (0.80, 6.73), (0.80, 7.68), (2.65, 7.68)]
        v.pl([f(q) for q in way], w=0.18, c=c)
        q = way[-1]
        g = -1 if not up else 1
        L(q, (q[0] - 0.14 * g, q[1] + 0.09), 0.18)
        L(q, (q[0] - 0.14 * g, q[1] - 0.09), 0.18)
        if not up:
            v.pl([f(q) for q in ((0.95, 7.20), (1.05, 6.86), (0.82, 6.70), (0.95, 6.30))], w=0.18, c=c)
    if not up and not after and furniture and v.v0 < 0.5:
        for x0 in (4.03, 12 - 4.03 - 1.73) if units == "AB" else (4.03,):
            v.pl(
                [(x0 + 0.12, 0.12), (x0 + 1.61, 0.12), (x0 + 1.73, 0.35), (x0 + 1.73, 4.2), (x0 + 1.55, 4.52), (x0 + 0.18, 4.52), (x0, 4.2), (x0, 0.35)],
                w=0.15,
                c=GREY,
                close=True,
            )
            v.rect(x0 + 0.15, x0 + 1.58, 2.9, 3.6, w=0.12, c=GREY)
    if swings:
        import doors

        for d in doors.DOORS:
            if abs(d["z"] - z0) > 0.1:
                continue
            for u in units:
                if u + ("s" if after else "t") not in d["use"]:
                    continue
                f = (lambda q: (12 - q[0], q[1])) if u == "B" else (lambda q: q)
                c = [f(q) for q in doors.sweep(d).exterior.coords]
                v.pl(c[1:-1], w=0.12, c="#999999" if light else BROWN)
                lf = [f(q) for q in doors.leaf_open(d).exterior.coords[:-1]]
                v.s.poly([v.P(*q) for q in lf], fill="#d9c3a3" if not light else "#e8e8e8", w=0.15, c=BROWN if not light else "#999999")


def names(v, table, size=2.2, units="AB"):
    for u in units:
        for x, y, n in table[u == "B"]:
            v.text(12 - x if u == "B" else x, y, n, size, ha="center", bg=True)


def arch(parts):
    s = Sheet("A-01", "Denah arsitektur lantai 1 dan lantai 2", "1 : 75")
    for ox, up, t, tab in ((38, False, "DENAH LANTAI 1  +0,20", T1), (232, True, f"DENAH LANTAI 2  {dsp(F2_)}", T2)):
        v = View(s, ox, 48, 75)
        v.rect(0, 12, 0, 15, w=0.15, c=GREY, fill="#faf8f3")
        if up:
            for y0, y1, x0, x1 in ((12.5, 13.9, 0.075, 11.925), (3.6, 5, 3, 9)):
                v.rect(x0, x1, y0, y1, w=0.2, fill="#ececec")
        else:
            v.rect(3, 9, 0, 5, w=0.15, c=GREY, fill="#ececec")
        floor(v, parts, up)
        names(v, tab)
        if not up:
            v.text(6, 6.15, "Penerimaan tamu", 2.2, ha="center", bg=True)
            v.text(3.6, 4.35, "PINTU UTAMA", 2.0, ha="center", bg=True)
        v.line((6, 0.15), (6, 15.5), w=0.45, c=RED, st=(0, (9, 3)))
        v.text(6, 15.9, "garis batas", 2.3, ha="center", c=RED)
        v.line((0, 2.5), (12, 2.5), w=0.2, c=BLUE, st="--")
        v.text(12.1, 2.5, "GSB\n2,5 m", 2.2, c=BLUE)
        v.dim([0, 2.5, 5, 6.25, 8.25, 12.5, 15], ox - 9, "v")
        v.dim([0, 15], ox - 16, "v")
        v.dim([0, 0.075, 2.9, 5.925, 6.075, 9.1, 11.925, 12], 42, "u")
        v.dim([0, 12], 35.5, "u")
        s.head(ox, 270, t, "Dipotong 1,25 m di atas lantai. Celah 75 mm di kedua sisi tiap unit. Ukuran pintu dan jendela di A-04.")
    s = Sheet("A-02", "Potongan arsitektur", "1 : 100")
    for oy, x, t in (
        (182, 1.5, "POTONGAN A-A  (x = 1,50 m: R. depan, tangga, K. mandi, dapur)"),
        (58, 4.6, "POTONGAN B-B  (x = 4,60 m: carport, penerimaan tamu, ruang makan)"),
    ):
        v = View(s, 66, oy, 100, u0=-1.5)
        house_cut(
            v,
            [p for p in parts if p["name"] not in ("Road", "Crossing over the drain, 6.1 m", "Verge", "Kerb") and p["tag"][:2] not in ("40", "41", "42")],
            0,
            x,
            keep=("17",),
        )
        for z, n in ((-0.2, "jalan"), (0.2, "lt 1"), (F2_, "lt 2"), (RB_, "ring balok"), (RG_, "bubungan")):
            v.line((-1.4, z), (16, z), w=0.1, c=RED, st=(0, (10, 4)))
            v.text(16.1, z + (0.08 if z == 0.2 else -0.08 if z < 0 else 0), f"{dsp(z)} {n}", 2.3, c=RED)
        v.line((0, -1.2), (0, 8.8), w=0.35, c=RED, st=(0, (9, 3)))
        v.line((15, -1.2), (15, 8.8), w=0.35, c=RED, st=(0, (9, 3)))
        v.line((2.5, -0.8), (2.5, 8.8), w=0.2, c=BLUE, st="--")
        v.dim([0, 2.5, 5, 12.5, 13.9, 15], oy - 14, "u")
        v.dim([-0.2, 0.2, F2_, RB_, RG_], 48, "v")
        s.head(66, oy + 101, t, "Depan (jalan) di kiri, halaman belakang di kanan. Merah: batas kavling. Biru: sempadan 2,5 m.")
        s.text(*v.P(1.25, 7.9), "jalan", 2.3, ha="center", c=GREY)
        s.text(*v.P(14.2, 7.9), "halaman", 2.3, ha="center", c=GREY)
    s.notes(
        318,
        270,
        [
            "Lantai 1 berada 400 mm di atas jalan dan 200 mm di atas carport di depan pintu.",
            "Plafon lantai 1 datar, tinggi bersih 2,64 m; balok, pipa, dan kabel tersembunyi di atasnya. Lubang pemeriksaan di bawah K. mandi 2.",
            "Plafon lantai 2 tinggi bersih 2,77 m, insulasi 75 mm di atasnya.",
            "Tangga 17 anak tangga: 182 x 250 mm, belokan dengan 4 anak tangga putar.",
            "Carport, taman, halaman, dan balkon miring menjauhi rumah (A-03).",
            "Lantai kamar mandi lebih rendah: 50 mm di lt 1, 30 mm di lt 2.",
        ],
        wrap=80,
    )


def framing():
    s = Sheet("S-01", "Denah fondasi dan denah sloof, unit kiri", "1 : 60")
    base = lambda ox: View(s, ox, 47, 60, v0=1.4)
    v = base(42)
    v.line((0, 1.6), (0, 13.7), w=0.4, c=RED, st=(0, (9, 3)))
    v.line((6, 1.6), (6, 13.7), w=0.4, c=RED, st=(0, (9, 3)))
    for q in S("Sloof"):
        v.rect(*q["b"][:4], w=0.12, c=GREY)
    for q in S("Fondasi"):
        v.rect(*q["b"][:4], w=0.4, fill="#eef3f7")
        v.text(q["b"][0] + 0.28, q["b"][2] + 0.17, q["name"].split()[0], 2.5, ha="center", bold=True, bg=True)
    for q in S("Kolom"):
        v.rect(*q["b"][:4], w=0.3, fill="#444444")
    v.grid(XG, YG, (-0.2, 6.35), (1.6, 13.8))
    v.dim([0, XG["A"], XG["B"], XG["C"], 6], 42, "u")
    v.dim([0, 6], 35.5, "u")
    v.dim(list(YG.values()), 31, "v")
    v.dim([1.85, 13.15], 24, "v")
    s.head(42, 283, "DENAH FONDASI", "Dasar fondasi -0,90; tebal 300; di atas lantai kerja 50 mm")
    v = base(212)
    v.line((0, 1.6), (0, 13.7), w=0.4, c=RED, st=(0, (9, 3)))
    v.line((6, 1.6), (6, 13.7), w=0.4, c=RED, st=(0, (9, 3)))
    for q in S("Sloof"):
        v.rect(*q["b"][:4], w=0.35, fill="#e6e6e6")
    for q in S("Kolom"):
        v.rect(*q["b"][:4], w=0.3, fill="#444444")
    for l in "ABC":
        for a, b in ((2.65, 5.15), (5.15, 8.25), (8.25, 12.35)):
            if l == "C" and a < 5:
                continue
            v.text(bars.AXB[l] + (0.32 if l != "C" else -0.32), (a + b) / 2, "S1", 2.4, ha="center", rot=90)
    for r, q in YG.items():
        for a, b in (("A", "B"), ("B", "C")):
            if r == "1" and a == "B":
                continue
            v.text((XG[a] + XG[b]) / 2, q + 0.28, "S1", 2.4, ha="center")
    v.grid(XG, YG, (-0.2, 6.35), (1.6, 13.8))
    v.dim([0, XG["A"], XG["B"], XG["C"], 6], 42, "u")
    v.dim(list(YG.values()), 201, "v")
    s.head(212, 283, "DENAH SLOOF", "Atas sloof +0,05; S1 = 250 x 500; kolom K1 = 300 x 300")
    y = s.table(
        346,
        270,
        [("Tipe", 9), ("B x L x t (mm)", 25), ("Jml", 7), ("Tulangan bawah", 21)],
        [("F1", "1200 x 1600 x 300", 7, "D13-150 dua arah"), ("F2", "1400 x 1400 x 300", 4, "D13-150 dua arah")],
        h=5,
        size=1.95,
    )
    s.notes(
        346,
        y - 8,
        [
            "F1 (as A dan C) bersisi pada garis batas dan tidak keluar kavling. Karena eksentris, sloof arah x wajib menerus dan ikut memikul momennya.",
            "F2 di as B, sentris.",
            "Tepi luar kolom as A dan C berjarak 75 mm dari garis batas.",
            "Fondasi as C unit kiri dan kanan bertemu di garis batas: beri sekat 20 mm, tidak menyatu.",
        ],
        wrap=57,
        size=2.2,
    )
    s = Sheet("S-02", "Denah balok dan kolom lantai 2, denah ring balok atap", "1 : 60")
    for ox, k, t, sub, tag in (
        (42, "Balok lantai", "BALOK LANTAI 2", "Atas beton +3,25; pelat 120 mm; B1 = 250 x 350, BA = 200 x 300", "B1"),
        (226, "Balok atap", "RING BALOK ATAP", "Atas beton +6,07; RB = 250 x 350", "RB"),
    ):
        v = View(s, ox, 47, 60, v0=1.4)
        v.line((0, 1.6), (0, 14.2), w=0.4, c=RED, st=(0, (9, 3)))
        v.line((6, 1.6), (6, 14.2), w=0.4, c=RED, st=(0, (9, 3)))
        if tag == "B1":
            v.shape(bars.SLAB_POLY, fill="#f4f1ea", w=0.3)
            a = bars.VOID
            v.line((a[0], a[2]), (a[1], a[3]), w=0.15)
            v.line((a[0], a[3]), (a[1], a[2]), w=0.15)
            v.text((a[0] + a[1]) / 2, (a[2] + a[3]) / 2, "lubang tangga\n(kanan: dek kayu)", 2.2, ha="center", bg=True)
        for q in S(k):
            v.rect(*q["b"][:4], w=0.3, fill="#d5dde3")
        for q in S("Kolom"):
            v.rect(*q["b"][:4], w=0.3, fill="#444444")
        for l in "ABC":
            for p, q in ((2.65, 5.15), (5.15, 8.25), (8.25, 12.35)):
                if l == "C" and p < 5:
                    continue
                v.text(bars.AXB[l] + (0.3 if l != "C" else -0.3), (p + q) / 2, tag, 2.4, ha="center", rot=90)
            if tag == "B1":
                v.text(bars.AXB[l] + (0.3 if l != "C" else -0.3), 13.2, "BK", 2.4, ha="center", rot=90)
        if tag == "B1":
            v.text(bars.AXB["C"] - 0.3, 4.3, "BK", 2.4, ha="center", rot=90)
            v.text(1.5, fr.YS - 0.26, "BA", 2.4, ha="center")
            v.text(4.4, 13.3, "balkon", 2.3, ha="center", c=GREY)
            v.text(4.3, 4.3, "balkon", 2.3, ha="center", c=GREY)
        for r, q in YG.items():
            for a, b in (("A", "B"), ("B", "C")):
                if r == "1" and a == "B":
                    continue
                v.text((XG[a] + XG[b]) / 2, q + 0.28, tag, 2.4, ha="center")
        v.grid(XG, YG, (-0.2, 6.35), (1.6, 14.3))
        v.dim([0, XG["A"], XG["B"], XG["C"], 6], 42, "u")
        v.dim(list(YG.values()) + ([3.6, 13.9] if tag == "B1" else []), ox - 11, "v")
        s.head(ox, 281, t, sub)
    s = Sheet("S-03", "Penulangan pelat lantai 2, t = 120 mm", "1 : 60")
    for ox, f in ((42, "bawah"), (226, "atas")):
        v = View(s, ox, 47, 60, v0=1.4)
        v.shape(bars.SLAB_POLY, w=0.35)
        for q in S("Balok lantai"):
            v.rect(*q["b"][:4], w=0.1, c=GREY)
        for b in bars.bars:
            if b["kind"] == "Pelat" and b["label"].startswith(f):
                v.pl([p[:2] for p in b["pts"]], w=0.13, c=BLUE if b["label"].endswith("x") else RED)
        for q in S("Kolom"):
            v.rect(*q["b"][:4], w=0.3, fill="#444444")
        v.grid(XG, YG, (-0.2, 6.35), (2.2, 14.3))
        v.text(4.35, 10.2, "D10-200 arah x (biru)\nD10-200 arah y (merah)", 2.6, ha="center", bg=True)
        v.dim([bars.G, bars.VOID[0], bars.VOID[1], 6 - bars.G], 42, "u")
        v.dim([2.5, bars.VOID[2], bars.VOID[3], 13.9], ox - 11, "v")
        s.head(
            ox,
            281,
            f"TULANGAN {f.upper()}",
            "Menerus, termasuk balkon. "
            + ("Selimut 20 mm; arah y paling luar." if f == "bawah" else "Tulangan atas balkon adalah tulangan utama: jaga dengan kursi besi."),
        )
    s.notes(372, 262, ["Lubang pipa jangan memotong balok."], wrap=36, size=2.2)


def frames():
    s = Sheet("S-04", "Portal as B dan portal as 3: tulangan", "1 : 60")

    def elev(ox, oy, line, ax, u0, lims):
        v = View(s, ox, oy, 60, u0=u0, v0=-1.0)
        a, o = ax, 1 - ax
        val = bars.X.get(line) if ax == 1 else fr.YR[int(line)]
        on = lambda q: q["b"][2 * o] - 0.05 < val < q["b"][2 * o + 1] + 0.05
        for q in bars.solids:
            if q["kind"] == "Pelat" or not on(q):
                continue
            crossing = q["kind"] in ("Sloof", "Balok lantai", "Balok atap") and (q["b"][2 * a + 1] - q["b"][2 * a]) < 0.35
            v.rect(q["b"][2 * a], q["b"][2 * a + 1], q["b"][4], q["b"][5], w=0.22, fill="#cfcfcf" if crossing else "#f3f3f3")
        for b in bars.bars:
            nm = b["member"]
            mine = nm.endswith(f"as {line}") or (nm.startswith("K1") and line in nm.split()[1])
            if not mine or b["label"] == "kait silang":
                continue
            v.pl([(p[a], p[2]) for p in b["pts"]], w=0.09 if b["closed"] else 0.2, c=GREEN if b["closed"] else RED if nm.startswith("K1") else BLUE)
        for z, t in ((-0.9, "-0,90"), (0.05, "+0,05"), (3.25, "+3,25"), (6.07, "+6,07")):
            v.line((lims[0], z), (lims[1], z), w=0.1, c=RED, st=(0, (10, 4)))
            v.text(lims[1] + 0.05, z, t, 2.3, c=RED)
        return v

    v = elev(28, 125, "B", 1, 1.6, (1.7, 14.1))
    for k, y in YG.items():
        x, yy = v.P(y, 6.25)
        s.circ(x, yy + 4, 3.2, "white")
        s.text(x, yy + 4, k, 3, ha="center", bold=True)
    v.dim(list(YG.values()) + [13.9], 118, "u")
    s.head(28, 281, "PORTAL AS B (memanjang)", "Merah: tulangan kolom. Biru: tulangan balok. Hijau: sengkang.")
    v = elev(278, 125, "3", 0, 0, (-0.1, 6.05))
    for k, x0 in XG.items():
        x, yy = v.P(x0, 6.25)
        s.circ(x, yy + 4, 3.2, "white")
        s.text(x, yy + 4, k, 3, ha="center", bold=True)
    v.dim([0, *XG.values(), 6], 118, "u")
    s.head(278, 281, "PORTAL AS 3 (melintang)")
    F = rc.FAM
    f = lambda k, q: f"{F[k][q][0]}D{F[k][q][1]}"
    y = s.table(
        28,
        106,
        [("Balok", 40), ("b x h (mm)", 24), ("Atas", 16), ("Bawah", 16), ("Sengkang tepi (2h dari muka kolom)", 60), ("Sengkang tengah", 34)],
        [
            (
                F[k]["name"],
                f"{F[k]['b']} x {F[k]['h']}",
                f(k, "top"),
                f(k, "bot"),
                f"2 kaki D10-{F[k]['s1']} sepanjang {2 * F[k]['h']}" if k != "K" else "2 kaki D10-70 sepanjang kantilever",
                f"2 kaki D10-{F[k]['s2']}",
            )
            for k in "BKRAS"
        ],
        h=5.6,
        size=2.5,
    )
    K = rc.KOL
    s.table(
        28,
        y - 6,
        [("Kolom", 40), ("b x h (mm)", 24), ("Tulangan", 32), ("Sengkang + kait silang dua arah", 128)],
        [
            (
                "K1, semua kolom",
                "300 x 300",
                f"{K['n']}D{K['d']}",
                f"D10-{K['s1']} seluruh tinggi lt 1 dan joint; lt 2: D10-{K['s1']} pada {K['lo']} dari ujung, D10-{K['s2']} di tengah",
            )
        ],
        h=5.6,
        size=2.5,
    )
    s.notes(
        262,
        105,
        [
            "Semua tulangan atas dan bawah balok menerus dari ujung ke ujung, dengan kait 90 derajat ke dalam inti kolom terjauh.",
            "Sengkang pertama 50 mm dari muka kolom.",
            "Kolom: stek dari fondasi naik sampai +1,85; tulangan lantai 2 mulai +1,00. Panjang lewatan 850 mm.",
            "Sengkang rapat dipasang juga di sepanjang sambungan lewatan.",
            "Balok B1 as A dan as B, antara as 2 dan 3: tambah 2D10 tulangan pinggang, karena balok ini terpuntir oleh tangga.",
        ],
        wrap=142,
        size=2.6,
    )


def section(s, ox, oy, scale, member, ax, at, box, title, lines):
    """True section through the modelled bars of a member at coordinate `at` on axis `ax`."""
    a = [i for i in range(3) if i != ax]
    v = View(s, ox, oy, scale, u0=box[0], v0=box[2])
    v.rect(*box, w=0.45, fill="#f3f3f3")
    hoops = [b for b in bars.bars if b["member"] == member and "engkang" in b["kind"]]
    near = min(hoops, key=lambda b: abs(b["pts"][0][ax] - at) + (9 if not b["closed"] else 0))
    zc = near["pts"][0][ax]
    for b in hoops:
        if abs(b["pts"][0][ax] - zc) > 0.025:
            continue
        v.pl([(p[a[0]], p[a[1]]) for p in b["pts"]], w=0.01 * v.k, c=GREEN, close=b["closed"])
    for b in bars.bars:
        if b["member"] != member or "engkang" in b["kind"]:
            continue
        for p, q in zip(b["pts"], b["pts"][1:]):
            if min(p[ax], q[ax]) < at < max(p[ax], q[ax]) and abs(p[ax] - q[ax]) > 0.3:
                x, y = v.P(p[a[0]], p[a[1]])
                s.circ(x, y, b["d"] / 2e3 * v.k, "black", w=0.01)
    s.text(ox, oy + (box[3] - box[2]) * v.k + 11, title, 3, bold=True)
    v.dim([box[0], box[1]], oy + (box[3] - box[2]) * v.k + 3, "u")
    v.dim([box[2], box[3]], ox - 4, "v")
    for i, t in enumerate(lines):
        s.text(ox, oy - 4.5 - 4 * i, t, 2.4)
    return v


def det():
    s = Sheet("S-05", "Detail penampang kolom dan balok", "1 : 10")
    F = rc.FAM
    xb, z = bars.AXB["B"], bars.SLAB_TOP
    f = lambda k: [f"Atas {F[k]['top'][0]}D{F[k]['top'][1]}", f"Bawah {F[k]['bot'][0]}D{F[k]['bot'][1]}", f"Skg D10-{F[k]['s1']} / {F[k]['s2']}"]
    section(
        s,
        30,
        200,
        10,
        "K1 B3",
        2,
        2.4,
        (bars.X["B"] - 0.15, bars.X["B"] + 0.15, 8.1, 8.4),
        "K1  300 x 300",
        ["8D16", "Sengkang D10-60 + 1 kait silang tiap arah", "(3 kaki efektif tiap arah)"],
    )
    section(
        s,
        105,
        200,
        10,
        "K1 B3",
        2,
        1.4,
        (bars.X["B"] - 0.15, bars.X["B"] + 0.15, 8.1, 8.4),
        "K1 di daerah lewatan",
        ["8D16 + 8D16, lewatan 850 mm", "elevasi +1,00 sampai +1,85", "Sengkang D10-60"],
    )
    section(s, 180, 195, 10, "B1 as B", 1, 10.3, (xb - 0.125, xb + 0.125, z - 0.35, z), "B1  250 x 350", f("B"))
    section(
        s, 245, 195, 10, "B1 as B", 1, 13.2, (xb - 0.125, xb + 0.125, z - 0.35, z), "BK  kantilever", ["Atas 4D13 (utama)", "Bawah 2D13", "Skg D10-70 penuh"]
    )
    section(
        s,
        310,
        200,
        10,
        "RB as B",
        1,
        10.3,
        (xb - 0.125, xb + 0.125, bars.ROOF_TOP - 0.35, bars.ROOF_TOP),
        "RB  250 x 350",
        f("R") + ["Selimut atas dan bawah 48 mm"],
    )
    section(s, 30, 105, 10, "S1 as B", 1, 10.3, (xb - 0.125, xb + 0.125, bars.SLOOF_TOP - 0.5, bars.SLOOF_TOP), "S1  sloof 250 x 500", f("S"))
    section(
        s,
        148,
        115,
        10,
        "B1 as B",
        1,
        7.2,
        (xb - 0.125, xb + 0.125, z - 0.35, z),
        "B1, as 2-3",
        ["B1 + 2D10 pinggang", "as A dan B, terpuntir"],
    )
    section(s, 105, 115, 10, "BA", 0, 1.5, (fr.YS - 0.1, fr.YS + 0.1, z - 0.3, z), "BA  200 x 300", f("A"))
    v = View(s, 180, 130, 10)
    v.rect(0, 1.0, 0, 0.12, w=0.45, fill="#f3f3f3")
    for zz, st in ((0.025, 0), (0.095, 0)):
        v.line((0, zz), (1, zz), w=1.0, c=RED)
        for i in range(5):
            x, y = v.P(0.1 + 0.2 * i, zz + (0.01 if zz < 0.05 else -0.01))
            s.circ(x, y, 0.5, "black", w=0.01)
    v.dim([0.1, 0.3, 0.5, 0.7, 0.9], 146, "u")
    v.dim([0, 0.12], 176, "v")
    s.text(180, 154, "PELAT  t = 120", 3, bold=True)
    for i, t in enumerate(["D10-200 dua arah, atas dan bawah", "Selimut 20 mm", "Tulangan atas menerus ke balkon"]):
        s.text(180, 125 - 4 * i, t, 2.4)
    # 135 degree hook
    s.text(310, 160, "KAIT GEMPA 135 DERAJAT", 3, bold=True)
    s.pl([(318, 122), (346, 122), (346, 150), (318, 150), (318, 122)], w=1, c=GREEN)
    s.pl([(318, 128), (318, 122.5), (324.5, 129.5)], w=1, c=GREEN)
    s.pl([(323, 122), (318, 122), (325.5, 128)], w=1, c=GREEN)
    s.circ(320, 124, 1.3, "black")
    s.text(352, 138, "ekor 6d,\nminimal 75 mm,\nmasuk ke inti", 2.4)
    s.line(351, 136, 326, 129, w=0.15)
    s.text(310, 114, "Kait 90 derajat pada sengkang tertutup tidak diterima.", 2.3, c=RED)
    s.text(310, 109, "Kait silang: 135 di satu ujung, 90 di ujung lain, selang-seling.", 2.2)
    s.notes(
        30,
        62,
        [
            "Potongan ini diambil langsung dari model tulangan 3D yang sama dengan daftar potong (S-10).",
            "Balok arah x: lapis atas dan bawah masuk 13 mm ke dalam supaya tidak bertabrakan dengan balok arah y di joint.",
            "Jarak bersih minimum antar tulangan 25 mm. Balok 4D13 atas: jarak bersih 33 mm.",
            "Agregat maksimum 20 mm. Joint harus digetar dengan baik karena tulangannya rapat.",
        ],
        wrap=370,
        size=2.7,
    )
    s = Sheet("S-06", "Detail kolom, joint, dan fondasi", "1 : 20")
    y3 = fr.YR[3]
    v = View(s, 60, 45, 20, u0=y3 - 0.8, v0=-1.0)
    for q in bars.solids:
        if q["name"] in ("K1 B3", "F2 B3"):
            v.rect(*q["b"][2:5], min(q["b"][5], 3.5), w=0.4, fill="#f3f3f3")
    for t, nm in (("S1", "S1 as B"), ("B1", "B1 as B")):
        q = next(q for q in bars.solids if q["name"] == nm)
        v.rect(y3 - 0.75, y3 + 0.75, q["b"][4], q["b"][5], w=0.35, fill="#e4e4e4")
        v.text(y3 + 0.5, (q["b"][4] + q["b"][5]) / 2, t, 2.6, ha="center", bold=True)
    for b in bars.bars:
        if b["member"] == "K1 B3" and b["label"] != "kait silang":
            v.pl([(p[1], min(p[2], 3.45)) for p in b["pts"]], w=0.18 if b["closed"] else 0.45, c=GREEN if b["closed"] else RED)
        if b["member"] == "F2 B3":
            v.pl([(p[1], p[2]) for p in b["pts"]], w=0.4, c=BLUE)
    v.dim([-0.9, -0.6, -0.45, 0.05, 1.0, 1.85, 2.90, 3.25], 52, "v")
    s.head(150, 281, "KOLOM K1 as B3, LANTAI 1", "Merah: 8D16. Hijau: sengkang. Biru: tulangan fondasi.")
    for z, t in (
        (-0.75, "Fondasi F2, D13-150 dua arah"),
        (-0.2, "Sengkang kolom menerus melewati sloof"),
        (1.42, "Lewatan 850 mm, hanya di tengah tinggi"),
        (2.4, "Sengkang D10-60"),
        (2.98, "Joint: sengkang D10-60 WAJIB ada di sini"),
    ):
        x, y = v.P(y3 + (0.75 if z in (-0.75, -0.2, 2.98) else 0.15), z)
        s.line(x, y, 148, y, w=0.15)
        s.text(149, y, t, 2.5, c=RED if "WAJIB" in t else INK, bold="WAJIB" in t)

    def foot(ox, oy, nm, t):
        q = next(q for q in bars.solids if q["name"] == nm)
        x0, x1, y0, y1 = q["b"][:4]
        k = next(p for p in bars.solids if p["name"] == "K1 " + nm.split()[1])["b"]
        v = View(s, ox, oy, 20, u0=x0, v0=y0)
        v.rect(x0, x1, y0, y1, w=0.45, fill="#f3f3f3")
        for b in bars.bars:
            if b["member"] == nm:
                v.pl([p[:2] for p in b["pts"]], w=0.22, c=BLUE)
        v.s.ax.add_patch(MP([v.P(k[0], k[2]), v.P(k[1], k[2]), v.P(k[1], k[3]), v.P(k[0], k[3])], closed=True, fc="#555555", ec=INK, lw=1, zorder=9))
        v.dim(sorted({x0, k[0], k[1], x1}), oy - 6, "u")
        v.dim([y0, k[2], k[3], y1], ox - 6, "v")
        if nm.startswith("F1"):
            v.line((0, y0 - 0.15), (0, y1 + 0.15), w=0.5, c=RED, st=(0, (9, 3)))
            v.text(-0.03, y0 - 0.42, "garis batas", 2.3, c=RED)
        s.text(ox, oy + (y1 - y0) * v.k + 9, t, 3, bold=True)

    foot(262, 175, "F1 A3", "F1  1200 x 1600 x 300 (as A; as C cermin)")
    foot(262, 62, "F2 B3", "F2  1400 x 1400 x 300 (as B)")
    s.notes(
        345,
        262,
        [
            "Tulangan fondasi D13-150 dua arah, di bawah, selimut 75 mm, ujung ditekuk 100 mm.",
            "Lantai kerja 50 mm.",
            "Kaki stek kolom F1 menghadap ke dalam kavling.",
            "Dua sengkang kolom di dalam fondasi.",
            "Dasar galian diperiksa insinyur sebelum lantai kerja.",
        ],
        wrap=62,
        size=2.4,
    )


def split():
    s = Sheet("S-07", "Dilatasi, tahap pemisahan, dan koordinasi", "1 : 10")
    d = M.drift()["x"]["d3"] * 1000
    s.head(20, 281, "DILATASI DI GARIS BATAS", "Denah pada kolom as C kedua unit")
    v = View(s, 30, 215, 10, u0=5.6)
    for a, b, m in ((5.625, 5.925, "C3"), (6.075, 6.375, None)):
        v.rect(a, b, 0, 0.3, w=0.45, fill="#f3f3f3")
        v.rect(a + 0.045, b - 0.045, 0.045, 0.255, w=1, c=GREEN)
        for i in (0, 1, 2):
            for j in (0, 1, 2):
                if (i, j) != (1, 1):
                    x, y = v.P(a + 0.058 + 0.092 * i, 0.058 + 0.092 * j)
                    s.circ(x, y, 0.8, "black", w=0.01)
    v.rect(5.925, 6.075, 0, 0.3, w=0.1, fill="#fff3c4")
    v.line((6, -0.1), (6, 0.42), w=0.5, c=RED, st=(0, (9, 3)))
    v.text(6, 0.46, "garis batas", 2.4, ha="center", c=RED)
    v.dim([5.625, 5.925, 6.0, 6.075, 6.375], 207, "u")
    s.notes(
        20,
        198,
        [
            f"Simpangan atap rencana satu unit di arah x: {d:.0f} mm. SNI 1726 pasal 7.12.3 meminta jarak paling tidak sebesar itu ke garis batas; dipakai {fr.P['GAP'] * 1000:.0f} mm.",
            f"Antar unit perlu {d * 2**0.5:.0f} mm; tersedia 150 mm.",
            "Celah tetap kosong. Tutup dengan pelat penutup yang dijepit di satu sisi saja, di lantai, dinding, dan atap; beri flashing.",
            "Hal yang sama berlaku pada garis batas dengan tetangga di as A.",
            "Lebar bersih ruang sudah memperhitungkan celah ini.",
        ],
        wrap=165,
        size=2.5,
    )
    s.head(20, 150, "TAHAP PEMISAHAN (hasil yang harus tercapai)")
    s.table(
        20,
        143,
        [("Bagian", 40), ("Sekarang", 58), ("Setelah dipisah", 62)],
        [
            ("Struktur", "Dua rangka terpisah, tidak ada yang melintas", "Tidak berubah"),
            ("Lubang tangga kanan", "Tertutup dek kayu di antara balok", "Dek dilepas, tangga dipasang"),
            ("Pintu selasar lt 2", "Terbuka 0,9 m, pelat penutup celah", "Ditutup dinding di tiap sisi"),
            ("Ruang keluarga lt 1", "Terbuka di antara kolom", "Dinding di tiap sisi celah"),
            ("Listrik, air, limbah", "Jalur dan meter terpisah sejak awal", "Tidak berubah"),
            ("Dapur kanan", "Titik air dan limbah sudah tersedia", "Kompor dan bak cuci dipasang"),
        ],
        h=6,
        size=2.4,
    )
    s.head(
        200,
        281,
        "BENTURAN RANGKA DAN RUMAH: SUDAH DISELESAIKAN DI REV C",
        "Temuan Rev A dan penyelesaiannya. Diuji pada berkas SketchUp: tidak ada dua benda yang menempati ruang sama.",
    )
    y = s.table(
        200,
        271,
        [("Temuan", 72), ("Penyelesaian di Rev C", 132)],
        [
            ("Pintu kamar tidur menabrak kolom B2, B3", "Lubang 900 mm di sisi kolom; balok anak BA di y = 6,225"),
            ("Pipa ven dan pipa kotor menabrak kolom", "Dipindah ke lubang pelat di sudut K. mandi, ditutup rapat ke sudut"),
            ("Tangga menabrak balok as B", "Belokan 4 anak tangga putar; tinggi bebas diuji di tiap anak tangga; tidak ada anak tangga di ruang tamu"),
            ("Rumah tanpa celah gempa", "Semua dinding, atap, dan rangka 75 mm dari garis batas; panel penutup dijepit di satu sisi"),
            ("Tulangan saling menabrak (7.436 titik)", "Kait, sengkang, dan jarak diatur ulang; 0 titik"),
            ("Kolom di joint atap kurang kuat (1,17 < 1,20)", "Selimut RB menjadi 48 mm; semua joint >= 1,20"),
            ("Kolom terlihat di tengah ruang", "Berada di ujung dinding batas, ditutup panel"),
        ],
        h=6.4,
        size=2.4,
    )
    s.head(200, y - 10, "HAL LAIN YANG PERLU DIPERHATIKAN")
    s.notes(
        200,
        y - 19,
        [
            f"Lubang pelat lantai 2: {len(bars.HOLES)} titik per unit, semua sudah di gambar S-02 dan S-03. Lubang baru harus dihitung ulang.",
            "Sleeve di sloof: 17 titik per unit (A-03, M-01).",
            "Rangka kedua unit sama; unit kanan adalah cermin.",
            "Bukaan depan di lantai 1 membuat dinding pengisi tidak seragam. Pengaruhnya pada puntir gempa belum dihitung dan perlu diperiksa insinyur.",
        ],
        wrap=205,
        size=2.5,
    )


def analysis():
    s = Sheet("S-08", "Hasil analisis struktur", "-")
    s.head(16, 281, "MODEL 3D DAN RASIO KOLOM", f"{M.n} titik, {len(M.el)} elemen. Rasio = kebutuhan / kekuatan. Diperiksa silang dengan OpenSees.")
    iso = lambda p: (100 + (p[0] - p[1]) * 5.6, 184 + (p[0] + p[1]) * 2.4 + p[2] * 6.2)
    dc = {(c["line"], c["seg"]): c["dcr"] for c in D["cols"]}
    bd = {b["line"]: max(b["dcr_top"], b["dcr_bot"], b["dcr_V"]) for b in D["beams"]}
    cm = plt.get_cmap("turbo")
    for n, ids in M.lines.items():
        a, b = M.nodes[M.el[ids[0]][0]], M.nodes[M.el[ids[-1]][1]]
        r = dc.get((n[2:4], int(n[-1])), None) if n.startswith("K-") else bd.get(n)
        s.line(*iso(a), *iso(b), w=0.9 if n.startswith("K-") else 0.6, c=cm(0.08 + 0.84 * min(r, 1)) if r is not None else GREY)
    for i in range(50):
        s.rect(20 + i, 176, 1, 3, fill=cm(0.08 + 0.84 * i / 49), w=0, c=cm(0.08 + 0.84 * i / 49))
    s.text(20, 173, "0", 2.2)
    s.text(70, 173, "1,0", 2.2, ha="center")

    def diag(ox, oy, lines, t, k):
        s.text(ox, oy + 27, t, 2.8, bold=True)
        x = ox
        for n in lines:
            b = next(q for q in D["beams"] if q["line"] == n)
            L = b["L"] * 12
            e = b["env"]
            X = [x + q[0] * 12 for q in e]
            s.line(x, oy, x + L, oy, w=0.4)
            s.poly([(X[0], oy)] + [(p, oy - q[1] * k) for p, q in zip(X, e)] + [(X[-1], oy)], fill="#cfe0f2", w=0.2, c=BLUE)
            s.poly([(X[0], oy)] + [(p, oy - q[2] * k) for p, q in zip(X, e)] + [(X[-1], oy)], fill="#f6d3cf", w=0.2, c=RED)
            for q in (e[0], e[-1]):
                s.text(x + q[0] * 12, oy - q[2] * k + 2, f"{-q[2]:.0f}", 2, ha="center", c=RED) if q[2] < -1 else None
            m = max(e, key=lambda q: q[1])
            s.text(x + m[0] * 12, oy - m[1] * k - 2.2, f"{m[1]:.0f}", 2, ha="center", c=BLUE) if m[1] > 1 else None
            s.line(x, oy - 3, x, oy + 3, w=0.5)
            x += L
        s.line(x, oy - 3, x, oy + 3, w=0.5)

    diag(185, 248, ["B-B12", "B-B23", "B-B34", "KB-B"], "Selubung momen balok lantai as B (kNm)", 0.42)
    diag(185, 202, ["R-B12", "R-B23", "R-B34"], "Selubung momen ring balok as B (kNm)", 0.42)
    diag(338, 248, ["B-3AB", "B-3BC"], "Balok lantai as 3", 0.42)
    diag(338, 202, ["R-3AB", "R-3BC"], "Ring balok as 3", 0.42)
    s.text(185, 182, "Merah: tarik atas. Biru: tarik bawah. Sudah selubung semua kombinasi, di antara muka kolom.", 2.2, c=GREY)
    red = lambda t, v: RED if t == "Rasio" and float(str(v).replace(",", ".")) > 1 else INK
    n2 = lambda v: f"{v:.2f}".replace(".", ",")
    rows = []
    for k in "BKRAS":
        g = [b for b in D["beams"] if b["fam"] == k]
        for q, t, dm, cp in (("dcr_top", "lentur atas", "Mneg", "cap_top"), ("dcr_bot", "lentur bawah", "Mpos", "cap_bot"), ("dcr_V", "geser", "Ve", "cap_V")):
            b = max(g, key=lambda r: r[q])
            if b[q] > 0.01:
                rows.append((rc.FAM[k]["name"], t, b["line"], f"{b[dm]:.0f}", f"{b[dm] / b[q]:.0f}", n2(b[q])))
        b = max(g, key=lambda r: r["dcr_pull"] if r["pull"] > 1 else 0)
        if b["pull"] > 1:
            rows.append((rc.FAM[k]["name"], "tarik+lentur", b["line"], f"{b['pull']:.0f}", f"{b['cap_pull']:.0f}", n2(b["dcr_pull"])))
        for b in g:
            if "dcr_T" in b:
                rows.append((rc.FAM[k]["name"], "puntir", b["line"], n2(b["T_design"]), n2(b["T_design"] / b["dcr_T"]), n2(b["dcr_T"])))
    s.head(16, 164, "BALOK: KASUS TERBERAT")
    s.table(16, 157, [("Balok", 38), ("Periksa", 22), ("Lokasi", 16), ("Perlu", 13), ("Kuat", 13), ("Rasio", 13)], rows, h=4.6, colour=red)
    c = max(D["cols"], key=lambda r: r["dcr"])
    cv = max(D["cols"], key=lambda r: r["dcr_V"])
    j = min(D["joints"], key=lambda r: r["ratio"])
    jv = max(D["joints"], key=lambda r: r["dcr_j"])
    sl = D["slab"]
    s.head(142, 164, "KOLOM, JOINT, PELAT")
    s.table(
        142,
        157,
        [("Periksa", 58), ("Lokasi", 16), ("Perlu", 18), ("Kuat", 18), ("Rasio", 13)],
        [
            ("Kolom: P (kN) / M (kNm) dua arah", c["line"], f"{c['P']:.0f} / {math.hypot(c['Mx'], c['My']):.0f}", "permukaan", n2(c["dcr"])),
            ("Kolom: geser kapasitas", cv["line"], f"{cv['Ve']:.0f}", f"{cv['Ve'] / cv['dcr_V']:.0f}", n2(cv["dcr_V"])),
            ("Kolom kuat balok lemah (1,2 Mnb / Mnc)", j["joint"], f"{1.2 * j['SMb']:.0f}", f"{j['SMc']:.0f}", n2(1.2 / j["ratio"])),
            ("Geser joint", jv["joint"], f"{jv['Vj']:.0f}", f"{jv['capj']:.0f}", n2(jv["dcr_j"])),
            ("Pelat: lentur per m", "bentang 2,85", n2(sl["Mu"]), n2(sl["cap"]), n2(sl["dcr"])),
            ("Pelat: geser per m", "", f"{sl['Vu']:.0f}", f"{sl['capV']:.0f}", n2(sl["Vu"] / sl["capV"])),
        ],
        h=4.6,
        colour=red,
    )
    dr = M.drift()
    T = M.period()
    s.head(142, 114, "GEMPA")
    s.table(
        142,
        107,
        [("Besaran", 58), ("Arah x", 30), ("Arah y", 35)],
        [
            ("Simpangan antar tingkat terbesar / batas", *[n2(max(dr[a]["s1"], dr[a]["s2"]) / (0.02 / fr.RHO)) for a in "xy"]),
            ("Perpindahan atap rencana (mm)", *[f"{dr[a]['d3'] * 1000:.0f}" for a in "xy"]),
            ("Periode model (dt)", *[n2(T[a]) for a in "xy"]),
            ("Periode pendekatan SNI (dt)", n2(M.T), n2(M.T)),
            ("Rasio torsi maks/rata-rata", *[n2(M.tors[a][0]) for a in "xy"]),
        ],
        h=4.6,
    )
    s.head(276, 164, "FONDASI", "Tekanan kerja (kPa); saat gempa boleh 1,33 x")
    s.table(
        276,
        154,
        [("Tipe", 13), ("Tetap", 15), ("Gempa", 15), ("Min", 13), ("Tanah", 14), ("Lentur", 14), ("Geser", 14), ("Pons", 14)],
        [
            (f["foot"], f"{f['qG']:.0f}", f"{f['qE']:.0f}", f"{f['qmin']:.0f}", n2(max(f["dcr_G"], f["dcr_E"])), n2(f["dcr_M"]), n2(f["dcr_V"]), n2(f["dcr_P"]))
            for f in D["foot"]
        ],
        h=4.6,
    )
    s.notes(
        142,
        74,
        [
            "Kekakuan retak: balok 0,35 Ig, kolom 0,70 Ig. Lantai dan atap diafragma kaku. Tanah berupa pegas 120 x daya dukung izin.",
            "32 kombinasi gempa: 100% + 30% dua arah, torsi tak terduga 5% dengan pembesaran, gempa vertikal 0,2 SDS D, redundansi 1,3.",
            "Geser balok, kolom, dan joint dihitung dari kuat lentur tulangan terpasang (1,25 fy), bukan hanya dari hasil analisis.",
            "Sloof ditarik dan dilentur sekaligus: kedua rasio dijumlahkan. Balok di samping tangga dirancang untuk momen puntir retak, 22.7.3.2.",
            "Belum dihitung: dinding pengisi, angin, lendutan jangka panjang, tahap pelaksanaan, tumbukan dengan tetangga, gaya dalam bidang pelat, penurunan tanah.",
        ],
        wrap=128,
        size=2.2,
    )


def checks():
    s = Sheet("S-09", "Pemeriksaan pasal dan kepekaan asumsi", "-")
    R = rc.details(M)
    s.head(16, 281, "PEMERIKSAAN DETAIL SRPMK", "SNI 2847:2019 kecuali disebut lain. Setiap pasal sudah dicocokkan dengan naskah. Pasal lain tidak dibaca.")

    def col(t, v):
        return GREEN if v == "ya" else RED if v == "TIDAK" else INK

    s.table(
        16,
        271,
        [("Pasal", 26), ("Yang diperiksa", 82), ("Dipakai", 28), ("Batas", 30), ("OK", 12)],
        [(a, b, str(c).replace(".", ","), d.replace(".", ","), "ya" if ok else "TIDAK") for a, b, c, d, ok in R],
        h=4.8,
        size=2.2,
        colour=col,
    )
    s.head(206, 281, "JIKA ASUMSI BERUBAH", "Angka = kebutuhan / batas. Di atas 1,00 (merah) desain ini tidak cukup.")
    W = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assumptions.json")))
    n2 = lambda v: f"{v:.2f}".replace(".", ",")

    def c2(t, v):
        try:
            return RED if t in ("Simpangan", "Balok", "Kolom", "Joint", "Fondasi", "Celah") and float(v.replace(",", ".")) > 1.0 else INK
        except ValueError:
            return INK

    y = s.table(
        206,
        271,
        [("SDS", 14), ("Tanah kPa", 20), ("V (kN)", 18), ("Simpangan", 22), ("Celah", 18), ("Balok", 18), ("Kolom", 18), ("Joint", 18), ("Fondasi", 20)],
        [
            (
                n2(r["SDS"]),
                f"{r['QA']:.0f}",
                f"{r['V']:.0f}",
                n2(r["drift"]),
                n2(r["gap"] / (fr.P["GAP"] * 1000)),
                n2(r["balok"]),
                n2(r["kolom"]),
                n2(r["joint"]),
                n2(r["fondasi"]),
            )
            for r in W
        ],
        h=5.6,
        size=2.4,
        colour=c2,
    )
    s.text(206, y - 5, "Empat baris terakhir: SDS 0,80 dengan daya dukung tanah berbeda. Celah = simpangan atap / 75 mm.", 2.2, c=GREY)
    s.head(206, y - 16, "KEPUTUSAN PALING BERPENGARUH")
    s.notes(
        206,
        y - 25,
        [
            "Data tanah dan SDS lokasi. Keduanya menentukan apakah ukuran fondasi dan kolom di gambar ini boleh dipakai.",
            "Dilatasi 75 mm. Tanpa celah, kedua unit bisa saling membentur saat gempa.",
            "Kolom 300 x 300. Ini batas terkecil SRPMK; kolom praktis 150 x 300 yang umum pada rumah tinggal tidak memenuhi syarat ini di daerah gempa tinggi.",
            "Sengkang rapat. Berat sengkang D10 lebih dari sepertiga berat besi; menguranginya di lapangan menghilangkan daktilitas yang diandalkan perhitungan (R = 8).",
        ],
        wrap=198,
        size=2.7,
    )


def lists():
    sched = bars.schedule(bars.bars)
    s = Sheet("S-10", "Daftar potong tulangan (BBS), 1 unit", "-")
    s.head(
        16,
        281,
        "DAFTAR POTONG TULANGAN, UNIT KIRI",
        "Panjang potong = garis sumbu + kait; potongan tekukan belum dikurangi. Unit kanan: jumlah sama, bentuk cermin. Bentuk tidak berskala.",
    )
    tot = {}
    for r in sched:
        tot[r["d"]] = tot.get(r["d"], 0) + r["n"] * r["cut"] * bars.kgm(r["d"])
    n = math.ceil(len(sched) / 2)
    h = min(5.6, 196 / (n + 1))
    c2 = lambda v, k=2: f"{v:.{k}f}".replace(".", ",")
    for c, part in enumerate((sched[:n], sched[n:])):
        x0 = 16 + 197 * c
        use = lambda r: f"{r['kind']} {r['label']}".replace("Balok lantai", "Blk lt").replace("Balok atap", "Blk atap").replace("sengkang", "skg")[:27]
        seg = lambda r: (lambda t: t if len(t) < 38 else t[:36] + "..")("-".join(f"{v * 1000:.0f}" for v in r["seg"]))
        s.table(
            x0,
            270,
            [("Kode", 12), ("Pemakaian", 40), ("D", 7), ("Sisi-sisi (mm)", 60), ("Bentuk", 24), ("Jml", 11), ("Potong m", 16), ("kg", 14)],
            [(r["mark"], use(r), r["d"], seg(r), "", r["n"], c2(r["cut"]), f"{r['n'] * r['cut'] * bars.kgm(r['d']):.0f}") for r in part],
            h=h,
            size=1.95,
        )
        for i, r in enumerate(part):
            x, y, k = x0 + 119, 270 - h * (i + 2) + h / 2, len(r["seg"])
            a = h * 0.3
            if r["closed"]:
                s.rect(x + 8, y - a, 6, 2 * a, w=0.3, c=GREEN)
            elif k == 1:
                s.line(x + 3, y, x + 20, y, w=0.35)
            elif k == 2:
                s.pl([(x + 3, y + a), (x + 3, y - a), (x + 20, y - a)], w=0.35)
            elif k == 3:
                s.pl([(x + 3, y + a), (x + 3, y - a), (x + 20, y - a), (x + 20, y + a)], w=0.35)
            else:
                s.pl([(x + 3, y - a), (x + 8, y - a), (x + 10, y), (x + 19, y), (x + 19, y + a), (x + 16, y + a)], w=0.35)
    s.table(
        16,
        66,
        [("D", 14), ("kg", 20), ("batang 12 m", 26), ("terpakai", 22)],
        [
            (f"D{d}", f"{k:,.0f}".replace(",", "."), bars.stock(sched, d), f"{k / (bars.stock(sched, d) * 12 * bars.kgm(d)):.0%}")
            for d, k in sorted(tot.items(), reverse=True)
        ]
        + [("Total", f"{sum(tot.values()):,.0f}".replace(",", "."), "", "")],
        h=5.6,
        size=2.3,
    )
    s.notes(
        120,
        62,
        [
            "Tidak ada dua batang yang menempati ruang yang sama dan selimut beton terpenuhi di semua batang: diuji pada tiap batang (bar_clash.py, bars.py).",
            "Kait sengkang 135 derajat. Diameter bengkokan minimal 4d (sengkang) dan 6d (tulangan utama).",
            "Potong satu contoh tiap kode dan cocokkan di rakitan sebelum memotong semua.",
        ],
        wrap=280,
        size=2.4,
    )
    q, ex, lean = bom.structure(sched)
    ar, op = bom.architecture(coord.house())
    V = sum(v["vol"] for v in q.values())
    Fm = sum(v["form"] for v in q.values())
    n1 = lambda v: f"{v:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".")
    s = Sheet("S-11", "Rekap material (BOM): struktur dan arsitektur", "-")
    s.head(16, 281, "STRUKTUR", "Sumber sama dengan berkas Excel daftar material")
    rows = (
        [("Beton fc' 25 MPa", "m3", V, 0.05), ("Lantai kerja 50 mm", "m3", lean, 0.10)]
        + [(f"Besi D{d} BjTS 420B, terpasang", "kg", k, 0) for d, k in sorted(tot.items(), reverse=True)]
        + [(f"Besi D{d}, beli batang 12 m", "btg", bars.stock(sched, d), 0) for d in (16, 13, 10)]
        + [("Kawat bendrat (15 kg/ton)", "kg", 0.015 * sum(tot.values()), 0), ("Bekisting, luas kontak", "m2", Fm, 0), ("Galian fondasi", "m3", ex, 0)]
    )
    C = [("Uraian", 78), ("Sat.", 11), ("1 unit", 19), ("Cad.", 12), ("1 unit + cad.", 26), ("2 unit + cad.", 26)]
    g = lambda R: [(a, b, n1(v), f"{w:.0%}", n1(v * (1 + w)), n1(2 * v * (1 + w))) for a, b, v, w in R]
    y = s.table(16, 270, C, g(rows), h=5.2, size=2.3)
    s.head(16, y - 9, "BETON DAN BEKISTING PER ELEMEN, 1 UNIT")
    y = s.table(
        16, y - 16, [("Elemen", 40), ("Beton (m3)", 26), ("Bekisting (m2)", 30)], [(k, c2(v["vol"]), n1(v["form"])) for k, v in q.items()], h=5.2, size=2.3
    )
    s.notes(
        16,
        y - 9,
        [
            "Belum termasuk: kolom praktis, balok latei, sambungan dan klem pipa, cat, perekat, keramik dinding, dapur, perabot, unit AC, tenaga kerja, dan harga.",
            "Cadangan 5%, 10%, dan bendrat 15 kg/ton adalah asumsi umum.",
            "Fasad contoh (Japandi) adalah permintaan pelanggan dan tidak dihitung di sini.",
            "Ukuran pintu dan jendela di A-04.",
        ],
        wrap=172,
        size=2.4,
    )
    s.head(202, 281, "ARSITEKTUR DAN PERLENGKAPAN", f"Dari model Rev {REV}")
    s.table(202, 270, C, g([(a[:50], b, v, 0 if b in ("bh", "set") else 0.05) for a, b, v, _ in ar]), h=5.2, size=2.3)
    s = Sheet("S-12", "Rekap material (BOM): instalasi", "-")
    R = bom.installations()
    k = math.ceil(len(R) / 2)
    s.head(16, 281, "PIPA, LISTRIK, DAN JARINGAN", "Panjang dari model; sambungan belum dihitung. Kabel adalah perkiraan.")
    for i, part in enumerate((R[:k], R[k:])):
        s.table(16 + 190 * i, 270, C, g([(a, b, v, 0 if b == "bh" else 0.10) for a, b, v, _ in part]), h=5.4, size=2.3)


LIST = [
    ("S-00", "Catatan umum, dasar desain, titik tahan"),
    ("A-01", "Denah arsitektur lantai 1 dan 2"),
    ("A-02", "Potongan arsitektur"),
    ("A-03", "Rencana atap, kemiringan, dan drainase"),
    ("A-04", "Daftar pintu dan jendela"),
    ("A-05", "Tahap sekarang dan setelah pemisahan"),
    ("S-01", "Denah fondasi dan sloof"),
    ("S-02", "Denah balok lantai 2 dan ring balok"),
    ("S-03", "Penulangan pelat lantai 2"),
    ("S-04", "Portal as B dan as 3, tabel balok dan kolom"),
    ("S-05", "Detail penampang"),
    ("S-06", "Detail kolom, joint, fondasi"),
    ("S-07", "Dilatasi, pemisahan, koordinasi"),
    ("S-08", "Hasil analisis struktur"),
    ("S-09", "Pemeriksaan pasal dan kepekaan"),
    ("S-10", "Daftar potong tulangan (BBS)"),
    ("S-11", "Rekap material: struktur dan arsitektur"),
    ("S-12", "Rekap material: instalasi"),
    ("M-01", "Air bersih, air panas, dan air kotor"),
    ("E-01", "Lampu, kipas, dan sakelar"),
    ("E-02", "Stop kontak, AC, dan peralatan"),
    ("E-03", "Jaringan data, CCTV, dan alarm"),
    ("E-04", "Panel listrik dan daftar titik"),
    ("P-01", "Spesifikasi: hasil yang harus terpenuhi"),
]

if __name__ == "__main__":
    sys.modules["sheets"] = sys.modules["__main__"]
    M = fr.Model().solve()
    assert not fr.geometry_faults(M)
    D = rc.design(M)
    bars.build()
    parts = coord.house()
    import sheets_services as sm

    cover()
    arch(parts)
    sm.drainage(parts)
    sm.openings(parts)
    sm.stages(parts)
    framing()
    frames()
    det()
    split()
    analysis()
    checks()
    lists()
    sm.services(parts)
    bad = [f for s in SHEETS for f in layout_faults(s)]
    print("\n".join(bad) or "layout: nothing outside the margins, no overlapping labels")
    args = sys.argv
    with PdfPages(args[1]) as pdf:
        if len(args) > 2:
            pdf.savefig(front_page(args[2]), dpi=220)
        for s in SHEETS:
            pdf.savefig(s.fig)
        pdf.infodict().update(
            Title=f"Rumah kembar - gambar kerja draf Rev {REV}",
            Subject="DRAF UNTUK REVIEW - BUKAN UNTUK PELAKSANAAN. Belum diperiksa insinyur.",
            CreationDate=None,
        )
    assert [s.no for s in SHEETS] == [q[0] for q in LIST]
    print(len(SHEETS), "sheets")
    sys.exit(bool(bad))
