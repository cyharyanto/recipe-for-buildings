"""Two reinforcing bars cannot share space, and those that only touch are not reported."""

import support  # noqa: F401
import bar_clash


def bar(label, *pts, d=16, closed=False):
    return dict(d=d, pts=[tuple(map(float, p)) for p in pts], closed=closed, kind="beam", label=label, member=label)


def test_bars_that_cross_at_one_height_are_found():
    out = bar_clash.find([bar("x", (0, 0, 0), (2, 0, 0)), bar("y", (1, -1, 0), (1, 1, 0))])
    ((n, deep, _),) = out.values()
    assert n == 1 and abs(deep - 0.016) < 1e-6


def test_bars_that_lie_on_each_other_are_fine():
    assert bar_clash.find([bar("x", (0, 0, 0), (2, 0, 0)), bar("y", (1, -1, 0.016), (1, 1, 0.016))]) == {}


def test_a_hoop_is_followed_all_the_way_round():
    hoop = bar("hoop", (0, 0, 0), (0.2, 0, 0), (0.2, 0.2, 0), (0, 0.2, 0), closed=True)
    assert bar_clash.find([hoop, bar("x", (0, 0.1, -0.1), (0, 0.1, 0.1))])


support.run(globals())
