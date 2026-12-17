"""
Uji regresi modul PSV: API STD 520 Part I & II, API STD 521.

Jalankan:  python -m tests.test_relief

Acuan utama adalah persamaan API 520 versi SI, dihitung terpisah di sini
dengan konstanta bersatuan milik kode tersebut, lalu dibandingkan dengan
hasil modul yang memakai fisika nozzle langsung.
"""
from __future__ import annotations

import math
import sys

from backend.core import relief as RL
from backend.core.relief_service import ReliefServiceError, run
from backend.models.schemas import (
    FireCaseInput, FittingInput, FlowInput, FluidInput, Quantity,
    ReliefRequest, SegmentInput, SelectionInput,
)

PASSED = FAILED = 0
P_ATM = 101325.0


def check(name: str, got, want, tol=1e-6):
    global PASSED, FAILED
    if isinstance(want, (int, float)) and isinstance(got, (int, float)) \
            and not isinstance(want, bool) and not isinstance(got, bool):
        ok = abs(got - want) <= tol * max(1.0, abs(want))
    else:
        ok = got == want
    if ok:
        PASSED += 1
        print("  PASS  {}".format(name))
    else:
        FAILED += 1
        print("  FAIL  {}  ->  got {!r}, want {!r}".format(name, got, want))


def raises(name: str, fn, *a, **kw):
    global PASSED, FAILED
    try:
        fn(*a, **kw)
    except Exception:
        PASSED += 1
        print("  PASS  {}".format(name))
        return
    FAILED += 1
    print("  FAIL  {}  ->  tidak melempar exception".format(name))


def section(t: str):
    print("\n== {} ==".format(t))


# ------------------------------------------------- koefisien C API 520
section("Koefisien C dan rasio kritis")
check("C(k=1.4) = 356", RL.api_c_coefficient(1.4), 356.0, 2e-4)
check("C(k=1.001) = 315", RL.api_c_coefficient(1.001), 315.0, 3e-3)
check("C(k=1.667) = 377", RL.api_c_coefficient(1.667), 377.0, 2e-3)
check("C(k=1.2) = 337", RL.api_c_coefficient(1.2), 337.0, 1e-3)
check("C naik monoton terhadap k",
      RL.api_c_coefficient(1.1) < RL.api_c_coefficient(1.4)
      < RL.api_c_coefficient(1.8), True)
check("rasio kritis k=1.4 = 0.528", RL.critical_pressure_ratio(1.4), 0.5283, 1e-3)
check("rasio kritis k=1.3 = 0.546", RL.critical_pressure_ratio(1.3), 0.5457, 1e-3)
# C API memakai konstanta bulat 520; nilai eksaknya 519.5667. Selisih inilah
# satu-satunya sumber beda antara modul dan persamaan API 520.
_R = 8.314462618
_exact = 13160.0 / (1e6 / (3600.0 * 1000.0) * math.sqrt(1000.0 * _R))
check("konstanta C eksak = 519.567", _exact, 519.5667, 1e-6)
check("pembulatan API 520 = 0.083%", (520.0 / _exact - 1.0) * 100.0, 0.0834, 1e-3)


# -------------------------- luas uap vs persamaan API 520 versi SI
section("Luas orifice gas/uap vs persamaan API 520 (SI)")


# Persamaan API 520 versi SI memakai dua konstanta yang SUDAH dibulatkan:
# 13160 pada rumus luas, dan 520 pada definisi C. Hubungan eksak antara
# fisika nozzle dan bentuk itu adalah C = 519.5667*sqrt(k*F), sehingga
# persamaan API sendiri meleset 0.083% terhadap fisika eksak. Modul ini
# memakai fisika eksak, jadi selisih sebesar itu memang diharapkan dan
# toleransi di bawah dipasang sedikit di atasnya.
API_ROUNDING_TOL = 1.5e-3


def api520_area_mm2(w_kgh, p1_kpa, t_k, m_kgkmol, k, z=1.0, kd=0.975,
                    kb=1.0, kc=1.0):
    """A = 13160*W/(C*Kd*P1*Kb*Kc) * sqrt(T*Z/M)  [mm2]"""
    c = RL.api_c_coefficient(k)
    return 13160.0 * w_kgh / (c * kd * p1_kpa * kb * kc) * math.sqrt(
        t_k * z / m_kgkmol)


