---
name: design-buildings
description: Work out a good first design of a building with the person who wants it, and bring it to a state that an engineer can read, check and go on from. Use when somebody wants to plan, draw, extend, split, check or price a building, or asks what could be built on a plot, even if all they bring is a wish, a photograph or a picture. Use it as well at every later step, such as a remark, a change, a review that came in, or the question whether it can be built.
license: MIT
compatibility: Needs Python 3.10+ and uv. A SketchUp file needs Windows or WSL and SketchUp's own library; a cover picture needs Blender as a Python package. The agent has to be able to look at images. Tested only with WSL2, SketchUp 2017 format, one building and Claude Code.
metadata:
  repository: "https://github.com/cyharyanto/recipe-for-buildings"
  version: "0.0.0"
---

# Design buildings

**The goal:** anyone can make a better initial design, following the healthy and good design standard, so that the engineer works from an already high baseline.

**Why:** people now rely on pictures and films that an AI painted to plan their building, and engineers cannot work on those.

This recipe holds **outcomes**, and **guidance** on how to reach them. What one building did is an **example**. It stays in `examples/` of the repository, and nothing here depends on it.

## Outcomes

1. **The design serves the people it is for, across generations, and can change with them.** *Why:* the life in a building changes, and the building has to follow.
2. **People feel at home in it.** *Why:* a building can pass every check, and somebody still feels weird in it.
3. **It holds as occupied, furnished, ageing, imperfectly maintained and subjected to foreseeable environmental conditions throughout its intended life.** *Why:* a design that works only when everything is new and used exactly as imagined has shown very little robustness.
4. **It fits local taste and suitability, at a global standard.** It follows the standards of its place and what is available there first, and deviates only for a good reason. What people touch can be recognised for what it is, in the form that is usual there. *Why:* what is right in one place is not in another, and the care is the same everywhere.
5. **An engineer can read what comes out, give proper feedback and iterate on it.** It comes as one PDF with the engineering diagrams, and the model beside it. *Why:* somebody without engineering capability gets a good enough draft, and a small engineering team makes it happen. It stays a draft until an engineer has checked it, and says so.
6. **The person's intent wins.** What they want and decide is tracked with its reason, and the result is validated against it. When a reviewer or anybody outside wants something else, the conflict goes to the person. *Why:* nobody should find out later that their wish was silently overridden.
7. **What cannot be traced to the person is no more than an example.** Whatever you add yourself is shown as yours, and is free to go. *Why:* your own answers pile up into a list, and then the design is judged by that list, and no longer by what the person wants.
8. **Everybody can tell what was measured, what was looked up and what was guessed,** and what supersedes it. Without data the design stays on the safe side, rather overbuilt. *Why:* the next person has to see which number was invented.

## When it is finished

**A building is finished when all four hold, on this very version:**

1. **Everything in it is justified,** and so are its place and its shape. Whoever points at something hears whom it serves, why it is here, and why not there. The reason ends at a wish of the person, at the standard, or at what physics dictates.
2. **It fulfils the person's intent.**
3. **It meets the standard and code in force** where it stands.
4. **No reviewer has an open objection left.** A reviewer is somebody who did not make it. An objection says what goes wrong in the building and for whom, or which requirement it misses. A remark on how beautifully the building is shown is none, however true it is, as long as an engineer can read it and it shows what will be built. Neither is one on a use that nobody wants and nobody has to expect. What people will foreseeably do there, also by mistake, counts. An objection ends when whoever raised it has looked again and finds it repaired or shown to be wrong, or when the person decides it: their word settles it. Only whether the standard is met is no matter of wishes: when the code stands against what the person wants, it cannot be built as asked. Reviewers do not vote and do not give orders, and agreement among them never outweighs what the person wants.

*Why:* whoever makes something is satisfied with it too early, and words that nothing holds are forgotten. So the build says whether it is finished, and not the maker. Finished means ready for the engineer, and never approved for building.

- **Go on until then.** Before that there is no reason to stop, and a fault that was written down is still there. A first quick draft is fine on the way. It is not finished, and you tell the person so. *Why:* a better building raises the baseline, and a list of what is wrong with it does not.
- **Stop and escalate when it cannot be built as asked,** for example because requirements conflict with each other or with the code. Say which ones, and what shows that they cannot hold together. *Why:* only the person can change what they want, and a design that is not good enough yet is no conflict.

## Who does what

- **The person** sees and decides.
- **You** do all the repeated checking, so that their eye is free for what no program sees.
- **Reviewers** look with fresh eyes, and hold the gate: without them nothing is finished.
- **The engineer** checks, corrects and signs.

## Guidance

