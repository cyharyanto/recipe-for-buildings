#!/usr/bin/env bash
# Everything that can be checked without SketchUp and Blender.
#   scripts/check.sh                 everything
#   scripts/check.sh --since main    only what the change since main can affect. CI does the same
set -uo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
fail=0
bad() { printf 'FAIL: %s\n' "$1"; [ -z "${2:-}" ] || printf '%s\n' "$2"; fail=1; }

# In CI a missing tool is a failure: a check that did not run must not look like one that passed.
missing() { if [ -n "${CI:-}" ]; then bad "$1 was not checked ($2)"; else echo "skipped $1 ($2)"; fi; }
need=skills/design-buildings/scripts/requirements.txt
if [ -n "${PYTHON:-}" ]; then py=("$PYTHON"); elif [ -z "${CI:-}" ] && command -v uv >/dev/null; then py=(uv run -q --with-requirements "$need" python); else py=(python3); fi
if command -v ruff >/dev/null; then ruff=(ruff); elif command -v uvx >/dev/null; then ruff=(uvx -q ruff@0.15.16); else ruff=(); fi
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# What costs time runs only when the change can affect it. scope.py decides, and what is left out is said aloud.
case "${1:-}" in
  "") scope="$(python3 scripts/scope.py scripts/check.sh)" ;;  # everything
  --since) scope="$(python3 scripts/scope.py --since "$2")" || { echo "cannot compare with $2"; exit 1; } ;;
  --only) scope="${2:-}" ;;
  *) echo "usage: scripts/check.sh [--since REF | --only 'tests NAME ...']"; exit 1 ;;
esac
in_scope() { [[ " $scope " == *" $1 "* ]]; }

echo "== texts and scope"
for t in tests/test_texts.py tests/test_scope.py; do python3 "$t" >"$work/log" 2>&1 || bad "$t" "$(cat "$work/log")"; done

echo "== tests"
if in_scope tests; then
  one() { "${@:2}" "$1" >"$work/$(basename "$1").log" 2>&1 || touch "$work/$(basename "$1").failed"; }
  for t in tests/test_*.py; do
    case "$t" in tests/test_texts.py | tests/test_scope.py) continue ;; esac
    while [ "$(jobs -rp | wc -l)" -ge "$(nproc 2>/dev/null || echo 2)" ]; do wait -n 2>/dev/null || sleep 0.2; done
    one "$t" "${py[@]}" &
  done
  wait
  for f in "$work"/*.failed; do [ -e "$f" ] && bad "tests/$(basename "$f" .failed)" "$(cat "${f%.failed}.log")"; done
else echo "NOT RUN: only words changed, and no test reads them"; fi

for dir in examples/*; do
  name="$(basename "$dir")"
  [ -f "$dir/build.py" ] || continue
  echo "== example $name: its calculation, its checks, and whether they notice faults"
  if ! in_scope "$name"; then echo "NOT RUN: nothing changed that this example stands on"; continue; fi
  # An example whose whole check takes long says in a file "ci" what is asked of it here instead. Its page of what was checked is then bound to its data
  for what in $(cat "$dir/ci" 2>/dev/null || echo check trial); do
    out="$work/$name"; [ "$what" = trial ] && out="$out-trial"
    "${py[@]}" "$dir/build.py" "$what" --out "$out" >"$work/log" 2>&1 || bad "$name, build.py $what" "$(cat "$work/log")"
    grep '==' "$work/log"
  done
  python3 - "$work/$name/$name.json" "$dir/result/$name.json" <<'PY' || bad "$dir/result shows another building than the data" "make it anew, see AGENTS.md"
import json, sys
def same(a, b):  # another processor may round the last digit differently
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return abs(a - b) < 1e-6
    if isinstance(a, list): return isinstance(b, list) and len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, dict): return isinstance(b, dict) and a.keys() == b.keys() and all(same(v, b[k]) for k, v in a.items())
    return a == b
sys.exit(not same(*(json.load(open(f, encoding="utf-8")) for f in sys.argv[1:])))
PY
done

echo "== scripts and data can be read"
for f in scripts/*.sh; do bash -n "$f" || bad "$f"; done
python3 - <<'PY' || bad "data files"
import json, pathlib
for f in [pathlib.Path("package.json"), *pathlib.Path("examples").rglob("*.json"), *pathlib.Path("skills").rglob("*.json")]:
    json.loads(f.read_text(encoding="utf-8"))
PY
if ((${#ruff[@]})); then
  "${ruff[@]}" check -q . || bad "mistakes in Python"
  "${ruff[@]}" format -q --check . || bad "Python layout" "run: ruff format ."
else missing "Python layout" "pip install ruff"; fi

echo "== links and skill"
for l in CLAUDE.md .claude/skills/* .agents/skills/*; do { [ -L "$l" ] && [ -e "$l" ]; } || bad "$l is not a working link"; done
for d in skills/*/; do
  name="$(basename "$d")"
  grep -qx "name: $name" "$d/SKILL.md" || bad "the name in $d/SKILL.md differs from its folder"
  [ "$(wc -l <"$d/SKILL.md")" -lt 500 ] || bad "$d/SKILL.md is too long" "move details to references/"
  if command -v agentskills >/dev/null; then agentskills validate "$d" || bad "skill $d"; else missing "the skill format" "pip install skills-ref"; fi
done

