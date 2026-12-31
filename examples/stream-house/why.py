"""Who, what, when, where, why, how, and what if: for every single thing in the home, and no list decides which things are asked.
Why is it here? Why is it not there instead?

    why.py MODEL.json ...                  every thing without a reason, and every reason that is not true in the model
    why.py MODEL.json --planted            does it notice a thing that nobody needs, a socket that serves nothing ...?
    why.py MODEL.json --ask "Socket 020"   the answer for one thing, as somebody would give it who points at it
    why.py MODEL.json --at 11.2,15.0,-0.2  the same for whatever stands there
    why.py MODEL.json --what-if storm      everything that says what it does then; without a word: all the questions of why/what-if.json
    why.py --things LIST.json              the same question for what only the pictures bring

The reasons stand in why/*.json, one file for each trade, each an entry for a kind of thing:
    thing    what it is called, as a pattern for the whole name; (\\d+) in it can be used again as \\1
    for      what it serves: "wish:easy-to-walk" (a wish of brief.json), or "part:Door \\1" (another thing, which has its own reason).
             Every chain has to end at a wish. A rule of a country is no end: the rule protects somebody, and that is the wish
    why      who would miss it if it were gone
    shape    why it has this shape and size, and not another
    who      for whom it is there, and who looks after it            )
    when     the hour, the season or the occasion on which it counts  } asked of whatever somebody has chosen; what follows from another
    how      how one uses it, or how it does its work and is kept     ) thing has these from there
    what_if  {word: what happens then, and what the design does about it}: the words and their questions stand in why/what-if.json. Whatever somebody
             has chosen answers at least one of them: the one that worries most. "Nothing happens" is an answer when it is true
    here     why it stands at this place
    instead  [[another place, why not there]]: needed for whatever somebody has chosen. What follows from another thing has no choice
    by       "owner", "rule", "consequence" (it follows from the thing it serves), "design" (somebody chose it; no more than an example)
    true     what can be measured of "here", one or more of
             {"touches": PATTERN}, {"within": metres, "of": PATTERN}, {"clear": metres, "of": PATTERN}, {"height": [low, high]} above the floor of
             its room or the ground, {"in": PATTERN of rooms}, {"joins": [PATTERN, PATTERN]} for a run of pieces NAME.1, NAME.2 ...
"""

import collections
import glob
import json
import os
import re
import sys

import dry
import numpy as np
import plan as P
from held import Solids

HERE = os.path.dirname(os.path.abspath(__file__))
WISHES = {w["id"]: w for w in json.load(open(os.path.join(HERE, "brief.json")))["wishes"]}
WISHES |= {w["id"]: w for w in json.load(open(os.path.join(HERE, "brief.json")))["decided"]}
QUESTIONS = json.load(open(os.path.join(HERE, "why", "what-if.json")))
SHAPES = [(re.compile(q["things"]), q["shape"]) for q in json.load(open(os.path.join(HERE, "why", "shapes.json")))]  # what a whole kind of things shares
TOUCH = 0.006  # metres
NEEDS_CHOICE = ("design", "owner")


def reasons():
    """[entry], each with its file, as the trades wrote them"""
    out = []
    for path in sorted(set(glob.glob(os.path.join(HERE, "why", "*.json"))) - {os.path.join(HERE, "why", n) for n in ("what-if.json", "shapes.json")}):
        for k, e in enumerate(json.load(open(path))):
            out.append(dict(e, home=f"{os.path.basename(path)} {k + 1}", match=re.compile(e["thing"])))
    return out


