# The stream house

One home for a family of several generations, on a quarter acre of 20 x 50 m between a quiet street and the sea. It is drawn for the coast of northern Queensland, and meant to be moved to other tropical coasts.

![The home in the morning, seen over its pond](result/cover.jpg)

**This is an example of a large home, with every trade drawn.** Beside it stand [the twin house](../twin-house/README.md), steered step by step, and [the skylight house](../skylight-house/README.md), steered little, both for small plots in Indonesia. Nothing in any of them is a rule for another building.

**Draft for review. Not for construction. No engineer or certifier has checked it, nobody has surveyed the land or tested the soil, and most prices are assumed.** The texts of the Australian standards were not read: every value says how it is known.

## What its owner wanted

A home that stays discreet towards the street and has low key comfort inside, for people who prefer quality and do not show it. A pool that looks to the sea, a long table half outside, and a stream with fish that follows the land along the whole home. Rooms that can be cooled. Rooms that change with the family. A small path beside the water, and safety that comes from the home itself and not from fences around everything.

They looked at pictures while it grew, and most of what is good in it began with a short remark: chairs that stood the wrong way round, a pool wall of rock, a path that ended in nothing, a pond that was too deep, an outlet that nobody could tell from a switch, an umbrella with nothing under it. What they said, and what became of it, is in [brief.json](brief.json).

## What it is

- **Three low terraces that step down with the land:** arriving, sleeping, living. Two gentle ramps join them, so that nobody needs a step from the car to a bed or to the table.
- **The stream** springs beside the gate, runs along the way through the home in seven pools and ends in a pond with lilies. Its water is pumped back up. No koi: Queensland forbids them.
- **The court** in the middle gives shade, air and a view to the rooms around it.
- **Living, kitchen and the long table** lie at the lowest terrace, open to each other and to the sea. A second kitchen takes the strong cooking.
- **Above** is one room for work, study or a guest, with a balcony.
- **Three ways to live in it:** as a home, with two suites closed off as an apartment for relatives (a table, a sink and beds, and no hob or fridge of its own), or with an office that visitors reach by the side. All three are furnished, drawn and checked.
- **Rain, sun and storm:** rain water for toilets, washing and garden, panels and a battery for three days without the grid, and a roof that is held down to the piles, link by link.

## The files

`python3 build.py check` calculates the home and asks everything that is asked of it, in about half an hour. `build.py trial` plants faults and tells which checks notice, `build.py more` runs a second solver, and `build.py files` makes the models, the drawings and the workbook, and only when the gate holds. The check recalculates the workbook with LibreOffice and stops without it. The drawings need `pypdf` as well, see `requirements.txt`.

| File in `result/` | What it holds |
|---|---|
| `drawings.pdf` | a walk through the home in pictures, then every trade: plans, sections, details 1:5, garden, ways, what was measured, structure with all bars, water, power, cooling and costs |
| `quantities.xlsx` | every part counted once, prices with their source, fifty years of upkeep |
| `stream-house.json` | the solids as data, for programs |
| `stream-house.skp` | the same for SketchUp 2017 and newer, made of named components on layers. `to_blender.py` turns it into a file for Blender |
| `what-was-checked.txt` | what was looked at on this very design, by whom, and what nobody looked at |
| `reports/` | what each program said |

## What does not hold, or needs a decision

- **The upper room shows from the side.** From the front the street sees nothing of it. Walking past, one sees a little more than half of it at an angle, unless a neighbour's house stands there.
- **The pond is open,** because its owner does not want many fences around the home. Only the pool has glass and gates. Queensland leaves ornamental ponds out of its pool laws, as long as nobody swims in them. A small child who is outside needs somebody with them.
- **The pond gets warm.** The designer's own rough estimate, with assumed weather, is about 34 °C on a still, humid day in January. The sum is not among these files. A hatchery has to say which fish bear that, and how many.
- **An apartment may count as a second dwelling.** The council has to say.
- **It is designed for Cairns only.** For Bali, [reports/structure.txt](result/reports/structure.txt) has a rough calculation of an earthquake: the walls hold, the upper room moves 19 mm and needs stiffer frames, and walls, beams and piles need more steel. For Darwin and Malaysia there are a few notes. Rules and prices have to be asked again in each place.
- **The roof covers 49.7 % of the plot,** and 50 % is the limit that was assumed. The two cars stand in the open behind their gate, because a roof there would come too near to the street.
- **On soft ground the piles are at 95 %** of what they hold, with half of the assumed strength of the soil.
- **Daylight in the kitchen** is half of what a handbook asks for such a room. The lamps are enough.
- **The room for a cyclone** is too small for nine people who want to lie down.
- **Nobody hears the call buttons of the grandparents** when the home is empty.
- **Where one roof runs in over another,** the gutter ends, and the rain is assumed to run on over the lower roof. Nobody has calculated how much, and no detail of the valley is drawn.
- **Nobody can look above the flat ceilings.** Ducts and cables run there, and no hatch is drawn yet.
- **Cables lie 100 mm beside the pipes** in the trench of the side way. Beside the larger ones a guide asks for 300 mm, and there is no room for it.
- **Fifteen plates,** eight switches, six outlets and the intercom, sit in front of the hidden steel that braces the walls, with 18 to 25 mm behind them. Nobody has shown that a box fits there. If none does, each moves by a hand's width.

