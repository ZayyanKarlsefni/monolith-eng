"""
Orkestrator modul control valve (IEC 60534-2-1).

Datasheet control valve selalu memuat tiga kasus - minimum, normal, dan
maksimum - karena yang menentukan bukan hanya Kv di titik normal, tetapi
juga apakah valve masih terkendali di kedua ujungnya. Modul ini karena itu
bekerja dengan daftar kasus, bukan satu titik.
"""
from __future__ import annotations

import math

from . import control_valve as CV
from . import units as U
from ..models.schemas import ControlValveRequest, ValveCaseInput
from .fluid import FluidError, FluidProps
from .pipe_data import OD_MM, get_pipe
from .sizing import resolve_fluid

P_ATM = 101325.0


class CvServiceError(ValueError):
    pass


# ------------------------------------------------------------- bantu
def _pipe_area_m2(req: ControlValveRequest) -> tuple[float | None, float | None]:
    """Kembalikan (diameter pipa mm, luas pipa m2) untuk cek kecepatan keluar."""
    if req.pipe_nps:
        p = get_pipe(req.pipe_nps, req.pipe_schedule or "40")
        return p.id_mm, p.area_m2
    if req.pipe_diameter:
        d_mm = U.to_si_length(req.pipe_diameter.value,
                              req.pipe_diameter.unit) * 1000.0
        return d_mm, math.pi * (d_mm / 1000.0) ** 2 / 4.0
    return None, None


def _valve_diameter_mm(req: ControlValveRequest) -> float | None:
    if req.valve_nps:
        if req.valve_nps not in OD_MM:
            raise CvServiceError(
                "NPS valve {!r} tidak ada di ASME B36.10M.".format(req.valve_nps))
        # Diameter port valve didekati dengan ID pipa seukuran, schedule 40
        return get_pipe(req.valve_nps, "40").id_mm
    if req.valve_diameter:
        return U.to_si_length(req.valve_diameter.value,
                              req.valve_diameter.unit) * 1000.0
    return None


def _fluid_at(req: ControlValveRequest, p1_pa: float) -> FluidProps:
    spec = req.fluid.model_copy(deep=True)
    from ..models.schemas import Quantity
    spec.pressure = Quantity(value=p1_pa, unit="Pa")
    hint = "liquid" if req.phase == "liquid" else "gas"
    return resolve_fluid(spec, hint)


def _critical_pressure(name: str) -> float | None:
    try:
        from CoolProp.CoolProp import PropsSI
        from .fluid import FLUID_CATALOG
        return float(PropsSI("Pcrit", FLUID_CATALOG.get(name, name)))
    except Exception:
        return None


