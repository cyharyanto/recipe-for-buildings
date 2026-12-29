"""Faults that are planted in the home on purpose. Each has to be noticed by the check that is named with it."""

import numpy as np


def named(parts, start, group=None):
    return [p for p in parts if p["name"].startswith(start) and (group is None or p["group"] == group)]


def move(start, by, group="L"):
    def change(parts):
        found = named(parts, start, group)
        for p in found:
            shift = lambda q: tuple(float(a + b) for a, b in zip(q, by))
            p["outline"], p["holes"] = [shift(q) for q in p["outline"]], [[shift(q) for q in h] for h in p["holes"]]
        return len(found)

    return change


def remove(start, group="L"):
    def change(parts):
        found = named(parts, start, group)
        for p in found:
            parts.remove(p)
        return len(found)

    return change


def raise_end(name, by, group="L"):
    """Lifts one end of a lying pipe"""

    def change(parts):
        found = [p for p in parts if p["name"] == name and p["group"] == group]
        for p in found:
            p["vec"] = (p["vec"][0], p["vec"][1], p["vec"][2] + by)
        return len(found)

    return change


def level_pipe(name, group="L"):
    def change(parts):
        found = [p for p in parts if p["name"] == name and p["group"] == group]
        for p in found:
            p["vec"] = (*p["vec"][:2], 0.0)
        return len(found)

    return change


def flat_floor(parts):
    found = named(parts, "Lantai bawah KM miring dari pintu", "L")
    for p in found:
        z = [q[2] for q in p["outline"]]
        p["outline"] = [(x, y, max(z) if k > min(z) + 0.005 else k) for x, y, k in p["outline"]]
    return len(found)


def paint(start, material, group="L"):
    """It becomes a thing of another material"""

    def change(parts):
        found = named(parts, start, group)
        for p in found:
            p["material"] = material
        return len(found)

    return change


def shallower(start, by, group="L"):
    """Pushes together everything of a thing that lies more than `by` in from its front, along the depth of the house"""

    def change(parts):
        found = named(parts, start, group)
        front = max(max(q[1] for q in p["outline"]) for p in found)
        back = min(min(q[1] for q in p["outline"]) for p in found)
        k = 1 - by / (front - back)
        for p in found:
            squeeze = lambda q: (q[0], back + (q[1] - back) * k, q[2])
            p["outline"], p["holes"] = [squeeze(q) for q in p["outline"]], [[squeeze(q) for q in h] for h in p["holes"]]
            p["vec"] = (p["vec"][0], p["vec"][1] * k, p["vec"][2])
        return len(found)

    return change


def grow(start, box, group="L"):
    """A thing takes the place of a box x0, x1, y0, y1, z0, z1"""

    def change(parts):
        found = named(parts, start, group)
        x0, x1, y0, y1, z0, z1 = box
        for p in found[:1]:
            p["outline"], p["holes"], p["vec"] = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], [], (0, 0, z1 - z0)
        return len(found)

    return change


def cut_pipe(start, where, group="L"):
    """Takes out the pieces of a pipe that lie within a box x0, x1, y0, y1, z0, z1"""

    def change(parts):
        n = 0
        for p in named(parts, start, group):
            q = np.array(p["outline"])
            mid = (np.vstack([q, q + np.array(p["vec"])])).mean(0)
            if (mid > np.array(where[::2])).all() and (mid < np.array(where[1::2])).all():
                parts.remove(p)
                n += 1
        return n

    return change


def open_pipe(parts):
    """A box without one of its walls cannot be told as an outline, so a body is folded to nothing"""
    p = named(parts, "Kolom A1", "L")[0]
    p["vec"] = tuple(np.array(p["vec"]) * 1e-9)
    return 1


