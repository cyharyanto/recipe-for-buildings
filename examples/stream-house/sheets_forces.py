"""What a sceptical engineer reads first: the way of wind and weight from the roof to the pile, the moments and shears of the steel frames
upstairs and of the most loaded ground beam with the second solver beside them, and what happens if the assumptions are wrong."""

import numpy as np
import plan as P
from sheets_kit import BLUE, BODY, GREY, INK, RED, Elev, Words, head, new, notes, table, wrapped
from structure import calc
from structure import design as S
from structure import loads as L
from structure import second_solver as second

WALL, ALONG_Y = 35, 33.3  # the chain that is shown: the wall on the left of the parents' wing, at this y


def chain_numbers(r):
    take = calc.takedown()
    w = P.WALLS[WALL - 1]
    length = w.b - w.a
    i = next(k for k, ln in enumerate(take["lines"]) if ln["wall"] == WALL)
    roof = np.sum([e[1:4] for e in take["reactions"][i]], axis=0) / length  # G, Q, W per m of wall
    rafters = [np.array(e[1:4], float) for e in take["reactions"][i]]
    worst = max(rafters, key=lambda f: f[2])
    wall = take["wall"][WALL] / length
    piles = r["piles"]["table"]
    k = min(range(len(piles)), key=lambda n: abs(piles[n]["x"] - S.centre_line(w)) + abs(piles[n]["y"] - ALONG_Y))
    return dict(roof=roof, wall=wall, strap=worst, pile=piles[k], k=k + 1, w=w, take=take)


