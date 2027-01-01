#!/usr/bin/env python3
"""Everything that belongs to the stream house, from its data to its files.

  python3 build.py sketch     the model in seconds, with nothing tested: for taste, and its name says so
  python3 build.py check      build the home for its three uses, calculate it, and ask everything of home_checks/ of it
  python3 build.py quick      what CI asks: is the published page about this very design, and do the questions of seconds still hold
  python3 build.py trial      plant faults and see whether the checks notice
  python3 build.py more       a second solver; heat, damp, noise and energy
  python3 build.py files      drawings, SketchUp file and workbook. Needs SketchUp's library
  python3 build.py page       the page of what was checked, written anew after somebody has looked at the design that lies in the folder
  python3 build.py intent     every wish and decision, and how it stands on this very design

Files for others are made only from a design that has just passed the gate. Add --out FOLDER to choose where they go.
"""

import argparse
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
SKILL = HERE.parent.parent / "skills/design-buildings/scripts"
sys.path[:0] = [str(SKILL), str(HERE)]

import intent  # noqa: E402 - they lie in the skill
from actions import OPEN  # noqa: E402
from evidence import fingerprint  # noqa: E402
from home_checks import ASKED, AT_ONCE, USES  # noqa: E402
from pipeline import Build, Step  # noqa: E402

PAGE = "what-was-checked.txt"
GATE = ("the same on every computer", "calculation", "bars", "house checks", "details as drawn")
PLANTING = [ask for ask in ASKED if ask.plants]
BY_HAND = (
    "second solver",
    "planted faults: the same on every computer",
    "planted faults in the calculation",
    *(f"planted faults: {ask.what}" for ask in PLANTING),
)


class Home(Build):
    def __init__(self, out):
        super().__init__(HERE, out, (SKILL, HERE))
        self.models = {use: self.out / f"{use}.json" for use in USES}
        self.model, self.bars = self.models["adults"], self.out / "structure-bars.json"

    def make(self):
        self.run(*(Step.of(f"home as solids, {use}", "house.py", model, use) for use, model in self.models.items()))
        self.design = fingerprint(HERE / "project.json", *self.models.values())
        print("design", self.design)
        self.run(
            Step.of("calculation", "-m", "structure.calc", self.out, proves=True),
            Step.of("bars", "-m", "structure.bars", self.out, proves=True),
            Step.of("the same on every computer", "same_everywhere.py", self.model, proves=True),
        )

    def gate(self):
        self.make()
        self.run(
            Step.of("house checks", SKILL / "checking.py", self.model, "home_checks", "--evidence", self.evidence, "--design", self.design),
            Step.of("details as drawn", "details_checks.py", proves=True),
        )
        self.status()

    def status(self):
        self.write_status(GATE, BY_HAND, intent.rooms_of(HERE))

    def _one(self, step):
        """A trial that ends well without one fault that was noticed has tried nothing"""
        step, good, said = super()._one(step)
        if good and "--planted" in step.command and "noticed" not in said:
            return step, False, said + "\n=> no fault was planted, so nothing was tried"
        return step, good, said

    def sketch(self):
        self.run(Step.of("home as solids, adults", "house.py", self.model, "adults"))
        self.run(Step.of("sketch for Blender", SKILL / "to_blender.py", self.model, self.out / "sketch-not-checked.glb"))
        print("This is for taste. Nothing in it was tested.")

    def check(self):
        self.gate()

    def quick(self):
        """What a change is asked before every merge. All questions take about half an hour and are asked by whoever changes the design; here the page
        that they left has to be about this very design, and the questions that need seconds are asked again"""
        self.run(*(Step.of(f"home as solids, {use}", "house.py", model, use) for use, model in self.models.items()))
        self.design = fingerprint(HERE / "project.json", *self.models.values())
        page = (HERE / "result" / PAGE).read_text(encoding="utf-8")
        gate = page.split("The gate", 1)[1].split("\n\n", 1)[0]
        if f"Design {self.design}\n" not in page or any(f"{name}: holds" not in gate for name in GATE):
            raise SystemExit(f"result/{PAGE} is not about design {self.design}. Run build.py check, and publish what it wrote")
        shutil.copy(self.model, self.out / "stream-house.json")  # what is published as data
        some = [ask for ask in ASKED if ask.program in ("held", "whole", "through", "details", "dimensions")]
        steps = [Step.of(name, *command) for ask in some for name, command in list(ask.runs(self.out).items())[:1]]  # of the first use
        for few in (steps[k : k + AT_ONCE] for k in range(0, len(steps), AT_ONCE)):
            self.run(*few)
        draft = self.out / "option-e"  # the draft beside it lives from the same data and programs, so a change here can break it
        self.run(Step.of("option E, the draft beside it, as solids", "option_e.py", draft))
        self.run(Step.of("the page of the draft is about it, and the checks of seconds hold", "option_e_checks.py", draft, "quick"))

    def page(self):
        self.design = fingerprint(HERE / "project.json", *self.models.values())
        said = (self.reports / "calculation.txt").read_text(encoding="utf-8").splitlines()
        self.open = [line[len(OPEN) :] for line in said if line.startswith(OPEN)]
        self.status()

    def intent(self):
        self.gate()
        print(intent.as_text(intent.Intent.read(HERE), self.looks, self.verdicts, self.design))

    def trial(self):
        self.make()
        steps = [
            Step.of("planted faults: the same on every computer", "same_everywhere.py", self.model, "--planted", proves=True),
            Step.of("planted faults in the calculation", "-m", "structure.calc", self.out, "--planted", proves=True),
        ]
        for ask in PLANTING:
            command = next(iter(ask.runs(self.out).values()))
            command = [c for c in command if not c.endswith("routes.json")]  # what a run writes besides is not needed twice
            steps.append(Step.of(f"planted faults: {ask.what}", *command, "--planted", proves=True))
        for some in (steps[k : k + AT_ONCE] for k in range(0, len(steps), AT_ONCE)):  # each holds the whole model
            self.run(*some)

    def more(self):
        self.make()
        self.run(
            Step.of("second solver", "-m", "structure.second_solver", self.out, proves=True),
            Step.of("heat, damp, noise and energy", "climate.py", self.model, self.out / "reports"),
        )

    def files(self):
        book = self.out / "book"  # the pictures that render/scene.py made of render/book.json: with them the drawings open with a walk through the home
        self.gate()
        tool = SKILL / "sketchup.py"
        self.hand_over(
            lambda to: [
                Step.of("home to SketchUp", tool, self.model, to / "stream-house.skp"),
                Step.of("bars to SketchUp", tool, self.bars, to / "stream-house-structure.skp"),
                Step.of("drawings of all trades", "bind.py", self.out, to / "drawings.pdf", *([book] if book.exists() else [])),
                Step.of("workbook", "costs.py", self.model, to),
            ],
        )
        self.status()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices="sketch check quick trial more files page intent".split())
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "out")
    a = ap.parse_args()
    getattr(Home(a.out.resolve()), a.what)()


if __name__ == "__main__":
    main()
