#!/usr/bin/env python3
"""What the person wants, as the measure for everything else. It lies in the folder of the building as brief.json.

  intent.py show BUILDING EVIDENCE DESIGN         each wish, who looks after it, and how it stands on this very design
  intent.py brief BUILDING [ROOM]                 what an inspector gets: the cold questions, then the wishes with theirs
  intent.py verdict BUILDING DESIGN LINE WHO holds|fails|unsure "WHY"     writes down what a person or an inspector said

DESIGN is the fingerprint that a build prints. A wish holds only when everybody who has to look after it did so on this design.
The LINE "taste" with the WHO "owner" keeps what the person said to a draft: whether they would feel at home in it.

  aim       now: what this version is for, such as a sketch for taste. in_the_end: what it is to become
  people    who will live or work there, and who else has to manage in it
  wishes    each with an id. said: what the person said, retold. understood: how it was understood. why: what stands behind it.
            measured: what a program has to find; the code for it is among the building's checks, and names this id.
            programs: which looks have to pass, when the house checks alone are not enough, such as the concrete rules
            inspector, engineer: questions that no program can answer
  decided   what the person decided, with ids like wishes. It is held against the result in the same way
  proposed  what the designer added and nobody asked for. It is no more than an example until the person answers. Silence is not a yes
  advice    what a reviewer, an engineer, an inspector or anybody else outside said should change. It is a claim to test, and never an order.
            who: their part. said: the advice. against: the ids that it collides with. tested: what came out when it was tried.
            answer, answered_by: how it was settled. What collides with a wish or a decision is settled by the owner and by nobody else.
            Until then the design stays with the intent, and the conflict stands at the top of the page that comes with every file.
            When what the person asked for cannot be built, who is "designer", against names what collides, and tested says what shows it

The work ends when the building matches the intent, or stops when it cannot be built as asked. `show` says which, and what is left to do.
Whoever refused a wish, a room or a draft has to look again, and so has a program that found a fault. Until then it is left to do, also when the design has changed since.
"""

import dataclasses
import json
import pathlib
import sys

from evidence import NEVER, Looks, Standing, Verdicts

INSPECTOR, ENGINEER = ASKED = ("inspector", "engineer")
CHECKS = "house checks"  # the look that the building's own checks leave behind
COLD = ("What is this building, and who is it for? What tells you?", "Walk in. What do you do first, and what is in your way?")
OWNER = "owner"
DESIGNER = "designer"  # who says that something cannot be built as asked
TASTE = "taste"  # the line that keeps what the person said to a draft
NOBODY = Standing("NOBODY LOOKS AFTER THIS", "nobody")


@dataclasses.dataclass(frozen=True)
class Line:
    """One wish or decision of the person."""

    id: str
    said: str
    understood: str
    why: str = ""
    measured: str = ""
    programs: tuple = (CHECKS,)
    inspector: tuple = ()
    engineer: tuple = ()
    decided: bool = False

    def standings(self, looks, verdicts, design):
        """How it stands with each of those who have to look after it."""
        out = [looks.standing(who, design, self.id if who == CHECKS else None) for who in self.programs] if self.measured else []
        out += verdicts.standings(self.id, [who for who in ASKED if getattr(self, who)], design)
        return out or [NOBODY]


@dataclasses.dataclass(frozen=True)
class Advice:
    """Something that somebody outside wants changed."""

    who: str
    said: str
    against: tuple = ()
    tested: str = ""
    answer: str = ""
    answered_by: str = ""

    @property
    def waits(self):
        """Whether it collides with the intent, and the owner has not settled it."""
        return bool(self.against) and not self.answer

    def __str__(self):
        text = (
            f"{self.who}: {self.said}"
            + (f" Collides with: {', '.join(self.against)}." if self.against else "")
            + (f" Tried: {self.tested}" if self.tested else "")
        )
        return text + (f" Settled by the {self.answered_by}: {self.answer}" if self.answer else "")


