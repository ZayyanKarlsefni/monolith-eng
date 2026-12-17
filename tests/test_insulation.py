"""
Uji regresi modul insulasi (rugi panas & suhu permukaan).

Jalankan:  python -m tests.test_insulation

Sikap suite ini sama dengan test_support.py: yang bisa diturunkan sendiri
DIVERIFIKASI SENDIRI, bukan dipercaya begitu saja.

  - tahanan konduksi silinder diperiksa dengan integrasi numerik hukum
    Fourier, bukan dengan mempercayai rumus ln(r2/r1)/(2 pi k)
  - koefisien radiasi diperiksa terhadap bentuk Stefan-Boltzmann penuh
  - keseimbangan energi diperiksa lapis demi lapis
  - korelasi konveksi (Churchill-Chu, berstatus 'indicative') diperiksa
    perilaku batasnya, yang wajib dipenuhi korelasi mana pun
"""
from __future__ import annotations

import math
import sys

from backend.core import insulation as INS
from backend.core.fluid import air_properties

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


# ------------------------------------- tahanan silinder, diverifikasi
section("Tahanan konduksi silinder diturunkan ulang secara numerik")
# Integrasi numerik hukum Fourier: R = integral dr / (k * 2 pi r) dari r1
# ke r2. Tidak memakai rumus tertutup yang sedang diuji.
r1, r2, k = 0.0842, 0.1342, 0.045
N = 200000
h_step = (r2 - r1) / N
r_num = sum(h_step / (k * 2.0 * math.pi * (r1 + (i + 0.5) * h_step))
            for i in range(N))
check("R silinder cocok dengan integrasi numerik Fourier",
      INS.cylindrical_resistance(r1, r2, k), r_num, 1e-6)
check("R berbanding terbalik dengan k",
      INS.cylindrical_resistance(r1, r2, 2 * k),
      INS.cylindrical_resistance(r1, r2, k) / 2.0, 1e-12)
check("Lapisan lebih tebal -> R lebih besar",
      INS.cylindrical_resistance(r1, r2 * 1.5, k)
      > INS.cylindrical_resistance(r1, r2, k), True)
raises("r_luar <= r_dalam ditolak",
       INS.cylindrical_resistance, 0.1, 0.1, k)
raises("k nol ditolak", INS.cylindrical_resistance, r1, r2, 0.0)

# ------------------------------------------------------- radiasi
section("Koefisien radiasi diperiksa terhadap Stefan-Boltzmann penuh")
ts_c, ta_c, eps = 60.0, 25.0, 0.9
ts_k, ta_k = ts_c + 273.15, ta_c + 273.15
# h_rad harus memenuhi: h_rad * (Ts - Ta) == eps sigma (Ts^4 - Ta^4)
h_r = INS.radiation_h(ts_c, ta_c, eps)
check("h_rad x dT == eps sigma (Ts^4 - Ta^4)",
      h_r * (ts_k - ta_k),
      eps * INS.SIGMA * (ts_k ** 4 - ta_k ** 4), 1e-9)
check("h_rad sebanding emisivitas",
      INS.radiation_h(ts_c, ta_c, 0.45), h_r / 2.0, 1e-12)
check("h_rad naik dengan suhu permukaan",
      INS.radiation_h(150.0, ta_c, eps) > h_r, True)
raises("emisivitas > 1 ditolak", INS.radiation_h, ts_c, ta_c, 1.5)
raises("emisivitas nol ditolak", INS.radiation_h, ts_c, ta_c, 0.0)

# ------------------------------------- perilaku batas korelasi konveksi
section("Korelasi konveksi: perilaku batas (statusnya 'indicative')")
check("Status korelasi ditandai belum terverifikasi",
      INS.NATURAL_CONVECTION_STATUS, "indicative")
check("Sumber primer dicantumkan",
      "Churchill" in INS.NATURAL_CONVECTION_SOURCE
      and "10.1016/0017-9310(75)90222-7" in INS.NATURAL_CONVECTION_SOURCE, True)

air = air_properties(40.0)


def nu_at(ra_target: float) -> float:
    """Nu dari korelasi pada Ra tertentu, dihitung langsung dari bentuknya."""
    pr = air.prandtl
    denom = (1.0 + (0.559 / pr) ** (9.0 / 16.0)) ** (8.0 / 27.0)
    return (0.60 + 0.387 * ra_target ** (1.0 / 6.0) / denom) ** 2


