---
name: design-buildings
description: Work out a sound first design of a building with the person who wants it - plot and local rules, climate and earthquake, structure, rooms, doors, stairs, water, power and network - as a SketchUp model of components, a calculated frame down to the bars, drawings, quantities and a picture, and prepare it for the engineer who has to check and sign it. Use when someone wants to plan, draw, extend, split, check or price a house, shop, clinic, school or other small building, asks for a floor plan, a SketchUp file, a structural calculation, reinforcement, working drawings or a bill of materials, even if they only say "what could we build on this plot". Use it as well at every later step - a remark about a room, a changed wall, a review that came in, or the question whether it can be built.
license: MIT
compatibility: Needs Python 3.10+ and uv. A SketchUp file needs Windows or WSL and SketchUp's own library; a cover picture needs Blender as a Python package. The agent has to be able to look at images. Tested only with WSL2, SketchUp 2017 format, one house and Claude Code.
metadata:
  repository: "https://github.com/cyharyanto/recipe-for-buildings"
  version: "0.0.0"
---

# Design buildings

**The goal: anyone can start from a good first design, and the engineer starts from a high baseline.** Most small buildings begin with intuition, a neighbour's plan, or whatever the site patched last time. Many faults are in there before an engineer sees anything: a stair that hits a beam, a bathroom without air, two halves that would strike each other in an earthquake. This skill brings the questions, the order, the calculations and the checks of proper work to that first design.

**Why it matters: a picture is not a plan.** People now bring engineers a house that an AI painted. It has no sizes and no structure, and the engineer has to begin again. So make only what an engineer can open, measure, change and check: a model of components in metres, a calculation line by line, drawings to scale, quantities with formulas, and the data behind all of them. When somebody brings such a picture, take it as a wish. Ask what they like in it, and say early what in it cannot stand. The picture that you make yourself comes last and is rendered from the calculated model.

## Who does what

**People see and decide. The AI checks, every time, without getting tired. The engineer signs.**

- **The person** looks at each version and says what strikes them. One word is enough, such as "weird". They decide what the building is and which risk is worth it.
- **You** find the kind behind each remark, search the whole building for it, repair it, and turn it into a check that runs at every change from then on. Nobody has to say the same thing twice, and nobody has to check by hand what a program can.
- **Inspectors with fresh eyes** walk through the rooms and find what neither of you thought of.
- **A licensed engineer** judges the assumptions, corrects and signs, starting from a design whose clashes are already gone.

`references/the-eye.md` holds ten questions of an experienced eye. Ask them of every version before the person has to. They are a beginning and not the limit.

Paths are relative to this skill's folder. A complete building to learn from is `examples/twin-house` in the repository named above.

## How to take this advice

Keep three things apart, in these guides and in all that you write for a person:

| | What it is | Example of the difference |
|---|---|---|
| **Outcome** | what must hold, for every building, and why. It binds | two parts that move differently in an earthquake do not strike each other |
| **Mechanism** | one way to reach it, tool or size. Replace it when another way passes the same test | a gap, covered by panels that are fixed on one side |
| **Example** | what one building did. Never a rule, never a default | the twin house has 75 mm to each side line, because its roof moves 72 |

- **Never carry a number or a room of the twin house into another building.** Its gap, column size, storey height and plan answer its own plot. Ask which outcome stood behind it, and work that out anew.
- **When the person wants something else, their wish becomes the outcome.** Test the mechanism against that.
- **Say what you would choose, and why.** Then the person chooses.
- **Limits that no wish changes:** the safety of people, the land and rights of neighbours, an honest report, and the engineer's signature before anything is poured.

## Physics before rooms

Rooms are what people ask for first and what should be drawn last. In the first house of this recipe the rooms came first. Then the columns, the earthquake gap, the pipe shafts and the storey height arrived one after the other, and each of them moved doors, stairs and walls that were already agreed. The owner drew the conclusion: these decisions belong much earlier.

So as soon as a sketch has shown what they like, settle a rough version of each, in this order, and test it before you draw the next:

