"""A wish holds only when everybody who has to look after it did so, on this very design."""

import contextlib
import io
import json
import pathlib
import tempfile

import support
from evidence import EARLIER, FAILS, HOLDS, NEVER, Looks, Verdicts, fingerprint
from intent import CHECKS, Intent, as_text, describe, ending, heading, main, write_brief
from pipeline import Build

BRIEF = {
    "aim": {"now": "a sketch", "in_the_end": "a home"},
    "people": ["a grandmother"],
    "wishes": [
        {"id": "dry", "said": "it stays dry", "understood": "water runs away", "measured": "falls"},
        {"id": "calm", "said": "a calm room", "understood": "no noise", "measured": "walls", "inspector": ["What do you hear?"]},
        {"id": "forgotten", "said": "a place for shoes", "understood": "at the door"},
    ],
    "decided": [{"id": "pillars", "said": "the pillars stay", "understood": "eleven", "measured": "their number"}],
}


def building(folder, **changes):
    (pathlib.Path(folder) / "brief.json").write_text(json.dumps(BRIEF | changes), encoding="utf-8")
    return folder


def states(folder, design):
    rows = describe(Intent.read(folder), Looks(pathlib.Path(folder) / "evidence"), Verdicts(folder), design)
    return {line.id: (holds, [s.state for s in standings]) for line, holds, standings in rows}


def test_a_wish_holds_only_on_the_design_that_was_looked_at():
    with tempfile.TemporaryDirectory() as d:
        building(d)
        looks, verdicts = Looks(pathlib.Path(d) / "evidence"), Verdicts(d)
        assert states(d, "one")["dry"] == (False, [NEVER])
        looks.record(CHECKS, "one", "2 checks", {"dry": [], "calm": [], "pillars": ["ten, and not eleven"]})
        verdicts.record("calm", "inspector", "holds", "only birds", "one")
        now = states(d, "one")
        assert now["dry"] == (True, [HOLDS]) and now["calm"] == (True, [HOLDS, HOLDS])
        assert now["pillars"] == (False, [FAILS])
        later = states(d, "two")  # one number was changed: nobody has looked at this house yet
        assert later["dry"] == (False, [EARLIER]) and later["calm"] == (False, [EARLIER, EARLIER])


def test_the_word_of_one_does_not_stand_for_the_other():
    with tempfile.TemporaryDirectory() as d:
        building(d)
        Looks(pathlib.Path(d) / "evidence").record(CHECKS, "one", "", {"calm": []})
        assert states(d, "one")["calm"] == (False, [HOLDS, NEVER])
        Verdicts(d).record("calm", "inspector", "unsure", "the pump may hum", "one")
        assert states(d, "one")["calm"] == (False, [HOLDS, FAILS])


def test_a_wish_that_nobody_looks_after_is_said_aloud():
    with tempfile.TemporaryDirectory() as d:
        building(d)
        assert states(d, "one")["forgotten"][0] is False
        assert "NOBODY LOOKS AFTER THIS" in as_text(Intent.read(d), Looks(d), Verdicts(d), "one")


def test_gaps_between_wishes_and_checks_are_found_both_ways():
    with tempfile.TemporaryDirectory() as d:
        gaps = "\n".join(Intent.read(building(d)).gaps(["dry", "calm", "garden"]))
        assert "pillars: something has to be measured" in gaps and "garden: a check serves this" in gaps and "dry" not in gaps


def test_a_wish_without_a_check_is_named_on_the_page():
    with tempfile.TemporaryDirectory() as d:
        building(d, wishes=[*BRIEF["wishes"], {"id": "cheap", "said": "not too dear", "understood": "a sum", "measured": "a sum", "programs": ["costs"]}])
        looks = Looks(pathlib.Path(d) / "evidence")

        def page():
            return as_text(Intent.read(d), looks, Verdicts(d), "one")

        assert "NOBODY CHECKS THIS" not in page()  # no check has run yet, so nothing is known
        looks.record(CHECKS, "one", "1 check", {"": []})
        assert "NOBODY CHECKS THIS: dry" in page()  # they ran, and serve no wish at all
        looks.record(CHECKS, "one", "1 check", {"dry": [], "calm": []})
        assert "NOBODY CHECKS THIS: pillars" in page() and "CHECKS THIS: dry" not in page()
        assert "CHECKS THIS: cheap" not in page()  # another program looks after it