echo "== recipe format"
if command -v introspection >/dev/null; then
  # The checker wants a deployment manifest. This recipe is not deployed, so it gets a temporary one.
  mkdir -p "$work/manifest/.introspection" "$work/manifest/recipe"
  printf 'name: buildings\npath: recipe\ndescription: Check only\n' >"$work/manifest/.introspection/check.yaml"
  git ls-files -z --cached --others --exclude-standard | grep -zvE '^examples/[^/]+/result/' | tar --null -T - -cf - | tar -C "$work/manifest/recipe" -xf -
  report="$(introspection check --non-interactive --work-dir "$work/manifest" 2>&1)" || bad "recipe format" "$report"
  tail -1 <<<"$report"
else missing "the recipe format" "npm install -g @introspection-ai/cli"; fi

echo "== only our own work, and nothing private"
files="$(git ls-files --cached --others --exclude-standard)"
# Standards, libraries, models, textures and fonts of others stay out. Our own pictures and results have their own places.
# A heavy file comes in by a line in .gitignore that names it, and not by accident
found="$(git ls-files -ci --exclude-standard)"
[ -z "$found" ] || bad "files that .gitignore keeps out are in the repository:" "$found"$'\n'"  Take them out with git rm --cached, or name their kind at the end of .gitignore when they are published on purpose"
found="$(grep -iE '\.(pdf|skp|xlsx?|docx?|glb|gltf|blend|fbx|obj|dll|exe|zip|7z|png|jpe?g|webp|gif|tiff?|hdr|exr|ttf|otf|npz)$' <<<"$files" | grep -vE '^(docs/images/[a-z0-9-]+\.jpg|examples/[a-z-]+/result/[a-z-]+\.(pdf|skp|xlsx|glb|jpg))$' || true)"
[ -z "$found" ] || bad "files that do not belong in public:" "$found"
R='/ro''ot/'; G='generated with'' \[?(claude|codex|chatgpt|copilot|cursor|gemini)|claude\.ai/code/''session'; C='co-author''ed-by:'   # in parts, so that this file does not match itself
L='^[^a-z0-9]*(generated|made|created|written) (with|by|using)'' [^a-z0-9]*((github|openai|anthropic|google) )?(claude|codex|chatgpt|copilot|cursor|gemini|devin|jules|aider)( code| opus| sonnet| haiku)?( [0-9.]+)?[^a-z0-9]*(https?:.*)?$'   # a line of its own, as tools put it below a text
search() { git grep --untracked -nIiE "$1" -- . || true; }
found="$(git grep --untracked -nIE "(/home/[a-z][a-z0-9_-]*/|/Users/[A-Za-z][A-Za-z0-9_-]*/|[A-Z]:[\\\\/]+Users[\\\\/]+[A-Za-z]|/mnt/[a-z]/Users|$R)" || true)"
[ -z "$found" ] || bad "personal paths:" "$found"
found="$(search "(BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}|sk-[A-Za-z0-9_-]{20})")"
[ -z "$found" ] || bad "secrets:" "$found"
found="$(search "($G|$C)"; git log --format='%h %B' 2>/dev/null | grep -iE "($G|$C|$L)"; printf '%s\n%s\n' "${PR_TITLE:-}" "${PR_BODY:-}" | grep -iE "($G|$C|$L)" || true)"
[ -z "$found" ] || bad "agent attribution:" "$found"$'\n'"  Take these lines out. In the text of the pull request a person does it on GitHub, because some tools add them again whenever they save it"
# The addresses that agents commit with. A person whose name is Claude has another one
found="$(git log --format='%h %an <%ae>' 2>/dev/null | grep -iE '<(noreply@(anthropic|openai)\.com|cursoragent@cursor\.com)>|\(aider\) <|\+(copilot|[a-z-]*(claude|jules|devin|codex|cursor|gemini)[a-z-]*\[bot\])@users\.noreply\.github\.com>' || true)"
[ -z "$found" ] || bad "an AI is the author of a commit:" "$found"$'\n'"  Name the person whose work it is, in these commits and in no other: git rebase -i, and at each of them git commit --amend --no-edit --author='NAME <ADDRESS>'"
[ "$(git rev-parse --is-shallow-repository 2>/dev/null)" != true ] || echo "NOT LOOKED AT: who wrote the older commits, because this clone does not have them"
for x in examples/*/result/*.xlsx; do
  [ -z "$(unzip -p "$x" docProps/core.xml | grep -oE '<cp:lastModifiedBy>[^<]+' || true)" ] || bad "$x names the person who saved it"
done

echo "== the title and text of the pull request"
if [ -n "${PR_TITLE:-}" ]; then
  grep -qE '^(feat|fix|docs|refactor|test|chore|ci|perf)(\([a-z0-9-]+\))?!?: .{3,}' <<<"$PR_TITLE" || bad "the title is not a Conventional Commit" "$PR_TITLE"
  [ "$(wc -c <<<"${PR_BODY:-}")" -gt 80 ] || bad "the text of the pull request is empty, and it becomes the commit message"
  found="$(grep -nE '<!--|^\|.*\||!\[|<img' <<<"${PR_BODY:-}" || true)"
  [ -z "$found" ] || bad "comments, tables or pictures in the text of the pull request:" "$found"
else echo "no pull request here"; fi

if ((fail)); then echo "CHECKS FAILED"; exit 1; fi
echo "ALL CHECKS PASSED"
