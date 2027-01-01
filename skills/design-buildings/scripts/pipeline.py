"""Runs the steps of a building's build, keeps what they said, and lets files out only from a design that has just passed.

A Step is a program with a name. What it says is kept whole under reports/, because the numbers in it are what an engineer wants to read,
and whether it succeeded is kept as evidence about this very design. Files for others are made in a folder aside, and come out together,
beside a page that says what was checked and what was not. Where such a file lies tells how it stands, and every run of steps on a design puts that right, also one that fails: beside
the page when its design is finished, which intent.py explains, in not-finished/ when it is not, and in earlier/ when the design has changed since.
A draft is free, and nobody can take it for more.
"""

import concurrent.futures
import contextlib
import dataclasses
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

import intent
import kept
import plot
from actions import OPEN
from checking import COULD_NOT_LOOK
from evidence import Looks, Verdicts

BROKE = "Traceback (most recent call last)"  # what Python says when a program breaks down
SUMMARY = "=> "  # a step may say in one line, wherever it stands, what it found
NOTE = "Draft for review. Not for construction. No engineer has checked it."
PAGE = "what-was-checked.txt"
DRAFT = (
    "A first draft, for taste. It is NOT FINISHED: nothing in it was tested. Before the person sees it, ask whether one gets into every room, and "
    "whether everything stands on something. Nobody should price it or build from it."
)


@dataclasses.dataclass(frozen=True)
class Step:
    name: str
    command: tuple
    proves: bool = False  # whether its success says something about the design

    @classmethod
    def of(cls, name, *command, proves=False):
        return cls(name, tuple(map(str, command)), proves)

    @property
    def looks(self):
        """Whether it looks at the design, and may find something. Any other step makes something, and fails only when it cannot."""
        return self.proves or "--evidence" in self.command


def _file(name):
    return re.sub(r"\W+", "-", name)


def summary(said):
    lines = said.splitlines() or [""]
    return next((line[len(SUMMARY) :] for line in lines if line.startswith(SUMMARY)), lines[-1])


def rehearse(make, *ways):
    """Walks the whole way once, on a first draft, so that what would break at the end breaks now. make(folder) gives the build, and each way is
    one of its commands. It goes on after every failure, and tells apart a check that ran and found something from whatever did not run: a
    finding is what a check says, and a step that makes something has to have made it. All of it happens in a folder of its own that is gone
    afterwards, so no file and no look is left behind. A step that was asked once in the rehearsal is not asked again."""
    found, broke = [], []
    with tempfile.TemporaryDirectory() as aside:
        build = make(pathlib.Path(aside))
        build.keep, keep = True, build._keep

        def run(*steps):
            with contextlib.suppress(SystemExit):
                Build.run(build, *steps)

        def told(step, good, said):
            keep(step, good, said)
            if not good:
                ran = step.looks and build.spoke[step.name] and BROKE not in said and COULD_NOT_LOOK not in said
                reason = (
                    summary(said)
                    if ran
                    else next(
                        (line.strip() for line in said.splitlines() if COULD_NOT_LOOK in line),
                        said.splitlines()[-1] if said else "it was stopped and said nothing",
                    )
                )
                (found if ran else broke).append(f"{step.name}: {reason}")

        def hand_over(make_files, *after):
            for steps in (make_files, *after):
                run(*steps(pathlib.Path(aside)))

        build.run, build._keep, build.hand_over = run, told, hand_over
        for way in ways:
            try:
                way(build)
            except (Exception, SystemExit) as error:
                broke.append(f"{way.__name__}: {type(error).__name__}: {error}")
    print("\nThe whole way, rehearsed. Nothing of it was kept, and nothing here says that the design is good.")
    for title, lines in (("Does not run yet", broke), ("Ran, and found something", found)):
        lines = list(dict.fromkeys(lines))
        print(f"{title}: {len(lines)}", *(f"  {line}" for line in lines), sep="\n")
    if broke:
        raise SystemExit("THE WAY IS NOT OPEN YET")


