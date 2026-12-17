"""
Uji regresi untuk engine hidraulik.

Jalankan:  python -m tests.test_engine      (dari root proyek)

Angka acuan diambil dari perhitungan tangan dan nilai tabel standar,
bukan dari output engine ini sendiri.
"""
from __future__ import annotations

import math
import sys

from backend.core import criteria as CR
from backend.core import fittings as FT
from backend.core import hydraulics as HY
from backend.core import twophase as TP
from backend.core import units as U
from backend.core.fluid import from_coolprop, saturated_phases
from backend.core.pipe_data import get_pipe
from backend.core.sizing import run
from backend.models.schemas import (
    CriteriaInput, FittingInput, FlowInput, FluidInput, LineInput,
    NpshInput, Quantity, SelectionInput, SizingRequest, TwoPhaseInput,
)

PASSED = FAILED = 0


def check(name: str, got, want, tol=1e-6):
    global PASSED, FAILED
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        ok = abs(got - want) <= tol * max(1.0, abs(want))
        detail = "got {!r}, want {!r} (tol {})".format(got, want, tol)
    else:
        ok = got == want
        detail = "got {!r}, want {!r}".format(got, want)
    if ok:
        PASSED += 1
        print("  PASS  {}".format(name))
    else:
        FAILED += 1
        print("  FAIL  {}  ->  {}".format(name, detail))


def section(title: str):
    print("\n== {} ==".format(title))


# ---------------------------------------------------------------- units
section("Konversi satuan")
check("10 barg -> Pa absolut", U.to_si_pressure(10, "barg"), 1101325.0)
check("14.696 psia -> Pa", U.to_si_pressure(14.6959488, "psia"), 101325.0, 1e-5)
check("212 F -> K", U.to_si_temperature(212, "F"), 373.15, 1e-9)
check("100 gpm -> m3/s", U.to_si_vol_flow(100, "gpm"), 0.006309019640, 1e-9)
check("1 psi/100ft -> Pa/m", U.dp_per_length_si(1, "psi/100ft"),
      6894.757293 / 30.48, 1e-9)
check("round-trip densitas lb/ft3",
      U.from_si_density(U.to_si_density(62.4, "lb/ft3"), "lb/ft3"), 62.4, 1e-9)

# ------------------------------------------------------------ pipe data
section("Dimensi pipa ASME B36.10M / B36.19M")
p6 = get_pipe("6", "40")
check('6" Sch 40 OD', p6.od_mm, 168.3)
check('6" Sch 40 wall', p6.wall_mm, 7.11)
check('6" Sch 40 ID', p6.id_mm, 154.08, 1e-9)
check('6" Sch 40 ID dalam inci', p6.id_in if hasattr(p6, "id_in")
      else p6.id_mm / 25.4, 6.065, 2e-4)
# Toleransi longgar: B36.10M versi metrik membulatkan wall ke 0,01 mm,
# sehingga ID hasil konversi berbeda tipis dari nilai tabel inci (B36.10).
check('8" XS ID = 7.625"', get_pipe("8", "XS").id_mm / 25.4, 7.625, 2e-4)
check('12" STD wall (bukan Sch 40)', get_pipe("12", "STD").wall_mm, 9.53)
check('12" Sch 40 wall', get_pipe("12", "40").wall_mm, 10.31)
check('2" Sch 40S = Sch 40', get_pipe("2", "40S").wall_mm,
      get_pipe("2", "40").wall_mm)
check('10" Sch 80S != Sch 80', get_pipe("10", "80S").wall_mm, 12.70)
check("luas 6\" Sch 40", p6.area_m2, math.pi * 0.15408 ** 2 / 4, 1e-9)

# ------------------------------------------------------------ friction
section("Friction factor")
f_lam, reg = HY.friction_factor(1000.0, 1e-4)
check("laminar f = 64/Re", f_lam, 0.064, 1e-12)
check("label laminar", reg, "laminar")
# Colebrook harus memenuhi persamaan implisitnya sendiri
re, eps = 1e5, 1e-4
f = HY.colebrook(re, eps)
lhs = 1.0 / math.sqrt(f)
rhs = -2.0 * math.log10(eps / 3.7 + 2.51 / (re * math.sqrt(f)))
check("Colebrook memenuhi persamaan implisit", lhs, rhs, 1e-9)
# batas pipa halus: Karman-Nikuradse
f_smooth = HY.colebrook(1e6, 0.0)
check("f pipa halus Re=1e6 ~ 0.01165", f_smooth, 0.01165, 3e-3)
# batas turbulen penuh: von Karman
eps2 = 0.01
f_rough = HY.colebrook(1e9, eps2)
f_vk = 1.0 / (2.0 * math.log10(3.7 / eps2)) ** 2
check("f turbulen penuh ~ von Karman", f_rough, f_vk, 1e-3)

