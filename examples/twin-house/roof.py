"""The shape of the roof, and the first set of materials."""

import math
from solids import prism

SETBACK, BACK, TOP, ROOF = 2.5, 12.5, 6.1, "05 Roof and ceiling"  # front and back faces of the house, underside at the front wall
S = math.tan(math.radians(25))
RY = (SETBACK + BACK) / 2
under = lambda y: TOP + (min(y, 2 * RY - y) - SETBACK) * S  # underside of the roof at y
SKY = (0.9, 1.5, 6.7, 7.3)  # skylight over the bathroom: x0, x1, y0, y1


def roof_slope(g, name, x0, x1, ya, yb, holes=()):
    at = lambda x, y: (x, y, under(y))
    ring = lambda a, b, c, e: [at(a, c), at(b, c), at(b, e), at(a, e)]
    prism(g, name, ROOF, "Roof tile", ring(x0, x1, ya, yb), (0, 0, 0.14), [ring(*h) for h in holes])


MATERIALS = {  # name: (r, g, b, opacity)
    "Open ground": (214, 209, 196, 1),
    "Garden": (139, 163, 106, 1),
    "Concrete": (168, 168, 164, 1),
    "Paving": (190, 184, 174, 1),
    "Floor tile": (226, 218, 203, 1),
    "Wall white": (244, 241, 234, 1),
    "Structure grey": (128, 132, 136, 1),
    "Roof tile": (150, 82, 62, 1),
    "Canopy": (92, 98, 104, 1),
    "Timber": (164, 118, 76, 1),
    "Frame dark": (62, 66, 70, 1),
    "Glass": (150, 196, 214, 0.4),
    "Fittings": (250, 250, 250, 1),
    "Fabric": (112, 134, 150, 1),
    "Car": (96, 108, 122, 1),
    "Future split wall": (232, 142, 70, 1),
}
