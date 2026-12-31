#!/usr/bin/env python3
"""What the picture program has to know of the plan, and every solid that can be seen.   python3 places.py OUT.json MODEL.json HOME.pickle"""

import json
import os
import pickle
import sys

import numpy as np

import finish
import plan as P
import planting
import read_model


line = lambda q: [[round(x, 3), round(y, 3)] for x, y in list(q.exterior.coords)[:-1]]
json.dump(
    dict(
        plot=[P.WIDE, P.DEEP],
        land_back=P.land(P.DEEP),
        sea=P.SEA,
        edge=P.EDGE + 0.25,
        car_gate=P.CAR_GATE,
        gate=P.about(P.ARRIVE, P.GATE_WIDE),
        table=P.TABLE,
        rooms=P.ROOMS,
        trail=[list(q) for q in getattr(P, "TRAIL", ())],
        seats=P.SEA_BEDS,
        seat_y=(P.STEPS_END - P.SEAT_DEEP, P.STEPS_END),
        curtains=list(finish.curtain_places()),
        model=os.path.abspath(sys.argv[2]),
        plants=planting.plants(json.load(open(sys.argv[2]))),
        stair=[*P.STAIR[:3], P.STAIR[2] + P.STAIR[3] * P.STAIR[4]],
        court=P.COURT,
        garden=P.GARDEN,
        floors=[P.A, P.M, P.D],
        pools=P.POOLS,
        depths=[P.depths(k) for k in range(len(P.POOLS))],
        falls=[[P.centre(b), b, lv, P.SPILL] for _, b, lv in P.POOLS[:-1]],
        outlines=[line(P.stream(a, b)) for a, b, _ in P.POOLS],
        walls=[
            [*((w.a, w.b, w.lo, w.lo + w.t) if w.way == "x" else (w.lo, w.lo + w.t, w.a, w.b)), w.floor, w.way, [[a, b, s, h] for a, b, s, h, *_ in w.openings]]
            for w in P.WALLS
        ],
    ),
    open(sys.argv[1], "w"),
)
if len(sys.argv) > 3:
    UNSEEN = ("12 Below ground",), ("Conduit", "Data line")  # below the ground, and inside walls
    solids = [
        (name, tag, look["name"], np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.int32))
        for _, name, tag, mesh, look in read_model.load(sys.argv[2])[0]
        if tag not in UNSEEN[0]
        and look["name"] not in UNSEEN[1]
        # what is cast inside a wall ends flush with its face: two faces in one place are drawn black
        and not (tag.startswith("13") and look["name"] in ("Concrete", "Grout") and ", wall " in name)
    ]
    with open(sys.argv[3], "wb") as file:
        pickle.dump(solids, file)
    print(len(solids), "solids for the pictures")
