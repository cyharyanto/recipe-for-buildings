"""An answer is kept only as long as everything that it stands on is as it was. Each thing that a program can stand on is changed once."""

import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile

import support
from pipeline import Build, Step, rehearse


@contextlib.contextmanager
def workshop(program):
    """A building with one step. Yields its folder, and a function that builds and tells whether the step was asked again."""
    with tempfile.TemporaryDirectory() as d:
        at = pathlib.Path(d).resolve() / "building"
        for folder in ("list", "aside", "early", "late"):
            (at / folder).mkdir(parents=True)
        (at / "step.py").write_text(program)

        def asked(keep=True, **settings):
            build = Build(at, at.parent / "out", [support.SCRIPTS, at / "early", at / "late"], keep=keep)
            build.environment.update(settings)
            with contextlib.redirect_stdout(io.StringIO()):
                build.run(Step.of("a step", "step.py"))
            return not build.kept

        yield at, asked


def write(path, text=""):
    return lambda at: (at / path).write_text(text)


def gone(path):
    return lambda at: (at / path).unlink()


def leads(path, to):
    def change(at):
        (at / path).unlink(missing_ok=True)
        os.symlink(to, at / path)

    return change


def aged(path, seconds):
    def change(at):
        (at / path).touch()
        os.utime(at / path, (seconds, seconds))

    return change


def folder_to_file(at):
    (at / "aside/thing").rmdir()
    (at / "aside/thing").write_text("")


CASES = {  # what the program does, how the building is before, and what changes
    "its own text": ("print(1)", None, write("step.py", "print(2)")),
    "a file that it reads": ("print(open('aside/data').read())", write("aside/data", "1"), write("aside/data", "2")),
    "a module that it imports": ("import helper; print(helper.X)", write("late/helper.py", "X = 1"), write("late/helper.py", "X = 2")),
    "a module that hides another": ("import helper; print(helper.X)", write("late/helper.py", "X = 1"), write("early/helper.py", "X = 2")),
    "a module that was not there": ("try:\n    import extra\nexcept ImportError:\n    print('none')", None, write("late/extra.py")),
    "a folder that it lists": ("import os; print(os.listdir('list'))", None, write("list/new")),
    "a file that was not there": ("import pathlib; print(pathlib.Path('aside/flag').exists())", None, write("aside/flag")),
    "a file that was there": ("import pathlib; print(pathlib.Path('aside/flag').exists())", write("aside/flag"), gone("aside/flag")),
    "a folder that is a file now": ("import os; print(os.path.isdir('aside/thing'))", lambda at: (at / "aside/thing").mkdir(), folder_to_file),
    "the size of a file": ("import os; print(os.path.getsize('aside/data'))", write("aside/data", "1"), write("aside/data", "22")),
    "the age of a file": ("import os; print(os.stat('aside/data').st_mtime)", aged("aside/data", 5), aged("aside/data", 9)),
    "the size of a file that a folder tells": (
        "import os; print([e.stat().st_size for e in os.scandir('aside')])",
        write("aside/data", "1"),
        write("aside/data", "22"),
    ),
    "a file that it reads when it ends": (
        "import atexit; atexit.register(lambda: print(open('aside/data').read()))",
        write("aside/data", "1"),
        write("aside/data", "2"),
    ),
    "a file that a thread reads": (
        "import threading, time\ndef read():\n    time.sleep(0.2); print(open('aside/data').read())\nthreading.Thread(target=read).start()",
        write("aside/data", "1"),
        write("aside/data", "2"),
    ),
    "where a link leads": ("import os; print(os.readlink('aside/link'))", leads("aside/link", "a"), leads("aside/link", "b")),
    "what it made": ("open('aside/made', 'w').write('x')", None, gone("aside/made")),
}


