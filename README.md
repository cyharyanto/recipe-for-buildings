# Design a building with an AI assistant

*For AI assistants: open [`skills/design-buildings/SKILL.md`](skills/design-buildings/SKILL.md) and follow it.*

![Two joined houses in a Japanese and Scandinavian style, white walls and light wood, under a dark metal roof at the end of the day](docs/images/cover.jpg)

*The first building made with this recipe: one house on two plots that can be split into two homes later. The picture is an illustration of one possible facade. It is rendered from the same model as the drawings.*

## The goal

**Anyone can start from a good first design, and the engineer starts from a high baseline.**

Most small buildings begin with intuition, with a neighbour's plan, or with whatever the site patched last time. Proper architecture and civil engineering come late, or never, because they seem out of reach.

This recipe brings the questions, the order, the calculations and the checks of good practice to that first sketch. You bring what you want and what you see. The engineer receives drawings and calculations that they can read and argue with: the clashes that a program can find are gone, the assumptions are written down, and so is what nobody has calculated. Their time goes into judgement.

**Local taste, global standard:** the house belongs to its place, its climate and the people in it, and the care behind it is the same everywhere.

**Limit: it does not replace the engineer.** What comes out is a draft for review. Nobody should build from it before a licensed engineer has checked, corrected and signed it, and the local office has agreed.

## Why: a picture is not a plan

Today many people ask an AI for a picture or a film of their dream house and bring that to an engineer. It looks finished, and nobody can work with it. The engineer has to begin again, and has to explain why the dream cannot stand.

**So this recipe makes what an engineer can open, measure, change and check:**

| An AI picture of a house | What comes out here |
|---|---|
| looks like a building | is one, with real sizes and materials |
| cannot be measured | drawings to scale, a model in metres |
| cannot be changed, only made again | components and data: one changed is every copy changed |
| hides what does not work | says what fails, what is close to its limit, and what nobody has calculated |
| ends the conversation with the engineer | begins it, with the calculation rule by rule |

The AI works here as a draughtsman, a calculator and a checker who never gets tired, and leaves behind sources that ordinary tools can open. There is a beautiful picture as well. It comes last, and it is rendered from the same model that was calculated.

## Why the playbook is enforced, and not only advised

Advice is forgotten under pressure, by people and by AI. A plan that cannot be built often looks as convincing as one that can. So good practice stands in the way here, instead of on a page:

- **Taste comes first, and is free.** A first sketch, or three of them, takes minutes. It is neither checked nor finished, and says so. Nobody has to defend an idea before they have seen it.
- **Then scripts stop the work.** Files for others are made only from a design that has just passed its checks. When one fails, no file appears.
- **Checks are tested with planted faults,** so that a pass means something.
- **Reviewers look at what no script can judge:** an inspector for each room, and rubrics for how the assistant worked.
- **Every wish and decision is held against this very design.** Each says who looks after it: a program, an inspector or the engineer. When the design changes, a yes to the earlier one no longer counts, and a no stays until whoever said it has looked again. Advice from outside is tested against the same wishes, and what collides goes to the owner. A page that goes out with every file names what is open and why, and says at its top whether the building matches the intent. Until it does there is no reason to stop, unless it cannot be built as asked. Then the person decides.
- **A number of a country or a plot without a source is refused.**

This lowers the probability of a draft that cannot be engineered. It does not bring it to zero. **What it should make possible:** somebody without engineering knowledge arrives at a draft that is good enough to work on, and a small engineering team takes it from there, round by round, until it can be built.

## People see and decide. The AI checks, every time.

| | |
|---|---|
| **You** | say what you want, look at each version, and say what strikes you. "Weird" is enough. You decide |
| **The AI** | tests your idea, finds every other case of what you noticed, repairs them, and checks the whole building again after every change. Nobody has to say the same thing twice |
| **Inspectors with fresh eyes** | walk through every room, as somebody who has to live there |
| **A licensed engineer** | judges the assumptions, corrects, and signs |

