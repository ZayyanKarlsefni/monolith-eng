"""
Uji regresi modul PSV dua-fasa/flashing (HEM numerik).

Jalankan:  python -m tests.test_relief_twophase

Validasi utama: batas cairan murni (tanpa flashing) harus konvergen ke
Bernoulli/orifice sqrt(2*rho*dP) yang SUDAH divalidasi di test_relief.py -
inilah pemeriksaan silang paling ketat yang tersedia tanpa mengakses
sumber primer metode omega Leung/DIERS (lihat docstring relief_twophase.py
untuk penjelasan kenapa metode itu tidak diimplementasikan).
"""
from __future__ import annotations

import math
import sys

import CoolProp.CoolProp as CP

from backend.core import relief as RL
from backend.core import relief_twophase as RTP
from backend.core.relief_service import ReliefServiceError, run
from backend.models.schemas import FlowInput, FluidInput, Quantity, ReliefRequest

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


# --------------------------------------------------- validasi fisika inti
section("Batas cairan murni == Bernoulli (pemeriksaan silang paling ketat)")
p1, p2 = 20e5, 15e5     # air 20 C, jauh di atas Psat -> tidak ada flashing
s1, t1 = RTP.stagnation_entropy("Water / Steam", p1, t1_k=293.15)
hem = RTP.hem_critical_flux("Water / Steam", p1, p2, s1, n_points=800)
rho0 = hem.inlet_density_kg_m3
g_bernoulli = math.sqrt(2.0 * rho0 * (p1 - p2))
check("G* HEM numerik == sqrt(2 rho dP) Bernoulli",
      hem.mass_flux_kg_s_m2, g_bernoulli, 5e-4)
check("cairan murni tidak tercekik pada rentang wajar", hem.choked, False)
check("densitas hampir tidak berubah (incompressible)",
      hem.choke_density_kg_m3, rho0, 1e-3)

# bandingkan juga terhadap RL.area_liquid (engine PSV liquid yang sudah
# divalidasi di test_relief.py) - dua jalur independen harus sepakat
area_hem = 1.0 / hem.mass_flux_kg_s_m2      # m2 per (kg/s), untuk W=1 kg/s
area_liq, kv, re = RL.area_liquid(1.0 / rho0, p1, p2, rho0, 6.5e-4,
                                  kd=1.0, kw=1.0, kc=1.0)
check("area_liquid (engine PSV existing) sepakat dengan HEM",
      area_liq, area_hem, 5e-3)

section("Fisika choking dan flashing")
s1s, t1s = RTP.stagnation_entropy("Water / Steam", 10e5, quality=0.0)
hem_s = RTP.hem_critical_flux("Water / Steam", 10e5, 1.5e5, s1s, n_points=600)
check("cairan jenuh -> tercekik", hem_s.choked, True)
check("P_choke di antara P1 dan P2 (bukan di ujung)",
      1.5e5 < hem_s.choke_pressure_pa < 10e5, True)
check("densitas turun tajam saat flashing (choke << inlet)",
      hem_s.choke_density_kg_m3 < hem_s.inlet_density_kg_m3 * 0.5, True)
check("Pressure ratio at choke tersimpan konsisten",
      hem_s.pressure_ratio_at_choke,
      hem_s.choke_pressure_pa / 10e5, 1e-9)

section("Tren subcooling (harus monoton naik - dikonfirmasi literatur)")
tsat = CP.PropsSI("T", "P", 10e5, "Q", 0, "Water")
fluxes = []
for dT in (0.0, 2.0, 5.0, 20.0, 50.0):
    if dT == 0.0:
        s_, _ = RTP.stagnation_entropy("Water / Steam", 10e5, quality=0.0)
    else:
        s_, _ = RTP.stagnation_entropy("Water / Steam", 10e5, t1_k=tsat - dT)
    h_ = RTP.hem_critical_flux("Water / Steam", 10e5, 1.5e5, s_, n_points=400)
    fluxes.append(h_.mass_flux_kg_s_m2)
check("G* naik monoton terhadap derajat subcooling",
      all(fluxes[i] < fluxes[i + 1] for i in range(len(fluxes) - 1)), True)

section("Konvergensi numerik")
ok, diff_pct = RTP.check_grid_convergence(
    "Water / Steam", 10e5, 1.5e5, s1s, n_points=400, tol_pct=0.5)
check("konvergen dalam 0.5% saat titik grid digandakan", ok, True)
check("selisih konvergensi memang kecil", diff_pct < 0.1, True)
raises("n_points < 20 ditolak",
       RTP.hem_critical_flux, "Water / Steam", 10e5, 1.5e5, s1s, 10)

section("Penanganan input")
raises("P2 >= P1 ditolak",
       RTP.hem_critical_flux, "Water / Steam", 10e5, 10e5, s1s, 100)
raises("P2 <= 0 ditolak",
       RTP.hem_critical_flux, "Water / Steam", 10e5, 0.0, s1s, 100)