def test_what_the_person_said_to_a_draft_is_told_or_that_they_have_to_be_asked():
    with tempfile.TemporaryDirectory() as d:
        building(d)

        def told(design):
            return heading(Intent.read(d), Looks(pathlib.Path(d) / "evidence"), Verdicts(d), design)[1]

        assert "ASK THE PERSON" in told("one")
        Verdicts(d).record("taste", "owner", "fails", "somebody would feel weird in it", "one")
        assert "ASK THE PERSON" not in told("one") and "somebody would feel weird in it" in told("one")
        assert "saw an earlier version" in told("two")  # their word stays, and so does that the design changed since


def test_what_the_designer_added_is_called_an_example():
    with tempfile.TemporaryDirectory() as d:
        building(d, proposed=["a tower"])
        assert "no more than an example until the owner answers: a tower" in text(d)


def test_a_brief_without_an_aim_or_with_a_name_twice_is_refused():
    with tempfile.TemporaryDirectory() as d:
        support.stops(lambda: Intent.read(building(d, aim={"now": "a sketch"})), "in_the_end", "Ask the person")
        support.stops(lambda: Intent.read(building(d, wishes=[], decided=[])), "nothing is written down that the person wants", "Ask the person")
        support.stops(lambda: Intent.read(building(d, decided=[BRIEF["wishes"][0]])), "dry: is there twice")
        support.stops(lambda: Intent.read(pathlib.Path(d) / "elsewhere"), "Nobody has written down yet")


def test_the_inspector_hears_the_cold_questions_first_and_no_opinion_of_the_maker():
    with tempfile.TemporaryDirectory() as d:
        text = write_brief(Intent.read(building(d)), "bedroom")
        assert text.index("FIRST") < text.index("THEN") < text.index("the pillars stay") < text.index("What do you hear?")
        assert "falls" not in text  # what programs measure is nothing to look for


def test_a_design_is_known_by_its_content():
    with tempfile.TemporaryDirectory() as d:
        a, b, c = (pathlib.Path(d) / n for n in "abc")
        a.write_text('{"x": 0.1, "y": [1, 2]}')
        b.write_text('{ "y": [1.0, 2], "x": 0.10000000001 }')
        c.write_text('{"x": 0.101, "y": [1, 2]}')
        assert fingerprint(a) == fingerprint(b) != fingerprint(c)


def test_a_design_has_the_same_name_on_every_computer():
    """Another processor may end the same sum a hair above or below. That shows where a size lies halfway between two rounded ones"""
    with tempfile.TemporaryDirectory() as d:
        here, there = (pathlib.Path(d) / n for n in ("here", "there"))
        here.write_text('{"x": 1.3214375000000016}')
        there.write_text('{"x": 1.3214374999999984}')
        assert fingerprint(here) == fingerprint(there)


WIDER = {"who": "reviewer", "said": "Take two pillars out.", "against": ["pillars"], "tested": "1 mm of the gap is left."}


def text(folder):
    return as_text(Intent.read(folder), Looks(folder), Verdicts(folder), "one")


def test_advice_that_collides_with_a_decision_waits_for_the_owner_and_stands_first():
    with tempfile.TemporaryDirectory() as d:
        building(d, advice=[WIDER])
        assert text(d).startswith("WAITS FOR THE OWNER") and "Collides with: pillars" in text(d).splitlines()[0]
        assert len(Intent.read(d).conflicts) == 1


def test_an_agent_cannot_settle_a_conflict_with_what_the_owner_wants():
    with tempfile.TemporaryDirectory() as d:
        building(d, advice=[WIDER | {"answer": "Better so.", "answered_by": "agent"}])
        support.stops(lambda: Intent.read(d), "only the owner settles it")
        building(d, advice=[WIDER | {"answer": "Better so."}])
        support.stops(lambda: Intent.read(d), "only the owner settles it")
        building(d, advice=[WIDER | {"answer": "They stay.", "answered_by": "owner"}])
        assert not Intent.read(d).conflicts and "Settled by the owner: They stay." in text(d)


