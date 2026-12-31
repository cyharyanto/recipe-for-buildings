#!/usr/bin/env python3
"""Sheets of quantities, cost, 50 years, energy, water and carbon (C-01 and on).

  python3 sheets_cost.py MODEL.json OUT.pdf      draws them alone and runs the layout test

Every figure comes from costs.compute() on the given model; the workbook holds the same figures with their formulas.
"""

import json
import pathlib
import sys

import costs
import draw  # the title block of the house, and the least size of a text
import quantities as Q
import sheet

money = lambda v: f"{v:,.0f}"
BOTTOM, TOP = 34, 272  # mm: the tables stand between these, above the title block
# every text is set with draw.BODY at least (draw.new holds that floor), and a cell that is too long wraps instead of being cut
table = lambda s, x, y, cols, rows: draw.wrap_table(s, x, y, cols, rows, size=draw.BODY)
note = lambda s, x, y, lines, width: draw.notes(s, x, y, lines, width, size=draw.BODY)


def sheet_of(no, name):
    return draw.new(f"C-{no:02d}", name, "-", who="costs")


def summary(r):
    s = sheet_of(1, "What it costs to build")
    s.head(14, 278, "From the counted work to the total", "A first estimate, not a quotation. AUD, today's money; GST as named.")
    rows = [(label, money(c), money(lo), money(hi)) for label, c, lo, hi in r["totals"]]
    y = table(s, 14, 268, [("", 110), ("central", 26), ("low", 26), ("high", 26)], rows)
    y = note(s, 14, y - 5, [
        "Low and high take every price at its end at the same time: outer bounds, not a likely spread.",
        f"Quantities are counted on the model; {sum(1 for x in r['lines'] if r['prices']['items'][x[1]][3] == 'assumed')} of {len(r['lines'])} prices are assumed, "
        "the others worked from shop and nursery pages of 30 December 2026. No builder or supplier has priced it.",
    ], 188)  # fmt: skip
    s.head(14, y - 4, "What if", "suggestions for the three dearest groups, not decisions")
    lines = []
    for name, amount, got in costs.whatif(r):
        lines += [f"{name}: {what}: about AUD {money(saved)} less in the total. Lost: {loses}." for what, saved, loses in got] or [
            f"{name}: nothing is offered; it holds the house up or keeps the weather out."
        ]
    y = note(s, 14, y - 14, lines, 188)
    s.head(14, y - 4, "Not in it")
    note(s, 14, y - 11, costs.NOT_IN, 188)
    s.head(214, 278, "What drives it", "the fifteen largest lines, building work")
    big = [(x[2], f"{x[4]:,.0f}", x[3], money(x[8]), r["prices"]["items"][x[1]][3]) for x in sorted(r["lines"], key=lambda x: -x[8])[:15]]
    y = table(s, 214, 268, [("item", 114), ("quantity", 20), ("unit", 11), ("AUD", 24), ("price", 23)], big)
    s.head(214, y - 8, "By group", "building work, before preliminaries and margin")
    works = r["totals"][0][1]
    g = [(n, money(v), f"{v / works:.0%}") for n in costs.FINISH for v in [sum(x[8] for x in r["lines"] if x[0] == n)]]
    table(s, 214, y - 17, [("group", 100), ("AUD", 40), ("share", 24)], g)


def columns_of(no, name, head, sub, cols, rows):
    """A long table in two columns a sheet, over as many sheets as it needs. Returns the number of the next sheet"""
    parts = draw.table_pages(rows, cols, draw.BODY, TOP - BOTTOM)
    for k in range(0, len(parts), 2):
        s = sheet_of(no, f"{name}, {k // 2 + 1}")
        s.head(14, 281, head, sub)
        for i, part in enumerate(parts[k : k + 2]):
            table(s, 14 + i * 198, TOP, cols, part)
        no += 1
    return no