raises("kualitas di luar [0,1] ditolak",
       RTP.stagnation_entropy, "Water / Steam", 10e5, None, 1.5)
raises("tanpa T dan tanpa quality ditolak",
       RTP.stagnation_entropy, "Water / Steam", 10e5)
raises("tekanan di atas kritis ditolak",
       RTP.stagnation_entropy, "Water / Steam", 3e7, 500.0)


# ---------------------------------------------------------- select_orifice
section("Sizing lengkap dan pemilihan orifice")
r = RTP.size_twophase("Water / Steam", mass_flow_kg_s=8.0,
                      p1_pa=10e5, p2_pa=1.5e5, quality=0.0)
check("orifice terpilih", r.orifice is not None, True)
check("luas orifice >= luas perlu", r.orifice_area_mm2 >= r.area_required_mm2, True)
check("kapasitas rated >= laju perlu",
      r.rated_flow_kg_s >= r.required_flow_kg_s, True)
check("Kd default = 0.85", r.kd, RTP.KD_DEFAULT_TWOPHASE)
r_kd = RTP.size_twophase("Water / Steam", mass_flow_kg_s=8.0,
                         p1_pa=10e5, p2_pa=1.5e5, quality=0.0, kd=0.65)
check("Kd lebih kecil -> luas lebih besar",
      r_kd.area_required_mm2 > r.area_required_mm2, True)
check("Kd lebih kecil -> luas berbanding terbalik",
      r_kd.area_required_mm2 / r.area_required_mm2, r.kd / 0.65, 1e-9)

# laju lebih besar -> luas lebih besar, linear
r2 = RTP.size_twophase("Water / Steam", mass_flow_kg_s=16.0,
                       p1_pa=10e5, p2_pa=1.5e5, quality=0.0)
check("laju dua kali -> luas dua kali",
      r2.area_required_mm2 / r.area_required_mm2, 2.0, 1e-9)

raises("laju massa <= 0 ditolak", RTP.size_twophase, "Water / Steam",
       0.0, 10e5, 1.5e5, quality=0.0)


# ------------------------------------------------------------ end-to-end
section("End-to-end /api/psv (fasa twophase)")


def psv2(**kw):
    base = dict(
        tag="PSV-501", phase="twophase", scenario="blocked_outlet",
        fluid=FluidInput(name="Water / Steam"),
        use_saturation_temperature=True,
        required_flow=FlowInput(basis="mass", value=8.0, unit="kg/s"),
        set_pressure=Quantity(value=9, unit="barg"))
    base.update(kw)
    return run(ReliefRequest(**base))


r = psv2()
check("tekanan relieving absolut, bukan gauge",
      r["display"]["relieving_pressure"] > 10.0, True)
check("orifice terpilih di sizing", r["sizing"]["orifice"] is not None, True)
check("overall bukan FAIL untuk kasus wajar",
      r["overall"] in ("PASS", "WARN"), True)
check("basis_note menyebut HEM", "HEM" in r["basis_note"], True)
check("units pressure_abs disediakan",
      r["display"]["units"]["pressure_abs"] in ("bara", "psia"), True)

# suhu relieving eksplisit (subcooled) menghasilkan area lebih kecil
# daripada saturated pada set pressure sama (subcooling -> G* lebih besar)
r_sub = psv2(use_saturation_temperature=False,
            relieving_temperature=Quantity(value=150, unit="C"))
r_sat = psv2()
check("cairan subcooled butuh area lebih kecil daripada saturated",
      r_sub["sizing"]["area_required_mm2"]
      < r_sat["sizing"]["area_required_mm2"], True)

# kualitas uap inlet (mixture jenuh masuk)
r_x = psv2(use_saturation_temperature=False, inlet_quality=0.05,
          required_flow=FlowInput(basis="mass", value=8.0, unit="kg/s"))
check("inlet_quality diterima dan menghasilkan sizing valid",
      r_x["sizing"]["orifice"] is not None, True)

section("Penolakan yang benar")
raises("fasa twophase + skenario fire ditolak", psv2, scenario="fire",
       required_flow=None,
       fire={"wetted_area": {"value": 100, "unit": "m2"},
             "environment": "bare_vessel"})
raises("fluida manual ditolak untuk twophase", psv2,
       fluid=FluidInput(source="manual", name="x",
                        density=Quantity(value=900, unit="kg/m3"),
                        viscosity=Quantity(value=1, unit="cP")))
raises("tanpa kondisi inlet (T atau quality) ditolak", psv2,
       use_saturation_temperature=False)
raises("laju relief kosong ditolak", psv2, required_flow=None)

section("Peringatan yang sesuai")
r_dl = psv2(discharge_line=[{"nps": "6", "schedule": "40",
                            "length": {"value": 50, "unit": "m"}}])
check("discharge_line diberi peringatan 'TIDAK diproses'",
      any("TIDAK diproses" in w for w in r_dl["warnings"]), True)

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