def in_a_power_cut(every):
    """[(home, what is wrong)]: what a lamp or an outlet says that it does without the grid has to be what its circuit does. The answers had been
    copied from thing to thing, and a pump that runs on the battery said that it stops"""
    dry.circuits()
    out = []
    for e in every:
        codes = [c for c in dry.CIRCUITS if f"[{c}]" in e["thing"].replace("\\", "")]
        says = e.get("what_if", {}).get("power-out", "")
        backed = [dry.CIRCUITS[c]["essential"] for c in codes]
        if codes and says.startswith(("Off", "It is off")) and all(backed):
            out.append((e["home"], f"{e['thing']}: says that it is off in a power cut, and circuit {', '.join(codes)} is on the battery"))
        if codes and says.startswith(("On the battery", "It is on the battery")) and not all(backed):
            out.append((e["home"], f"{e['thing']}: says that the battery feeds it, and circuit {', '.join(codes)} is not on the battery"))
    return out


class Things:
    """The whole things of a model: name, layer, box"""

    def __init__(s, data):
        solids = Solids(data)
        parts = collections.defaultdict(list)
        for i, n in enumerate(solids.piece):
            parts[n].append(i)
        s.names = list(parts)
        s.index = {n: k for k, n in enumerate(s.names)}
        s.layer = [solids.tags[parts[n][0]] for n in s.names]
        s.lo = np.array([solids.lo[parts[n]].min(0) for n in s.names])
        s.hi = np.array([solids.hi[parts[n]].max(0) for n in s.names])
        s.found = {}

    def called(s, pattern):
        if pattern not in s.found:
            p = re.compile(pattern)
            s.found[pattern] = np.array([k for k, n in enumerate(s.names) if p.fullmatch(n)], int)
        return s.found[pattern]

    def nearest(s, k, among):
        """(distance between the boxes, which one)"""
        among = among[among != k]
        if not len(among):
            return np.inf, None
        d = np.linalg.norm(np.maximum(0, np.maximum(s.lo[among] - s.hi[k], s.lo[k] - s.hi[among])), axis=1)
        return float(d.min()), int(among[d.argmin()])

    def room(s, k):
        mid = (s.lo[k] + s.hi[k]) / 2
        for more in (0.0, 0.12):  # what is let into a wall belongs to the room before it
            for name, (x0, x1, y0, y1, floor) in P.ROOMS.items():
                if x0 - more <= mid[0] <= x1 + more and y0 - more <= mid[1] <= y1 + more and floor - 0.4 <= mid[2] <= floor + 3.2:
                    return name, floor
        return "outside", P.land(mid[1])


def own(pattern, hit):
    """The pattern with what the name of the thing gave: Door \\1 for Handle of door 7 becomes Door 7"""
    for k, g in enumerate(hit.groups(), 1):
        pattern = pattern.replace(f"\\{k}", re.escape(g or ""))
    return pattern


def elsewhere(e, hit):
    """Why a thing that follows from another one cannot stand somewhere else: what is measured of its place says it"""
    out, name = [], lambda q: re.sub(r"\\(.)", r"\1", own(q, hit)).replace("[.]d+", "").replace("|", " or ")
    for claim in e.get("true", []):
        if "touches" in claim:
            out.append(f"It has to touch {name(claim['touches'])}")
        elif "within" in claim:
            out.append(f"It has to stay within {claim['within'] * 1000:.0f} mm of {name(claim['of'])}")
        elif "clear" in claim:
            out.append(f"It has to stay {claim['clear']} m clear of {name(claim['of'])}")
        elif "height" in claim:
            out.append(f"It has to begin {claim['height'][0]} to {claim['height'][1]} m above the floor")
        elif "in" in claim:
            out.append(f"It belongs in {name(claim['in'])}")
        elif "joins" in claim:
            out.append(f"It has to reach {' and '.join(map(name, claim['joins']))}")
    return out


