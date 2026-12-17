"""
Uji regresi modul wall thickness ASME B31.3.

Jalankan:  python -m tests.test_thickness

Nilai acuan berasal dari penerapan langsung rumus B31.3 secara manual,
bukan dari output engine ini.
"""
from __future__ import annotations

import math
import sys

from backend.core import flange as FLG
from backend.core import materials as MAT
from backend.core import thickness as TH
from backend.core import units as U
from backend.core.pipe_data import OD_MM, get_pipe
from backend.core.pressure_design import PressureDesignError, run as run_pd
from backend.core.sizing import run as run_sizing
from backend.models.schemas import (
    CriteriaInput, FittingInput, FlowInput, FluidInput, LineInput,
    MaterialInput, PressureDesignInput, Quantity, SelectionInput,
    SizingRequest, ThicknessRequest,
)

PASSED = FAILED = 0


def check(name: str, got, want, tol=1e-6):
    global PASSED, FAILED
    if isinstance(want, (int, float)) and isinstance(got, (int, float)) \
            and not isinstance(want, bool) and not isinstance(got, bool):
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


def raises(name: str, fn, *args, **kw):
    global PASSED, FAILED
    try:
        fn(*args, **kw)
    except Exception:
        PASSED += 1
        print("  PASS  {}".format(name))
        return
    FAILED += 1
    print("  FAIL  {}  ->  tidak melempar exception".format(name))


def section(title: str):
    print("\n== {} ==".format(title))


# ------------------------------------------------------- satuan tekanan
section("Tekanan gauge (B31.3 memakai gauge, bukan absolut)")
check("10 barg -> 1.0 MPa gauge", U.to_si_gauge_pressure(10, "barg") / 1e6, 1.0, 1e-12)
check("11.01325 bara -> 1.0 MPa gauge",
      U.to_si_gauge_pressure(11.01325, "bara") / 1e6, 1.0, 1e-9)
check("0 barg -> 0 gauge", U.to_si_gauge_pressure(0, "barg"), 0.0, 1e-9)
check("1 atm absolut -> 0 gauge", U.to_si_gauge_pressure(1, "atm"), 0.0, 1e-9)
check("20 ksi -> 137.895 MPa", U.to_si_stress(20, "ksi") / 1e6, 137.8951459, 1e-9)
check("round-trip gauge psig",
      U.from_si_gauge_pressure(U.to_si_gauge_pressure(150, "psig"), "psig"),
      150.0, 1e-9)

# --------------------------------------------------------- koefisien Y
section("Koefisien Y, Table 304.1.1")
check("ferritik 200 C -> 0.4", MAT.y_coefficient("ferritic", 200.0)[0], 0.4)
check("ferritik 482 C -> 0.4", MAT.y_coefficient("ferritic", 482.0)[0], 0.4)
check("ferritik 510 C -> 0.5", MAT.y_coefficient("ferritic", 510.0)[0], 0.5)
check("ferritik 538 C -> 0.7", MAT.y_coefficient("ferritic", 538.0)[0], 0.7)
check("ferritik 621 C -> 0.7", MAT.y_coefficient("ferritic", 621.0)[0], 0.7)
check("austenitik 538 C -> 0.4", MAT.y_coefficient("austenitic", 538.0)[0], 0.4)
check("austenitik 593 C -> 0.5", MAT.y_coefficient("austenitic", 593.0)[0], 0.5)
check("austenitik 621 C -> 0.7", MAT.y_coefficient("austenitic", 621.0)[0], 0.7)
check("interpolasi ferritik 496 C", MAT.y_coefficient("ferritic", 496.0)[0],
      0.4 + 0.1 * (496 - 482) / (510 - 482), 1e-9)
check("cast iron -> 0.0", MAT.y_coefficient("cast_iron", 200.0)[0], 0.0)
# dinding tebal: Y = (d + 2c)/(D + d + 2c)
y_thick, basis = MAT.y_coefficient("ferritic", 100.0, od_mm=100.0, t_mm=20.0, c_mm=2.0)
check("dinding tebal pakai rumus geometrik", "dinding tebal" in basis, True)
check("Y dinding tebal = (d+2c)/(D+d+2c)", y_thick,
      (60.0 + 4.0) / (100.0 + 60.0 + 4.0), 1e-12)