One person's eye steered the first building, and nearly every find that mattered began with a short remark. [Ten questions of that eye](skills/design-buildings/references/the-eye.md) are written down, so that the AI asks them of every version. They are a beginning and not the limit. New eyes add new questions.

```mermaid
flowchart TD
    you["You look, doubt, propose, decide"] --> ai["The AI looks for the kind behind the remark"]
    ai --> repair["Repairs every case of it"]
    repair --> check["Writes a check, and proves that it notices"]
    check --> all["Runs all checks after every change"]
    all --> rooms["An inspector in every room"]
    rooms --> you
    all --> engineer["The engineer gets a draft without clashes"]
```

## Who it is for

- **A family with a plot,** who want to know what fits on it before they pay for drawings.
- **A builder** who gets a wish and a photograph, and has to say what it needs.
- **Somebody with an old house or a shop,** who wants to add a floor, split it or change its use.
- **An engineer or architect,** who would like clients to arrive with better questions, and to spend less time on clashes.

## See the first building

![Plans of both floors with furniture, door swings and dimensions](docs/images/plans.jpg)

| Every bar is drawn, and tested against every other | What a drain does under the floor |
|---|---|
| ![Two frames with all their reinforcing bars](docs/images/bars.jpg) | ![Water and drain pipes on the plans of two floors](docs/images/water.jpg) |

Everything is public, in [`examples/twin-house/result`](examples/twin-house/result):

| File | What it is |
|---|---|
| [`drawings.pdf`](examples/twin-house/result/drawings.pdf) | cover and 24 sheets in Indonesian: plans, structure, bars, water, power, network, specification |
| [`quantities.xlsx`](examples/twin-house/result/quantities.xlsx) | materials with live formulas, bars to cut, a list for customer requests |
| [`twin-house.skp`](examples/twin-house/result/twin-house.skp) | the house for SketchUp 2017 and newer, made of components, with the facade as a layer |
| [`twin-house-structure.skp`](examples/twin-house/result/twin-house-structure.skp) | the frame of one unit with every bar |
| [`twin-house.glb`](examples/twin-house/result/twin-house.glb) | the same house for Blender, made from the SketchUp file |
| [`reports/`](examples/twin-house/result/reports) | the calculation rule by rule, the second solver, other soils and earthquakes, the checks, and 21 faults planted to test some of them |

How it came about is there too: [the conversation, round by round](examples/twin-house/iterations.md), with its detours and mistakes, and [what each remark of its owner was for](examples/twin-house/steering.md), with the outcome behind it. It took 58 short messages.

## What is a rule here, and what is not

| | What it is | Where it lives |
|---|---|---|
| **Outcome** | what must hold in every building, and why | [the skill](skills/design-buildings/SKILL.md) |
| **Mechanism** | guidance on how to reach it, and tools. A better way is welcome | the skill, and its `scripts/` |
| **Example** | what one building did. Nothing in it is a rule for yours, and the recipe holds none of its details | `examples/` |

## Standards

**The numbers of a country are data with a source, apart from the method.** [Indonesia](examples/standards/indonesia.json) is the first, and part of the first example.