# ------------------------------------------------------------- fitting
section("K-factor Crane TP-410")
check('f_T untuk 6"', FT.friction_factor_turbulent("6"), 0.015)
k = FT.resolve_k(FT.FittingItem("elbow_90_std", 1), "6", 0.02, 0.154)
check("elbow 90 std = 30 f_T", k.k_each, 30 * 0.015, 1e-12)
k = FT.resolve_k(FT.FittingItem("globe_valve", 2), "2", 0.02, 0.0525)
check("2x globe valve = 2 x 340 f_T", k.k_total, 2 * 340 * 0.019, 1e-12)
check("kontraksi mendadak beta=1 -> K=0",
      FT.k_sudden_contraction(0.999999), 0.0, 1e-4)
check("ekspansi mendadak beta->0 -> K=1",
      FT.k_sudden_enlargement(1e-6), 1.0, 1e-6)
check("exit pipa K=1", FT.resolve_k(FT.FittingItem("exit_pipe", 1),
                                    "6", 0.02, 0.154).k_each, 1.0)

# ------------------------------------------------------------- liquid
section("Hidraulik liquid")
w = from_coolprop("Water / Steam", 5e5, 293.15)
check("air 20 C densitas ~998.4", w.density, 998.4, 1e-3)
check("air 20 C viskositas ~1.002 cP", w.viscosity * 1000, 1.002, 5e-3)

q = 100 / 3600.0
r = HY.solve_liquid(p6.id_m, p6.area_m2, q * w.density, w.density,
                    w.viscosity, 100.0, 0.045e-3, p_inlet_pa=5e5)
v_hand = q / p6.area_m2
check("kecepatan = Q/A", r.velocity, v_hand, 1e-9)
check("Reynolds = rho v D / mu", r.reynolds,
      w.density * v_hand * p6.id_m / w.viscosity, 1e-9)
check("dP = f (L/D) rho v^2 / 2", r.dp_friction_pa,
      r.friction_factor * (100.0 / p6.id_m) * 0.5 * w.density * v_hand ** 2, 1e-9)
check("tanpa fitting, dP fitting = 0", r.dp_fittings_pa, 0.0)

# head statik: naik 10 m pada air harus = rho g h
r2 = HY.solve_liquid(p6.id_m, p6.area_m2, q * w.density, w.density,
                     w.viscosity, 0.0, 0.045e-3, elevation_change_m=10.0)
check("head statik = rho g h", r2.dp_static_pa,
      w.density * 9.80665 * 10.0, 1e-9)

# K = 10 harus menambah tepat 10 velocity head
r3 = HY.solve_liquid(p6.id_m, p6.area_m2, q * w.density, w.density,
                     w.viscosity, 100.0, 0.045e-3, k_total=10.0)
check("dP fitting = K x velocity head", r3.dp_fittings_pa,
      10.0 * 0.5 * w.density * v_hand ** 2, 1e-9)

# ---------------------------------------------------------------- gas
section("Hidraulik gas (isotermal)")
g = from_coolprop("Methane", 50e5, 300.0)
p8 = get_pipe("8", "40")
rg = HY.solve_gas(p8.id_m, p8.area_m2, 10000 / 3600.0, g.density, g.viscosity,
                  1000.0, 0.045e-3, 50e5, 300.0, gamma=g.gamma,
                  speed_of_sound=g.speed_of_sound)
check("tidak choked pada 8 inci", rg.choked, False)
check("massa kekal: rho1 v1 = rho2 v2",
      rg.density_inlet * rg.velocity,
      rg.density_outlet * rg.velocity_outlet, 1e-9)
