"""Shapes: closed, without skins of no thickness, and components that are copies."""

import json
import pathlib
import tempfile

import numpy as np
import support  # noqa: F401
import read_model
import solids


def model(parts):
    """The parts as a saved .json model, read back."""
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "m.json"
        p.write_text(json.dumps(dict(parts=parts, materials={"Wall": (200, 200, 200, 1)})), encoding="utf-8")
        return read_model.load(str(p))


def test_an_outline_that_doubles_back_is_cleaned():
    square = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    spike = [(0, 0, 0), (1, 0, 0), (1.5, 1e-9, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    assert solids.tidy(spike) == square
    assert solids.tidy(square) == square


def test_a_wall_with_a_window_is_closed_and_has_the_right_volume():
    solids.parts.clear()
    hole = [(1, 0, 1), (2, 0, 1), (2, 0, 2), (1, 0, 2)]
    for outline in (solids.rect_xz(0, 0, 4, 0, 3), solids.rect_xz(0, 0, 4, 0, 3)[::-1]):
        solids.prism("House", "Wall", "04", "Wall", outline, (0, 0.1, 0), [hole])
    found, open_edges, _, _ = model(solids.parts)
    assert open_edges == []
    for s in found:
        assert abs(s[3].volume - (12 - 1) * 0.1) < 1e-9


def test_a_component_turned_over_is_the_mirror_image():
    solids.parts.clear()
    c = solids.define("Test table", [solids.block("top", "Wall", 0, 2, 0, 1, 0.7, 0.75)])
    over = np.diag([-1.0, 1, 1, 1])
    over[0, 3] = 12
    solids.place("A", "Table", "15", c)
    solids.place("B", "Table", "15", c, over)
    a, b = model(solids.parts)[0]
    assert np.allclose(a[3].bounds[:, 0], [0, 2]) and np.allclose(b[3].bounds[:, 0], [10, 12])
    assert abs(a[3].volume - b[3].volume) < 1e-9 and b[3].volume > 0


support.run(globals())