def way_of_forces(m, r, bars, next_no):
    c = chain_numbers(r)
    members = r["members"]
    find = lambda *words: next(x for x in members if all(t in x["name"] + " " + x["what"] for t in words))
    s = new(next_no(), "The way of the forces, from the roof to the pile", "1:40")
    head(
        s,
        14,
        284,
        "Wind and weight, from the roof sheet to the ground",
        f"One line of it, cut at y = {ALONG_Y} through wall W{WALL}. Forces per metre of wall unless said; down = G + 0.7 Q (working), lift = wind - 0.9 G (ultimate).",
    )
    x = S.centre_line(c["w"])
    v = Elev(s, 22, 46, 40, x - 1.1, x + 1.6, -5.4, 3.4)
    v.cut(m, 1, ALONG_Y)
    s.text(22, 40, f"The pile P{c['k']} goes on to {c['pile']['length']:.0f} m below its beam.")
    G, Q, W = c["roof"]
    wG, wQ, wW = c["wall"]
    strap = c["strap"]
    pile = c["pile"]
    w_ = r["wind"]
    up_pile = pile["W"] - 0.9 * pile["G"]
    levels = [
        (
            2.5,
            "1  Roof sheet and battens",
            f"Wind lifts {w_['uplift']:.2f} kPa in the field, {w_['local']:.2f} at the edges. Own weight {L.V['G_roof']:.2f}, live {L.V['Q_roof']:.2f} kPa.",
            find("battens, field", "bending"),
        ),
        (
            1.7,
            "2  Rafter and strap",
            f"Roof on this wall: down {G + 0.7 * Q:.1f} kN/m, lift {max(W - 0.9 * G, 0):.1f} kN/m. Hardest strap: {strap[2] - 0.9 * strap[0]:.1f} kN.",
            find("strap or bracket"),
        ),
        (1.15, "3  Bond beam, 4 N16", "Takes the straps and spreads them into the filled cores below.", None),
        (
            0.0,
            "4  Block wall, N16 at 400",
            f"With its own weight: down {wG + 0.7 * wQ:.1f} kN/m, lift {max(wW - 0.9 * wG, 0):.1f} kN/m.",
            find("N16 at 400 from beam"),
        ),
        (-1.55, "5  Ground beam 350 x 500", "Gathers the wall and the slab and hands them to the piles under it.", find("ground beam", "bending")),
        (
            -3.6,
            f"6  Pile P{c['k']}",
            f"Down {pile['G'] + 0.7 * pile['Q']:.0f} kN (holds {pile['capacity']:.0f}); lift {max(up_pile, 0):.0f} kN.",
            find("closest to lifting"),
        ),
    ]
    words = Words(s)
    y_text = 250
    for z, title_, text, mem in levels:
        px, py = v.P(x + 0.05, z)
        s.line(px, py, 166, y_text, w=0.18)
        s.circ(px, py, 0.8, fill=RED, w=0.05, c=RED)
        s.text(168, y_text, title_, 3.6, bold=True)
        import textwrap

        yy = y_text - 6
        for line in textwrap.wrap(text, 118):
            s.text(168, yy, line)
            yy -= 4.6
        if mem:
            s.text(
                168,
                yy,
                f"Most used such link anywhere: {mem['demand']:.1f} of {mem['capacity']:.1f} {mem['unit']} = {mem['demand'] / mem['capacity']:.2f}",
                c="#12476e",
            )
            yy -= 4.6
        y_text = yy - 9
    # the arrows: weight goes down, wind pulls up
    for xx, z0, z1, c_, t in ((x - 0.75, 2.6, 1.4, INK, "weight"), (x + 1.3, 1.4, 2.6, RED, "wind lifts"), (x - 0.75, -0.6, -2.0, INK, "to ground")):
        a, b = v.P(xx, z0), v.P(xx, z1)
        s.line(*a, *b, w=0.8, c=c_)
        d = 1 if b[1] < a[1] else -1
        s.poly([b, (b[0] - 2, b[1] + 4 * d), (b[0] + 2, b[1] + 4 * d)], fill=c_, c=c_)
        words.put(a[0], a[1] + 4 * d, t, BODY, force=True, c=c_)
    t = r["totals"]
    notes(
        s,
        168,
        y_text - 2,
        [
            f"All of the home: {t['total_G']:.0f} kN own weight and {t['total_Q']:.0f} kN live load stand on the piles; the wind can lift {t['uplift']:.0f} kN off them (ultimate).",
            f"Check of the takedown: {t['into_piles']:.0f} kN of weight put in at the top, {t['at_piles']:.0f} kN arrives at the piles.",
        ],
        238,
    )
    rows = [
        (x_["name"], x_["what"], f"{x_['demand']:.1f}", f"{x_['capacity']:.1f}", x_["unit"], f"{x_['demand'] / x_['capacity']:.2f}")
        for x_ in members
        if x_["group"] in ("roof", "posts") or "strap" in x_["name"] or "rod" in x_["name"].lower()
    ]
    s = new(next_no(), "Tie-down: every link of the chain", "table")
    head(s, 14, 284, "The chain that holds the roof down, link by link", "Ultimate forces, wind region C with one opening broken. Use above 0.9 in red.")
    wrapped(
        s,
        14,
        268,
        [("link", 196), ("what", 112), ("asked", 24), ("holds", 24), ("unit", 18), ("use", 18)],
        rows,
        colour=lambda t_, v_: RED if t_ == "use" and float(v_) > 0.9 else None,
    )


# ------------------------------------------------------------------ diagrams
def diagram(s, a, b, values, scale, colour, label_ends=True, words=None):
    """The diagram of values [(share along a to b, value)] beside the line a-b on the paper; scale: mm of paper per unit"""
    a, b = np.array(a, float), np.array(b, float)
    u = (b - a) / np.linalg.norm(b - a)
    n = np.array([-u[1], u[0]])
    pts = [a + (b - a) * t + n * val * scale for t, val in values]
    s.pl([tuple(a), *[tuple(p) for p in pts], tuple(b)], w=0.35, c=colour)


