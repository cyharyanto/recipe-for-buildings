#!/usr/bin/env python3
"""Everything that belongs to the twin house, from its data to its files.

  python3 build.py sketch             the model as it is now, in seconds, for taste: not tested and not finished. It says so
  python3 build.py check              calculate the frame, test the bars, test the house, and hold it against what the owner wants
  python3 build.py check --quick      the same while you work on it: asks again only what your change can touch
  python3 build.py rehearse           the whole way once, from the data to the last drawing, to see what does not run yet. Hands nothing over
  python3 build.py intent             the same, and each wish and decision with how it stands on this very design
  python3 build.py trial              break the house on purpose and see whether the checks notice. About a minute
  python3 build.py solver             the same frame in OpenSees, to compare
  python3 build.py assumptions        what weaker soil or stronger earthquakes do to it
  python3 build.py drawings [COVER]   the drawing set as PDF, with a picture as its cover
  python3 build.py quantities         the workbook; open and save it in Excel or LibreOffice, so that its formulas are computed
  python3 build.py sketchup           both SketchUp files, tested after writing. Needs SketchUp's library, see sketchup.py
  python3 build.py rooms              a pack and a brief for each room, for the inspectors

What others will work with - drawings, quantities, SketchUp files - is made only from a design that has just passed the gate: the frame rules,
the bars and the house checks. When one fails, no such file appears, so that nobody can take a design that cannot be built for a finished one.
As long as the house is not finished, they lie in the folder not-finished. Beside each comes what-was-checked.txt. It also says what stands outside the gate, and whether that was done for this design.

Add --out FOLDER to choose where the files go; without it, to out/ beside this file.
"""

import argparse
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
SKILL = HERE.parent.parent / "skills/design-buildings/scripts"
sys.path.insert(0, str(SKILL))

import intent  # noqa: E402 - they lie in the skill
from evidence import fingerprint  # noqa: E402
from pipeline import DRAFT, Build, Step, rehearse  # noqa: E402

GATE = ("concrete rules", "bars", "house checks")
BY_HAND = ("planted faults", "second solver", "other soil, other earthquakes")


class TwinHouse(Build):
    def __init__(self, out, keep=False):
        super().__init__(HERE, out, (SKILL, HERE, HERE / "structure"), keep)
        self.model, self.bars, self.frame = (self.out / f"twin-house{part}.json" for part in ("", "-structure", "-frame"))

    def checks(self, model, name="house checks"):
        return Step.of(name, SKILL / "checking.py", model, "house_checks", "--evidence", self.evidence, "--design", self.design)

    def make_design(self):
        """The design as data: the house, every bar, and the frame with its loads. Its fingerprint tells every later look apart."""
        self.run(
            Step.of("house as solids", "house.py", self.model),
            Step.of("bars as solids", "structure/rebar_model.py", self.bars),
            Step.of("frame and loads", "structure/frame.py", self.frame),
        )
        self.design = fingerprint(HERE / "project.json", self.model, self.bars, self.frame)

    def pass_the_gate(self):
        self.make_design()
        self.run(Step.of("concrete rules", "structure/concrete.py", proves=True), Step.of("bars", "structure/bars.py", proves=True), self.checks(self.model))
        self.write_status(GATE, BY_HAND, intent.rooms_of(HERE))

    def sketch(self, _=None):
        self.run(Step.of("house as solids", "house.py", self.model))
        self.run(Step.of("sketch for Blender", SKILL / "to_blender.py", self.model, self.out / "sketch-not-checked.glb"))
        if "SKETCHUP_API" in self.environment:
            self.run(Step.of("sketch for SketchUp", SKILL / "sketchup.py", self.model, self.out / "sketch-not-checked.skp"))
        print(DRAFT)

    def check(self, _=None):
        self.pass_the_gate()

    def intent(self, _=None):
        self.pass_the_gate()
        print(intent.as_text(intent.Intent.read(HERE), self.looks, self.verdicts, self.design))

    def by_hand(self, step):
        self.make_design()
        self.run(step())

    def trial(self, _=None):
        tool = SKILL / "try_checks.py"
        self.by_hand(lambda: Step.of("planted faults", tool, self.model, "house_checks", "faults.py", "--evidence", self.evidence, "--design", self.design))

    def solver(self, _=None):
        self.by_hand(lambda: Step.of("second solver", "structure/second_solver.py", proves=True))

    def assumptions(self, _=None):
        self.by_hand(lambda: Step.of("other soil, other earthquakes", "structure/assumptions.py", proves=True))

    def drawings(self, cover=None):
        self.pass_the_gate()
        self.hand_over(lambda to: [Step.of("drawings", "structure/sheets.py", to / "drawings.pdf", *([pathlib.Path(cover).resolve()] if cover else []))])

    def quantities(self, _=None):
        self.pass_the_gate()
        self.hand_over(lambda to: [Step.of("quantities", "structure/quantities.py", to / "quantities.xlsx")])

    def sketchup(self, _=None):
        self.pass_the_gate()
        tool = SKILL / "sketchup.py"
        self.hand_over(
            lambda to: [
                Step.of("house to SketchUp", tool, self.model, to / "twin-house.skp"),
                Step.of("bars to SketchUp", tool, self.bars, to / "twin-house-structure.skp"),
            ],
            lambda to: [self.checks(to / "twin-house.skp", "checks of the saved SketchUp file")],
        )

    def rooms(self, _=None):
        self.make_design()
        self.run(Step.of("room packs", SKILL / "room_packs.py", self.model, "rooms.json", self.out / "rooms"))
        for room in intent.rooms_of(HERE):
            (self.out / "rooms" / room / "brief.txt").write_text(intent.write_brief(intent.Intent.read(HERE), room, self.verdicts) + "\n", encoding="utf-8")
        print(
            f"Write down what an inspector says with: intent.py verdict {HERE} {self.design} LINE inspector holds|fails|unsure WHY. A line that several look at: 'inspector, ROOM'"
        )


COMMANDS = "sketch check rehearse intent trial solver assumptions drawings quantities sketchup rooms".split()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=COMMANDS)
    ap.add_argument("cover", nargs="?")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "out")
    ap.add_argument("--quick", action="store_true", help="ask again only what has changed")
    a = ap.parse_args()
    if a.what == "rehearse":
        return rehearse(TwinHouse, *(getattr(TwinHouse, way) for way in COMMANDS if way not in ("rehearse", "check", "intent")))
    getattr(TwinHouse(a.out.resolve(), a.quick), a.what)(a.cover)


if __name__ == "__main__":
    main()
