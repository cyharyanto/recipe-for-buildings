"""Quantities: structure from bars.py, architecture from the solids of the house. Writes the Excel workbook with live formulas."""

import math
import bars, coord, frame as fr
from project import REVISION
from shapely.geometry import Polygon


def area(p):
    """Face area of a prism, holes out, and its thickness."""
    v = p["vec"]
    ax = max(range(3), key=lambda i: abs(v[i]))
    k = [i for i in range(3) if i != ax]
    P = lambda r: [(q[k[0]], q[k[1]]) for q in r]
    return Polygon(P(p["outline"]), [P(h) for h in p["holes"]]).area, abs(v[ax])


def volume(p):
    a, _ = area(p)
    return a * max(abs(c) for c in p["vec"])


def architecture(parts):
    """Quantities of ONE unit (left) as it stands after the split, measured from the solids. Returns rows and the openings."""
    A = [p for p in parts if p["group"].startswith("Unit A") and p["tag"][:2] not in ("15", "16", "17", "19", "40", "41", "42")]
    pick = lambda f: [p for p in A if f(p["name"])]
    rows = []
    w = {}
    for p in A:
        n = p["name"]
        if p["tag"][:2] not in ("04", "07") or n.startswith(("Lining", "Yard", "Plinth", "Panel")) or "render" in n or "rail" in n or "screen" in n:
            continue
        b = coord.bb(p)
        th = min(b[1] - b[0], b[3] - b[2])
        w["Dinding luar dan batas t=15 cm" if th > 0.12 else "Dinding dalam t=10 cm"] = (
            w.get("Dinding luar dan batas t=15 cm" if th > 0.12 else "Dinding dalam t=10 cm", 0) + volume(p) / th
        )
    for k, v in sorted(w.items()):
        rows.append((k, "m2", v, "bata ringan, satu sisi; lubang, kolom, dan balok sudah dikurangi"))
    rows.append(
        ("Dinding pagar halaman", "m2", sum(volume(p) / 0.10 for p in pick(lambda n: n in ("Yard side wall", "Yard back wall"))), "struktur didesain insinyur")
    )
    roof = sum(area(p)[0] for p in pick(lambda n: n.startswith("Roof,"))) / math.cos(math.radians(25))
    flat_ = lambda f: sum(area(p)[0] for p in pick(f))
    rows += [
        ("Penutup atap genteng, 25 derajat", "m2", roof, "luas miring; insulasi pantul di bawahnya"),
        ("Rangka atap baja ringan", "m2", roof, "desain rangka oleh pemasok"),
        (
            "Plafon lantai 1 dan 2",
            "m2",
            flat_(lambda n: n.startswith(("Ground floor ceiling", "Ceiling")) and "hatch" not in n),
            "datar; lubang pemeriksaan 500 x 500: 4 bh",
        ),
        ("Insulasi atap 75 mm", "m2", flat_(lambda n: n.startswith("Roof insulation")), "di atas plafon lantai 2"),
        (
            "Lantai keramik dalam rumah",
            "m2",
            flat_(lambda n: n.startswith(("Floor slab", "Upper floor finish")) and "bathroom" not in n),
            "termasuk tapak dinding",
        ),
        (
            "Lantai kamar mandi, anti licin + membran",
            "m2",
            flat_(lambda n: n.endswith("bathroom") and "loor" in n),
            "membran naik ke dinding dihitung terpisah",
        ),
        (
            "Lantai balkon + membran",
            "m2",
            sum((coord.bb(p)[1] - coord.bb(p)[0]) * (coord.bb(p)[3] - coord.bb(p)[2]) for p in pick(lambda n: "balcony finish" in n)),
            "miring 1,5%",
        ),
        ("Railing balkon", "m", sum(coord.bb(p)[1] - coord.bb(p)[0] for p in pick(lambda n: n.endswith("balcony rail"))), "tinggi 1,0 m; didesain insinyur"),
        ("Talang 125 x 110", "m", sum(coord.bb(p)[1] - coord.bb(p)[0] for p in pick(lambda n: n.startswith("Gutter") and " end " not in n)), "miring 0,5%"),
        (
            "Flashing celah gempa",
            "m",
            sum(max(coord.bb(p)[3] - coord.bb(p)[2], coord.bb(p)[5] - coord.bb(p)[4]) for p in pick(lambda n: n.startswith("Flashing"))),
            "satu sisi tiap unit",
        ),
        (
            "Kanopi carport",
            "m2",
            sum((coord.bb(p)[1] - coord.bb(p)[0]) * (coord.bb(p)[3] - coord.bb(p)[2]) for p in pick(lambda n: n.startswith("Canopy sheet"))),
            "didesain insinyur",
        ),
        ("Kanopi hujan di atas jendela dan pintu balkon", "bh", 2, "2100 x 600 dan 2240 x 550"),
        ("Jendela atap bermotor 600 x 600", "bh", 1, "dengan sensor hujan"),
        ("Perkerasan carport dan halaman", "m2", 15.0 + 5.9 * 2.4, "miring 2%"),
    ]
    rows += [
        (t, "set", 1, c)
        for t, c in (
            ("Tangga 17 anak tangga dengan pegangan menerus", "kiri; kanan dipasang saat pemisahan"),
            ("Tangki air 500 L dan pompa", "dengan pelampung, luapan, kuras"),
            ("Septik biofilter 1 m3", "tutup di muka tanah"),
            ("Bak cuci, perangkap lemak, dan keran dapur", "kanan saat pemisahan"),
        )
    ]
    rows += [
        (t, "bh", n, c)
        for t, n, c in (
            ("Kloset duduk + semprotan", 2, "saluran buang 305 mm"),
            ("Wastafel 500 x 420 + keran", 2, ""),
            ("Set pancuran + sekat kaca tempered", 2, ""),
            ("Saringan lantai", 2, "dengan leher angsa"),
            ("Tutup lubang pembersih", len({p["name"] for p in pick(lambda n: n.startswith("Rodding cover"))}), "yang di ujung jalan dengan katup balik"),
        )
    ]
    import doors

    op = [(f"Pintu {d['label'].replace('Pintu ', '')} ({d['kind']})", d["o"][1] - d["o"][0], d["top"] - d["z"]) for d in doors.DOORS if "As" in d["use"]] + [
        (f"{k[6]}: {n}", k[2] - k[1], k[4] - k[3]) for n, k in doors.WINDOWS.items()
    ]
    return rows, op


