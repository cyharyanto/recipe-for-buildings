# Standards

*How to read this: an **outcome** holds for every building. A **mechanism** is one way to reach it, and may be replaced by a better one that passes the same test. An **example** is what the twin house did, and never a rule.*

**Outcome:** **every number that a building has to meet can be traced to a clause, and everybody can see which ones nobody has looked up.**

## Example: Indonesia, the first one

`standards.py indonesia` lists the numbers with their sources; `--weak` lists those to look up first. Honest state: the earthquake standard SNI 1726:2019 was read in full text. In the concrete standard SNI 2847:2019 every clause that the reports name was looked up in the text. The rest of it was not read, and formulas without a clause beside them follow ACI 318-14. The loads of SNI 1727:2020 come from papers that quote them. The electrical and plumbing standards were not read.

| Known as | Means |
|---|---|
| `read` | looked up in the text of the standard |
| `quoted` | taken from a paper or page that quotes it |
| `family` | from the code that the standard follows, and not looked up |
| `assumed` | ours |

## Mechanism: what belongs where

- **Formulas belong to a family of codes** and live in the code that calculates. The example's formulas follow ASCE 7-16 for earthquakes and ACI 318-14 for concrete, which the Indonesian standards follow.
- **Limits and factors belong to a country** and live in `standards/<country>.json`.
- **What belongs to the plot** lives in the project: earthquake values at that place, soil, coverage, setbacks. The country file names what to ask.

## To add a country

1. Copy `standards/indonesia.json`, and fill in name, language, families and documents.
2. For every value give document, clause and how it is known. Leave out what you do not have: the program then stops and says what is missing, which is better than a borrowed number.
3. When the families are the same, the calculation runs. When they differ, as with Eurocode, `standards.load` stops it. Then the formulas have to be written anew, beside the old ones, with a case that somebody has solved by hand as their test.
4. Ask somebody who builds there what the standard does not say: usual door sizes, usual bars, how a floor is laid, which rooms a family expects.
5. Run `tests/test_standards.py`.

**Limit:** the texts of standards belong to their publishers. Write numbers, clause numbers and links, and keep the documents and copied passages out of this repository.
