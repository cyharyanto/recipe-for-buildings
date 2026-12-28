# Structure

*How to read this: an **outcome** holds for every building. A **mechanism** is one way to reach it, and may be replaced by a better one that passes the same test. An **example** is what the twin house did, and never a rule.*

**Limit:** what comes out of this is a proposal for a licensed engineer, who checks it, corrects it and signs. Say so on every sheet and every time it is mentioned.

## Outcomes

1. **The load finds its way down,** from every slab to the soil, in the finished building and in each stage of it.
2. **In a strong earthquake beams bend and columns stand.** So the columns are stronger than the beams at every joint, and hoops are close where beams and columns meet.
3. **Every number is known by its source,** or marked as assumed.
4. **What is drawn can be built.** Every bar has its place, its cover and its hook.
5. **The answer survives a second look,** by another program and with other assumptions.

6. **Everything that acts on a part is answered, or said to be open.** Bending, shear, push, pull, twisting and sagging, for every kind of part, in every job that it has. A program only tests the rules that somebody thought of, so its pass says nothing about the others.

## What is there, and what is not

**There is no general frame solver in this skill yet.** The one in the example (`examples/twin-house/structure/` of the repository) is written for its grid: eleven columns, two floors. For another building:

1. **Copy it and write the geometry anew:** column lines, rows, heights, beams, slab panels and walls in `frame.py`, member sizes and bars in `concrete.py`. Solver, load cases, combinations and rules stay. `geometry_faults` and the balance of loads tell whether the new geometry is sound.
2. **Or use a program that the engineer knows,** and bring its forces into the rules.
3. **When neither works, make no structural claim.** Hand over the sketch with column positions as a proposal, and write "structure not calculated" on every sheet. That is an honest and useful result.

## Mechanism: one way to get there

1. **Model the frame in space,** with soil springs, slabs as loads, walls as weight, twisting and both directions. A thousand short pieces solve in about a second with a sparse solver; with a dense one it took minutes.
2. **Test the model before you trust it.** The loads that go in come out at the footings. No two pieces lie on each other. Every line is as long as the grid says.
3. **Design by capacity.** Shear and joints are sized for what the beams can really do, not for what the analysis says they need.
4. **Begin with what acts on a part, and not with the rules you know.** Make a table: a row for each kind of part, a column for each thing that can act on it. Each field names its rule, or the number that shows it is small, or says "not calculated". An empty field is a finding. Then ask what jobs the part has, because each job brings its own clauses. `actions.py` holds such a table and finds the empty fields. *Example, twin house: the tie beam was tested as a beam. It is also a tie between footings, and that clause, with its closer hoops, was never opened. Now the build stops at an empty field, and what is open goes out with every file.*
5. **Write each rule as a line:** clause, what, value, limit, passed or not. Then an engineer can read it in ten minutes and disagree with one line instead of all of it.
6. **Draw every bar** as a line with a diameter, and test all pairs. In the first house 7,436 pairs shared space in a design that passed every rule on paper. The cause was the order of the layers, the hooks and hoops at the joints. `bar_clash.py` finds them in seconds.
7. **Calculate again elsewhere.** *Example, twin house: OpenSees gives the same displacements and forces to nine digits.* That proves the arithmetic. It says nothing about loads or assumptions, because both programs were given the same.
8. **Turn the knobs that nobody has measured.** Weaker soil, a stronger earthquake. Report where it stops passing. *Example, twin house: at 75 kPa instead of 100 the footings fail; the frame passes up to an SDS of about 0.83.*

## What decides more than you expect

- **The rule nobody tested.** All rules passed for hours, until one that was missing was added: at the roof, columns were 1.17 times as strong as the beams, and 1.20 was asked for. List the rules of a chapter first, then mark which ones the program covers.
- **Walls.** Their weight is in the model here and their stiffness is not. An open front on the ground floor makes that matter. Say it.
- **The code family.** Formulas belong to a family of codes. `standards.py` refuses a country whose family differs from the one the code was written for.
- **A result of 99 %.** It passes. Say it is 99 %, and let the person and the engineer decide.

## What this recipe does not calculate

Forces in the plane of the floors, settling of the soil, wind, stiffness of walls, long-term sagging, stages of construction, the stair, canopies, yard walls, railings, lintels. Each stays on the list for the engineer until somebody adds it.
