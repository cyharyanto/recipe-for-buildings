#!/usr/bin/env python3
"""Quantities out of the model, prices, and what the home costs over 50 years.

  python3 quantities.py [OUT.xlsx DESIGN]      prints the sums; writes the workbook, with formulas, when told where

Quantities are measured in the solids and units, not typed. Prices, lives and carbon factors stand in prices.json, each with how it is known.
"""

import collections
import json
import pathlib
import sys

import climate
import house
import layers as ly
import numpy as np
import plan
import read_model
import services
import units
from levels import BACK, FRONT, GAP
from units import AFTER

HERE = pathlib.Path(__file__).resolve().parent
PRICES = json.loads((HERE / "prices.json").read_text(encoding="utf-8"))
YEARS = 50
SPLIT_IN = 20  # the year in which the home is split, for the costs only


def bar_table():
    import bars

    bars.build()
    out = collections.defaultdict(lambda: [0, 0.0])
    for b in bars.bars:
        k = (b["kind"].replace("Sengkang ", "Sengkang "), b["label"], b["d"])
        out[k][0] += 1
        out[k][1] += b["cut"]
    return {k: (n, L, L * k[2] ** 2 * 0.006165) for k, (n, L) in sorted(out.items())}


BY_NAME = [
    (
        "Selubung",
        "selubung",
        lambda v, f: max(f[:2]) * f[2],
    ),  # solids that belong to no unit: how their name begins, the item, and how it is measured in the solid
    ("Atap lembaran", "atap rangka-atap", lambda v, f: v / 0.05),
    ("Dinding ringan", "dinding-ringan", lambda v, f: v / 0.10),
    ("Kaca atap", "kaca-atap", lambda v, f: v / 0.012),
    ("Talang depan", "talang", lambda v, f: f[0]),
    ("Saringan daun", "saringan-daun", lambda v, f: f[0]),
    ("Lis tepi plafon", "plafon", lambda v, f: max(f)),
    ("Angkur atap", "angkur", lambda v, f: 1),
    ("Panel lantai di atas celah", "pelat-celah", lambda v, f: f[0] * f[1]),
    (("Jalan masuk", "Tempat mobil", "Teras", "Lantai mobil", "Lantai teras"), "perkerasan", lambda v, f: f[0] * f[1]),
    (("Tanam", "Taman"), "tanam", lambda v, f: f[0] * f[1]),
    ("Tanah di bawah teras", "urug", lambda v, f: v),
    (("Tepi teras", "Ambang jalan", "Ganjal roda"), "tepi", lambda v, f: f[0]),
    (("Pagar samping", "Dinding halaman", "Pagar batas", "Dinding batas halaman"), "tembok-halaman", lambda v, f: v / min(f[:2])),
    ("Penutup celah", "penutup-celah", lambda v, f: max(f)),
    ("Kanopi", "kanopi", lambda v, f: f[0] * f[1]),
    ("Layar batas balkon", "dinding-ringan", lambda v, f: v / min(f)),
    ("Papan penutup lubang lemari", "partisi", lambda v, f: v / min(f)),
    ("Kisi kayu", "kisi-kayu", lambda v, f: max(f)),
    ("Papan nama kayu", "kisi-kayu", lambda v, f: 3 * max(f)),
    ("Keran henti", "keran", lambda v, f: 1),
    ("Meter air", "sambungan-air", lambda v, f: 1),
    (("Saluran depan", "Saluran balkon"), "saluran-berkisi", lambda v, f: f[0]),
    ("Rak kabel", "rak-kabel", lambda v, f: max(f)),
    ("Selongsong", "selongsong", lambda v, f: max(f)),
    ("Tutup pembersih", "pembersih", lambda v, f: 1),
    ("Sambungan", "sambungan", lambda v, f: 1),
]
PART_OF = {  # solids whose price is inside another item
    "atap": ("Kasau", "Gording", "Tumpuan kasau", "Kisi atap"),
    "kaca-atap": ("Cerobong", "Kisi cahaya", "Rangka kaca atap"),
    "surya": ("Panel surya", "Rel panel surya"),
    "kanopi": ("Rusuk kanopi",),
    "tangga": ("Tangga",),
    "lemari": ("Papan tepi lemari",),
    "pelat-celah": ("Panel atas celah", "Panel sisi celah"),
    "sambungan-air": ("Tutup bak meter",),
    "saluran-berkisi": ("Kisi saluran depan",),
    "kisi-kayu": ("Rel kisi",),
    "pagar": ("Pagar balkon", "Pagar tangga", "Pagar sudut", "Pegangan tepi"),
    "insulasi": ("Insulasi lepas",),
}
UNITS_BY = {  # first words of a component: item and how it is counted
    "Front door": "pintu-masuk",
    "Door": "pintu",
    "Sliding door": "pintu-geser",
    "Glass door": "pintu-kaca",
    "Air grille": "kisi",
    "Toilet": "kloset",
    "Basin": "wastafel",
    "Shower": "pancuran",
    "Grab rail": "pegangan",
    "Fold-down": "pegangan",
    "Floor drain": "saringan",
    "Water heater": "pemanas",
    "Septic": "septik",
    "Water tank": "tangki",
    "Rain tank": "tangki",
    "Pressure pump": "pompa",
    "Inspection": "bak",
    "Rain pit": "bak",
    "Panel, 18": "panel",
    "LED": "lampu",
    "Wall light": "lampu",
    "Ceiling fan": "kipas",
    "Data outlet": "data",
    "Router": "data",
    "Smoke alarm": "alarm",
    "Heat alarm": "alarm",
    "Exhaust": "exhaust",
    "AC outdoor": "ac",
    "AC indoor": "",
    "Child gate": "pagar-anak",
    "Access hatch": "pintu-plafon",
    "Drying lines": "jemuran",
    "Shrub": "tanaman",
    "Climbing plant": "tanaman",
    "Wall fan": "kipas",
    "Small tree": "pohon",
    "Garden bench": "bangku-taman",
    "Call button": "panggil",
    "Chime": "panggil",
    "Safety anchor": "angkur",
    "Hood": "penyedot",
    "Gas cylinder": "kotak-gas",
    "Concrete base": "alas",
    "Cover of steel": "tutup-pipa",
    "Boards above": "tutup-pipa",
    "Shower curtain": "tirai-mandi",
    "Folding shower seat": "pegangan",
    "Letter box": "bel",
    "Escape ladder": "tangga-darurat",
    "Light with a sensor": "lampu",
    "Cupboard before": "tutup-pipa",
    "Board before": "tutup-pipa",
    "Panel before": "tutup-pipa",
    "Stand for": "rangka-ac",
    "Bell": "bel",
    "Electricity meter": "meter-listrik",
    "Socket": "",
    "Switch": "",
    "Isolator": "",  # the last three are counted as points of electricity, and the indoor units with the outdoor ones
}
LOOSE = (
    "Bed",
    "Sofa",
    "Armchair",
    "Low table",
    "Table",
    "Chair",
    "Dining bench",
    "Desk",
    "TV",
    "Fridge",
    "Washing machine",
    "Car",
    "Motorcycle",
    "Two bins",
    "Sideboard",
)  # what a family brings along, and no builder prices


