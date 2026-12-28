"""Heights and widths that more than one file needs. Datum 0.00 is 200 mm below the ground floor. In metres."""

from project import CHOICE

BORDER, WIDTH, DEPTH = 6.0, 12.0, 15.0  # the units meet at BORDER; x along the street, y from the street to the back
GAP = CHOICE["seismic_gap"]
STREET = -0.20
F1, F2 = 0.20, 3.30  # finished floors
C1, C2 = 2.84, 6.07  # undersides of the two ceilings. Ground floor: 2.64 m clear