CASES = [
    # (W kg/h, P1 kPa-a, T K, M kg/kmol, k)
    (10000.0, 1000.0, 400.0, 29.0, 1.4),
    (25000.0, 2300.0, 333.15, 16.04, 1.30),
    (2500.0, 500.0, 300.0, 44.1, 1.13),
    (80000.0, 5000.0, 500.0, 18.02, 1.32),
]
for w, p1k, t, m, k in CASES:
    a_api = api520_area_mm2(w, p1k, t, m, k)
    a_mod, flux, regime, rc, r = RL.area_vapour(
        w / 3600.0, p1k * 1000.0, P_ATM, t, m / 1000.0, k, 1.0, 0.975, 1.0, 1.0)
    check("A modul ~ A API 520 dalam 0.15% (W={:.0f} kg/h, k={})".format(w, k),
          a_mod * 1e6, a_api, API_ROUNDING_TOL)
    check("  regime tercekik untuk P2 = 1 atm", regime, "critical")

# aliran tidak tercekik saat backpressure tinggi
a_sub, _, reg_sub, rc, r = RL.area_vapour(
    2.0, 1e6, 0.9e6, 350.0, 0.029, 1.4, 1.0, 0.975, 1.0, 1.0)
check("P2/P1 = 0.9 -> subcritical", reg_sub, "subcritical")
a_cri, _, _, _, _ = RL.area_vapour(
    2.0, 1e6, 0.1e6, 350.0, 0.029, 1.4, 1.0, 0.975, 1.0, 1.0)
check("subcritical butuh luas lebih besar", a_sub > a_cri, True)

# kapasitas adalah kebalikan dari luas
area_m2, _, _, _, _ = RL.area_vapour(
    5.0, 2e6, P_ATM, 350.0, 0.029, 1.35, 0.95, 0.975, 1.0, 1.0)
cap = RL.vapour_capacity(area_m2, 2e6, P_ATM, 350.0, 0.029, 1.35, 0.95,
                         0.975, 1.0, 1.0)
check("kapasitas orifice = laju yang dipakai menghitungnya", cap, 5.0, 1e-9)

# faktor koreksi berperilaku benar
a_kd, _, _, _, _ = RL.area_vapour(5.0, 2e6, P_ATM, 350.0, 0.029, 1.35, 1.0,
                                  0.5, 1.0, 1.0)
a_kd1, _, _, _, _ = RL.area_vapour(5.0, 2e6, P_ATM, 350.0, 0.029, 1.35, 1.0,
                                   1.0, 1.0, 1.0)
check("Kd separuh -> luas dua kali", a_kd, a_kd1 * 2.0, 1e-9)

raises("k <= 1 ditolak", RL.area_vapour, 1.0, 1e6, P_ATM, 300.0, 0.029, 1.0,
       1.0, 0.975, 1.0, 1.0)
raises("P1 <= 0 ditolak", RL.area_vapour, 1.0, 0.0, P_ATM, 300.0, 0.029, 1.4,
       1.0, 0.975, 1.0, 1.0)


# --------------------------------------------------------------- cairan
section("Luas orifice cairan")
q, rho, mu = 80.0 / 3600.0, 992.2, 6.5e-4
p1, p2 = 13.2e5 + P_ATM, P_ATM
area, kv, re = RL.area_liquid(q, p1, p2, rho, mu, 0.65, 1.0, 1.0)
hand = q / (0.65 * math.sqrt(2.0 * (p1 - p2) / rho))
check("air: Kv ~ 1 (viskositas rendah)", kv, 1.0, 2e-3)
check("A cairan = Q/(Kd*sqrt(2dP/rho))", area, hand, 3e-3)
check("Reynolds nozzle wajar", re > 1e5, True)

# cairan kental: Kv harus menurun dan luas membesar
area_v, kv_v, re_v = RL.area_liquid(q, p1, p2, 900.0, 0.5, 0.65, 1.0, 1.0)
check("viskositas 500 cP -> Kv < 1", kv_v < 1.0, True)
check("viskositas tinggi -> luas lebih besar", area_v > area, True)
check("Kv konsisten dengan Re-nya", kv_v, RL.viscosity_factor(re_v), 1e-9)
check("Kv -> 1 pada Re besar", RL.viscosity_factor(1e8), 1.0, 1e-3)

cap_l = RL.liquid_capacity(area, p1, p2, rho, 0.65, 1.0, 1.0, kv)
check("kapasitas cairan = laju semula", cap_l, q, 3e-3)
raises("dP <= 0 ditolak", RL.area_liquid, q, P_ATM, P_ATM, rho, mu,
       0.65, 1.0, 1.0)