def untrue(t, k, e, hit):
    """What the reason claims of the place, and the model does not show"""
    bad = []
    for claim in e.get("true", []):
        of = t.called(own(claim["of"], hit)) if "of" in claim else None
        if "touches" in claim:
            d, _ = t.nearest(k, t.called(own(claim["touches"], hit)))
            if d > TOUCH:
                bad.append(f"does not touch {claim['touches']}" + ("" if np.isinf(d) else f": {d * 1000:.0f} mm away"))
        elif "within" in claim:
            d, _ = t.nearest(k, of)
            if d > claim["within"]:
                bad.append(f"is not within {claim['within']} m of {claim['of']}" + ("" if np.isinf(d) else f": {d:.2f} m"))
        elif "clear" in claim:
            d, n = t.nearest(k, of)
            if d < claim["clear"]:
                bad.append(f"is only {d:.2f} m from {t.names[n]}, and should be {claim['clear']} m clear")
        elif "height" in claim:
            up = t.lo[k][2] - t.room(k)[1]
            if not claim["height"][0] - 0.005 <= up <= claim["height"][1] + 0.005:
                bad.append(f"begins {up:.2f} m above the floor, not {claim['height'][0]} to {claim['height'][1]}")
        elif "in" in claim:
            if not re.fullmatch(claim["in"], t.room(k)[0]):
                bad.append(f"stands in {t.room(k)[0]}, not in {claim['in']}")
        elif "joins" in claim:
            run = t.called(re.escape(re.sub(r"[.]\d+$", "", t.names[k])) + r"[.]\d+")
            for end in claim["joins"]:
                goal = t.called(own(end, hit))
                if not len(goal) or min(t.nearest(i, goal)[0] for i in run) > 0.05:
                    bad.append(f"the run does not reach {end}")
        else:
            bad.append(f"nobody can measure {claim}")
    return bad


def ask(t):
    """{name: (entry, what is wrong)}, and what no entry covers, two entries cover, or no thing needs"""
    every, answers, faults, used = reasons(), {}, [], collections.Counter()
    for k, n in enumerate(t.names):
        fits = [(e, h) for e in every if (h := e["match"].fullmatch(n))]
        if len(fits) != 1:
            faults.append((n, "nobody says why it is there" if not fits else "has two reasons: " + ", ".join(e["home"] for e, _ in fits)))
            continue
        e, hit = fits[0]
        used[e["home"]] += 1
        e = dict(e, place=elsewhere(e, hit))
        if not e.get("shape"):
            e["shape"] = next((shape for things, shape in SHAPES if things.fullmatch(n)), "")
        if not e["shape"]:
            faults.append((n, "nobody says why it has this shape"))
        if not (e.get("instead") or e["place"]):
            faults.append((n, "nobody says why it does not stand somewhere else"))
        targets = []
        for goal in e["for"]:
            kind, _, name = goal.partition(":")
            if kind == "wish":
                targets.append(goal)
                if name not in WISHES:
                    faults.append((n, f"serves the wish {name}, which nobody has"))
            else:
                found = t.called(own(name, hit))
                if not len(found):
                    faults.append((n, f"serves {own(name, hit)}, and there is no such thing"))
                targets += [t.names[t.nearest(k, found)[1]]] if len(found[found != k]) else []
        answers[n] = (e, targets)
        faults += [(n, b) for b in untrue(t, k, e, hit)]
    # every chain has to end at a wish
    good = {n for n, (_, to) in answers.items() if any(x.startswith("wish:") for x in to)}
    while True:
        more = {n for n, (_, to) in answers.items() if n not in good and any(x in good for x in to)}
        if not more:
            break
        good |= more
    faults += [(n, "leads to no wish of anybody") for n in answers if n not in good]
    for e in every:
        for word in ("why", "here"):
            if len(e.get(word, "")) < 12:
                faults.append((e["home"], f"{e['thing']}: says nothing under {word!r}"))
        if e.get("by") in NEEDS_CHOICE and not e.get("instead"):
            faults.append((e["home"], f"{e['thing']}: somebody chose this place, and no other place was weighed"))
        if e.get("by") in NEEDS_CHOICE:
            silent = [w for w in ("shape", "who", "when", "how", "what_if") if not e.get(w)]
            if silent:
                faults.append((e["home"], f"{e['thing']}: says nothing about {', '.join(silent)}"))
        for word in e.get("what_if", {}):
            if word not in QUESTIONS:
                faults.append((e["home"], f"{e['thing']}: answers {word!r}, and nobody asks that"))
        if e.get("by") not in ("owner", "rule", "consequence", "design"):
            faults.append((e["home"], f"{e['thing']}: nobody says who decided it"))
        if e.get("by") == "consequence" and not e.get("true"):
            faults.append((e["home"], f"{e['thing']}: follows from another thing, and nothing of that is measured"))
    faults += in_a_power_cut(every)
    said = {w for e in every if used[e["home"]] for w in e.get("what_if", {})}
    faults += [("what-if.json", f"{QUESTIONS[w]['asks']} Nothing in this home answers") for w in QUESTIONS if w not in said]
    unused = [(e["home"], f"{e['thing']}: a reason, and no such thing in this model") for e in every if not used[e["home"]]]
    return answers, faults, unused


