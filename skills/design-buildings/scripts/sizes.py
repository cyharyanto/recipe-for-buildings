"""Standard sizes first, then what shops sell there, and anything else only for a good reason that is written down.

A thing that nobody makes is drawn in a second, and then costs a family weeks and money. So each thing that has to be bought gives its size, the
sizes that the standard knows, and, when it leaves them, why: who gains, who makes it, and who agreed. The reason goes out with the checks.
"""

import dataclasses


@dataclasses.dataclass(frozen=True)
class Size:
    name: str
    what: str  # such as "width of the opening"
    value: float  # metres
    standard: tuple  # the sizes that the standard lists
    because: str = ""

    @property
    def is_standard(self):
        return any(abs(self.value - s) < 0.0005 for s in self.standard)

    def __str__(self):
        return f"{self.name}, {self.what}: {self.value * 1000:.0f} mm, where the standard has {', '.join(f'{s * 1000:.0f}' for s in self.standard)}"


def unexplained(sizes):
    """Sizes that leave the standard without a word. Take a standard one, or say `because`."""
    return [str(s) for s in sizes if not s.is_standard and not s.because]


def explained(sizes):
    """Every deviation once, with the things that share it."""
    groups = {}
    for s in sizes:
        if not s.is_standard and s.because:
            groups.setdefault((s.what, round(s.value, 4), s.because), []).append(s.name)
    return [f"{what} {value * 1000:.0f} mm at {', '.join(names)}, because {why}" for (what, value, why), names in groups.items()]
