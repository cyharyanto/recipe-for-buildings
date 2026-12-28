"""Every number of a country says where it comes from, and a wrong family of codes stops the calculation."""

import copy
import json

import support
import standards

FOLDER = support.ROOT / "examples/standards"
INDONESIA = FOLDER / "indonesia.json"


def test_every_standard_file_is_sound():
    files = list(FOLDER.glob("*.json"))
    assert files
    for f in files:
        assert standards.faults(f.stem, json.loads(f.read_text(encoding="utf-8"))) == []


def test_a_number_without_a_source_is_refused():
    data = json.loads(INDONESIA.read_text(encoding="utf-8"))
    broken = copy.deepcopy(data)
    del broken["values"]["seismic.drift_limit"]["clause"]
    assert any("seismic.drift_limit has no clause" in x for x in standards.faults("x", broken))


def test_nobody_claims_to_have_read_what_was_not_at_hand():
    data = json.loads(INDONESIA.read_text(encoding="utf-8"))
    data["values"]["load.floor"]["known"] = "read"
    assert any("nobody had the text" in x for x in standards.faults("x", data))


def test_another_family_of_codes_stops_the_calculation():
    support.stops(lambda: standards.load(INDONESIA, concrete="Eurocode 2"), "Eurocode 2", "ACI 318-14")


def test_an_unknown_country_or_number_stops_and_says_what_to_do():
    support.stops(lambda: standards.find("atlantis", support.HOUSE), "atlantis.json", "beside the buildings that use it")
    support.stops(lambda: standards.load(INDONESIA)["fire.exit_width"], "with its clause")


support.run(globals())
