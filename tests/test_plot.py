"""A value that nobody measured is never mistaken for one that somebody did."""

import json
import pathlib
import shutil
import tempfile

import support
import plot
import standards
from pipeline import Build

SOIL = {"value": 100, "unit": "kPa", "known": "made up for this example, not measured", "superseded_by": "two borings"}
SETBACK = {"value": 2.5, "unit": "m", "known": "told by the owner"}


def test_what_nobody_measured_is_named_with_its_value():
    assert plot.unmeasured({"soil": SOIL, "setback": SETBACK}) == [
        "soil = 100 kPa [OUR OWN GUESS] made up for this example, not measured. Holds until: two borings"
    ]


def test_a_value_that_does_not_say_how_it_is_known_is_refused():
    assert plot.faults({"soil": SOIL}) == []
    assert "soil does not say" in plot.faults({"soil": {"value": 100, "known": "100 is fine"}})[0]
    assert "soil does not say" in plot.faults({"soil": {"value": 100}})[0]


def test_a_guess_says_what_supersedes_it_and_is_told_from_what_was_looked_up():
    alone = {k: v for k, v in SOIL.items() if k != "superseded_by"}
    assert "what supersedes it" in plot.faults({"soil": alone})[0]
    looked_up = SOIL | {"known": "typical for river clay, from a soil atlas"}
    first, second = plot.unmeasured({"clay": looked_up, "soil": SOIL})
    assert "OUR OWN GUESS" in first and "looked up" in second


def test_what_the_recipe_invented_is_marked_as_such():
    data = json.loads(standards.find("indonesia", support.HOUSE).read_text(encoding="utf-8"))
    assert data["without_data"]["soil_pressure"]["known"].startswith("chosen by this recipe")
    del data["without_data"]["soil_pressure"]["source"]
    assert any("without_data soil_pressure has no source" in f for f in standards.faults("indonesia", data))


SAFE = {"soil": {"value": 70, "safer": "lower", "source": "a table"}}


def test_a_guess_that_flatters_the_design_needs_a_reason():
    ((name, line, reason),) = plot.bolder({"soil": SOIL}, SAFE)
    assert name == "soil" and "the safe side is 70" in line and not reason
    ((_, line, reason),) = plot.bolder({"soil": SOIL | {"bolder_because": "the neighbour's test"}}, SAFE)
    assert reason and "the neighbour's test" in line


def test_the_safe_side_and_a_measured_value_pass():
    assert plot.bolder({"soil": SOIL | {"value": 70}}, SAFE) == []
    assert plot.bolder({"soil": SOIL | {"known": "measured by two borings"}}, SAFE) == []


def test_a_build_on_a_bold_guess_stops():
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(support.ROOT / "examples/standards", pathlib.Path(d) / "standards")
        (pathlib.Path(d) / "project.json").write_text(json.dumps({"standard": "indonesia", "plot": {"soil_pressure": SOIL}}), encoding="utf-8")
        support.stops(lambda: plot.look(d), "soil_pressure = 100", "bolder_because")


def test_the_page_that_comes_with_every_file_names_them():
    with tempfile.TemporaryDirectory() as d:
        Build(support.HOUSE, d, []).write_status([], [], [])
        page = (pathlib.Path(d) / "what-was-checked.txt").read_text(encoding="utf-8")
    assert (
        "soil_pressure = 100.0 kPa [OUR OWN GUESS] assumed" in page
        and "soil_pressure_in_an_earthquake" in page
        and "setback" not in page.split("What the owner wants")[0]
    )


support.run(globals())
