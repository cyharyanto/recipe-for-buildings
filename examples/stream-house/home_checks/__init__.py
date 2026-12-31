"""Everything that is asked of the finished stream house, in one table. The gate runs it, and so does the test with planted faults.

Each question is a program of its own that measures the model and ends with an error when it finds something. So that a question cannot be
asked here and forgotten there, both read ASKED: the gate runs each line for the uses it names, and `build.py trial` runs each line that
can plant its own faults once more, with --planted.

serves names the lines of brief.json that a question looks after. A wish that no line serves is reported as one that nobody checks.
"""

import concurrent.futures
import dataclasses
import pathlib
import subprocess
import sys

from checking import Seen, check

HERE = pathlib.Path(__file__).resolve().parent.parent
USES = ("adults", "family", "work")  # the same walls, furnished for three ways to live there
AT_ONCE = 2  # programs side by side. More of them do not end sooner: twelve at once made the computer stand still, and with it whoever works on it
SHOWN = 12  # lines of a program's findings that are repeated here; all of them stand in its report


@dataclasses.dataclass(frozen=True)
class Ask:
    what: str  # what must hold
    program: str
    serves: tuple
    uses: tuple = USES[:1]
    together: bool = False  # one run that sees the models of all its uses at once
    more: tuple = ()  # further arguments; {folder} is where the models lie, {of} is "-family" for the family's model and nothing for the first one
    plants: bool = True  # whether it can plant its own faults

    def runs(self, folder):
        """{name of the run: its arguments}"""
        models = [str(folder / f"{use}.json") for use in self.uses]
        command = ["-m", self.program] if "." in self.program else [f"{self.program}.py"]

        def more(use):
            return [m.format(folder=folder, of="" if use == USES[0] else f"-{use}") for m in self.more]

        if self.together or len(models) == 1:
            return {self.what: [*command, *models, *more(self.uses[0])]}
        return {f"{self.what}, {use}": [*command, model, *more(use)] for use, model in zip(self.uses, models)}


ASKED = (
    Ask("everything is held, down to the ground", "held", ("nothing-floats",), USES),
    Ask("there is ground under every step, and no hole", "whole", ("water-behind-gates", "easy-to-walk")),
    Ask("no two things share a place", "through", ("nothing-floats", "quiet-quality"), USES),
    Ask(
        "everything has a reason, and so has its place",
        "why",
        ("every-thing-has-a-reason", "low-key-comfort", "a-place-to-lie-at-the-pool"),
        USES,
        together=True,
    ),
    Ask(
        "everything stands the right way round and can be used",
        "details",
        ("quiet-quality", "somebody-is-here", "upright-stays-upright", "the-right-way-round"),
        USES,
    ),
    Ask("every size is sold or allowed there, and fills its place", "dimensions", ("sizes-that-exist", "quiet-fence", "water-behind-gates"), USES),
    Ask(
        "one walks everywhere, and no way ends in nothing", "walk", ("easy-to-walk", "water-behind-gates", "discreet"), USES, more=("{folder}/routes{of}.json",)
    ),
    Ask("life works in it", "living_checks", ("generations", "somebody-is-here", "tropical", "room-above", "dining-half-outside"), USES),
    Ask("water comes, goes, and goes round", "wet_checks", ("stream", "water-goes-round", "sustainable"), USES),
    Ask("power, light, data and air", "dry_checks", ("can-be-cooled", "sustainable", "plates-that-one-knows"), USES),
    Ask("no plant helps a child over a fence, and green goes along the path", "planting", ("water-behind-gates", "stream")),
    Ask("the structure stands as it was calculated", "structure.checks", ("fits-several-places",), more=("{folder}/structure-bars.json",)),
    Ask("every part is counted and priced once", "quantity_checks", ("sustainable",), more=("{folder}",)),
)


class Home:
    """The models of one design, and what each program says about them. None needs another, so AT_ONCE of them run side by side."""

    def __init__(self, model):
        self.folder = pathlib.Path(model).resolve().parent
        self.reports = self.folder / "reports" / "asked"
        self.reports.mkdir(parents=True, exist_ok=True)
        pool = concurrent.futures.ThreadPoolExecutor(AT_ONCE)
        self.said = {name: pool.submit(self._ask, name, command) for ask in ASKED for name, command in ask.runs(self.folder).items()}

    def _ask(self, name, command):
        got = subprocess.run([sys.executable, *command], cwd=HERE, capture_output=True, text=True)
        text = (got.stdout + got.stderr).strip()
        if str(self.folder / "routes.json") in map(str, command):  # the drawings show these ways, and need not walk them a second time
            (self.folder / "walk.txt").write_text(got.stdout, encoding="utf-8")
        (self.reports / f"{name.replace(',', '').replace(' ', '-')}.txt").write_text(text + "\n", encoding="utf-8")
        return got.returncode == 0, text.splitlines() or ["said nothing"]


read = Home


def asks(ask):
    @check(ask.what, serves=ask.serves)
    def answer(home):
        for name in ask.runs(home.folder):
            good, lines = home.said[name].result()
            last = next((line[3:] for line in reversed(lines) if line.startswith("=> ")), lines[-1])
            yield Seen(last)
            if not good:
                yield f"{name}: {last}"
                wrong = [line.strip() for line in lines if line.strip() and not line.strip().startswith(("ok ", "PASS ", "noticed "))]
                yield from (f"  {line}" for line in wrong[:SHOWN])

    return answer


for one in ASKED:
    asks(one)