def take():
    """{state: {item: quantity}} for both halves: what is built now, and what the split adds. What has no item stops the run"""
    model = house.build()
    S = read_model.from_data(model).solids
    now, later, lost = collections.Counter(), collections.Counter(), set()
    own = tuple(sorted({u.name for u in units.UNITS}, key=len, reverse=True))
    pipes = tuple(name for name, *_ in services.KINDS.values())
    of_unit = lambda n: any(n == o or n.startswith(o + " ") for o in own)

    def add(state, item, q):
        state[item] += float(q)

    vol = lambda s: s.mesh.volume
    for s in S:
        if s.tag == ly.SITE:
            continue
        to = later if s.tag == ly.AFTER else now
        n = s.name
        flat = np.ptp(s.mesh.vertices, 0)
        if s.tag == ly.FRAME:
            add(to, "beton", vol(s))
        elif n.startswith("Sela lentur"):
            add(to, "sela", max(flat[:2]))
        elif s.tag == ly.WALLS or n.startswith("Penutup bukaan"):
            if s.look["name"].endswith("boards"):
                add(to, "papan-dinding", vol(s) / min(flat[:2]))
            thick = min(flat[:2])
            outer = s.look["name"].startswith("Wall")
            area = vol(s) / thick
            add(to, "dinding-luar" if outer else "partisi", area)
            add(to, "plester", 2 * area)
            add(to, "cat", 2 * area)
        elif s.tag == ly.FLOOR:
            if n.startswith(("Lantai balkon", "Lantai cuci")) or " KM " in n:
                area = flat[0] * flat[1]
                add(to, "ubin-kasar", area)
                add(to, "kedap-air", area * 1.4)
            else:
                add(to, "ubin", vol(s) / flat[2])
        elif n.startswith("Plafon"):
            add(to, "plafon", vol(s) / flat[2])
            add(to, "cat", vol(s) / flat[2])
        elif n.startswith("Insulasi"):
            add(to, "insulasi", vol(s) / flat[2])
        elif n.startswith(("Pagar balkon", "Pagar tangga", "Pagar sudut", "Pegangan tepi")) and n.endswith("handrail"):
            add(to, "pagar", max(flat[:2]))
        elif of_unit(n) or n.startswith(pipes):
            continue
        else:
            rule = next((r for r in BY_NAME if n.startswith(r[0])), None)
            if rule:
                for item in rule[1].split():
                    add(to, item, rule[2](vol(s), flat))
            elif not any(n.startswith(v) for v in PART_OF.values()):
                lost.add(n)
    for u in units.UNITS:
        to = later if u.when == AFTER else now
        c, known = u.kind.comp, False
        item = next((v for k, v in UNITS_BY.items() if c.startswith(k)), None)
        if item:
            add(to, item, 1)
        if c.startswith("Roller blind"):
            add(to, "tirai", u.kind.size[0])
            known = True
        if c.startswith(("Sliding window", "Tall window", "High window")):
            add(to, "jendela", u.kind.size[0] * u.kind.size[2])
            known = True
        if c.startswith(("Kitchen cabinet", "Sink cabinet", "Gas hob")):
            add(to, "dapur", u.kind.size[0])
            known = True
        if c.startswith(("Wardrobe", "Wall cabinet", "Linen", "Shoe bench", "Low cupboard", "Store under", "Garden locker", "Book shelves")):
            add(to, "lemari", u.kind.size[0] * u.kind.size[2])
            known = True
        if item is None and not known and not c.startswith(LOOSE):
            lost.add(c)
        for what, _ in u.kind.ports:
            if what == "power":
                add(to, "titik-listrik", 1)
    if lost:
        raise SystemExit(f"the model has things that no item of the cost answers for: {', '.join(sorted(lost))}")
    for state, k in ((now, 1), (later, 1)):
        add(state, "tangga", k)
    for _, kind, d, pts, when in services.RUNS:
        length = sum(np.linalg.norm(np.subtract(a, b)) for a, b in zip(pts, pts[1:]))
        item = {
            "cold": "pipa-air",
            "hot": "pipa-air",
            "main": "pipa-air",
            "garden": "pipa-air",
            "gas": "pipa-air",
            "condensate": "pipa-air",
            "overflow": "pipa-air",
            "waste": "pipa-kotor",
            "rain": "pipa-hujan",
            "air": "saluran-udara",
        }.get(kind)
        if item:
            add(later if when == AFTER else now, item, length)
    now["besi"] = 2 * sum(kg for *_, kg in bar_table().values())
    # forms: sides and undersides of beams, sides of columns, underside of the floor, sides of raft and ribs
    X, Y, slab = 5.0, 9.05, 2 * ((6 - 2 * GAP) * (BACK - FRONT + 0.85) - 6.3)
    beams = 2 * (2 * Y * (0.30 + 2 * 0.32) + 3 * X * (0.30 + 2 * 0.32) + 5.1 * (0.25 + 0.54) + 2.1 * 0.79 + (2 * Y + 3 * X) * (0.25 + 0.80))
    now["bekisting"] = slab + beams + 2 * 6 * 1.6 * (3.24 + 3.2) + 2 * (2 * (5.9 + 10.45) * 0.2 + 2 * 0.5 * (2 * 10.45 + 5 * 5.1))
    raft = 2 * 5.9 * 10.45
    now["gali"], now["urug"], now["lantai-kerja"] = raft * 0.55, raft * 0.35, raft * 0.05
    now["surya"] = 2 * 4 * 0.44
    later["bongkar"], later["meter"] = 1, 1
    return now, later