# Batas turbulen: Nu harus berskala Ra^(1/3), sehingga Nu/Ra^(1/3) mendatar.
# Nilai asimtotnya sendiri adalah (0.387/denom)^2, konsekuensi aljabar dari
# bentuk korelasi - bukan angka hafalan yang diverifikasi dari luar.
r_hi = [nu_at(ra) / ra ** (1.0 / 3.0) for ra in (1e9, 1e10, 1e11, 1e12)]
_pr = air.prandtl
_denom = (1.0 + (0.559 / _pr) ** (9.0 / 16.0)) ** (8.0 / 27.0)
check("Ra tinggi -> Nu ~ Ra^(1/3) (rasio mendatar)",
      abs(r_hi[-1] - r_hi[-2]) / r_hi[-2] < 0.03, True)
check("Rasio menuju asimtot aljabarnya (0.387/denom)^2",
      abs(r_hi[-1] - (0.387 / _denom) ** 2) < 0.01, True)
# Ra -> 0 memberi Nu -> 0.60^2 = 0.36, tetapi konvergensinya lambat karena
# sukunya Ra^(1/6): perlu Ra sangat kecil untuk mendekat.
check("Ra -> 0: Nu menuju batas konduksi 0.36",
      abs(nu_at(1e-30) - 0.36) < 0.01, True)
check("Konvergensi ke 0.36 memang lambat (suku Ra^(1/6))",
      abs(nu_at(1e-6) - 0.36) > abs(nu_at(1e-30) - 0.36), True)
check("Nu naik monoton terhadap Ra",
      all(nu_at(a) < nu_at(b)
          for a, b in zip([1e3, 1e5, 1e7, 1e9], [1e5, 1e7, 1e9, 1e11])), True)

h_nat, ra_nat, nu_nat = INS.natural_convection_h(60.0, 25.0, 0.27, air)
check("h konveksi alami masuk akal untuk udara diam (2-10 W/m2K)",
      2.0 < h_nat < 10.0, True)
check("Nu = h D / k", nu_nat, h_nat * 0.27 / air.conductivity, 1e-9)
check("dT nol -> h nol", INS.natural_convection_h(25.0, 25.0, 0.27, air)[0],
      0.0, 1e-12)

h_for, re_for, _ = INS.forced_convection_h(5.0, 0.27, air)
check("Angin menaikkan h jauh di atas konveksi alami", h_for > 2 * h_nat, True)
check("Re = v D / nu", re_for, 5.0 * 0.27 / air.kinematic_viscosity, 1e-9)
check("Tanpa angin, konveksi paksa nol",
      INS.forced_convection_h(0.0, 0.27, air)[0], 0.0, 1e-12)

# ---------------------------------------------- penyelesaian lengkap
section("Solver: keseimbangan energi dan konvergensi")
r = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.050,
              fluid_temp_c=200.0, ambient_temp_c=25.0, insulation_k=0.045)
check("Iterasi konvergen", r.converged, True)
check("Rugi panas positif untuk pipa panas", r.heat_loss_w_per_m > 0, True)
check("Suhu permukaan di antara ambien dan fluida",
      25.0 < r.surface_temp_c < 200.0, True)

# Keseimbangan energi: q yang sama harus lewat tiap lapisan dan permukaan
for lay in r.layers:
    check("q lewat lapisan {} sama dengan q total".format(lay["label"]),
          (lay["t_in_c"] - lay["t_out_c"]) / lay["resistance"],
          r.heat_loss_w_per_m, 1e-6)
check("q lewat permukaan sama dengan q total",
      (r.surface_temp_c - r.ambient_c) / r.surface_resistance,
      r.heat_loss_w_per_m, 1e-6)
check("q = dT total / R total",
      r.heat_loss_w_per_m,
      (r.fluid_c - r.ambient_c) / r.total_resistance, 1e-9)
check("R total = R lapisan + R permukaan",
      r.total_resistance,
      sum(l["resistance"] for l in r.layers) + r.surface_resistance, 1e-9)
check("h total = konveksi + radiasi",
      r.h_total, r.h_convection + r.h_radiation, 1e-12)

# Perilaku fisis
thick = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.100,
                  fluid_temp_c=200.0, ambient_temp_c=25.0, insulation_k=0.045)
check("Insulasi lebih tebal -> rugi panas lebih kecil",
      thick.heat_loss_w_per_m < r.heat_loss_w_per_m, True)
check("Insulasi lebih tebal -> permukaan lebih dingin",
      thick.surface_temp_c < r.surface_temp_c, True)
worse_k = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.050,
                    fluid_temp_c=200.0, ambient_temp_c=25.0, insulation_k=0.09)
check("k insulasi dua kali -> rugi panas lebih besar",
      worse_k.heat_loss_w_per_m > r.heat_loss_w_per_m, True)
windy = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.050,
                  fluid_temp_c=200.0, ambient_temp_c=25.0, insulation_k=0.045,
                  wind_m_s=5.0)
