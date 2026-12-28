"""Everything that acts on a part has somebody who answers for it, and the engineer's first look stays answered."""

import support
import actions
import concrete
import frame
from actions import Open, Rule


def design():
    return concrete.design(frame.Model().solve())


D = design()


def broken(rows):
    return [r[0] for r in rows if not r[-1]]


def test_no_part_of_the_house_has_an_action_that_nobody_thought_about():
    assert actions.empty(concrete.answers(D), concrete.PARTS) == []


def test_an_empty_field_is_noticed_and_an_open_one_is_told():
    table = {"beam": {"bending": Rule("by a rule"), "twisting": Open("nobody")}}
    assert actions.empty(table, ["beam", "stair"], ("bending", "shear")) == ["beam: shear", "stair: bending", "stair: shear"]
    assert "?> beam, twisting: nobody" in actions.as_text(table)


def test_hoops_of_a_tie_that_stand_too_far_apart_are_noticed():
    before = concrete.FAM["S"]["s2"]
    try:
        concrete.FAM["S"]["s2"] = 150  # as it was drawn when an engineer first looked at it
        assert broken(concrete.of_ties(D)) == ["18.13.3.2"]
    finally:
        concrete.FAM["S"]["s2"] = before
    assert broken(concrete.of_ties(D)) == []


def test_a_beam_that_twists_without_its_side_bars_is_noticed():
    before = dict(concrete.SIDE)
    try:
        concrete.SIDE.clear()
        assert max(b.get("dcr_T", 0) for b in design()["beams"]) > 1
    finally:
        concrete.SIDE.update(before)
    assert 0 < max(b.get("dcr_T", 0) for b in D["beams"]) <= 1


def test_the_pull_in_the_tie_beams_is_counted():
    ties = [b for b in D["beams"] if b["fam"] == "S"]
    assert max(b["pull"] for b in ties) > 50
    assert all(b["dcr_pull"] > max(b["dcr_top"], b["dcr_bot"]) for b in ties if b["pull"] > 50)


def test_slab_bars_that_stand_too_far_apart_are_noticed():
    before = concrete.SLABS["s"]
    try:
        concrete.SLABS["s"] = 250
        assert "8.7.2.2" in broken(concrete.of_use(D))
    finally:
        concrete.SLABS["s"] = before


support.run(globals())
