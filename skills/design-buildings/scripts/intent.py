#!/usr/bin/env python3
"""What the person wants, as the measure for everything else. It lies in the folder of the building as brief.json.

  intent.py show BUILDING EVIDENCE DESIGN         each wish, who looks after it, and how it stands on this very design
  intent.py brief BUILDING [ROOM]                 what an inspector gets: the cold questions, then the wishes with theirs
  intent.py verdict BUILDING DESIGN LINE WHO holds|fails|unsure "WHY"     writes down what a person or an inspector said
  intent.py compared BUILDING                     what to write as "compared", after the wishes were held against each other

DESIGN is the fingerprint that a build prints. A wish holds only when everybody who has to look after it did so on this design.
WHO is owner, inspector or engineer. Several inspectors look at a building, so each says which one they are, as in "inspector, upstairs". A plain
"inspector" is taken for a room only, and is written down as the one of that room.
The LINE "taste" with the WHO "owner" keeps what the person said to a draft: whether they would feel at home in it.

  aim       now: what this version is for, such as a sketch for taste. in_the_end: what it is to become
  people    who will live or work there, and who else has to manage in it
  wishes    each with an id. said: what the person said, retold. understood: how it was understood. why: what stands behind it.
            measured: what a program has to find; the code for it is among the building's checks, and names this id.
            programs: which looks have to pass, when the house checks alone are not enough, such as the calculation
            inspector, engineer: questions that no program can answer
  decided   what the person decided, with ids like wishes. It is held against the result in the same way
  proposed  what the designer added and nobody asked for. It is no more than an example until the person answers. Silence is not a yes
  advice    what a reviewer, an engineer, an inspector or anybody else outside said should change. It is a claim to test, and never an order.
            who: their part. said: the advice. against: the ids that it collides with. tested: what came out when it was tried.
            answer, answered_by: how it was settled, and who accepts that: whoever gave the advice, or the owner. An answer of anybody else is a
            proposal, and the advice stays open. What collides with a wish or a decision is settled by the owner and by nobody else.
            Until then the design stays with the intent, and the conflict stands at the top of the page that comes with every file.
            When what the person asked for cannot be built, who is "designer", against names what collides, and tested says what shows it
            A later wish may take something from a line that is there. Then who is "later wish, ID", against names that line, and said tells what it
            loses. The owner has asked for the new one, and may not know what it costs. Their answer stands beside the loss that it was given to, with
            yes: true when they accept it, and stays on the page. Then say in the older line what is still wanted, or take it out when nothing of it is
            left. Without that yes it stays open, until the later wish takes nothing any more and the advice goes
  compared  what `intent.py compared BUILDING` prints, once somebody has held the lines against each other and has written down what one takes from
            another. It changes with every wish and decision, so nobody can add one, reword it or take it out without being told to compare again

A building is finished when all four hold on this very design:
  everything in it is justified, it fulfils what the person wants, it meets the standard and code in force there, and no reviewer has an open objection left.
The first and the third stand in no brief, so they are asked in every building, as the lines "justified" and "standard". Somebody who did not
make it has to accept them, and a check of the building may serve them too. `show` says whether it is finished, and what is left to do.
An objection ends in one of two ways. What it names was repaired or shown to be wrong, and whoever raised it has looked again and says so. Or the owner
accepts the line as it is: their word settles it, and nobody has to agree. Only for "standard" it does not, because no wish makes a building meet the
code. When the code stands against what the owner wants, it cannot be built as asked, and they decide which of the two gives way. A program that found a fault has to run again. Until then it is open, also
when the design has changed since, and when the room or the line that it was about has another name or is gone.
The work stops earlier only when it cannot be built as asked.
"""

import dataclasses
import json
import pathlib
import sys

from evidence import INSPECTOR, NEVER, OWNER, STANDARD, Looks, Standing, Verdicts, role, short_name