# residual persamaan isotermal harus nol pada solusi
gflux = (10000 / 3600.0) / p8.area_m2
rt = 50e5 / g.density
resis = rg.friction_factor * 1000.0 / p8.id_m
resid = (50e5 ** 2 - rg.p_outlet_pa ** 2
         - gflux ** 2 * rt * (resis + 2 * math.log(50e5 / rg.p_outlet_pa)))
check("persamaan isotermal terpenuhi", resid / 50e5 ** 2, 0.0, 1e-7)

rs = HY.solve_gas(get_pipe("1", "40").id_m, get_pipe("1", "40").area_m2,
                  10000 / 3600.0, g.density, g.viscosity, 1000.0, 0.045e-3,
                  50e5, 300.0, gamma=g.gamma, speed_of_sound=g.speed_of_sound)
check("choked terdeteksi pada 1 inci", rs.choked, True)

# dP kecil harus konvergen ke Darcy incompressible
rg2 = HY.solve_gas(get_pipe("24", "STD").id_m, get_pipe("24", "STD").area_m2,
                   10000 / 3600.0, g.density, g.viscosity, 50.0, 0.045e-3,
                   50e5, 300.0, gamma=g.gamma, speed_of_sound=g.speed_of_sound)
v = (10000 / 3600.0) / g.density / get_pipe("24", "STD").area_m2
dp_darcy = (rg2.friction_factor * 50.0 / get_pipe("24", "STD").id_m
            * 0.5 * g.density * v ** 2)
check("dP kecil konvergen ke Darcy", rg2.dp_friction_pa, dp_darcy, 2e-3)

# ------------------------------------------------------------ erosional
section("API RP 14E")
# Ve = 100/sqrt(62.4 lb/ft3) = 12.66 ft/s = 3.859 m/s untuk air
check("Ve air (C=100) ~ 3.86 m/s",
      HY.erosional_velocity(999.55, 100.0), 3.859, 2e-3)
check("Ve skala 1/sqrt(rho)",
      HY.erosional_velocity(400.0, 100.0) / HY.erosional_velocity(100.0, 100.0),
      0.5, 1e-9)

# ------------------------------------------------------------ two-phase
section("Two-phase")
args = dict(id_m=p6.id_m, area_m2=p6.area_m2, m_liquid=50000 / 3600,
            m_gas=5000 / 3600, rho_l=850.0, rho_g=30.0, mu_l=5e-3,
            mu_g=1.2e-5, length_m=500.0, roughness_m=0.045e-3)
bb = TP.beggs_brill(surface_tension=0.02, inclination_deg=0.0,
                    pressure_pa=30e5, **args)
check("holdup >= no-slip holdup", bb.holdup_l >= bb.lambda_l, True)
check("holdup <= 1", bb.holdup_l <= 1.0, True)
check("v_mix = vsl + vsg", bb.v_mix, bb.v_sl + bb.v_sg, 1e-9)
check("densitas slip antara rho_g dan rho_l",
      30.0 <= bb.density_slip <= 850.0, True)
up = TP.beggs_brill(surface_tension=0.02, inclination_deg=10.0,
                    pressure_pa=30e5, **args)
down = TP.beggs_brill(surface_tension=0.02, inclination_deg=-10.0,
                      pressure_pa=30e5, **args)
check("dP naik > dP horizontal", up.dp_total_pa > bb.dp_total_pa, True)
check("dP turun < dP horizontal", down.dp_total_pa < bb.dp_total_pa, True)
check("holdup naik > holdup turun", up.holdup_l > down.holdup_l, True)
lm = TP.lockhart_martinelli(**args)
hg = TP.homogeneous(**args)
check("homogeneous < L-M (slip diabaikan)",
      hg.dp_friction_pa < lm.dp_friction_pa, True)

lq, vp, tsat = saturated_phases("Water / Steam", 10e5)
check("Tsat air pada 10 bar-a ~ 179.9 C", tsat - 273.15, 179.89, 1e-3)
check("rho liquid saturasi 10 bar ~ 887", lq.density, 887.1, 1e-3)

# ------------------------------------------------------------- kriteria
section("Kriteria")
v = CR.evaluate("pump_discharge", velocity=2.0, dp_per_100m=0.2e5,
                dp_total=1e5, density_for_erosion=998.0)