def tell(t, answers, k):
    n = t.names[k]
    mid, (room, floor) = (t.lo[k] + t.hi[k]) / 2, t.room(k)
    print(f"\n{n}\n  at {mid.round(2).tolist()}, {room}, begins {t.lo[k][2] - floor:.2f} m above the floor")
    if n not in answers:
        print("  Nobody says why it is there.")
        return
    e, to = answers[n]
    print(f"  Why is it here?        {e['why']}\n  Why at this place?     {e['here']}")
    for word, asks in (("shape", "Why this shape?"), ("who", "For whom?"), ("when", "When does it count?"), ("how", "How does it work?")):
        if e.get(word):
            print(f"  {asks:22} {e[word]}")
    for place, no in e.get("instead", []):
        print(f"  Why not {place}?  {no}")
    for so in [] if e.get("instead") else e["place"]:
        print(f"  Why not elsewhere?     {so}")
    for word, answer in e.get("what_if", {}).items():
        print(f"  {QUESTIONS.get(word, {}).get('asks', word)}  {answer}")
    print(f"  Who decided?           {e['by']}")
    chain, seen = to, {n}
    while chain:
        step = next((x for x in chain if x.startswith("wish:")), chain[0])
        if step.startswith("wish:"):
            w = WISHES.get(step[5:], {})
            print(f"  -> {step[5:]}: {w.get('said', '?')}")
            break
        print(f"  -> {step}: {answers[step][0]['why'] if step in answers else '?'}")
        chain = [] if step in seen else answers.get(step, (0, []))[1]
        seen.add(step)


kind = lambda n: re.sub(r"\{[^}]*\}|\[[^\]]*\]|[-+]?\d[\d.,]*", "#", n)


def told(faults, most=60):
    groups = collections.defaultdict(list)
    for n, what in faults:
        groups[kind(n), re.sub(r"\d+(\.\d+)?", "#", what)].append((n, what))
    for (_, _), v in sorted(groups.items(), key=lambda q: -len(q[1]))[:most]:
        print(f"{len(v):5} x {v[0][0]}: {v[0][1]}")
    if len(groups) > most:
        print(f"      and {len(groups) - most} more kinds")