1. **What the person wants,** in their own words, and what may change in ten years.
2. **What the place fixes:** plot, setbacks, coverage, height, neighbours, sun, street level, rain, earthquake, soil.
3. **Where water goes:** the levels of street, ground and floor, and the way out for rain and waste.
4. **What must part or move:** a later split or extension, and gaps for an earthquake.
5. **What carries it:** column grid, spans, storey height, and the room that beams take from the ceiling.
6. **What runs through it:** wet rooms above each other, shafts, the way of air and cables.
7. **Then rooms, doors, stairs and furniture.**
8. **Last, how it looks.** The facade is a layer on a sound building.

`references/before-rooms.md` says for each what should hold and how to test it cheaply.

## First taste, then proof

**Outcome:** **an idea may be tried before it is proved, and nobody mistakes one for the other.** Checks that come too early kill ideas that were worth a second look. Checks that come too late let a plan that cannot be built look finished.

| Stage | What it is for | Checking | What they get |
|---|---|---|---|
| **A sketch for taste** | to find out what they like, in minutes | nothing stops it. Keep three things in mind: roughly inside the lines of the plot, a stair that could fit, walls that could stand above each other | plain models in two or three variants, named as sketches |
| **A working draft** | to settle the building | the bones are tested first, in the order of "Physics before rooms". All checks run after each change, and what fails is listed. It does not stop the talk | the model, and a short list of what does not hold yet |
| **For the engineer** | to be worked on by others | a script holds the gate: its checks pass, or no file appears. Say what the gate does not cover, and whether it was run | drawings, quantities, calculation, models |

- **Say in one line which stage a file is,** and put it into its name: `sketch-not-checked`.
- **In a sketch, name at most the one thing that may not survive,** such as "this open corner will probably need a column". Then let them dream on.
- **A sketch that they like is a wish.** Write down what they like in it, and take that along when physics moves the walls.
- Going back to a sketch is allowed at any time, also for one room of a finished design.
- **Limit:** a sketch is never priced, never drawn to scale for a site, and never sent to the engineer as a design.

## The way of working

### 1. Agree on the building

Look at photographs and drawings of the plot first. Then ask one short round of questions, at most four, with your suggestion first. Ask what would send the work another way: who will live or work there, what may change later, what the local office allows, and what they need at the end (an idea, a model to edit, drawings to price).

**One of the first questions is always: "Has anybody surveyed the plot or tested the soil?"** When they have nothing, say in plain words what you will take for granted instead, and what that means for them. *Example:* "Then I will plan for soft but ordinary ground, and for a strong earthquake. That is enough to see what fits. I plan the foundations rather too large than too small. If a test later finds firmer ground, you may save concrete. If it finds a swamp or loose fill, we have to think again, so have it tested before you pay for anything." The numbers behind it go into `project.json`, and not into the talk.

**Talk about life and consequences first, and about technique when they do.** **Outcome:** a person without technical knowledge understands every question, and what each choice means for them. Say "the house sways, so it needs a hand's width of air to the neighbour", and not "the drift governs the seismic gap". When they answer with kPa, clauses or bar sizes, or say that they build for a living, go there with them at once and give numbers and sources. In doubt, give the plain sentence first and offer the numbers behind it. **Limit:** plain never means less true. A risk or an assumption is told in every language.

**Write down what they want, and hold everything against it.** **Outcome:** no wish and no decision is lost, and nobody believes that one holds when the design has changed since somebody looked. `brief.json` in the building's folder keeps each one: as it was said, how you understood it, **why it is needed**, and who looks after it: a program, an inspector, or the engineer. Show them your reading, because a wrong one is cheapest to correct now. A remark that comes later is a new line. What they decided stands apart from what you proposed, and silence is not a yes. `scripts/intent.py` shows for each line how it stands on this very design. A line that nobody looks after is shown as such.

### 2. Choose the standard, and ask what no standard knows

`scripts/standards.py` shows which countries are there. Indonesia is the first. Each number carries its clause and how it is known: read in the text, quoted by somebody, taken from the family code, or assumed. `references/standards.md` tells how to add a country.

