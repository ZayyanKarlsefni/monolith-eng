"""
Uji regresi modul control valve (IEC 60534-2-1) dan satuan kondisi standar.

Jalankan:  python -m tests.test_control_valve
"""
from __future__ import annotations

import math
import sys

from backend.core import control_valve as CV
from backend.core import units as U
from backend.core.cv_service import CvServiceError, run
from backend.models.schemas import (
    ControlValveRequest, FlowInput, FluidInput, Quantity, ValveCaseInput,
)

PASSED = FAILED = 0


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


GLOBE = CV.get_style("globe_parabolic_open")


# ------------------------------------------------------- definisi Kv
section("Definisi Kv")
# Kv = laju air (rho 1000) dalam m3/h pada dP 1 bar - ini definisinya sendiri
out = CV.size_liquid(q_m3s=100 / 3600, density=1000.0, p1_pa=2e5, p2_pa=1e5,
                     pv_pa=None, pc_pa=None, style=GLOBE)
check("100 m3/h air pada dP 1 bar -> Kv = 100", out["kv"], 100.0, 1e-12)
check("Cv = 1.156 * Kv", 100.0 * CV.CV_PER_KV, 115.6, 1e-12)
out2 = CV.size_liquid(q_m3s=200 / 3600, density=1000.0, p1_pa=2e5, p2_pa=1e5,
                      pv_pa=None, pc_pa=None, style=GLOBE)
check("laju dua kali -> Kv dua kali", out2["kv"], 200.0, 1e-12)
out3 = CV.size_liquid(q_m3s=100 / 3600, density=1000.0, p1_pa=5e5, p2_pa=1e5,
                      pv_pa=None, pc_pa=None, style=GLOBE)
check("dP empat kali -> Kv separuh", out3["kv"], 50.0, 1e-12)
out4 = CV.size_liquid(q_m3s=100 / 3600, density=4000.0, p1_pa=2e5, p2_pa=1e5,
                      pv_pa=None, pc_pa=None, style=GLOBE)
check("densitas empat kali -> Kv dua kali", out4["kv"], 200.0, 1e-12)
check("konstanta SI = 1/36000", CV.KV_TO_SI, 1.0 / 36000.0, 1e-15)
raises("dP <= 0 ditolak", CV.size_liquid, 0.01, 1000.0, 1e5, 1e5,
       None, None, GLOBE)
raises("laju <= 0 ditolak", CV.size_liquid, 0.0, 1000.0, 2e5, 1e5,
       None, None, GLOBE)


# --------------------------------------------------- faktor geometri Fp
section("Faktor geometri Fp")
check("valve = pipa -> Fp = 1",
      CV.piping_geometry_factor(100.0, 100.0, 100.0)[0], 1.0)
check("valve = pipa -> sumK = 0",
      CV.piping_geometry_factor(100.0, 100.0, 100.0)[1], 0.0)
# verifikasi konstanta 625.4 lewat hitungan tangan penuh
KV, D_MM, SUM_K = 100.0, 50.0, 1.0
q = KV * CV.KV_TO_SI * math.sqrt(1e5 / 1000.0)          # m3/s pada dP 1 bar
a = math.pi * (D_MM / 1000.0) ** 2 / 4.0
dp_fit = SUM_K * 1000.0 * (q / a) ** 2 / 2.0
fp_hand = math.sqrt(1e5 / (1e5 + dp_fit))               # Kv_eff/Kv
const = 8e12 / (math.pi ** 2 * 36000.0 ** 2)
fp_formula = 1.0 / math.sqrt(1.0 + const * SUM_K * (KV / D_MM ** 2) ** 2)
check("konstanta Fp = 625.44", const, 625.44, 1e-4)
check("Fp rumus == Fp hitungan tangan", fp_formula, fp_hand, 1e-4)
# reducer nyata
fp, sk = CV.piping_geometry_factor(100.0, 50.0, 100.0)
check("valve lebih kecil -> Fp < 1", fp < 1.0, True)
check("sumK reducer+expander > 0", sk > 0, True)
check("valve makin kecil -> Fp makin turun",
      CV.piping_geometry_factor(100.0, 40.0, 100.0)[0] < fp, True)
# Fp mendekati 1 saat Kv mengecil, tetapi tidak pernah persis 1 selama
# masih ada reducer - jadi yang diuji adalah nilainya sangat dekat 1 DAN
# jauh lebih dekat daripada kasus Kv besar.
_fp_small = CV.piping_geometry_factor(5.0, 50.0, 100.0)[0]
check("Kv kecil -> Fp mendekati 1", _fp_small, 1.0, 2e-3)
check("Fp Kv kecil jauh lebih dekat ke 1 daripada Kv besar",
      (1.0 - _fp_small) < (1.0 - fp) / 100.0, True)
