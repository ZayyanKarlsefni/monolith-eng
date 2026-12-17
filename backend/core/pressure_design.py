"""
Orkestrator modul wall thickness ASME B31.3.

Tanggung jawab: konversi satuan di boundary, resolusi material dan faktor
E/W, pemanggilan engine di thickness.py, lalu penyusunan hasil siap-tampil.
Engine-nya sendiri tetap murni mm/MPa.
"""
from __future__ import annotations

from . import flange as FLG
from . import materials as MAT
from . import thickness as TH
from . import units as U
from ..models.schemas import ThicknessRequest
from .pipe_data import OD_MM, PipeDataError, get_pipe

PA_TO_MPA = 1e-6


class PressureDesignError(ValueError):
    pass


def _resolve_geometry(req: ThicknessRequest) -> tuple[str | None, float]:
    """Kembalikan (nps, od_mm)."""
    if req.od:
        od_m = U.to_si_length(req.od.value, req.od.unit)
        if od_m <= 0:
            raise PressureDesignError("Diameter luar harus > 0.")
        return None, od_m * 1000.0
    if not req.nps:
        raise PressureDesignError(
            "Isi NPS, atau berikan diameter luar (od) untuk pipa non-standar."
        )
    nps = str(req.nps).strip()
    if nps not in OD_MM:
        raise PressureDesignError(
            "NPS {!r} tidak ada di ASME B36.10M.".format(nps)
        )
    return nps, OD_MM[nps]


def _resolve_material(req: ThicknessRequest, temp_c: float) -> MAT.MaterialStress:
    m = req.material
    if m.source == "manual" or m.stress is not None:
        if m.stress is None:
            raise PressureDesignError(
                "Mode material manual membutuhkan nilai allowable stress S."
            )
        s_pa = U.to_si_stress(m.stress.value, m.stress.unit)
        return MAT.manual_stress(
            stress_mpa=s_pa * PA_TO_MPA,
            temperature_c=temp_c,
            y_class=m.y_class,
            label=m.label or "Custom material",
        )
    if not m.material_id:
        raise PressureDesignError("Pilih material dari database, atau isi S manual.")
    return MAT.allowable_stress(m.material_id, temp_c)


def _resolve_factors(req: ThicknessRequest,
                     stress: MAT.MaterialStress,
                     temp_c: float) -> tuple[float, str, float, str]:
    """Kembalikan (E, basis_E, W, basis_W)."""
    if req.quality_factor_e is not None:
        e, e_basis = req.quality_factor_e, "E = {:.3f} (override user)".format(
            req.quality_factor_e)
        has_long_weld = e < 1.0
    else:
        e, label = MAT.weld_quality_factor(req.weld_type)
        e_basis = "{} -> Ej = {:.2f} (Table A-1B)".format(label, e)
        has_long_weld = (req.weld_type or "seamless").strip().lower() != "seamless"
        # Bila database material punya E default yang lebih rendah, hormati
        if stress.e_default < e:
            e = stress.e_default
            e_basis = ("Ej = {:.2f} dari database material (lebih konservatif "
                       "daripada pilihan jenis las)".format(e))

    if req.weld_factor_w is not None:
        w = req.weld_factor_w
        w_basis = "W = {:.3f} (override user)".format(w)
    else:
        w, w_basis = MAT.weld_strength_reduction_factor(temp_c, has_long_weld)
    return e, e_basis, w, w_basis


