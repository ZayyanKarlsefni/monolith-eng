"""
Pressure relief valve sizing - API STD 520 Part I, dengan pemeriksaan
sistem menurut API STD 520 Part II dan API STD 521.

Pendekatan perhitungan
----------------------
Luas orifice dihitung dari fisika nozzle secara langsung, bukan dari
konstanta bersatuan yang ada di teks kode:

  Gas/uap, aliran tercekik (critical):
      G = Kd*P1 * sqrt( M*k/(Z*R*T) * (2/(k+1))^((k+1)/(k-1)) )
      A = W / (G * Kb * Kc)

  Gas/uap, aliran tidak tercekik (subcritical, r = P2/P1 > r_crit):
      G = Kd*P1 * sqrt( 2*M/(Z*R*T) * k/(k-1) * (r^(2/k) - r^((k+1)/k)) )

  Cairan:
      A = Q / (Kd*Kw*Kc*Kv * sqrt(2*dP/rho))

Bentuk ini identik secara aljabar dengan persamaan API 520 - modul ini
juga menghitung kembali koefisien C milik API sebagai pemeriksaan silang:
      C = 520 * sqrt( k * (2/(k+1))^((k+1)/(k-1)) )

Keuntungannya: tidak ada konstanta bersatuan yang bisa salah dipakai, dan
Z serta k diambil dari properti fluida sebenarnya (CoolProp), bukan dari
asumsi gas ideal.

PENTING
-------
Hasil modul ini adalah luas orifice YANG DIBUTUHKAN dan pemilihan awal
orifice API 526. Kapasitas sebenarnya yang mengikat adalah kapasitas
bersertifikat (National Board) dari valve yang dibeli - selalu verifikasi
ke datasheet vendor. Kd = 0.975 (uap) dan 0.65 (cairan) adalah nilai
praperkiraan yang diizinkan API 520 ketika Kd bersertifikat belum
diketahui.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

R_UNIVERSAL = 8.314462618      # J/(mol.K)
P_ATM = 101325.0               # Pa


class ReliefError(ValueError):
    pass


# ------------------------------------------------- orifice standar API 526
# Huruf -> luas efektif (mm2). Nilai ini adalah luas efektif standar yang
# dipakai untuk pemilihan; kapasitas bersertifikat vendor yang mengikat.
API526_ORIFICES: list[tuple[str, float]] = [
    ("D", 71.0), ("E", 126.5), ("F", 198.1), ("G", 324.5), ("H", 506.5),
    ("J", 830.3), ("K", 1185.8), ("L", 1840.6), ("M", 2322.6), ("N", 2800.0),
    ("P", 4116.1), ("Q", 7129.0), ("R", 10322.6), ("T", 16774.2),
]

# Ukuran flange inlet x outlet yang lazim per API 526 (kelas rendah).
# Indikatif - kombinasi sebenarnya bergantung kelas tekanan.
API526_TYPICAL_SIZES: dict[str, str] = {
    "D": '1" x 2"', "E": '1" x 2"', "F": '1.5" x 2"', "G": '1.5" x 3"',
    "H": '1.5" x 3"', "J": '2" x 3"', "K": '3" x 4"', "L": '3" x 4"',
    "M": '4" x 6"', "N": '4" x 6"', "P": '4" x 6"', "Q": '6" x 8"',
    "R": '6" x 10"', "T": '8" x 10"',
}


# ------------------------------------------------------- faktor koreksi
KD_DEFAULTS = {
    "vapour": 0.975,
    "steam": 0.975,
    "liquid": 0.65,
}

VALVE_TYPES = {
    "conventional": "Conventional spring-loaded",
    "balanced": "Balanced bellows",
    "pilot": "Pilot operated",
}

# Digitasi kasar API 520 Fig. 30 (Kb, balanced bellows, uap) dan
# Fig. 31 (Kw, balanced bellows, cairan). Sumbu x = backpressure total
# sebagai persen dari set pressure gauge.
_KB_BELLOWS = [(0, 1.00), (10, 1.00), (20, 0.98), (25, 0.96), (30, 0.94),
               (35, 0.90), (40, 0.86), (45, 0.81), (50, 0.75)]
_KW_BELLOWS = [(0, 1.00), (10, 1.00), (15, 0.97), (20, 0.94), (25, 0.90),
               (30, 0.86), (35, 0.82), (40, 0.78), (45, 0.74), (50, 0.70)]


def _interp(x: float, table: list[tuple[float, float]]) -> float:
    if x <= table[0][0]:
        return table[0][1]
    if x >= table[-1][0]:
        return table[-1][1]
    for i in range(1, len(table)):
        if x <= table[i][0]:
            x0, y0 = table[i - 1]
            x1, y1 = table[i]
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


def backpressure_factor_vapour(valve_type: str,
                               backpressure_pct: float) -> tuple[float, str, list[str]]:
    """Kb untuk gas/uap."""
    warns: list[str] = []
    vt = (valve_type or "conventional").strip().lower()
    if vt == "pilot":
        return 1.0, ("Kb = 1.0 (pilot operated - tidak terpengaruh "
                     "backpressure selama aliran tetap tercekik)"), warns
    if vt == "balanced":
        kb = _interp(backpressure_pct, _KB_BELLOWS)
        if backpressure_pct > 50.0:
            warns.append(
                "Backpressure {:.0f}% dari set pressure melampaui rentang "
                "kurva API 520 Fig. 30 (maks 50%). Kb diambil dari nilai "
                "ujung kurva - WAJIB memakai data vendor.".format(backpressure_pct))
        return kb, ("Kb = {:.3f} (balanced bellows, perkiraan dari API 520 "
                    "Fig. 30 pada backpressure {:.1f}% - konfirmasi ke kurva "
                    "vendor)".format(kb, backpressure_pct)), warns
    # conventional
    if backpressure_pct > 10.0:
        warns.append(
            "Backpressure total {:.1f}% dari set pressure. Valve "
            "CONVENTIONAL tidak cocok di atas ~10% - lifting menjadi tidak "
            "menentu. API 520 mengarahkan ke balanced bellows atau pilot "
            "operated.".format(backpressure_pct))
    return 1.0, ("Kb = 1.0 (conventional; berlaku selama backpressure "
                 "total <= 10% set pressure)"), warns


def backpressure_factor_liquid(valve_type: str,
                               backpressure_pct: float) -> tuple[float, str, list[str]]:
    """Kw untuk cairan."""
    warns: list[str] = []
    vt = (valve_type or "conventional").strip().lower()
    if vt == "balanced":
        kw = _interp(backpressure_pct, _KW_BELLOWS)
        if backpressure_pct > 50.0:
            warns.append(
                "Backpressure {:.0f}% melampaui rentang kurva API 520 "
                "Fig. 31.".format(backpressure_pct))
        return kw, ("Kw = {:.3f} (balanced bellows, perkiraan dari API 520 "
                    "Fig. 31 pada backpressure {:.1f}%)".format(
                        kw, backpressure_pct)), warns
    if vt == "conventional" and backpressure_pct > 10.0:
        warns.append(
            "Backpressure {:.1f}% dari set pressure pada valve conventional "
            "untuk service cairan - pertimbangkan balanced bellows.".format(
                backpressure_pct))
    return 1.0, "Kw = 1.0 (conventional / pilot operated)", warns


def viscosity_factor(reynolds: float) -> float:
    """
    Kv, koreksi viskositas untuk cairan (API 520):
        Kv = (0.9935 + 2.878/Re^0.5 + 342.75/Re^1.5)^-1
    Re di sini adalah Reynolds pada nozzle: Re = 2*rho*Q / (mu*sqrt(pi*A)).
    """
    if reynolds <= 0:
        return 1.0
    kv = 1.0 / (0.9935 + 2.878 / math.sqrt(reynolds)
                + 342.75 / reynolds ** 1.5)
    return min(kv, 1.0)


def api_c_coefficient(k: float) -> float:
    """C = 520*sqrt(k*(2/(k+1))^((k+1)/(k-1))), untuk pemeriksaan silang."""
    if k <= 1.0:
        return 520.0 * math.sqrt(2.0 / math.e)
    return 520.0 * math.sqrt(k * (2.0 / (k + 1.0)) ** ((k + 1.0) / (k - 1.0)))


def critical_pressure_ratio(k: float) -> float:
    if k <= 1.0:
        return 0.6065
    return (2.0 / (k + 1.0)) ** (k / (k - 1.0))


# ------------------------------------------------------------- hasil
@dataclass
class ReliefResult:
    phase: str
    scenario: str
    required_flow_kg_s: float
    relieving_pressure_pa: float          # P1, absolut
    relieving_temperature_k: float
    backpressure_pa: float                # P2, absolut
    backpressure_pct: float               # terhadap set pressure gauge

    area_required_mm2: float
    mass_flux_kg_s_m2: float | None
    flow_regime: str                      # "critical" | "subcritical" | "liquid"
    critical_pressure_ratio: float | None
    pressure_ratio: float | None

    kd: float
    kb: float
    kw: float
    kc: float
    kv: float
    api_c: float | None

    orifice: str | None
    orifice_area_mm2: float | None
    orifice_typical_size: str | None
    rated_flow_kg_s: float | None
    utilisation_pct: float | None

    method: str
    factor_notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------- gas / uap
def area_vapour(mass_flow_kg_s: float,
                p1_pa: float,
                p2_pa: float,
                temperature_k: float,
                molar_mass_kg_mol: float,
                k: float,
                z: float,
                kd: float,
                kb: float,
                kc: float) -> tuple[float, float, str, float, float]:
    """
    Return (area_m2, mass_flux, regime, r_crit, r).

    mass_flux adalah fluks massa efektif termasuk Kd, Kb, Kc.
    """
    if p1_pa <= 0:
        raise ReliefError("Tekanan relieving harus > 0 (absolut).")
    if molar_mass_kg_mol <= 0:
        raise ReliefError("Massa molar harus > 0.")
    if temperature_k <= 0:
        raise ReliefError("Suhu relieving harus > 0 K.")
    if z <= 0:
        raise ReliefError("Faktor kompresibilitas harus > 0.")
    if k <= 1.0:
        raise ReliefError(
            "Rasio panas jenis k harus > 1. Untuk fluida dengan k mendekati 1, "
            "gunakan properti pada kondisi relieving yang sebenarnya.")

    r_crit = critical_pressure_ratio(k)
    r = p2_pa / p1_pa
    rt = z * R_UNIVERSAL * temperature_k / molar_mass_kg_mol      # = P/rho

    if r <= r_crit:
        regime = "critical"
        flux = p1_pa * math.sqrt(
            k / rt * (2.0 / (k + 1.0)) ** ((k + 1.0) / (k - 1.0)))
    else:
        regime = "subcritical"
        term = r ** (2.0 / k) - r ** ((k + 1.0) / k)
        if term <= 0:
            raise ReliefError(
                "Backpressure terlalu tinggi ({:.1f}% dari tekanan relieving) - "
                "tidak ada aliran melalui valve.".format(r * 100))
        flux = p1_pa * math.sqrt(2.0 / rt * k / (k - 1.0) * term)

    eff = flux * kd * kb * kc
    if eff <= 0:
        raise ReliefError("Fluks massa efektif nol - periksa faktor koreksi.")
    return mass_flow_kg_s / eff, eff, regime, r_crit, r


def vapour_capacity(area_m2: float, p1_pa: float, p2_pa: float,
                    temperature_k: float, molar_mass_kg_mol: float,
                    k: float, z: float, kd: float, kb: float,
                    kc: float) -> float:
    """Kapasitas (kg/s) sebuah orifice pada kondisi relieving tertentu."""
    _, flux, _, _, _ = area_vapour(
        1.0, p1_pa, p2_pa, temperature_k, molar_mass_kg_mol, k, z,
        kd, kb, kc)
    return flux * area_m2


# --------------------------------------------------------------- cairan
def area_liquid(volumetric_flow_m3_s: float,
                p1_pa: float,
                p2_pa: float,
                density: float,
                viscosity: float,
                kd: float,
                kw: float,
                kc: float) -> tuple[float, float, float]:
    """
    Return (area_m2, kv, reynolds).

    Kv bergantung pada luas, sehingga diselesaikan iteratif.
    """
    dp = p1_pa - p2_pa
    if dp <= 0:
        raise ReliefError(
            "Tekanan relieving harus lebih besar daripada backpressure "
            "(dP = {:.4g} Pa).".format(dp))
    if density <= 0:
        raise ReliefError("Densitas harus > 0.")

    v_ideal = math.sqrt(2.0 * dp / density)
    kv = 1.0
    area = volumetric_flow_m3_s / (kd * kw * kc * kv * v_ideal)
    re = 0.0
    for _ in range(60):
        if viscosity <= 0 or area <= 0:
            break
        re = 2.0 * density * volumetric_flow_m3_s / (
            viscosity * math.sqrt(math.pi * area))
        kv_new = viscosity_factor(re)
        area_new = volumetric_flow_m3_s / (kd * kw * kc * kv_new * v_ideal)
        if abs(area_new - area) < 1e-14:
            area, kv = area_new, kv_new
            break
        area, kv = area_new, kv_new
    return area, kv, re


def liquid_capacity(area_m2: float, p1_pa: float, p2_pa: float,
                    density: float, kd: float, kw: float, kc: float,
                    kv: float = 1.0) -> float:
    """Kapasitas volumetrik (m3/s) sebuah orifice."""
    dp = p1_pa - p2_pa
    if dp <= 0:
        return 0.0
    return kd * kw * kc * kv * area_m2 * math.sqrt(2.0 * dp / density)


# ------------------------------------------------------- API 521 fire
FIRE_ENV_FACTORS: dict[str, float] = {
    "bare_vessel": 1.0,
    "insulated_22": 0.30,
    "insulated_11": 0.15,
    "insulated_5_7": 0.075,
    "insulated_2_8": 0.0375,
    "water_application": 1.0,
    "earth_covered": 0.03,
    "underground": 0.0,
}
FIRE_ENV_LABELS: dict[str, str] = {
    "bare_vessel": "Vessel telanjang (tanpa insulasi) - F = 1.0",
    "insulated_22": "Insulasi, konduktans 22.7 W/m2.K - F = 0.30",
    "insulated_11": "Insulasi, konduktans 11.4 W/m2.K - F = 0.15",
    "insulated_5_7": "Insulasi, konduktans 5.7 W/m2.K - F = 0.075",
    "insulated_2_8": "Insulasi, konduktans 2.8 W/m2.K - F = 0.0375",
    "water_application": "Water spray saja (tanpa insulasi) - F = 1.0",
    "earth_covered": "Tertimbun tanah di atas permukaan - F = 0.03",
    "underground": "Bawah tanah - F = 0.0",
}


def fire_heat_input(wetted_area_m2: float,
                    environment_factor: float = 1.0,
                    adequate_drainage: bool = True) -> tuple[float, str]:
    """
    Masukan panas kebakaran, API STD 521:

        Q = 43200 * F * A^0.82   (drainase & pemadam memadai)
        Q = 70900 * F * A^0.82   (tidak memadai)

    Q dalam W, A dalam m2.
    """
    if wetted_area_m2 <= 0:
        raise ReliefError("Luas basah (wetted area) harus > 0.")
    c = 43200.0 if adequate_drainage else 70900.0
    q = c * environment_factor * wetted_area_m2 ** 0.82
    return q, ("Q = {:.0f} x F({:.4g}) x A^0.82, API STD 521 - "
               "drainase & pemadam {}".format(
                   c, environment_factor,
                   "memadai" if adequate_drainage else "TIDAK memadai"))


def fire_vapour_rate(heat_input_w: float,
                     latent_heat_j_kg: float) -> float:
    """Laju penguapan akibat kebakaran, kg/s."""
    if latent_heat_j_kg <= 0:
        raise ReliefError(
            "Panas laten harus > 0. Di dekat titik kritis panas laten "
            "mendekati nol dan metode API 521 tidak berlaku - gunakan "
            "pendekatan yang sesuai untuk fluida superkritis.")
    return heat_input_w / latent_heat_j_kg


# ----------------------------------------------------- pemilihan orifice
def select_orifice(area_required_mm2: float,
                   allowed: list[str] | None = None
                   ) -> tuple[str | None, float | None]:
    """Orifice API 526 terkecil yang luasnya >= luas yang dibutuhkan."""
    for letter, area in API526_ORIFICES:
        if allowed and letter not in allowed:
            continue
        if area >= area_required_mm2 - 1e-9:
            return letter, area
    return None, None


def orifice_ladder(area_required_mm2: float) -> list[dict]:
    return [{
        "letter": letter,
        "area_mm2": area,
        "typical_size": API526_TYPICAL_SIZES.get(letter, ""),
        "adequate": area >= area_required_mm2 - 1e-9,
        "utilisation_pct": (area_required_mm2 / area * 100.0) if area > 0 else None,
    } for letter, area in API526_ORIFICES]


# ------------------------------------------------- pemeriksaan sistem
def inlet_loss_check(inlet_dp_pa: float,
                     set_pressure_gauge_pa: float,
                     valve_type: str = "conventional",
                     limit_pct: float = 3.0) -> dict:
    """
    API STD 520 Part II: rugi tekanan non-recoverable pada inlet line PSV
    harus <= 3% dari set pressure (gauge), dievaluasi pada kapasitas RATED
    valve. Melebihi itu menyebabkan chatter.
    """
    if set_pressure_gauge_pa <= 0:
        raise ReliefError("Set pressure gauge harus > 0.")
    pct = inlet_dp_pa / set_pressure_gauge_pa * 100.0
    vt = (valve_type or "conventional").strip().lower()

    if pct <= limit_pct:
        status = "PASS"
        msg = ("Rugi tekanan inlet {:.2f}% dari set pressure, di bawah batas "
               "{:.0f}%.".format(pct, limit_pct))
    elif pct <= limit_pct * 1.15:
        status = "WARN"
        msg = ("Rugi tekanan inlet {:.2f}% - hanya sedikit di bawah/di atas "
               "batas {:.0f}%. Margin terlalu tipis untuk ketidakpastian "
               "fitting dan laju.".format(pct, limit_pct))
    else:
        status = "FAIL"
        msg = ("Rugi tekanan inlet {:.2f}% MELEBIHI batas {:.0f}% API 520 "
               "Part II. Valve berisiko chatter, yang merusak seat dan dapat "
               "menghilangkan kapasitas relief. Perbesar inlet line, "
               "perpendek, kurangi fitting, atau naikkan set pressure."
               .format(pct, limit_pct))
    if vt == "pilot" and status != "PASS":
        msg += (" Untuk pilot operated dengan remote sensing, aturan 3% dapat "
                "dilonggarkan - konfirmasi ke vendor.")
    return {"name": "Rugi tekanan inlet (API 520 Part II)",
            "status": status, "value_pct": pct, "limit_pct": limit_pct,
            "message": msg}


def backpressure_check(built_up_pa: float,
                       superimposed_pa: float,
                       set_pressure_gauge_pa: float,
                       valve_type: str = "conventional") -> dict:
    """
    Batas backpressure menurut jenis valve (API STD 520 / 521).

    Conventional  : built-up <= 10% set pressure
    Balanced      : total <= 30-50% (bergantung vendor)
    Pilot operated: total dapat lebih tinggi lagi
    """
    total = built_up_pa + superimposed_pa
    pct_built = built_up_pa / set_pressure_gauge_pa * 100.0
    pct_total = total / set_pressure_gauge_pa * 100.0
    vt = (valve_type or "conventional").strip().lower()

    if vt == "conventional":
        limit, basis = 10.0, "built-up backpressure"
        value = pct_built
    elif vt == "balanced":
        limit, basis = 30.0, "backpressure total"
        value = pct_total
    else:
        limit, basis = 50.0, "backpressure total"
        value = pct_total

    if value <= limit:
        status = "PASS"
        msg = "{} {:.1f}% dari set pressure, di bawah batas {:.0f}%.".format(
            basis.capitalize(), value, limit)
    elif value <= limit * 1.2:
        status = "WARN"
        msg = ("{} {:.1f}% mendekati/melewati sedikit batas {:.0f}% - "
               "konfirmasi ke kurva vendor.".format(basis.capitalize(), value, limit))
    else:
        status = "FAIL"
        msg = ("{} {:.1f}% MELEBIHI batas {:.0f}% untuk {}. "
               "Ganti jenis valve atau perbesar discharge line."
               .format(basis.capitalize(), value, limit,
                       VALVE_TYPES.get(vt, vt)))
    return {"name": "Backpressure ({})".format(VALVE_TYPES.get(vt, vt)),
            "status": status, "value_pct": value, "limit_pct": limit,
            "built_up_pct": pct_built, "total_pct": pct_total,
            "message": msg}
