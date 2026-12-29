"""Lines and heights that more than one file needs, in metres. x runs along the street, y from the street to the back, 0.00 is the street.

Both halves are the same building, turned over at the border. So a half is described once, by u, the distance from the border: 0 to 6."""

from project import CHOICE

BORDER, WIDTH, DEPTH = 6.0, 12.0, 15.0
GAP = CHOICE["seismic_gap"]
IN, OUT = GAP, BORDER - GAP  # outer faces of a half, at the border and at the neighbour
FRONT, BACK = 3.35, 12.60  # the upper floor, which is what covers the plot
F1, F2 = 0.25, 3.49  # finished floors: 18 steps of 180 mm between them
FINISH = 0.05
SLAB1, SLAB2 = F1 - FINISH, F2 - FINISH  # tops of the concrete
ROOF = 6.64  # top of the roof beams
COL = 0.40
ROWS = {1: round(FRONT + COL / 2, 3), 2: 7.15, 3: round(BACK - COL / 2, 3)}
LINES = {"A": round(GAP + COL / 2, 3), "B": round(BORDER - GAP - COL / 2, 3)}  # A at the border, B at the neighbour
EDGE = 9.40  # the beam behind the stair
STAIR = (2.25, 7.35, 9.27)  # the opening of the stair: from this u to line B, between these y
BALCONY = 2.50  # its front edge stays behind the setback


def x_of(half, u):
    """half: 'L' or 'R'."""
    return BORDER - u if half == "L" else BORDER + u
