"""Sheets for openings, drainage, water, power and signals. Drawn from doors.py, services.py and specification.py, so they cannot say
something else than the model. One unit (left) is drawn; the right one is its mirror image."""

import math
import sheets as sh
from sheets import Sheet, View, INK, GREY, RED, BLUE, GREEN, dsp
import coord, bars, doors, services as mep, specification as spec

LIGHT_, HOT, SOIL = "#c98a00", "#d2452d", "#7a5230"
short = lambda t, n: t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;:") + " ..."
mm = lambda v: f"{v * 1000:.0f}"
idn = lambda v, n=2: f"{v:.{n}f}".replace(".", ",")


class Tags:
    """Puts labels where they cover neither a symbol nor another label; a far one gets a leader line."""

    def __init__(t, s):
        t.s, t.box, t.lost = s, [], []

    def keep(t, x, y, w, h):
        t.box.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))

    def put(t, x, y, txt, h=2.0, c=INK, r=1.8, lim=None):
        lines = txt.split("\n")
        w = max(map(len, lines)) * h * 0.60 + 0.8
        H = h * 1.35 * len(lines) + 0.3
        for d in (r, r + 1.5, r + 3, r + 5, r + 7.5, r + 10.5, r + 14):
            for a in (0, 180, 90, 270, 45, 135, 225, 315, 20, 160, 200, 340):
                cx, cy = x + math.cos(math.radians(a)) * (d + w / 2), y + math.sin(math.radians(a)) * (d + H / 2)
                b = (cx - w / 2, cy - H / 2, cx + w / 2, cy + H / 2)
                if (
                    lim
                    and not (b[0] > lim[0] and b[2] < lim[2] and b[1] > lim[1] and b[3] < lim[3])
                    or any(b[0] < q[2] and b[2] > q[0] and b[1] < q[3] and b[3] > q[1] for q in t.box)
                ):
                    continue
                if d > r + 4:
                    t.s.line(
                        x,
                        y,
                        cx - math.copysign(min(w / 2, abs(cx - x)), cx - x) if abs(cx - x) > w / 2 else cx,
                        cy - math.copysign(H / 2, cy - y) if abs(cx - x) <= w / 2 else cy,
                        w=0.08,
                        c=GREY,
                    )
                t.box.append(b)
                t.s.text(cx, cy, txt, h, ha="center", c=c, bg=True)
                return
        t.lost.append(txt)


def pair(s, parts, k=75, oy=44, xs=(26, 126), furniture=True, v0=0, heads=("LANTAI 1  +0,20", f"LANTAI 2  {dsp(sh.F2_)}")):
    out = []
    parts = [p for p in parts if not v0 or coord.bb(p)[3] > v0 + 0.25]
    for ox, up, h in zip(xs, (False, True), heads):
        v = View(s, ox, oy, k, v0=v0)
        sh.floor(v, parts, up, units="A", light=True, furniture=furniture)
        v.line((6, v0 + 0.1), (6, 15), w=0.3, c=RED, st=(0, (9, 3)))
        s.head(ox, oy + (15 - v0) * v.k + 9, h, "Unit kiri. Unit kanan = cermin.")
        out.append(v)
    return out