raises("kelas Y tidak dikenal ditolak", MAT.y_coefficient, "unobtainium", 100.0)

# ------------------------------------------------------- allowable stress
section("Allowable stress")
s = MAT.allowable_stress("A106-B", 200.0)
check("A106-B pada 200 C = 137.9 MPa", s.stress_mpa, 137.9, 1e-9)
check("kelas Y A106-B = ferritic", s.y_class, "ferritic")
check("status data ditandai", s.status, "indicative")
check("material belum verified memicu peringatan",
      any("indicative" in w for w in s.warnings), True)
s2 = MAT.allowable_stress("A106-B", 232.0)   # antara 204 dan 260
lo, hi = 137.9, 130.3
check("interpolasi linear antar titik tabel", s2.stress_mpa,
      lo + (hi - lo) * (232.0 - 204.0) / (260.0 - 204.0), 1e-9)
raises("suhu di atas batas tabel ditolak",
       MAT.allowable_stress, "A106-B", 700.0)
s3 = MAT.allowable_stress("A106-B", -60.0)
check("suhu di bawah batas material memicu peringatan",
      any("suhu rendah" in w for w in s3.warnings), True)
sm = MAT.manual_stress(137.9, 200.0)
check("S manual tidak diberi peringatan verifikasi", sm.warnings, [])
check("S manual berstatus manual", sm.status, "manual")
raises("S manual <= 0 ditolak", MAT.manual_stress, 0.0, 200.0)

# ------------------------------------------------------ quality factor
section("Quality factor E dan W")
check("seamless -> E = 1.00", MAT.weld_quality_factor("seamless")[0], 1.00)
check("ERW -> E = 0.85", MAT.weld_quality_factor("erw")[0], 0.85)
check("furnace butt -> E = 0.60", MAT.weld_quality_factor("furnace_butt")[0], 0.60)
check("W = 1.0 untuk seamless di suhu tinggi",
      MAT.weld_strength_reduction_factor(700.0, False)[0], 1.0)
check("W = 1.0 untuk las memanjang di bawah creep",
      MAT.weld_strength_reduction_factor(400.0, True)[0], 1.0)
check("W < 1 untuk las memanjang di rentang creep",
      MAT.weld_strength_reduction_factor(650.0, True)[0] < 1.0, True)

# ----------------------------------------------------- rumus 304.1.2(a)
section("Rumus 304.1.2(a)")
# Hitung tangan: P=2 MPa, D=168.3, S=137.9, E=W=1, Y=0.4
p, d_od, s_al = 2.0, 168.3, 137.9
t_hand = p * d_od / (2.0 * (s_al * 1.0 * 1.0 + p * 0.4))
t_calc, y, basis, special = TH.pressure_design_thickness(
    p, d_od, s_al, 1.0, 1.0, "ferritic", 200.0)
check("t sesuai hitungan tangan", t_calc, t_hand, 1e-12)
check("Y = 0.4 pada 200 C", y, 0.4)
check("tidak perlu pertimbangan khusus", special, False)

# E = 0.85 harus menaikkan t
t_erw, _, _, _ = TH.pressure_design_thickness(p, d_od, s_al, 0.85, 1.0,
                                              "ferritic", 200.0)
check("E = 0.85 menaikkan t", t_erw > t_calc, True)
check("t dengan E=0.85 sesuai rumus", t_erw,
      p * d_od / (2.0 * (s_al * 0.85 + p * 0.4)), 1e-12)

# rumus tetap konsisten dengan MAWP (bolak-balik)
mawp = TH.mawp_from_thickness(t_calc, d_od, s_al, 1.0, 1.0, 0.4)
check("MAWP pada t hasil desain kembali ke P semula", mawp, p, 1e-9)

# deteksi pertimbangan khusus
_, _, _, sp1 = TH.pressure_design_thickness(70.0, 60.3, s_al, 1.0, 1.0,
                                            "ferritic", 100.0)