**Survey first, or design for a range.** Some numbers belong to the plot: earthquake values, soil, levels, coverage, setbacks. An engineer settles them on the site before drawing. Ask what the person already has, and what they can look at or measure themselves this week. **For the rest the safe side is the default: rather too strong than too weak, unless data say otherwise.** Take it from `without_data` in the file of the country, calculate a better site as well, and say what a real test could save. Peat, mud, loose fill and moving slopes have no safe default: there the test comes first. Write into `project.json` how each is known: measured, read, told, typical, assumed, chosen or made up. `scripts/plot.py` lists those that nobody has measured, and they go out with every file. `references/before-rooms.md` has the steps.

### 3. Test the bones

Draw boxes: floors, columns, beams, shafts, stair (`references/model.md` has a small building to start from). Calculate the frame while it is still a sketch. A quick answer to "does this storey height still pass?" is worth more now than a full calculation later. `references/structure.md` tells how, and what is not there yet: the frame solver of the example has to be given the geometry of your building, or an engineer's program does it, or you hand over without a structural claim and say so.

Compare several arrangements under the same rules before you fall in love with one, for example four places for the stair, measured by the living space that is left.

### 4. Draw it as a person will use it

Real furniture, real doors with their swing, real devices. **Standard sizes first, then what shops there sell, and anything else only for a good reason that is written down.** Then walk through: come home in the rain, find the switch, carry a mattress up, fall in the bathroom, clean the drain. `references/living.md` has what should hold in each kind of room.

### 5. Show it early, as something they can edit

**Outcome:** **the person sees the whole building early, in the program they use, while a change still costs minutes.** Send the first plain model on the first day, only to learn whether it opens. Build with components, so that one door changed is every door changed. `references/model.md` has the details.

Every remark is one case of a kind. Look for the others before you answer: a sofa in front of one door mostly means that nobody checked the rest. Then make it a check. When they propose something, test it and say what you found, also when it is better than yours. It often is.

### 6. Let programs find what can be measured

You write the checks for this building, because only you know what was agreed. Each one names the wishes that it serves, and says what it saw: a check that looked at nothing does not pass. **Decisions are measured too,** such as "the pillars stay", so that nobody changes them in silence. The example has about fifty to start from: nothing shares space, nothing floats, doors open fully, water falls all the way, every tap has a pipe, a person gets from the door to every bed.

**Then break the building on purpose.** `scripts/try_checks.py` plants faults and tells which ones your checks miss. In the first house a check accepted pipes by their names while the pump was not connected to anything. All checks passed.

### 7. Send an inspector into each room

**Write down what each one said,** with `intent.py verdict`. It counts for the design that they saw, and for no later one.

Fresh eyes, one for each room, each as a strict inspector who also imagines living there. They get a pack from `scripts/room_packs.py` and never your opinion. In the first house two rounds of inspectors found a pump without a pipe to its tank and a balcony rail that a child could climb over, after every check had passed. `references/inspecting.md` has the brief to give them.

Change nothing while they look. Then close every finding: fixed, disproved, or listed as open. Turn each one that a program could have found into a check.

### 8. Calculate it down to the bars

Design to the standard, then draw every bar as a solid and test whether two of them share space, because a hook that does not fit is decided on site by whoever is there. Compute the same frame in a second program. Vary what was assumed.

### 9. Make what others need

**Let a script hold the gate.** Files for others are made only from a design that has just passed the checks of the gate, and nothing appears when one fails. Name what stands outside it, such as a second solver or the inspectors, and say whether that was done for this version. A convincing drawing of something that cannot be built is the fault that this recipe exists to prevent. *Example, twin house: `build.py` of the twin house calculates and checks before each drawing, table and model.*

Drawings, quantities, the model and the picture come from the same data, so they cannot disagree. `references/drawings.md` tells what makes them usable on site and how they are tested.

### 10. Hand it over honestly

Give the engineer four lists: what was assumed, what was checked and how, what is close to its limit, and what nobody has designed yet. Write "draft, not for construction" on every sheet. The person gets the same in plain words, the worst first.

