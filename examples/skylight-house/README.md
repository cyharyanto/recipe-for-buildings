# The skylight house

One home on two joined plots of 6 x 15 m. Later it can become two homes, split exactly on the border. Its family sits under a roof light, two storeys above them.

**This is an example, and it shows what comes out when a person steers little and leaves the rest to the recipe.** [The twin house](../twin-house/README.md) stands beside it, for the same kind of plot, steered step by step. Nothing in either is a rule for another building.

**Draft for review. Not for construction. No engineer has checked it, nobody has surveyed the plot, and most prices are guesses.**

## What its owner said

- **One brief:** the plot, the split later on, and twelve points that a home should meet, such as real sizes, reduced mobility, tropical weather and foreseeable mistakes. Values of the soil could be looked up or made up.
- **Five short remarks after the first complete version:** the drawings should become one PDF like that of the first house. The pictures lacked "human quality". And three about where the bars, the bins, the drying frame and the bare concrete came from: not from the owner, and what comes from the designer is no more than an example.

Everything else was worked out with the recipe. **It was no fresh start, though.** The designer had designed the twin house with the same owner, had written the recipe, and knew what had been said there.

## What it is

- **Two mirrored halves**, 200 mm apart, each with a frame and a raft of its own. Three openings join them today. The split closes these and touches nothing that carries.
- **Below:** guests in front, the family in the middle under a roof light two storeys above them, kitchen in the left half and a table for eight in the right one, all in one space from the street to the garden. Behind lies the bedroom of the grandparents, with a door of its own to the terrace. In front lies a bath for somebody who sits.
- **Above:** two bedrooms, a bath and a laundry in each half.
- **One stair today.** The second one goes in later where the family sits now. No floor has to be opened for it.
- **The wash** hangs on lines above the stair, below a light with louvres, and in a wet week on more lines that come out of a slim case above the family room.
- **No bars and no bare concrete.** One woven steel mesh before each window does what bars and a mosquito screen would do.

## The files

`python3 build.py files` makes the model, the drawings, the workbook and the page of what was checked in `out/`, and only when the gate holds. As long as the house is not finished, they lie in `out/not-finished/`. `build.py trial` and `build.py more` write further reports there. What is published in `result/` was copied from it. The workbook was computed in Excel in between, so that every formula has its value. The pictures come from `render/make.py`, and the drawings take them up when they show the same design.

| File | What it holds |
|---|---|
| `skylight-house.skp` | the home as named components on layers. Layer 17 is there only today, layer 18 only after the split |
| `skylight-house-structure.skp` | concrete and every bar of one half |
| `drawings.pdf` | a cover and 34 sheets, in Indonesian |
| `pictures/` | the home as somebody would see it, made with Blender from the same model |
| `quantities.xlsx` | quantities, costs, bar list, 50 years, energy, carbon |
| `what-was-checked.txt` | what was looked at on this very design, by whom, and what nobody looked at |
| `skylight-house.json` | the same solids as data, for programs |
| `skylight-house.glb` | the home for Blender, made from the SketchUp file with `to_blender.py` |
| `reports/` | what each program said: the calculation rule by rule, a second solver, other soils and earthquakes, light and heat, the checks, and the planted faults |

## What does not hold

The owner is told these, and they stand on sheet G-01:

- **Daylight in the kitchen and in the lower bedroom, when a neighbour builds 8 m high right behind.** No point at one third of their depth sees the sky; walls send back about 2 %. With one storey behind (4 m) both hold. Why: the yard is 2.4 m deep, and the plot, the car and 60 % cover leave no more. Taller windows were tried and change nothing.
- **Getting out of the left car dry and on level ground.** Its front door opens 1.6 to 2.7 m from the street, on ground that rises 1:13, and the roof may begin at 2.5 m. The right car stands the other way round: its front passenger is under cover, and half of that ground is level. Why: nothing may be built before the setback, and the car takes the rest of the 5 m.
- **A way out of the yard when the house burns.** Walls of neighbours on three sides; one waits at most 2.4 m from the house. Why: both plots lie in a row.
- **Cleaning the front gutter, the glass and the sun panels on the roof.** The gutter hangs 3.3 m above a balcony of 0.78 m, and the roof needs a long ladder. Anchors for a line, a mesh against leaves and lids at the foot of both pipes are drawn, a walkway is not. It is work for two trained people. Why: a fixed way up would show in front of the house or shade the panels.

