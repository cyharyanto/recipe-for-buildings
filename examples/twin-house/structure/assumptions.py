"""What the unmeasured numbers do to the design: seismic level and soil bearing."""

import json, os
import frame as fr, concrete as rc
from project import STD

base = dict(fr.P)


def run(**k):
    fr.P.update(base)
    fr.P.update(k)
    m = fr.Model().solve()
    D = rc.design(m)
    d = m.drift()
    return dict(
        SDS=fr.P["SDS"],
        QA=fr.P["QA"],
        V=m.V,
        drift=max(d[a][s] for a in "xy" for s in ("s1", "s2")) / (STD["seismic.drift_limit"] / fr.RHO),
        gap=d["x"]["d3"] * 1000,
        balok=max(max(v for k, v in b.items() if k.startswith("dcr")) for b in D["beams"]),
        kolom=max(max(c["dcr"], c["dcr_V"]) for c in D["cols"]),
        joint=max(j["dcr_j"] for j in D["joints"]),
        fondasi=max(max(f["dcr_G"], f["dcr_E"], f["dcr_P"]) for f in D["foot"]),
    )


SHARES = ("drift", "balok", "kolom", "joint", "fondasi")  # demand over capacity: above 1 the design is not enough


def passes(row):
    return max(row[k] for k in SHARES) <= 1 and row["gap"] <= fr.P["GAP"] * 1000


if __name__ == "__main__":
    quakes = [run(SDS=s, SD1=0.625 * s) for s in (0.4, 0.6, 0.8, 1.0, 1.2)]
    soils = [run(QA=q) for q in (75, 100, 150, 200)]
    fr.P.update(base)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assumptions.json"), "w") as f:
        json.dump(quakes + soils, f, default=float)
    for r in quakes + soils:
        print({k: round(float(v), 2) for k, v in r.items()})
    told = lambda rows, key, good: ", ".join(f"{r[key]:g}" for r in rows if passes(r) == good) or "none"
    print(
        f"=> tried, and nothing to rely on: passes at SDS {told(quakes, 'SDS', True)} and fails at {told(quakes, 'SDS', False)}; "
        f"passes on soil of {told(soils, 'QA', True)} kPa and fails on {told(soils, 'QA', False)}"
    )