def test_nothing_has_changed():
    for what, (program, before, _) in CASES.items():
        with workshop(program) as (at, asked):
            (before or (lambda at: None))(at)
            (at / "nobody-reads-it").mkdir()
            assert asked(), "it was never asked before"
            assert not asked(), f"{what} is as it was, and it was asked again"
            (at / "nobody-reads-it/file").write_text("changed")
            assert not asked(), "what it does not read is no reason to ask again"
            assert asked(keep=False), "without keeping, everything is asked"


def test_each_thing_that_it_stands_on():
    for what, (program, before, change) in CASES.items():
        with workshop(program) as (at, asked):
            (before or (lambda at: None))(at)
            asked()
            change(at)
            assert asked(), f"{what} has changed, and the old answer was kept"
            assert not asked(), f"after {what} it was asked twice"


def test_a_setting_of_the_environment():
    with workshop("import os; print(len(os.environ.get('HOW', '')))") as (at, asked):
        asked(HOW="a secret")
        assert not asked(HOW="a secret")
        record = (at.parent / "out/kept/a-step.json").read_text()
        assert "HOW" in record and "a secret" not in record, "a setting may be a secret"
        assert asked(HOW="another")


def test_a_program_behaves_as_if_nobody_watched():
    program = """import os, pathlib, shutil, sys
class Keeps:
    look, there = os.stat, os.path.exists
print(Keeps().look('step.py').st_size, Keeps.there('step.py'), shutil.rmtree.avoids_symlink_attacks, os.stat in os.supports_fd)
print(pathlib.Path('step.py').exists(), os.stat.__name__, sys.argv, __name__, __file__)
raise SystemExit(3)"""
    with workshop(program) as (at, _):
        plain, watched = (
            subprocess.run([sys.executable, *how, at / "step.py", "a word"], cwd=at, capture_output=True, text=True)
            for how in ([], [support.SCRIPTS / "kept.py", at / "record.json"])
        )
        assert plain.returncode == watched.returncode == 3 and plain.stdout == watched.stdout, (plain, watched)


def test_what_cannot_be_followed_is_always_asked():
    spawn = "import multiprocessing as m, time\nif __name__ == '__main__':\n    p = m.get_context('spawn').Process(target=time.time)\n    p.start(); p.join()"
    for program, why in {
        "import subprocess, sys; subprocess.run([sys.executable, '-c', ''])": "it starts another program",
        spawn: "it starts another program",
        "import sqlite3; sqlite3.connect('aside/db')": "it reads a database",
        "import socket; socket.socket().bind(('127.0.0.1', 0))": "it talks to a network",
        "import socket; socket.socket(type=socket.SOCK_DGRAM).sendto(b'?', ('127.0.0.1', 9))": "it talks to a network",
        "import socket; socket.gethostbyname('localhost')": "it talks to a network",
        "import threading, time; threading.Thread(target=time.sleep, args=(9,), daemon=True).start()": "a part of it still runs",
        "import os; dict(os.environ)": "it goes through all settings",
        "import os; print(os.environ)": "it goes through all settings",
        "import os; print(len(os.environ))": "it goes through all settings",
    }.items():
        with workshop(program) as (at, asked):
            assert asked() and asked(), f"{why}, and its answer was kept: {program}"
            assert why in json.loads((at.parent / "out/kept/a-step.json").read_text())["beyond"], program


def test_a_watched_program_knows_where_it_lies():
    plain = "import pathlib, sys\nprint(pathlib.Path(__file__).is_absolute(), sys.argv[0])\nassert (pathlib.Path(__file__).parent.parent / 'building/step.py').exists()"
    with workshop(plain) as (at, asked):
        said = subprocess.run([sys.executable, "step.py"], cwd=at, capture_output=True, text=True).stdout
        assert asked()
        told = json.loads((at.parent / "out/kept/a-step.json").read_text())["said"]
        assert told.strip() == said.strip() == "True step.py", f"by itself it says {said!r}, and watched {told!r}"