# ------------------------------------------------------------- utama
def run(req: ControlValveRequest) -> dict:
    if not req.cases:
        raise CvServiceError(
            "Minimal satu kasus aliran harus didefinisikan (biasanya "
            "minimum, normal, dan maksimum).")

    style = CV.get_style(req.valve_style)
    d_valve_mm = _valve_diameter_mm(req)
    d_pipe_mm, a_pipe = _pipe_area_m2(req)
    pc = _critical_pressure(req.fluid.name) if req.fluid.source == "coolprop" else None

    warnings: list[str] = []
    if d_valve_mm and d_pipe_mm and d_valve_mm > d_pipe_mm + 1e-9:
        raise CvServiceError(
            "Diameter valve ({:.1f} mm) lebih besar daripada pipa "
            "({:.1f} mm).".format(d_valve_mm, d_pipe_mm))

    kv_rated = req.kv_rated
    if kv_rated is None and req.cv_rated is not None:
        kv_rated = req.cv_rated / CV.CV_PER_KV

    results: list[CV.CaseResult] = []
    for case in req.cases:
        results.append(_run_case(req, case, style, d_valve_mm, d_pipe_mm,
                                 a_pipe, pc, kv_rated, warnings))

    checks = CV.assess_opening(results, kv_rated)
    checks.extend(_velocity_checks(results, req.phase))

    # rekomendasi Kv rated bila belum diisi
    suggestion = None
    if kv_rated is None and results:
        kv_max = max(r.kv for r in results)
        # praktik lazim: kasus maksimum di sekitar 80% bukaan
        target = kv_max / _fraction_at(80.0, req.characteristic, req.rangeability)
        # Kasus yang butuh FR tapi belum diisi menghasilkan Kv yang terlalu
        # kecil; saran ukuran dari angka itu akan ikut kekecilan.
        unconverted = [r.name for r in results if r.fr_needed and r.fr is None]
        suggestion = {
            "kv_rated_min": target,
            "cv_rated_min": target * CV.CV_PER_KV,
            "basis": ("Agar kasus maksimum (Kv {:.4g}) jatuh di sekitar 80% "
                      "bukaan pada karakteristik {}.".format(
                          kv_max, CV.CHARACTERISTICS.get(req.characteristic,
                                                         req.characteristic))),
            "reliable": not unconverted,
        }
        if unconverted:
            suggestion["basis"] += (
                " PERINGATAN: kasus {} belum turbulen penuh dan FR belum "
                "diisi, sehingga Kv-nya terlalu kecil. Saran ukuran ini ikut "
                "kekecilan - jangan dipakai sebelum FR diisi.".format(
                    ", ".join(unconverted)))
            warnings.append(
                "Saran Kv rated TIDAK ANDAL: kasus {} membutuhkan koreksi FR "
                "yang belum diisi.".format(", ".join(unconverted)))

    overall = "FAIL" if any(c["status"] == "FAIL" for c in checks) else (
        "WARN" if any(c["status"] == "WARN" for c in checks) else "PASS")

    if style.fl == CV.VALVE_STYLES[req.valve_style].fl and not req.fl_override:
        warnings.append(
            "FL, xT, dan Fd memakai nilai TIPIKAL untuk jenis valve ini "
            "({}), bukan data merek tertentu. Untuk desain, ambil dari "
            "datasheet vendor - selisihnya bisa besar, terutama xT pada "
            "butterfly dan ball valve.".format(style.label))

    return {
        "tag": req.tag,
        "unit_system": req.unit_system,
        "phase": req.phase,
        "style": {"key": style.key, "label": style.label, "fl": style.fl,
                  "xt": style.xt, "fd": style.fd, "note": style.note},
        "characteristic": req.characteristic,
        "rangeability": req.rangeability,
        "kv_rated": kv_rated,
        "cv_rated": kv_rated * CV.CV_PER_KV if kv_rated else None,
        "valve_diameter_mm": d_valve_mm,
        "pipe_diameter_mm": d_pipe_mm,
        "critical_pressure_pa": pc,
        "cases": [r.to_dict() for r in results],
        "checks": checks,
        "suggestion": suggestion,
        "overall": overall,
        "warnings": warnings,
        "display": _display(req, results, kv_rated, suggestion),
        "basis_note": (
            "IEC 60534-2-1. Kv dihitung dari definisinya sendiri "
            "(Q[m3/h] air pada dP 1 bar), bukan dari konstanta bersatuan "
            "N1/N2/N6, sehingga tidak ada risiko salah pakai konstanta. "
            "Cv = 1.156 x Kv. Faktor geometri Fp diturunkan dari rugi "
            "reducer/expander yang dipasang seri terhadap rugi valve. "
            "Prediksi kebisingan IEC 60534-8-3/8-4 TIDAK termasuk; modul "
            "hanya menyaring dengan kecepatan dan Mach di keluaran valve."
        ),
    }


def _fraction_at(opening_pct: float, characteristic: str,
                 rangeability: float) -> float:
    """Fraksi Kv/Kv_rated pada bukaan tertentu."""
    h = opening_pct / 100.0
    c = (characteristic or "equal_percentage").strip().lower()
    if c == "linear":
        return max(h, 1e-6)
    if c == "quick_opening":
        return max(math.sqrt(h), 1e-6)
    return max(rangeability ** (h - 1.0), 1e-6)


