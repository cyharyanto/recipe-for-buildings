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


def test_a_written_model_has_a_line_for_each_thing_and_loses_nothing():
    solids.parts.clear()
    for n in range(3):
        solids.box("House", f"Dinding {n} é", "04", "Wall", n, n + 0.1, 0, 1 / 3, 0, 3)
    whole = dict(note="A draft", parts=solids.parts, instances=[], materials={"Wall": (200, 200, 200, 1)})
    with tempfile.TemporaryDirectory() as d:
        file = pathlib.Path(d) / "m.json"
        solids.write(file, whole)
        text = file.read_text(encoding="utf-8")
        assert len(read_model.load(str(file))[0]) == 3
        assert json.loads(file.read_text(encoding="cp1252")) == json.loads(text)  # as the SketchUp writer reads it on Windows
    assert json.loads(text) == json.loads(json.dumps(whole)) and "é" in json.loads(text)["parts"][0]["name"]
    assert [line.count('"outline"') for line in text.splitlines() if "outline" in line] == [1, 1, 1]
    assert len(text.splitlines()) == 10  # the brackets, the four fields, the end of the list, and a line for each wall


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


def test_a_name_stands_for_one_shape():
    solids.COMP.clear()
    piece = lambda high, wide=0.7: solids.define("Piece 120 x 70", [solids.block("body", "Oak", 0, 1.2, 0, wide, 0, high)])
    piece(0.4)
    assert piece(0.4, 0.7 + 1e-9) == "Piece 120 x 70", "the same shape again, and a rounding error is no other shape"
    try:
        piece(0.8)
    except ValueError as e:
        assert "Piece 120 x 70" in str(e)
    else:
        raise AssertionError("the higher piece was lost, because the low one had its name")
    finally:
        solids.COMP.clear()


support.run(globals())
