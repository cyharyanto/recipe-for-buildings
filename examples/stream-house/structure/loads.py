"""The actions on the stream house, and the strength of what it is made of. kN, m, kPa, MPa.

Each value says how it is known. "assumed" means written from memory of the standard named, not read from it: an engineer checks it against
the standard before any use. Nothing here copies the text of a standard.
"""

import math

from plan import PLOT

# (value, unit, source and how it is known)
A = {
    # ---- wind, AS/NZS 1170.2:2021, region C (Cairns)
    "V_R": (66.0, "m/s", "AS/NZS 1170.2 table 3.1(A), region C, 1/500 per year (importance level 2). assumed"),
    "M_c": (1.05, "-", "AS/NZS 1170.2 climate change multiplier, region C. assumed"),
    "M_zcat": (0.91, "-", "terrain category 2, up to 5 m, 100 m from the sea. assumed"),
    "M_d": (1.0, "-", "region C, all directions. assumed"),
    "Cpi": (0.70, "-", "an opening broken on the windward side; the other limit is -0.65. assumed"),
    "Cpe_roof": (-0.70, "-", "upwind slope of a 24 degree roof. assumed"),
    "Kl": (2.0, "-", "local pressure near eaves, ridges and corners, for sheet fixings and battens. assumed"),
    "Kc": (0.90, "-", "combination of outside and inside pressure. assumed"),
    "Cp_wall": (1.45, "-", "net on an outer wall, pressure outside with suction inside or the reverse. assumed"),
    "Cp_drag": (1.30, "-", "windward and leeward walls together, for the force on the whole home. assumed"),
    "Cp_roofdrag": (1.00, "-", "on the upright projection of a roof. assumed"),
    "Cp_open": (1.60, "-", "net uplift on a roof that is open below (porch, dining place, ramps). assumed"),
    "Cp_free": (1.60, "-", "net on a free standing wall or a closed fence, away from its ends. assumed"),
    "Cp_glassfence": (1.20, "-", "net on the glass fences. assumed"),
    "V_s_ratio": (0.65, "-", "serviceability wind speed over ultimate, about 1/25 per year. assumed"),
    # ---- earthquake, AS 1170.4:2007
    "Z": (0.06, "g", "hazard factor at Cairns, AS 1170.4 table 3.2. assumed"),
    "Ch0": (3.68, "-", "spectral shape at its plateau, soil class Ee (soft, until tested). assumed"),
    "Sp_mu": (0.77 / 1.25, "-", "Sp/mu for limited-ductile reinforced masonry. assumed"),
    # ---- gravity, AS/NZS 1170.1
    "G_roof": (0.40, "kPa", "steel sheet, battens, insulation, lining and framing, on the slope. assumed"),
    "Q_roof": (0.25, "kPa", "roof for maintenance only. assumed"),
    "Q_floor": (1.5, "kPa", "rooms of a home. assumed"),
    "Q_balcony": (2.0, "kPa", "balcony. assumed"),
    "Q_drive": (2.5, "kPa", "cars up to 2.5 t; and 13 kN on a wheel. assumed"),
    "G_timber_floor": (0.90, "kPa", "upper floor: joists, ply, finish, ceiling. assumed"),
    "G_partitions": (0.50, "kPa", "partitions and built-in things. assumed"),
    "G_paving": (1.20, "kPa", "balcony: screed, membrane, tiles. assumed"),
    "G_slab_finish": (1.20, "kPa", "tile bed and tiles on the ground floor slab. assumed"),
    "w_block": (4.5, "kPa", "190 block with every core filled, rendered, per m2 of face. assumed"),
    "w_stud": (0.50, "kPa", "stud wall lined on both sides. assumed"),
    "w_light": (0.60, "kPa", "upper wall clad in boards. assumed"),
    "rail_h": (0.35, "kN/m", "barrier in a home, along its top; or 0.6 kN at one point. AS/NZS 1170.1 table 3.3. assumed"),
    # ---- ground (all unknown until a soil test)
    "soil_bearing": (float(PLOT["soil_pressure"]["value"]), "kPa", "project.json: assumed, the safe side for untested ground"),
    "soil_weight": (18.0, "kN/m3", "assumed"),
    "soil_k0": (0.5, "-", "pressure at rest on a wall, assumed"),
    "soil_phi": (28.0, "deg", "friction angle of an unknown sand, assumed"),
    "water_depth": (0.0, "m", "ground water below the natural ground: at the surface, the worst, until measured"),
    "pile_skin": (20.0, "kPa", "working skin friction in soft to firm ground, assumed until a geotechnical report"),
    "pile_end": (300.0, "kPa", "working end bearing, assumed"),
    "soil_su": (30.0, "kPa", "undrained strength for sideways load on a pier, assumed"),
}
V = {k: v[0] for k, v in A.items()}


