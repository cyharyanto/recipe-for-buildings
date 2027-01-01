"""What was looked at, by whom, and on which version of the design.

A look says nothing about a design that has changed since. So each one is kept with the fingerprint of the design that it saw, and a yes to
another version counts as none. A no stays: a changed design does not answer it until whoever said it, or the program that found it, has
looked again. Programs leave their looks in the folder of the build. What people and inspectors say is kept with the building, in
verdicts.json, because no program can make it again. Several of one kind say which one they are, as in "inspector, upstairs": the yes of one
is no answer to the no of another. What the owner accepts after an objection settles it, except whether the standard is met: no wish can make that true.
"""

import dataclasses
import hashlib
import json
import pathlib

OWNER, INSPECTOR = "owner", "inspector"
STANDARD = "standard"  # the line that asks whether the building meets the standard and code in force
HOLDS, FAILS, EARLIER, NEVER = "holds", "fails", "saw an earlier version", "never looked at"
VERDICTS = ("holds", "fails", "unsure")


def _settled(value):
    """The same value for every computer: another processor may round the last digit differently. Rounded once, a size that ends in a 5 at the
    seventh place would still go up here and down there, so what the processors disagree about is taken off first."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return round(round(float(value), 9), 6) + 0.0
    if isinstance(value, dict):
        return {str(k): _settled(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [_settled(v) for v in value]
    return value


def short_name(data):
    """Twelve signs that change with the content"""
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:12]


def fingerprint(*files):
    """A short name for exactly this design, made from the content of its files and not from their dates."""
    return short_name([_settled(json.loads(pathlib.Path(f).read_text(encoding="utf-8"))) for f in files])


@dataclasses.dataclass(frozen=True)
class Standing:
    """How something stands: the state, who says so, and the words that belong to it."""

    state: str
    who: str
    words: str = ""

    @property
    def holds(self):
        return self.state == HOLDS

    def __str__(self):
        return f"{self.who}: {self.state}" + (f", {self.words}" if self.words else "")


def role(who):
    """What somebody is asked as: "inspector" for "inspector, upstairs"."""
    return who.split(",")[0].strip()


def _read(file, otherwise):
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else otherwise


class Looks:
    """What programs found. One file for each kind of look, such as "house checks"."""

    def __init__(self, folder):
        self.folder = pathlib.Path(folder)

    def _file(self, who):
        return self.folder / (who.replace(" ", "-") + ".json")

    def record(self, who, design, covered, findings):
        """findings: {wish or "": [text]}. A wish without findings still has to be named, or nobody knows that it was looked at."""
        self.folder.mkdir(parents=True, exist_ok=True)
        text = json.dumps(dict(design=design, covered=covered, findings=findings), indent=1, ensure_ascii=False)
        self._file(who).write_text(text + "\n", encoding="utf-8")

    def lines(self, who):
        """The wishes that this look says something about."""
        look = _read(self._file(who), None)
        return sorted(k for k in look["findings"] if k) if look else []

    def not_passed(self):
        """The looks that found a fault when they last ran, on whichever version that was."""
        return [file.stem.replace("-", " ") for file in sorted(self.folder.glob("*.json")) if any(_read(file, {})["findings"].values())]

    def standing(self, who, design, wish=None):
        """How the design stands after this look: all of it, or what belongs to one wish."""
        look = _read(self._file(who), None)
        if look is None or (wish is not None and wish not in look["findings"]):
            return Standing(NEVER, who)
        if look["design"] != design:
            return Standing(EARLIER, who)
        found = look["findings"][wish] if wish is not None else [f for some in look["findings"].values() for f in some]
        return Standing(FAILS, who, f"{len(found)} findings, the first: {found[0]}") if found else Standing(HOLDS, who, look["covered"])


class Verdicts:
    """What people and inspectors said, line by line. A line is a wish of the brief, or a room."""

    def __init__(self, building):
        self.file = pathlib.Path(building) / "verdicts.json"

    def read(self):
        return _read(self.file, [])

    def record(self, line, who, verdict, why, design):
        if verdict not in VERDICTS:
            raise SystemExit(f"A verdict is {', '.join(VERDICTS)}, and not {verdict!r}.")
        entries = [*self.read(), dict(line=line, who=who, verdict=verdict, why=why, design=design)]
        self.file.write_text(json.dumps(entries, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    def not_accepted(self):
        """Each line with who did not say yes to it when they last looked, on whichever version that was, unless the owner settled it since."""
        last = {(v["line"], v["who"]): v for v in self.read()}
        return {key for key, v in last.items() if v["verdict"] != HOLDS and not self.settled(v) and not self._answered(v)}

    def _after(self, entry):
        said = self.read()
        return [v for v in said[said.index(entry) + 1 :] if v["line"] == entry["line"]]

    def _answered(self, objection):
        """An old entry of an inspector who did not say which one: nobody can tell who that was, so whichever inspector looks later answers it."""
        return objection["who"] == INSPECTOR and any(role(v["who"]) == INSPECTOR and v["verdict"] == HOLDS for v in self._after(objection))

    def settled(self, objection):
        """What the owner said to the line of an objection after it was raised, when they accepted it as it is. An objection that comes later is new."""
        if objection["line"] == STANDARD or objection["who"] == OWNER:
            return None
        after = [v for v in self._after(objection) if v["who"] == OWNER]
        return after[-1]["why"] if after and after[-1]["verdict"] == HOLDS else None

    def decisions(self):
        """{line: why} of what the owner accepted as it is, by their last word. Never whether the standard is met"""
        last = {v["line"]: v for v in self.read() if v["who"] == OWNER and v["line"] != STANDARD}
        return {line: v["why"] for line, v in last.items() if v["verdict"] == HOLDS}

    def standings(self, line, asked, design):
        """What those say who have to look at it, and everybody who has an objection."""
        objecting = sorted(who for name, who in self.not_accepted() if name == line)
        kinds = [self.standing(line, who, design, any_of_them=True) for who in asked]
        return list(dict.fromkeys(kinds + [self.standing(line, who, design) for who in objecting]))

    def standing(self, line, who, design, any_of_them=False):
        """The last word of somebody, or of whoever looked last of those who are asked as one kind."""
        said = [v for v in self.read() if v["line"] == line and who == (role(v["who"]) if any_of_them else v["who"])]
        if not said:
            return Standing(NEVER, who)
        last = said[-1]
        if last["design"] != design:
            return Standing(EARLIER, last["who"], f"and said {last['verdict']}: {last['why']}")
        if last["verdict"] != HOLDS and (word := self.settled(last)):
            return Standing(HOLDS, last["who"], f"{last['verdict']}: {last['why']}. Settled by the owner: {word}")
        return Standing(HOLDS if last["verdict"] == HOLDS else FAILS, last["who"], f"{last['verdict']}: {last['why']}")
