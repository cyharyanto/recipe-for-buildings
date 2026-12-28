"""What must hold in the twin house. Each module looks after one concern, and each check names the wishes of brief.json that it serves.

solids      bodies are closed, share space only for a reason, and hang together
halves      the border, the earthquake gap, the seam, the plot
water       falls, levels, rain, what reaches a tap and what reaches the septic unit
doors       they open, leave a way, and hide no switch
rooms       a person gets in, gets by and gets out
safety      what somebody could trip over, climb on or bump into
devices     lights, switches, sockets, circuits
decisions   what the owner decided, and nobody may change in silence
"""

from . import decisions, devices, doors, halves, rooms, safety, solids, water  # noqa: F401 - importing them registers their checks
from .view import read  # noqa: F401
