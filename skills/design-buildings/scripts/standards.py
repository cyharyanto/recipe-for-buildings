#!/usr/bin/env python3
"""The numbers a building has to meet in one country, each with its clause and with how it is known.

  python3 standards.py FILE.json             its numbers, and what was never read
  python3 standards.py FILE.json --weak      only what still has to be looked up in the text itself

Formulas belong to a family of codes and live in the code that calculates. Limits and factors belong to a country and live in a file of its own,
in a folder `standards` beside the buildings that use it. This skill brings none. Code says which family its formulas come from, and stops when a country follows another one: a wrong family gives
numbers that look right.
"""

import json
import pathlib
import sys

KNOWN = {
    "read": "looked up in the text of the standard",
    "quoted": "taken from a paper or page that quotes the standard",
    "family": "from the family code that the standard follows; not looked up in the standard",
    "assumed": "our own assumption",
}
WEAK = ("quoted", "family", "assumed")


class Standard:
    def __init__(self, name, data):
        self.name, self.data = name, data

    def __getitem__(self, key):
        """The number itself. An unknown key stops the run: a standard that says nothing about it is a question for a person."""
        if key not in self.data["values"]:
            raise SystemExit(f"{self.name} has no '{key}'. Look it up in the standard, and add it with its clause to standards/{self.name}.json")
        return self.data["values"][key]["value"]

    def clause_known(self, document, clause):
        """How a clause is known whose limit is a formula. A clause that is not listed stops the run."""
        try:
            return self.data["clauses"][document][clause]
        except KeyError:
            raise SystemExit(f"Nobody has said how {document} {clause} is known. Add it under clauses in standards/{self.name}.json") from None

    def source(self, key):
        v = self.data["values"][key]
        return f"{v['document']}, {v['clause']}"


def faults(name, data):
    """What makes a standard file unusable. A number without a source is worse than no number."""
    out = [f"{name}: '{k}' is missing" for k in ("name", "families", "documents", "values", "ask_for_every_plot") if k not in data]
    for key, v in data.get("without_data", {}).items():
        if key != "about":  # what is taken without a measurement has to say who stands behind it
            out += [f"{name}: without_data {key} has no {k}" for k in ("value", "known", "source", "superseded_by") if v.get(k) in (None, "")]
    for key, v in data.get("values", {}).items():
        out += [f"{name}: {key} has no {k}" for k in ("value", "document", "clause", "known") if v.get(k) in (None, "")]
        if v.get("known") not in KNOWN:
            out.append(f"{name}: {key} is known by '{v.get('known')}'; say one of {', '.join(KNOWN)}")
        if v.get("document") not in data.get("documents", {}):
            out.append(f"{name}: {key} names the document '{v.get('document')}', which is not described under documents")
        elif v.get("known") == "read" and data["documents"][v["document"]].get("seen", "").startswith(("only", "not")):
            out.append(f"{name}: {key} says 'read', but nobody had the text of {v['document']}")
    return out


def find(name, building):
    """The file of a country: standards/<name>.json beside the building, or in a folder above it."""
    here = pathlib.Path(building).resolve()
    for folder in (here, *here.parents):
        if (file := folder / "standards" / f"{name}.json").exists():
            return file
    raise SystemExit(
        f"There is no standards/{name}.json at {here} or above it. The file of a country lies in a folder `standards` beside the buildings that use it"
    )


def load(path, **families):
    """families: name of a part, and the family of codes that the calling code's formulas come from."""
    path = pathlib.Path(path)
    name = path.stem
    data = json.loads(path.read_text(encoding="utf-8"))
    bad = faults(name, data)
    if bad:
        raise SystemExit("\n".join(bad))
    for part, mine in families.items():
        theirs = data["families"].get(part)
        if theirs != mine:
            raise SystemExit(
                f"The {part} formulas here follow {mine}, and {data['name']} follows {theirs}. Write that calculation anew; other limits are not enough"
            )
    return Standard(name, data)


def show(path, weak=False):
    s = load(path)
    for key, v in s.data["values"].items():
        if not weak or v["known"] in WEAK:
            print(f"{key:42} {str(v['value']):>18} {v.get('unit', ''):6.30} {v['known']:8} {s.source(key)}")
    for document, clauses in s.data.get("clauses", {}).items():
        for clause, known in clauses.items() if isinstance(clauses, dict) else ():
            if not weak or known in WEAK:
                print(f"{'a formula in the calculation':42} {'':>18} {'':6} {known:8} {document}, {clause}")
    print("\nHow far each document was seen:")
    for k, d in s.data["documents"].items():
        print(f"  {k}: {d['seen']}" + (f". Still open: {d['still_open']}" if "still_open" in d else ""))
    print("\nAsk for every plot, because no country file can know it:")
    for k, v in s.data["ask_for_every_plot"].items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    show(sys.argv[1], "--weak" in sys.argv)
