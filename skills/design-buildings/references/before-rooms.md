# Before the rooms

*How to read this: an **outcome** holds for every building. A **mechanism** is one way to reach it, and may be replaced by a better one that passes the same test. An **example** is what the twin house did, and never a rule.*

For each point: the outcome, one mechanism, how to tell cheaply, and what happened in the twin house, two joined homes on plots of 6 x 15 m in Indonesia. **Numbers in the examples belong to that house alone.**

## What the person wants, and what may change

**Outcome:** **the building can follow the life of the people in it.** Ask what may change: a home that is split between children, a shop that moves in below, parents who cannot climb stairs any more.

**Mechanism,** one way to get there:

- Decide where a later change happens, and prepare that place now. *Example, twin house: the second stair comes only when the house is split. Its opening is framed today and covered with a deck that comes out, so no beam is ever cut.*
- What is shared today and separate tomorrow gets its own meter, pipe, panel and tank from the first day.
- Ask which room each side can give up. *Example, twin house: the owner's idea of a hallway that starts at the stair moved the loss from two bedrooms to a store and a lounge.*

**How to tell:** draw the building twice, today and after the change, and run every check on both.

## What the place is really like

**Outcome:** **the design stands on what is there, and everybody can see where it stands on a guess.** Why: engineers survey a site before they draw, because soil, levels and earthquake decide foundations, columns and the height of the floor. A family that only wants to know what fits cannot pay for that yet. Both ways are sound, as long as a guess never passes for a measurement.

**Mechanism,** one way to get there. Take the first step that the person can take:

1. **Look, at no cost.** Photographs in all directions, the plot measured with a tape, the height of the street and of the drain against the ground, the mark of the last flood, where the sun stands in the afternoon. Ask neighbours how deep they dug, whether walls cracked, and what their well does in the dry season. This says what to fear, and at best a rough guess at how strong the soil is. *Example, Nepal:* its guideline NBC 205:2024 lets owners of small houses estimate it from the dent that four tied bricks leave when they fall 1.5 m into a test pit (3.5). Its table ends at 100 kPa, so it does not warn of soil that is weaker still.
   **What lies on top is not what carries.** Pale stone on the surface may be the rock itself, or a layer that was spread to make the land look firm. Rock carries far more than clay, and loose fill has no strength that anybody may assume. *How to tell, cheaply:* dig a pit as deep as the footings, or 1.5 m, and look at its wall. Does the stone go on, and does a spade still get in? Drop vinegar on a piece: limestone fizzes, volcanic tuff does not. Limestone may also hide hollows, so a sounding still follows.
2. **Ask the office** for the official earthquake map at the coordinates, and for the rules of the estate.
3. **Have it tested before anything is built:** borings or soundings with a report by a geotechnical engineer, and a measured plan with levels. The class of the soil changes the earthquake value as well: the map gives the shaking of rock, and the soil on top makes it weaker or stronger.
4. **Hold it against buildings that are known to work.** Ask an engineer who builds nearby what they use on that ground, and compare with published tables. *Example, Nepal:* the same guideline gives footings, columns and beams for two and three floors by strength of soil and earthquake zone. A design that is much leaner than its neighbours has to say why. *Example, twin house:* its footings of 1.9 to 2.0 m2 at 100 kPa are smaller than those of that table, 2.3 to 3.4 m2 and more beside a stair. Its spans are shorter and its walls lighter, and nobody has yet shown that this explains all of it.
5. **Until then, stay on the safe side: rather too strong than too weak, unless data say otherwise.** Take the values under `without_data` in the file of the country, and never a guess that flatters the design. Calculate a better site beside it, and say what a test could save. That tells the family what the test is worth to them.
6. **Be generous where it is cheap and cannot be repaired later:** footings, columns, the gap to the neighbour, the height of the floor, falls and pipes. **Limit: heavier is not always safer.** Weight brings more force in an earthquake, and a beam that is made stronger than its columns turns a safe house into a dangerous one. So calculate again after each addition. What rests on a guess also stays clear of its limit; 99 % on a guess is not a pass to rely on.

