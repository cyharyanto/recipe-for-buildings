"""The recipe holds outcomes and guidance. Whatever is specific belongs to an example and never stands in the recipe. Needs nothing installed.

No list of forbidden words is kept here, because it would never end: what the examples have placed in their buildings says which words are theirs.
"""

import json
import re

import support

SKILL = support.ROOT / "skills/design-buildings"
TEXTS = [SKILL / "SKILL.md", *SKILL.glob("references/*.md"), support.ROOT / "SYSTEM.md", support.ROOT / "ROADMAP.md"]
TEXTS += [f for folder in ("prompts", "judges", "agents", ".claude/agents") for f in (support.ROOT / folder).iterdir() if f.is_file()]
ORDINARY = set(  # words in the names of an example's things that say something else in the recipe
    "the and one two three with over under left back open data space hand family living table frame structure room unit light turn set stop range fixed "
    "high low solid below night outlet front length profile cover store corner future access floor wall column beam slab roof screen base gate stand lines down small call inspection led".split()
)


def words(text):
    return set(re.findall(r"[a-z]{3,}", text.lower()))


def things():
    """What the examples have placed in their buildings, word by word. A name may go on to say what the thing is like or for; the thing itself
    stands before that."""
    found = set()
    for model in support.ROOT.glob("examples/*/result/*.json"):
        data = json.loads(model.read_text(encoding="utf-8"))
        names = [x["name"] for x in (*data.get("components", ()), *data.get("instances", ()))]
        found |= words(
            " ".join(re.split(r",| (?:with|that|for|of|from|in|at|on|by|to|when|where|beside|before|behind|under|over|between) ", name)[0] for name in names)
        )
    assert len(found) > 50, "no example was read"
    return found - ORDINARY


def said_by(tool):
    """What a tool tells about itself, at its top."""
    return re.match(r'(?:#!.*\n)?"""(.*?)"""', tool.read_text(encoding="utf-8"), re.S)[1]


def test_the_recipe_names_no_thing_of_an_example():
    theirs = things()
    said = [(f, f.read_text(encoding="utf-8")) for f in TEXTS] + [(f, said_by(f)) for f in SKILL.glob("scripts/*.py")]
    found = {f.name: sorted(words(text) & theirs) for f, text in said if words(text) & theirs}
    assert not found, f"{found}: these belong to an example. Say what must hold instead"


def test_the_recipe_has_no_size_no_country_and_no_building_of_its_own():
    places = [json.loads(f.read_text(encoding="utf-8"))["name"].lower() for f in support.ROOT.glob("examples/standards/*.json")]
    buildings = [f.parent.name.replace("-", " ") for f in support.ROOT.glob("examples/*/build.py")]
    assert places and buildings
    for f in TEXTS:
        text = f.read_text(encoding="utf-8").lower()
        size = re.search(r"\d+([.,]\d+)? ?(mm|cm|m|m2|kpa|kn|%)(?![a-z0-9])", text)
        assert not size, f"{f.name} has a size: {size[0]}"
        assert not (own := [w for w in (*places, *buildings, "first house") if w in text]), f"{f.name} speaks of {own}"


def test_everything_that_is_named_exists():
    for f in [SKILL / "SKILL.md", *SKILL.glob("references/*.md")]:
        for name in re.findall(r"`((?:references|scripts)/[a-z_/-]+\.(?:md|py))`", f.read_text(encoding="utf-8")):
            assert (SKILL / name).exists(), f"{f.name} names {name}"
    for f in [*support.ROOT.glob("*.md"), *support.HOUSE.glob("*.md")]:
        for link in re.findall(r"\]\((?!http)([^)#]+)", f.read_text(encoding="utf-8")):
            assert (f.parent / link).exists(), f"{f.name} links to {link}"


support.run(globals())