def run(req: ThicknessRequest) -> dict:
    us = U.UNIT_SETS[req.unit_system]

    temp_c = U.to_si_temperature(req.design_temperature.value,
                                 req.design_temperature.unit) - 273.15
    p_gauge_pa = U.to_si_gauge_pressure(req.design_pressure.value,
                                        req.design_pressure.unit)
    if p_gauge_pa <= 0:
        raise PressureDesignError(
            "Tekanan desain gauge harus > 0. Nilai {} {} setara {:.4g} bar-g "
            "- untuk service vakum/tekanan luar, gunakan BPVC Section VIII "
            "Div 1 UG-28 (belum ada di modul ini).".format(
                req.design_pressure.value, req.design_pressure.unit,
                p_gauge_pa / 1e5)
        )
    p_mpa = p_gauge_pa * PA_TO_MPA

    nps, od_mm = _resolve_geometry(req)
    stress = _resolve_material(req, temp_c)
    e, e_basis, w, w_basis = _resolve_factors(req, stress, temp_c)

    c_corr_mm = (U.to_si_length(req.corrosion_allowance.value,
                                req.corrosion_allowance.unit) * 1000.0
                 if req.corrosion_allowance else 0.0)
    c_mech_mm = (U.to_si_length(req.mechanical_allowance.value,
                                req.mechanical_allowance.unit) * 1000.0
                 if req.mechanical_allowance else 0.0)
    bend_r_mm = (U.to_si_length(req.bend_radius.value, req.bend_radius.unit) * 1000.0
                 if req.bend_radius else None)

    result = TH.analyse(
        od_mm=od_mm,
        design_pressure_mpa=p_mpa,
        design_temperature_c=temp_c,
        stress=stress,
        e_factor=e,
        w_factor=w,
        corrosion_mm=c_corr_mm,
        mechanical_mm=c_mech_mm,
        mill_tolerance_pct=req.mill_tolerance_pct,
        nps=nps,
        schedule=req.schedule,
        allowed_schedules=req.allowed_schedules,
        min_schedule=req.min_schedule,
        bend_radius_mm=bend_r_mm,
        bend_location=req.bend_location,
    )

    # --- hydrotest
    hydro = None
    if req.hydrotest:
        t_test_c = (U.to_si_temperature(req.test_temperature.value,
                                        req.test_temperature.unit) - 273.15
                    if req.test_temperature else 20.0)
        try:
            if stress.material_id == "manual":
                s_test = stress.stress_mpa
                test_note = ("S pada suhu uji dianggap sama dengan S desain "
                             "karena material dimasukkan manual. Bila suhu uji "
                             "jauh lebih rendah, S sebenarnya lebih tinggi dan "
                             "tekanan uji yang diizinkan lebih besar.")
            else:
                s_test = MAT.allowable_stress(stress.material_id, t_test_c).stress_mpa
                test_note = "S pada suhu uji diambil dari tabel material."
            p_test_mpa, notes = TH.hydrotest_pressure(p_mpa, s_test, stress.stress_mpa)
            hydro = {
                "test_temperature_c": t_test_c,
                "stress_at_test_mpa": s_test,
                "stress_at_design_mpa": stress.stress_mpa,
                "ratio": s_test / stress.stress_mpa,
                "test_pressure_mpa": p_test_mpa,
                "test_pressure_display": U.from_si_gauge_pressure(
                    p_test_mpa / PA_TO_MPA, us["pressure"]),
                "notes": [test_note] + notes,
            }
        except (MAT.MaterialError, TH.ThicknessError) as exc:
            hydro = {"error": str(exc)}

    # --- tangga schedule
    ladder = None
    if req.include_ladder and nps:
        rows = TH.schedule_ladder(
            nps=nps, design_pressure_mpa=p_mpa, design_temperature_c=temp_c,
            stress=stress, e_factor=e, w_factor=w,
            corrosion_mm=c_corr_mm, mechanical_mm=c_mech_mm,
            mill_tolerance_pct=req.mill_tolerance_pct,
            y_coeff=result.y_coefficient,
        )
        for r in rows:
            r["mawp_display"] = U.from_si_gauge_pressure(
                r["mawp_mpa"] / PA_TO_MPA, us["pressure"])
            r["wall_display"] = _len_display(r["wall_mm"], req.unit_system)
            r["id_display"] = _len_display(r["id_mm"], req.unit_system)
        ladder = rows

    payload = result.to_dict()
    payload.update({
        "tag": req.tag,
        "unit_system": req.unit_system,
        "material": {
            "label": stress.label,
            "id": stress.material_id,
            "status": stress.status,
            "edition": stress.edition,
            "y_class": stress.y_class,
            "y_class_label": MAT.Y_CLASSES.get(stress.y_class, stress.y_class),
            "source": stress.source,
            "stress_display": U.from_si_stress(stress.stress_mpa / PA_TO_MPA,
                                               us["stress"]),
        },
        "factors": {"e_basis": e_basis, "w_basis": w_basis},
        "hydrotest": hydro,
        "ladder": ladder,
        "display": _display(result, req.unit_system, p_gauge_pa),
        "flange": _flange_check(req, p_gauge_pa, temp_c),
        "basis_note": (
            "ASME B31.3 para. 304.1.2(a): t = P*D / (2*(S*E*W + P*Y)), "
            "tm = t + c, T = tm / (1 - mill tolerance). Koefisien Y dari "
            "Table 304.1.1. Dimensi pipa dari ASME B36.10M/B36.19M. "
            "Allowable stress berasal dari file data yang dapat diedit - "
            "verifikasi terhadap Table A-1 pada edisi B31.3 proyek Anda "
            "sebelum dipakai untuk desain."
        ),
    })
    return payload