def installations():
    """Pipes by system and size, and every electrical and network point, of one unit."""
    import services as mep

    N = dict(
        cold="Pipa air dingin",
        hot="Pipa air panas",
        soil="Pipa air kotor",
        waste="Pipa air bekas",
        vent="Pipa ven",
        storm="Pipa air hujan",
        spout="Pipa luapan",
        ac="Pipa AC, sepasang + insulasi",
        cond="Pipa air AC",
        duct="Pipa kabel kosong",
        air="Saluran udara keluar",
    )
    q = {}
    for p in mep.PIPES:
        k = (N[p["sys"]], round(p["d"] * 1000))
        q[k] = q.get(k, 0) + sum(math.dist(a, b) for a, b in zip(p["pts"], p["pts"][1:]))
    rows = [(f"{n} D{d}", "m", v, "panjang sumbu dari model; sambungan belum dihitung") for (n, d), v in sorted(q.items())]
    K = {
        "downlight": "Lampu tanam 7 W",
        "wall light": "Lampu dinding",
        "outdoor": "Lampu carport IP55",
        "night light": "Lampu malam bersensor",
        "ceiling fan": "Kipas langit-langit datar 1200",
        "switch": "Kotak sakelar",
        "socket": "Stop kontak ganda bertanah",
        "ac": "Titik AC",
        "heater": "Pemanas air 15 L",
        "heater 30 L": "Pemanas air 30 L",
        "fan": "Kipas isap 150 m3/jam",
        "panel": "Panel 16 modul + 2 RCCB 30 mA",
        "meter": "Papan kWh meter",
        "ev": "Titik cadangan mobil listrik",
        "netbox": "Kotak jaringan 400 x 500",
        "data": "Titik data Cat6 2 port",
        "wifi": "Titik akses Wi-Fi PoE",
        "camera": "Kamera PoE",
        "bell": "Bel video PoE",
        "smoke": "Detektor asap/panas saling terhubung",
    }
    c = {}
    for d in mep.DEV:
        c[d["kind"]] = c.get(d["kind"], 0) + 1
    rows += [(K[k], "bh", n, "") for k, n in c.items()]
    net = next(d for d in mep.DEV if d["kind"] == "netbox")
    mdp = next(d for d in mep.DEV if d["kind"] == "panel")
    far = lambda a, b: sum(abs(a[k] - b[k]) for k in "xyz")
    rows.append(
        (
            "Kabel Cat6 ke tiap titik",
            "m",
            sum((2 if d["kind"] == "data" else 1) * (far(d, net) + 1.5) for d in mep.DEV if d["circuit"] == "Cat6" and d["kind"] != "netbox"),
            "jalur siku + 1,5 m; perkiraan",
        )
    )
    for sq in (1.5, 2.5, 4.0):
        cs = {k[0] for k in mep.CIRCUITS if k[3] == sq}
        rows.append(
            (
                f"Kabel NYM 3 x {str(sq).replace('.', ',')} mm2",
                "m",
                sum(far(d, mdp) * 0.55 + 1.0 for d in mep.DEV if d["circuit"] in cs),
                "perkiraan kasar; diukur ulang instalatir",
            )
        )
    return rows