def frames_sheet(m, r, next_no):
    u = r["upper"]
    H = u["Fx"] / 2
    ours = calc.ring_frame(H, forces=True)
    theirs = second.ring(H, forces=True)
    s = new(next_no(), "Steel frames upstairs: moment and shear", "1:30")
    head(
        s,
        14,
        284,
        "One of the two steel frames under half of the wind along x",
        f"Load {H:.1f} kN at the top left (ultimate). Red: our stiffness method. Blue: OpenSees, drawn over it. They must lie on each other.",
    )
    k = 1000 / 30
    w, h = calc.FRAME_SPAN * k, calc.FRAME_H * k
    for ox, which, title_ in ((48, "M", "Bending moment, kNm (drawn on the tension side)"), (250, "V", "Shear, kN")):
        oy = 108
        head(s, ox - 25, 250, title_)
        corners = [(ox, oy), (ox + w, oy), (ox + w, oy + h), (ox, oy + h)]
        s.pl(corners, w=0.6, close=True)
        big = max(abs(v) for _, _, f in ours["members"] for v in ((f[2], f[5]) if which == "M" else (f[1], f[4]))) or 1
        sc = 22 / big
        words = Words(s)
        for (i, j, f), (_, _, g) in zip(ours["members"], theirs["members"]):
            for forces_, colour in ((f, RED), (g, BLUE)):
                vals = [(0, -forces_[2]), (1, forces_[5])] if which == "M" else [(0, forces_[1]), (1, forces_[1])]
                diagram(s, corners[i], corners[j], vals, sc, colour)
            a, b = np.array(corners[i], float), np.array(corners[j], float)
            uv = (b - a) / np.linalg.norm(b - a)
            n = np.array([-uv[1], uv[0]])
            for t, ov, tv in ((0.08, -f[2], -g[2]), (0.92, f[5], g[5])) if which == "M" else ((0.5, f[1], g[1]),):
                p = a + (b - a) * t + n * (ov * sc + (4 if ov >= 0 else -4))
                words.put(*p, f"{abs(ov):.1f} | {abs(tv):.1f}", BODY, tries=[(0, 0), (0, 5), (0, -5), (10, 0), (-10, 0), (10, 5), (-10, -5)], force=True)
        s.pl([(ox - 14, oy + h), (ox - 2, oy + h)], w=0.8, c=INK)
        s.poly([(ox, oy + h), (ox - 4, oy + h + 2), (ox - 4, oy + h - 2)], fill=INK)
        s.text(ox - 16, oy + h + 5, f"{H:.1f} kN")
        s.text(ox + w / 2, oy - 29, f"span {calc.FRAME_SPAN:.2f} m, height {calc.FRAME_H:.2f} m. Values: ours | OpenSees", ha="center")
    notes(
        s,
        18,
        52,
        [
            f"Columns and beams RHS 200 x 100 x 9, C350. Largest moment {u['moment']:.1f} kNm against {u['capacity']:.0f} kNm. Sway: ours {ours['drift'] * 1000:.1f} mm, OpenSees {theirs['drift'] * 1000:.1f} mm in the design storm.",
            "The floor joists and roof bear on these beams too; that gravity moment is small beside the capacity and is not drawn.",
        ],
        388,
    )


def span_method(B, loads):
    """Our hand method along one beam: each span by itself, simply supported between piles, an end as a cantilever; [(s, M, V)]"""
    piles = [s for s, _ in B["piles"]]
    marks = sorted({B["a"], *piles, B["b"]})
    out = []
    for a, b in zip(marks, marks[1:]):
        here = [(s - a, f) for s, f in loads if a - 1e-6 <= s < b - 1e-6 or (b == marks[-1] and s >= b - 1e-6)]
        L_ = b - a
        if L_ < 1e-3:
            continue
        for k in range(11):
            x = L_ * k / 10
            if a in piles and b in piles:
                Ra = sum(f * (L_ - min(p, L_)) / L_ for p, f in here)
                out.append((a + x, Ra * x - sum(f * (x - p) for p, f in here if p < x), Ra - sum(f for p, f in here if p < x)))
            elif b in piles:  # cantilever to the left of the first pile
                out.append((a + x, -sum(f * (x - p) for p, f in here if p < x), -sum(f for p, f in here if p < x)))
            else:
                out.append((a + x, -sum(f * (p - x) for p, f in here if p > x), sum(f for p, f in here if p > x)))
    return out