def drainage(parts):
    s = Sheet("A-03", "Rencana atap, kemiringan, dan drainase", "1 : 75")
    A = [p for p in parts if p["group"].startswith("Unit A")]
    v = View(s, 26, 44, 75)
    g = Tags(s)
    v.rect(0, 6, 0, 15, w=0.3, c=RED, fill="#fbfaf6")
    find = lambda n: [p for p in A if p["name"].startswith(n)]
    for n, f in (("Canopy sheet", "#dfe3e6"), ("Carport balcony finish", "#ececec"), ("Back balcony finish", "#ececec"), ("Roof, ", "#ead2c8")):
        for p in find(n):
            b = coord.bb(p)
            v.rect(b[0], b[1], b[2], b[3], fill=f, w=0.2)
    v.line((0.075, 7.5), (5.925, 7.5), w=0.4)
    v.text(3.0, 7.72, "bubungan +8,57", 2.0, ha="center", bg=True)
    for n in ("back", "over the bedrooms", "over the hall", "over the carport canopy"):
        b = coord.bb(next(p for p in A if p["name"] == f"Gutter {n}"))
        v.rect(b[0], b[1], b[2], b[3], fill="#6f8fb3", w=0.15, c=BLUE)
    b = coord.bb(next(p for p in A if p["name"].startswith("Opening skylight")))
    v.rect(b[0], b[1], b[2], b[3], fill="#bcd9ea", w=0.2)
    v.text(1.2, 6.45, "jendela atap", 1.9, ha="center", bg=True)

    def arrow(v, a, b, t):
        s.ax.annotate("", v.P(*b), v.P(*a), arrowprops=dict(arrowstyle="->", lw=0.8, color=BLUE))
        x, y = v.P((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        s.text(x + 1.5, y, t, 2.0, c=BLUE, bg=True)

    arrow(v, (2.2, 5.6), (2.2, 3.2), "25 derajat")
    arrow(v, (4.6, 6.9), (4.6, 5.2), "25 derajat")
    arrow(v, (3.0, 8.6), (3.0, 12.0), "25 derajat")
    arrow(v, (4.4, 2.8), (4.4, 0.9), "3%")
    for n, y in (("Talang tegak belakang", 0), ("Talang tegak kamar depan", 0), ("Talang tegak carport", 0)):
        p = next(q for q in mep.PIPES if q["name"] == n)
        x, y = v.P(*p["pts"][0][:2])
        s.circ(x, y, 1.1, "white", 0.35, BLUE)
        g.keep(x, y, 3, 3)
        g.put(x, y, "PT D89", 1.9, BLUE)
    s.head(26, 253, "RENCANA ATAP DAN TALANG", "Talang 125 x 110 miring 0,5% ke pipa tegak (PT).")
    v = View(s, 126, 44, 75)
    g = Tags(s)
    sh.floor(v, parts, False, units="A", light=True, furniture=False, swings=False)
    v.rect(0, 6, 0, 15, w=0.3, c=RED)
    pts = []
    for p in mep.PIPES:
        if p["sys"] == "storm" and p["pts"][-1][2] < 0.1:
            low = [q for q in p["pts"] if q[2] < 0.1]
            if len(low) < 2:
                continue
            v.pl([q[:2] for q in low], w=0.55 if p["d"] > 0.1 else 0.35, c=BLUE)
            pts.append((p, low))
    for q in A:
        if q["name"].startswith("Rodding cover") and "living" not in q["name"]:
            b = coord.bb(q)
            v.rect(b[0], b[1], b[2], b[3], fill="#ffd97a", w=0.2)
            x, y = v.P((b[0] + b[1]) / 2, (b[2] + b[3]) / 2)
            g.keep(x, y, 3.2, 3.2)
    for p, low in pts:
        i = max(range(len(low) - 1), key=lambda i: math.dist(low[i][:2], low[i + 1][:2]))
        a, b = low[i], low[i + 1]
        f = (a[2] - b[2]) / max(math.dist(a[:2], b[:2]), 0.01)
        if math.dist(a[:2], b[:2]) > 2:
            g.put(*v.P((a[0] + b[0]) / 2, a[1] * 0.55 + b[1] * 0.45), f"D{mm(p['d'])} {f * 100:.0f}%", 1.9, BLUE)
    arrow(v, (1.6, 2.2), (1.6, 0.5), "2%")
    arrow(v, (5.3, 3.6), (5.3, 1.2), "2%")
    arrow(v, (2.0, 12.8), (2.0, 14.2), "2%")
    b = coord.bb(next(p for p in A if p["name"] == "Yard channel grating"))
    v.rect(b[0], b[1], b[2], b[3], fill="#9fb6cc", w=0.15, c=BLUE)
    v.text(1.2, 14.8, "kanal 1%", 1.9, ha="center", c=BLUE, bg=True)
    s.head(126, 253, "DRAINASE TANAH", "Kuning: tutup pembersih; di ujung jalan dengan katup balik.")
    y = s.head(222, 281, "KAPASITAS PADA HUJAN 250 mm/jam") or 272
    y = s.table(
        222,
        272,
        [("Bagian", 74), ("Luas m2", 18), ("Debit l/s", 20), ("Kapasitas l/s", 26), ("Terisi", 18)],
        [(a, idn(b, 1), idn(c), idn(d), f"{c / d:.0%}") for a, b, c, d in mep.hydraulics()],
        h=5,
        size=2.2,
    )
    s.text(222, y - 4, "Studi ITB (Maitsa dkk., 2021) menunjukkan kira-kira 160-185 mm/jam untuk kala ulang 10 tahun di Kemayoran dan Citeko.", 2.1, c=GREY)
    s.head(222, y - 13, "ELEVASI")
    y = s.table(
        222,
        y - 20,
        [("Titik", 92), ("Elevasi m", 24)],
        [
            ("Jalan (perkiraan)", dsp(-0.20)),
            ("Carport di tepi jalan / di depan pintu", "-0,10 / 0,00"),
            ("Lantai jadi lt 1; K. mandi 1", "+0,20 ; +0,15"),
            ("Halaman di dinding rumah", "+0,10"),
            ("Balkon di dinding; ambang pintu balkon", f"{dsp(bars.SLAB_TOP + 0.045)} ; {dsp(doors.F2 + 0.05)}"),
            ("Pancuran luapan balkon, dasar pipa", dsp(doors.F2 - 0.009)),
        ],
        h=5,
        size=2.2,
    )
    s.notes(
        222,
        y - 7,
        [
            "Semua permukaan luar miring menjauhi rumah.",
            "Balkon belakang: dua saringan, satu ke pipa tegak, satu ke kanal halaman. Pancuran luapan bekerja bila saringan tersumbat, lebih rendah dari ambang pintu.",
            "Air AC mengalir lewat pipa D25 ke saluran, tidak menetes ke dinding atau jalan orang.",
            "Kemiringan minimum pipa tanah 1%. Elevasi ujung pipa dicocokkan dengan saluran jalan yang diukur di lapangan.",
            "Sleeve di sloof: diameter pipa + 20 mm, dipasang sebelum cor, minimal 1,00 m dari kolom untuk pipa di atas 50 mm.",
            "Saluran jalan di bawah akses mobil ditutup kisi baja yang bisa diangkat.",
        ],
        wrap=182,
        size=2.4,
    )
    if g.lost:
        print("A-03 labels without a place:", g.lost)


KINDS = {doors.SOLID: "KS", doors.ENG: "EN", doors.WET: "TA", doors.ALU: "AL"}


def openings(parts):
    s = Sheet("A-04", "Daftar pintu dan jendela", "1 : 50")
    s.head(16, 281, "PINTU", "Per unit. Kiri/kanan dan saat pasang di kolom terakhir. Gambar daun setengah terbuka di denah.")
    when = {
        frozenset(doors.ALL): "kiri + kanan",
        frozenset(("At", "As", "Bs")): "kiri; kanan saat dipisah",
        frozenset(("As", "Bt", "Bs")): "kanan; kiri saat dipisah",
    }
    y = s.table(
        16,
        270,
        [("Kode", 12), ("Pintu", 50), ("Bahan", 24), ("Daun (mm)", 26), ("Lubang dinding (mm)", 34), ("Bersih", 16), ("Bukaan", 34), ("Pasang", 46)],
        [
            (
                d["id"].replace("P", "D"),
                d["label"].replace("Pintu ", "").capitalize(),
                d["kind"],
                f"{mm(d['lw'])} x {mm(d['lh'])}",
                f"{mm(d['o'][1] - d['o'][0])} x {mm(d['top'] - d['z'])}",
                mm(d["lw"] - d["t"]),
                "lipat 180 derajat" if d["upto"] == 180 else "90 derajat",
                when.get(frozenset(d["use"]), "-"),
            )
            for d in doors.DOORS
        ],
        h=5.4,
        size=2.3,
    )
    y = s.notes(16, y - 7, [f"{k}: {v[0]}." for k, v in doors.SPEC.items()], wrap=242, size=2.3)
    s.head(16, y - 6, "JENDELA DAN PINTU KACA")
    y = s.table(
        16,
        y - 14,
        [("Kode", 12), ("Letak", 62), ("Ukuran L x T (mm)", 34), ("Ambang dari lantai", 32), ("Jenis", 102)],
        [
            (f"J{i + 1}", NAMES[n], f"{mm(q[2] - q[1])} x {mm(q[4] - q[3])}", mm(q[3] - (0.20 if q[3] < 3 else doors.F2)), KIND[q[6]])
            for i, (n, q) in enumerate(doors.WINDOWS.items())
        ],
        h=5.4,
        size=2.3,
    )
    s.notes(
        16,
        y - 7,
        [
            "Lebar bukaan mengikuti SNI 03-0675-1989 (600, 800, 900, 1200, 1500, 2100). Pintu utama memakai lubang 1000 untuk daun 900 yang umum dijual.",
            "Semua bukaan yang dipakai untuk angin diberi kasa serangga. Kaca pintu dan kaca di bawah 0,80 m: tempered.",
            "Balok latei di atas tiap bukaan didesain insinyur.",
            "Ukur lubang di lapangan sebelum memesan.",
        ],
        wrap=242,
        size=2.4,
    )
    v = View(s, 276, 200, 50)
    x = 0
    s.head(272, 281, "TAMPAK PINTU")
    seen = []
    for d in doors.DOORS:
        k = (d["kind"], d["lw"], d["lh"])
        if k in seen:
            continue
        if len(seen) == 3:
            x = 0
            v = View(s, 276, 136, 50)
        seen.append(k)
        W, H = d["o"][1] - d["o"][0], d["top"] - d["z"]
        v.rect(x, x + W, 0, H, w=0.3, fill="#eee6da")
        v.rect(
            x + 0.05,
            x + W - 0.05,
            0,
            d["lh"],
            w=0.25,
            fill="#d9e6ee" if d["kind"] == doors.ALU else "#cfae86" if d["kind"] == doors.SOLID else "#e6d8c0" if d["kind"] == doors.ENG else "#eef1f2",
        )
        v.rect(x + W - 0.2, x + W - 0.08, 1.0, 1.03, w=0.2, fill="#666666")
        v.text(x + W / 2, 1.5, KINDS[d["kind"]], 2.6, ha="center")
        v.text(x + W / 2, -0.18, f"{mm(d['lw'])} x {mm(d['lh'])}", 2.1, ha="center")
        v.text(x + W / 2, -0.38, ", ".join(e["id"].replace("P", "D") for e in doors.DOORS if (e["kind"], e["lw"], e["lh"]) == k), 2.1, ha="center", c=GREY)
        x += W + 1.0
    s.head(272, 113, "TAMPAK JENDELA")
    x, yy = 0, 78
    v = View(s, 276, yy, 75)
    for i, (n, q) in enumerate(doors.WINDOWS.items()):
        W, H, k = q[2] - q[1], q[4] - q[3], q[5]
        if x + W > 9.3:
            x = 0
            yy -= 37
            v = View(s, 276, yy, 75)
        v.rect(x, x + W, 0, H, w=0.35, fill="#dcebf3")
        for j in range(1, k):
            v.line((x + W * j / k, 0), (x + W * j / k, H), w=0.3)
        v.text(x + W / 2, -0.24, f"J{i + 1}  {mm(W)} x {mm(H)}", 1.9, ha="center")
        x += W + 0.75


NAMES = {
    "Front bedroom window": "R. depan / K. tidur 1",
    "Living window": "R. tamu",
    "Kitchen window": "Dapur / R. TV",
    "Glass doors to the garden": "R. makan / R. TV ke halaman",
    "Upper front bedroom window": "K. tidur 2",
    "Upper bath window": "K. mandi 2",
    "Upper glass doors, back bedroom": "K. tidur 3 ke balkon",
    "Upper glass doors, garden bedroom": "K. tidur 4 ke balkon",
}
KIND = {
    "Window, sliding": "jendela geser, kasa serangga",
    "Window, casement": "jendela ayun, kasa serangga",
    "Window, fixed, obscured glass": "kaca mati, buram; udara lewat kipas",
    "Glass door, sliding": "pintu kaca geser, tempered, kasa serangga",
    "Glass door, sliding, two of three panes open": "pintu kaca geser 3 rel, 2 daun menumpuk (bersih 1,3 m), kasa",
}


def stages(parts):
    s = Sheet("A-05", "Tahap sekarang dan setelah pemisahan", "1 : 120")
    parts = [p for p in parts if coord.bb(p)[3] > 2.5]
    for ox, oy, up, after, t in (
        (24, 156, False, False, "LANTAI 1 SEKARANG"),
        (24, 36, False, True, "LANTAI 1 SETELAH DIPISAH"),
        (142, 156, True, False, "LANTAI 2 SEKARANG"),
        (142, 36, True, True, "LANTAI 2 SETELAH DIPISAH"),
    ):
        v = View(s, ox, oy, 120, v0=2.4)
        sh.floor(v, parts, up, after)
        if after:
            for p in parts:
                if p["tag"][:2] == "19" and "balcony" not in p["name"] and (coord.bb(p)[4] > 3) == up:
                    b = coord.bb(p)
                    v.rect(b[0], b[1], max(b[2], 2.5), b[3], fill="#e88e46", w=0.2, c="#b05a1a")
        v.line((6, 2.4), (6, 13.0), w=0.35, c=RED, st=(0, (9, 3)))
        s.head(ox, oy + 113, t)
    s.head(262, 281, "PEKERJAAN SAAT PEMISAHAN")
    y = s.notes(
        262,
        270,
        [
            "Dek kayu, gudang, dan sofa atas di unit kanan dilepas; tangga dipasang di lubang yang sudah ada.",
            "Panel dan jendela di bakal pintu utama kanan dilepas; pintu utama dipasang. Balok latei sudah ada.",
            "Panel penutup celah dilepas di lantai 1 dan 2.",
            "Dinding (jingga) menutup bukaan depan di lantai 1 dan bukaan selasar di lantai 2, satu di tiap sisi celah.",
            "Dapur kanan dipasang pada titik air, buangan, dan listrik yang sudah ditutup di dinding dan lantai.",
            "Dinding halaman dan sekat balkon dipasang di garis batas.",
            "R. depan kiri menjadi kamar tidur: pintu D3 dipasang.",
        ],
        wrap=146,
        size=2.7,
    )
    s.head(262, y - 6, "YANG TIDAK BERUBAH")
    y = s.notes(
        262,
        y - 16,
        [
            "Rangka, fondasi, pelat, atap, dan talang.",
            "Meter listrik, meter air, panel, tangki, pompa, septik, dan kotak jaringan: tiap unit sudah punya sendiri.",
        ],
        wrap=146,
        size=2.7,
    )
    s.table(
        262,
        y - 6,
        [("Per unit setelah dipisah", 62), ("Jumlah", 48)],
        [("Kamar tidur", "1 di bawah, 3 di atas"), ("Kamar mandi", "2"), ("Carport", "1"), ("Lantai dasar terbangun", "55% kavling (batas 60%)")],
        h=5.6,
        size=2.4,
    )


SY = {"cold": ("Air dingin", BLUE), "hot": ("Air panas", HOT), "soil": ("Air kotor", SOIL), "waste": ("Air bekas", "#a0764c"), "vent": ("Ven", GREY)}


def water(parts):
    s = Sheet("M-01", "Air bersih, air panas, dan air kotor", "1 : 75")
    vs = pair(s, parts, furniture=False)
    for v, up in zip(vs, (False, True)):
        g = Tags(s)
        lim = (v.ox - 12, 40, v.ox + 92, 246)
        lo, hi = (2.7, 9) if up else (-2, 2.7)
        for p in mep.PIPES:
            if p["sys"] not in SY:
                continue
            run = [(a, b) for a, b in zip(p["pts"], p["pts"][1:]) if lo <= (a[2] + b[2]) / 2 < hi]
            for a, b in run:
                if math.dist(a[:2], b[:2]) > 0.02:
                    v.line(a[:2], b[:2], w=0.65 if p["d"] > 0.1 else 0.4 if p["d"] > 0.03 else 0.28, c=SY[p["sys"]][1], st="--" if p["sys"] == "vent" else "-")
                elif abs(a[2] - b[2]) > 1.2:
                    x, y = v.P(*a[:2])
                    s.circ(x, y, 1.0 if p["d"] > 0.05 else 0.7, "white", 0.3, SY[p["sys"]][1])
            L = [(a, b) for a, b in run if math.dist(a[:2], b[:2]) > 0.9]
            if L:
                a, b = max(L, key=lambda q: math.dist(q[0][:2], q[1][:2]))
                g.put(*v.P((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), f"D{mm(p['d'])}", 1.8, SY[p["sys"]][1], 1.0, lim)
        if not up:
            v.pl([(0.40, 0.30), (1.63, 0.30), (1.63, 1.45), (0.40, 1.45)], w=0.35, c=SY["soil"][1], close=True)  # the septic tank, as house.py places it
            for n, x, y in (
                ("Meter air", 1.73, 0.2),
                ("Septik", 0.62, 0.88),
                ("Tangki 500 L", 1.07, 12.97),
                ("Pompa", 1.6, 12.7),
                ("Lubang pembersih", 1.57, 12.05),
                ("Lubang pembersih", 5.45, 6.65),
                ("Panel ke pipa tegak", 5.35, 5.45),
            ):
                g.put(*v.P(x, y), n, 1.8, INK, 2.5, lim)
        if g.lost:
            print("M-01 labels without a place:", g.lost)
    y = 281
    s.head(228, y, "GARIS")
    x = 228
    for i, (k, (n, c)) in enumerate(SY.items()):
        s.line(228 + 35 * i, 272, 236 + 35 * i, 272, w=0.6, c=c, st="--" if k == "vent" else "-")
        s.text(238 + 35 * i, 272, n, 2.2)
    s.head(228, 263, "TITIK PEMAKAIAN")
    f = {k: v for k, v in (("cold", "dingin"), ("hot", "panas"), ("soil", "kotor"), ("waste", "bekas"), ("storm", "hujan"))}
    y = s.table(
        228,
        256,
        [("Titik", 62), ("Sambungan", 60), ("Tinggi dari lantai (mm)", 44)],
        [(n, ", ".join(f[k] for k in need), f"{mm(max(b[4] - (0.2 if b[4] < 2.9 else doors.F2), 0))}") for n, b, need in mep.FIXTURES],
        h=4.7,
        size=2.2,
    )
    s.notes(
        228,
        y - 7,
        [
            "Air dari meter mengisi tangki dari atas; pompa menarik dari dasar tangki ke rumah. Ujung pengisian lebih tinggi dari luapan.",
            "Air dingin lantai 2 lewat di atas plafon lantai 1, naik di dalam dinding; tidak ada pipa air di lantai kamar mandi 2.",
            "Dapur: air bekas masuk perangkap lemak, keluar di sisi lain, lalu ke pipa kotor. Di unit kanan titik buangan dan air sudah terpasang dan tertutup.",
            "Pipa kotor miring 1,5%, pipa cabang minimal 1%. Ven sampai di atas atap.",
            "Semua alat dengan leher angsa. Uji: pipa bersih 8 bar 2 jam, pipa kotor diisi penuh 1 jam.",
            "Septik biofilter 1 m3 per unit; tutup di muka tanah. Galian dekat fondasi A1 menunggu insinyur.",
        ],
        wrap=178,
        size=2.4,
    )


def points(v, g, up, kinds, tag, lim, colour, size=2.1):
    z = lambda q: q["z"] > 3.15
    here = [q for q in mep.DEV if q["kind"] in kinds and z(q) == up]
    for q in here:
        x, y = v.P(q["x"], q["y"])
        symbol(v.s, x, y, q["kind"], colour(q))
        g.keep(x, y, 3.0, 3.0)
    for q in here:
        g.put(*v.P(q["x"], q["y"]), tag(q), size, INK, 1.6, lim)


def symbol(s, x, y, k, c):
    if k in ("downlight", "ceiling", "outdoor"):
        s.circ(x, y, 1.25, "white", 0.3, c)
        s.line(x - 0.9, y - 0.9, x + 0.9, y + 0.9, w=0.2, c=c)
        s.line(x - 0.9, y + 0.9, x + 0.9, y - 0.9, w=0.2, c=c)
    elif k in ("wall light", "night light"):
        s.circ(x, y, 1.0 if k == "wall light" else 0.7, "#ffe2a0", 0.3, c)
    elif k == "ceiling fan":
        s.circ(x, y, 2.2, "white", 0.25, c)
        [s.line(x, y, x + 2.2 * math.cos(a), y + 2.2 * math.sin(a), w=0.35, c=c) for a in (0.5, 2.07, 3.64, 5.21)]
    elif k == "switch":
        s.circ(x, y, 0.75, c, 0.2, c)
        s.line(x, y, x + 1.6, y + 1.6, w=0.3, c=c)
    elif k == "socket":
        s.circ(x, y, 1.05, "white", 0.35, c)
        s.line(x - 1.05, y, x + 1.05, y, w=0.3, c=c)
        s.line(x, y, x, y + 1.05, w=0.3, c=c)
    elif k == "data":
        s.poly([(x - 1.1, y - 0.8), (x + 1.1, y - 0.8), (x, y + 1.1)], c, 0.2, c)
    elif k == "smoke":
        s.circ(x, y, 1.1, "white", 0.3, c)
        s.circ(x, y, 0.35, c, 0.1, c)
    elif k == "wifi":
        s.circ(x, y, 1.3, c, 0.2, c)
        s.circ(x, y, 0.55, "white", 0.1, c)
    else:
        s.rect(x - 1.3, y - 0.85, 2.6, 1.7, "white", 0.35, c)


def legend(s, x, y, rows):
    for i, (k, t, c) in enumerate(rows):
        symbol(s, x + 3, y - i * 5.4, k, c)
        s.text(x + 8, y - i * 5.4, t, 2.3)
    return y - len(rows) * 5.4


def lighting(parts):
    s = Sheet("E-01", "Lampu, kipas, dan sakelar", "1 : 60")
    vs = pair(s, parts, 60, 40, (22, 132), v0=2.3)
    K = ("downlight", "ceiling", "outdoor", "wall light", "night light", "ceiling fan", "switch", "fan")
    for v, up in zip(vs, (False, True)):
        g = Tags(s)
        lim = (v.ox - 8, 38, v.ox + 106, 252)
        points(v, g, up, K, lambda q: q["id"], lim, lambda q: RED if q["kind"] == "switch" else LIGHT_)
        if g.lost:
            print("E-01 labels without a place:", g.lost)
    s.head(248, 281, "SIMBOL")
    legend(
        s,
        248,
        272,
        [
            ("downlight", "lampu tanam, 7 W", LIGHT_),
            ("wall light", "lampu dinding", LIGHT_),
            ("night light", "lampu malam, sensor", LIGHT_),
            ("ceiling fan", "kipas langit-langit datar", LIGHT_),
            ("switch", "sakelar, 1200 mm dari lantai", RED),
        ],
    )
    legend(s, 330, 272, [("outdoor", "lampu luar IP55", LIGHT_), ("fan", "kipas isap ke luar atap", LIGHT_)])
    rows = [(q["id"], q["room"], q["note"].split(":")[0] if ":" not in q["note"] else q["note"]) for q in mep.DEV if q["kind"] == "switch"]
    h = lambda k: ", ".join(q["id"] for q in mep.DEV if q["kind"] not in ("switch", "smoke") and any(e.rstrip("abcd") == k for e in q["note"].split("/")))
    s.head(248, 240, "SAKELAR DAN LAMPUNYA")
    s.table(
        248,
        233,
        [("No.", 11), ("Ruang", 28), ("Mengendalikan", 66), ("Cara", 55)],
        [(a, b, short(h(a) or "-", 46), short(t, 40)) for a, b, t in rows],
        h=4.5,
        size=2.0,
    )
    s.notes(
        248,
        233 - 4.5 * (len(rows) + 1) - 6,
        [
            "S2 mengendalikan seluruh penerimaan tamu dari pintu utama; sisi kanan lewat sakelar nirkabel sampai pemisahan.",
            "Lampu dan kipas kamar mandi IP44. Kipas kamar mandi menyala terus 10 menit setelah sakelar mati.",
            "Kotak sakelar di kolom (S2, S12) ditempel, tidak dibobok ke beton.",
        ],
        wrap=158,
        size=2.3,
    )


def power(parts):
    s = Sheet("E-02", "Stop kontak, AC, dan peralatan", "1 : 60")
    vs = pair(s, parts, 60, 40, (22, 132), v0=2.3)
    K = ("socket", "ac", "heater", "heater 30 L", "panel", "meter", "ev")
    for v, up in zip(vs, (False, True)):
        g = Tags(s)
        lim = (v.ox - 8, 38, v.ox + 106, 252)
        points(v, g, up, K, lambda q: f"{q['id']} {q['circuit']}" if q["kind"] != "ev" else "EV", lim, lambda q: GREEN if q["kind"] == "socket" else BLUE)
        for n, ids in (
            (("unit luar AC1", (4.52, 4.76)), ("unit luar AC2", (5.33, 4.76)), ("unit luar AC4", (5.35, 12.66)), ("unit luar AC3", (2.79, 12.66)))
            if up
            else (("unit luar AC5", (5.02, 12.7)),)
        ):
            x, y = v.P(*ids)
            s.rect(x - 3.6, y - 1.4, 7.2, 2.8, "#e9eef2", 0.2, BLUE)
            g.keep(x, y, 7.4, 3)
            g.put(x, y, n, 1.75, BLUE, 2.2, lim)
        if g.lost:
            print("E-02 labels without a place:", g.lost)
    s.head(248, 281, "SIMBOL")
    legend(s, 248, 272, [("socket", "stop kontak ganda, bertanah", GREEN), ("ac", "AC, pemanas air, panel, meter", BLUE)])
    f = lambda q: mm(q["z"] - (doors.F2 if q["z"] > 3.15 else 0.2))
    rows = [(q["id"], q["room"], f(q), q["circuit"], q["note"][:44]) for q in mep.DEV if q["kind"] in K]
    s.head(248, 256, "DAFTAR TITIK", "Tinggi dari lantai jadi ke tengah titik, mm")
    n = (len(rows) + 1) // 2
    for i, part in enumerate((rows[:n], rows[n:])):
        s.table(
            247 + 80.5 * i,
            245,
            [("No.", 10), ("Ruang", 23), ("mm", 9), ("Skt", 11), ("Catatan", 26)],
            [(a, b, c, d.replace("cadangan", "cad."), short(e, 19)) for a, b, c, d, e in part],
            h=4.6,
            size=1.85,
        )
    s.notes(
        248,
        245 - 4.6 * (n + 1) - 6,
        [
            "Stop kontak di samping tempat tidur 700 mm, di atas kasur. Titik luar IP55, kamar mandi IP44.",
            "Pipa kabel utama dan pipa cadangan mobil listrik tidak lewat di bawah kamar mandi.",
            "Titik dapur di unit kanan ditutup dan sirkuit C10 mati sampai pemisahan.",
        ],
        wrap=158,
        size=2.3,
    )


def signals(parts):
    s = Sheet("E-03", "Jaringan data, CCTV, dan alarm", "1 : 60")
    vs = pair(s, parts, 60, 40, (22, 132), v0=2.3)
    K = ("data", "wifi", "camera", "bell", "netbox", "smoke")
    net = next(q for q in mep.DEV if q["kind"] == "netbox")
    for v, up in zip(vs, (False, True)):
        g = Tags(s)
        lim = (v.ox - 8, 38, v.ox + 106, 252)
        for q in mep.DEV:
            if q["kind"] in ("data", "wifi", "camera", "bell") and (q["z"] > 3.15) == up:
                v.line((net["x"], net["y"]), (q["x"], q["y"]), w=0.12, c="#6bb58f", st="--")
        points(v, g, up, K, lambda q: q["id"], lim, lambda q: RED if q["kind"] == "smoke" else GREEN)
        if g.lost:
            print("E-03 labels without a place:", g.lost)
    s.head(248, 281, "SIMBOL")
    legend(s, 248, 272, [("data", "titik data Cat6", GREEN), ("wifi", "titik akses Wi-Fi, PoE", GREEN), ("smoke", "detektor asap, saling terhubung", RED)])
    legend(s, 330, 272, [("camera", "kamera, bel, kotak jaringan", GREEN)])
    s.head(248, 250, "DAFTAR TITIK", "Garis putus-putus hanya menunjukkan hubungan, bukan jalur.")
    rows = [(q["id"], q["room"], q["note"]) for q in mep.DEV if q["kind"] in K]
    y = s.table(248, 239, [("No.", 12), ("Ruang", 30), ("Isi", 118)], [(a, b, short(c, 84)) for a, b, c in rows], h=4.8, size=2.1)
    s.notes(
        248,
        y - 7,
        [
            "Tiap titik mempunyai kabel Cat6 sendiri langsung ke kotak jaringan di bawah tangga; pintu gudang berkisi supaya kotak tidak panas.",
            "Pipa kosong D32 dari depan kavling ke kotak jaringan untuk serat optik; ujung luar di atas muka air saluran dan ditutup.",
            "Kabel data berjarak minimal 200 mm dari kabel listrik yang sejajar.",
            "Ruang TV kanan memakai detektor asap SD8 sampai menjadi dapur.",
        ],
        wrap=158,
        size=2.4,
    )


def panel(parts):
    s = Sheet("E-04", "Panel listrik dan daftar titik", "-")
    rows, va = mep.power()
    s.head(16, 281, "DIAGRAM SATU GARIS, PER UNIT", "Dua sakelar arus bocor 30 mA; satu gangguan tidak memadamkan seluruh rumah.")
    y0 = 150
    s.rect(20, y0 - 5, 20, 10, "white", 0.4)
    s.text(30, y0, "kWh PLN", 2.4, ha="center")
    s.line(40, y0, 52, y0, w=0.4)
    s.rect(52, y0 - 5, 22, 10, "white", 0.4)
    s.text(63, y0, "MCB utama\n1P+N 40 A", 2.1, ha="center")
    s.line(74, y0, 84, y0, w=0.4)
    s.line(84, 85, 84, 222, w=0.6)
    for name, yc in (("A", 222), ("B", 85)):
        s.line(84, yc, 92, yc, w=0.4)
        s.rect(92, yc - 5, 26, 10, "#eef6f0", 0.4, GREEN)
        s.text(105, yc, f"RCCB {name}\n40 A 30 mA", 2.1, ha="center")
        s.line(118, yc, 126, yc, w=0.4)
        cs = [r for r in rows if mep.RCD[r[0]] == name]
        h = 10.5
        top = yc + h * (len(cs) - 1) / 2
        s.line(126, top, 126, top - h * (len(cs) - 1), w=0.6)
        for i, (c, use, a, sq, w, amp, fill, drop) in enumerate(cs):
            y = top - i * h
            s.line(126, y, 132, y, w=0.35)
            s.rect(132, y - 3, 14, 6, "white", 0.35)
            s.text(139, y, f"{a} A", 2.2, ha="center")
            s.line(146, y, 152, y, w=0.35)
            s.text(154, y, f"{c}  {use}  ({str(sq).replace('.', ',')} mm2)", 2.3)
    s.text(20, y0 - 13, "Elektroda tanah, <= 5 ohm", 2.1, c=GREY)
    s.head(236, 281, "SIRKUIT")
    y = s.table(
        236,
        273,
        [("Skt", 11), ("Untuk", 62), ("MCB A", 15), ("Beban W", 18), ("Arus A", 15), ("Terisi", 15), ("Jatuh teg.", 20)],
        [(r[0], r[1], r[2], r[4], idn(r[5], 1), f"{r[6]:.0%}", f"{r[7]:.1%}".replace(".", ",")) for r in rows],
        h=5.2,
        size=2.2,
    )
    s.notes(
        236,
        y - 7,
        [
            f"Kebutuhan serentak kira-kira {va / 1000:.1f} kVA per unit: usulan sambungan 7.700 VA. Tanpa kompor induksi cukup 5.500 VA.".replace(".", ",", 1),
            "Jatuh tegangan dihitung untuk jalur 22 m.",
            "Kabel NYM dalam pipa; stop kontak dan AC 2,5 mm2, kompor 4 mm2, lampu 1,5 mm2, utama 10 mm2.",
            "Cadangan: 3 modul kosong, pipa kosong D32 ke carport untuk pengisi mobil listrik, jalur ke atap untuk panel surya.",
            "Ukuran dan pengaman diperiksa instalatir berlisensi terhadap PUIL; SLO sebelum menyala.",
        ],
        wrap=164,
        size=2.4,
    )
    n = {}
    for q in mep.DEV:
        n[q["kind"]] = n.get(q["kind"], 0) + 1
    N = {
        "downlight": "Lampu tanam",
        "wall light": "Lampu dinding",
        "outdoor": "Lampu carport",
        "night light": "Lampu malam",
        "ceiling fan": "Kipas langit-langit",
        "switch": "Kotak sakelar",
        "socket": "Stop kontak ganda",
        "ac": "AC (titik)",
        "heater": "Pemanas air 15 L",
        "heater 30 L": "Pemanas air 30 L",
        "fan": "Kipas isap",
        "panel": "Panel",
        "meter": "kWh meter",
        "ev": "Titik mobil listrik",
        "netbox": "Kotak jaringan",
        "data": "Titik data",
        "wifi": "Titik akses",
        "camera": "Kamera",
        "bell": "Bel video",
        "smoke": "Detektor",
    }
    s.head(236, 135, "JUMLAH TITIK, 1 UNIT")
    items = [(N[k], v) for k, v in n.items()]
    h = (len(items) + 1) // 2
    for i, part in enumerate((items[:h], items[h:])):
        s.table(236 + 84 * i, 128, [("Titik", 54), ("Jumlah", 20)], part, h=5.2, size=2.3)


def specs(parts):
    s = Sheet("P-01", "Spesifikasi: hasil yang harus terpenuhi", "-")
    s.head(16, 281, "HASIL, CONTOH CARA, DAN CARA MENGUJI", "Hasil dan ujinya mengikat. Caranya hanya contoh; cara lain boleh bila lulus uji yang sama.")
    import textwrap

    W = [("Kode", 11), ("Bagian", 40), ("Yang harus terpenuhi", 92), ("Contoh cara", 140), ("Cara menguji", 105)]
    x0, y = 16, 270
    size = 2.2
    s.rect(x0, y - 5, sum(w for _, w in W), 5, "#1f3a4d", 0.2)
    x = x0
    for t, w in W:
        s.text(x + 1, y - 2.5, t, 2.2, c="white", bold=True)
        x += w
    y -= 5
    for r in spec.SPEC:
        cells = [textwrap.wrap(str(c), int((w - 2) / (size * 0.53))) for c, (_, w) in zip(r, W)]
        H = max(map(len, cells)) * size * 1.45 + 1.7
        x = x0
        for c, (_, w) in zip(cells, W):
            for k, l in enumerate(c):
                s.text(x + 1, y - 1.9 - k * size * 1.45, l, size)
            x += w
        y -= H
        s.line(x0, y, x0 + sum(w for _, w in W), y, w=0.1, c=GREY)
    s.head(16, y - 7, "DIDESAIN DAN DITANDATANGANI INSINYUR")
    s.text(16, y - 14, "; ".join(spec.ENGINEER[:4]) + ";", 2.2)
    s.text(16, y - 18.5, "; ".join(spec.ENGINEER[4:]) + ".", 2.2)


def services(parts):
    water(parts)
    lighting(parts)
    power(parts)
    signals(parts)
    panel(parts)
    specs(parts)