# ------------------------------------------------------ API 521 fire
section("Kebakaran, API STD 521")
q1, _ = RL.fire_heat_input(100.0, 1.0, True)
check("Q = 43200*A^0.82 (drainase memadai)", q1, 43200.0 * 100.0 ** 0.82, 1e-12)
q2, _ = RL.fire_heat_input(100.0, 1.0, False)
check("Q = 70900*A^0.82 (drainase tidak memadai)",
      q2, 70900.0 * 100.0 ** 0.82, 1e-12)
check("drainase tidak memadai -> panas lebih besar", q2 > q1, True)
q3, _ = RL.fire_heat_input(100.0, 0.3, True)
check("faktor F berskala linear", q3, q1 * 0.3, 1e-12)
check("eksponen 0.82: luas 2x -> panas 2^0.82 x",
      RL.fire_heat_input(200.0, 1.0, True)[0] / q1, 2.0 ** 0.82, 1e-12)
check("laju uap = Q / panas laten",
      RL.fire_vapour_rate(1e6, 200e3), 5.0, 1e-12)
raises("luas basah <= 0 ditolak", RL.fire_heat_input, 0.0, 1.0, True)
raises("panas laten <= 0 ditolak", RL.fire_vapour_rate, 1e6, 0.0)
check("F vessel telanjang = 1.0", RL.FIRE_ENV_FACTORS["bare_vessel"], 1.0)
check("F bawah tanah = 0.0", RL.FIRE_ENV_FACTORS["underground"], 0.0)


# ------------------------------------------------------ orifice API 526
section("Orifice API STD 526")
check("14 orifice standar", len(RL.API526_ORIFICES), 14)
check("luas naik monoton", all(
    RL.API526_ORIFICES[i][1] < RL.API526_ORIFICES[i + 1][1]
    for i in range(len(RL.API526_ORIFICES) - 1)), True)
check("orifice D = 71.0 mm2", RL.API526_ORIFICES[0][1], 71.0)
check("orifice T = 16774.2 mm2", RL.API526_ORIFICES[-1][1], 16774.2)
check("pilih orifice terkecil yang memadai", RL.select_orifice(300.0)[0], "G")
check("luas tepat sama diterima", RL.select_orifice(324.5)[0], "G")
check("sedikit di atas naik satu tingkat", RL.select_orifice(324.6)[0], "H")
check("melebihi T -> tidak ada", RL.select_orifice(20000.0)[0], None)
check("batasan daftar dihormati",
      RL.select_orifice(300.0, allowed=["P", "Q", "R", "T"])[0], "P")
lad = RL.orifice_ladder(300.0)
check("tangga orifice lengkap", len(lad), 14)
check("tangga menandai yang memadai",
      [o["letter"] for o in lad if o["adequate"]][0], "G")


# --------------------------------------------------- faktor backpressure
section("Faktor backpressure")
kb, _, w = RL.backpressure_factor_vapour("conventional", 5.0)
check("conventional 5% -> Kb = 1.0", kb, 1.0)
check("conventional 5% tanpa peringatan", len(w), 0)
kb, _, w = RL.backpressure_factor_vapour("conventional", 25.0)
check("conventional 25% -> peringatan muncul", len(w) > 0, True)
check("Kb balanced 0% = 1.0",
      RL.backpressure_factor_vapour("balanced", 0.0)[0], 1.0)
check("Kb balanced 40% < 1",
      RL.backpressure_factor_vapour("balanced", 40.0)[0] < 1.0, True)
check("Kb balanced menurun terhadap backpressure",
      RL.backpressure_factor_vapour("balanced", 30.0)[0]
      > RL.backpressure_factor_vapour("balanced", 45.0)[0], True)
check("Kb pilot = 1.0 pada 40%",
      RL.backpressure_factor_vapour("pilot", 40.0)[0], 1.0)
check("Kw balanced 30% < 1",
      RL.backpressure_factor_liquid("balanced", 30.0)[0] < 1.0, True)
check("Kw conventional = 1.0",
      RL.backpressure_factor_liquid("conventional", 5.0)[0], 1.0)

section("Batas sistem")
c = RL.inlet_loss_check(0.02e5, 1.0e5, "conventional", 3.0)
check("rugi inlet 2% -> PASS", c["status"], "PASS")
c = RL.inlet_loss_check(0.05e5, 1.0e5, "conventional", 3.0)
check("rugi inlet 5% -> FAIL", c["status"], "FAIL")
check("nilai persen dilaporkan", c["value_pct"], 5.0, 1e-9)
c = RL.backpressure_check(0.05e5, 0.0, 1.0e5, "conventional")
check("built-up 5% conventional -> PASS", c["status"], "PASS")
c = RL.backpressure_check(0.20e5, 0.0, 1.0e5, "conventional")
check("built-up 20% conventional -> FAIL", c["status"], "FAIL")
c = RL.backpressure_check(0.20e5, 0.0, 1.0e5, "balanced")
check("total 20% balanced -> PASS", c["status"], "PASS")
c = RL.backpressure_check(0.30e5, 0.30e5, 1.0e5, "balanced")
check("total 60% balanced -> FAIL", c["status"], "FAIL")