def bill(r, no):
    rows, group = [], None
    for x in r["lines"]:
        if x[0] != group:
            group = x[0]
            rows.append((group.upper(), "", "", "", ""))
        what = x[2] + (f", {r['prices']['pots'][x[1]]}" if x[1] in r["prices"]["pots"] else "")
        rows.append((what, f"{x[4]:,.1f}", x[3], money(x[5]), money(x[8])))
    cols = [("item", 108), ("quantity", 22), ("unit", 11), ("rate", 21), ("AUD", 24)]
    return columns_of(
        no, "Quantities and rates", "Counted on the model", "rate installed (plants: supplied), without GST, with the location factor", cols, rows
    )


def counted(r, no):
    s = sheet_of(no, "The large quantities counted twice")
    s.head(14, 278, "Two ways of counting", "the second way goes back to the design lines and to what the trades asked their pipe drawers for")
    rows = [(Q.ITEMS[i][0], f"{m:,.1f}", f"{o:,.1f}", f"{Q.difference(m, o):+.1%}", Q.ITEMS[i][1], how) for i, m, o, how, tol in r["second"]]
    y = table(s, 14, 268, [("item", 112), ("model", 22), ("other", 22), ("apart", 18), ("unit", 12), ("how the other way counts", 208)], rows)
    by = {x[1]: x for x in r["lines"]}
    s.head(14, y - 8, "Where money buys nothing one would notice", "quality stays; none of these is a cheaper choice")
    note(s, 14, y - 19, [text.format(qty=by[c][4], cost=money(by[c][8])) for c, text in costs.WIDE if c in by], 394)
    return no + 1


def fifty(r, no):
    rows = [
        (what, f"{every}", f"{times}", money(cost), f"{who}; {reach}")
        for what, _, _, _, every, _, times, cost, who, reach in sorted(r["life"], key=lambda x: x[4])
    ]
    cols = [("replaced or renewed", 80), ("years", 13), ("times", 13), ("AUD 50 y", 22), ("who; how it is reached", 62)]
    no = columns_of(no, "Fifty years", "What is replaced, when, by whom", "a house 100 m from the sea; AUD today; intervals assumed", cols, rows)
    s = sheet_of(no, "Fifty years: every year, the total, and reach")
    s.head(14, 278, "Every year")
    rows = [(what, f"{per:g}", money(cost), who, reach) for what, per, each, cost, who, reach in r["routine"]]
    y = table(s, 14, 270, [("what", 164), ("a year", 18), ("AUD 50 y", 28), ("who", 70), ("how it is reached", 112)], rows)
    s.head(14, y - 10, f"Keeping it for {costs.YEARS} years")
    total = [
        ("Replaced and renewed", money(sum(x[7] for x in r["life"]))),
        ("Routine care", money(sum(x[3] for x in r["routine"]))),
        ("Electricity bought less sold", money(r["running"]["electricity"])),
        ("Mains water", money(r["running"]["water"])),
        ("Together", money(r["kept"])),
        ("A year", money(r["kept"] / costs.YEARS)),
    ]
    y2 = table(s, 14, y - 18, [("", 90), ("AUD", 40)], total)
    note(s, 14, y2 - 6, ["Not in it: rates, insurance (large and uncertain on this coast), cyclone damage, changes the family asks for.",
                         "Weekly care of garden, pool and pond is priced as bought in; a family that likes doing it keeps that money."], 180)  # fmt: skip
    s.head(214, y - 10, "Can it be reached")
    note(s, 214, y - 19, [
        "Height above the land below: " + ", ".join(f"{k} up to {v:.1f} m" for k, v in r["heights"].items()) + ".",
        "The roof, its cowls and panels need anchor points fixed to the framing, and hard ground for a mobile scaffold.",
        r["fans"],
        "Water pipes through slabs cannot all be drawn out: joints stay in the manifold cabinets, and a leak has to be findable.",
    ], 190)  # fmt: skip
    return no + 1