raises("pipa lebih kecil daripada valve ditolak",
       CV.piping_geometry_factor, 100.0, 100.0, 50.0)


# ---------------------------------------------------- faktor ekspansi Y
section("Faktor ekspansi Y dan choked gas")
y, xc, ch = CV.expansion_factor(0.0, 1.4, 0.72)
check("x = 0 -> Y = 1", y, 1.0, 1e-12)
check("Fgamma = gamma/1.4: k=1.4 -> x_choked = xT", xc, 0.72, 1e-12)
check("x = 0 -> belum choked", ch, False)
y, xc, ch = CV.expansion_factor(0.72, 1.4, 0.72)
check("x = x_choked -> Y = 2/3", y, 2.0 / 3.0, 1e-12)
check("x = x_choked -> choked", ch, True)
y2, _, _ = CV.expansion_factor(0.95, 1.4, 0.72)
check("Y tidak turun di bawah 2/3", y2, 2.0 / 3.0, 1e-12)
y3, xc3, _ = CV.expansion_factor(0.2, 1.3, 0.72)
check("k = 1.3 -> x_choked = xT*1.3/1.4", xc3, 0.72 * 1.3 / 1.4, 1e-12)
check("Y turun linear terhadap x",
      CV.expansion_factor(0.36, 1.4, 0.72)[0], 1.0 - 0.36 / (3 * 0.72), 1e-12)
raises("xT <= 0 ditolak", CV.expansion_factor, 0.1, 1.4, 0.0)


# -------------------------------------------------------------- Ff
section("Ff dan choked cairan")
check("Pv/Pc = 0 -> Ff = 0.96", CV.ff_factor(0.0, 1e7), 0.96, 1e-12)
check("Pv/Pc = 0.25 -> Ff = 0.82", CV.ff_factor(2.5e6, 1e7), 0.82, 1e-12)
check("Pv = Pc -> Ff = 0.68", CV.ff_factor(1e7, 1e7), 0.68, 1e-12)

# choked cairan: dP >= FL^2 (P1 - Ff Pv)
p1, pv, pc = 12e5, 4.76e5, 2.2e7
ff = CV.ff_factor(pv, pc)
dp_choked = 0.90 ** 2 * (p1 - ff * pv)
just_below = CV.size_liquid(0.02, 900.0, p1, p1 - dp_choked * 0.95, pv, pc, GLOBE)
just_above = CV.size_liquid(0.02, 900.0, p1, p1 - dp_choked * 1.05, pv, pc, GLOBE)
check("dP sedikit di bawah dP_choked -> belum choked", just_below["choked"], False)
check("dP sedikit di atas dP_choked -> choked", just_above["choked"], True)
check("dP efektif dibatasi dP_choked",
      just_above["dp_effective_pa"], dp_choked, 1e-9)
check("dP_choked dilaporkan", just_above["dp_choked_pa"], dp_choked, 1e-9)
check("menaikkan dP setelah choked tidak menambah Kv",
      CV.size_liquid(0.02, 900.0, p1, 1e5, pv, pc, GLOBE)["kv"],
      just_above["kv"], 1e-9)

# flashing
fl = CV.size_liquid(0.02, 900.0, p1, pv * 0.5, pv, pc, GLOBE)
check("P2 < Pv -> flashing", fl["flashing"], True)
check("flashing dilaporkan sebagai risiko", fl["cavitation_risk"], "flashing")
nf = CV.size_liquid(0.02, 900.0, p1, 11e5, pv, pc, GLOBE)
check("dP kecil -> tidak flashing, tidak kavitasi",
      (nf["flashing"], nf["cavitation_risk"]), (False, "none"))

# sigma
check("sigma = (P1 - Pv)/dP", nf["sigma"], (p1 - pv) / (p1 - 11e5), 1e-12)
check("tanpa Pv -> tidak ada cek choked/kavitasi",
      CV.size_liquid(0.02, 900.0, p1, 1e5, None, None, GLOBE)["choked"], False)

# FL lebih rendah -> lebih cepat choked
low_fl = CV.size_liquid(0.02, 900.0, p1, p1 - dp_choked * 0.95, pv, pc,
                        GLOBE, fl_override=0.55)
check("FL rendah -> choked lebih cepat", low_fl["choked"], True)


