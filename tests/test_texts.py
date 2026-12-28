"""What the texts name exists, and guides keep outcome, mechanism and example apart. Needs nothing installed."""

import re

import support


def test_every_guide_that_is_named_exists():
    refs = support.ROOT / "skills/design-buildings"
    for f in [refs / "SKILL.md", *refs.glob("references/*.md")]:
        for name in re.findall(r"`((?:references|scripts)/[a-z_/-]+\.(?:md|py))`", f.read_text(encoding="utf-8")):
            assert (refs / name).exists(), f"{f.name} names {name}"
    for f in [*support.ROOT.glob("*.md"), *support.HOUSE.glob("*.md")]:
        for link in re.findall(r"\]\((?!http)([^)#]+)", f.read_text(encoding="utf-8")):
            assert (f.parent / link).exists(), f"{f.name} links to {link}"


def test_guides_keep_outcome_mechanism_and_example_apart():
    for f in (support.ROOT / "skills/design-buildings/references").glob("*.md"):
        text = f.read_text(encoding="utf-8")
        assert "never a rule" in text, f"{f.name} does not say how to read it"
        assert "For example:" not in text and "What should hold" not in text, f"{f.name} leaves open whose example it is"
        assert "Example" in text or "example" in text


support.run(globals())