**Required where it stands, and still open:**

- The energy rating. A new home in Queensland needs seven stars, and 60 of 100 points for the whole home. Nobody has calculated either. Walls, glass and roof may have to change for it.
- The system against termites, with its lasting notice in the meter box, and whether the council names the place for bushfire.
- Whether the council follows a newer code for setbacks than the one that was measured against.
- Where the rain may go in the end. The overflow of the pond and the drains of the walls end half a metre inside the lower boundary.
- The official levels of flood, storm surge and tsunami, and that of the sewer.

## What waits for the owner

The lines under `proposed` in [brief.json](brief.json) are choices of the designer. Nobody has agreed to them.

## A draft beside it: option E

**The wishes changed, and the same home was changed with them,** in a new session and on another computer. `python3 option_e.py FOLDER` builds that version. It changes the data of `plan.py` while it runs, so the checked design stays as it is, and the files in `result/` do not show the draft. **It is for taste. It is not finished, and not for construction.**

Its owner asked for:

- a garage for two by two cars, also for bicycles and for days with guests, in place of the helper's room
- a music room for a piano and drums, and a room for movies and games
- both suites upstairs at the back, so that the reception stays
- a corner for prayer, dedicated to the Holy Family
- more shade over the stream, beside the pool and before the house, and small shrubs down the pond, near the boundary

[`option-e/wishes.json`](option-e/wishes.json) keeps each of them in the owner's words, with what it changes in the brief of the home. **One wish undid another:** with both suites upstairs there is no apartment for relatives on the ground floor any more. What the designer added stands there as well, and is free to go.

**What was asked of it** stands in [`option-e/what-was-checked.txt`](option-e/what-was-checked.txt), for one version of the draft by its fingerprint. `python3 option_e_checks.py FOLDER` asks again and writes that page anew; with `--planted` it plants 24 faults, eleven of which really stood in the draft. CI builds the draft, and fails when the page is about another one.

**Who looked at it:** two inspectors who had not drawn it, one for the ground floor and one for the new storey, and a reviewer of the change. They found what no program and no picture had: a music room without a window, a door to the kitchens 1.89 m high, a roof that ran through the foot of a window, a curtain rail over the candle. [`option-e/verdicts.json`](option-e/verdicts.json) says what they objected to and how it stands now. **8 of the 45 lines of the brief hold,** because most of the house was not asked again, and none of the six rooms holds for the inspectors yet.

**What the owner said to it:**

- Up to 11 % of the new roof may be seen from the street. The check reports anything above 12 %.
- An apartment for relatives was only one use among others, so it may go.
- The level of the entrance gets its toilet back. It stands under the roof of the porch, beside the garage, so the reception keeps its size and the roofs cover no more. The price is a louvre window of the reception to the street, and one post of the porch: its beam spans 2.8 m instead of 2.3 m now.
- Suite 2 has one door only. A second one towards the upper room was measured as well. It would save 0.3 m of the 37 m to the dining table, because every way down is the same stair.

**What still waits for them:** those 37 m, for a distance of 7 m; which side they meant by the other side of the pool; whether the stair to the suites may stay under a roof without walls; and whether they would feel at home in it.

**What nobody has asked yet:** the structure, water, power and cooling of the changed part, sound, the shelter, costs and the two other ways to live there. Four programs of the house run or stop on it without anybody having sorted what they say; the page names them. Still without a place: the machines, the drying yard and a large bin that stood where the garage is, the cupboards for linen and brooms, two exhaust fans whose ceiling carries a floor now, and 15 of the 33 solar panels. When the owner decides for it, the change moves into `plan.py`, the wishes into `brief.json`, and everything is asked again.

## What has to be true before anybody builds

- The land is surveyed, the soil is tested, and the calculation is run again with both.
- An engineer has judged piles, frames, bracing, the holes that cables and cooling lines make in rafters, and the way of the wind into the ground, and a certifier the rules for pools, energy, fire and access.
- The standards were read in their own text. Wherever this design says "quoted" or "assumed", nobody has.
- Prices come from offers. The range that is given is wide.

## How it was looked at

Programs ask thirteen groups of questions of the finished model, most of them for all three ways to live, and every one of these programs was tried with planted faults on this very design. Critics, inspectors for every room and somebody who looked as if they were buying it went through an early version and named 306 findings. Of the 47 that nobody could have accepted, 45 are gone, one is left in part, and one was no finding.

Three of the inspectors came back to the design each time it was frozen, until none of them had an objection left to any room. What they still found near the end were mostly faults that the last repairs had brought in: a rain pipe that had lost its clips, a small lid that lay on the hatch beside it.

Then they were asked about each wish of the owner that no program holds, and about the code. **Three objections stand, and so the home is not finished:** it does not show that it meets the code, because the energy rating and more are missing; the upper room can be seen from the side; and it is designed for one place only. **What each of them says about this version stands in [what-was-checked.txt](result/what-was-checked.txt).**

What this house taught about the recipe is in [friction.md](friction.md).