def most_loaded_beam():
    take = calc.takedown()
    _, _, points = calc.pile_loads(take)
    total = {}
    for bi, _, f in points:
        total[bi] = total.get(bi, 0.0) + f[0] + 0.7 * f[1]
    bi = max(total, key=total.get)
    return bi, points


def beam_sheet(m, r, next_no):
    bi, points = most_loaded_beam()
    beams, piles = S.foundation()
    B = beams[bi]
    own = [(s, float(f[0] + 0.7 * f[1])) for j, s, f in points if j == bi]
    hand = span_method(B, own)
    R, _, elements = second.grid(points, beams, piles, forces=True)
    fe = sorted(elements.get(bi, []))
    s = new(next_no(), f"Most loaded ground beam GB{bi + 1}: moment and shear", "1:50")
    head(
        s,
        14,
        284,
        f"Ground beam GB{bi + 1}, the most loaded: {sum(f for _, f in own):.0f} kN, G + 0.7 Q",
        "Red: our method, each span by itself. Blue: OpenSees, the beam continuous in the whole grid on springs.",
    )
    length = B["b"] - B["a"]
    k = min(1000 / 50, 340 / length)
    X = lambda t: 44 + (t - B["a"]) * k
    big_m = max(max(abs(v) for _, v, _ in hand), max(max(abs(q[2]), abs(q[3])) for q in fe))
    big_v = max(max(abs(v) for _, _, v in hand), max(abs(q[4]) for q in fe))
    for base, title_, big, pick_hand, pick_fe in (
        (202, "Bending moment, kNm (drawn below the line = sagging)", big_m, lambda h: -h[1], lambda q: [(q[0], -q[2]), (q[1], -q[3])]),
        (104, "Shear, kN", big_v, lambda h: h[2], lambda q: [(q[0], q[4]), (q[1], q[4])]),
    ):
        head(s, 14, base + 46, title_)
        s.line(X(B["a"]), base, X(B["b"]), base, w=0.8)
        sc = 32 / (big or 1)
        for t, i in B["piles"]:
            s.poly([(X(t), base), (X(t) - 2.2, base - 4), (X(t) + 2.2, base - 4)], fill=GREY)
            s.text(X(t), base - 7, f"P{i + 1}", ha="center", bg=True)
        s.pl([(X(B["a"]), base), *[(X(h[0]), base + pick_hand(h) * sc) for h in hand], (X(B["b"]), base)], w=0.35, c=RED)
        s.pl([(X(t), base + v * sc) for q in fe for t, v in pick_fe(q)], w=0.35, c=BLUE)
        worst_h = max(hand, key=lambda h: abs(pick_hand(h)))
        worst_f = max((p for q in fe for p in pick_fe(q)), key=lambda p: abs(p[1]))
        words = Words(s)
        for x_, v_, c_, label in ((worst_h[0], pick_hand(worst_h), RED, "ours"), (worst_f[0], worst_f[1], BLUE, "OpenSees")):
            words.put(
                X(x_),
                base + v_ * sc + (5 if v_ >= 0 else -5),
                f"{label} {abs(v_):.0f}",
                BODY,
                tries=[(0, 0), (14, 0), (-14, 0), (0, 5), (0, -5)],
                force=True,
                c=c_,
            )
    mem = next(x for x in r["members"] if x["name"].startswith("ground beam") and x["what"] == "bending")
    shear = next(x for x in r["members"] if x["name"].startswith("ground beam") and x["what"] == "shear")
    piles_here = [f"P{i + 1} {r['piles']['table'][i]['G'] + 0.7 * r['piles']['table'][i]['Q']:.0f} | {R[i]:.0f}" for _, i in B["piles"]]
    notes(
        s,
        18,
        44,
        [
            f"Piles under it, kN, ours | OpenSees: {', '.join(piles_here)}.",
            f"The design check takes the worst span of all beams with factored loads: {mem['demand']:.1f} of {mem['capacity']:.1f} kNm and {shear['demand']:.1f} of {shear['capacity']:.1f} kN (4 N16 top and bottom, N10 at 200).",
        ],
        390,
    )