def _flange_check(req: ThicknessRequest, p_gauge_pa: float,
                  temp_c: float) -> dict | None:
    """
    Rating flange B16.5 pada kondisi desain yang sama dengan pipanya.

    Dipisahkan dari perhitungan tebal dinding: pipa bisa lolos 304.1.2
    sementara flange di line yang sama tidak punya kelas yang memadai -
    dan sebaliknya. Keduanya harus dicek terpisah.
    """
    if not req.flange_check:
        return None
    try:
        sel = FLG.select_class(
            design_pressure_barg=p_gauge_pa / 1e5,
            temperature_c=temp_c,
            group=req.flange_group)
    except FLG.FlangeError as exc:
        return {"error": str(exc)}
    return sel.to_dict()


def _len_display(mm: float | None, system: str) -> float | None:
    if mm is None:
        return None
    return mm if system == "SI" else mm / 25.4


def _display(r: TH.ThicknessResult, system: str, p_gauge_pa: float) -> dict:
    us = U.UNIT_SETS[system]
    conv = (lambda x: _len_display(x, system))
    return {
        "units": {"wall": us["wall"], "pressure": us["pressure"],
                  "stress": us["stress"], "temperature": us["temperature"]},
        "od": conv(r.od_mm),
        "t_pressure": conv(r.t_pressure_mm),
        "t_minimum": conv(r.t_minimum_mm),
        "t_nominal_required": conv(r.t_nominal_required_mm),
        "selected_wall": conv(r.selected_wall_mm),
        "selected_id": conv(r.selected_id_mm),
        "wall_after_allowances": conv(r.wall_after_allowances_mm),
        "corrosion_allowance": conv(r.corrosion_allowance_mm),
        "mechanical_allowance": conv(r.mechanical_allowance_mm),
        "design_pressure": U.from_si_gauge_pressure(p_gauge_pa, us["pressure"]),
        "mawp": (U.from_si_gauge_pressure(r.mawp_mpa / PA_TO_MPA, us["pressure"])
                 if r.mawp_mpa is not None else None),
        "stress": U.from_si_stress(r.stress_mpa / PA_TO_MPA, us["stress"]),
        "hoop_stress": (U.from_si_stress(r.hoop_stress_mpa / PA_TO_MPA, us["stress"])
                        if r.hoop_stress_mpa is not None else None),
        "design_temperature": (r.design_temperature_c if system == "SI"
                               else r.design_temperature_c * 9 / 5 + 32),
    }