def planted(data):
    """A gnome that nobody asked for, a socket far from what it serves, and a cooktop that promises to work in a power cut"""
    gnome = dict(data["parts"][0], name="Gnome beside the pond", tag="09 Things")
    more = dict(data, parts=[*data["parts"], gnome])
    ok = any(n == "Gnome beside the pond" for n, _ in ask(Things(more))[1])
    print("noticed" if ok else "MISSED ", "a gnome that nobody asked for")
    t = Things(data)
    before = {q for q in ask(t)[1]}
    k = next((k for k, n in enumerate(t.names) if n.startswith("Socket ")), None)
    if k is not None:
        t.lo[k], t.hi[k] = t.lo[k] + 3.0, t.hi[k] + 3.0
        far = any(n == t.names[k] and (n, b) not in before for n, b in ask(t)[1])
        print("noticed" if far else "MISSED ", "a socket three metres from what it serves")
        ok &= far
    kept, SHAPES[:] = SHAPES[:], []
    plain = any("why it has this shape" in b for _, b in ask(Things(data))[1])
    SHAPES[:] = kept
    print("noticed" if plain else "MISSED ", "a pipe whose shape nobody explains")
    told_ = [dict(e, what_if=dict(e["what_if"], **{"power-out": "On the battery."})) for e in reasons() if "[CK1]" in e["thing"].replace("\\", "")]
    wrong = bool(told_) and bool(in_a_power_cut(told_))
    print("noticed" if wrong else "MISSED ", "a cooktop that says it runs on the battery")
    return ok and wrong and plain


if __name__ == "__main__":
    args, ok = sys.argv[1:], True
    if "--things" in args:
        t = Things.__new__(Things)
        rows = json.load(open(args[args.index("--things") + 1]))  # [[name, low corner, high corner]]
        t.names, t.lo, t.hi = [r[0] for r in rows], np.array([r[1] for r in rows], float), np.array([r[2] for r in rows], float)
        t.layer, t.found, t.index = ["picture"] * len(rows), {}, {r[0]: k for k, r in enumerate(rows)}
        _, faults, unused = ask(t)
        faults = [f for f in faults if f[0] in t.index]
        unused = [u for u in unused if u[0].startswith("pictures.json")]
        told(faults + unused)
        print(
            f"=> {len(rows)} things that only the pictures bring, {len({n for n, _ in faults})} without a reason that holds; {len(unused)} reasons without a thing"
        )
        sys.exit(bool(faults or unused))
    find = next((args[args.index(w) + 1] for w in ("--ask", "--at") if w in args), None)
    idle = None  # a reason is idle only when no use of the home has the thing
    for path in [a for a in args if a.endswith(".json") and a != find]:
        data = json.load(open(path))
        t = Things(data)
        answers, faults, unused = ask(t)
        if "--ask" in args:
            for k in [k for k, n in enumerate(t.names) if find.lower() in n.lower()][:5]:
                tell(t, answers, k)
        elif "--at" in args:
            at = np.array([float(v) for v in find.split(",")])
            d = np.linalg.norm(np.maximum(0, np.maximum(t.lo - at, at - t.hi)), axis=1) + 1e-3 * np.prod(t.hi - t.lo, axis=1)
            for k in np.argsort(d)[:3]:
                tell(t, answers, k)
        elif "--what-if" in args:
            words = [w for w in args if w in QUESTIONS] or list(QUESTIONS)
            for w in words:
                print(f"\n{QUESTIONS[w]['asks']}  ({QUESTIONS[w]['who']})")
                lines = collections.defaultdict(list)
                for n, (e, _) in answers.items():
                    if w in e.get("what_if", {}):
                        lines[e["what_if"][w]].append(n)
                for answer, names in lines.items():
                    print(f"  {names[0]}{f' and {len(names) - 1} more' if len(names) > 1 else ''}: {answer}")
                if not lines:
                    print("  nobody has thought about it yet")
        elif "--planted" in args:
            ok &= planted(data)
        else:
            print(f"=> {os.path.basename(path)}: {len(t.names)} things, {len({n for n, _ in faults})} without a reason that holds")
            told(faults)
            ok &= not faults
            # what only the pictures bring is in no model: the pictures program lists it, and --things asks for it
            unused = {u for u in unused if not u[0].startswith("pictures.json")}
            idle = unused if idle is None else idle & unused
    if idle:
        print(f"=> {len(idle)} reasons without a thing in any of these models")
        told(sorted(idle))
        ok = False
    sys.exit(not ok)
