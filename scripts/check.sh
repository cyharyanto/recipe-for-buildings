#!/usr/bin/env bash
# Everything that can be checked without SketchUp and Blender. CI runs exactly this. About a minute.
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

echo "== tests"
for t in tests/test_*.py; do "${py[@]}" "$t" >"$work/log" 2>&1 || bad "$t" "$(cat "$work/log")"; done

echo "== the twin house: frame, bars, house, and whether its checks notice faults"
"${py[@]}" examples/twin-house/build.py check --out "$work/house" >"$work/log" 2>&1 || bad "the twin house" "$(cat "$work/log")"
grep '==' "$work/log"
"${py[@]}" examples/twin-house/build.py trial --out "$work/trial" >"$work/log" 2>&1 || bad "the trial of its checks" "$(cat "$work/log")"
grep '==' "$work/log"
python3 - "$work/house/twin-house.json" examples/twin-house/result/twin-house.json <<'PY' || bad "examples/twin-house/result shows another house than the data" "make it anew, see AGENTS.md"
import json, sys
def same(a, b):  # another processor may round the last digit differently
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return abs(a - b) < 1e-6
    if isinstance(a, list): return isinstance(b, list) and len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, dict): return isinstance(b, dict) and a.keys() == b.keys() and all(same(v, b[k]) for k, v in a.items())
    return a == b
sys.exit(not same(*(json.load(open(f, encoding="utf-8")) for f in sys.argv[1:])))
PY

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
  git ls-files -z --cached --others --exclude-standard | grep -zv '^examples/twin-house/result/' | tar --null -T - -cf - | tar -C "$work/manifest/recipe" -xf -
  report="$(introspection check --non-interactive --work-dir "$work/manifest" 2>&1)" || bad "recipe format" "$report"
  tail -1 <<<"$report"
else missing "the recipe format" "npm install -g @introspection-ai/cli"; fi

echo "== only our own work, and nothing private"
files="$(git ls-files --cached --others --exclude-standard)"
# Standards, libraries, models, textures and fonts of others stay out. Our own pictures and results have their own places.
found="$(grep -iE '\.(pdf|skp|xlsx?|docx?|glb|gltf|blend|fbx|obj|dll|exe|zip|7z|png|jpe?g|webp|gif|tiff?|hdr|exr|ttf|otf|npz)$' <<<"$files" | grep -vE '^(docs/images/[a-z0-9-]+\.jpg|examples/twin-house/result/[a-z-]+\.(pdf|skp|xlsx|glb|jpg))$' || true)"
[ -z "$found" ] || bad "files that do not belong in public:" "$found"
R='/ro''ot/'; G='generated with'' \[?(claude|codex|chatgpt|copilot|cursor|gemini)|claude\.ai/code/''session'; C='co-author''ed-by:'   # in parts, so that this file does not match itself
search() { git grep --untracked -nIiE "$1" -- . || true; }
found="$(git grep --untracked -nIE "(/home/[a-z][a-z0-9_-]*/|/Users/[A-Za-z][A-Za-z0-9_-]*/|[A-Z]:[\\\\/]+Users[\\\\/]+[A-Za-z]|/mnt/[a-z]/Users|$R)" || true)"
[ -z "$found" ] || bad "personal paths:" "$found"
found="$(search "(BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}|sk-[A-Za-z0-9_-]{20})")"
[ -z "$found" ] || bad "secrets:" "$found"
found="$(search "($G|$C)"; git log --format='%h %B' 2>/dev/null | grep -iE "($G|$C)"; printf '%s\n%s\n' "${PR_TITLE:-}" "${PR_BODY:-}" | grep -iE "($G|$C)" || true)"
[ -z "$found" ] || bad "agent attribution:" "$found"
for x in examples/twin-house/result/*.xlsx; do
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