# ----------------------------------------------------------- bukaan
section("Karakteristik dan bukaan")
check("linear: Kv/Kv_rated = travel",
      CV.opening_percent(50.0, 100.0, "linear"), 50.0, 1e-12)
check("equal %: Kv = Kv_rated -> 100%",
      CV.opening_percent(100.0, 100.0, "equal_percentage"), 100.0, 1e-12)
check("equal %: rasio = 1/R -> 0%",
      CV.opening_percent(2.0, 100.0, "equal_percentage", 50.0), 0.0, 1e-9)
check("equal % R=50 pada 80% travel -> rasio 50^-0.2",
      CV.opening_percent(50.0 ** -0.2 * 100.0, 100.0, "equal_percentage"),
      80.0, 1e-9)
check("Kv > Kv_rated -> lebih dari 100%",
      CV.opening_percent(150.0, 100.0, "linear") > 100.0, True)
check("Kv_rated tidak diisi -> None",
      CV.opening_percent(50.0, 0.0, "linear"), None)


# ------------------------------------------------------------ Reynolds
section("Reynolds valve")
check("A_eq = Kv/50911", CV.equivalent_flow_area(100.0),
      100.0 / (36000.0 * math.sqrt(2.0)), 1e-15)
check("Kv=100 -> d_eq = 50 mm",
      math.sqrt(4 * CV.equivalent_flow_area(100.0) / math.pi) * 1000.0,
      50.0, 2e-3)
re_air = CV.valve_reynolds(0.0278, 100.0, 0.46, 1e-6)
re_visc = CV.valve_reynolds(0.0278, 100.0, 0.46, 1e-3)
check("viskositas 1000x -> Re 1000x lebih kecil", re_air / re_visc, 1000.0, 1e-9)
check("Re air besar", re_air > 1e5, True)
check("viskositas nol -> Re tak hingga",
      math.isinf(CV.valve_reynolds(0.01, 100.0, 0.46, 0.0)), True)


# --------------------------------------------------- satuan standar
section("Satuan aliran kondisi standar")
check("Nm3/h dikenali sebagai satuan standar", U.is_standard_flow("Nm3/h"), True)
check("m3/h bukan satuan standar", U.is_standard_flow("m3/h"), False)
check("rho_std udara pada 0 C = 1.2922 kg/m3",
      U.standard_density("Nm3/h", 0.0289647), 1.2922, 1e-3)
check("rho_std = P*M/(R*T)", U.standard_density("Nm3/h", 0.0160428),
      101325.0 * 0.0160428 / (8.314462618 * 273.15), 1e-12)
check("Sm3 (15 C) lebih ringan daripada Nm3 (0 C)",
      U.standard_density("Sm3/h", 0.0289647)
      < U.standard_density("Nm3/h", 0.0289647), True)
check("1 MMscfd metana = 0.2219 kg/s",
      U.to_si_standard_flow(1.0, "MMscfd", 0.0160428), 0.2219, 2e-3)
check("MMscfd = 1000 x MSCFD",
      U.to_si_standard_flow(1.0, "MMscfd", 0.016),
      U.to_si_standard_flow(1000.0, "MSCFD", 0.016), 1e-12)
check("Nm3/d = Nm3/h / 24",
      U.to_si_standard_flow(24.0, "Nm3/d", 0.016),
      U.to_si_standard_flow(1.0, "Nm3/h", 0.016), 1e-12)
raises("tanpa massa molar ditolak", U.standard_density, "Nm3/h", None)
raises("massa molar <= 0 ditolak", U.standard_density, "Nm3/h", 0.0)


# ------------------------------------------------------------ end-to-end
section("End-to-end /api/cv")


def case(n, q, p1, p2, basis="volumetric", unit="m3/h"):
    return ValveCaseInput(
        name=n, flow=FlowInput(basis=basis, value=q, unit=unit),
        p1=Quantity(value=p1, unit="bara"), p2=Quantity(value=p2, unit="bara"))


def cv(**kw):
    base = dict(
        tag="FV-101", phase="liquid",
        fluid=FluidInput(name="Water / Steam",
                         temperature=Quantity(value=60, unit="C")),
        valve_style="globe_cage_open", characteristic="equal_percentage",
        cases=[case("minimum", 30, 12.0, 9.0), case("normal", 90, 11.5, 8.5),
               case("maksimum", 130, 11.0, 8.0)],
        pipe_nps="4")
    base.update(kw)
    return run(ControlValveRequest(**base))


