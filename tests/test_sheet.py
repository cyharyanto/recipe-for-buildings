"""The layout test sees what a person would see on the paper."""

import support  # noqa: F401
import sheet


def faults(draw):
    s = sheet.Sheet("T-01", "Test", "1 : 100")
    draw(s)
    return sheet.layout_faults(s)


def test_a_tidy_sheet_passes():
    def tidy(s):
        s.head(20, 270, "PLAN")
        sheet.View(s, 60, 80, 100).dim([0, 3, 7], 70)
        s.table(200, 250, [("What", 40), ("How much", 30)], [("Wall", "3 m2")])

    assert faults(tidy) == []


def test_each_kind_of_collision_is_named():
    assert any("outside" in f for f in faults(lambda s: s.line(100, 100, 419, 100)))
    assert any("overlap" in f for f in faults(lambda s: (s.text(100, 100, "KITCHEN"), s.text(103, 100, "BATH"))))
    assert any("through label" in f for f in faults(lambda s: (s.text(100, 100, "KITCHEN"), s.line(90, 100.8, 140, 100.8))))


support.run(globals())