check("Angin menaikkan rugi panas",
      windy.heat_loss_w_per_m > r.heat_loss_w_per_m, True)
check("Angin menurunkan suhu permukaan",
      windy.surface_temp_c < r.surface_temp_c, True)
check("Basis h menyebut konveksi paksa", "paksa" in windy.h_basis, True)

cold = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.050,
                 fluid_temp_c=-20.0, ambient_temp_c=25.0, insulation_k=0.03)
check("Line dingin: rugi panas negatif (panas masuk)",
      cold.heat_loss_w_per_m < 0, True)
check("Line dingin: permukaan di bawah ambien",
      cold.surface_temp_c < 25.0, True)

# ------------------------------------------------- kriteria & peringatan
section("Proteksi personel, CUI, dan sensitivitas")
check("Permukaan dingin lolos batas sentuh", r.touch_status, "PASS")
hot = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.005,
                fluid_temp_c=300.0, ambient_temp_c=25.0, insulation_k=0.045)
check("Insulasi tipis pada line panas gagal batas sentuh",
      hot.touch_status, "FAIL")
check("Pesan batas sentuh menyebut angkanya",
      "60" in hot.touch_message, True)

check("Suhu logam 200 C di luar zona CUI", r.cui_risk, False)
cui = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.050,
                fluid_temp_c=120.0, ambient_temp_c=25.0, insulation_k=0.045,
                pipe_wall_m=0.00711)
check("Suhu logam 120 C masuk zona risiko CUI", cui.cui_risk, True)
check("CUI dinilai pada suhu LOGAM, bukan suhu permukaan luar",
      cui.layers[0]["t_in_c"] > cui.surface_temp_c, True)

check("Pita sensitivitas h dilaporkan", len(r.sensitivity) >= 4, True)
check("Sensitivitas: h lebih besar -> permukaan lebih dingin",
      all(a["surface_temp_c"] > b["surface_temp_c"]
          for a, b in zip(r.sensitivity, r.sensitivity[1:])), True)
check("Sensitivitas: h lebih besar -> rugi panas lebih besar",
      all(a["heat_loss_w_per_m"] < b["heat_loss_w_per_m"]
          for a, b in zip(r.sensitivity, r.sensitivity[1:])), True)
check("Peringatan status korelasi selalu ada",
      any("indicative" in w for w in r.warnings), True)

# Emisivitas rendah membuat permukaan lebih PANAS - berlawanan intuisi
shiny = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.050,
                  fluid_temp_c=200.0, ambient_temp_c=25.0, insulation_k=0.045,
                  emissivity=0.1)
check("Cladding mengilap (eps rendah) -> permukaan LEBIH PANAS",
      shiny.surface_temp_c > r.surface_temp_c, True)
check("Diperingatkan saat radiasi mendominasi konveksi",
      any("LEBIH PANAS" in w for w in r.warnings), True)

# h manual mengalahkan korelasi
manual = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.050,
                   fluid_temp_c=200.0, ambient_temp_c=25.0,
                   insulation_k=0.045, h_surface_override=10.0)
check("h manual dipakai apa adanya", manual.h_total, 10.0, 1e-12)
check("Basis h menyebut diisi user", manual.h_basis, "diisi user")
check("h manual cocok dengan baris sensitivitas h=10",
      manual.surface_temp_c,
      [s for s in r.sensitivity if s["h"] == 10.0][0]["surface_temp_c"], 1e-6)
check("Tanpa korelasi, tidak ada peringatan status",
      any("indicative" in w for w in manual.warnings), False)

section("Penolakan input salah")
raises("OD nol ditolak", INS.solve, 0.0, 0.05, 200.0, 25.0, 0.045)
raises("Tebal insulasi negatif ditolak",
       INS.solve, 0.1683, -0.01, 200.0, 25.0, 0.045)
raises("Suhu fluida sama dengan ambien ditolak",
       INS.solve, 0.1683, 0.05, 25.0, 25.0, 0.045)
raises("k insulasi nol ditolak", INS.solve, 0.1683, 0.05, 200.0, 25.0, 0.0)
raises("h override negatif ditolak",
       INS.solve, 0.1683, 0.05, 200.0, 25.0, 0.045,
       h_surface_override=-1.0)

bare = INS.solve(od_pipe_m=0.1683, insulation_thickness_m=0.0,
                 fluid_temp_c=200.0, ambient_temp_c=25.0, insulation_k=0.045)
check("Tanpa insulasi, permukaan mendekati suhu fluida",
      bare.surface_temp_c > 150.0, True)
check("Tanpa insulasi diperingatkan sebagai pipa telanjang",
      any("TELANJANG" in w for w in bare.warnings), True)

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