r = cv()
cases = r["display"]["cases"]
check("tiga kasus terhitung", len(cases), 3)
check("Kv naik terhadap laju",
      cases[0]["kv"] < cases[1]["kv"] < cases[2]["kv"], True)
check("Cv = 1.156 Kv", cases[1]["cv"], cases[1]["kv"] * 1.156, 1e-12)
check("saran Kv rated diberikan bila belum diisi",
      r["suggestion"] is not None, True)
check("saran Kv rated > Kv maksimum",
      r["suggestion"]["kv_rated_min"] > cases[2]["kv"], True)
# hitungan tangan kasus normal (tanpa Fp, valve seukuran pipa)
r_nofp = cv(pipe_nps=None, cases=[case("normal", 90, 11.5, 8.5)])
rho = r_nofp["cases"][0]["flow_kg_s"] / r_nofp["cases"][0]["flow_m3s"]
kv_hand = 90.0 * math.sqrt((rho / 1000.0) / 3.0)
check("Kv sesuai definisi Kv = Q*sqrt(SG/dP)",
      r_nofp["display"]["cases"][0]["kv"], kv_hand, 1e-9)
check("tanpa pipa -> Fp = 1", r_nofp["display"]["cases"][0]["fp"], 1.0)

# Fp aktif bila valve lebih kecil daripada pipa
r_fp = cv(valve_nps="3", pipe_nps="6")
check("valve 3 inci di pipa 6 inci -> Fp < 1",
      r_fp["display"]["cases"][2]["fp"] < 1.0, True)
check("Fp menaikkan Kv yang dibutuhkan",
      r_fp["display"]["cases"][2]["kv"] > cases[2]["kv"], True)
raises("valve lebih besar daripada pipa ditolak", cv,
       valve_nps="8", pipe_nps="4")

# bukaan dengan Kv rated
r_op = cv(kv_rated=165.0)
ops = [c["opening_pct"] for c in r_op["display"]["cases"]]
check("bukaan naik terhadap laju", ops[0] < ops[1] < ops[2], True)
check("semua bukaan di rentang kerja baik",
      all(20.0 <= o <= 80.0 for o in ops), True)
check("verdict PASS", r_op["overall"], "PASS")
check("tidak ada saran Kv rated bila sudah diisi", r_op["suggestion"], None)

r_small = cv(kv_rated=60.0)
check("Kv rated terlalu kecil -> ada check FAIL",
      any(c["status"] == "FAIL" for c in r_small["checks"]), True)
check("dan overall FAIL", r_small["overall"], "FAIL")

r_big = cv(kv_rated=5000.0)
check("Kv rated terlalu besar -> bukaan sangat kecil",
      r_big["display"]["cases"][0]["opening_pct"] < 20.0, True)

# cv_rated dikonversi ke kv_rated
r_cvr = cv(cv_rated=165.0 * 1.156)
check("cv_rated diubah menjadi kv_rated", r_cvr["kv_rated"], 165.0, 1e-9)

section("Kavitasi dan flashing end-to-end")
hot = dict(fluid=FluidInput(name="Water / Steam",
                            temperature=Quantity(value=150, unit="C")),
           valve_style="globe_parabolic_open", pipe_nps="4")
r1 = cv(cases=[case("a", 60, 12, 10)], **hot)
r2 = cv(cases=[case("a", 60, 12, 7)], **hot)
r3 = cv(cases=[case("a", 60, 12, 5.2)], **hot)
r4 = cv(cases=[case("a", 60, 12, 3.0)], **hot)
risks = [x["display"]["cases"][0]["cavitation_risk"] for x in (r1, r2, r3, r4)]
check("urutan risiko: none -> incipient -> severe -> flashing",
      risks, ["none", "incipient", "severe", "flashing"])
sigmas = [x["display"]["cases"][0]["sigma"] for x in (r1, r2, r3, r4)]
check("sigma turun saat dP naik",
      sigmas[0] > sigmas[1] > sigmas[2] > sigmas[3], True)

section("Gas end-to-end")
gas = dict(phase="gas",
           fluid=FluidInput(name="Methane",
                            temperature=Quantity(value=40, unit="C")),
           pipe_nps="6")
r_globe = cv(valve_style="globe_cage_open",
             cases=[case("rendah", 5, 30, 27, "mass", "t/h"),
                    case("tinggi", 5, 30, 12, "mass", "t/h")], **gas)
r_bfly = cv(valve_style="butterfly_90",
            cases=[case("rendah", 5, 30, 27, "mass", "t/h"),
                   case("tinggi", 5, 30, 12, "mass", "t/h")], **gas)