# ------------------------------------------------------------ end-to-end
section("End-to-end /api/psv")


def psv(**kw):
    base = dict(
        tag="PSV-101", phase="vapour", scenario="blocked_outlet",
        fluid=FluidInput(name="Methane"),
        relieving_temperature=Quantity(value=60, unit="C"),
        required_flow=FlowInput(basis="mass", value=25, unit="t/h"),
        set_pressure=Quantity(value=20, unit="barg"),
        valve_type="conventional",
        selection=SelectionInput(schedule="40", nps_max="24"))
    base.update(kw)
    return run(ReliefRequest(**base))


r = psv()
sz = r["sizing"]
check("P1 = set*(1+OP) + atmosfer", r["relieving_pressure_pa"],
      20e5 * 1.1 + P_ATM, 1e-9)
check("overpressure default skenario = 10%", r["overpressure_pct"], 10.0)
check("laju relief 25 t/h -> kg/s", sz["required_flow_kg_s"], 25000 / 3600, 1e-9)
check("orifice terpilih", sz["orifice"] is not None, True)
check("luas orifice >= luas perlu",
      sz["orifice_area_mm2"] >= sz["area_required_mm2"], True)
check("kapasitas rated >= laju perlu",
      sz["rated_flow_kg_s"] >= sz["required_flow_kg_s"], True)
check("tekanan relieving dilaporkan absolut",
      r["display"]["relieving_pressure"], (20e5 * 1.1 + P_ATM) / 1e5, 1e-9)
check("satuan absolut ditandai", r["display"]["units"]["pressure_abs"], "bara")
check("koefisien C dilaporkan", sz["api_c"] > 300, True)

# overpressure lebih besar -> luas lebih kecil
r_hi = psv(overpressure_pct=21.0)
check("overpressure 21% -> luas lebih kecil",
      r_hi["sizing"]["area_required_mm2"] < sz["area_required_mm2"], True)

# rupture disc menurunkan Kc dan memperbesar luas
r_rd = psv(rupture_disc=True)
check("rupture disc -> Kc = 0.9", r_rd["sizing"]["kc"], 0.9)
check("rupture disc -> luas lebih besar",
      r_rd["sizing"]["area_required_mm2"] > sz["area_required_mm2"], True)

# batasan orifice dihormati
r_lim = psv(allowed_orifices=["D", "E", "F", "G", "H", "J"])
check("orifice dibatasi -> tidak ada yang memadai",
      r_lim["sizing"]["orifice"], None)
check("dan dilaporkan sebagai FAIL", r_lim["overall"], "FAIL")

section("Skenario kebakaran")
rf = psv(scenario="fire", relieving_temperature=None,
         use_saturation_temperature=True, required_flow=None,
         fluid=FluidInput(name="n-Butane"),
         set_pressure=Quantity(value=17, unit="barg"),
         valve_type="balanced",
         fire=FireCaseInput(wetted_area=Quantity(value=120, unit="m2"),
                            environment="bare_vessel",
                            adequate_drainage=True))
f = rf["fire"]
check("overpressure kebakaran = 21%", rf["overpressure_pct"], 21.0)
check("Q sesuai rumus API 521", f["heat_input_w"],
      43200.0 * 1.0 * 120.0 ** 0.82, 1e-9)
check("laju uap = Q / panas laten", rf["sizing"]["required_flow_kg_s"],
      f["heat_input_w"] / f["latent_heat_j_per_kg"], 1e-9)
check("panas laten dari CoolProp", f["latent_heat_j_per_kg"] > 0, True)
check("suhu relieving = suhu jenuh pada P1",
      rf["sizing"]["relieving_temperature_k"] > 300.0, True)
check("orifice kebakaran terpilih", rf["sizing"]["orifice"] is not None, True)
# insulasi menurunkan beban
rf_ins = psv(scenario="fire", relieving_temperature=None,
             use_saturation_temperature=True, required_flow=None,
             fluid=FluidInput(name="n-Butane"),
             set_pressure=Quantity(value=17, unit="barg"),
             valve_type="balanced",
             fire=FireCaseInput(wetted_area=Quantity(value=120, unit="m2"),
                                environment="insulated_22",
                                adequate_drainage=True))