def _run_case(req: ControlValveRequest, case: ValveCaseInput,
              style: CV.ValveStyle, d_valve_mm: float | None,
              d_pipe_mm: float | None, a_pipe: float | None,
              pc: float | None, kv_rated: float | None,
              warnings: list[str]) -> CV.CaseResult:
    name = case.name or "kasus"
    p1 = U.to_si_pressure(case.p1.value, case.p1.unit)
    p2 = U.to_si_pressure(case.p2.value, case.p2.unit)
    if p2 >= p1:
        raise CvServiceError(
            "Kasus {!r}: tekanan hilir ({:.4g} bar-a) harus lebih kecil "
            "daripada tekanan hulu ({:.4g} bar-a).".format(
                name, p2 / 1e5, p1 / 1e5))

    fluid = _fluid_at(req, p1)
    if fluid.warnings:
        for w in fluid.warnings:
            if w not in warnings:
                warnings.append("[{}] {}".format(name, w))

    from .sizing import resolve_mass_flow
    w_kg_s = resolve_mass_flow(case.flow, fluid.density, fluid.molar_mass)
    q_m3s = w_kg_s / fluid.density

    pv = (U.to_si_pressure(req.vapour_pressure.value, req.vapour_pressure.unit)
          if req.vapour_pressure else fluid.vapor_pressure_pa)

    if req.phase == "liquid":
        out = CV.size_liquid(
            q_m3s=q_m3s, density=fluid.density, p1_pa=p1, p2_pa=p2,
            pv_pa=pv, pc_pa=pc, style=style, fl_override=req.fl_override,
            kc=req.kc, d_valve_mm=d_valve_mm, d_pipe_mm=d_pipe_mm,
            kinematic_viscosity=fluid.kinematic_viscosity,
            fd_override=req.fd_override, fr=case.fr)
        y = x = x_choked = None
        xt = style.xt
        rho_out = fluid.density
    else:
        gamma = req.gamma if req.gamma is not None else fluid.gamma
        if gamma is None:
            raise CvServiceError(
                "Rasio panas jenis k tidak tersedia untuk fluida ini - "
                "masukkan secara manual.")
        out = CV.size_gas(
            w_kg_s=w_kg_s, density1=fluid.density, p1_pa=p1, p2_pa=p2,
            gamma=gamma, style=style, xt_override=req.xt_override,
            d_valve_mm=d_valve_mm, d_pipe_mm=d_pipe_mm)
        y, x, x_choked = out["y"], out["x"], out["x_choked"]
        xt = out["xt"]
        rho_out = fluid.density * (p2 / p1)     # isotermal, pendekatan

    # kecepatan dan Mach di keluaran
    v_out = mach_out = None
    if a_pipe and a_pipe > 0 and rho_out > 0:
        v_out = (w_kg_s / rho_out) / a_pipe
        if req.phase != "liquid" and fluid.speed_of_sound:
            mach_out = v_out / fluid.speed_of_sound

    opening = (CV.opening_percent(out["kv"], kv_rated, req.characteristic,
                                  req.rangeability) if kv_rated else None)

    return CV.CaseResult(
        name=name, flow_kg_s=w_kg_s, flow_m3s=q_m3s,
        p1_pa=p1, p2_pa=p2, dp_pa=p1 - p2,
        dp_effective_pa=out["dp_effective_pa"],
        kv=out["kv"], cv=out["kv"] * CV.CV_PER_KV,
        fp=out["fp"], sum_k=out["sum_k"],
        fl=out.get("fl", style.fl), xt=xt, ff=out.get("ff"),
        y=y, x=x, x_choked=x_choked, sigma=out.get("sigma"),
        choked=out["choked"], flashing=out.get("flashing", False),
        cavitation_risk=out.get("cavitation_risk", "none"),
        reynolds=out.get("reynolds"),
        outlet_velocity=v_out, outlet_mach=mach_out,
        opening_pct=opening,
        kv_turbulent=out.get("kv_turbulent"),
        fr=out.get("fr"), fr_needed=out.get("fr_needed", False),
        warnings=out["warnings"],
    )