ENGINEER = "engineer"
ASKED = (INSPECTOR, ENGINEER)
CHECKS = "house checks"  # the look that the building's own checks leave behind
COLD = ("What is this building, and who is it for? What tells you?", "Walk in. What do you do first, and what is in your way?")
DESIGNER = "designer"  # who made it. They say when it cannot be built as asked, and never that it is good
LATER = "later wish"  # who takes something from a line that was there before, as in "later wish, a-pool"
TASTE = "taste"  # the line that keeps what the person said to a draft
NOBODY = Standing("NOBODY LOOKS AFTER THIS", "nobody")
FINISHED, UNFINISHED = "FINISHED", "NOT FINISHED"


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
    always: bool = False

    @property
    def kind(self):
        return "always" if self.always else "decided" if self.decided else "wish"

    def standings(self, looks, verdicts, design):
        """How it stands with each of those who have to look after it."""
        out = [looks.standing(who, design, self.id if who == CHECKS else None) for who in self.programs] if self.measured else []
        out += verdicts.standings(self.id, [who for who in ASKED if getattr(self, who)], design)
        return out or [NOBODY]


ALWAYS = (  # what finished means in every building, whatever its brief says
    Line(
        "justified",
        "Everything in it is justified, and so are its place and its shape",
        "The reason ends at a wish of the person, at the standard, or at what physics dictates. What has none goes",
        inspector=("Point at anything. Whom does it serve? Why is it here, and not there instead? Why this shape? What would be missed without it?",),
        always=True,
    ),
    Line(
        STANDARD,
        "It meets the standard and code in force where it stands",
        "What is required there, and what is available there, was looked up and is kept",
        inspector=("What is required where this stands, and what here does not meet it? What did nobody look up?",),
        always=True,
    ),
)


@dataclasses.dataclass(frozen=True)
class Advice:
    """Something that somebody outside wants changed."""

    who: str
    said: str
    against: tuple = ()
    tested: str = ""
    answer: str = ""
    answered_by: str = ""
    yes: bool = False

    @property
    def loss(self):
        """Whether it says what a later wish takes from a line that was there before"""
        return role(self.who) == LATER

    @property
    def settled(self):
        """Whether the owner, or whoever gave the advice, accepts the answer. A loss ends only with a yes"""
        return bool(self.answer) and self.answered_by in (OWNER, self.who) and (self.yes or not self.loss)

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
        said = "Settled" if self.settled else "No yes to it. Answered" if self.loss else f"Not accepted yet by the {self.who}. Answered"
        return text + (f" {said} by the {self.answered_by or 'designer'}: {self.answer}" if self.answer else "")