def q_wind(**k):
    """Design wind pressure, kPa"""
    p = dict(V, **k)
    speed = p["V_R"] * p["M_c"] * p["M_zcat"] * p["M_d"]
    return 0.6 * speed * speed / 1000


def uplift_roof(open_=False, local=False, **k):
    """Net ultimate uplift on a roof, kPa (positive is up), with 0.9 of its own weight taken off"""
    p = dict(V, **k)
    q = q_wind(**k)
    if open_:
        cp = p["Cp_open"] * (1.6 if local else 1.0)
    else:
        cp = (-p["Cpe_roof"] * (p["Kl"] if local else 1.0) + p["Cpi"]) * p["Kc"]
    return q * cp - 0.9 * p["G_roof"]


def quake_coefficient(**k):
    """Base shear over weight, AS 1170.4, simplified with the plateau of the spectrum"""
    p = dict(V, **k)
    return p["Z"] * p["Ch0"] * p["Sp_mu"]


# ---- materials: characteristic or design strengths
M = {
    "concrete": dict(fc=40.0, E=32800.0, note="N40, exposure B2 near the sea (AS 3600). assumed"),
    "bar": dict(fsy=500.0, note="D500N to AS/NZS 4671; stainless 316 grade 500 near the pool and pond. assumed"),
    "block": dict(fuc=15.0, grout=32.0, note="20.48 series 190 block, f'uc 15, filled with 32 MPa grout (AS 3700). assumed"),
    "lvl": dict(fb=48.0, fs=4.5, E=13200.0, note="hyspan-like LVL, H2S or H3. assumed"),
    "f17": dict(fb=45.0, fs=3.6, E=14000.0, note="seasoned hardwood F17. assumed"),
    "gl": dict(fb=50.0, fs=4.2, E=16000.0, note="GL17 hardwood glulam, the posts and beams shown. assumed"),
    "mgp": dict(fb=17.0, fs=2.0, E=10000.0, note="MGP12 pine. assumed"),
    "steel": dict(fy=350.0, E=200000.0, note="AS/NZS 1163 C350 hollow sections, hot dip galvanised and painted. assumed"),
}


def lvl_bending(b, d, k1=1.0, mat="lvl", phi=0.9):
    """Design strength in bending, kNm (AS 1720.1: phi k1 f'b Z). b, d in m"""
    return phi * k1 * M[mat]["fb"] * 1000 * b * d * d / 6


def beam_defl(w, L, E, I):
    """Simply supported, uniform load: w kN/m, L m, E MPa, I m4; metres"""
    return 5 * w * L**4 / (384 * E * 1000 * I)


def rc_bending(As_mm2, d_m, b_m=1.0, fc=40.0, fsy=500.0, phi=0.85):
    """Design strength in bending of a singly reinforced section, kNm (AS 3600 rectangular stress block)"""
    T = As_mm2 * fsy  # N
    a = T / (0.79 * fc * b_m * 1000)  # mm
    return phi * T * (d_m * 1000 - a / 2) / 1e6


def rc_shear(b_m, d_m, fc=40.0, Asv_mm2=0.0, s_m=0.2, fsy=500.0, phi=0.75):
    """Shear strength, kN: concrete (kv = 0.15, a simplified value) plus stirrups at 36 degrees"""
    dv = max(0.9 * d_m, 0.0)
    vc = 0.15 * math.sqrt(fc) * b_m * dv * 1000
    vs = Asv_mm2 * fsy * dv / s_m / 1000 / math.tan(math.radians(36))
    return phi * (vc + vs)


bar_area = lambda n, d: n * math.pi * d * d / 4
