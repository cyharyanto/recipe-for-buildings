"""The house for the drawings and quantities. Clashes with the frame are tested by house_checks.py on the saved file."""


def house():
    """The solids of the current house, Rev C."""
    import house as h

    return h.build()["parts"]


def bb(p):
    pts = p["outline"] + [[a + b for a, b in zip(q, p["vec"])] for q in p["outline"]]
    return [f(q[i] for q in pts) for i in range(3) for f in (min, max)]