def test_advice_that_collides_with_nothing_is_open_and_no_conflict():
    with tempfile.TemporaryDirectory() as d:
        building(d, advice=[{"who": "engineer", "said": "Thicker bars."}])
        assert "advice, open: engineer: Thicker bars." in text(d) and not Intent.read(d).conflicts
        building(d, advice=[WIDER | {"against": ["garden"]}])
        support.stops(lambda: Intent.read(d), "there is no such line")


def end(folder, design="one"):
    return ending(Intent.read(folder), Looks(pathlib.Path(folder) / "evidence"), Verdicts(folder), design)


def test_the_work_goes_on_until_the_building_matches_the_intent():
    with tempfile.TemporaryDirectory() as d:
        building(d, wishes=BRIEF["wishes"][:2])
        looks, verdicts = Looks(pathlib.Path(d) / "evidence"), Verdicts(d)
        assert end(d)[0] is False and "go on: dry, calm, pillars" in end(d)[1]
        looks.record(CHECKS, "one", "", {"dry": [], "calm": [], "pillars": []})
        verdicts.record("calm", "inspector", "fails", "a pump hums", "one")
        assert end(d) == (False, "NOT FINISHED. The building does not match the intent yet, so go on: calm")
        verdicts.record("calm", "inspector", "holds", "only birds", "one")
        assert end(d)[0] and "MATCHES THE INTENT" in end(d)[1]
        assert end(d, "two")[0] is False  # it was changed, and nobody has looked at it since
        verdicts.record("taste", "owner", "fails", "somebody would feel weird in it", "one")
        assert end(d)[0] is False and "taste" in end(d)[1]


def test_an_engineer_comes_after_the_design_and_what_they_refuse_is_still_to_do():
    with tempfile.TemporaryDirectory() as d:
        building(d, wishes=[{"id": "stands", "said": "it stands", "understood": "rules", "measured": "rules", "engineer": ["Would you sign it?"]}], decided=[])
        looks, verdicts = Looks(pathlib.Path(d) / "evidence"), Verdicts(d)
        looks.record(CHECKS, "one", "", {"stands": []})
        assert end(d)[0] and "An engineer has to check it" in end(d)[1]
        verdicts.record("stands", "engineer", "fails", "the raft is too thin", "one")
        assert end(d)[0] is False
        looks.record(CHECKS, "two", "", {"stands": []})
        assert end(d, "two") == (False, "NOT FINISHED. The building does not match the intent yet, so go on: stands")  # a change is no answer to a no
        verdicts.record("stands", "engineer", "holds", "thick enough", "two")
        assert end(d, "two")[0]


def test_a_room_or_a_draft_that_was_refused_stays_to_do_until_they_have_looked_again():
    with tempfile.TemporaryDirectory() as d:
        building(d, wishes=BRIEF["wishes"][:1], decided=[])
        (pathlib.Path(d) / "rooms.json").write_text('{"rooms": {"bath": {}, "hall": {}}}', encoding="utf-8")
        looks, verdicts = Looks(pathlib.Path(d) / "evidence"), Verdicts(d)
        looks.record(CHECKS, "one", "", {"dry": []})
        assert end(d)[1].endswith("so go on: bath, hall")  # nobody has looked at them
        for room in ("bath", "hall"):
            verdicts.record(room, "inspector", "holds", "nothing is in the way", "one")
        assert end(d)[0]
        verdicts.record("bath", "inspector", "fails", "the door traps a person", "one")
        verdicts.record("taste", "owner", "fails", "somebody would feel weird in it", "one")
        looks.record(CHECKS, "two", "", {"dry": []})
        for design in ("one", "two"):
            assert end(d, design)[1].endswith(
                "so go on: " + ("bath, hall, taste" if design == "two" else "dry, bath, taste")
            )  # a yes to the hall was for the first one
        verdicts.record("bath", "inspector", "holds", "it opens outwards", "two")
        verdicts.record("hall", "inspector", "holds", "still wide", "two")
        verdicts.record("taste", "owner", "holds", "I would live here", "two")
        assert end(d, "two")[0]


