# The twin house

One house on two plots of 6 x 15 m, somewhere in Indonesia. A family lives in it as one home. Later it can be split on the border into two homes, and nothing that carries is cut. **It is a draft for review. No engineer has checked it.**

**This is an example.** Its sizes, rooms and materials answer its own plot and its own owner, and none of them is a rule or a default for another building. What holds for every building is in the [guides](../../skills/design-buildings/references), as outcomes.

![Plans of both floors](../../docs/images/plans.jpg)

- **Today:** one front door, a reception across both halves, kitchen and dining on the left, a television room and a bedroom on the right, three bedrooms and a bathroom upstairs in each half, one stair.
- **At the split:** a deck comes out of a framed opening and the second stair goes in; a window becomes a front door; two openings are closed; the right kitchen is connected to pipes that already lie there.
- **Structure for each unit:** a concrete frame of its own, columns of 300 x 300 mm, 75 mm away from each side line.

**Why this case:** plots of 6 x 15 m are quite common in Indonesia. Some families own two side by side, and some developers sell them in pairs on purpose. So the question behind this house comes up often: live on both as one home now, and still be able to give, sell or rent out one half later.

**The site,** as far as it matters: two flat plots next to each other, open to a street with a drain along its edge, neighbours who may build up to both side lines, a yard at the back, a front setback of 2.5 m, 60 % coverage, heavy rain and earthquakes. Where it is stays private. Street level and drain are estimates from a photograph and not surveyed.

[`iterations.md`](iterations.md) retells how it came about, and [`steering.md`](steering.md) tells for every remark what it was for. [`result/`](result) holds everything that came out.

## Run it

`build.py` tells what it can do. `build.py check` takes about 15 seconds, once the Python packages are there; the [front page](../../README.md#start) has the two lines that bring them. The files in `result/` were made with the same commands.

| Data | Holds |
|---|---|
| `project.json` | what is given for the plot, and how each number is known |
| `doors.py`, `services.py`, `objects.py`, `specification.py` | doors and windows, water and power, furniture, what must hold in words |
| `structure/` | frame, concrete design, every bar, drawings, quantities |
| `house.py`, `facade.py`, `roof.py` | all of it as solids |
| `brief.json`, `verdicts.json` | what the owner wants and decided, and what inspectors and an engineer said about which version |
| `layers.py`, `levels.py` | the layers and heights that everything else uses |
| `house_checks/`, `faults.py` | what must hold, one file for each concern, and the faults that prove it |
| `rooms.json` | the rooms, for the inspectors |

Drawings and labels are in Indonesian, because they are for people on site there.

## Close to the limit

Everything at 95 % or more. "SDS" is how hard the ground shakes a short, stiff building at that place, as a share of gravity. "kPa" is the pressure that the soil has to carry: 100 kPa is about ten tonnes on a square metre.

| | Share of the limit | What makes it fail |
|---|---|---|
| hook of the column bars in the roof beam | 250 mm where 249 are needed | a centimetre of carelessness on site |
| pressure under a footing | 99 % | soil of 75 kPa; the design assumes 100, and nobody has tested it |
| columns stronger than beams, at the roof | 1.21 where 1.20 is asked | the usual, thinner cover in those beams |
| overlap of the column bars | 850 mm where 832 are needed | a shorter overlap |
| gap to the neighbour and between the halves | 96 %: the roof moves 72 of 75 mm | an SDS of about 0.83; the design assumes 0.80 |
| hoops at the ends of the roof beams | 65 mm apart where 68 are allowed | hoops set further apart |
| how far a storey leans in an earthquake | 95 % | an SDS of about 0.84 |
| a footing that a column could punch through | 95 %, at A3 | a thinner footing |

## What is open

- **An engineer has taken a first look at the drawings, and has not checked them.** They asked how foundations can be designed without soil data, and found the slab bars of 10 mm every 200 mm too far apart, the bars of columns (16 mm) and beams (13 mm) thin, and side bars missing in the tie beams, which are pulled as well as twisted. The soil is an assumption, as this page says. Slab, columns and beams pass the rules that are programmed, at 67, 42 and 82 % of their strength. **The remark about the tie beams led to three things that are open:**
  - **Nobody had counted the pull in the tie beams.** The frame gives up to 107 kN, which is 27 % of what their bars can take. Pull and bending added up simply reach about 70 %. That was calculated by hand, and is no rule of the build yet.
  - **Their hoops stand too far apart in the middle:** 150 mm, where SNI 2847:2019, 18.13.3.2, allows half the smallest side, 125 mm.
  - **Nobody had calculated twisting.** Two floor beams beside the stair twist with about 4.3 kNm, and have to be designed for it from about 2.0. Their bars are not final. In a beam that is designed for twisting, bars stand at most 300 mm apart around the hoop (9.7.5.1).
  - Side bars as such: 9.7.2.3 asks for them in beams deeper than 900 mm, and the tie beams have 500. The engineer may still want them.
- **For the engineer:** the frame as a whole, how the open front bay twists it, soil, stair, removable deck, canopy, yard walls, railings, lintels, septic pit.
- **For people who move with difficulty** it is not good enough yet. Measured against the Indonesian rule for accessible buildings, taken as a guide: steps of 182 mm where at most 180 are asked and 250 to 270 mm deep instead of 300, 17 steps without a landing instead of 12, a front door of 860 mm clear instead of 900, inner doors of 764 instead of 800, and a step at the entrance without a ramp. A bedroom and a bathroom are on the ground floor.
- **Beds are drawn as bare mattresses,** 140 or 160 by 200 cm. A queen bed that is sold in Indonesia measures 176 x 209 cm with its frame. Tried in copies: as the beds stand now, all four bedrooms fail the check for a 60 cm way. Turned with the head to the window, the two front bedrooms pass. In the places that were tried, bedroom 4 passed with a bed 136 cm wide and not with this one, and bedroom 3 with none that is 209 cm long. The model has not been changed.
- **Tried in use, also in copies:** with people at the table there are 120 cm to the garden doors, and 45 cm behind the chairs at the back. A mattress gets round the stair standing up and not on its long side; a wardrobe has to come in parts. The bedroom doors were not part of that trial. The water tank fits through the front door with 12 cm to spare; a sofa that is 86 cm high and 93 deep does not, unless its legs come off.
- **The left car should be backed in.** The driver sits on the right, and has 98 cm there instead of 24.
- **No place is planned** in the left half for shoes, brooms and suitcases, apart from the room under the stair, and the kitchen has no wall cabinets.
- **Tight places:** 0.61 m past the foot of the beds, as drawn; car doors in bays of 3 m, which the owner accepts; furniture around the turning steps.
- **What the gate does not cover:** the second solver, other soils and earthquakes, the planted faults and the inspectors are run by hand. Some checks of water, power and doors compare with the data that the house was made from, and so do not prove those things from the saved file alone. OpenSees was given the same frame and loads, so it would repeat a mistake in them.
- **No inspector has seen the last version.** The second round looked at the one before the last repairs.
- **The plot is not known.** Earthquake value, soil, street level and drain are assumptions.
