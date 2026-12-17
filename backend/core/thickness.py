"""
Wall thickness & pressure design - ASME B31.3 (Process Piping).

Yang diimplementasikan:

  para. 304.1.2(a)  Ketebalan desain pipa lurus akibat tekanan dalam
                        t = P*D / (2*(S*E*W + P*Y))
                    lalu tm = t + c
                    dan ketebalan nominal T = tm / (1 - mill tolerance)

  para. 304.1.2(b)  Deteksi kondisi yang menuntut pertimbangan khusus:
                    t >= D/6  atau  P/(S*E) > 0.385

  Table 304.1.1     Koefisien Y, termasuk bentuk geometrik untuk dinding
                    tebal (di modul materials.py)

  para. 304.2.1     Penipisan pada bend: ketebalan minimum setelah
                    pembentukan, dengan faktor I untuk intrados/extrados

  para. 345.4.2     Tekanan hydrostatic leak test
                        P_test = 1.5 * P_design * (S_test / S_design)

  MAWP              Kebalikan 304.1.2(a): tekanan maksimum yang diizinkan
                    untuk ketebalan nominal tertentu.

Yang TIDAK diimplementasikan (sengaja, agar tidak memberi rasa aman palsu):
  - Tekanan luar / collapse (para. 304.1.3 -> BPVC Section VIII Div 1 UG-28)
  - Reinforcement percabangan (para. 304.3)
  - Miter bend (para. 304.2.3)
  - Blank, closure, flange, dan komponen selain pipa lurus & bend
  - Beban sustained/occasional dan analisis fleksibilitas (Bab II bagian 319)

Semua perhitungan internal memakai mm dan MPa (1 MPa = 1 N/mm2).
Konversi dari satuan user terjadi di layer sizing/API.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

from . import materials as MAT
from .pipe_data import (
    OD_MM, PipeDataError, SCHEDULE_ORDER, available_schedules, get_pipe,
)

MPA_PER_PA = 1e-6


class ThicknessError(ValueError):
    pass


# ------------------------------------------------------------------ hasil
@dataclass
class ThicknessResult:
    # masukan yang dipakai
    nps: str | None
    od_mm: float
    design_pressure_mpa: float
    design_temperature_c: float
    stress_mpa: float
    quality_factor_e: float
    weld_factor_w: float
    y_coefficient: float
    y_basis: str
    corrosion_allowance_mm: float
    mechanical_allowance_mm: float
    mill_tolerance_pct: float

    # hasil
    t_pressure_mm: float           # t, ketebalan desain tekanan
    t_minimum_mm: float            # tm = t + c
    t_nominal_required_mm: float   # T = tm / (1 - mill tol)

    # pemilihan schedule
    selected_schedule: str | None
    selected_wall_mm: float | None
    selected_id_mm: float | None
    wall_after_allowances_mm: float | None   # ketebalan sisa untuk tekanan
    utilisation_pct: float | None            # t / t_tersedia
    mawp_mpa: float | None
    verdict: str                             # PASS | FAIL | N/A

    # info tambahan
    hoop_stress_mpa: float | None = None
    special_consideration: bool = False
    material_status: str = "manual"
    material_label: str = ""
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# -------------------------------------------------------- 304.1.2(a)
def pressure_design_thickness(pressure_mpa: float,
                              od_mm: float,
                              stress_mpa: float,
                              e_factor: float,
                              w_factor: float,
                              y_class: str,
                              temperature_c: float,
                              corrosion_mm: float = 0.0) -> tuple[float, float, str, bool]:
    """
    Selesaikan t = P*D / (2*(S*E*W + P*Y)).

    Y bergantung pada t bila t >= D/6, sehingga diselesaikan iteratif.

    Return (t_mm, Y, basis_Y, perlu_pertimbangan_khusus).
    """
    if pressure_mpa <= 0:
        raise ThicknessError("Tekanan desain harus > 0.")
    if od_mm <= 0:
        raise ThicknessError("Diameter luar harus > 0.")
    if stress_mpa <= 0:
        raise ThicknessError("Allowable stress harus > 0.")
    if not (0 < e_factor <= 1.0):
        raise ThicknessError("Quality factor E harus di rentang (0, 1].")
    if not (0 < w_factor <= 1.0):
        raise ThicknessError("Weld strength reduction factor W harus di (0, 1].")

    sew = stress_mpa * e_factor * w_factor

    # iterasi: mulai dari Y tabel, perbarui bila ternyata dinding tebal
    y, basis = MAT.y_coefficient(y_class, temperature_c)
    t = 0.0
    for _ in range(50):
        denom = 2.0 * (sew + pressure_mpa * y)
        if denom <= 0:
            raise ThicknessError(
                "Penyebut rumus 304.1.2(a) tidak positif - kombinasi "
                "tekanan/stress tidak fisik."
            )
        t_new = pressure_mpa * od_mm / denom
        y_new, basis_new = MAT.y_coefficient(
            y_class, temperature_c, od_mm=od_mm, t_mm=t_new,
            c_mm=corrosion_mm,
        )
        if abs(t_new - t) < 1e-9 and abs(y_new - y) < 1e-12:
            t, y, basis = t_new, y_new, basis_new
            break
        t, y, basis = t_new, y_new, basis_new

    special = (t >= od_mm / 6.0) or (pressure_mpa / (stress_mpa * e_factor) > 0.385)
    return t, y, basis, special


def mawp_from_thickness(t_available_mm: float,
                        od_mm: float,
                        stress_mpa: float,
                        e_factor: float,
                        w_factor: float,
                        y_coeff: float) -> float:
    """
    Kebalikan 304.1.2(a):
        P = 2*t*S*E*W / (D - 2*Y*t)
    t_available_mm adalah ketebalan yang benar-benar tersedia untuk
    menahan tekanan (nominal dikurangi mill tolerance dan semua allowance).
    """
    denom = od_mm - 2.0 * y_coeff * t_available_mm
    if t_available_mm <= 0 or denom <= 0:
        return 0.0
    return 2.0 * t_available_mm * stress_mpa * e_factor * w_factor / denom


def hydrotest_pressure(design_pressure_mpa: float,
                       stress_at_test_mpa: float,
                       stress_at_design_mpa: float) -> tuple[float, list[str]]:
    """
    Tekanan hydrostatic leak test, para. 345.4.2:

        P_test = 1.5 * P_design * (S_test / S_design)

    B31.3 membatasi rasio S_test/S_design tidak perlu melebihi 6.5.
    """
    notes: list[str] = []
    if stress_at_design_mpa <= 0:
        raise ThicknessError("Allowable stress pada suhu desain harus > 0.")
    ratio = stress_at_test_mpa / stress_at_design_mpa
    if ratio > 6.5:
        ratio = 6.5
        notes.append(
            "Rasio S_test/S_design dibatasi 6.5 sesuai para. 345.4.2."
        )
    if ratio < 1.0:
        notes.append(
            "S pada suhu uji lebih rendah daripada pada suhu desain - "
            "periksa kembali suhu uji yang dimasukkan."
        )
    p_test = 1.5 * design_pressure_mpa * ratio
    notes.append(
        "Tekanan uji tidak boleh membuat tegangan melebihi yield; bila "
        "melampaui, para. 345.4.2(c) mengizinkan penurunan tekanan uji. "
        "Rating flange dan komponen inline juga membatasi tekanan uji."
    )
    return p_test, notes


def bend_thinning_factor(bend_radius_mm: float, od_mm: float,
                         location: str = "intrados") -> tuple[float, str]:
    """
    Faktor I untuk bend, para. 304.2.1:

        intrados : I = (4(R1/D) - 1) / (4(R1/D) - 2)
        extrados : I = (4(R1/D) + 1) / (4(R1/D) + 2)
        sidewall : I = 1.0

    Ketebalan minimum setelah pembentukan dihitung dengan mengganti
    S*E*W menjadi S*E*W/I pada rumus 304.1.2(a).
    """
    if od_mm <= 0:
        raise ThicknessError("Diameter luar harus > 0.")
    r = bend_radius_mm / od_mm
    loc = (location or "intrados").strip().lower()
    if loc == "sidewall":
        return 1.0, "Sisi netral bend: I = 1.0"
    if loc == "extrados":
        i = (4.0 * r + 1.0) / (4.0 * r + 2.0)
        return i, "Extrados (sisi luar), R1/D = {:.3f}".format(r)
    denom = 4.0 * r - 2.0
    if denom <= 0:
        raise ThicknessError(
            "Radius bend terlalu kecil (R1/D = {:.3f}). Rumus intrados "
            "304.2.1 memerlukan R1/D > 0.5.".format(r)
        )
    i = (4.0 * r - 1.0) / denom
    return i, "Intrados (sisi dalam), R1/D = {:.3f}".format(r)


# ---------------------------------------------------------- orkestrasi
def select_schedule(nps: str,
                    t_nominal_required_mm: float,
                    allowed_schedules: list[str] | None = None,
                    min_schedule: str | None = None
                    ) -> tuple[str | None, float | None]:
    """
    Schedule paling tipis pada NPS tersebut yang memenuhi T yang dibutuhkan.

    `min_schedule` menetapkan lantai ketebalan: schedule dengan dinding
    lebih tipis daripada schedule tersebut tidak ikut dipertimbangkan.
    Ini mencerminkan piping specification proyek, yang hampir selalu
    menetapkan schedule minimum atas dasar kekuatan mekanis - bukan
    tekanan.
    """
    floor_mm = 0.0
    if min_schedule:
        try:
            floor_mm = get_pipe(nps, min_schedule).wall_mm
        except PipeDataError:
            floor_mm = 0.0

    best: tuple[str, float] | None = None
    for sch in available_schedules(nps):
        if allowed_schedules and sch not in allowed_schedules:
            continue
        try:
            p = get_pipe(nps, sch)
        except PipeDataError:
            continue
        if p.wall_mm < floor_mm - 1e-9:
            continue
        if p.wall_mm >= t_nominal_required_mm - 1e-9:
            if best is None or p.wall_mm < best[1]:
                best = (sch, p.wall_mm)
    return best if best else (None, None)


def analyse(od_mm: float,
            design_pressure_mpa: float,
            design_temperature_c: float,
            stress: MAT.MaterialStress,
            e_factor: float,
            w_factor: float,
            corrosion_mm: float = 0.0,
            mechanical_mm: float = 0.0,
            mill_tolerance_pct: float = 12.5,
            nps: str | None = None,
            schedule: str | None = None,
            allowed_schedules: list[str] | None = None,
            min_schedule: str | None = None,
            bend_radius_mm: float | None = None,
            bend_location: str = "intrados") -> ThicknessResult:
    """
    Perhitungan lengkap untuk satu ukuran pipa.

    Bila `schedule` diberikan, hasilnya adalah pemeriksaan schedule
    tersebut. Bila tidak, aplikasi memilih schedule paling tipis yang
    memenuhi syarat.
    """
    if not (0.0 <= mill_tolerance_pct < 100.0):
        raise ThicknessError("Mill tolerance harus di rentang [0, 100) persen.")
    if corrosion_mm < 0 or mechanical_mm < 0:
        raise ThicknessError("Allowance tidak boleh negatif.")

    warnings: list[str] = list(stress.warnings)
    notes: list[str] = []
    c_total = corrosion_mm + mechanical_mm

    s_eff = stress.stress_mpa
    i_factor = 1.0
    if bend_radius_mm:
        i_factor, i_basis = bend_thinning_factor(bend_radius_mm, od_mm, bend_location)
        s_eff = stress.stress_mpa / i_factor
        notes.append(
            "Bend, para. 304.2.1: {} -> I = {:.4f}. S efektif diturunkan "
            "menjadi S/I = {:.2f} MPa. Ini adalah ketebalan MINIMUM SETELAH "
            "pembentukan - pipa lurus sebelum di-bend harus lebih tebal "
            "untuk mengantisipasi penipisan proses bending.".format(
                i_basis, i_factor, s_eff)
        )

    t, y, y_basis, special = pressure_design_thickness(
        pressure_mpa=design_pressure_mpa,
        od_mm=od_mm,
        stress_mpa=s_eff,
        e_factor=e_factor,
        w_factor=w_factor,
        y_class=stress.y_class,
        temperature_c=design_temperature_c,
        corrosion_mm=c_total,
    )

    tm = t + c_total
    factor = 1.0 - mill_tolerance_pct / 100.0
    t_nom_req = tm / factor

    if special:
        warnings.append(
            "para. 304.1.2(b): t >= D/6 atau P/(S*E) > 0.385. Rumus dasar "
            "304.1.2(a) TIDAK memadai untuk kondisi ini - B31.3 menuntut "
            "pertimbangan khusus (teori, eksperimen, atau analisis) sesuai "
            "para. 304.7.2, termasuk efek fatik, gradien suhu, dan tegangan "
            "termal. Hasil di bawah hanya indikasi."
        )

    # --- pemilihan / pemeriksaan schedule
    sel_sch: str | None = None
    sel_wall: float | None = None
    sel_id: float | None = None
    wall_avail: float | None = None
    util: float | None = None
    mawp: float | None = None
    hoop: float | None = None
    verdict = "N/A"

    if nps:
        if schedule:
            try:
                p = get_pipe(nps, schedule)
            except PipeDataError as exc:
                raise ThicknessError(str(exc)) from exc
            sel_sch, sel_wall, sel_id = p.schedule, p.wall_mm, p.id_mm
        else:
            sel_sch, sel_wall = select_schedule(nps, t_nom_req,
                                                allowed_schedules, min_schedule)
            if sel_sch:
                sel_id = get_pipe(nps, sel_sch).id_mm
            else:
                warnings.append(
                    'Tidak ada schedule pada NPS {}" (di ASME B36.10M/B36.19M) '
                    "yang memenuhi ketebalan nominal {:.3f} mm. Butuh pipa "
                    "tebal khusus, material dengan allowable stress lebih "
                    "tinggi, atau tekanan desain yang lebih rendah.".format(
                        nps, t_nom_req)
                )

        if sel_wall is not None:
            wall_avail = sel_wall * factor - c_total
            verdict = "PASS" if wall_avail >= t - 1e-9 else "FAIL"
            util = (t / wall_avail * 100.0) if wall_avail > 0 else float("inf")
            if wall_avail > 0:
                mawp = mawp_from_thickness(wall_avail, od_mm, s_eff,
                                           e_factor, w_factor, y)
                # tegangan hoop aktual pada dinding sisa (Lame tipis, Barlow)
                hoop = design_pressure_mpa * (od_mm - 2.0 * y * wall_avail) / \
                    (2.0 * wall_avail * e_factor * w_factor)
            else:
                verdict = "FAIL"
                warnings.append(
                    "Setelah mill tolerance dan allowance, tidak ada dinding "
                    "tersisa untuk menahan tekanan."
                )

            if verdict == "PASS" and util is not None and util > 95.0:
                warnings.append(
                    "Utilisasi dinding {:.1f}% - margin sangat tipis. "
                    "Pertimbangkan schedule berikutnya bila ada kemungkinan "
                    "penambahan corrosion allowance atau kenaikan tekanan "
                    "desain di kemudian hari.".format(util)
                )

    notes.append(
        "T yang dibutuhkan sudah memperhitungkan mill tolerance {:.1f}% "
        "(T = tm / {:.4f}).".format(mill_tolerance_pct, factor)
    )

    if nps and sel_wall is not None:
        try:
            std_wall = get_pipe(nps, "STD").wall_mm
        except PipeDataError:
            std_wall = None
        if std_wall and sel_wall < std_wall - 1e-9 and not min_schedule:
            warnings.append(
                'Schedule terpilih lebih tipis daripada STD untuk NPS {}". '
                "Tekanan dalam BUKAN faktor penentu di sini - yang menentukan "
                "biasanya kekuatan mekanis, ketahanan handling & support, dan "
                "schedule minimum pada piping specification proyek. Praktik "
                "umum: minimum Sch 40/STD untuk carbon steel dan Sch 10S untuk "
                "stainless. Isi 'schedule minimum' sesuai spec proyek "
                "Anda.".format(nps)
            )
    notes.append(
        "Modul ini hanya mencakup tekanan DALAM pada pipa lurus dan bend. "
        "Tekanan luar/vakum (304.1.3), reinforcement percabangan (304.3), "
        "beban sustained & occasional, serta analisis fleksibilitas belum "
        "termasuk."
    )

    return ThicknessResult(
        nps=nps, od_mm=od_mm,
        design_pressure_mpa=design_pressure_mpa,
        design_temperature_c=design_temperature_c,
        stress_mpa=stress.stress_mpa,
        quality_factor_e=e_factor, weld_factor_w=w_factor,
        y_coefficient=y, y_basis=y_basis,
        corrosion_allowance_mm=corrosion_mm,
        mechanical_allowance_mm=mechanical_mm,
        mill_tolerance_pct=mill_tolerance_pct,
        t_pressure_mm=t, t_minimum_mm=tm, t_nominal_required_mm=t_nom_req,
        selected_schedule=sel_sch, selected_wall_mm=sel_wall,
        selected_id_mm=sel_id, wall_after_allowances_mm=wall_avail,
        utilisation_pct=util, mawp_mpa=mawp, verdict=verdict,
        hoop_stress_mpa=hoop, special_consideration=special,
        material_status=stress.status, material_label=stress.label,
        warnings=warnings, notes=notes,
    )


def schedule_ladder(nps: str,
                    design_pressure_mpa: float,
                    design_temperature_c: float,
                    stress: MAT.MaterialStress,
                    e_factor: float,
                    w_factor: float,
                    corrosion_mm: float,
                    mechanical_mm: float,
                    mill_tolerance_pct: float,
                    y_coeff: float) -> list[dict]:
    """Tabel semua schedule pada satu NPS dengan MAWP masing-masing."""
    factor = 1.0 - mill_tolerance_pct / 100.0
    c_total = corrosion_mm + mechanical_mm
    od = OD_MM[nps]
    rows = []
    for sch in available_schedules(nps):
        p = get_pipe(nps, sch)
        avail = p.wall_mm * factor - c_total
        mawp = (mawp_from_thickness(avail, od, stress.stress_mpa, e_factor,
                                    w_factor, y_coeff) if avail > 0 else 0.0)
        rows.append({
            "schedule": sch,
            "wall_mm": p.wall_mm,
            "id_mm": p.id_mm,
            "wall_after_allowances_mm": avail,
            "mawp_mpa": mawp,
            "adequate": mawp >= design_pressure_mpa and avail > 0,
        })
    rows.sort(key=lambda r: (SCHEDULE_ORDER.index(r["schedule"])
                             if r["schedule"] in SCHEDULE_ORDER else 99))
    return rows