def _velocity_checks(cases: list[CV.CaseResult], phase: str) -> list[dict]:
    """
    Penyaringan kecepatan di keluaran valve.

    Batas lazim praktik (bukan bagian normatif IEC 60534-2-1):
      cairan            <= 10 m/s
      cairan flashing   <= 5 m/s  (erosi tetesan)
      gas / uap         Mach <= 0.3 pada body globe
    """
    checks: list[dict] = []
    for c in cases:
        if c.outlet_velocity is None:
            continue
        if phase == "liquid":
            limit = 5.0 if c.flashing else 10.0
            v = c.outlet_velocity
            if v <= limit * 0.9:
                st, msg = "PASS", ("Kecepatan keluar {:.2f} m/s, di bawah "
                                   "batas praktik {:.0f} m/s.".format(v, limit))
            elif v <= limit:
                st, msg = "WARN", ("Kecepatan keluar {:.2f} m/s mendekati "
                                   "batas {:.0f} m/s.".format(v, limit))
            else:
                st, msg = "FAIL", ("Kecepatan keluar {:.2f} m/s melampaui "
                                   "batas praktik {:.0f} m/s{}. Perbesar "
                                   "pipa hilir atau body valve.".format(
                                       v, limit,
                                       " untuk service flashing" if c.flashing else ""))
            checks.append({"name": "Kecepatan keluar - kasus {}".format(c.name),
                           "status": st, "message": msg, "value": v})
        elif c.outlet_mach is not None:
            m = c.outlet_mach
            if m <= 0.3:
                st, msg = "PASS", "Mach keluar {:.3f}, di bawah 0.3.".format(m)
            elif m <= 0.5:
                st, msg = "WARN", ("Mach keluar {:.3f} melampaui 0.3. "
                                   "Kebisingan aerodinamik dan getaran "
                                   "meningkat tajam - pertimbangkan body "
                                   "lebih besar atau trim multi-stage."
                                   .format(m))
            else:
                st, msg = "FAIL", ("Mach keluar {:.3f} sangat tinggi. Risiko "
                                   "kebisingan berlebih dan kerusakan "
                                   "getaran pada pipa hilir.".format(m))
            checks.append({"name": "Mach keluar - kasus {}".format(c.name),
                           "status": st, "message": msg, "value": m})
    return checks


def _display(req: ControlValveRequest, cases: list[CV.CaseResult],
             kv_rated: float | None, suggestion: dict | None) -> dict:
    us = U.UNIT_SETS[req.unit_system]
    qu, vu, dpu = us["vol_flow"], us["velocity"], us["dp"]
    # P1 dan P2 pada control valve adalah tekanan ABSOLUT - laporkan dalam
    # satuan absolut, jangan dikonversi ke gauge (selisihnya satu atmosfer).
    pu = "bara" if req.unit_system == "SI" else "psia"

    rows = []
    for c in cases:
        rows.append({
            "name": c.name,
            "flow": U.from_si_vol_flow(c.flow_m3s, qu),
            "mass_flow": U.from_si_mass_flow(c.flow_kg_s, us["mass_flow"]),
            "p1": U.from_si_pressure(c.p1_pa, pu),
            "p2": U.from_si_pressure(c.p2_pa, pu),
            "dp": U.from_si_dp(c.dp_pa, dpu),
            "dp_effective": U.from_si_dp(c.dp_effective_pa, dpu),
            "kv": c.kv, "cv": c.cv, "fp": c.fp,
            "kv_turbulent": c.kv_turbulent, "fr": c.fr,
            "fr_needed": c.fr_needed,
            "opening_pct": c.opening_pct,
            "choked": c.choked, "flashing": c.flashing,
            "cavitation_risk": c.cavitation_risk,
            "sigma": c.sigma, "y": c.y, "x": c.x, "x_choked": c.x_choked,
            "outlet_velocity": (U.from_si_velocity(c.outlet_velocity, vu)
                                if c.outlet_velocity is not None else None),
            "outlet_mach": c.outlet_mach,
            "reynolds": c.reynolds,
        })
    return {
        "units": {"pressure": pu, "flow": qu, "dp": dpu, "velocity": vu,
                  "mass_flow": us["mass_flow"]},
        "cases": rows,
        "kv_rated": kv_rated,
        "cv_rated": kv_rated * CV.CV_PER_KV if kv_rated else None,
        "suggested_kv_rated": suggestion["kv_rated_min"] if suggestion else None,
        "suggested_cv_rated": suggestion["cv_rated_min"] if suggestion else None,
    }