NAMES = {
    "gali": "Galian",
    "urug": "Urugan padat di bawah rakit",
    "lantai-kerja": "Lantai kerja 50 mm",
    "beton": "Beton fc' 25 MPa",
    "besi": "Besi tulangan BjTS 420",
    "bekisting": "Bekisting",
    "baja-profil": "Baja profil",
    "dinding-luar": "Dinding bata ringan sisi luar",
    "partisi": "Partisi bata ringan",
    "plester": "Plester dan acian",
    "cat": "Cat",
    "ubin": "Ubin 600 x 600",
    "ubin-kasar": "Ubin kasar",
    "kedap-air": "Lapisan kedap air",
    "plafon": "Plafon",
    "insulasi": "Insulasi wol mineral 100 mm",
    "dinding-ringan": "Dinding ringan di bawah atap",
    "pintu-plafon": "Pintu plafon",
    "pelat-celah": "Pelat lantai di celah gempa",
    "papan-dinding": "Papan motif kayu di dinding masuk",
    "sela": "Sela lentur di atas dinding",
    "atap": "Atap lembaran dengan busa",
    "rangka-atap": "Rangka atap baja",
    "kaca-atap": "Kaca atap berlapis dengan cerobong",
    "talang": "Talang 160 x 140",
    "kanopi": "Kanopi kaca",
    "penutup-celah": "Penutup celah gempa",
    "saringan-daun": "Saringan daun",
    "angkur": "Angkur pengaman",
    "pintu-masuk": "Pintu masuk dua daun",
    "pintu": "Pintu ayun",
    "pintu-geser": "Pintu geser",
    "pintu-kaca": "Pintu kaca",
    "jendela": "Jendela dengan kasa baja",
    "kisi": "Kisi udara di atas pintu",
    "tangga": "Tangga baja dan kayu",
    "pagar": "Pagar balkon dan tangga",
    "pagar-anak": "Pintu anak di tangga",
    "tirai": "Tirai gulung",
    "kisi-kayu": "Kisi kayu",
    "bel": "Kotak surat dan bel",
    "kloset": "Kloset 4,5/3 liter",
    "wastafel": "Wastafel dengan cermin",
    "pancuran": "Pancuran bertermostat",
    "pegangan": "Pegangan dan kursi lipat",
    "saringan": "Saringan lantai",
    "pemanas": "Pemanas air 15 liter",
    "tirai-mandi": "Tirai pancuran",
    "pipa-air": "Pipa air dingin dan panas",
    "pipa-kotor": "Pipa air kotor",
    "pipa-hujan": "Pipa air hujan",
    "bak": "Bak kontrol dan bak hujan",
    "septik": "Tangki septik",
    "tangki": "Tangki air 700 liter",
    "pompa": "Pompa pendorong",
    "keran": "Katup dan keran",
    "pembersih": "Tutup pembersih pipa",
    "sambungan-air": "Sambungan PAM dan meter",
    "selongsong": "Selongsong di bawah rakit",
    "alas": "Alas beton kecil",
    "tutup-pipa": "Tutup dan panel pipa",
    "titik-listrik": "Titik listrik",
    "panel": "Panel 18 modul",
    "lampu": "Lampu",
    "kipas": "Kipas langit-langit dengan lampu",
    "data": "Titik data dan router",
    "alarm": "Alarm asap dan panas",
    "tangga-darurat": "Tangga darurat gulung",
    "exhaust": "Kipas buang",
    "ac": "AC 1/2 PK inverter",
    "surya": "Panel surya",
    "rak-kabel": "Rak kabel",
    "saluran-udara": "Saluran udara",
    "rangka-ac": "Rangka AC",
    "meter-listrik": "Meter listrik",
    "panggil": "Tombol panggil",
    "sambungan": "Sambungan antar unit",
    "dapur": "Kabinet dapur dengan meja",
    "lemari": "Lemari tanam",
    "penyedot": "Penyedot asap",
    "kotak-gas": "Kotak gas",
    "jemuran": "Tali jemuran di atas tangga",
    "jemuran-angkat": "Jemuran angkat",
    "perkerasan": "Perkerasan halaman",
    "tanam": "Tanah dan rumput",
    "tembok-halaman": "Tembok halaman",
    "pagar-depan": "Pagar dan gerbang kayu",
    "tepi": "Tepi dan ambang beton",
    "saluran-berkisi": "Saluran berkisi",
    "selubung": "Selubung kayu tangki dan bak sampah",
    "tanaman": "Tanaman",
    "pohon": "Pohon kecil",
    "bangku-taman": "Bangku taman",
    "bongkar": "Membuka dan menutup saat dipisah",
    "meter": "Meter kedua",
}
GROUPS = [
    ("Tanah dan struktur", ("gali", "urug", "lantai-kerja", "beton", "besi", "bekisting", "baja-profil")),
    (
        "Dinding, lantai, plafon",
        (
            "dinding-luar",
            "partisi",
            "plester",
            "cat",
            "ubin",
            "ubin-kasar",
            "kedap-air",
            "plafon",
            "insulasi",
            "dinding-ringan",
            "pintu-plafon",
            "pelat-celah",
            "papan-dinding",
            "sela",
        ),
    ),
    ("Atap dan hujan", ("atap", "rangka-atap", "kaca-atap", "talang", "kanopi", "penutup-celah", "saringan-daun", "angkur")),
    (
        "Pintu, jendela, tangga",
        ("pintu-masuk", "pintu", "pintu-geser", "pintu-kaca", "jendela", "kisi", "tangga", "pagar", "pagar-anak", "tirai", "kisi-kayu", "bel"),
    ),
    (
        "Air dan kamar mandi",
        (
            "kloset",
            "wastafel",
            "pancuran",
            "pegangan",
            "saringan",
            "pemanas",
            "tirai-mandi",
            "pipa-air",
            "pipa-kotor",
            "pipa-hujan",
            "bak",
            "septik",
            "tangki",
            "pompa",
            "keran",
            "pembersih",
            "sambungan-air",
            "selongsong",
            "alas",
            "tutup-pipa",
        ),
    ),
    (
        "Listrik, udara, surya",
        (
            "titik-listrik",
            "panel",
            "lampu",
            "kipas",
            "data",
            "alarm",
            "tangga-darurat",
            "exhaust",
            "ac",
            "surya",
            "rak-kabel",
            "saluran-udara",
            "rangka-ac",
            "meter-listrik",
            "panggil",
            "sambungan",
        ),
    ),
    ("Dapur dan lemari tanam", ("dapur", "lemari", "penyedot", "kotak-gas", "jemuran")),
    ("Halaman", ("perkerasan", "tanam", "tembok-halaman", "tepi", "saluran-berkisi", "selubung", "tanaman", "pohon", "bangku-taman")),
]
EXTRA = 0.10  # for what a first design does not know yet


