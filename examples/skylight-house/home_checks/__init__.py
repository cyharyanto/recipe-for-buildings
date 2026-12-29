"""What must hold in this home. One file for each concern; each check names the lines of brief.json that it looks after.

borders   every unit at its border to the rest: what it connects to, the space around it, what holds it, what it keeps away from
walking   people get to everything, also on wheels and while others sit at the table; nobody falls, trips or knocks their head
bodies    solids are closed, share space only for a reason, keep to their side of the border and off the lines of the plot
water     pipes fall, rain leaves, a blocked drain does not reach the floor
rooms     light, air, storage, sizes that can be bought
split     what changes when one home becomes two, and what does not
found     what inspectors found once, asked of the whole home
"""

from . import bodies, borders, found, rooms, split, walking, water  # noqa: F401 - importing them registers their checks
from .view import read  # noqa: F401