check("P/(SE) > 0.385 memicu pertimbangan khusus", sp1, True)

raises("tekanan <= 0 ditolak", TH.pressure_design_thickness,
       0.0, d_od, s_al, 1.0, 1.0, "ferritic", 200.0)
raises("E di luar (0,1] ditolak", TH.pressure_design_thickness,
       p, d_od, s_al, 1.5, 1.0, "ferritic", 200.0)

# --------------------------------------------------------- bend 304.2.1
section("Bend, para. 304.2.1")
i_in, _ = TH.bend_thinning_factor(1.5 * 168.3, 168.3, "intrados")
check("intrados R/D=1.5 -> I = 5/4", i_in, (4 * 1.5 - 1) / (4 * 1.5 - 2), 1e-12)
i_out, _ = TH.bend_thinning_factor(1.5 * 168.3, 168.3, "extrados")
check("extrados R/D=1.5 -> I = 7/8", i_out, (4 * 1.5 + 1) / (4 * 1.5 + 2), 1e-12)
check("sidewall -> I = 1.0",
      TH.bend_thinning_factor(1.5 * 168.3, 168.3, "sidewall")[0], 1.0)
check("intrados lebih kritis daripada extrados", i_in > i_out, True)
raises("R/D <= 0.5 ditolak", TH.bend_thinning_factor, 0.4 * 168.3, 168.3, "intrados")

# ------------------------------------------------------ hydrotest 345.4.2
section("Hydrotest, para. 345.4.2")
pt, _ = TH.hydrotest_pressure(2.0, 137.9, 137.9)
check("P_test = 1.5 x P_design bila S sama", pt, 3.0, 1e-12)
pt2, _ = TH.hydrotest_pressure(2.0, 137.9, 68.95)
check("P_test skala dengan rasio S", pt2, 6.0, 1e-12)
pt3, notes = TH.hydrotest_pressure(1.0, 1000.0, 100.0)
check("rasio S dibatasi 6.5", pt3, 1.5 * 6.5, 1e-12)
check("pembatasan rasio dicatat",
      any("6.5" in n for n in notes), True)

# -------------------------------------------------------- analisis penuh
section("Analisis penuh")
st = MAT.allowable_stress("A106-B", 200.0)
res = TH.analyse(od_mm=168.3, design_pressure_mpa=2.0, design_temperature_c=200.0,
                 stress=st, e_factor=1.0, w_factor=1.0, corrosion_mm=3.0,
                 mill_tolerance_pct=12.5, nps="6", min_schedule="40")
check("tm = t + c", res.t_minimum_mm, res.t_pressure_mm + 3.0, 1e-12)
check("T = tm / 0.875", res.t_nominal_required_mm, res.t_minimum_mm / 0.875, 1e-12)
check("memilih Sch STD dengan lantai Sch 40", res.selected_schedule, "STD")
check("dinding sisa = T*0.875 - c", res.wall_after_allowances_mm,
      7.11 * 0.875 - 3.0, 1e-9)
check("verdict PASS", res.verdict, "PASS")
check("utilisasi = t / dinding sisa", res.utilisation_pct,
      res.t_pressure_mm / res.wall_after_allowances_mm * 100.0, 1e-9)
check("MAWP > tekanan desain", res.mawp_mpa > 2.0, True)

# tanpa lantai schedule -> pilih yang lebih tipis, dan beri peringatan
res_thin = TH.analyse(od_mm=168.3, design_pressure_mpa=2.0,
                      design_temperature_c=200.0, stress=st, e_factor=1.0,
                      w_factor=1.0, corrosion_mm=0.0, mill_tolerance_pct=12.5,
                      nps="6")
check("tanpa lantai memilih schedule lebih tipis",
      get_pipe("6", res_thin.selected_schedule).wall_mm < 7.11, True)
check("peringatan 'lebih tipis daripada STD' muncul",
      any("lebih tipis daripada STD" in w for w in res_thin.warnings), True)