- **Privacy at the door of the lower bath.** It opens to the way beside the sitting places, because every other wall of it is an outer wall, a pipe wall or the border.
- **Water from a blocked drain in a bath.** The floor falls 50 mm to its drain and has no sill, so that wheels roll in. When the drain is blocked, water runs into the hall.

- **The shower tap of the lower bath is 0.9 m from the folding seat.** Who sits there takes the hand shower, and reaches the tap only by leaning forward.

## What waits for the owner

The lines under `proposed` in [brief.json](brief.json) are choices of the designer. Nobody has agreed to them.

## What has to be true before anybody builds

- The soil, the level of the street and the official earthquake value of this plot are known, and the calculation is run again with them.
- An engineer has judged the frame, the raft with its openings for pipes, and what nobody calculated: forces in the plane of the floor, the steel stair, the canopy, the railings, the roof against wind.
- Whoever judges fire safety has accepted one stair, and a yard without a way out.
- Prices come from offers.
- A toilet with its outlet to the wall and a hob of 60 cm have been found in a shop. Most toilets sold here let down through the floor, and many hobs with two burners are 73 to 78 cm wide.

## What the owner saw, and no check did

The first complete version passed 61 checks and two rounds of inspectors, and was a sad place: bars before every window, a steel frame for the wash in the middle of the upper hall, tanks and bins at the door, bare concrete, a red box above a bed, a dark cave for the family. The owner looked at the pictures and said that they lacked "human quality".

None of these things was in the owner's words. They were the designer's own answers to single risks, piled up. Asked again from the outcomes, most of them became one quiet thing that does the work of two or three. Taking away the floor above the family gave it light, and made the split easier.

The home had never been shown to the owner as a draft for taste.

## How it was looked at

Two rounds of seven inspectors, one for each part of the home, who knew nothing of the design. Then, after the owner's remark and the changes that followed, five more, who shared the seven parts among them, and one visitor who was asked only how it feels. What they answered is in [verdicts.json](verdicts.json); the third round is retold there in short.

| | First look | Second look | Third look |
|---|---|---|---|
| Blockers | 9 | 6 | 1 |
| Of these, made by a repair after the look before | - | 4 | 1 |

The blocker of the third look was a sliding gate that let no car out. It had been the designer's answer to a remark of the first inspectors, and nobody had asked for it, so it was taken away and not repaired. After the third look the sitting place was arranged anew as well. Two more inspectors then looked at the street side and at the front of the ground floor of the final design, and found no blocker. The other parts changed little since the third look, and nobody but the designer has seen them again.

Every finding was tested before anything changed. These were left as they are:

- **The table stands in the opening between the halves.** The inspector could not see the second opening in front, 1.8 m wide. With everybody seated, people still get to every place on a way of 600 mm.
- **The main door is 860 mm clear, and not 900.** The regulation asks 900 for public buildings and 800 for all other doors.
- **No circle of 1.5 m fits into the lower bedroom.** A chair of 700 x 1200 mm turns round there and leaves forwards; a check tries it.
- **The kerb of the terrace** was asked for by one inspector and called a hazard by another. It stays, in a light colour, with something to hold on to beside each way through.
- **A tank and a cupboard near the garden wall** may serve an older child as a step. The garden is 0.95 m deep, and everything in it stands near a wall.
- **The wash hangs over the lower flight of the stair.** It comes out of a machine that spins it.

What each repair taught is a question to the whole home now, in [home_checks/found.py](home_checks/found.py), with a planted fault that proves that it notices something.

## Where the numbers come from

Sizes, prices and values of the plot name their source where they stand: `things.py`, `prices.json`, `project.json`. "Our own" means that no source stands behind it.

What the recipe did well and badly here is in [friction.md](friction.md).
