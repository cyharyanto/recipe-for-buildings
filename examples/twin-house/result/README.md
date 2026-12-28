# What came out

**Draft for review. Not for construction. No engineer has checked it.**

| File | Made by | Opens in |
|---|---|---|
| `drawings.pdf` | `build.py drawings result/cover.jpg` | anything; print on A3 to measure |
| `quantities.xlsx` | `build.py quantities`, then computed in Excel | Excel, LibreOffice |
| `twin-house.skp`, `twin-house-structure.skp` | `build.py sketchup` | SketchUp 2017 and newer |
| `twin-house.glb` | `to_blender.py twin-house.skp` | Blender: File > Import > glTF 2.0. Each tag is a group that can be hidden |
| `twin-house.json` | `build.py check` | the same solids as data, for programs |
| `cover.jpg` | `render/fetch_assets.py`, `render/scene.py twin-house.glb`, `render/poster.py` | an illustration of one possible facade |

**`what-was-checked.txt` comes first:** which looks passed on exactly this design, which saw an earlier one, which never happened, and how each wish and decision of the owner stands.

In `reports/`:

| File | Says |
|---|---|
| `concrete-rules.txt` | demand over capacity of every kind of member, each footing, and each rule with clause, value, limit and how the clause is known |
| `second-solver.txt` | how far OpenSees differs from our own frame |
| `other-soil-other-earthquakes.txt` | the same design with other assumptions; above 1 it fails |
| `bars.txt` | how many bars, their weight, and whether any two share space |
| `checks-of-the-saved-SketchUp-file.txt` | every check, on the saved file |
| `planted-faults.txt` | the faults that were planted, which check noticed each, and which checks have not been tried |
| `house-to-SketchUp.txt` | what SketchUp's own library said when it opened the file again |