# tekanan sangat tinggi -> tidak ada schedule memadai
res_hi = TH.analyse(od_mm=60.3, design_pressure_mpa=70.0,
                    design_temperature_c=100.0, stress=st, e_factor=1.0,
                    w_factor=1.0, corrosion_mm=3.0, mill_tolerance_pct=12.5,
                    nps="2")
check("tekanan ekstrem -> perlu pertimbangan khusus",
      res_hi.special_consideration, True)
check("tekanan ekstrem -> tidak ada schedule memadai",
      res_hi.selected_schedule, None)

# konsistensi tangga schedule vs pemilihan
ladder = TH.schedule_ladder("6", 2.0, 200.0, st, 1.0, 1.0, 3.0, 0.0, 12.5,
                            res.y_coefficient)
sel_row = [r for r in ladder if r["schedule"] == res.selected_schedule][0]
check("schedule terpilih ditandai memadai di tangga", sel_row["adequate"], True)
check("tangga konsisten: adequate <=> wall >= T_required",
      all(r["adequate"] == (get_pipe("6", r["schedule"]).wall_mm
                            >= res.t_nominal_required_mm - 1e-9)
          for r in ladder), True)

# ------------------------------------------------------------ end-to-end
section("End-to-end /api/thickness")
out = run_pd(ThicknessRequest(
    nps="6", design_pressure=Quantity(value=20, unit="barg"),
    design_temperature=Quantity(value=200, unit="C"),
    material=MaterialInput(source="database", material_id="A106-B"),
    corrosion_allowance=Quantity(value=3, unit="mm"),
    min_schedule="40"))
check("verdict PASS", out["verdict"], "PASS")
check("t sama dengan hitungan engine", out["t_pressure_mm"], t_hand, 1e-9)
check("hydrotest = 1.5 x 20 barg", out["hydrotest"]["test_pressure_display"],
      30.0, 1e-6)
check("tangga schedule disertakan", len(out["ladder"]) > 5, True)
check("status material diteruskan ke hasil", out["material_status"], "indicative")

# SI vs US harus menghasilkan schedule yang sama
out_si = run_pd(ThicknessRequest(
    nps="8", design_pressure=Quantity(value=50, unit="barg"),
    design_temperature=Quantity(value=250, unit="C"),
    corrosion_allowance=Quantity(value=3.175, unit="mm")))
out_us = run_pd(ThicknessRequest(
    unit_system="US", nps="8",
    design_pressure=Quantity(value=725.189, unit="psig"),
    design_temperature=Quantity(value=482.0, unit="F"),
    corrosion_allowance=Quantity(value=0.125, unit="in")))
check("SI dan US memilih schedule sama",
      out_us["selected_schedule"], out_si["selected_schedule"])
check("t identik setelah konversi satuan",
      out_us["t_pressure_mm"], out_si["t_pressure_mm"], 1e-3)

# S manual mengalahkan database
out_man = run_pd(ThicknessRequest(
    nps="6", design_pressure=Quantity(value=20, unit="barg"),
    design_temperature=Quantity(value=200, unit="C"),
    material=MaterialInput(source="manual", stress=Quantity(value=20, unit="ksi"),
                           y_class="ferritic")))
check("S manual 20 ksi ~ S tabel A106-B", out_man["t_pressure_mm"], t_hand, 1e-3)
check("S manual tidak memicu peringatan verifikasi",
      not any("indicative" in w for w in out_man["warnings"]), True)

# tekanan vakum/gauge <= 0 ditolak dengan pesan yang jelas
raises("tekanan gauge <= 0 ditolak", run_pd, ThicknessRequest(
    nps="6", design_pressure=Quantity(value=0, unit="barg"),
    design_temperature=Quantity(value=100, unit="C")))

# bend menaikkan ketebalan
out_bend = run_pd(ThicknessRequest(
    nps="6", design_pressure=Quantity(value=20, unit="barg"),
    design_temperature=Quantity(value=200, unit="C"),
    bend_radius=Quantity(value=252.45, unit="mm"), bend_location="intrados"))