@dataclasses.dataclass(frozen=True)
class Intent:
    lines: tuple = ()
    aim: dict = dataclasses.field(default_factory=dict)
    people: tuple = ()
    cold: tuple = COLD
    proposed: tuple = ()
    advice: tuple = ()

    @classmethod
    def read(cls, building):
        file = pathlib.Path(building) / "brief.json"
        if not file.exists():
            raise SystemExit(f"Nobody has written down yet what the person wants. Make {file}, and show it to them. The top of intent.py tells how")
        told = json.loads(file.read_text(encoding="utf-8"))
        try:
            lines = [Line(**line) for line in told.get("wishes", ())] + [Line(**line, decided=True) for line in told.get("decided", ())]
            advice = tuple(Advice(**a) for a in told.get("advice", ()))
        except TypeError as error:
            raise SystemExit(f"{file}: {error}") from None
        intent = cls(tuple(lines), told.get("aim", {}), tuple(told.get("people", ())), tuple(told.get("cold") or COLD), tuple(told.get("proposed", ())), advice)
        if faults := intent.faults():
            raise SystemExit(f"{file}:\n" + "\n".join(faults))
        return intent

    def faults(self):
        ids = [line.id for line in self.lines]
        out = [f"{name}: is there twice" for name in sorted({i for i in ids if ids.count(i) > 1})]
        out += [f"{line.id or 'a line'}: {key} is empty" for line in self.lines for key in ("id", "said", "understood") if not getattr(line, key)]
        for a in self.advice:
            out += [f"advice of the {a.who}: collides with {name}, and there is no such line" for name in a.against if name not in ids]
            if a.who == DESIGNER and a.against and not a.tested.strip():
                out.append(
                    f"{', '.join(a.against)}: say in `tested` what shows that this cannot be built as asked. A design that is not good enough yet is no conflict"
                )
            if a.against and a.answer and a.answered_by != OWNER:
                out.append(
                    f"advice of the {a.who}: it collides with {', '.join(a.against)}, so only the owner settles it. Ask them, and leave the design as they wanted it"
                )
        if not self.lines:
            out.append("wishes: nothing is written down that the person wants. Ask the person")
        return out + [f"aim: {key} is missing. Ask the person" for key in ("now", "in_the_end") if not self.aim.get(key)]

    @property
    def conflicts(self):
        return [a for a in self.advice if a.waits]

    def gaps(self, served):
        """Where wishes and checks miss each other. served: the ids that the building's checks name."""
        wanted, known = {line.id for line in self.lines if line.measured and CHECKS in line.programs}, {line.id for line in self.lines}
        out = [f"{name}: something has to be measured for this, and no check names it" for name in sorted(wanted - set(served))]
        return out + [f"{name}: a check serves this, and the brief has no such line" for name in sorted(set(served) - known)]


def describe(intent, looks, verdicts, design):
    """[(line, does it hold, [standing])], the wishes first."""
    out = []
    for line in intent.lines:
        standings = line.standings(looks, verdicts, design)
        out.append((line, all(s.holds for s in standings), standings))
    return out


def unfinished(intent, looks, verdicts, design):
    """The names of what does not match the intent yet: wishes, rooms, the draft that the person did not like, and programs that found a fault.
    An engineer who has not looked at this version is no reason to go on designing, because they come after it. Their doubts are."""
    refused = verdicts.not_accepted()

    def to_do(name, standings):
        return any(not s.holds and (s.who != ENGINEER or (name, ENGINEER) in refused) for s in standings)

    out = [line.id for line in intent.lines if to_do(line.id, line.standings(looks, verdicts, design))]
    out += [room for room in rooms_of(verdicts.file.parent) if to_do(room, verdicts.standings(room, [INSPECTOR], design))]
    out += [TASTE] * ((TASTE, OWNER) in refused)
    return out + looks.not_passed()


def ending(intent, looks, verdicts, design):
    """(may the work stop here, why). It ends when the building matches the intent, and stops when it cannot be built as asked."""
    if cannot := [a for a in intent.conflicts if a.who == DESIGNER]:
        return True, "CANNOT BE BUILT AS ASKED. Stop, and let the person decide. " + " ".join(
            f"{a.said} Collides: {', '.join(a.against)}. {a.tested}" for a in cannot
        )
    if left := unfinished(intent, looks, verdicts, design):
        return False, f"NOT FINISHED. The building does not match the intent yet, so go on: {', '.join(left)}"
    return True, "THE BUILDING MATCHES THE INTENT, as far as this design was looked at. An engineer has to check it before anybody builds"