def test_a_program_that_is_started_as_a_module():
    with tempfile.TemporaryDirectory() as d:
        at = pathlib.Path(d).resolve() / "building"
        (at / "parts").mkdir(parents=True)
        (at / "parts/__init__.py").write_text("")
        (at / "parts/sums.py").write_text("LARGE = 1\n")
        whole = "import sys, parts.sums\nprint(sys.argv[1:], parts.sums.LARGE, sys.modules['__main__'].__spec__.name)"
        (at / "parts/calc.py").write_text(whole)

        def asked():
            build = Build(at, at.parent / "out", [support.SCRIPTS], keep=True)
            with contextlib.redirect_stdout(io.StringIO()) as said:
                build.run(Step.of("a step", "-m", "parts.calc", "7"))
            return not build.kept, said.getvalue()

        first, said = asked()
        assert first and "['7'] 1 parts.calc" in said, f"it was not run as python -m runs it: {said}"
        assert not asked()[0], "nothing changed, and it was asked again"
        for file, text in (("parts/sums.py", "LARGE = 2222\n"), ("parts/calc.py", whole + "\n")):
            (at / file).write_text(text)
            assert asked()[0], f"{file} changed, and the old answer was kept"


def test_a_failure_is_never_kept():
    with workshop("raise SystemExit('a finding')") as (_, asked):
        for _ in range(2):
            support.stops(asked, "BUILD STOPPED")


def test_files_for_others_need_every_answer():
    with tempfile.TemporaryDirectory() as d:
        support.stops(lambda: Build(d, pathlib.Path(d) / "out", [], keep=True).hand_over(lambda to: []), "asked everything")


PROGRAMS = {
    "finds.py": "print('=> one finding'); raise SystemExit(1)",
    "stops.py": "print('begins'); import os, signal; os.kill(os.getpid(), signal.SIGTERM)",
    "asks.py": "raise SystemExit('a fault that touched nothing')",
    "breaks.py": "open('not there')",
    "lacks.py": "print('begins'); raise SystemExit('this needs a tool that is not here')",
    "writes.py": "import sys; open(sys.argv[1], 'w').write('x')",
    "slips/__init__.py": "from checking import Seen, check\nread = lambda model: None\n@check('slips')\ndef slips(_):\n    yield Seen('1')\n    undefined",
}


def test_a_rehearsal_goes_on_tells_what_does_not_run_and_leaves_nothing():
    with tempfile.TemporaryDirectory() as d:
        at, folders = pathlib.Path(d), []
        (at / "slips").mkdir()
        for name, text in PROGRAMS.items():
            (at / name).write_text(text)

        class Draft(Build):
            def __init__(self, out):
                super().__init__(at, out, [support.SCRIPTS])
                folders.append(out)

            def check(self):
                self.run(Step.of("stops", "stops.py", proves=True), Step.of("asks", "asks.py", proves=True))
                self.run(
                    Step.of("finds", "finds.py", proves=True), Step.of("slips", support.SCRIPTS / "checking.py", "-", "slips", "--evidence", self.evidence)
                )

            def files(self):
                make = [Step.of("lacks", "lacks.py"), Step.of("writes", "writes.py", "drawing.pdf")]
                self.hand_over(lambda to: make, lambda to: [Step.of("breaks", "breaks.py", proves=True)])

        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            support.stops(lambda: rehearse(Draft, Draft.check, Draft.files), "NOT OPEN YET")
        told = said.getvalue()[said.getvalue().index("The whole way") :]
        assert "Does not run yet: 5" in told, told
        assert all(f"  {name}: " in told.split("Ran, and")[0] for name in ("slips", "lacks", "breaks", "stops", "asks")), told
        assert "this needs a tool that is not here" in told and "NameError" in told, told
        assert "Ran, and found something: 1\n  finds: one finding" in told, told
        assert not folders[0].exists(), "a rehearsal left something behind"


support.run(globals())
