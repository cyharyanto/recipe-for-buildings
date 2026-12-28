# Inspecting

*How to read this: an **outcome** holds for every building. A **mechanism** is one way to reach it, and may be replaced by a better one that passes the same test. An **example** is what the twin house did, and never a rule.*

**Outcome:** **somebody who has not seen the work walks through every room and says what is wrong, before anybody builds it.** Programs find what somebody thought of. Inspectors find the rest.

## Mechanism: one way to do it

1. Make a pack for each room: `room_packs.py MODEL rooms.json OUT`. Look at one yourself, because an inspector with a broken picture finds nothing and does not tell you why.
2. Send one inspector for each room, side by side. One reviewer for a whole house stays on the surface.
3. Give them the brief below, with the questions that `intent.py brief` takes from the wishes, the person's own decisions, and the written specification. Leave out what you think, what you checked and what you are proud of.
4. **Change nothing while they work.** They would describe a building that is no longer there.
5. Check the serious findings against the data yourself. Some will be wrong. Tell the person what came in, also when it is bad for you.
6. Look for causes that rooms share. *Example, twin house: in three of three bedrooms the air conditioner blew at the pillow; one rule for placing them solved it.*
7. Write down what each inspector said with `intent.py verdict`, bound to the design that they saw. When the design changes, it no longer counts, and `intent.py show` says so.
8. Hold each finding against what the person wants. When it collides with a wish or a decision, it goes to them as `advice` in `brief.json`, and you do not settle it.
9. Close every finding: fixed, disproved, or open with a name on it. A finding that a program could have found becomes a check, and `try_checks.py` proves that it works.
10. Send somebody again after the repairs. Repairs bring faults of their own.

## The brief

> You are a strict building inspector who also imagines living here: a grandparent, a parent carrying a child, a teenager, a guest, a cleaner, a repair technician. The building stands in [country and climate].
>
> Read the owner's decisions and the specification first. Then look at everything in your room's folder: the plan, every picture, and the measured list.
>
> Walk through it in your mind: come in, find the light, close the door, use everything, clean it, repair it, leave in the dark, in a storm, with a walking frame, with a mattress to carry.
>
> Decided by the owner, and not for you to reopen: [list]. Known limits, already told to the owner: [list].
>
> You only read. Simple shapes stand for furniture, so do not report style. Measure before you claim. Name the source of a rule, or say that it is your judgement. No finding is a valid answer.
>
> Answer with at most twelve findings, the worst first, each as: `[BLOCKER | FIX | IDEA] what is wrong, for whom, with measured numbers -> what must hold instead`. BLOCKER means unsafe or does not work. End with what you could not judge.

## Example: what it found in the twin house

Two rounds in one house, after all checks had passed. Round one: no pipe between tank and pump, balconies without a drain, a shower entry of 35 cm, no protection against leaking current, yard walls that could fall. Round two, on the repaired house: a step for a child at the balcony rail, a hatch under a beam, a sink that bypassed its grease trap, bathroom doors that a fallen person would block, a handrail with a gap.
