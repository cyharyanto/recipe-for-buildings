"""No file of the house gives one name twice at its top level: the later one wins without a word, and everybody who meant the first one gets the other.

    names.py             every file of the house
    names.py --planted   is a name that is given twice noticed?

house.py asks before it builds, and stops with the name and both lines. A name that is built up from itself (A = A + B) is one name.
"""

import ast
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


def given(node):
    """The names that a top-level statement gives"""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [] if node.name == "_" else [node.name]  # _ is what nobody calls by name
    targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) and node.value else []
    got = [n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
    used = {n.id for n in ast.walk(node.value) if isinstance(n, ast.Name)} if got else set()
    return [n for n in got if n != "_" and n not in used]


def twice(source, file):
    first, out = {}, []
    for node in ast.parse(source, file).body:
        for name in given(node):
            if name in first:
                out.append(f"{file}: {name} is given at line {first[name]} and again at line {node.lineno}")
            first.setdefault(name, node.lineno)
    return out


def check():
    found = [q for f in sorted(HERE.rglob("*.py")) for q in twice(f.read_text(encoding="utf-8"), str(f.relative_to(HERE)))]
    if found:
        raise SystemExit("\n".join(["one name, one thing. Give one of each pair another name:", *found]))


if __name__ == "__main__":
    if sys.argv[1:] == ["--planted"]:
        got = twice((HERE / "plan.py").read_text(encoding="utf-8") + "\nSLOPE = 0.5\n", "plan.py")
        print(f"{'noticed' if any('SLOPE' in q for q in got) else 'MISSED '}  the slope of the roofs is given a second time: {'; '.join(got)[:120]}")
        sys.exit(not got)
    check()