check("2 m/s pump discharge -> PASS", v.overall, "PASS")
v = CR.evaluate("pump_discharge", velocity=6.0, dp_per_100m=0.2e5,
                dp_total=1e5, density_for_erosion=998.0)
check("6 m/s pump discharge -> FAIL", v.overall, "FAIL")
v = CR.evaluate("pump_discharge", velocity=0.4, dp_per_100m=0.1e5,
                dp_total=1e5, density_for_erosion=998.0)
check("0.4 m/s (di bawah v_min liquid) -> FAIL", v.overall, "FAIL")
v = CR.evaluate("pump_discharge", velocity=2.0, dp_per_100m=0.2e5,
                dp_total=1e5, density_for_erosion=998.0,
                overrides=CR.CriteriaOverrides(v_max=1.5))
check("override v_max mengalahkan default", v.overall, "FAIL")

n = CR.npsh_available(101325.0, 2339.0, 998.0, 4.0, 5000.0, npsh_required_m=2.0)
check("NPSHa hitung tangan", n.npsh_available_m,
      (101325.0 - 2339.0) / (998.0 * 9.80665) + 4.0 - 5000.0 / (998.0 * 9.80665),
      1e-9)
check("NPSH margin cukup -> PASS", n.status, "PASS")
n2 = CR.npsh_available(101325.0, 99000.0, 998.0, 0.5, 5000.0,
                       npsh_required_m=3.0)
check("NPSHa < NPSHr -> FAIL", n2.status, "FAIL")

# ------------------------------------------------------------ end-to-end
section("End-to-end sizing")
req = SizingRequest(
    mode="compare", phase="liquid",
    fluid=FluidInput(name="Water / Steam",
                     pressure=Quantity(value=8, unit="barg"),
                     temperature=Quantity(value=40, unit="C")),
    flow=FlowInput(basis="volumetric", value=120, unit="m3/h"),
    line=LineInput(length=Quantity(value=250, unit="m"),
                   fittings=[FittingInput(key="elbow_90_lr", quantity=10)]),
    selection=SelectionInput(schedule="40", nps_max="16"),
    criteria=CriteriaInput(service="pump_discharge"),
)
res = run(req)
check("memilih 6 inci", res["selected"]["pipe"]["nps"], "6")
check("verdict PASS", res["selected"]["verdict"]["overall"], "PASS")
check("tabel banding berisi >1 ukuran", len(res["comparison"]) > 1, True)
check("kecepatan naik saat pipa mengecil",
      res["comparison"][0]["display"]["velocity"]
      > res["comparison"][-1]["display"]["velocity"], True)

# konsistensi SI vs US: ukuran terpilih harus sama
req_us = req.model_copy(deep=True)
req_us.unit_system = "US"
req_us.flow = FlowInput(basis="volumetric", value=120 * 4.402868, unit="gpm")
req_us.line.length = Quantity(value=250 / 0.3048, unit="ft")
res_us = run(req_us)
check("SI dan US memilih ukuran yang sama",
      res_us["selected"]["pipe"]["nps"], res["selected"]["pipe"]["nps"])
check("dP sama setelah konversi satuan",
      res_us["selected"]["hydraulics"]["dp_total_pa"],
      res["selected"]["hydraulics"]["dp_total_pa"], 1e-4)

# mode check
req_chk = req.model_copy(deep=True)
req_chk.mode = "check"
req_chk.pipe = {"nps": "3", "schedule": "40"}
res_chk = run(req_chk)
check("mode check menghormati ukuran yang diberikan",
      res_chk["selected"]["pipe"]["nps"], "3")
check("3 inci terlalu kecil -> FAIL",
      res_chk["selected"]["verdict"]["overall"], "FAIL")

# gas end-to-end
res_g = run(SizingRequest(
    mode="auto", phase="gas",
    fluid=FluidInput(name="Methane", pressure=Quantity(value=40, unit="bara"),
                     temperature=Quantity(value=35, unit="C")),
    flow=FlowInput(basis="mass", value=20, unit="t/h"),
    line=LineInput(length=Quantity(value=800, unit="m")),
    selection=SelectionInput(schedule="40", nps_max="24"),
    criteria=CriteriaInput(service="process_gas")))
check("gas menghasilkan verdict yang lolos",
      res_g["selected"]["verdict"]["overall"] in ("PASS", "WARN"), True)