**Other countries, regions and languages are meant to follow,** and the [roadmap](ROADMAP.md#more-countries-regions-and-languages) says what that takes beyond a standard: climate, local rules, units, what is sold there, and how people live.

## Bring whatever you have

The building, the decisions and the project stay yours, whichever AI you use, and also when you stop using one. What you bring decides how far you get, and **never how much is asked of the building:** what could not be calculated or checked is told as open, and not passed or called finished.

Today the recipe needs an assistant that can run programs. To begin with a phone and an ordinary chat is not possible yet, and stands near the top of the [roadmap](ROADMAP.md).

## What you need

- **To design, calculate, check and draw:** Python 3.10 or newer and [uv](https://docs.astral.sh/uv/). Any computer.
- **For a SketchUp file:** Windows, or WSL on Windows, and SketchUp's own library from [its makers](https://developer.sketchup.com). SketchUp itself is not needed to write the file.
- **For a picture like the one above:** [Blender](https://www.blender.org) as a Python package, about 1 GB of free models and textures, and a graphics card if you have one.
- **An AI assistant** that runs commands and can look at images. Bring the one you like.

This looks at your computer, says what is missing, and changes nothing:

```sh
python3 skills/design-buildings/scripts/doctor.py
```

**Tested only with** WSL2, one house, one standard and Claude Code. Its owner opened a version of the model in SketchUp; the drawings have not been used on a site.

## Start

**Without any technical knowledge:** open an AI assistant that can work with files on your computer, such as Claude Code, and say:

> Get the recipe at https://github.com/cyharyanto/recipe-for-buildings and follow it. We have a plot, and this is how we want to live. What could we build?

It fetches what it needs, asks before it installs anything, and begins with a few questions in plain words and a first sketch.

**Bring the rules and the survey along with the dream, if you have them.** The checks are only as good as what they check against. Useful are the building rules of your town or estate, a soil test, a measured plan of the plot, or a few photographs and the height of the last flood. When you have none of these, it asks, and tells you in plain words what it takes for granted instead. **It stays on the safe side: rather too strong than too weak, unless data say otherwise.** Every such value is marked in the files, with what to have tested before anybody builds.

**With git** (2.42 or newer, because this repository uses the newer SHA-256 format): clone this repository, start your assistant in its folder, and describe what you want.

To see the first house being calculated and checked:

```sh
uv venv && uv pip install -r skills/design-buildings/scripts/requirements.txt
.venv/bin/python examples/twin-house/build.py check
.venv/bin/python examples/twin-house/build.py trial
```

## How good is it?

One building has been designed with it. No engineer has checked that design yet. [The example's page](examples/twin-house/README.md) lists what is close to its limit and what is open.

## For technical users

| Folder | What it is |
|---|---|
| `skills/design-buildings/` | outcomes, guidance and tools, as an [Agent Skill](https://agentskills.io) |
| `examples/` | everything specific: a complete building with its data, calculation, checks, drawings and result, and the numbers of its country |
| `agents/`, `prompts/`, `judges/`, `SYSTEM.md` | the default agent, the room inspector, starting points, rubrics and the rules for every run, as a [recipe](https://github.com/introspection-org/recipes/blob/main/docs/recipe-format.md) |
| `scripts/check.sh` | every check that works without SketchUp. CI runs those that a change can affect |

## Contributing

Reports and pull requests are welcome from people and their agents. Especially useful: **an engineer's eye on the example,** a standard of another country, and a building of your own. [CONTRIBUTING.md](CONTRIBUTING.md) explains how.

## Thanks

To a civil engineer who guided what to look for, and to [irvan-putra](https://github.com/irvan-putra) for the idea of [universal design](ROADMAP.md), [#5](https://github.com/cyharyanto/recipe-for-buildings/issues/5) and [#6](https://github.com/cyharyanto/recipe-for-buildings/pull/6).

This recipe follows the shape of [recipe-for-unreal-engine](https://github.com/cyharyanto/recipe-for-unreal-engine). SketchUp files are read with [openskp](https://github.com/iamahsanmehmood/openskp). The frame is compared with [OpenSees](https://opensees.berkeley.edu). The picture uses models, textures and a sky from [Poly Haven](https://polyhaven.com) under CC0, listed in [`assets.csv`](examples/twin-house/render/assets.csv), and the typeface Jost by Owen Earl.

This is an unofficial project. SketchUp is a trademark of Trimble, which has no part in it. No file of Trimble's is in this repository, and no text of a standard.

## License

[MIT](LICENSE). It comes without any warranty, and that matters more for a building than for a program.