check("globe xT 0.75 belum choked pada x = 0.6",
      r_globe["display"]["cases"][1]["choked"], False)
check("butterfly xT 0.20 sudah choked pada x = 0.6",
      r_bfly["display"]["cases"][1]["choked"], True)
check("x = dP/P1", r_globe["display"]["cases"][1]["x"], 18.0 / 30.0, 1e-9)
check("Y dilaporkan untuk gas",
      r_globe["display"]["cases"][0]["y"] is not None, True)
check("Mach keluar dihitung",
      r_globe["display"]["cases"][0]["outlet_mach"] is not None, True)

# satuan standar pada control valve
r_std = cv(cases=[case("normal", 20, 30, 27, "volumetric", "MMscfd")], **gas)
check("MMscfd diterima di control valve",
      r_std["cases"][0]["flow_kg_s"], 20 * 0.2219, 3e-3)

section("Koreksi bilangan Reynolds FR (IEC 60534-2-1)")


def visc_cv(fr=None, visc=500.0):
    return run(ControlValveRequest(
        phase="liquid",
        fluid=FluidInput(source="manual", name="Oli kental",
                         density=Quantity(value=900, unit="kg/m3"),
                         viscosity=Quantity(value=visc, unit="cP"),
                         pressure=Quantity(value=10, unit="barg"),
                         temperature=Quantity(value=40, unit="C")),
        cases=[ValveCaseInput(
            name="normal",
            flow=FlowInput(basis="volumetric", value=20, unit="m3/h"),
            p1=Quantity(value=10, unit="barg"),
            p2=Quantity(value=7, unit="barg"), fr=fr)]))


_visc = visc_cv()["cases"][0]
_thin = visc_cv(visc=1.0)["cases"][0]
check("Fluida kental: Re valve di bawah ambang turbulen",
      _visc["reynolds"] < CV.RE_TURBULENT_MIN, True)
check("Fluida kental ditandai butuh FR", _visc["fr_needed"], True)
check("Fluida encer tidak butuh FR", _thin["fr_needed"], False)
check("Tanpa FR, Kv sama dengan nilai turbulen",
      _visc["kv"], _visc["kv_turbulent"], 1e-12)
check("Peringatan menyebut Kv terlalu kecil",
      any("TERLALU KECIL" in w for w in _visc["warnings"]), True)

_fr = visc_cv(fr=0.7)["cases"][0]
check("FR diterapkan: Kv = Kv_turbulen / FR",
      _fr["kv"], _fr["kv_turbulent"] / 0.7, 1e-9)
check("FR menaikkan Kv (arah konservatif)",
      _fr["kv"] > _fr["kv_turbulent"], True)
check("FR yang dipakai dilaporkan", _fr["fr"], 0.7, 1e-12)
check("Kv turbulen tetap dilaporkan untuk perbandingan",
      _fr["kv_turbulent"], _visc["kv_turbulent"], 1e-12)

# FR = 1 harus identik dengan tanpa koreksi
check("FR = 1 tidak mengubah Kv",
      visc_cv(fr=1.0)["cases"][0]["kv"], _visc["kv_turbulent"], 1e-12)

# Saran ukuran harus menolak diandalkan bila FR belum diisi
check("Saran Kv rated ditandai TIDAK andal tanpa FR",
      visc_cv()["suggestion"]["reliable"], False)
check("Saran Kv rated andal setelah FR diisi",
      visc_cv(fr=0.7)["suggestion"]["reliable"], True)
check("Saran Kv rated ikut naik setelah FR diisi",
      visc_cv(fr=0.7)["suggestion"]["kv_rated_min"]
      > visc_cv()["suggestion"]["kv_rated_min"], True)

# FR > 1 tidak punya makna fisis: kekentalan hanya mengurangi kapasitas
raises("FR > 1 ditolak", CV.apply_fr, 10.0, 1.5)
raises("FR nol ditolak", CV.apply_fr, 10.0, 0.0)
raises("FR negatif ditolak", CV.apply_fr, 10.0, -0.5)
check("apply_fr aritmetika benar", CV.apply_fr(10.0, 0.5), 20.0, 1e-12)

section("Penanganan input")
raises("tanpa kasus ditolak", cv, cases=[])
raises("P2 >= P1 ditolak", cv, cases=[case("x", 50, 10, 10)])
raises("jenis valve tidak dikenal ditolak", cv, valve_style="tidak_ada")

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
