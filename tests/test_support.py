"""
Uji regresi modul jarak support pipa.

Jalankan:  python -m tests.test_support

Berbeda dari modul lain di toolkit ini, seluruh isi modul support dapat
diturunkan sendiri - tidak ada konstanta dari standar berbayar. Karena itu
suite ini memverifikasi koefisiennya secara MANDIRI: menyelesaikan
persamaan balok Euler-Bernoulli EI y'''' = w dengan beda hingga, lalu
mencocokkan koefisien momen dan defleksi terhadap yang dipakai modul.
"""
from __future__ import annotations

import math
import sys

from backend.core import support as SUP
from backend.core.pipe_data import get_pipe
from backend.core.sizing import run as run_sizing
from backend.models.schemas import (
    FluidInput, FlowInput, LineInput, PipeInput, PressureDesignInput,
    Quantity, SizingRequest, SupportInput,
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


# ------------------------------------------- verifikasi koefisien balok
section("Koefisien balok diverifikasi dari persamaan Euler-Bernoulli")


def solve_beam(n_span: int, end: str, N: int = 1200):
    """
    Selesaikan EI y'''' = w dengan beda hingga, w = 1 dan EI = 1.

    Kembalikan (defleksi maksimum, momen maksimum) untuk bentang satuan.
    Tidak memakai satu pun angka dari modul yang diuji.
    """
    L = 1.0
    total = L * n_span
    h = total / N
    size = N + 1
    A = [[0.0] * size for _ in range(size)]
    b = [1.0] * size

    for i in range(2, N - 1):
        for off, coef in zip(range(-2, 3), (1.0, -4.0, 6.0, -4.0, 1.0)):
            A[i][i + off] = coef / h ** 4

    # y = 0 di setiap tumpuan
    for k in range(n_span + 1):
        i = int(round(k * L / h))
        A[i] = [0.0] * size
        A[i][i] = 1.0
        b[i] = 0.0

    def set_row(i, vals, idx):
        A[i] = [0.0] * size
        for v, j in zip(vals, idx):
            A[i][j] = v
        b[i] = 0.0

    if end == "pinned":                       # M = 0 -> y'' = 0
        set_row(1, [1.0, -2.0, 1.0], [0, 1, 2])
        set_row(N - 1, [1.0, -2.0, 1.0], [N - 2, N - 1, N])
    else:                                     # jepit -> y' = 0
        set_row(1, [-1.0, 1.0], [0, 1])
        set_row(N - 1, [-1.0, 1.0], [N - 1, N])

    # eliminasi Gauss dengan pivot parsial
    for col in range(size):
        piv = max(range(col, size), key=lambda r: abs(A[r][col]))
        if abs(A[piv][col]) < 1e-14:
            continue
        A[col], A[piv] = A[piv], A[col]
        b[col], b[piv] = b[piv], b[col]
        inv = 1.0 / A[col][col]
        for r in range(col + 1, size):
            f = A[r][col] * inv
            if f == 0.0:
                continue
            for c in range(col, size):
                A[r][c] -= f * A[col][c]
            b[r] -= f * b[col]
    y = [0.0] * size
    for r in range(size - 1, -1, -1):
        acc = b[r] - sum(A[r][c] * y[c] for c in range(r + 1, size))
        y[r] = acc / A[r][r] if abs(A[r][r]) > 1e-14 else 0.0

    moment = [-(y[i - 1] - 2 * y[i] + y[i + 1]) / h ** 2
              for i in range(1, size - 1)]
    return max(abs(v) for v in y), max(abs(m) for m in moment)


# Kasus klasik yang nilainya diketahui pasti dari teori balok - ini yang
# memvalidasi solvernya sendiri sebelum dipakai untuk kasus menerus.
d_ss, m_ss = solve_beam(1, "pinned")
check("Sendi-sendi: M = wL^2/8", 1.0 / m_ss, 8.0, 0.01)
check("Sendi-sendi: defleksi = 5wL^4/384EI", 1.0 / d_ss, 384.0 / 5.0, 0.01)

d_ff, m_ff = solve_beam(1, "fixed")
check("Jepit-jepit: M = wL^2/12", 1.0 / m_ff, 12.0, 0.02)
check("Jepit-jepit: defleksi = wL^4/384EI", 1.0 / d_ff, 384.0, 0.02)

# Solver terbukti benar di atas, jadi hasilnya untuk balok menerus dapat
# dipercaya - dan inilah yang dipakai modul sebagai default.
d_c3, m_c3 = solve_beam(3, "pinned")
check("Menerus 3 bentang: Cm modul cocok dengan solver",
      SUP.BEAM_CASES["continuous_3"].cm, 1.0 / m_c3, 0.02)
check("Menerus 3 bentang: Cd modul cocok dengan solver",
      SUP.BEAM_CASES["continuous_3"].cd, 1.0 / d_c3, 0.02)
check("Default modul adalah balok menerus 3 bentang",
      SUP.DEFAULT_BEAM_CASE, "continuous_3")
check("Semua kasus balok punya Cm dan Cd positif",
      all(c.cm > 0 and c.cd > 0 for c in SUP.BEAM_CASES.values()), True)

# ------------------------------------------------- properti penampang
section("Properti penampang pipa")
p6 = get_pipe("6", "40")
inertia, modulus = SUP.section_properties(p6.od_mm, p6.wall_mm)
do = p6.od_mm / 1000.0
di = do - 2.0 * p6.wall_mm / 1000.0
check("I = pi(D^4 - d^4)/64", inertia,
      math.pi * (do ** 4 - di ** 4) / 64.0, 1e-12)
check("Z = I / (D/2)", modulus, inertia / (do / 2.0), 1e-12)
check("Pipa lebih besar punya I lebih besar",
      SUP.section_properties(*[getattr(get_pipe("12", "40"), k)
                               for k in ("od_mm", "wall_mm")])[0] > inertia,
      True)
raises("OD nol ditolak", SUP.section_properties, 0.0, 5.0)
raises("Dinding lebih tebal dari radius ditolak",
       SUP.section_properties, 20.0, 15.0)

# ------------------------------------------------------------- beban
section("Beban terbagi")
load = SUP.distributed_load(p6.od_mm, p6.wall_mm, fluid_density=1000.0)
# Berat pipa 6" Sch 40 yang dikenal luas: ~28,26 kg/m
check("Berat pipa 6 inci Sch 40 sekitar 28,3 kg/m",
      load["pipe_kg_per_m"], 28.26, 0.01)
check("Berat isi = rho * luas dalam",
      load["fluid_kg_per_m"], math.pi * di ** 2 / 4.0 * 1000.0, 1e-9)
check("Total = pipa + isi + insulasi",
      load["total_kg_per_m"],
      load["pipe_kg_per_m"] + load["fluid_kg_per_m"]
      + load["insulation_kg_per_m"], 1e-12)
check("w = m * g", load["w_n_per_m"], load["total_kg_per_m"] * 9.80665, 1e-12)
check("Pipa kosong lebih ringan",
      SUP.distributed_load(p6.od_mm, p6.wall_mm, 0.0)["w_n_per_m"]
      < load["w_n_per_m"], True)
check("Insulasi menambah beban",
      SUP.distributed_load(p6.od_mm, p6.wall_mm, 1000.0, 20.0)["w_n_per_m"]
      > load["w_n_per_m"], True)
raises("Densitas negatif ditolak",
       SUP.distributed_load, p6.od_mm, p6.wall_mm, -1.0)

# ---------------------------------------------------- rumus bentang
section("Rumus bentang")
w = load["w_n_per_m"]
s_allow = 137.9e6
cm = SUP.BEAM_CASES["continuous_3"].cm
cd = SUP.BEAM_CASES["continuous_3"].cd
l_s = SUP.span_from_stress(w, modulus, s_allow, cm)
l_d = SUP.span_from_deflection(w, inertia, SUP.STEEL_E_PA, 0.0025, cd)
check("L tegangan = sqrt(Cm S Z / w)",
      l_s, math.sqrt(cm * s_allow * modulus / w), 1e-12)
check("L defleksi = (Cd E I y / w)^(1/4)",
      l_d, (cd * SUP.STEEL_E_PA * inertia * 0.0025 / w) ** 0.25, 1e-12)
# Bentang harus berbanding terbalik dengan akar beban (kriteria tegangan)
check("Beban 4x -> bentang tegangan setengahnya",
      SUP.span_from_stress(4 * w, modulus, s_allow, cm), l_s / 2.0, 1e-9)
# dan akar-empat beban (kriteria defleksi)
check("Beban 16x -> bentang defleksi setengahnya",
      SUP.span_from_deflection(16 * w, inertia, SUP.STEEL_E_PA, 0.0025, cd),
      l_d / 2.0, 1e-9)
raises("Beban nol ditolak", SUP.span_from_stress, 0.0, modulus, s_allow, cm)
raises("Batas defleksi nol ditolak",
       SUP.span_from_deflection, w, inertia, SUP.STEEL_E_PA, 0.0, cd)

# ------------------------------------------------------ hasil gabungan
section("Pemilihan bentang yang menentukan")
r = SUP.support_spacing(p6.od_mm, p6.wall_mm, s_allow, fluid_density=1000.0)
check("Bentang = yang lebih pendek dari dua kriteria",
      r.span_m, min(r.span_stress_m, r.span_deflection_m), 1e-12)
check("Untuk pipa baja berisi air, defleksi yang menentukan",
      r.governed_by, "deflection")
check("Sag pada bentang terpilih tepat di batasnya",
      r.deflection_at_span_m, 0.0025, 1e-6)
check("Tegangan pada bentang terpilih jauh di bawah izin",
      r.stress_at_span_pa < 0.25 * s_allow, True)
check("Bentang 6 inci berisi air masuk akal (4-9 m)",
      4.0 < r.span_m < 9.0, True)
check("Selalu memperingatkan asumsi beban terbagi rata",
      any("TERBAGI RATA" in w2 for w2 in r.warnings), True)
check("Pipa kosong diperingatkan soal uji hidrostatik",
      any("hidrostatik" in w2 for w2 in
          SUP.support_spacing(p6.od_mm, p6.wall_mm, s_allow).warnings), True)
check("Kasus jepit-jepit memberi bentang lebih panjang",
      SUP.support_spacing(p6.od_mm, p6.wall_mm, s_allow,
                          fluid_density=1000.0,
                          beam_case="fixed_fixed").span_m > r.span_m, True)
check("Kasus sendi-sendi memberi bentang lebih pendek",
      SUP.support_spacing(p6.od_mm, p6.wall_mm, s_allow,
                          fluid_density=1000.0,
                          beam_case="simply_supported").span_m < r.span_m, True)
check("Batas sag lebih ketat memperpendek bentang",
      SUP.support_spacing(p6.od_mm, p6.wall_mm, s_allow, fluid_density=1000.0,
                          deflection_limit_m=0.001).span_m < r.span_m, True)
raises("Kasus balok tak dikenal ditolak",
       SUP.support_spacing, p6.od_mm, p6.wall_mm, s_allow,
       beam_case="tidak_ada")
raises("Tegangan izin nol ditolak",
       SUP.support_spacing, p6.od_mm, p6.wall_mm, 0.0)

# --------------------------------------------- terintegrasi ke sizing
section("Terintegrasi ke modul sizing")


def sizing(**kw):
    base = dict(
        mode="check", phase="liquid", pipe=PipeInput(nps="6", schedule="40"),
        fluid=FluidInput(source="coolprop", name="Water / Steam",
                         pressure=Quantity(value=10, unit="barg"),
                         temperature=Quantity(value=40, unit="C")),
        flow=FlowInput(basis="volumetric", value=120, unit="m3/h"),
        line=LineInput(length=Quantity(value=100, unit="m")))
    base.update(kw)
    return run_sizing(SizingRequest(**base))


check("support null bila tidak diminta", sizing()["support"], None)

_no_s = sizing(support=SupportInput(enabled=True))
check("Tanpa tegangan izin, support dilewati - bukan ditebak",
      _no_s["support"], None)
check("Alasannya dijelaskan di peringatan",
      any("tegangan izin tidak diketahui" in w for w in _no_s["warnings"]),
      True)

_user_s = sizing(support=SupportInput(
    enabled=True, allowable_stress=Quantity(value=137.9, unit="MPa")))
check("Dengan S dari user, bentang dihitung",
      _user_s["support"] is not None, True)
check("Basis S dilaporkan", _user_s["support"]["stress_basis"], "diisi user")

_pd_s = sizing(
    pressure_design=PressureDesignInput(
        enabled=True, design_pressure=Quantity(value=20, unit="barg"),
        design_temperature=Quantity(value=200, unit="C")),
    support=SupportInput(enabled=True))
check("S diambil otomatis dari pressure design bila tersedia",
      "pressure design" in _pd_s["support"]["stress_basis"], True)
check("S yang dipakai sama dengan S pressure design",
      _pd_s["support"]["allowable_stress_pa"] / 1e6,
      _pd_s["pressure_design"]["stress_mpa"], 1e-9)

_hydro = sizing(support=SupportInput(
    enabled=True, allowable_stress=Quantity(value=137.9, unit="MPa"),
    use_hydrotest_fill=True))
check("Mode uji hidrostatik memakai air",
      "hidrostatik" in _hydro["support"]["fill_basis"], True)

_ins = sizing(support=SupportInput(
    enabled=True, allowable_stress=Quantity(value=137.9, unit="MPa"),
    insulation_mass_per_length=15.0))
check("Insulasi memperpendek bentang",
      _ins["support"]["span_m"] < _user_s["support"]["span_m"], True)

_us = sizing(unit_system="US", support=SupportInput(
    enabled=True, allowable_stress=Quantity(value=20, unit="ksi")))
check("Satuan US: bentang dalam ft",
      _us["support"]["display"]["units"]["length"], "ft")
check("Bentang US = SI x 3,28084",
      _us["support"]["display"]["span"],
      _us["support"]["span_m"] * 3.28084, 1e-3)

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