## When to go on, and when to ask

The work goes on until the inspectors or the person are satisfied, for three rounds unless they set another number. Say after each round what is done, what is open, and whether it is getting better.

| Decide, do it, and tell it afterwards | Ask first |
|---|---|
| the order of the work, sizes that one number changes back | what the building is, and what a room is for |
| which fault comes next, another check, another round | giving up something they asked for |
| moving a wall by centimetres to make a door open | moving a wall that changes how a room feels |
| a cautious assumption, marked as one | accepting a risk, such as a check at 99 % |
| advice from outside that serves what they want | advice that collides with a wish or a decision, also when it looks better |
| new file names for every version | installing, buying, publishing, deleting |

**Advice from outside is tested against the intent before anything else.** **Outcome:** nobody finds later that a stranger's remark has replaced what they wanted. Reviewers, engineers, inspectors and other agents see one part, and often rightly. So ask three things of each remark: what is this version for, does the remark serve that, and is it true when it is tried? Write it under `advice` in `brief.json`, with the lines that it collides with. **What collides goes to the person, in plain words: what was advised, what it would give, and what it would cost of their wish.** Until they answer, the design stays as they wanted it. `intent.py` refuses an answer that is not given as the owner's, and an open conflict stands at the top of the page that goes out with every file. It cannot tell who typed the answer. So write the owner's answer only when they gave it, in their sense, and show it to them. *Example, twin house:* a contributor widened a bathroom door for people who move with difficulty. The bedroom door beside it could not grow, and the owner asked who would ever use it. **Limit:** safety is no matter of taste. When advice says that somebody can be hurt, say so at once and first.

Send each version under a new name. The person may have the last one open, or have drawn in it.

To see what this feels like, read `examples/twin-house/iterations.md`: nine rounds, their rhythm, and what should have come earlier.

## The tools

| Tool | What it does |
|---|---|
| `scripts/doctor.py` | tells what this computer has, and what each kind of result needs |
| `scripts/standards.py` | the numbers of a country, with their sources and the weak ones |
| `scripts/plot.py` | what is known about the plot, and what nobody has measured |
| `scripts/solids.py` | walls, slabs and components as solids, in metres |
| `scripts/sketchup.py` | writes a SketchUp file with SketchUp's own library, and has it reopen the file |
| `scripts/read_model.py` | reads a saved file with a program that shares nothing with the writer |
| `scripts/intent.py` | each wish and decision, who looks after it, and how it stands on this design; the brief for an inspector; what somebody said |
| `scripts/actions.py` | who answers for everything that acts on each part: bending, shear, pull, twisting, sagging, cracks. An empty field is a fault |
| `scripts/sizes.py` | which sizes leave the standard, and why |
| `scripts/checking.py` | runs the checks that a building brings, and keeps what they found for each wish |
| `scripts/pipeline.py` | runs the steps of a build, holds the gate, and writes what was checked on this design and what was not |
| `scripts/try_checks.py` | breaks the building on purpose, and tells which checks notice |
| `scripts/room_packs.py` | plan, pictures and measured list of each room, for the inspectors |
| `scripts/bar_clash.py` | finds reinforcing bars that share space |
| `scripts/sheet.py` | A3 drawings with title block, dimensions and tables, and a test for overlaps |
| `scripts/to_blender.py` | turns a SketchUp file into one that Blender opens |

When you do a job by hand for the second time, make it a tool with a test.

## What to read when

- `references/the-eye.md`: at the start, before each version is shown, and when a remark comes in.
- `references/before-rooms.md`: before the first line is drawn.
- `references/standards.md`: before the first number is used, and to add a country.
- `references/structure.md`: before the grid is agreed, and before bars are drawn.
- `references/living.md`: when rooms, doors, stairs, water and power are placed.
- `references/model.md`: before the first SketchUp file.
- `references/inspecting.md`: before you call a version finished.
- `references/drawings.md`: before drawings, quantities or a cover picture.
- `references/lessons.md`: at the start of a session. Add to it what surprises you.