*Example, Indonesia:* SNI 1726:2019 asks for class SE, soft soil, when nobody has data that suffice to name another class (5.1). From design category C upwards it asks for a soil report. With the authority's consent, an earlier study of similar ground nearby can stand in for it (6.7.2). *Example, twin house:* it was designed on 100 kPa and an SDS of 0.80, both assumed, and no class of soil was named. An engineer asked for the soil data first of all. At 75 kPa its footings fail. At 70 kPa they would have to grow from 1.2 x 1.6 and 1.4 x 1.4 m to 1.5 x 2.1 and 1.8 x 1.8 m, close to the table from Nepal; the frame above could stay. At the safe side of 50 kPa single footings become so large that they nearly touch, and a strip or a slab under the whole house has to be compared.

**How to tell:** `scripts/plot.py` stops when a value is bolder than the safe side and nobody wrote down why. It lists what nobody has measured, and the same list goes out with every file. Each line says whether the value was looked up or is **a guess of our own**, and what supersedes it, so that the next person sees at once which number was invented. It carries no date of expiry: a rule holds until a new edition takes its place, and a guess until somebody measures. When a measured value replaces a guess, the design is another one, so every earlier look at it expires and the build runs again.

## What the local rules allow

**Outcome:** **the first sketch is already legal.** Coverage, floor area, height, setbacks and overhangs decide the shape more than taste does, and differ from one estate to the next. Ask for them before you draw, and ask what does *not* count: an open balcony up to a certain depth, a carport roof.

**How to tell:** calculate them from the finished model at every build, and not once by hand. *Example, twin house: a check in `house_checks/halves.py` measures the built area against the limit in `project.json`.*

## Where water goes

**Outcome:** **on the worst day of the rainy season, water runs away from the house by itself.**

**Mechanism,** one way to get there:

- Settle the levels first: street, ground at the wall, floor, wet rooms, balcony. *Example, twin house: the floor lies 400 mm above the street and 200 mm above the carport.* Raising a house later is impossible.
- Everything outside falls away from the walls. Each roof and balcony has a way out and a second one for the day when the first is clogged, lower than the door sill.
- Follow each litre to the street drain, and ask what happens when the street is under water.
- Rain stays on its own plot. Slope roofs to the street and the yard, never to the neighbour.
- In the tropics a window needs a canopy.

**How to tell:** write each pipe as points with heights, and test that it falls all the way and is large enough for a short, heavy rain.

## What must part or move

**Outcome:** **two buildings that move differently in an earthquake do not strike each other.** Two halves that will be separate one day are two buildings today. They need two frames and a gap, and so does the line to the neighbour. *Example, twin house: the roof moves 72 mm, so each unit stands 75 mm inside its line and 150 mm from the other. That costs every room some width, which is why it has to be known before the rooms.*

**Mechanism,** one way to get there:

- The gap is covered where people are, with panels that are fixed on one side and slide on the other. A finish of floor and wall panels can hide it completely.
- No pipe, cable, stair or wall may bridge it by accident.

**How to tell:** move one half towards the other in the model by the full amount, and see what gets pushed.

## What carries it

**Outcome:** **the grid carries the building without anybody noticing it.** Columns stand in walls and corners, beams run where a ceiling or a wall hides them.

**Mechanism,** one way to get there:

- Test the frame with its real storey height. More height means more sway. *Example, twin house: 10 cm more ceiling took the sway from 92 to 95 % of its limit with the same columns, and 15 cm would have taken it to 97.*
- A pillar in the middle of a room bothers people, and some buyers refuse it. Removing it costs a deep beam and stiffness. Look first for a plan in which it ends a wall. *Example, twin house: taking two pillars out left 1 mm of the earthquake gap. The owner kept them and let the wall between the halves end there.*
- A flat ceiling hides beams, pipes and cables at once. Count its height from the start.

## What runs through it

**Outcome:** **every pipe has a straight way that never crosses a column or a main beam.** 

**Mechanism,** one way to get there: put wet rooms above each other or next to a shaft. Leave holes in slabs and sleeves in ground beams on the drawing, because a hole that is forgotten is drilled later, through whatever is there.

## Compare before you choose

**Outcome:** **the arrangement that is chosen is better than the ones that were not, by a measure that was agreed before.**

**Mechanism,** one way to get there: write down what is to be gained, and measure several arrangements by it under the same rules. *Example, twin house: four places for the stair were compared by the living space and the hallway that each left. Turning it by 90 degrees gave 27.5 m2 of living space instead of 20.9, and none of the first three sketches had it.*
