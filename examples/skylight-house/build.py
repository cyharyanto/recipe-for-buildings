#!/usr/bin/env python3
"""Everything that belongs to the skylight house, from its data to its files.

  python3 build.py sketch         the model in seconds, with nothing tested: for taste, and its name says so
  python3 build.py check          calculate the frame, test every bar, test the home in each configuration, hold it against the brief
  python3 build.py check --quick  the same while you work on it: asks again only what your change can touch
  python3 build.py rehearse       the whole way once, from the data to the last file, to see what does not run yet. Hands nothing over
  python3 build.py trial          plant faults and see whether the checks notice
  python3 build.py more           a second solver; other soils and earthquakes; light, heat, water and energy
  python3 build.py rooms          a pack and a brief for each room, for the inspectors
  python3 render/make.py ...      photographs of this design, with Blender; the drawings take them up when they show the same design
  python3 build.py files          SketchUp files, drawings and workbook, compared with each other after they are written. Needs SketchUp's library
  python3 build.py intent         every wish and decision, and how it stands on this very design

Files for others are made only from a design that has just passed the gate. Add --out FOLDER to choose where they go.
As long as the house is not finished, they lie there in the folder not-finished.
"""

import argparse
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
SKILL = HERE.parent.parent / "skills/design-buildings/scripts"
sys.path[:0] = [str(SKILL), str(HERE)]

import intent  # noqa: E402 - they lie in the skill
import specification  # noqa: E402
from evidence import fingerprint  # noqa: E402
from pipeline import Build, Step, rehearse  # noqa: E402

GATE = ("concrete rules", "bars", "house checks", "quantities and costs")
BY_HAND = (
    "planted faults",
    "planted faults in the design",
    "planted fault in the bars",
    "second solver",
    "other soil, other earthquakes",
    "files against each other",
)


class Home(Build):
    def __init__(self, out, keep=False):
        super().__init__(HERE, out, (SKILL, HERE, HERE / "structure"), keep)
        self.model, self.bars, self.frame = (self.out / f"skylight-house{part}.json" for part in ("", "-structure", "-frame"))

    def checks(self, model, name="house checks"):
        return Step.of(name, SKILL / "checking.py", model, "home_checks", "--evidence", self.evidence, "--design", self.design)

    def make(self):
        self.run(
            Step.of("home as solids", "house.py", self.model),
            Step.of("bars as solids", "structure/bars.py", self.bars),
            Step.of("frame and loads", "structure/frame.py", self.frame),
        )
        self.design = fingerprint(HERE / "project.json", self.model, self.bars, self.frame)
        print("design", self.design)

    def gate(self):
        self.make()
        self.run(
            Step.of("concrete rules", "structure/concrete.py", proves=True),
            Step.of("bars", "structure/bars.py", proves=True),
            self.checks(self.model),
            Step.of("quantities and costs", "quantities.py", proves=True),
        )
        self.status()

    def status(self):
        self.write_status(GATE, BY_HAND, intent.rooms_of(HERE))

    def sketch(self):
        self.run(Step.of("home as solids", "house.py", self.model))
        self.run(Step.of("sketch for Blender", SKILL / "to_blender.py", self.model, self.out / "sketch-not-checked.glb"))
        print("This is for taste. Nothing in it was tested.")

    def check(self):
        self.gate()

    def intent(self):
        self.gate()
        print(intent.as_text(intent.Intent.read(HERE), self.looks, self.verdicts, self.design))

    def trial(self):
        self.make()
        common = ("--evidence", self.evidence, "--design", self.design)
        self.run(
            Step.of("planted faults", SKILL / "try_checks.py", self.model, "home_checks", "faults.py", *common),
            Step.of("planted faults in the design", "design_faults.py", self.model, *common),
            Step.of("planted fault in the bars", "structure/bars.py", "trial", proves=True),
        )

    def more(self):
        self.make()
        self.run(
            Step.of("second solver", "structure/second_solver.py", proves=True),
            Step.of("other soil, other earthquakes", "structure/concrete.py", "range", proves=True),
            Step.of("light, air, heat, rain, water, energy", "climate.py"),
        )

    def rooms(self):
        self.make()
        names = intent.rooms_of(HERE)
        self.run(*(Step.of(f"room pack {n}", SKILL / "room_packs.py", self.model, "rooms.json", self.out / "rooms", n) for n in names))
        for n in names:
            (self.out / "rooms" / n / "specification.txt").write_text(specification.as_text() + "\n", encoding="utf-8")
            (self.out / "rooms" / n / "brief.txt").write_text(intent.write_brief(intent.Intent.read(HERE), n, self.verdicts) + "\n", encoding="utf-8")
        print(
            f"Write down what an inspector says with: intent.py verdict {HERE} {self.design} LINE inspector holds|fails|unsure WHY. A line that several look at: 'inspector, ROOM'"
        )

    def files(self):
        self.gate()
        self.run(Step.of("pictures", "pictures.py", self.model, self.out / "pictures"))
        tool = SKILL / "sketchup.py"
        self.hand_over(
            lambda to: [
                Step.of("home to SketchUp", tool, self.model, to / "skylight-house.skp"),
                Step.of("bars to SketchUp", tool, self.bars, to / "skylight-house-structure.skp"),
                Step.of("drawings", "sheets.py", to / "drawings.pdf", self.design, self.out / "photos"),
                Step.of("workbook", "quantities.py", to / "quantities.xlsx", self.design),
            ],
            lambda to: [
                self.checks(to / "skylight-house.skp", "checks of the saved SketchUp file"),
                Step.of("files against each other", "compare_files.py", self.model, self.bars, to, self.design, proves=True),
            ],
        )
        self.status()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices="sketch check rehearse trial more rooms files intent".split())
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "out")
    ap.add_argument("--quick", action="store_true", help="ask again only what has changed")
    a = ap.parse_args()
    if a.what == "rehearse":
        return rehearse(Home, Home.sketch, Home.trial, Home.more, Home.rooms, Home.files)
    getattr(Home(a.out.resolve(), a.quick), a.what)()


if __name__ == "__main__":
    main()