class Build:
    """keep=True is for the time while a design still changes: a step is asked again only when something that it reads has changed, and kept.py
    watches what that is. Files for others need a build that has asked everything."""

    def __init__(self, building, out, paths, keep=False):
        self.building, self.out = pathlib.Path(building), pathlib.Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.reports, self.evidence = self.out / "reports", self.out / "evidence"
        self.drafts, self.earlier, self.made = self.out / "not-finished", self.out / "earlier", self.out / "files.json"  # which design each file shows
        self.looks, self.verdicts = Looks(self.evidence), Verdicts(self.building)
        self.keep, self.kept = keep, []  # the steps whose last answer still holds
        self.spoke = {}  # {step: whether it ended as a check does that found something: by itself, and saying what it saw}
        self.environment = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)), OMP_NUM_THREADS="1")
        self.open = []  # what the steps said that nobody has answered
        self.design = ""  # the fingerprint, once the design is there

    def _one(self, step):
        record = self.out / "kept" / (_file(step.name) + ".json")
        if self.keep:
            said, why = kept.last_answer(record, step.command, self.environment)
            if said is not None:
                self.kept.append(step.name)
                return step, True, said
            print(f"asks again: {step.name}, because {why}")
        command = [sys.executable, kept.__file__, record, *step.command]
        r = subprocess.run(command, cwd=self.building, env=self.environment, capture_output=True, text=True)
        self.spoke[step.name] = r.returncode == 1 and bool(r.stdout.strip())
        said = (r.stdout + r.stderr).strip()
        if r.returncode == 0:
            kept.keep(record, step.command, said)
        return step, r.returncode == 0, said

    def run(self, *steps):
        """Steps that do not need each other, side by side. Any failure stops the build, after all have told what they found."""
        self.put_in_place()
        with concurrent.futures.ThreadPoolExecutor() as pool:
            results = list(pool.map(self._one, steps))
        for step, good, said in results:
            self._keep(step, good, said)
        self.put_in_place()  # a program may just have found a fault
        if not all(good for _, good, _ in results):
            raise SystemExit("BUILD STOPPED")

    def _keep(self, step, good, said):
        lines = said.splitlines() or [""]
        self.reports.mkdir(parents=True, exist_ok=True)
        (self.reports / (_file(step.name) + ".txt")).write_text(f"{NOTE}\n\n{said}\n", encoding="utf-8")
        self.open += [line[len(OPEN) :] for line in lines if line.startswith(OPEN)]
        if step.proves:
            self.looks.record(step.name, self.design, summary(said), {"": [] if good else [summary(said)]})
        print(f"== {step.name}: {'FAILED' if not good else 'ok, as before: nothing that it reads has changed' if step.name in self.kept else 'ok'}")
        print("\n".join(lines[-4:] if good else lines[-60:]))

    def hand_over(self, make, *after):
        """make(folder) returns the steps that write files for others into that folder; after(folder) those that test them there."""
        if self.keep:
            raise SystemExit("Files for others come from a design that was asked everything. Build them without keeping earlier answers.")
        aside = self.out / "not-ready"
        shutil.rmtree(aside, ignore_errors=True)
        aside.mkdir(parents=True)
        for steps in (make, *after):
            self.run(*steps(aside))
        made = self._made()
        for file in aside.iterdir():
            (self.drafts / file.name).unlink(missing_ok=True)  # the new one takes its place
            file.replace(self.out / file.name)
            made[file.name] = self.design
        aside.rmdir()
        self.made.write_text(json.dumps(made, indent=1) + "\n", encoding="utf-8")
        if self.put_in_place():
            print(f"{intent.UNFINISHED}: the files are drafts, and lie in {self.drafts}")

    def _made(self):
        return json.loads(self.made.read_text(encoding="utf-8")) if self.made.exists() else {}

    def put_in_place(self):
        """Every file that was handed over goes where it belongs now. True when some of this design are drafts."""
        made = self._made() if self.design else {}
        if not made:
            return False
        done, said = intent.ending(intent.Intent.read(self.building), self.looks, self.verdicts, self.design)
        done = done and said.startswith(intent.FINISHED)
        for name, design in made.items():
            to = self.earlier if design != self.design else self.out if done else self.drafts
            here = next((folder / name for folder in (self.out, self.drafts, self.earlier) if (folder / name).exists()), None)
            if here and here.parent != to:
                to.mkdir(exist_ok=True)
                here.replace(to / name)
        drafts = not done and self.design in made.values()
        (self.drafts / PAGE).unlink(missing_ok=True)
        page = self.out / PAGE
        if drafts and page.exists():
            if said not in (told := page.read_text(encoding="utf-8")):
                page.write_text(f"SINCE THIS PAGE WAS WRITTEN: {said}\n\n{told}", encoding="utf-8")  # it may not call finished what lies among the drafts
            shutil.copy(page, self.drafts / PAGE)
        return drafts

    def write_status(self, required, by_hand, rooms):
        """What was checked on this design, what was seen on an earlier one, and what never. It goes out with every file."""
        about, over = plot.look(self.building)
        told = intent.Intent.read(self.building)
        first = intent.heading(told, self.looks, self.verdicts, self.design)
        text = [NOTE, "", f"Design {self.design}", "", *first, "", "The gate, without which no file is made:"]
        text += [f"  {self.looks.standing(name, self.design)}" for name in required]
        if self.kept:
            text += ["", "Not asked again, because nothing that they read has changed since they passed:"] + [f"  {name}" for name in self.kept]
        text += ["", "Run by hand:"] + [f"  {self.looks.standing(name, self.design)}" for name in by_hand]
        if over:
            text += ["", "Bolder than the safe side, without data:"] + [f"  {line}" for line in over]
        text += ["", "About the plot, not measured by anybody:"] + [f"  {line}" for line in plot.unmeasured(about)]
        text += ["", "Not calculated by anybody:"] + [f"  {what}" for what in self.open]
        text += ["", "Inspectors, room by room:"] + [
            f"  {room}: {'; '.join(map(str, self.verdicts.standings(room, [intent.INSPECTOR], self.design)))}" for room in rooms
        ]
        text += ["", "What the owner wants and decided:", "", intent.as_text(told, self.looks, self.verdicts, self.design)]
        for a in told.conflicts:
            print(f"ASK THE OWNER before anything changes: {a}")
        for gap in intent.unserved(told, self.looks):
            print(f"NOBODY CHECKS THIS: {gap}")
        print(*first, sep="\n")
        (self.out / PAGE).write_text("\n".join(text) + "\n", encoding="utf-8")
        self.put_in_place()