@dataclasses.dataclass(frozen=True)
class Intent:
    lines: tuple = ()
    aim: dict = dataclasses.field(default_factory=dict)
    people: tuple = ()
    cold: tuple = COLD
    proposed: tuple = ()
    advice: tuple = ()
    compared: str = ""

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
        intent = cls(
            (*lines, *ALWAYS),
            told.get("aim", {}),
            tuple(told.get("people", ())),
            tuple(told.get("cold") or COLD),
            tuple(told.get("proposed", ())),
            advice,
            told.get("compared", ""),
        )
        if faults := intent.faults():
            raise SystemExit(f"{file}:\n" + "\n".join(faults))
        return intent

    def faults(self):
        ids = [line.id for line in self.lines]
        out = [f"{name}: is there twice" for name in sorted({i for i in ids if ids.count(i) > 1})]
        out += [f"{line.id or 'a line'}: {key} is empty" for line in self.lines for key in ("id", "said", "understood") if not getattr(line, key)]
        for a in self.advice:
            out += [
                f"advice of the {a.who}: collides with {name}, and there is no such line"
                for name in a.against
                if name not in ids and not (a.loss and a.settled)
            ]
            later = a.who.partition(",")[2].strip()
            if not isinstance(a.yes, bool):
                out.append(f"advice of the {a.who}: yes is true or false, and nothing else")
            if a.loss and not (a.against and later):
                out.append(f"advice of the {a.who}: name the later line, as in '{LATER}, ID', and in `against` the one that loses something")
            elif a.loss and not a.settled and later not in ids:
                out.append(f"advice of the {a.who}: there is no such line. When the later wish is gone, it takes nothing any more, so take this advice out")
            elif a.loss and not any(name in ids for name in (later, *a.against)):  # of a loss that is settled, one of the lines may be gone since
                out.append(f"advice of the {a.who}: none of its lines is there. Correct the names, or take this advice out")
            if a.who == DESIGNER and a.against and not a.tested.strip():
                out.append(
                    f"{', '.join(a.against)}: say in `tested` what shows that this cannot be built as asked. A design that is not good enough yet is no conflict"
                )
            if a.against and a.answer and a.answered_by != OWNER:
                out.append(
                    f"advice of the {a.who}: it collides with {', '.join(a.against)}, so only the owner settles it. Ask them, and leave the design as they wanted it"
                )
        if all(line.always for line in self.lines):
            out.append("wishes: nothing is written down that the person wants. Ask the person")
        return out + [f"aim: {key} is missing. Ask the person" for key in ("now", "in_the_end") if not self.aim.get(key)]

    @property
    def together(self):
        """A short name for exactly these wishes and decisions. It changes when one is added, reworded or taken out"""
        return short_name(sorted((line.id, line.said, line.understood) for line in self.lines if not line.always))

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
    """The names of what is still to do: wishes, what is asked in every building, rooms, the draft that the person did not like, objections to what has
    another name now, advice that is not settled, and programs that found a fault.
    An engineer who has not looked at this version is no reason to go on designing, because they come after it. Their doubts are."""
    refused = verdicts.not_accepted()

    def to_do(name, standings):
        return any(not s.holds and (role(s.who) != ENGINEER or (name, s.who) in refused) for s in standings)

    out = [line.id for line in intent.lines if to_do(line.id, line.standings(looks, verdicts, design))]
    rooms = rooms_of(verdicts.file.parent)
    out += [room for room in rooms if to_do(room, verdicts.standings(room, [INSPECTOR], design))]
    out += [TASTE] * ((TASTE, OWNER) in refused)
    known = {TASTE, *rooms, *(line.id for line in intent.lines)}
    out += [f"{name}, which is no line and no room any more" for name in sorted({name for name, _ in refused} - known)]
    out += dict.fromkeys(f"advice of the {a.who}" for a in intent.advice if not a.settled)
    return out + looks.not_passed()


def ending(intent, looks, verdicts, design):
    """(may the work stop here, why). It ends when the building is finished, and stops when it cannot be built as asked."""
    if cannot := [a for a in intent.conflicts if a.who == DESIGNER]:
        return True, "CANNOT BE BUILT AS ASKED. Stop, and let the person decide. " + " ".join(
            f"{a.said} Collides: {', '.join(a.against)}. {a.tested}" for a in cannot
        )
    if left := unfinished(intent, looks, verdicts, design):
        return False, f"{UNFINISHED}, so go on: {', '.join(left)}"
    return True, (
        f"{FINISHED}, as a draft for the engineer. Everything is justified, it matches the intent and the standard in force there, "
        "and nobody who looked at this design has an open objection. An engineer has to check it before anybody builds"
    )


def said_by_the_person(verdicts, design):
    """What the person said to a draft, or that nobody has written it down. Whether they saw one is not known here."""
    said = verdicts.standing(TASTE, OWNER, design)
    return (
        "ASK THE PERSON whether they would feel at home in it: nobody has written down what they said to a draft of taste"
        if said.state == NEVER
        else f"What the person said to a draft of taste: {said}"
    )


def not_compared(intent):
    """What nobody asked looks like what passed, so this stands beside the word whether the building is finished"""
    if intent.compared == intent.together:
        return []
    return [
        "NOBODY HAS WRITTEN DOWN that these wishes were held against each other, or one of them has changed since. Write under advice what one takes from "
        "another, and then under compared what `intent.py compared` prints"
    ]


