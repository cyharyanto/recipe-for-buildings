# What this house taught about the recipe

Written down while it was drawn, in two sketches. It is an example, and no part of the recipe.

## What helped

- **The picture first, then the questions.** Three pictures and five short remarks came while the first sketch was being drawn. Each changed the plan: where the coast ends, which way the water runs, terraces, cooling, walking. A sketch that had been finished in silence would have been wrong five times.
- **Everything from one set of numbers.** Three terraces instead of two cost one file. Drawing, model, pictures and the walk followed.

## What was missing

- **Nothing walks.** The recipe says "test what people will really do there" and has no tool for it. The owner had to ask. On its first run the walk found the guests' room without a way in, a bench across the way to the grandparents, a glass door above a drop of 0.75 m, and a pool fence that a child walks around. `walk.py` reads only the solids, so most of it would serve any building. The list of places belongs to this house.
- **A test can hide a fault as well as a plan can.** Two versions of the walk were wrong: one closed slits so eagerly that glass and rails vanished, one looked between two columns and missed the glass. Two of four planted faults went unnoticed until it asked for ways without steps too.
- **Only one country.** The numbers are Indonesian. A coast with tropical storms would change roof, posts and shutters.
- **`sketchup.py` needs `ortho` in every scene and does not say so.** The skylight house had noted it already.
- **A place can forbid the very thing that the owner wants most.** The stream was meant for koi, and Queensland forbids them. Nothing in the recipe asks what the law of the place says about a wish. It came out only because somebody looked.
- **One plan for several places needs a file for each place.** `examples/standards/` holds one country and its numbers for structures. Fish, fences, wind and sun had no home, and stand in `regions.json` here.

## What the second sketch added

- **A room outlives its name.** "Child 1" was drawn for a child. The owner asked what happens when the child is thirty. The same two rooms are now furnished in three ways, and the walk goes through each of them. Two of the three had a place that nobody could reach at first.
- **"No water found" means nothing by itself.** The test of the small child was believed only after a pane, a gate and a piece of fence had been taken away, and it had noticed each.
- **A formula said that the upper room is hidden. A walk along the street said: from the front yes, from the side half of it shows, unless a neighbour stands there.**
- **Ten chairs stood with their backs to the table, and I looked at that picture four times without seeing it.** The owner saw it. The cause was a name: the direction "e" meant that the back points to the left. Now a thing says at which wall its back stands, and a chair takes its direction from its table. `details.py` asks every thing whether it can be used where it stands. On its first run it found the chairs, and 35 other things.
- **A natural pond is not a picture of one.** The first pond had straight walls and stones that only the picture knew. Now outline, shelves and every stone are in the model, and the picture takes them from there. Narrow falls between stones look better, and need a third less water.
- **Black in a picture is a hole until shown otherwise.** Above the walls beside the stream the roof was open.
- **The path to the front gate lay 35 cm beside the gate, and nobody but the owner saw it.** Not I, and not the fresh reader whom I had asked to look for mistakes; that reader even wrote that gate and paths fit. Gate, path and front door each had a number of their own, typed in three places. Now a way has one axis, and everything on it takes its middle from there. `details.py` measures that on the model, and also looks for doors that stand almost, but not quite, behind each other. It found six more such places at once.
- **Almost in line is worse than clearly beside.** Up to about 40 cm people read it as a mistake.
- **A fresh reader and a measuring program find different things.** The reader found a pool without a way out of the water, a lamp without a cable, beams that ended in the air and a sea hidden behind a hedge. No program had asked for these.
- **Every repair can break something.** The new hand rail closed the way along the pool. The walk test still said "no way missing", because there was a way around; the drawn line showed it.

## What the finished house added

