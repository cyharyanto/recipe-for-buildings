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
