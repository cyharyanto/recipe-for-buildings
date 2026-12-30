"""A design that fails is not drawn: no file for others appears, and the reason is told. One that is not finished says so by where its files lie."""

import contextlib
import io
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

import support
from evidence import Verdicts
from intent import CHECKS
from pipeline import Build, Step


def test_a_design_that_fails_is_not_handed_over():
    with tempfile.TemporaryDirectory() as d:
        copy = pathlib.Path(d)
        shutil.copytree(support.ROOT / "skills", copy / "skills")
        shutil.copytree(support.HOUSE, copy / "examples/twin-house", ignore=shutil.ignore_patterns("result", "out"))
        project = copy / "examples/twin-house/project.json"
        data = json.loads(project.read_text(encoding="utf-8"))
        data["plot"]["SDS"]["value"], data["plot"]["SD1"]["value"] = 1.0, 0.625  # a stronger earthquake than this frame can take
        project.write_text(json.dumps(data), encoding="utf-8")
        r = subprocess.run([sys.executable, copy / "examples/twin-house/build.py", "drawings", "--out", copy / "out"], capture_output=True, text=True)
        assert r.returncode != 0 and "FAIL" in r.stdout, r.stdout + r.stderr
        assert not list(copy.glob("out/*.pdf")), "a drawing was made of a design that fails"


def test_what_comes_out_before_the_building_is_finished_lies_where_it_says_so():
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as said:
        home, out = pathlib.Path(d) / "home", pathlib.Path(d) / "out"
        shutil.copytree(support.ROOT / "examples/standards", pathlib.Path(d) / "standards")
        shutil.copytree(support.HOUSE, home, ignore=shutil.ignore_patterns("result", "out", "rooms.json", "verdicts.json"))
        wish = {"id": "dry", "said": "it stays dry", "understood": "water runs away", "measured": "falls"}
        (home / "brief.json").write_text(json.dumps({"aim": {"now": "a home", "in_the_end": "a home"}, "wishes": [wish]}), encoding="utf-8")
        (home / "write.py").write_text("import pathlib, sys\npathlib.Path(sys.argv[1]).write_text(sys.argv[2])\nprint('=> written')\n", encoding="utf-8")

        def go(design, *files):
            """One run of a build for this design, which makes these files. Afterwards: where each file lies, and which design it shows"""
            build = Build(home, out, [support.SCRIPTS])
            build.design = design
            build.looks.record(CHECKS, design, "", {"dry": []})
            build.write_status([], [], [])
            if files:
                build.hand_over(lambda to: [Step.of(f, "write.py", to / f, design) for f in files])
            return {str(f.relative_to(out)): f.read_text(encoding="utf-8") for f in out.rglob("*.*") if f.suffix in (".plan", ".model")}

        def accept(design, verdict="holds"):
            for line in ("justified", "standard"):
                Verdicts(home).record(line, "inspector, all of it", verdict, "asked of everything", design)

        assert go("one", "a.plan", "a.model") == {"not-finished/a.plan": "one", "not-finished/a.model": "one"}
        assert "the files are drafts" in said.getvalue() and "justified" in (out / "not-finished/what-was-checked.txt").read_text(encoding="utf-8")
        accept("one")
        assert go("one") == {"a.plan": "one", "a.model": "one"}  # nothing was made again, and they are the finished ones now
        assert not (out / "not-finished/what-was-checked.txt").exists()
        accept("one", "fails")
        assert go("one") == {"not-finished/a.plan": "one", "not-finished/a.model": "one"}  # somebody objects after the files were made
        accept("one")
        before = {"earlier/a.plan": "one", "earlier/a.model": "one"}
        assert go("two", "a.plan") == before | {"not-finished/a.plan": "two"}  # it was changed, and only one of them was made again
        accept("two")
        fault = "import pathlib, sys\nprint('=> it does not hold')\nsys.exit(1)\n"
        (home / "solver.py").write_text(fault, encoding="utf-8")
        assert go("two")["a.plan"] == "two"
        build = Build(home, out, [support.SCRIPTS])
        build.design = "two"
        support.stops(lambda: build.run(Step.of("second solver", "solver.py", proves=True)), "BUILD STOPPED")
        assert (out / "not-finished/a.plan").exists() and not (out / "a.plan").exists()  # a program finds a fault in what was finished
        for page in (out / "what-was-checked.txt", out / "not-finished/what-was-checked.txt"):
            assert page.read_text(encoding="utf-8").startswith("SINCE THIS PAGE WAS WRITTEN: NOT FINISHED, so go on: second solver")
        build.looks.record("second solver", "two", "it agrees", {"": []})
        assert go("two") == before | {"a.plan": "two"}  # so two designs never lie side by side as if they were one
        assert go("one") == {"earlier/a.plan": "two", "not-finished/a.model": "one"}  # and back: whoever looked last saw another version
        accept("one")
        assert go("one") == {"earlier/a.plan": "two", "a.model": "one"}


support.run(globals())