out_str = run_pd(ThicknessRequest(
    nps="6", design_pressure=Quantity(value=20, unit="barg"),
    design_temperature=Quantity(value=200, unit="C")))
check("bend intrados lebih tebal daripada pipa lurus",
      out_bend["t_pressure_mm"] > out_str["t_pressure_mm"], True)

# ---------------------------------------------------- integrasi ke sizing
section("Integrasi sizing + B31.3")
base = dict(
    mode="auto", phase="liquid",
    fluid=FluidInput(name="Water / Steam",
                     pressure=Quantity(value=8, unit="barg"),
                     temperature=Quantity(value=40, unit="C")),
    flow=FlowInput(basis="volumetric", value=120, unit="m3/h"),
    line=LineInput(length=Quantity(value=250, unit="m"),
                   fittings=[FittingInput(key="elbow_90_lr", quantity=10)]),
    selection=SelectionInput(schedule="40", nps_max="16"),
    criteria=CriteriaInput(service="pump_discharge"),
)
r = run_sizing(SizingRequest(**base, pressure_design=PressureDesignInput(
    enabled=True,
    design_pressure=Quantity(value=16, unit="barg"),
    design_temperature=Quantity(value=80, unit="C"),
    material=MaterialInput(material_id="A106-B"),
    corrosion_allowance=Quantity(value=3, unit="mm"),
    min_schedule="40")))
check("blok pressure_design ada di hasil", r["pressure_design"] is not None, True)
check("B31.3 dijalankan pada ukuran hidraulik terpilih",
      r["pressure_design"]["nps"], r["selected"]["pipe"]["nps"])
check("schedule sama dengan hasil sizing",
      r["pressure_design"]["selected_schedule"], r["selected"]["pipe"]["schedule"])
check("verdict B31.3 PASS", r["pressure_design"]["verdict"], "PASS")

# tanpa tekanan desain -> pakai tekanan operasi + peringatan keras
r2 = run_sizing(SizingRequest(**base, pressure_design=PressureDesignInput(
    enabled=True, material=MaterialInput(material_id="A106-B"))))
check("tekanan desain kosong memicu peringatan eksplisit",
      any("tekanan\nOPERASI" in w.replace(" ", "\n") or "OPERASI" in w
          for w in r2["warnings"]), True)

# tekanan desain tinggi -> FAIL + saran schedule
r3 = run_sizing(SizingRequest(**base, pressure_design=PressureDesignInput(
    enabled=True,
    design_pressure=Quantity(value=200, unit="barg"),
    design_temperature=Quantity(value=200, unit="C"),
    material=MaterialInput(material_id="A106-B"),
    corrosion_allowance=Quantity(value=3, unit="mm"))))
check("Sch 40 gagal pada 200 barg", r3["pressure_design"]["verdict"], "FAIL")
check("schedule pengganti disarankan",
      r3["pressure_design"].get("suggested_schedule") is not None, True)
sug = r3["pressure_design"]["suggested_schedule"]
check("schedule saran memang lebih tebal",
      get_pipe(r3["selected"]["pipe"]["nps"], sug).wall_mm
      > get_pipe(r3["selected"]["pipe"]["nps"], "40").wall_mm, True)
check("peringatan menyebut hidraulik perlu dihitung ulang",
      any("dihitung ulang" in w for w in r3["warnings"]), True)

# modul sizing tetap jalan tanpa blok pressure design
r4 = run_sizing(SizingRequest(**base))
check("pressure_design null bila tidak diminta", r4["pressure_design"], None)

section("Rating flange ASME B16.5")
_fg = FLG.group_list()
check("File rating flange ada", FLG.DATA_FILE.is_file(), True)
check("Minimal satu grup material", len(_fg) >= 1, True)
check("Grup default terbaca", FLG.default_group(), "1.1")
check("Tabel bawaan lolos validator konsistensi",
      FLG.validate_group(FLG._group()[1]), [])