- **The review did not come by itself.** The owner had to send it: first critics, then an inspector for every room, then somebody who buys. Four critics found in five minutes what would have moved walls. Later the opposite went wrong: reviewers looked at versions that were still being changed. Now a round begins when the maker is satisfied, and the design rests while they look.
- **A check that asks everything finds what a list never names.** "Is it held, down to the ground?", asked of all 12,605 solids instead of 85 kinds, found 216 loose ones in ten seconds. A check that walks over things never meets a gap either: a square metre without ground beside the garden steps showed only as a white spot on a drawing.
- **Every check has an opposite.** Nothing floated, and 4,352 pairs of things shared the same place.
- **Two trades that are both right can be wrong together.** Water had no fault and structure had none, and 236 of 838 pipes went through beams where the main bars lie.
- **Whatever excuses a finding is a check too.** Outlets lay 12 mm inside the lining of a wall and were excused as "cables run in walls". The same lining then counted as the wall between an outlet and the shower. One wrong excuse hid two faults, and a person saw them as black patches in a picture.
- **A gate names what it asked, and of what.** "35 of 35" stood on the page, and only one of three ways to live there had been asked.
- **A reason has to be tried by a body.** Every object had a reason, and a program checked that. The umbrella at the pool stood there "for whoever watches the children", and nobody could sit under it. The owner asked. Now two loungers lie there, and the pool gave a metre for them.
- **"Deep enough" is a number to look up.** The pond was 1.30 m deep because fish like it deep. One search gave 0.45 to 0.70 m.
- **A small wish stays small.** "A small walk trail" became a boardwalk on a hundred posts within half an hour, through the designer's own what-ifs.
- **What people touch has to be drawn far enough to be known.** The owner asked whether a plate above the sink was a switch or an outlet. None of 72 outlets had holes.
- **A picture shows nothing that the design does not have.** The picture program had planted hedges and hung two lamps at the gate that no plan knew.
- **A fault that was repaired is looked at again from where it was seen.** An edge of stone, right as an answer to one question, made the pond a pit when seen from the path.
- **More at once is slower.** Five picture programs beside four checks made no picture in ten minutes and took the computer away from its owner. One program made four pictures in two minutes. A limit names everything that can run out, memory first.
- **The drawings open with the home, and not with a list of sheets.** The owner asked for it: whoever may live there has to feel the place before they read a plan.
- **A name stands for one shape.** Two tables of one length and width had one name, and the one to eat at came out as low as the one before the sofa. The drawing said "table", and so did every check. A buyer who measured it found it. Now a second shape under a known name stops the build.
- **The same home on every computer has to be tried.** GitHub built another home from the same data: a sleeve was 8 mm longer, because a program had walked along a pipe in steps, and one processor counted 19 where the other counted 20. Now the home is built twice with a hair on every sum, and has to come out the same.
- **What a plan cuts away needs its height.** Pipes of the kitchen had cut a hole of half a square metre into the ceiling of the bath one storey above, and nobody had looked up. Seen in plan, both lay in the same place. Now a program looks up under every roof and asks what it sees first.
- **Where two trades meet, "each checks its own" means that nobody does.** That sentence excused pipes and cables that lay inside each other, and the page said that no two things share a place. A reviewer followed one gutter into the frame of a stair, and without the excuse there were 912 such places: in most of them a cable lay on the line of a cooling pipe, a downpipe ran through a power board, and rain water and sewage shared a metre and a half. An excuse now names the two things and why they may meet. Reading the largest case of each excuse was not enough either: two lids lay in one place behind it, and a reviewer found them. Read kind by kind, the list gave 42 more pairs, such as drinking water that ran through pits for storm water, a valve inside a pump, and a filter inside a wall. Behind one of them a pipe was missing altogether. And when a reviewer still finds a single place, the excuse that let it through is mended before the place is: one lamp that ran 4 cm into the wall round the corner brought up five strips of light that did the same, and nobody had seen them.
- **A reason ages with the house.** Every object had one, and a program asked for it. Read again at the end, 57 still spoke of an earlier house: a fridge that does not fit through the door, a bed that no stretcher reaches, a flame in a kitchen without gas. All of that had been put right long before. A program can ask whether a reason is there. Whether it is still true, somebody has to read. Some had never been true: seven traps of the cooling were "opened and cleared" where they stood, and they stood under a closed floor. What a reason says about reach is a question to the model. Asked of every trap, it found an outdoor shower with a drain and no grate over it.