check("insulasi F=0.30 -> luas jauh lebih kecil",
      rf_ins["sizing"]["area_required_mm2"]
      < rf["sizing"]["area_required_mm2"] * 0.4, True)
raises("skenario kebakaran tanpa data fire ditolak", psv,
       scenario="fire", required_flow=None, fire=None)

section("Cairan end-to-end")
rl = psv(phase="liquid", fluid=FluidInput(name="Water / Steam"),
         relieving_temperature=Quantity(value=40, unit="C"),
         required_flow=FlowInput(basis="volumetric", value=80, unit="m3/h"),
         set_pressure=Quantity(value=12, unit="barg"))
check("Kd cairan default = 0.65", rl["sizing"]["kd"], 0.65)
check("rezim dilaporkan liquid", rl["sizing"]["flow_regime"], "liquid")
check("Kv dilaporkan", rl["sizing"]["kv"] > 0, True)
check("orifice cairan terpilih", rl["sizing"]["orifice"] is not None, True)

section("Integrasi inlet line dan discharge line")


def seg(nps, length, **kw):
    return SegmentInput(nps=nps, schedule="40",
                        length=Quantity(value=length, unit="m"), **kw)


r_ok = psv(inlet_line=[seg("8", 3)])
c = [x for x in r_ok["checks"] if "inlet" in x["name"].lower()][0]
check("inlet 8 inci pendek -> PASS", c["status"], "PASS")
r_bad = psv(inlet_line=[seg("4", 8, fittings=[
    FittingInput(key="elbow_90_lr", quantity=2)])])
c = [x for x in r_bad["checks"] if "inlet" in x["name"].lower()][0]
check("inlet 4 inci panjang -> FAIL", c["status"], "FAIL")
check("rugi inlet lebih besar untuk pipa kecil",
      c["value_pct"] > 3.0, True)
check("inlet line dilaporkan", r_bad["inlet_line"] is not None, True)

# backpressure dari discharge line: makin kecil pipa, makin besar built-up
built = {}
for nps in ("12", "10", "8", "6"):
    rr = psv(valve_type="balanced", discharge_line=[seg(nps, 60)])
    built[nps] = rr["built_up_backpressure_pa"]
check("built-up backpressure > 0 bila ada discharge line",
      built["12"] > 0, True)
check("pipa lebih kecil -> backpressure lebih besar",
      built["12"] < built["10"] < built["8"] < built["6"], True)

r_small = psv(valve_type="balanced", discharge_line=[seg("4", 60)])
check("discharge 4 inci -> backpressure FAIL",
      [x for x in r_small["checks"] if "ackpressure" in x["name"]][0]["status"],
      "FAIL")
check("Kb turun akibat backpressure tinggi", r_small["sizing"]["kb"] < 1.0, True)
check("iterasi backpressure dijalankan", len(r_small["iterations"]) >= 1, True)
check("Mach header flare diperiksa",
      any("Mach" in c["name"] for c in r_small["checks"]), True)

# Regresi: sizing.backpressure_pct (dan kb di dalamnya) HARUS konsisten
# dengan built_up_backpressure_pa di tingkat atas - sebelum diperbaiki,
# `result` di titik loop berhenti dihitung dari built_up SATU LANGKAH
# sebelum update terakhir, sehingga Kb dan area yang dilaporkan bisa
# tidak sinkron dengan built-up yang benar-benar dipakai verdict.
bp_pct_from_reported = ((r_small["superimposed_backpressure_pa"]
                         + r_small["built_up_backpressure_pa"])
                        / r_small["set_pressure_gauge_pa"] * 100.0)
check("sizing.backpressure_pct konsisten dengan built_up_backpressure_pa "
      "tingkat atas",
      r_small["sizing"]["backpressure_pct"], bp_pct_from_reported, 1e-6)
check("lebih dari satu iterasi terjadi (memastikan skenario benar-benar "
      "menguji reconciliation, bukan kebetulan konvergen di iterasi 1)",
      len(r_small["iterations"]) > 1, True)

section("Penanganan input")
raises("set pressure <= 0 ditolak", psv,
       set_pressure=Quantity(value=0, unit="barg"))
raises("laju relief kosong ditolak", psv, required_flow=None)
raises("skenario tidak dikenal ditolak", psv, scenario="tidak_ada")
raises("suhu relieving kosong tanpa saturasi ditolak", psv,
       relieving_temperature=None, fluid=FluidInput(name="Methane"))

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