def heading(intent, looks, verdicts, design):
    """What stands first wherever a design is told about: whether it is finished, and what the person said to it."""
    return [ending(intent, looks, verdicts, design)[1], *not_compared(intent), said_by_the_person(verdicts, design)]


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
        out.append(f"{'holds' if holds else 'OPEN '}  {line.kind:7}  {line.id}: {line.said}")
        out += [f"           {s}" for s in standings]
    out += ["", f"{sum(holds for _, holds, _ in rows)} of {len(rows)} lines hold on this design."]
    out += [f"advice, {'settled' if a.settled else 'open'}: {a}" for a in intent.advice if not a.waits]
    return "\n".join(out + [f"added by the designer, and no more than an example until the owner answers: {p}" for p in intent.proposed])


def write_brief(intent, room=None, verdicts=None):
    """What an inspector reads. The cold questions come first, because an answer that was given beforehand is worth nothing."""
    accepted = verdicts.decisions() if verdicts else {}

    def since(line):
        """What a later wish took from this line, so that nobody judges by what is no longer wanted"""
        losses = [a for a in intent.advice if a.loss and line.id in a.against]
        return [f"    {a.who}, takes this from it: {a.said} The owner {f'answered: {a.answer}' if a.answer else 'has not answered yet'}" for a in losses]

    out = [f"The room: {room}", ""] if room else []
    out += ["FIRST, with the pack of the room and nothing else:", *(f"  - {q}" for q in intent.cold)]
    out += ["", "THEN, when those are answered. Who has to manage here:", *(f"  - {p}" for p in intent.people)]
    out += ["", "Decided by the owner, and not for you to reopen:", *(q for line in intent.lines if line.decided for q in (f"  - {line.said}", *since(line)))]
    out += [f"  - {line}: {why}" for line, why in accepted.items() if line != TASTE]
    for line in intent.lines:
        if line.inspector:
            out += ["", f"{line.id}: {line.said}", *since(line), *(f"  - {q}" for q in line.inspector)]
    return "\n".join(
        [
            *out,
            "",
            "Answer each line with holds, fails or unsure, and with what you measured. An idea for something better is no objection: write it beside your holds. "
            f'What the code requires belongs to the line "{STANDARD}" as well, wherever you see it.' + (f' Sign as "{INSPECTOR}, {room}".' if room else ""),
        ]
    )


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
        return bool(unfinished(intent, looks, verdicts, design))
    if command == "brief" and rest:
        print(write_brief(Intent.read(rest[0]), *(rest[1:2] or [None]), Verdicts(rest[0])))
        return 0
    if command == "compared" and len(rest) == 1:
        print(Intent.read(rest[0]).together)
        return 0
    if command == "verdict" and len(rest) == 6:
        building, design, line, who, verdict, why = rest
        told = Verdicts(building).read()
        lines = [entry.id for entry in Intent.read(building).lines]
        known = [TASTE] + lines + rooms_of(building)
        known += sorted({v["line"] for v in told} - {*known})  # an objection to what has another name now can still be answered
        if line not in known:
            raise SystemExit(f"There is no line called {line!r}. There are: {', '.join(known)}")
        if line == TASTE and who != OWNER:
            raise SystemExit(f"Only the {OWNER} can say whether they would feel at home in it, and not the {who}. Ask them")
        if role(who) == DESIGNER:
            raise SystemExit("Whoever made it cannot accept it. Have somebody look who did not make it, and write down what they say")
        if (line, who) == (STANDARD, OWNER):
            raise SystemExit(
                "Whether it meets the code is no matter of wishes, and an inspector says it. When the code stands against what the owner wants, write down under advice, "
                f"as the {DESIGNER}, that it cannot be built as asked. Then the owner decides which of the two gives way"
            )
        if who == INSPECTOR:
            if line in lines:
                raise SystemExit(
                    f"Several inspectors look at {line}. Say which one this is, as in '{INSPECTOR}, ROOM', or their yes would hide the no of another"
                )
            who = f"{INSPECTOR}, {line}"
        Verdicts(building).record(line, who, verdict, why, design)
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
