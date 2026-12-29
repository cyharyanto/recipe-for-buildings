"""What is given for this plot, and which standard the home is built to. Every other file asks here."""

import json
import pathlib

import standards

NOTE = "DRAFT FOR REVIEW - NOT FOR CONSTRUCTION. No engineer has checked it. / DRAF UNTUK REVIEW - BUKAN UNTUK PELAKSANAAN. Belum diperiksa insinyur."
HERE = pathlib.Path(__file__).resolve().parent
DATA = json.loads((HERE / "project.json").read_text(encoding="utf-8"))
STD = standards.load(standards.find(DATA["standard"], HERE), seismic="ASCE 7-16", concrete="ACI 318-14")
PLOT = {k: v["value"] for k, v in DATA["plot"].items()}
CHOICE = {k: v["value"] for k, v in DATA["choices"].items()}
REVISION = DATA["revision"]  # another letter as soon as somebody outside has seen the last one and the design changes