check("gas melaporkan Mach",
      res_g["selected"]["hydraulics"]["mach_outlet"] is not None, True)

# NPSH terintegrasi
res_n = run(SizingRequest(
    mode="auto", phase="liquid",
    fluid=FluidInput(name="Water / Steam", pressure=Quantity(value=0, unit="barg"),
                     temperature=Quantity(value=90, unit="C")),
    flow=FlowInput(basis="volumetric", value=80, unit="m3/h"),
    line=LineInput(length=Quantity(value=25, unit="m")),
    selection=SelectionInput(schedule="40", nps_max="16"),
    criteria=CriteriaInput(service="pump_suction"),
    npsh=NpshInput(enabled=True, static_head=Quantity(value=4, unit="m"),
                   npsh_required=Quantity(value=3.5, unit="m"))))
check("NPSH dihitung", res_n["npsh"] is not None, True)
check("NPSH status PASS", res_n["npsh"]["status"], "PASS")

# two-phase end-to-end
res_tp = run(SizingRequest(
    mode="check", phase="twophase", pipe={"nps": "2", "schedule": "40"},
    fluid=FluidInput(source="manual", name="n/a",
                     density=Quantity(value=1, unit="kg/m3"),
                     viscosity=Quantity(value=1, unit="cP")),
    line=LineInput(length=Quantity(value=1500, unit="m")),
    selection=SelectionInput(schedule="40", nps_max="24"),
    criteria=CriteriaInput(service="twophase_flowline"),
    two_phase=TwoPhaseInput(
        definition="separate", surface_tension_n_per_m=0.025,
        liquid=FluidInput(source="manual", name="Crude",
                          density=Quantity(value=850, unit="kg/m3"),
                          viscosity=Quantity(value=4, unit="cP")),
        gas=FluidInput(name="Methane", pressure=Quantity(value=25, unit="bara"),
                       temperature=Quantity(value=40, unit="C")),
        liquid_flow=FlowInput(basis="mass", value=60, unit="t/h"),
        gas_flow=FlowInput(basis="mass", value=6, unit="t/h"))))
check('2" untuk 66 t/h dua-fasa -> FAIL',
      res_tp["selected"]["verdict"]["overall"], "FAIL")
check("two-phase melaporkan tekanan inlet dari fasa gas",
      res_tp["selected"]["hydraulics"]["p_inlet_pa"], 25e5, 1e-9)

# mode "quality": CoolProp tidak selalu punya korelasi tegangan permukaan
# (mis. udara) - kegagalan lookup harus MEMBERI PERINGATAN, bukan diam-diam
# jatuh ke nilai default 0.02 N/m tanpa jejak.
res_air = run(SizingRequest(
    mode="check", phase="twophase", pipe={"nps": "6", "schedule": "40"},
    fluid=FluidInput(name="Air", pressure=Quantity(value=5, unit="bara")),
    flow=FlowInput(basis="mass", value=1.0, unit="kg/s"),
    line=LineInput(length=Quantity(value=50, unit="m")),
    selection=SelectionInput(schedule="40", nps_max="24"),
    criteria=CriteriaInput(service="twophase_general"),
    two_phase=TwoPhaseInput(definition="quality", vapor_quality=0.15)))
check("fluida tanpa korelasi tegangan permukaan -> peringatan fallback",
      any("Tegangan permukaan" in w for w in res_air["warnings"]), True)

# fluida dengan korelasi lengkap (air) tidak boleh memicu peringatan itu
res_water = run(SizingRequest(
    mode="check", phase="twophase", pipe={"nps": "6", "schedule": "40"},
    fluid=FluidInput(name="Water / Steam", pressure=Quantity(value=3, unit="bara")),
    flow=FlowInput(basis="mass", value=8, unit="kg/s"),
    line=LineInput(length=Quantity(value=50, unit="m")),
    selection=SelectionInput(schedule="40", nps_max="24"),
    criteria=CriteriaInput(service="twophase_general"),
    two_phase=TwoPhaseInput(definition="quality", vapor_quality=0.15)))
check("fluida dengan korelasi lengkap -> tidak ada peringatan fallback",
      any("Tegangan permukaan" in w for w in res_water["warnings"]), False)

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