FAULTS = [
    ("a pipe to the kitchen sink ends in the air", remove("Pipa air dingin 11"), "What a unit needs arrives there, and what it gives leaves"),
    ("the septic unit is missing", remove("Tangki septik"), "What a unit needs arrives there, and what it gives leaves"),
    ("the bed is pushed against its wall, and one side cannot be reached", move("Tempat tidur belakang", (0, 0.45, 0)), "Bodies share space only for a reason"),
    (
        "a bed stands before the doors of a cupboard",
        move("Tempat tidur belakang", (0.45, 0, 0)),
        "The space that a unit needs is free: to use it, to move it, to look after it",
    ),
    ("a cupboard was moved in the file and not in the design", move("Lemari belakang", (-0.05, 0, 0)), "Every unit stands where its border was drawn"),
    ("the wall under a basin is gone", remove("Dinding depan mobil"), "Something real holds every unit"),
    ("the tank floats above its base", move("Alas tangki air", (0, 0, -0.10)), "Something real holds every unit"),
    ("a table blocks the way to the garden", move("Kulkas", (-1.0, 0, 0)), "People get to everything that they use, while others sit at the table"),
    (
        "after the split a sofa narrows the way for a wheelchair",
        move("Sofa rumah", (-0.75, 0, 0)),
        "With wheels: from the street and the car to bed, bath, kitchen, living room and terrace",
    ),
    ("the sides of a door stand closer", move("P2 lining 2", (0, 0.10, 0)), "Doors on the ground floor let a chair with wheels through"),
    ("the balcony lost its railing", remove("Pagar balkon"), "No child falls more than half a metre from any place where one can walk: today"),
    (
        "the lower flight of the stair is open at its side",
        remove("Tangga baluster 5"),
        "No child falls more than half a metre from any place where one can walk: left after the split",
    ),
    (
        "the guard at the head of the second stair is missing",
        remove("Pagar tangga atas", "R"),
        "No child falls more than half a metre from any place where one can walk: right after the split",
    ),
    ("one step is higher", move("Tangga tread 5", (0, 0, 0.03)), "Steps are equal and not steep, with a landing, and no head meets anything"),
    ("the grate at the street lies 30 mm too low", move("Kisi saluran depan", (0, 0, -0.03)), "The way in is gentle, and no step on it is higher than 20 mm"),
    ("the terrace lies 40 mm lower", move("Teras belakang", (0, 0, -0.04)), "The way in is gentle, and no step on it is higher than 20 mm"),
    ("a waste pipe lies level", level_pipe("Pipa air kotor 2"), "Waste and rain pipes that lie down have a fall"),
    ("a waste pipe runs uphill", raise_end("Pipa air kotor 2", 0.45), "Waste runs downhill all the way to the septic unit"),
    ("a bathroom floor is flat", flat_floor, "The floor of each bath falls to its drain"),
    ("the gutter hangs over the house", move("Talang depan", (0, 1.2, 0)), "Rain leaves: gutters, pipes and the yard carry the worst five minutes"),
    ("the garden was filled up to the floor", move("Taman belakang", (0, 0, 0.12)), "Water outside stays lower than the floor inside"),
    ("the valve of the kitchen is missing", remove("Keran henti dapur"), "Every room with water can be shut off, and every drain keeps a water seal"),
    ("a body has no thickness", open_pipe, "Every body is closed"),
    ("a beam runs through a wall", move("Balok lt 2 as 2", (0, 0, -0.30)), "Bodies share space only for a reason"),
    (
        "the board before the later wardrobe was forgotten",
        remove("Papan penutup lubang lemari", "R"),
        "Floors and ceilings close every room, and no opening is left between two rooms",
    ),
    ("a wall leans over the border", move("Dinding batas bawah", (0.15, 0, 0)), "Each half stays on its side, and leaves the gap that an earthquake needs"),
    ("the upper floor reaches further back", move("Pelat lantai 2", (0, 0.9, 0)), "The home covers no more of the plot than allowed, and keeps the setback"),
    (
        "an opaque roof hangs before the window of the upper back bedroom",
        paint("Kanopi J8", "Steel"),
        "Rooms get light from the sky, also when everything around is built up, or the owner is told",
    ),
    (
        "the washing machine is drawn as deep as one that nobody sells",
        shallower("Mesin cuci", 0.06),
        "Beds, vehicles and machines are drawn no smaller than one that is sold, and what nobody looked up says so",
    ),
    (
        "somebody lays a floor over the family room again",
        grow("Papan nama kayu", (8.25, 11.6, 7.4, 9.2, 3.3, 3.45), "R"),
        "Rooms get light from the sky, also when everything around is built up, or the owner is told",
    ),
    ("the joint above a wall was forgotten", remove("Sela lentur Dinding tetangga atas"), "No daylight comes in between a wall and the frame"),
    ("the insulation is missing", remove("Insulasi"), "Walls and roof keep the heat out"),
    ("the stair of the right half was forgotten", remove("Tangga landing", "R"), "After the split each half is a whole home"),
    ("a pipe crosses the border", move("Pipa air hujan 1", (0.30, 0, 0)), "No pipe, cable or wall is shared after the split"),
    (
        "an opening to the other half stays open",
        remove("Penutup bukaan depan"),
        "The openings between the halves are closed after the split, and nothing that carries is touched",
    ),
    ("a slat of the louvres at the door fell out", remove("J1 louvre 3"), "A shut window keeps out rain, mosquitoes and hands"),
    ("the bars of the bedroom window are fixed for good", remove("J8 release"), "Whoever sleeps can get out in two ways"),
    (
        "the panel for electricity lies behind the open front door",
        move("Panel listrik", (1.13, 0, 0)),
        "A door that stands open covers nothing that has to be opened or switched",
    ),
    ("the alarm hangs under the fan", move("Alarm asap bedroom", (-1.0, 1.1, 0)), "An alarm wakes who sleeps, and no fan blows the smoke away from it"),
    ("the hot pipe in the shower lies bare", remove("Pancuran KM bawah cover"), "Nobody touches a hot pipe under the shower"),
    ("the wash hangs 2.4 m high", move("Jemuran katrol line", (0, 0, 1.2)), "Wash is hung and taken with both feet on a floor, dry and out of the way"),
    ("the plate over the gap is of timber", paint("Panel lantai di atas celah", "Timber", "S"), "The plates over the gap carry people and wheels"),
    (
        "a beam lies where the second stair comes up",
        grow("Papan nama kayu", (8.6, 8.7, 7.5, 9.1, 3.3, 3.45), "R"),
        "The openings between the halves are closed after the split, and nothing that carries is touched",
    ),
    ("the outdoor unit stands before the low railing", move("AC luar kamar depan", (2.0, 0, 0)), "Nothing to climb on stands before a railing"),
    ("the washing machine has no socket", remove("Stopkontak mesin cuci"), "What has a plug has a socket or a switch within reach of its cord"),
    ("the stack has no lid for a rod", remove("Tutup pembersih pipa tegak"), "A rod gets into every upright drain, and a hand to every pipe above a ceiling"),
    (
        "the cover of the pipes stands 180 mm out of the wall",
        move("Tutup pipa di dinding mobil", (0, -0.18, 0)),
        "The car place is 5 m long and free over its whole height",
    ),
    ("there are seven chairs for eight", remove("Meja makan, kursi 8", "R"), "Everybody who lives here sits down to eat at once"),
    ("the lines hang on pulleys that nobody drew", remove("Jemuran katrol pulley"), "What a thing is called, it has: nothing exists in a name only"),
    (
        "the bed takes the place where a wheelchair turns",
        move("Tempat tidur bawah", (0.25, 0, 0)),
        "A chair with wheels turns round in every room below, and leaves it forwards",
    ),
    ("the front door has no high catch", remove("P1 high catch"), "A small child does not get out alone"),
    ("beside the car lies open ground", remove("Jalan masuk"), "One gets out of the car onto firm ground"),
    ("a bedroom at the street has no blind", remove("Tirai J6"), "People who sit or sleep choose who sees them"),
    (
        "the rail beside the toilet is fixed to the board only",
        remove("Papan pipa KM bawah frame 1"),
        "What somebody leans on is held by a wall or by steel, and not by a board",
    ),
    (
        "the valve lies above its door",
        move("Keran henti KM bawah", (0, 0, 0.35)),
        "A valve behind a cover has a door before it, that opens beside whatever stands there",
    ),
    (
        "a shelf hangs too low for the folded wheelchair",
        move("Lemari bawah tangga 1 shelf", (0, 0, -0.30)),
        "A folded wheelchair rolls into a place of its own",
    ),
    ("the washing machine stands on the falling floor", remove("Alas mesin cuci"), "A machine that shakes stands level"),
    ("there is no beam below the posts of the lines", remove("Balok anak BA2"), "A frame that carries the wash does not bend"),
    (
        "the second hatch over the kitchen was left out",
        remove("Pintu plafon dapur 2"),
        "A rod gets into every upright drain, and a hand to every pipe above a ceiling",
    ),
    ("a cable crosses the living room below its ceiling", move("Rak kabel bawah 1", (0, 0, -0.10)), "No pipe and no cable is seen in a room to live in"),
    ("a door has a handle on one side only", remove("P7 handle 1"), "Every door has a handle for a weak hand, and glass is seen before it is met"),
    (
        "the second way out of the yard was forgotten",
        cut_pipe("Pipa air hujan", (2.3, 2.45, 13.9, 14.4, -0.3, 0.3)),
        "Rain and waste run in pipes all the way to where they belong, also when leaves block the first way",
    ),
    (
        "nothing leads out of the septic unit",
        cut_pipe("Pipa air kotor", (5.2, 5.4, 0.1, 0.5, -0.5, -0.2)),
        "Rain and waste run in pipes all the way to where they belong, also when leaves block the first way",
    ),
    (
        "the left half has no stair of its own",
        remove("Tangga landing"),
        "While the second stair is built, everybody still has bed, bath, kitchen and a way out",
    ),
]