def solver_and_bracing(r, next_no):
    text, ok = second.run()
    s = new(next_no(), "The second solver, and bracing", "table")
    y = head(s, 14, 284, "OpenSees beside our own methods", "Same loads and sizes, a different method: it finds mistakes of method, not of assumption.")
    import textwrap

    for line in text.split("\n"):
        for part in textwrap.wrap(line, 150):
            s.text(18, y - 3, part, bold=part.startswith("=>"))
            y -= 5.2
        y -= 0 if line else 2
    _ = ok
    bracing(s, r, y - 8)


def what_if(r, next_no):
    s = new(next_no(), "What if, and the same plan in Bali", "table")
    head(s, 14, 284, "What if the ground, the water or the wind is other than assumed", "Share of capacity; above 1.00 is not enough.")
    rows = [(x["case"], f"{x['pile_push']:.2f}", f"{x['pile_pull']:.2f}", f"{x['strap']:.1f}", f"{x['drift']:.1f}", x["worst"]) for x in r["whatif"]]
    y = wrapped(s, 14, 268, [("case", 106), ("piles push", 25), ("pull", 18), ("strap kN", 22), ("drift mm", 22), ("most used", 199)], rows)
    y -= 3
    over = [f"{x['case']}: {'; '.join(x['over'])}" for x in r["whatif"] if x["over"]]
    y = notes(s, 18, y - 2, over, 388, numbered=False) if over else y
    b = r["bali"]
    y = head(s, 14, y - 6, "Bali, SDS 0.8 g (SNI 1726); wind to SNI 1727 is far weaker than at Cairns")
    y = notes(
        s,
        18,
        y - 4,
        [
            f"Weight above the ground slab {b['weight_above']:.0f} kN. Base shear {b['V_base']:.0f} kN (Cs {b['Cs_wall']:.2f}, reinforced masonry) against {b['V_cairns_quake']:.0f} kN of earthquake and {b['wind_cairns']:.0f} kN of wind at Cairns.",
            f"Upper storey {b['upper_V']:.0f} kN (Cs {b['Cs_up']:.2f}) against {b['upper_wind_cairns']:.0f} kN of wind here; drift {b['upper_drift']:.0f} mm: frames become moment frames to SNI 7860.",
            "Walls confined or specially reinforced, ductile detailing of beams and piles (SNI 2847), piles checked for liquefaction, no heavy roof tiles.",
        ],
        388,
    )
    rows = [(z["zone"], z["way"], f"{z['V']:.0f}", f"{z['held']:.0f}", "yes" if z["held"] >= z["V"] else "NO") for z in b["zones"]]
    table(s, 14, y - 2, [("part", 110), ("along", 20), ("asked kN", 34), ("held kN", 34), ("enough", 24)], rows, h=5.0)


def bracing(s, r, y):
    y = head(
        s,
        14,
        y,
        "Bracing: what holds the home sideways, part by part",
        "The ceiling and roof act as a stiff plate on the walls; twist goes into the walls of both directions. The upper storey has two steel frames one way, two ply walls the other.",
    )
    rows = [
        (x["zone"], x["way"], f"{x['wind']:.0f}", f"{x['quake']:.0f}", f"{x['held']:.0f}", x["stretches"], x["worst"], f"{x['use']:.2f}", f"{x['drift']:.1f}")
        for x in r["sideways"]
    ]
    wrapped(
        s,
        14,
        y,
        [
            ("part of the home", 72),
            ("along", 17),
            ("wind kN", 24),
            ("quake kN", 26),
            ("walls hold kN", 36),
            ("stretches", 26),
            ("most used wall", 136),
            ("share", 20),
            ("drift mm", 25),
        ],
        rows,
    )


def make(m, r, bars, next_no):
    way_of_forces(m, r, bars, next_no)
    frames_sheet(m, r, next_no)
    beam_sheet(m, r, next_no)
    solver_and_bracing(r, next_no)
    what_if(r, next_no)