def energy_water(r, no):
    e, w, c = r["energy"], r["water"], r["carbon"]
    s = sheet_of(no, "Energy, rain water and carbon")
    s.head(14, 278, "Energy of a year", f"{e['kwp']:.1f} kWp of panels; kWh")
    rows = [(m[0], money(m[4]), money(m[5]), money(m[6]), money(m[7]), money(m[8])) for m in e["months"]]
    rows.append(("year", money(e["sun"]), money(e["house"]), money(e["cars"]), money(e["bought"]), money(e["sold"])))
    cols = [("month", 19), ("sun", 21), ("house", 21), ("cars", 19), ("bought", 22), ("sold", 20)]
    y = table(s, 14, 268, cols, rows)
    y = table(s, 14, y - 8, [("a day, without cooling and cars", 98), ("kWh", 24)], [(k, f"{v:.1f}") for k, v in e["fixed"]])
    note(s, 14, y - 6, [
        f"Cooling {e['cool']:.1f} kWh on a summer day; cars {costs.CARS_KWH:.0f} kWh a day. Monthly balance, {costs.IMPORT_SHARE:.0%} of use passes the grid anyway (assumed)."
    ], 124)  # fmt: skip
    s.head(148, 278, "Rain water, dry season", f"{w['roof']:.0f} m2 of roof into a tank of {costs.WATER['tank'][0]} m3; m3")
    rows = [(m[0], f"{m[2]:.0f}", f"{m[3]:.1f}", f"{m[4]:.1f}", f"{m[6]:.1f}", f"{m[7]:.1f}") for m in w["months"]]
    cols = [("month", 18), ("rain mm", 19), ("in", 17), ("need", 17), ("mains", 19), ("left", 18)]
    y = table(s, 148, 268, cols, rows)
    note(s, 148, y - 6, [
        f"Need {w['need']:.0f} m3 a year (toilets, washing, drip lines), {w['mains']:.0f} m3 of it from the mains.",
        f"Only the porch and {w['share']:.0%} of the front roof are led to the tank; mean rain of Cairns 1991-2020 (Wikipedia).",
    ], 110)  # fmt: skip
    s.head(266, 278, "Carbon", "t CO2e, factors assumed: an order of size")
    top = sorted(c["items"], key=lambda x: -x[3])[:12]
    rows = [(Q.ITEMS[code][0], f"{kg / 1000:.1f}") for code, _, _, kg in top]
    rows += [("all of building", f"{c['build'] / 1000:.0f}"), (f"replacements in {costs.YEARS} years", f"{c['again'] / 1000:.0f}"),
             (f"electricity bought, {costs.YEARS} years, upper", f"{c['grid'] / 1000:.0f}"), ("together", f"{c['total'] / 1000:.0f}")]  # fmt: skip
    y = table(s, 266, 268, [("", 118), ("t", 22)], rows)
    note(s, 266, y - 6, ["Lower without anybody noticing: fly ash or slag in the concrete, which also helps durability by the sea; recycled bar."], 138)


def make(model, results=None):
    r = costs.compute(model)
    r["second"] = Q.second_counts(r["take"], model)
    summary(r)
    no = counted(r, bill(r, 2))
    energy_water(r, fifty(r, no))


if __name__ == "__main__":
    from matplotlib.backends.backend_pdf import PdfPages

    make(json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")))
    faults = [f for s in sheet.SHEETS for f in sheet.layout_faults(s)]
    faults += [
        f"{s.no} text smaller than draw.BODY: {t.get_text()[:40]!r}" for s in sheet.SHEETS for t in s.ax.texts if t.get_fontsize() < draw.BODY * 2.45 - 0.01
    ]
    with PdfPages(sys.argv[2]) as pdf:
        for s in sheet.SHEETS:
            pdf.savefig(s.fig, dpi=draw.DPI)
    print("\n".join(faults[:40]))
    print(f"=> {len(sheet.SHEETS)} sheets, {len(faults)} layout faults")
    sys.exit(bool(faults))
