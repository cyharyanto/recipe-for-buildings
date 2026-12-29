"""The layers of the model. Checks, drawings and room packs choose by their number, and the home of today and the two homes after the split
differ only in two of them."""

SITE, LAND = "01 Plot and neighbours", "02 Ground and paving"
FRAME, WALLS, OPEN = "03 Frame and raft", "04 Walls", "05 Doors and windows"
FLOOR, CEIL = "06 Floor finish", "07 Ceilings"
ROOF, RAIN = "09 Roof", "10 Gutters and rain covers"
FIT, STAIR, FURN = "12 Kitchen and bath", "14 Stair", "15 Furniture"
TODAY, AFTER = "17 Only today, one home", "18 Only after the split, two homes"
COVER = "20 Covers over the gap between the halves"
STORM, WASTE, WATER, GEAR = "30 Rain water", "31 Waste water", "32 Cold and hot water", "33 Tanks and pumps"
LIGHT, SWITCH, POWER, NET, AIR = "34 Lights and fans", "35 Switches and sockets", "36 Power", "37 Network and alarms", "38 Air"
SKIN = "40 Facade, one example"

TAGS = [value for name, value in list(globals().items()) if name.isupper()]


def numbers(*tags):
    return tuple(dict.fromkeys(tag[:2] for tag in tags))


ONLY_TODAY, ONLY_AFTER = numbers(TODAY), numbers(AFTER)