def test_a_fault_that_a_program_found_stays_to_do_until_it_has_run_again_and_passed():
    with tempfile.TemporaryDirectory() as d:
        building(d, wishes=BRIEF["wishes"][:1], decided=[])
        looks = Looks(pathlib.Path(d) / "evidence")
        looks.record("second solver", "one", "", {"": ["it differs by a third"]})  # no wish names this program
        for design in ("one", "two"):
            looks.record(CHECKS, design, "", {"dry": []})
            assert end(d, design)[1].endswith("so go on: second solver")
        looks.record("second solver", "two", "it agrees", {"": []})
        assert end(d, "two")[0]


def test_whether_it_is_finished_stands_first_on_the_page_and_on_the_console():
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as said:
        Build(support.HOUSE, d, []).write_status([], [], [])
        page = (pathlib.Path(d) / "what-was-checked.txt").read_text(encoding="utf-8")
    for told in (page.split("The gate")[0], said.getvalue()):
        assert "NOT FINISHED" in told and "ASK THE PERSON" in told


def test_a_no_from_somebody_who_was_not_asked_is_shown_with_who_and_why():
    with tempfile.TemporaryDirectory() as d:
        building(d, wishes=BRIEF["wishes"][:1], decided=[])
        Looks(pathlib.Path(d) / "evidence").record(CHECKS, "one", "", {"dry": []})
        Verdicts(d).record("dry", "neighbour", "fails", "it runs into my yard", "one")
        assert end(d)[0] is False and "neighbour: fails, fails: it runs into my yard" in text(d) and "0 of 1 lines hold" in text(d)


def ask(*arguments):
    with contextlib.redirect_stdout(io.StringIO()) as said:
        return main([*map(str, arguments)]), said.getvalue()


def test_the_command_says_it_too_and_takes_the_word_of_the_person_from_nobody_else():
    with tempfile.TemporaryDirectory() as d:
        building(d, wishes=BRIEF["wishes"][:1], decided=[])
        evidence = pathlib.Path(d) / "evidence"
        left, said = ask("show", d, evidence, "one")
        assert left and "NOT FINISHED" in said
        Looks(evidence).record(CHECKS, "one", "", {"dry": []})
        left, said = ask("show", d, evidence, "one")
        assert not left and "THE BUILDING MATCHES THE INTENT" in said and "ASK THE PERSON" in said
        support.stops(lambda: ask("verdict", d, "one", "taste", "inspector", "holds", "cosy"), "Only the owner", "Ask them")
        ask("verdict", d, "one", "taste", "owner", "fails", "somebody would feel weird in it")
        assert ask("show", d, evidence, "one")[0]
        Looks(evidence).record(CHECKS, "one", "", {"dry": [], "": ["the roof leaks"]})
        assert "house checks" in ask("show", d, evidence, "one")[1].split("NOT FINISHED")[1]  # a fault that belongs to no wish is one too


def test_only_a_conflict_that_was_shown_stops_the_work_early():
    with tempfile.TemporaryDirectory() as d:
        both = {
            "who": "designer",
            "said": "There is no room for both.",
            "against": ["dry", "pillars"],
            "tested": "Every place for the drain is under a pillar.",
        }
        building(d, advice=[both])
        assert end(d)[0] and end(d)[1].startswith("CANNOT BE BUILT AS ASKED") and "dry, pillars" in end(d)[1]
        building(d, advice=[both | {"answer": "One pillar may move.", "answered_by": "owner"}])
        assert end(d)[0] is False  # the person has decided, so the work goes on
        for nothing in ("", "  "):
            building(d, advice=[both | {"tested": nothing}])
            support.stops(lambda: Intent.read(d), "what shows that this cannot be built", "no conflict")
        building(d, advice=[WIDER])
        assert end(d)[0] is False  # advice that collides waits for the owner, and the design goes on as it was wanted


support.run(globals())