# Interpolasi linear antar titik tabel
_t = FLG._group()[1]["temperatures_c"]
_r = FLG._group()[1]["classes"]["150"]
_i = _t.index(50)
_mid_t = (_t[_i] + _t[_i + 1]) / 2.0
check("Interpolasi tepat di tengah dua titik tabel",
      FLG.rating_at(None, "150", _mid_t),
      (_r[_i] + _r[_i + 1]) / 2.0, 1e-9)
check("Tepat di titik tabel mengembalikan nilai tabel",
      FLG.rating_at(None, "150", _t[_i]), _r[_i], 1e-12)
check("Rating turun saat suhu naik",
      FLG.rating_at(None, "150", 400) < FLG.rating_at(None, "150", 100), True)
check("Kelas lebih tinggi punya rating lebih besar",
      FLG.rating_at(None, "300", 200) > FLG.rating_at(None, "150", 200), True)

# Ekstrapolasi ditolak - di ujung atas rating turun cepat (creep)
raises("Suhu di atas tabel ditolak", FLG.rating_at, None, "150", 900.0)
raises("Suhu di bawah tabel ditolak", FLG.rating_at, None, "150", -200.0)
raises("Kelas tak dikenal ditolak", FLG.rating_at, None, "999", 100.0)
raises("Grup tak dikenal ditolak", FLG.rating_at, "tidak_ada", "150", 100.0)

# Pemilihan kelas: paling rendah yang memadai
_sel = FLG.select_class(15.0, 100.0)
check("Kelas terpilih memadai",
      _sel.selected_rating_barg >= 15.0, True)
check("Verdict PASS", _sel.status_verdict, "PASS")
_lower = [c for c in _sel.candidates
          if float(c["class"]) < float(_sel.selected_class)]
check("Tidak ada kelas lebih rendah yang memadai",
      all(not c["adequate"] for c in _lower), True)
check("Margin konsisten dengan rating",
      _sel.margin_pct, (_sel.selected_rating_barg / 15.0 - 1.0) * 100.0, 1e-9)
check("Peringatan status indicative muncul",
      any("indicative" in w for w in _sel.warnings), True)

_hi = FLG.select_class(500.0, 100.0)
check("Tekanan di luar jangkauan semua kelas -> FAIL",
      _hi.status_verdict, "FAIL")
check("FAIL tidak memilih kelas", _hi.selected_class, None)
raises("Tekanan desain nol ditolak", FLG.select_class, 0.0, 100.0)

# Validator menangkap salah ketik tabel
import copy as _copy
_bad = _copy.deepcopy(FLG._group()[1])
_bad["classes"]["150"][5] = 999.0
check("Validator menangkap rating yang naik saat suhu naik",
      any("NAIK" in p for p in FLG.validate_group(_bad)), True)
_bad2 = _copy.deepcopy(FLG._group()[1])
_bad2["classes"]["300"] = [x * 0.1 for x in _bad2["classes"]["150"]]
check("Validator menangkap kelas tinggi yang lebih lemah",
      any("tidak lebih kuat" in p for p in FLG.validate_group(_bad2)), True)
_bad3 = _copy.deepcopy(FLG._group()[1])
_bad3["classes"]["150"].pop()
check("Validator menangkap jumlah rating tidak cocok",
      any("tidak sama dengan jumlah suhu" in p
          for p in FLG.validate_group(_bad3)), True)

# Terintegrasi ke modul thickness
_pdf = run_pd(ThicknessRequest(
    nps="6", design_pressure=Quantity(value=20, unit="barg"),
    design_temperature=Quantity(value=200, unit="C"), flange_check=True))
check("Blok flange muncul bila diminta", _pdf["flange"] is not None, True)
check("Flange terpilih pada kondisi desain yang sama",
      _pdf["flange"]["temperature_c"], 200.0, 1e-6)
check("Tekanan flange = tekanan desain pipa",
      _pdf["flange"]["design_pressure_barg"], 20.0, 1e-3)
_pdn = run_pd(ThicknessRequest(
    nps="6", design_pressure=Quantity(value=20, unit="barg"),
    design_temperature=Quantity(value=200, unit="C")))
check("Blok flange null bila tidak diminta", _pdn["flange"], None)

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
