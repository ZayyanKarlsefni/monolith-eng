"""
Uji regresi modul sanitary tube (ASME BPE).

Jalankan:  python -m tests.test_sanitary

Yang dikunci di sini:
  - korelasi penetrasi dead-leg direproduksi terhadap tabel prediksi
    tesis Austen (2005) Tabel 3.13-3.15, bukan terhadap angka karangan
  - batas L/d = 2 (bukan aturan lama 6D), sesuai kesimpulan Corcoran
    (2003) dan Austen (2005)
  - geometri tube (ID = OD - 2t) terhadap nilai industri yang diketahui
  - orkestrator: satuan, pemilihan ukuran, penolakan input yang salah
"""
from __future__ import annotations

import math
import sys

from backend.core import sanitary as SA
from backend.core import sanitary_service as SAS
from backend.models.schemas import (
    DeadlegInput, FittingInput, FluidInput, FlowInput, LineInput, Quantity,
    SanitaryRequest,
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


# ------------------------------------------------------------- geometri
section("Geometri tube sanitary")
t2 = SA.tube('2"')
# 2" OD x 0,065" wall -> ID 1,870" = 47,498 mm (nilai industri diketahui)
check("2 inci: OD 50,8 mm", t2.od_mm, 50.8, 1e-9)
check("2 inci: ID 47,498 mm", t2.id_mm, 47.498, 1e-4)
check("2 inci: luas dari ID",
      t2.area_m2, math.pi * 0.047498 ** 2 / 4.0, 1e-4)
check("1 inci: ID 22,098 mm", SA.tube('1"').id_mm, 22.098, 1e-4)
check("ID selalu lebih kecil dari OD",
      all(t.id_mm < t.od_mm for t in SA.all_tubes()), True)
check("Tabel tube terurut membesar",
      all(a.od_mm < b.od_mm
          for a, b in zip(SA.all_tubes(), SA.all_tubes()[1:])), True)
check("Dinding menebal untuk ukuran besar",
      SA.tube('8"').wall_mm > SA.tube('1"').wall_mm, True)
raises("Ukuran tube tak dikenal ditolak", SA.tube, '5"')

section("Tabel tube dari file data yang bisa diedit")
check("File data ada", SA.DATA_FILE.is_file(), True)
check("Seri default terbaca", SA.default_series(), "bpe_inch")
_series = SA.series_list()
check("series_list mengembalikan minimal satu seri", len(_series) >= 1, True)
check("Seri membawa status", "status" in _series[0], True)
check("Tube membawa asal seri", SA.tube('2"').series, "bpe_inch")
check("Tube membawa status seri", SA.tube('2"').status, "indicative")
raises("Seri tak dikenal ditolak", SA.all_tubes, "seri_khayalan")

# Tube kustom untuk seri metrik yang belum dimasukkan user
_dn50 = SA.custom_tube(53.0, 1.5, "DN50 (DIN 11850 R2)")
check("Tube kustom: ID = OD - 2t", _dn50.id_mm, 50.0, 1e-9)
check("Tube kustom ditandai manual", _dn50.status, "manual")
check("Tube kustom: luas konsisten",
      _dn50.area_m2, math.pi * 0.050 ** 2 / 4.0, 1e-9)
raises("Tube kustom dinding terlalu tebal ditolak",
       SA.custom_tube, 20.0, 12.0)
raises("Tube kustom OD nol ditolak", SA.custom_tube, 0.0, 1.5)

# ------------------------------------------- korelasi penetrasi dead-leg
section("Korelasi penetrasi dead-leg (Austen 2005)")
# Tabel 3.12: Re = 2,47e4 pada Um = 0,19 m/s, linear terhadap Um.
K_RE = 2.47e4 / 0.19
# Tabel 3.13-3.15, kolom "predicted penetration depth" lp/d.
THESIS = [
    (6, 1.50, 5.67), (6, 1.22, 5.34), (6, 1.03, 5.09), (6, 0.85, 4.80),
    (6, 0.56, 4.28), (6, 0.28, 3.51), (6, 0.19, 3.12),
    (4, 1.50, 4.23), (4, 1.22, 3.98), (4, 1.03, 3.80), (4, 0.85, 3.58),
    (4, 0.56, 3.19), (4, 0.28, 2.61), (4, 0.19, 2.33),
    (2, 1.50, 2.56), (2, 1.03, 2.30), (2, 0.56, 1.93), (2, 0.28, 1.58),
    (2, 0.19, 1.41),
]
worst = max(abs(SA.deadleg_penetration(ld, K_RE * um) - ref) / ref * 100.0
            for ld, um, ref in THESIS)
check("Reproduksi ke-19 titik tabel tesis dalam 1%", worst < 1.0, True)

# Koefisien yang TERCETAK di tesis (0,05) tidak mereproduksi tabelnya
# sendiri; inilah alasan modul memakai 0,0456 hasil regresi ulang.
naive = 0.05 * (6 ** 0.72) * ((K_RE * 0.19) ** 0.29)
check("Koefisien cetak 0,05 memang meleset >5% (alasan re-derive)",
      abs(naive - 3.12) / 3.12 * 100.0 > 5.0, True)

check("Penetrasi naik dengan kecepatan loop",
      SA.deadleg_penetration(4, 2e5) > SA.deadleg_penetration(4, 3e4), True)
check("Dead-leg pendek lebih tuntas ditembus (relatif terhadap panjangnya)",
      SA.deadleg_penetration(2, 1e5) / 2.0
      > SA.deadleg_penetration(6, 1e5) / 6.0, True)
raises("L/d nol ditolak", SA.deadleg_penetration, 0, 1e5)
raises("Re negatif ditolak", SA.deadleg_penetration, 2, -1.0)

# --------------------------------------------------- kriteria dead-leg
section("Kriteria dead-leg: batas 2D, bukan 6D")
D_ID = 0.0348           # ID tube 1-1/2 inci, meter
short = SA.evaluate_deadleg(D_ID, 1.5 * D_ID, 1.5e5)
mid = SA.evaluate_deadleg(D_ID, 4.0 * D_ID, 1.5e5)
long = SA.evaluate_deadleg(D_ID, 9.0 * D_ID, 1.5e5)
check("L/d = 1,5 PASS", short.status, "PASS")
check("L/d = 4 FAIL walau memenuhi aturan lama 6D", mid.status, "FAIL")
check("Pesan L/d=4 menyebut 6D tidak memadai", "6D" in mid.message, True)
check("L/d = 9 FAIL", long.status, "FAIL")
check("Panjang diam = panjang - penetrasi",
      mid.stagnant_mm, mid.branch_length_mm - mid.penetration_mm, 1e-9)
check("Penetrasi tidak pernah melebihi panjang branch",
      all(r.penetration_mm <= r.branch_length_mm + 1e-9
          for r in (short, mid, long)), True)
check("Dead-leg panjang menyisakan zona diam", long.stagnant_mm > 0, True)
check("Selalu memperingatkan shear rendah di dalam branch",
      any("shear" in w for w in mid.warnings), True)

reduced = SA.evaluate_deadleg(D_ID * 0.5, 2.0 * (D_ID * 0.5), 1.5e5,
                              branch_is_reduced=True)
check("Branch mengecil diperingatkan MENAMBAH stagnasi",
      any("menambah stagnasi" in w for w in reduced.warnings), True)
check("Re di luar rentang korelasi ditandai ekstrapolasi",
      SA.evaluate_deadleg(D_ID, 2.0 * D_ID, 5e3).extrapolated, True)
check("L/d di atas 6 ditandai ekstrapolasi", long.extrapolated, True)
raises("Panjang dead-leg negatif ditolak",
       SA.evaluate_deadleg, D_ID, -0.01, 1e5)

# -------------------------------------------------- kekasaran Ra vs ks
section("Konversi Ra -> ks dan rezim kekasaran")
check("ks = 5,683 x Ra", SA.ks_from_ra(1e-6), 5.683e-6, 1e-9)
check("ks selalu lebih besar dari Ra (arah konservatif)",
      SA.ks_from_ra(0.51e-6) > 0.51e-6, True)
check("Ra nol -> ks nol", SA.ks_from_ra(0.0), 0.0, 1e-12)
raises("Ra negatif ditolak", SA.ks_from_ra, -1e-6)

# Tube dipoles harus hydraulically smooth di seluruh rentang finish BPE.
# Inilah alasan ketidakpastian konstanta 5,683 tidak kritis.
for _fin, _spec in SA.SURFACE_FINISHES.items():
    _ks = SA.ks_from_ra(_spec["ra_um"] * 1e-6)
    _kp, _reg, _ = SA.hydraulic_regime(_ks, 0.0348, 1.67e5, 0.0168)
    check("Finish {} tetap smooth (ks+={:.2f})".format(_fin.split(" ")[0], _kp),
          _reg, "smooth")

_kp_rough, _reg_rough, _ = SA.hydraulic_regime(1e-3, 0.0348, 1.67e5, 0.03)
check("Kekasaran besar terdeteksi bukan smooth", _reg_rough != "smooth", True)
raises("Re nol ditolak di rezim kekasaran",
       SA.hydraulic_regime, 1e-6, 0.0348, 0.0, 0.02)

# ------------------------------------------------------- sanitasi termal
section("Catatan sanitasi termal")
st80, msg80 = SA.thermal_note(80.0)
check("80 C memenuhi ambang self-sanitizing", st80, "PASS")
check("Tetap mengingatkan dead-leg tidak ikut panas (45 C)",
      "45 C" in msg80, True)
check("70 C diperingatkan", SA.thermal_note(70.0)[0], "WARN")
check("25 C diperingatkan (zona tumbuh bakteri)",
      SA.thermal_note(25.0)[0], "WARN")
check("Tanpa suhu -> N/A", SA.thermal_note(None)[0], "N/A")

# ---------------------------------------------------------- orkestrator
section("Orkestrator sanitary")


def build(**kw) -> SanitaryRequest:
    base = dict(
        tag="WFI-101", service="wfi_loop",
        fluid=FluidInput(source="coolprop", name="Water / Steam",
                         pressure=Quantity(value=2, unit="barg"),
                         temperature=Quantity(value=80, unit="C")),
        flow=FlowInput(basis="volumetric", value=6.0, unit="m3/h"),
    )
    base.update(kw)
    return SanitaryRequest(**base)


out = SAS.run(build())
sel = out["selected"]
v_sel = sel["velocity"]
check("Ukuran terpilih ada di tabel",
      sel["tube"]["label"] in [t.label for t in SA.all_tubes()], True)
check("Kecepatan dalam batas service 1,0-3,0 m/s",
      1.0 <= v_sel <= 3.0, True)
check("Aliran turbulen", sel["reynolds"] > 1e4, True)

# Kekekalan massa: v = Q/A pada ID tube terpilih
Q = 6.0 / 3600.0
AREA = math.pi * (sel["tube"]["id_mm"] / 1000.0) ** 2 / 4.0
check("Kecepatan konsisten dengan Q/A", v_sel, Q / AREA, 0.02)
check("Perbandingan mencakup semua ukuran",
      len(out["comparison"]), len(SA.all_tubes()))
check("Status tabel dimensi diteruskan sebagai indicative",
      out["tube_table_status"], "indicative")
check("Peringatan 'kecepatan bukan pengendali biofilm' selalu ada",
      any("biofilm" in w for w in out["warnings"]), True)
check("Peringatan dimensi belum terverifikasi ada",
      any("indicative" in w for w in out["warnings"]), True)
check("Peringatan seri metrik (DIN/ISO) berbeda ada",
      any("DIN 11850" in w for w in out["warnings"]), True)
check("Hidraulik memakai ks, bukan Ra mentah",
      out["roughness_ks_m"], SA.KS_OVER_RA * out["roughness_ra_m"], 1e-9)
check("Rezim kekasaran dilaporkan smooth untuk tube dipoles",
      sel["roughness_regime"], "smooth")
check("ks+ dilaporkan dan masuk akal", 0 < sel["ks_plus"] < 5.0, True)

big = SAS.run(build(mode="check", tube='2"',
                    flow=FlowInput(basis="volumetric", value=12.0,
                                   unit="m3/h")))
small = SAS.run(build(mode="check", tube='2"',
                      flow=FlowInput(basis="volumetric", value=6.0,
                                     unit="m3/h")))
check("Laju dua kali lipat -> kecepatan dua kali lipat",
      big["selected"]["velocity"], 2.0 * small["selected"]["velocity"], 0.01)

section("Orkestrator: dead-leg, kemiringan, satuan")
out2 = SAS.run(build(
    deadlegs=[DeadlegInput(name="Tee sampling",
                           length=Quantity(value=40, unit="mm")),
              DeadlegInput(name="Drain",
                           length=Quantity(value=250, unit="mm"))],
    slope_mm_per_m=12.0))
dls = out2["deadlegs"]
check("Dua dead-leg dievaluasi", len(dls), 2)
check("Dead-leg pendek PASS", dls[0]["status"], "PASS")
check("Dead-leg panjang FAIL", dls[1]["status"], "FAIL")
check("Dead-leg FAIL menjatuhkan verdict keseluruhan",
      out2["overall"], "FAIL")
check("Kemiringan 12 mm/m PASS", out2["slope"]["status"], "PASS")
check("Kemiringan nol FAIL",
      SAS.run(build(slope_mm_per_m=0.0))["slope"]["status"], "FAIL")
check("Kemiringan 4 mm/m WARN",
      SAS.run(build(slope_mm_per_m=4.0))["slope"]["status"], "WARN")

dl_reduced = SAS.run(build(deadlegs=[
    DeadlegInput(name="Instrumen", length=Quantity(value=30, unit="mm"),
                 branch_tube='1/2"')]))
check("Branch tube lebih kecil terdeteksi sebagai reduced",
      any("menambah stagnasi" in w
          for w in dl_reduced["deadlegs"][0]["warnings"]), True)

section("Orkestrator: tube kustom (seri metrik belum ditabelkan)")
cust = SAS.run(build(custom_tube={"label": "DN50 DIN 11850 R2",
                                  "od": {"value": 53.0, "unit": "mm"},
                                  "wall": {"value": 1.5, "unit": "mm"}}))
ct_sel = cust["selected"]
check("Tube kustom dipakai apa adanya",
      ct_sel["tube"]["id_mm"], 50.0, 1e-6)
check("Label kustom diteruskan",
      ct_sel["tube"]["label"], "DN50 DIN 11850 R2")
check("Kecepatan kustom = Q/A",
      ct_sel["velocity"],
      (6.0 / 3600.0) / (math.pi * 0.050 ** 2 / 4.0), 0.02)
check("Perbandingan hanya berisi tube kustom", len(cust["comparison"]), 1)
check("Diperingatkan bahwa dimensi kustom tidak dicek",
      any("tidak dicek terhadap tabel" in w for w in cust["warnings"]), True)
check("Tube kustom tidak memicu peringatan 'indicative' tabel",
      any("berstatus 'indicative'" in w for w in cust["warnings"]), False)
raises("Tube kustom dinding mustahil ditolak lewat API",
       SAS.run, build(custom_tube={"od": {"value": 20, "unit": "mm"},
                                   "wall": {"value": 12, "unit": "mm"}}))

us = SAS.run(build(unit_system="US"))
check("Satuan US: kecepatan ft/s", us["units"]["velocity"], "ft/s")
check("Kecepatan US = SI x 3,28084",
      us["selected"]["display"]["velocity"],
      out["selected"]["display"]["velocity"] * 3.28084, 0.01)

section("Orkestrator: penolakan input salah")
raises("Service tak dikenal ditolak", SAS.run, build(service="tidak_ada"))
raises("Mode check tanpa tube ditolak", SAS.run, build(mode="check"))
raises("Batas kecepatan terbalik ditolak",
       SAS.run, build(v_min=5.0, v_max=1.0))
raises("Surface finish tak dikenal ditolak",
       SAS.run, build(surface_finish="SF99 (tidak ada)"))
raises("Laju di luar jangkauan tabel ditolak",
       SAS.run, build(flow=FlowInput(basis="volumetric", value=100000.0,
                                     unit="m3/h")))
raises("Gas ditolak (modul ini untuk cairan)",
       SAS.run, build(fluid=FluidInput(
           source="coolprop", name="Methane",
           pressure=Quantity(value=5, unit="barg"),
           temperature=Quantity(value=30, unit="C"))))

section("Hidraulik: line & fitting")
long_line = SAS.run(build(
    mode="check", tube='2"',
    line=LineInput(length=Quantity(value=60, unit="m"))))
short_line = SAS.run(build(
    mode="check", tube='2"',
    line=LineInput(length=Quantity(value=20, unit="m"))))
check("Line lebih panjang -> dP lebih besar",
      long_line["selected"]["dp_total_pa"]
      > short_line["selected"]["dp_total_pa"], True)
check("dP gesekan sebanding panjang",
      long_line["selected"]["dp_friction_pa"],
      3.0 * short_line["selected"]["dp_friction_pa"], 0.02)
check("Wall shear positif",
      long_line["selected"]["wall_shear_pa"] > 0, True)

section("Hold-up volume")
_hold_dl = [SA.evaluate_deadleg(0.0348, 0.040, 1.67e5),
            SA.evaluate_deadleg(0.0348, 0.250, 1.67e5)]
_A = math.pi * 0.0348 ** 2 / 4.0
_h = SA.holdup(_A, 30.0, _hold_dl, volumetric_flow_m3s=6.0 / 3600.0)
check("Isi line = A x L (liter)", _h.line_volume_l, _A * 30.0 * 1000.0, 1e-9)
check("Total = line + dead-leg",
      _h.total_volume_l, _h.line_volume_l + _h.deadleg_volume_l, 1e-9)
check("Volume dead-leg = jumlah tiap cabang",
      _h.deadleg_volume_l,
      sum(math.pi * (d.branch_id_mm / 1000.0) ** 2 / 4.0
          * (d.branch_length_mm / 1000.0) * 1000.0 for d in _hold_dl), 1e-9)
check("Volume diam = jumlah zona diam tiap cabang",
      _h.stagnant_volume_l,
      sum(math.pi * (d.branch_id_mm / 1000.0) ** 2 / 4.0
          * (d.stagnant_mm / 1000.0) * 1000.0 for d in _hold_dl), 1e-9)
check("Volume diam tidak melebihi volume dead-leg",
      _h.stagnant_volume_l <= _h.deadleg_volume_l + 1e-12, True)
check("Turnover = V / Q",
      _h.turnover_s, (_h.total_volume_l / 1000.0) / (6.0 / 3600.0), 1e-9)
check("Fraksi diam terhadap total",
      _h.stagnant_fraction, _h.stagnant_volume_l / _h.total_volume_l, 1e-9)

_h_noflow = SA.holdup(_A, 30.0, [], None)
check("Tanpa laju, turnover None", _h_noflow.turnover_s, None)
check("Tanpa dead-leg, volume dead-leg nol",
      _h_noflow.deadleg_volume_l, 0.0, 1e-12)
check("Tanpa dead-leg tetap mengingatkan Corcoran",
      "Corcoran" in _h_noflow.message, True)
check("Line dua kali panjang -> volume dua kali",
      SA.holdup(_A, 60.0, [], None).line_volume_l,
      2.0 * _h_noflow.line_volume_l, 1e-9)
raises("Luas nol ditolak", SA.holdup, 0.0, 30.0, [], None)
raises("Panjang negatif ditolak", SA.holdup, _A, -1.0, [], None)

_ho = SAS.run(build(
    mode="check", tube='1-1/2"',
    line=LineInput(length=Quantity(value=30, unit="m")),
    deadlegs=[DeadlegInput(name="Tee", length=Quantity(value=40, unit="mm")),
              DeadlegInput(name="Drain",
                           length=Quantity(value=250, unit="mm"))]))["holdup"]
check("Orkestrator melaporkan hold-up",
      _ho["line_volume_l"] > 25.0 and _ho["line_volume_l"] < 30.0, True)
check("Orkestrator: turnover konsisten dengan laju",
      _ho["turnover_s"],
      (_ho["total_volume_l"] / 1000.0) / (6.0 / 3600.0), 0.01)

section("Fitting: K-factor ikut dihitung")
_no_fit = SAS.run(build(mode="check", tube='1-1/2"',
                        line=LineInput(length=Quantity(value=30, unit="m"))))
_with_fit = SAS.run(build(
    mode="check", tube='1-1/2"',
    line=LineInput(length=Quantity(value=30, unit="m"),
                   fittings=[FittingInput(key="elbow_90_lr", quantity=8),
                             FittingInput(key="tee_run", quantity=4),
                             FittingInput(key="diaphragm_valve", quantity=2)])))
check("Tanpa fitting K total nol", _no_fit["selected"]["k_total"], 0.0, 1e-9)
check("Fitting menaikkan K total", _with_fit["selected"]["k_total"] > 5.0, True)
check("Fitting menaikkan dP total",
      _with_fit["selected"]["dp_total_pa"]
      > _no_fit["selected"]["dp_total_pa"], True)
check("Rincian fitting dilaporkan", len(_with_fit["selected"]["fittings"]), 3)
check("Ada peringatan Crane bukan untuk fitting higienis",
      any("tri-clamp" in w for w in _with_fit["warnings"]), True)

# dP fitting = K * 0.5 * rho * v^2 (velocity head), periksa silang
_sf = _with_fit["selected"]
_rho = _with_fit["fluid"]["density"]
check("dP fitting = K total x 0,5 rho v^2",
      _sf["dp_fittings_pa"],
      _sf["k_total"] * 0.5 * _rho * _sf["velocity"] ** 2, 0.01)

# k_override untuk data vendor / fitting higienis yang lebih mulus
_ovr = SAS.run(build(
    mode="check", tube='1-1/2"',
    line=LineInput(length=Quantity(value=30, unit="m"),
                   fittings=[FittingInput(key="diaphragm_valve", quantity=2,
                                          k_override=0.6)])))
check("k_override dipakai apa adanya (2 x 0,6)",
      _ovr["selected"]["k_total"], 1.2, 1e-9)
check("Override menurunkan dP dibanding nilai Crane",
      _ovr["selected"]["dp_total_pa"] < _with_fit["selected"]["dp_total_pa"],
      True)

# tau_w = (f/8) rho v^2 - periksa silang terhadap definisi
sl = long_line["selected"]
tau_manual = sl["friction_factor"] / 8.0 * 1000.0 * sl["velocity"] ** 2
check("Wall shear konsisten dengan (f/8) rho v^2",
      sl["wall_shear_pa"], tau_manual, 0.05)

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
