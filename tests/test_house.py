"""The twin house: what is written about it is true, and its calculation stands on the right numbers."""

import re

import support
import checking
import concrete
import frame
import project
from intent import Intent


def test_the_frame_is_sound_and_balances():
    m = frame.Model().solve()
    assert not frame.geometry_faults(m)
    for case in ("D", "L", "Lr"):  # what is put on comes out at the footings
        down = sum(m.loads[case][i, 0] * m.k[i][2] for i in range(len(m.el)))
        if case == "D":
            down += m.colw * (frame.Z[3] - frame.Z[0]) * len(frame.COLS)
        up = sum(m.spring[k][2] * -m.U[case][6 * n + 2] for k, (n, _, _) in m.support.items())
        assert abs(up / down - 1) < 1e-6, (case, up, down)


def test_a_stronger_earthquake_and_weaker_soil_are_noticed():
    before = dict(frame.P)
    try:
        frame.P.update(SDS=1.0, SD1=0.625)
        assert any(not r[-1] for r in concrete.details(frame.Model().solve()))
        frame.P.update(before, QA=75.0)
        assert max(f["dcr_E"] for f in concrete.design(frame.Model().solve())["foot"]) > 1
    finally:
        frame.P.update(before)


def test_what_nobody_measured_says_so():
    for name in ("SDS", "SD1", "soil_pressure"):
        assert "assumed" in project.DATA["plot"][name]["known"]


def test_every_guide_that_is_named_exists():
    refs = support.ROOT / "skills/design-buildings"
    for f in [refs / "SKILL.md", *refs.glob("references/*.md")]:
        for name in re.findall(r"`((?:references|scripts)/[a-z_/-]+\.(?:md|py))`", f.read_text(encoding="utf-8")):
            assert (refs / name).exists(), f"{f.name} names {name}"
    for f in [*support.ROOT.glob("*.md"), *support.HOUSE.glob("*.md")]:
        for link in re.findall(r"\]\((?!http)([^)#]+)", f.read_text(encoding="utf-8")):
            assert (f.parent / link).exists(), f"{f.name} links to {link}"


def test_guides_keep_outcome_mechanism_and_example_apart():
    for f in (support.ROOT / "skills/design-buildings/references").glob("*.md"):
        text = f.read_text(encoding="utf-8")
        assert "never a rule" in text, f"{f.name} does not say how to read it"
        assert "For example:" not in text and "What should hold" not in text, f"{f.name} leaves open whose example it is"
        assert "Example" in text or "example" in text


def test_every_wish_and_decision_has_its_checks_and_every_check_its_wish():
    _, checks = checking.load(support.HOUSE / "house_checks")
    served = {wish for c in checks for wish in c.serves}
    assert Intent.read(support.HOUSE).gaps(served) == []
    assert len({c.name for c in checks}) == len(checks), "two checks have one name"


def test_nobody_is_left_without_somebody_who_looks():
    for line in Intent.read(support.HOUSE).lines:
        assert line.measured or line.inspector or line.engineer, line.id


support.run(globals())
