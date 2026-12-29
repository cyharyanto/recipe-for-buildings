# What the recipe did while this home was designed

Notes for whoever works on the recipe. The designer of this home also wrote the recipe, so what was easy here may be hard for somebody else.

## It helped

- **A gate before any file.** No drawing left the house while a rule was broken.
- **Faults planted on purpose.** Several checks written for this home noticed nothing when they were first tried. They looked good until then.
- **An inspector for each room, who knows nothing of the design.** The first seven found nine things that make a home unsafe or useless, while all 35 checks passed.
- **Units with a border.** When a thing moved, the space, pipes and sockets that it needs moved with it, and the checks said what they met. The repairs after the first inspection caused more than thirty new collisions. All of them were reported within a minute.

## It did not help

- **Nothing in the recipe asks whether a thing exists only in its name.** The drying rails of the first version were called "on a pulley", and no pulley was drawn. The recipe's own older lesson about a pump did not prevent it. A check in this home now compares names with parts.
- **Nothing asks whether pipes meet bars.** Bars were tested against each other only. An audit of another home found it there first, and then it was found here.
- **Nothing asks whether the cost covers everything in the model.** A list of items grows from what one thinks of. Here the run stops now when something has neither a price nor a reason for having none. Together with what the repairs added, that made the home 10 % dearer.

- **A repair is a new design, and nothing treats it like one.** The second look found six blockers. Four of them had been made by repairs after the first: a rail on a board, a cupboard too small for what it was made for, a frame too weak for the wash, a window moved above a toilet. All checks had passed.
- **A second program sees what the first one does not ask.** A small program, written to compare two homes, measured the way in from the street line. It found a step of 28 mm at the grate, where the home's own check began behind the grate. It also saw no sky from a bedroom that the home's own calculation had passed: a canopy had been added since, and the calculation did not know it. That check looks between the solids of the model now.

- **The recipe says "let them have a draft of taste first", and nothing noticed that it never happened.** The owner first saw the home after two rounds of inspectors. It worked, and nobody would have wanted to live in it.
- **A strict inspector finds danger, and the designer answers with a gadget for each.** Nobody asked what all of them look like together. An outcome of the owner had turned into a list of parts, and the home was judged by that list.
- **Pictures with light, cloth and things in them showed faults that plans, checks and grey pictures had hidden:** a family room without daylight, and a line of light above a wall where a joint had been forgotten.

## Small things in the tools

- `sketchup.py` needs the key `ortho` in every scene, and nothing says so before it fails.
- `solids.define` gives the first shape to a second component of the same name, without a word.
- `room_packs.py` leaves tags out of the pictures and out of the list together. Cables were hidden to keep the pictures clean, and an inspector then reported that the washing machine had no power.
- A view may start inside a cupboard or behind a door. Nobody notices unless somebody opens the pictures. Three of the first 31 showed nothing.
- `try_checks.py` plants faults in solids only. Checks that ask the design need a second list, `design_faults.py`.
- **A wish without a check looked like a wish that nobody had asked about, and it was.** The page of what was checked said "never looked at" beside the wish for real sizes. Only six kinds of things named a product; for the rest "a common size" was a memory. Looked up, the outdoor unit was 17 mm wider than drawn, the water heater 16 mm deeper and the washing machine 5 mm. A check measures them in the file now, and names what nobody looked up.