- **Ask early whether there is a site survey,** and tell the person in plain words which default you use without one. Look for the local building rules as well.
- **Stay conceptual when you talk with the person,** until they clearly go to technical details.
- **Let them have a draft of taste first,** without too much checking. Before they see it, ask only what takes minutes and would make it worthless: whether somebody gets into every room, and whether everything stands on something. It says what nobody has asked yet, and that it is not finished. Write down what they said to it: until then the page of what was checked says that they still have to be asked. *Why:* a picture does not show that nobody can enter, and then the person likes what cannot be.
- **Settle early what physics dictates,** because it shapes the architecture.
- **Ask first what costs little and could change the most.** Those who know the trades look before decisions harden, and quick questions come before slow ones. *Why:* what is found late has to be paid for again in everything that was built on it.
- **Go the whole way once, roughly, before any part goes into detail:** from the first draft through every check to the last file, and wherever others will run it. *Why:* a way that nobody has walked to its end breaks at its end, when most depends on it.
- **After a change, ask again only what it can touch, and ask everything before files go to others.** What it can touch is measured, and nobody guesses it. Name the version wherever you tell what was checked, because the sentence outlives the next change. *Why:* quick rounds find more, and one full round at the end leaves no doubt.
- **When the wishes change, hold every line that is there against the new one,** also when the building was finished long ago. Write down what one takes from another, and ask the person. `scripts/intent.py` tells when a line was added, reworded or taken out and nobody has compared them since. *Why:* who asks for one thing rarely has in mind what it costs another, and then an earlier wish is gone without a word.
- **A check asks everything that is in the design,** and says what it left out. What it asks for by name may be gone after a change. Then it says that it could not look, and that is no pass. *Why:* what nobody asked looks like what passed.
- **Whatever excuses a finding is asked like a check.** It says what it excuses and why, it is told how often it was used, and a fault is planted beside it. *Why:* a reason that is too wide hides one group of faults behind the next.
- **Make what is costly once nobody objects any more.** Reviewers can look at the model and at small pictures. *Why:* whatever they find would make the costly things worthless.
- **Decompose into encapsulated units,** and look at the interface of each to the rest.
- **Build from components that can be used again,** with the look as a layer on top of the base building.
- **Test what people will really do there,** with things as large as they really are. Let somebody sit, work and walk there before anything is kept.
- **Ask what if,** beside who, what, when, where, why and how. *Why:* "then it fails" is a good answer as long as nothing is built.
- **Take a remark as one case of a kind.** `references/the-eye.md` has questions of an experienced eye.
- **Send a reviewer into each room,** who looks at it from the human perspective, as a strict building inspector. Validate what they say against the intent before you follow it.
- **Leave aside what does not serve the building.** Say in one line what you left and why, where the reviewer reads it who looks again, and go on. *Why:* a remark can be true and still cost hours that serve nobody.
- **Have others look without waiting to be asked,** and early enough that their answer can still change something: those who know the trades before the layout hardens, somebody in each room once people could live in it, and somebody who looks as if they were taking the building over. A round begins when you are satisfied with the version yourself, and the design stays as it is while they look. Ask them about each wish in the person's own words, and not only about each room. *Why:* every part can be right, and the whole not what was wanted.
- **Measure good enough against something that the person already calls good.** Lay the work beside it, and name the difference.

## The tools

| Tool | What it does |
|---|---|
| `scripts/doctor.py` | tells what this computer has, and what each kind of result needs |
| `scripts/standards.py` | the numbers of a country, with their sources and the weak ones |
| `scripts/plot.py` | what is known about the plot, and what nobody has measured |
| `scripts/solids.py` | walls, slabs and components as solids, in metres |
| `scripts/sketchup.py` | writes a SketchUp file with SketchUp's own library, and has it reopen the file |
| `scripts/read_model.py` | reads a saved file with a program that shares nothing with the writer |
| `scripts/intent.py` | each wish and decision, who looks after it, and how it stands on this design; whether the building is finished, or cannot be built as asked; the brief for an inspector; what somebody said |
| `scripts/actions.py` | who answers for everything that acts on each part: bending, shear, pull, twisting, sagging, cracks. An empty field is a fault |
| `scripts/sizes.py` | which sizes leave the standard, and why |
| `scripts/checking.py` | runs the checks that a building brings, and keeps what they found for each wish |
| `scripts/pipeline.py` | runs the steps of a build, holds the gate, keeps the files of what is not finished or has changed since in folders that say so, and writes what was checked on this design and what was not |
| `scripts/try_checks.py` | breaks the building on purpose, and tells which checks notice |
| `scripts/room_packs.py` | plan, pictures and measured list of each room, for the inspectors |
| `scripts/kept.py` | watches what a step of the build reads, so that a round while you work asks again only what a change can touch |
| `scripts/bar_clash.py` | finds reinforcing bars that share space |
| `scripts/sheet.py` | A3 drawings with title block, dimensions and tables, and a test for overlaps |
| `scripts/to_blender.py` | turns a SketchUp file into one that Blender opens |

`examples/` shows how one building used them.
