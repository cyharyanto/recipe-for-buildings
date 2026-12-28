"""The layers of the house, in the order of building. Their numbers are what checks, drawings and room packs choose by."""

SITE, LAND = "01 Existing site", "02 Ground and paving"
FRAME, FROOF = "03 Frame", "03 Frame, roof beams"
WALLS, OPEN = "04 Walls", "05 Doors and windows"
UFLOOR, UWALLS, UOPEN = "06 Upper floor", "07 Upper walls", "08 Upper doors and windows"
ROOF, RAIN, CANOPY = "09 Roof and ceiling", "10 Gutters and rain canopies", "11 Carport canopy"
FIT, UFIT, STAIR = "12 Kitchen and bath", "13 Upper bath", "14 Stair"
FURN, UFURN = "15 Furniture and cars", "16 Upper furniture"
DECK, DECKU = "17 Only until the split, ground floor", "17 Only until the split, upper floor"
FSTAIR, SPLIT, FLASH = "18 Right side after the split", "19 Future split walls", "20 Flashing over the gap"
STORM, WASTE, WATER, WEQ = "30 Storm water", "31 Waste water", "32 Cold and hot water", "33 Water equipment"
LIGHT, SWS, POWER, NET = "34 Lights", "35 Switches and sockets", "36 Power equipment and AC", "37 Network and signals"
SWING, SWINGU = "38 Door swings, ground floor", "38 Door swings, upper floor"
SKIN, SKING, SKINJ = "40 Facade, Japandi example", "41 Facade, garden example", "42 Facade, board over the joint until the split"

TAGS = [value for name, value in list(globals().items()) if name.isupper()]


def numbers(*tags):
    return tuple(dict.fromkeys(tag[:2] for tag in tags))


# What stands there when. The house is tested in both states.
ONLY_TODAY = numbers(FURN, UFURN, DECK, SKINJ)
ONLY_AFTER = numbers(FSTAIR, SPLIT)
FACADE = numbers(SKIN, SKING, SKINJ)
SWINGS = numbers(SWING)
PIPES = numbers(STORM, WASTE, WATER)
DEVICES = numbers(LIGHT, SWS, POWER, NET)
ANY_WALL = numbers(WALLS, UWALLS)
