"""Everything that acts on a part is answered, or said to be open.

A program tests the rules that somebody thought of. This table turns the question round: for each kind of part, and each thing that can act on it,
who answers? An empty field is a fault, because nobody has thought about it. An open field is honest: it goes on the page that comes with every file.
"""

import dataclasses

BENDING, SHEAR, PULL, TWIST, SAG, CRACKS = ACTIONS = ("bending", "shear", "push and pull", "twisting", "sagging", "cracks")
OPEN = "?> "  # begins a line that says what nobody has answered; pipeline.py carries it to the page of what was checked


@dataclasses.dataclass(frozen=True)
class Rule:
    """Calculated: by which rule or ratio."""

    by: str


@dataclasses.dataclass(frozen=True)
class Small:
    """Too small to design for, with the number that shows it, or no such action, with the reason."""

    why: str


@dataclasses.dataclass(frozen=True)
class Open:
    """Nobody has calculated it."""

    what: str


def empty(table, parts, actions=ACTIONS):
    """Fields that nobody has thought about."""
    return [f"{part}: {action}" for part in parts for action in actions if action not in table.get(part, {})]


def as_text(table):
    lines = []
    for part, answers in table.items():
        for action, a in answers.items():
            if isinstance(a, Open):
                lines.append(f"{OPEN}{part}, {action}: {a.what}")
            else:
                lines.append(f"{part}, {action}: {a.by if isinstance(a, Rule) else a.why}")
    return "\n".join(lines)
