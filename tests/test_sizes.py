"""What has to be bought has a standard size, or says why not."""

import support
import checking
import doors
from sizes import Size, explained, unexplained

WIDTHS = (0.8, 0.9, 1.2)


def test_a_size_outside_the_standard_needs_a_reason():
    odd = Size("bathroom", "width", 1.0, WIDTHS)
    assert unexplained([Size("bedroom", "width", 0.9, WIDTHS), odd]) == ["bathroom, width: 1000 mm, where the standard has 800, 900, 1200"]
    assert unexplained([Size("bathroom", "width", 1.0, WIDTHS, "a wheelchair has to pass")]) == []


def test_a_reason_is_told_and_not_hidden():
    same = [Size(n, "height", 2.15, (2.1,), "shops sell leaves of 2100") for n in ("front", "back")]
    assert explained(same) == ["height 2150 mm at front, back, because shops sell leaves of 2100"]


def house_check():
    _, checks = checking.load(support.HOUSE / "house_checks")
    check = next(c for c in checks if c.name == "doors and windows have standard sizes, or say why not")
    return checking.run_one(check, None)


def test_a_door_of_the_house_that_leaves_the_standard_in_silence_is_noticed():
    """It happened: a pull request made a bathroom door 100 mm wider, and nothing asked whether such a door is sold."""
    assert house_check().passed
    door = doors.BY["Bathroom door"]
    before = door["o"]
    try:
        door["o"] = (before[0], before[1] + 0.10)
        assert any("Bathroom door" in f and "1000 mm" in f for f in house_check().findings)
    finally:
        door["o"] = before


support.run(globals())