def over_years(now, later):
    """Rupiah over 50 years, in the money of today: by group, and the assumptions that move the sum most"""
    P, last = PRICES["items"], PRICES["last"]
    build = sum(now[k] * P[k][0] for k in now) * (1 + EXTRA)
    split = sum(later[k] * P[k][0] for k in later) * (1 + EXTRA)
    renew = sum(now[k] * P[k][0] * last[k][1] * ((YEARS - 1) // last[k][0]) for k in now if k in last)
    od, us, sun, _ = climate.energy()
    R = PRICES["running"]
    own = min(sun * R["used at once"][0], sum(us.values()))
    power = (sum(us.values()) - own) * R["electricity"][0]
    _, w, rain = climate.water()
    water = (w - rain) * climate.G["people"] * 365 / 1000 * R["water"][0]
    care = 0.004 * build + 2 * R["septic"][0] / 3
    ordinary_power = sum(od.values()) * R["electricity"][0]
    return dict(
        build=build, split=split, renew=renew, power=power * YEARS, water=water * YEARS, care=care * YEARS, ordinary_power=ordinary_power * YEARS
    ), dict(power=power, water=water, care=care)


def carbon(now):
    C = PRICES["carbon"]
    return {k: now[k] * v[0] for k, v in C.items() if k != "about" and now.get(k)}


def workbook(path, design):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L
    from project import NOTE, REVISION

    now, later = take()
    wb = Workbook()
    bold, head = Font(name="Arial", bold=True, size=10), PatternFill("solid", fgColor="1F3A4D")
    base, blue = Font(name="Arial", size=10), Font(name="Arial", size=10, color="0000FF")

    def sheet(title, widths, header, note):
        ws = wb.create_sheet(title)
        ws["A1"], ws["A2"], ws["A3"] = title, note, f"Desain {design}, Rev {REVISION}. {NOTE}"
        for c, f in (("A1", Font(name="Arial", bold=True, size=13)), ("A2", base), ("A3", Font(name="Arial", size=9, color="C0281C"))):
            ws[c].font = f
        for i, (w, h) in enumerate(zip(widths, header), 1):
            ws.column_dimensions[L(i)].width = w
            c = ws.cell(5, i, h)
            c.font, c.fill, c.alignment = Font(name="Arial", bold=True, size=10, color="FFFFFF"), head, Alignment(wrap_text=True, vertical="center")
        ws.freeze_panes = "A6"
        return ws

    def row(ws, r, values, formats=(), fonts=None):
        for i, v in enumerate(values, 1):
            c = ws.cell(r, i, v)
            c.font = (fonts or {}).get(i, base)
            if i <= len(formats) and formats[i - 1]:
                c.number_format = formats[i - 1]

    rp, q2 = "#,##0", "#,##0.0"
    hs = sheet("Harga", (18, 16, 16, 90), ("Kode", "Harga (Rp)", "Satuan", "Bagaimana diketahui"), PRICES["about"])
    place = {}
    for r, (k, (p, u, how)) in enumerate(PRICES["items"].items(), 6):
        row(hs, r, (k, p, u, how), (None, rp), {2: blue})
        place[k] = r
    rab = sheet(
        "RAB",
        (18, 34, 14, 16, 16, 20, 10),
        ("Kode", "Pekerjaan", "Volume", "Satuan", "Harga (Rp)", "Jumlah (Rp)", "Bagian"),
        "Rencana anggaran biaya untuk kedua unit seperti dibangun hari ini. Volume diukur dari model",
    )
    r, sums = 6, []
    for name, items in GROUPS:
        row(rab, r, (None, name), fonts={2: bold})
        first = r + 1
        for k in items:
            r += 1
            row(
                rab,
                r,
                (k, NAMES.get(k, k.replace("-", " ").capitalize()), round(now[k], 2), f"=Harga!C{place[k]}", f"=Harga!B{place[k]}", f"=C{r}*E{r}"),
                (None, None, q2, None, rp, rp),
            )
        r += 1
        row(rab, r, (None, "Jumlah " + name, None, None, None, f"=SUM(F{first}:F{r - 1})"), (None, None, None, None, None, rp), {2: bold, 6: bold})
        sums.append(r)
        r += 1
    plus = "+".join(f"F{s}" for s in sums)
    row(rab, r, (None, "Jumlah pekerjaan", None, None, None, f"={plus}"), (None,) * 5 + (rp,), {2: bold, 6: bold})
    row(rab, r + 1, (None, "Hal yang belum diketahui, bagian dari jumlah", EXTRA, None, None, f"=F{r}*C{r + 1}"), (None, None, "0%", None, None, rp), {3: blue})
    row(rab, r + 2, (None, "TOTAL", None, None, None, f"=F{r}+F{r + 1}"), (None,) * 5 + (rp,), {2: bold, 6: bold})
    total, floor = r + 2, 2 * ((6 - 2 * GAP) * (BACK - FRONT) + (6 - 2 * GAP) * (BACK - plan.HOOD) + 2.78 * 0.5)
    row(rab, r + 3, (None, "Luas lantai (m2)", round(floor, 1)), (None, None, q2))
    row(rab, r + 4, (None, "Biaya per m2", None, None, None, f"=F{r + 2}/C{r + 3}"), (None,) * 5 + (rp,), {6: bold})
    for k in range(6, r + 1):
        if rab.cell(k, 6).value:
            rab.cell(k, 7, f"=F{k}/F{total}").number_format = "0.0%"
            rab.cell(k, 7).font = base
    sp = sheet(
        "Pemisahan",
        (18, 40, 14, 16, 16, 20),
        ("Kode", "Pekerjaan", "Volume", "Satuan", "Harga (Rp)", "Jumlah (Rp)"),
        "Yang ditambah ketika satu rumah menjadi dua. Tidak ada bagian struktur yang disentuh",
    )
    r = 5
    for k in sorted(k for k in later if later[k]):
        r += 1
        row(
            sp,
            r,
            (k, NAMES.get(k, k.replace("-", " ").capitalize()), round(later[k], 2), f"=Harga!C{place[k]}", f"=Harga!B{place[k]}", f"=C{r}*E{r}"),
            (None, None, q2, None, rp, rp),
        )
    row(sp, r + 1, (None, "TOTAL dengan hal yang belum diketahui", None, None, None, f"=SUM(F6:F{r})*(1+{EXTRA})"), (None,) * 5 + (rp,), {2: bold, 6: bold})
    split_row = r + 1
    bs = sheet(
        "Besi",
        (28, 18, 12, 12, 16, 14),
        ("Bagian", "Letak", "Diameter (mm)", "Batang", "Panjang (m)", "Berat (kg)"),
        "Daftar tulangan SATU unit, dari model batang demi batang. Unit lain cerminannya. Panjang mengikuti garis sumbu dengan kait, tanpa potongan tekukan",
    )
    table = bar_table()
    for r, ((kind, label, d), (n, length, _)) in enumerate(table.items(), 6):
        row(bs, r, (kind, label, d, n, round(length, 1), f"=E{r}*C{r}*C{r}*0.006165"), (None, None, None, rp, q2, q2))
    end = 5 + len(table)
    row(
        bs,
        end + 1,
        ("JUMLAH satu unit", None, None, f"=SUM(D6:D{end})", f"=SUM(E6:E{end})", f"=SUM(F6:F{end})"),
        (None, None, None, rp, q2, q2),
        {1: bold, 6: bold},
    )
    row(bs, end + 2, ("Kedua unit", None, None, None, None, f"=2*F{end + 1}"), (None,) * 5 + (q2,), {1: bold, 6: bold})
    lc = sheet(
        "Biaya 50 tahun",
        (22, 18, 16, 14, 14, 20),
        ("Bagian", "Harga awal (Rp)", "Bertahan (tahun)", "Bagian harga", "Kali diganti", "Jumlah (Rp)"),
        "Dalam uang hari ini, tanpa bunga dan tanpa kenaikan harga. " + PRICES["last"]["about"],
    )
    r = 5
    where = {rab.cell(k, 1).value: k for k in range(6, total) if rab.cell(k, 1).value}
    for k, v in PRICES["last"].items():
        if k == "about" or not now.get(k):
            continue
        r += 1
        row(lc, r, (k, f"=RAB!F{where[k]}", v[0], v[1], f"=INT(({YEARS}-1)/C{r})", f"=B{r}*D{r}*E{r}"), (None, rp, None, "0%", None, rp), {3: blue, 4: blue})
    a, each = over_years(now, later)
    s = r + 2
    lines = [
        ("Membangun", f"=RAB!F{total}"),
        ("Mengganti yang aus", f"=SUM(F6:F{r})"),
        ("Listrik, setelah panel surya", round(a["power"])),
        ("Air", round(a["water"])),
        ("Merawat: 0,4 % setahun dan sedot septik", round(a["care"])),
        ("Memisah menjadi dua rumah", f"=Pemisahan!F{split_row}"),
    ]
    for i, (t, v) in enumerate(lines):
        row(lc, s + i, (t, None, None, None, None, v), (None,) * 5 + (rp,), {6: base if isinstance(v, str) else blue})
    row(lc, s + 6, (f"JUMLAH {YEARS} TAHUN", None, None, None, None, f"=SUM(F{s}:F{s + 5})"), (None,) * 5 + (rp,), {1: bold, 6: bold})
    row(lc, s + 7, ("Listrik rumah biasa seukuran ini, sebagai pembanding", None, None, None, None, round(a["ordinary_power"])), (None,) * 5 + (rp,), {6: blue})
    en = sheet(
        "Energi dan air",
        (44, 18, 18),
        ("Pemakaian", "Rumah biasa", "Rumah ini"),
        "kWh setahun untuk delapan orang. Jam pakai adalah perkiraan kami; tidak ada yang mengukur",
    )
    od, us, sun, _ = climate.energy()
    for r, k in enumerate(us, 6):
        row(en, r, (k, round(od[k]), round(us[k])), (None, rp, rp))
    r = 5 + len(us)
    row(en, r + 1, ("Jumlah", f"=SUM(B6:B{r})", f"=SUM(C6:C{r})"), (None, rp, rp), {1: bold})
    row(en, r + 2, ("Panel surya 3,5 kW memberi", None, round(sun)), (None, rp, rp))
    b, w, rn = climate.water()
    row(en, r + 4, ("Air, liter per orang per hari", round(b), round(w)), (None, rp, rp))
    row(en, r + 5, ("dari hujan", None, round(rn, 1)), (None, rp, q2))
    ca = sheet("Karbon", (24, 14, 12, 16, 18), ("Bahan", "Jumlah", "Satuan", "Faktor (kg CO2e)", "Jumlah (kg)"), PRICES["carbon"]["about"])
    r = 5
    for k in carbon(now):
        r += 1
        f, u = PRICES["carbon"][k]
        row(ca, r, (k, round(now[k], 1), u, f, f"=B{r}*D{r}"), (None, q2, None, q2, rp), {4: blue})
    row(ca, r + 1, ("JUMLAH", None, None, None, f"=SUM(E6:E{r})"), (None,) * 4 + (rp,), {1: bold})
    row(ca, r + 2, ("per m2 lantai", None, None, None, f"=E{r + 1}/{floor:.1f}"), (None,) * 4 + (rp,), {1: bold})
    del wb["Sheet"]
    wb.move_sheet("RAB", -1)
    wb.properties.title = f"Rumah Skylight, desain {design}"
    wb.save(path)


def report():
    now, later = take()
    a, each = over_years(now, later)
    P = PRICES["items"]
    unknown = {k for k in (*now, *later) if k not in P} | {
        f"{k}, which stands in no group" for k in now if now[k] and not any(k in items for _, items in GROUPS)
    }
    if unknown:
        raise SystemExit(f"no price for {', '.join(sorted(unknown))}")
    floor = 2 * ((6 - 2 * GAP) * (BACK - FRONT) + (6 - 2 * GAP) * (BACK - plan.HOOD) + 2.78 * 0.5)
    m = lambda v: f"Rp {v / 1e6:,.0f} million"
    for name, items in GROUPS:
        print(f"{name:28} {m(sum(now[k] * P[k][0] for k in items))}")
    print(
        f"To build with 10 % for what is not known yet {m(a['build'])}, {a['build'] / floor / 1e6:.1f} million a m2 of {floor:.0f} m2. A rate of a district for 2026 has 6.7 for a small state house; web pages 3.2 to 7"
    )
    print(
        f"Concrete {now['beton']:.1f} m3, {now['beton'] / floor:.2f} a m2; steel {now['besi']:.0f} kg, {now['besi'] / floor:.0f} a m2, {now['besi'] / now['beton']:.0f} a m3"
    )
    print(f"To split {m(a['split'])}")
    print(
        f"Over {YEARS} years: to build {m(a['build'])}, to renew {m(a['renew'])}, electricity {m(a['power'])}, water {m(a['water'])}, care {m(a['care'])}, to split {m(a['split'])}"
    )
    total = sum(v for k, v in a.items() if k != "ordinary_power")
    print(
        f"What moves the sum: all prices 20 % higher adds {m(0.2 * (a['build'] + a['renew'] + a['split']))}; everything lasting a fifth shorter adds about {m(a['renew'] * 0.25)}; electricity at twice the tariff adds {m(a['power'])}"
    )
    c = carbon(now)
    print(
        f"Carbon in the materials {sum(c.values()) / 1000:.0f} t, {sum(c.values()) / floor:.0f} kg a m2; concrete and steel are {(c['beton'] + c['besi']) / sum(c.values()):.0%} of it"
    )
    print(f"=> {m(a['build'])} to build, {m(total)} over {YEARS} years, {m(a['split'])} to split; most prices are assumed")


if __name__ == "__main__":
    report()
    if len(sys.argv) > 2:
        workbook(sys.argv[1], sys.argv[2])
