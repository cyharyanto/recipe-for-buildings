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
        balok=max(max(b["dcr_top"], b["dcr_bot"], b["dcr_V"]) for b in D["beams"]),
        kolom=max(max(c["dcr"], c["dcr_V"]) for c in D["cols"]),
        joint=max(j["dcr_j"] for j in D["joints"]),
        fondasi=max(max(f["dcr_G"], f["dcr_E"], f["dcr_P"]) for f in D["foot"]),
    )


if __name__ == "__main__":
    out = [run(SDS=s, SD1=0.625 * s) for s in (0.4, 0.6, 0.8, 1.0, 1.2)] + [run(QA=q) for q in (75, 100, 150, 200)]
    fr.P.update(base)
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assumptions.json"), "w"), default=float)
    for r in out:
        print({k: round(float(v), 2) for k, v in r.items()})