def said_by_the_person(verdicts, design):
    """What the person said to a draft, or that nobody has written it down. Whether they saw one is not known here."""
    said = verdicts.standing(TASTE, OWNER, design)
    return (
        "ASK THE PERSON whether they would feel at home in it: nobody has written down what they said to a draft of taste"
        if said.state == NEVER
        else f"What the person said to a draft of taste: {said}"
    )


def heading(intent, looks, verdicts, design):
    """What stands first wherever a design is told about: whether it is finished, and what the person said to it."""
    return [ending(intent, looks, verdicts, design)[1], said_by_the_person(verdicts, design)]


def unserved(intent, looks):
    """Wishes that have to be measured while no check of the building names them. Known once the checks have run."""
    if looks.standing(CHECKS, "").state == NEVER:
        return []
    return [gap for gap in intent.gaps(looks.lines(CHECKS)) if "no check names it" in gap]


def as_text(intent, looks, verdicts, design):
    rows = describe(intent, looks, verdicts, design)
    out = [f"WAITS FOR THE OWNER, and the design stays as it was wanted: {a}" for a in intent.conflicts]
    out += [f"NOBODY CHECKS THIS: {gap}" for gap in unserved(intent, looks)]
    out += [f"Now: {intent.aim['now']}", f"In the end: {intent.aim['in_the_end']}", f"Design: {design}", ""]
    for line, holds, standings in rows:
        out.append(f"{'holds' if holds else 'OPEN '}  {'decided' if line.decided else 'wish   '}  {line.id}: {line.said}")
        out += [f"           {s}" for s in standings]
    out += ["", f"{sum(holds for _, holds, _ in rows)} of {len(rows)} lines hold on this design."]
    out += [f"advice, {'settled' if a.answer else 'open'}: {a}" for a in intent.advice if not a.waits]
    return "\n".join(out + [f"added by the designer, and no more than an example until the owner answers: {p}" for p in intent.proposed])


def write_brief(intent, room=None):
    """What an inspector reads. The cold questions come first, because an answer that was given beforehand is worth nothing."""
    out = [f"The room: {room}", ""] if room else []
    out += ["FIRST, with the pack of the room and nothing else:", *(f"  - {q}" for q in intent.cold)]
    out += ["", "THEN, when those are answered. Who has to manage here:", *(f"  - {p}" for p in intent.people)]
    out += ["", "Decided by the owner, and not for you to reopen:", *(f"  - {line.said}" for line in intent.lines if line.decided)]
    for line in intent.lines:
        if line.inspector:
            out += ["", f"{line.id}: {line.said}", *(f"  - {q}" for q in line.inspector)]
    return "\n".join([*out, "", "Answer each line with holds, fails or unsure, and with what you measured."])


def rooms_of(building):
    file = pathlib.Path(building) / "rooms.json"
    return list(json.loads(file.read_text(encoding="utf-8"))["rooms"]) if file.exists() else []


def main(arguments):
    command, *rest = arguments or [""]
    if command == "show" and len(rest) == 3:
        building, folder, design = rest
        intent, looks, verdicts = Intent.read(building), Looks(folder), Verdicts(building)
        print(as_text(intent, looks, verdicts, design))
        print("", *heading(intent, looks, verdicts, design), sep="\n")
        return bool(intent.conflicts) or bool(unfinished(intent, looks, verdicts, design))
    if command == "brief" and rest:
        print(write_brief(Intent.read(rest[0]), *rest[1:2]))
        return 0
    if command == "verdict" and len(rest) == 6:
        building, design, line, who, verdict, why = rest
        known = [TASTE] + [entry.id for entry in Intent.read(building).lines] + rooms_of(building)
        if line not in known:
            raise SystemExit(f"There is no line called {line!r}. There are: {', '.join(known)}")
        if line == TASTE and who != OWNER:
            raise SystemExit(f"Only the {OWNER} can say whether they would feel at home in it, and not the {who}. Ask them")
        Verdicts(building).record(line, who, verdict, why, design)
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
