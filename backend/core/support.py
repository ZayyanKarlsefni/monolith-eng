"""
Jarak antar support pipa horizontal - murni SI, tanpa schema.

Berbeda dari sebagian besar modul lain di toolkit ini, seluruh isi modul ini
DAPAT DITURUNKAN SENDIRI dari mekanika balok Euler-Bernoulli. Tidak ada
konstanta dari standar berbayar, dan koefisiennya diverifikasi numerik -
lihat tests/test_support.py yang menyelesaikan EI y'''' = w dengan beda
hingga lalu mencocokkan koefisien di bawah.

Dua kriteria, yang menentukan adalah yang menghasilkan bentang lebih pendek:

1. TEGANGAN BENDING
       M = w L^2 / Cm     ->     L = sqrt(Cm * sigma_izin * Z / w)
   dengan Z = modulus penampang pipa.

2. DEFLEKSI (sag)
       y = w L^4 / (Cd E I)   ->   L = (Cd * E * I * y_izin / w)^(1/4)

Koefisien Cm dan Cd bergantung kondisi ujung, dan semuanya hasil turunan:

    kondisi                 Cm      Cd
    sendi-sendi (1 bentang)  8.0    76.8      (= 384/5, klasik)
    jepit-jepit (1 bentang) 12.0   384.0      (klasik)
    menerus 3 bentang       10.0   145.8
    menerus banyak bentang   9.5   152.7

Baris "menerus 3 bentang" itulah yang cocok dengan angka praktik perpipaan
yang lazim beredar (wL^2/10 dan wL^4/145EI) - jadi aturan praktisnya memang
setara balok menerus tiga bentang, bukan angka yang muncul entah dari mana.

BATASAN YANG MELEKAT PADA TEORINYA
    - Beban dianggap TERBAGI RATA. Valve, flange, atau fitting berat adalah
      beban terpusat yang membuat rumus ini tidak berlaku - support harus
      ditaruh di dekat beban itu.
    - Pipa horizontal lurus. Belokan menambah fleksibilitas dan tegangan
      termal yang tidak diperhitungkan di sini.
    - Hanya beban berat (pipa + isi + insulasi). Beban angin, gempa,
      ekspansi termal, dan water hammer tidak termasuk.
    - Tidak menggantikan analisis fleksibilitas B31.3 bagian 319.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

G = 9.80665
STEEL_DENSITY = 7850.0          # kg/m3, baja karbon
STEEL_E_PA = 2.03e11            # Pa pada suhu kamar


@dataclass(frozen=True)
class BeamCase:
    key: str
    label: str
    cm: float                   # M = w L^2 / cm
    cd: float                   # y = w L^4 / (cd E I)
    note: str


BEAM_CASES: dict[str, BeamCase] = {
    "simply_supported": BeamCase(
        "simply_supported", "Satu bentang, sendi-sendi", 8.0, 76.8,
        "Paling konservatif. Untuk pipa yang benar-benar berdiri sendiri "
        "antara dua support, tanpa kelanjutan di kedua ujung."),
    "continuous_3": BeamCase(
        "continuous_3", "Menerus, 3 bentang", 10.0, 145.8,
        "Kondisi yang paling mewakili pipa lurus di atas beberapa support. "
        "Setara dengan angka praktik wL^2/10 dan wL^4/145EI."),
    "continuous_many": BeamCase(
        "continuous_many", "Menerus, banyak bentang", 9.5, 152.7,
        "Bentang dalam pada rangkaian support yang panjang."),
    "fixed_fixed": BeamCase(
        "fixed_fixed", "Satu bentang, jepit-jepit", 12.0, 384.0,
        "Paling longgar. Jarang benar untuk perpipaan karena support nyata "
        "hampir tidak pernah benar-benar menjepit."),
}
DEFAULT_BEAM_CASE = "continuous_3"

# Batas sag yang lazim dipakai agar line tetap bisa didrain. Ini nilai
# praktik, bukan turunan - karena itu bisa diubah pemakai.
DEFAULT_DEFLECTION_LIMIT_MM = 2.5


class SupportError(ValueError):
    pass


def beam_case_list() -> list[dict]:
    return [{"key": c.key, "label": c.label, "cm": c.cm, "cd": c.cd,
             "note": c.note} for c in BEAM_CASES.values()]


def section_properties(od_mm: float, wall_mm: float) -> tuple[float, float]:
    """(I, Z) dalam m^4 dan m^3 untuk penampang pipa berongga."""
    if od_mm <= 0 or wall_mm <= 0:
        raise SupportError("OD dan tebal dinding harus > 0.")
    do = od_mm / 1000.0
    di = do - 2.0 * (wall_mm / 1000.0)
    if di <= 0:
        raise SupportError(
            "Tebal dinding {:.3g} mm terlalu besar untuk OD {:.3g} mm.".format(
                wall_mm, od_mm))
    inertia = math.pi * (do ** 4 - di ** 4) / 64.0
    modulus = inertia / (do / 2.0)
    return inertia, modulus


def distributed_load(od_mm: float,
                     wall_mm: float,
                     fluid_density: float = 0.0,
                     insulation_kg_per_m: float = 0.0,
                     pipe_density: float = STEEL_DENSITY) -> dict:
    """Beban terbagi rata w (N/m) dari berat pipa + isi + insulasi."""
    if od_mm <= 0 or wall_mm <= 0:
        raise SupportError("OD dan tebal dinding harus > 0.")
    if fluid_density < 0 or insulation_kg_per_m < 0:
        raise SupportError("Densitas fluida dan berat insulasi tidak boleh negatif.")
    do = od_mm / 1000.0
    di = do - 2.0 * (wall_mm / 1000.0)
    if di <= 0:
        raise SupportError("Tebal dinding terlalu besar untuk OD ini.")

    a_metal = math.pi * (do ** 2 - di ** 2) / 4.0
    a_bore = math.pi * di ** 2 / 4.0
    m_pipe = a_metal * pipe_density
    m_fluid = a_bore * fluid_density
    m_total = m_pipe + m_fluid + insulation_kg_per_m
    return {
        "pipe_kg_per_m": m_pipe,
        "fluid_kg_per_m": m_fluid,
        "insulation_kg_per_m": insulation_kg_per_m,
        "total_kg_per_m": m_total,
        "w_n_per_m": m_total * G,
    }


def span_from_stress(w_n_per_m: float, modulus_m3: float,
                     allowable_stress_pa: float, cm: float) -> float:
    """L = sqrt(Cm * sigma * Z / w)."""
    if w_n_per_m <= 0:
        raise SupportError("Beban terbagi harus > 0.")
    if allowable_stress_pa <= 0:
        raise SupportError("Tegangan izin harus > 0.")
    return math.sqrt(cm * allowable_stress_pa * modulus_m3 / w_n_per_m)


def span_from_deflection(w_n_per_m: float, inertia_m4: float,
                         youngs_modulus_pa: float,
                         deflection_limit_m: float, cd: float) -> float:
    """L = (Cd * E * I * y / w)^(1/4)."""
    if w_n_per_m <= 0:
        raise SupportError("Beban terbagi harus > 0.")
    if deflection_limit_m <= 0:
        raise SupportError("Batas defleksi harus > 0.")
    if youngs_modulus_pa <= 0:
        raise SupportError("Modulus elastisitas harus > 0.")
    return (cd * youngs_modulus_pa * inertia_m4
            * deflection_limit_m / w_n_per_m) ** 0.25


@dataclass
class SupportResult:
    beam_case: str
    beam_case_label: str
    cm: float
    cd: float
    load: dict
    inertia_m4: float
    modulus_m3: float
    allowable_stress_pa: float
    youngs_modulus_pa: float
    deflection_limit_m: float
    span_stress_m: float
    span_deflection_m: float
    span_m: float
    governed_by: str            # "stress" | "deflection"
    deflection_at_span_m: float
    stress_at_span_pa: float
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def support_spacing(od_mm: float,
                    wall_mm: float,
                    allowable_stress_pa: float,
                    fluid_density: float = 0.0,
                    insulation_kg_per_m: float = 0.0,
                    deflection_limit_m: float = DEFAULT_DEFLECTION_LIMIT_MM / 1000.0,
                    beam_case: str = DEFAULT_BEAM_CASE,
                    youngs_modulus_pa: float = STEEL_E_PA,
                    pipe_density: float = STEEL_DENSITY) -> SupportResult:
    """Jarak support maksimum: yang lebih pendek dari kriteria tegangan dan sag."""
    case = BEAM_CASES.get(beam_case)
    if case is None:
        raise SupportError(
            "Kondisi balok {!r} tidak dikenal. Pilihan: {}.".format(
                beam_case, ", ".join(BEAM_CASES)))

    inertia, modulus = section_properties(od_mm, wall_mm)
    load = distributed_load(od_mm, wall_mm, fluid_density,
                            insulation_kg_per_m, pipe_density)
    w = load["w_n_per_m"]

    l_stress = span_from_stress(w, modulus, allowable_stress_pa, case.cm)
    l_defl = span_from_deflection(w, inertia, youngs_modulus_pa,
                                  deflection_limit_m, case.cd)
    span = min(l_stress, l_defl)
    governed = "stress" if l_stress <= l_defl else "deflection"

    # Nilai aktual pada bentang terpilih - berguna untuk memeriksa bahwa
    # kriteria yang tidak menentukan memang masih aman.
    defl_at = w * span ** 4 / (case.cd * youngs_modulus_pa * inertia)
    stress_at = (w * span ** 2 / case.cm) / modulus

    warnings = [
        "Rumus ini mengandaikan beban TERBAGI RATA pada pipa horizontal "
        "lurus. Valve, flange besar, atau fitting berat adalah beban "
        "terpusat - taruh support di dekatnya dan jangan mengandalkan "
        "angka ini.",
        "Hanya beban berat (pipa + isi + insulasi). Beban angin, gempa, "
        "ekspansi termal, dan water hammer tidak diperhitungkan, dan modul "
        "ini bukan pengganti analisis fleksibilitas B31.3 bagian 319.",
    ]
    if fluid_density <= 0:
        warnings.append(
            "Densitas isi nol: bentang dihitung untuk pipa KOSONG. Untuk uji "
            "hidrostatik, hitung ulang dengan densitas air (~1000 kg/m3) "
            "karena line yang biasanya berisi gas pun akan terisi air saat "
            "diuji.")

    return SupportResult(
        beam_case=case.key, beam_case_label=case.label, cm=case.cm, cd=case.cd,
        load=load, inertia_m4=inertia, modulus_m3=modulus,
        allowable_stress_pa=allowable_stress_pa,
        youngs_modulus_pa=youngs_modulus_pa,
        deflection_limit_m=deflection_limit_m,
        span_stress_m=l_stress, span_deflection_m=l_defl, span_m=span,
        governed_by=governed, deflection_at_span_m=defl_at,
        stress_at_span_pa=stress_at, warnings=warnings)