def structure(sched):
    q = bars.concrete()
    ex = sum((bx + 0.4) * (by + 0.4) * 0.95 for bx, by in fr.FOOT.values())
    lean = sum((bx + 0.1) * (by + 0.1) * 0.05 for bx, by in fr.FOOT.values())
    return q, ex, lean


NAMES = {"Front bedroom door": "Pintu K. tidur depan lt 1", "Bathroom door": "Pintu K. mandi lt 1", "Front door": "Pintu utama", "Back door": "Pintu dapur"}


def workbook(path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter as L

    bars.build()
    sched = bars.schedule(bars.bars)
    q, ex, lean = structure(sched)
    arch, op = architecture(coord.house())
    wb = Workbook()
    F = "Arial"
    H = PatternFill("solid", fgColor="1F3A4D")
    thin = Side(style="thin", color="BBBBBB")
    Font(name=F, size=10, color="0000FF")
    blk = Font(name=F, size=10)
    Font(name=F, size=10, color="008000")

    def sheet(name, title, note, head, widths):
        ws = wb.create_sheet(name)
        ws["A1"] = title
        ws.oddHeader.center.text = "DRAF UNTUK REVIEW - BUKAN UNTUK PELAKSANAAN - belum diperiksa insinyur"
        ws["A1"] = title + "  |  DRAF, BUKAN UNTUK PELAKSANAAN"
        ws["A1"].font = Font(name=F, size=14, bold=True)
        ws["A2"] = note
        ws["A2"].font = Font(name=F, size=9, italic=True)
        for i, (h, w) in enumerate(zip(head, widths), 1):
            c = ws.cell(4, i, h)
            c.font = Font(name=F, size=10, bold=True, color="FFFFFF")
            c.fill = H
            c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.column_dimensions[L(i)].width = w
        ws.freeze_panes = "A5"
        return ws

    def put(ws, r, vals, fmt=None, bold=False):
        for i, v in enumerate(vals, 1):
            c = ws.cell(r, i, v)
            f = isinstance(v, str) and v.startswith("=")
            c.font = Font(name=F, size=10, bold=bold, color="008000" if f and "!" in v else "000000" if f or isinstance(v, str) else "0000FF")
            c.border = Border(bottom=thin)
            if (fmt or {}).get(i):
                c.number_format = fmt[i]

    wb.remove(wb.active)
    st = f"DRAF REV {REVISION} - untuk review dan perkiraan pengadaan, bukan untuk pelaksanaan. Hitam = rumus, biru = angka dari model, hijau = tautan antar lembar."
    s0 = sheet(
        "Rekap",
        "REKAP MATERIAL (BOM) - BANGUNAN DASAR, RUMAH KEMBAR 2 x (6 x 15 m)",
        st,
        ["Uraian", "Satuan", "1 unit", "Cadangan", "1 unit + cadangan", "2 unit + cadangan", "Dasar"],
        [46, 9, 13, 11, 18, 18, 58],
    )
    s1 = sheet(
        "BBS",
        "DAFTAR POTONG TULANGAN - 1 UNIT (KIRI)",
        "Panjang potong = garis sumbu + kait; potongan tekukan belum dikurangi (sedikit aman). Unit kanan = cermin, jumlah sama.",
        ["Kode", "Pemakaian", "Elemen", "D (mm)", "Bentuk: panjang tiap sisi (mm)", "Jumlah", "Panjang potong (m)", "Total (m)", "kg/m", "Berat (kg)"],
        [8, 24, 26, 8, 40, 9, 12, 11, 9, 11],
    )
    s2 = sheet(
        "Beton",
        "VOLUME BETON DAN BEKISTING - 1 UNIT",
        "Volume bersih: balok berhenti di muka kolom dan di bawah pelat.",
        ["Elemen", "Beton fc' 25 MPa (m3)", "Bekisting (m2)"],
        [30, 22, 18],
    )
    s3 = sheet(
        "Arsitektur",
        "KUANTITAS ARSITEKTUR - 1 UNIT",
        f"Diukur dari model Rev {REVISION}, unit kiri seperti setelah pemisahan.",
        ["Uraian", "Satuan", "Jumlah", "Catatan"],
        [48, 9, 12, 62],
    )
    s6 = sheet(
        "Instalasi",
        "PIPA, LISTRIK, DAN JARINGAN - 1 UNIT",
        "Dari services.py, sumber yang sama dengan gambar M dan E.",
        ["Uraian", "Satuan", "Jumlah", "Catatan"],
        [52, 9, 12, 62],
    )
    inst = installations()
    s4 = sheet(
        "Pintu-Jendela",
        "DAFTAR PINTU DAN JENDELA - 1 UNIT",
        "Nama mengikuti model SketchUp.",
        ["Nama di model", "Lebar (m)", "Tinggi (m)", "Jumlah", "Luas (m2)"],
        [44, 12, 12, 10, 12],
    )
    r = 5
    for x in sched:
        put(
            s1,
            r,
            [
                x["mark"],
                x["kind"],
                x["label"],
                x["d"],
                " - ".join(f"{v * 1000:.0f}" for v in x["seg"]) + (" (tertutup)" if x["closed"] else ""),
                x["n"],
                round(x["cut"], 3),
                f"=F{r}*G{r}",
                f"=7850*PI()*(D{r}/1000)^2/4",
                f"=H{r}*I{r}",
            ],
            {7: "0.00", 8: "#,##0.0", 9: "0.000", 10: "#,##0.0"},
        )
        r += 1
    e1 = r - 1
    put(s1, r, ["Total", "", "", "", "", f"=SUM(F5:F{e1})", "", f"=SUM(H5:H{e1})", "", f"=SUM(J5:J{e1})"], {8: "#,##0.0", 10: "#,##0.0"}, True)
    r = 5
    for k, v in q.items():
        put(s2, r, [k, round(v["vol"], 3), round(v["form"], 2)], {2: "0.00", 3: "0.0"})
        r += 1
    e2 = r - 1
    put(s2, r, ["Total", f"=SUM(B5:B{e2})", f"=SUM(C5:C{e2})"], {2: "0.00", 3: "0.0"}, True)
    r = 5
    for a in arch:
        put(s3, r, [a[0], a[1], round(a[2], 2), a[3]], {3: "#,##0.0"})
        r += 1
    r = 5
    for a in inst:
        put(s6, r, [a[0], a[1], round(a[2], 1), a[3]], {3: "#,##0.0"})
        r += 1
    r = 5
    for n, w, h in op:
        put(s4, r, [n, round(w, 2), round(h, 2), 1, f"=B{r}*C{r}*D{r}"], {2: "0.00", 3: "0.00", 5: "0.00"})
        r += 1
    put(s4, r, ["Total", "", "", f"=SUM(D5:D{r - 1})", f"=SUM(E5:E{r - 1})"], {5: "0.00"}, True)
    r = 5
    fm = {3: "#,##0.0", 4: "0%", 5: "#,##0.0", 6: "#,##0.0"}

    def row(u, sat, val, w, base):
        nonlocal r
        put(s0, r, [u, sat, val, w, f"=C{r}*(1+D{r})", f"=2*E{r}", base], fm)
        r += 1

    row("Beton ready mix fc' 25 MPa (setara K-300)", "m3", f"=Beton!B{e2 + 1}", 0.05, "Cadangan 5% (asumsi)")
    row("Beton lantai kerja t=50 mm", "m3", round(lean, 3), 0.10, "Di bawah fondasi; cadangan 10% (asumsi)")
    for d in (16, 13, 10):
        row(f"Besi ulir D{d}, BjTS 420B - berat terpasang", "kg", f"=SUMIF(BBS!D5:D{e1},{d},BBS!J5:J{e1})", 0, "Dari BBS")
        row(f"   beli: batang D{d} panjang 12 m", "batang", bars.stock(sched, d), 0, "Dari optimasi potongan 12 m; sisa potongan sudah termasuk")
    row("Kawat bendrat", "kg", f"=0.015*SUM(BBS!J5:J{e1})", 0, "15 kg per ton besi (asumsi)")
    row("Bekisting (luas kontak)", "m2", f"=Beton!C{e2 + 1}", 0, "Belum memperhitungkan pemakaian ulang")
    row("Galian fondasi", "m3", round(ex, 2), 0, "Kedalaman 0,95 m, ruang kerja 0,2 m tiap sisi; sloof belum termasuk")
    for i, a in enumerate(arch):
        row(a[0], a[1], f"=Arsitektur!C{5 + i}", 0 if a[1] in ("bh", "set") else 0.05, "Lembar Arsitektur; cadangan 5% (asumsi)")
    for i, a in enumerate(inst):
        row(a[0], a[1], f"=Instalasi!C{5 + i}", 0 if a[1] == "bh" else 0.10, "Lembar Instalasi; cadangan 10% (asumsi)")
    r += 1
    for t in (
        "Hanya bangunan dasar (base building). Fasad dan detail desain dicatat di lembar 'Permintaan pelanggan' dan belum masuk jumlah di atas.",
        "Belum termasuk: kolom praktis dan balok latei, sambungan pipa dan klem, cat, perekat, keramik dinding, dapur, perabot, unit AC, tenaga kerja, harga.",
        "Tangga kedua (unit kanan), dinding pemisah, dan dek kayu dihitung terpisah saat pemisahan.",
        f"Berlaku untuk asumsi SDS = {fr.P['SDS']:.2f}, daya dukung tanah izin {fr.P['QA']:.0f} kPa, fc' {fr.P['FC']:.0f} MPa. Berubah jika data tanah atau lokasi berbeda.",
    ):
        s0.cell(r, 1, t).font = Font(name=F, size=9, italic=True)
        r += 1
    s5 = sheet(
        "Permintaan pelanggan",
        "PERMINTAAN PELANGGAN (CUSTOMER REQUESTS)",
        "Bangunan dasar tidak berubah tanpa catatan di sini. Isi sel kuning. Baris contoh boleh dihapus.",
        [
            "No.",
            "Tanggal",
            "Bagian (fasad, lantai, dapur, ...)",
            "Permintaan",
            "Menambah beban, lubang, atau menggeser struktur? (ya/tidak)",
            "Diperiksa insinyur (nama, tanggal)",
            "Status",
        ],
        [6, 13, 30, 60, 34, 30, 16],
    )
    put(
        s5,
        6,
        [
            "ide",
            "28-12-2026",
            "Pintu masuk",
            "Pintu utama lewat R. depan, supaya tidak lewat di samping mobil. Kehilangan satu kamar bawah setelah pemisahan.",
            "tidak",
            "",
            "belum diminta",
        ],
    )
    put(s5, 5, ["contoh", "28-12-2026", "Fasad depan", "Contoh: kisi-kisi kayu di depan jendela kamar lantai 2", "ya", "", "dibahas"])
    for q in range(7, 36):
        for i in range(1, 8):
            c = s5.cell(q, i)
            c.fill = PatternFill("solid", fgColor="FFF9D6")
            c.border = Border(bottom=thin)
            c.font = blk
    import specification as spec

    s7 = sheet(
        "Spesifikasi",
        "HASIL YANG HARUS TERPENUHI",
        "Hasil dan ujinya mengikat; caranya hanya contoh. Sumber sama dengan gambar P-01.",
        ["Kode", "Bagian", "Yang harus terpenuhi", "Contoh cara", "Cara menguji"],
        [8, 28, 52, 62, 52],
    )
    for k, q in enumerate(spec.SPEC, 5):
        put(s7, k, list(q))
        for i in range(1, 6):
            s7.cell(k, i).alignment = Alignment(wrap_text=True, vertical="top")
    for ws in wb:
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(path)


if __name__ == "__main__":
    import sys

    workbook(sys.argv[1])
    print("ok")
