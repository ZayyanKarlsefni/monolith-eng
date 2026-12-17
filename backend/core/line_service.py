"""
Orkestrator untuk line multi-segmen dan pump hydraulics.

Tanggung jawab: konversi satuan, pembangunan segmen (termasuk auto-sizing
per segmen), pemanggilan engine di network.py / pump.py, lalu penyusunan
hasil siap-tampil. Engine-nya sendiri tetap murni SI.
"""
from __future__ import annotations

from . import criteria as CR
from . import network as NW
from . import pump as PU
from . import units as U
from ..models.schemas import (
    LineRequest, PumpRequest, SegmentInput, SelectionInput,
)
from .fluid import FluidProps
from .pipe_data import (
    DEFAULT_ROUGHNESS_MM, ROUGHNESS_MM, UNCOMMON_NPS, candidate_sizes,
    get_pipe,
)
from .sizing import (
    SizingError, resolve_criteria_overrides, resolve_fluid, resolve_mass_flow,
    total_k, _resolve_twophase_inputs,
)

G = 9.80665


class LineServiceError(ValueError):
    pass


# --------------------------------------------------------- bangun segmen
def _roughness(seg: SegmentInput) -> tuple[float, str]:
    if seg.roughness:
        r = U.to_si_length(seg.roughness.value, seg.roughness.unit)
        return r, "{:.4g} mm (input langsung)".format(r * 1000)
    if seg.roughness_material:
        mm = ROUGHNESS_MM.get(seg.roughness_material)
        if mm is None:
            raise LineServiceError(
                "Material kekasaran {!r} tidak dikenal.".format(
                    seg.roughness_material))
        return mm / 1000.0, "{} ({:.4g} mm)".format(seg.roughness_material, mm)
    return (DEFAULT_ROUGHNESS_MM / 1000.0,
            "Commercial / carbon steel baru ({:.3g} mm, default)".format(
                DEFAULT_ROUGHNESS_MM))


def _autosize_segment(seg: SegmentInput,
                      selection: SelectionInput,
                      mass_flow: float,
                      density: float,
                      viscosity: float,
                      roughness_m: float,
                      length_m: float,
                      elevation_m: float,
                      k_of,
                      service_key: str,
                      overrides: CR.CriteriaOverrides,
                      compressible: bool,
                      p_ref_pa: float,
                      warnings: list[str]):
    """
    Pilih ukuran terkecil yang lolos kriteria untuk segmen ini saja.

    Untuk gas, penilaian memakai tekanan referensi di inlet line. Setelah
    marching, tekanan sebenarnya di segmen hilir lebih rendah sehingga
    kecepatannya lebih tinggi - itulah sebabnya hasil marching tetap
    dievaluasi ulang dan bisa memunculkan FAIL di segmen belakang.
    """
    from . import hydraulics as HY

    cands = candidate_sizes(
        selection.schedule, selection.nps_min, selection.nps_max,
        exclude_nps=UNCOMMON_NPS if selection.exclude_uncommon else None)
    if not cands:
        raise LineServiceError(
            "Tidak ada ukuran pipa Sch {} dalam rentang NPS yang diminta.".format(
                selection.schedule))

    best = None
    for pipe in cands:
        k_total, _ = k_of(seg.fittings, pipe.nps, pipe.id_m, 1.0)
        try:
            if compressible:
                res = HY.solve_gas(
                    id_m=pipe.id_m, area_m2=pipe.area_m2, mass_flow=mass_flow,
                    density_inlet=density, viscosity=viscosity,
                    length_m=length_m, roughness_m=roughness_m,
                    p_inlet_pa=p_ref_pa, temperature_k=288.15,
                    k_total=k_total, elevation_change_m=elevation_m)
                v_eval, v_out = res.velocity, res.velocity_outlet
                rho_ero = res.density_outlet or density
            else:
                res = HY.solve_liquid(
                    id_m=pipe.id_m, area_m2=pipe.area_m2, mass_flow=mass_flow,
                    density=density, viscosity=viscosity, length_m=length_m,
                    roughness_m=roughness_m, k_total=k_total,
                    elevation_change_m=elevation_m, p_inlet_pa=p_ref_pa)
                v_eval, v_out = res.velocity, None
                rho_ero = density
        except HY.HydraulicError:
            continue
        v = CR.evaluate(
            service_key=service_key, velocity=v_eval,
            dp_per_100m=res.dp_per_100m_pa, dp_total=res.dp_total_pa,
            density_for_erosion=rho_ero, overrides=overrides,
            velocity_outlet=v_out)
        if v.overall in ("PASS", "WARN"):
            best = pipe
            break
    if best is None:
        best = cands[-1]
        warnings.append(
            "Segmen {!r}: tidak ada ukuran yang lolos semua kriteria; dipakai "
            "ukuran terbesar dalam rentang ({}). Longgarkan kriteria atau "
            "perlebar rentang NPS.".format(seg.name or "?", best.label))
    return best


def build_segments(segments: list[SegmentInput],
                   *,
                   unit_system: str,
                   selection: SelectionInput,
                   mass_flow: float,
                   density: float,
                   viscosity: float,
                   service_key: str,
                   overrides: CR.CriteriaOverrides,
                   compressible: bool,
                   p_ref_pa: float,
                   warnings: list[str],
                   prefix: str = "Segmen") -> list[NW.SegmentSpec]:
    if not segments:
        raise LineServiceError("Minimal satu segmen harus didefinisikan.")

    specs: list[NW.SegmentSpec] = []
    for i, seg in enumerate(segments, start=1):
        name = seg.name or "{} {}".format(prefix, i)
        length_m = U.to_si_length(seg.length.value, seg.length.unit)
        if length_m < 0:
            raise LineServiceError(
                "Panjang segmen {!r} tidak boleh negatif.".format(name))
        elev_m = (U.to_si_length(seg.elevation_change.value,
                                 seg.elevation_change.unit)
                  if seg.elevation_change else 0.0)
        rough_m, rough_label = _roughness(seg)
        eq_dp = (U.to_si_dp(seg.equipment_dp.value, seg.equipment_dp.unit)
                 if seg.equipment_dp else 0.0)

        if seg.nps:
            pipe = get_pipe(seg.nps, seg.schedule or selection.schedule)
        else:
            sel = selection.model_copy(deep=True)
            if seg.schedule:
                sel.schedule = seg.schedule
            pipe = _autosize_segment(
                seg, sel, mass_flow, density, viscosity, rough_m, length_m,
                elev_m, total_k, service_key, overrides, compressible,
                p_ref_pa, warnings)

        k_total, details = total_k(seg.fittings, pipe.nps, pipe.id_m, 1.0)
        specs.append(NW.SegmentSpec(
            name=name, pipe=pipe, length_m=length_m, elevation_m=elev_m,
            roughness_m=rough_m, k_total=k_total, equipment_dp_pa=eq_dp,
            fitting_details=[d.__dict__ for d in details],
            roughness_label=rough_label,
        ))
    return specs


# ------------------------------------------------------------ line runner
def run_line(req: LineRequest) -> dict:
    warnings: list[str] = []
    us = U.UNIT_SETS[req.unit_system]

    tp_data = tp_cfg = None
    if req.phase == "twophase":
        fluid, tp_data = _resolve_twophase_inputs(req)   # type: ignore[arg-type]
        mass_flow = tp_data["m_liquid"] + tp_data["m_gas"]
        cfg = req.two_phase
        tp_cfg = {
            "correlation": cfg.correlation,
            "surface_tension": cfg.surface_tension_n_per_m,
            "payne": cfg.payne_correction,
            "c_factor": req.criteria.erosional_c or 100.0,
        }
        p_inlet = tp_data["pressure_pa"]
    else:
        fluid = resolve_fluid(req.fluid, req.phase)
        mass_flow = resolve_mass_flow(req.flow, fluid.density,
                                      fluid.molar_mass)
        p_inlet = fluid.pressure_pa
    warnings.extend(fluid.warnings)

    if mass_flow <= 0:
        raise LineServiceError("Laju aliran harus > 0.")

    overrides = resolve_criteria_overrides(req.criteria)
    compressible = req.phase in ("gas", "steam")

    specs = build_segments(
        req.segments, unit_system=req.unit_system, selection=req.selection,
        mass_flow=mass_flow, density=fluid.density, viscosity=fluid.viscosity,
        service_key=req.criteria.service, overrides=overrides,
        compressible=compressible, p_ref_pa=p_inlet, warnings=warnings)

    outcome = NW.solve_line(
        specs, mass_flow, p_inlet, phase=req.phase,
        density_inlet=fluid.density, viscosity=fluid.viscosity,
        temperature_k=fluid.temperature_k, gamma=fluid.gamma,
        speed_of_sound=fluid.speed_of_sound, molar_mass=fluid.molar_mass,
        z_factor=fluid.z_factor, twophase_data=tp_data, twophase_config=tp_cfg,
        service_key=req.criteria.service, overrides=overrides)
    warnings.extend(outcome.warnings)

    if any(s.pipe.nps != specs[0].pipe.nps for s in specs) and compressible:
        warnings.append(
            "Line gas dengan diameter berganti: ukuran tiap segmen dipilih "
            "memakai tekanan inlet line. Setelah marching, tekanan di segmen "
            "hilir lebih rendah sehingga kecepatannya lebih tinggi - periksa "
            "verdict per segmen, bukan hanya total."
        )

    payload = outcome.to_dict()
    payload.update({
        "tag": req.tag,
        "phase": req.phase,
        "unit_system": req.unit_system,
        "fluid": fluid.to_dict(),
        "mass_flow_kg_s": mass_flow,
        "service": (CR.SERVICES[req.criteria.service].to_dict()
                    if req.criteria.service in CR.SERVICES else None),
        "warnings": warnings,
        "display": _line_display(outcome, req.unit_system),
        "basis_note": (
            "Line dihitung segmen demi segmen: tekanan keluar satu segmen "
            "menjadi tekanan masuk segmen berikutnya. Untuk gas, densitas "
            "tiap segmen diturunkan dari tekanan lokal secara isotermal. "
            "Hidraulik memakai Darcy-Weisbach + Colebrook-White dengan "
            "K-factor Crane TP-410."
        ),
    })
    return payload


def _line_display(o: NW.LineOutcome, system: str) -> dict:
    us = U.UNIT_SETS[system]
    v_u, dp_u, g_u, l_u = (us["velocity"], us["dp"], us["dp_per_length"],
                           us["length"])

    def dp(x):
        return None if x is None else U.from_si_dp(x, dp_u)

    segs = []
    for s in o.segments:
        segs.append({
            "index": s.index, "name": s.name, "label": s.pipe["label"],
            "length": U.from_si_length(s.length_m, l_u),
            "elevation": U.from_si_length(s.elevation_m, l_u),
            "velocity_in": U.from_si_velocity(s.velocity_in, v_u),
            "velocity_out": U.from_si_velocity(s.velocity_out, v_u),
            "dp_total": dp(s.dp_total_pa),
            "dp_per_100": U.dp_per_length_from_si(s.dp_per_100m_pa / 100.0, g_u),
            "p_in": U.from_si_pressure(s.p_in_pa, us["pressure"]),
            "p_out": U.from_si_pressure(s.p_out_pa, us["pressure"]),
            "cumulative_length": U.from_si_length(s.cumulative_length_m, l_u),
            "cumulative_dp": dp(s.cumulative_dp_pa),
            "verdict": s.verdict,
        })
    return {
        "units": {"velocity": v_u, "dp": dp_u, "dp_per_length": g_u,
                  "length": l_u, "pressure": us["pressure"]},
        "total_length": U.from_si_length(o.total_length_m, l_u),
        "total_equivalent_length": U.from_si_length(o.total_equivalent_length_m, l_u),
        "total_elevation": U.from_si_length(o.total_elevation_m, l_u),
        "dp_friction": dp(o.dp_friction_pa),
        "dp_fittings": dp(o.dp_fittings_pa),
        "dp_static": dp(o.dp_static_pa),
        "dp_equipment": dp(o.dp_equipment_pa),
        "dp_total": dp(o.dp_total_pa),
        "p_inlet": U.from_si_pressure(o.p_inlet_pa, us["pressure"]),
        "p_outlet": U.from_si_pressure(o.p_outlet_pa, us["pressure"]),
        "velocity_max": U.from_si_velocity(o.velocity_max, v_u),
        "segments": segs,
    }


# ------------------------------------------------------------ pump runner
def run_pump(req: PumpRequest) -> dict:
    warnings: list[str] = []
    us = U.UNIT_SETS[req.unit_system]

    fluid = resolve_fluid(req.fluid, "liquid")
    warnings.extend(fluid.warnings)
    if fluid.compressible:
        warnings.append(
            "Fluida terbaca sebagai gas pada kondisi ini. Modul pompa hanya "
            "berlaku untuk cairan - periksa tekanan dan suhu masukan."
        )
    q_rated = _rated_flow(req, fluid)
    if q_rated <= 0:
        raise LineServiceError("Laju rated harus > 0.")
    mass_flow = q_rated * fluid.density

    p_source = U.to_si_pressure(req.source_pressure.value,
                                req.source_pressure.unit)
    p_dest = U.to_si_pressure(req.dest_pressure.value, req.dest_pressure.unit)
    z_source = U.to_si_length(req.source_level.value, req.source_level.unit)
    z_dest = U.to_si_length(req.dest_level.value, req.dest_level.unit)

    # Batas suction dan discharge diambil dari default service masing-masing;
    # override khusus pompa belum diekspos di API ini.
    ov_suc = ov_dis = resolve_criteria_overrides(_empty_criteria())

    suc_specs = build_segments(
        req.suction, unit_system=req.unit_system, selection=req.selection,
        mass_flow=mass_flow, density=fluid.density, viscosity=fluid.viscosity,
        service_key=req.suction_service, overrides=ov_suc, compressible=False,
        p_ref_pa=p_source + fluid.density * G * z_source, warnings=warnings,
        prefix="Suction")
    dis_specs = build_segments(
        req.discharge, unit_system=req.unit_system, selection=req.selection,
        mass_flow=mass_flow, density=fluid.density, viscosity=fluid.viscosity,
        service_key=req.discharge_service, overrides=ov_dis,
        compressible=False, p_ref_pa=max(p_dest, 1e4), warnings=warnings,
        prefix="Discharge")

    if any(abs(s.elevation_change.value if s.elevation_change else 0.0) > 0
           for s in list(req.suction) + list(req.discharge)):
        warnings.append(
            "Elevasi per segmen diabaikan dalam perhitungan head. Head statik "
            "seluruhnya diambil dari 'level sumber' dan 'level tujuan' relatif "
            "terhadap centreline pompa - kalau elevasi segmen ikut dihitung, "
            "head statiknya terhitung dua kali."
        )

    kw = dict(
        suction=suc_specs, discharge=dis_specs,
        density=fluid.density, viscosity=fluid.viscosity,
        p_source_pa=p_source, p_dest_pa=p_dest,
        z_source_m=z_source, z_dest_m=z_dest,
        suction_service=req.suction_service,
        discharge_service=req.discharge_service,
        vapor_pressure_pa=fluid.vapor_pressure_pa,
    )

    duty, suc_out, dis_out = PU.duty_at_flow(q_rated, **kw)

    # kurva sistem
    n = max(int(req.system_curve_points), 3)
    q_max = q_rated * max(req.system_curve_max_ratio, 1.05)
    flows = [q_max * (i + 1) / n for i in range(n)]
    if q_rated not in flows:
        flows.append(q_rated)
    flows = sorted(set(flows))
    sys_curve = PU.system_curve(flows, **kw)

    # kurva pompa & titik operasi
    pump_points = _pump_curve_points(req, warnings)
    op = PU.operating_point(pump_points, **kw) if len(pump_points) >= 2 else None

    npshr = (U.to_si_length(req.npsh_required.value, req.npsh_required.unit)
             if req.npsh_required else None)
    if npshr is None and op and op.get("found") and op.get("npshr_m"):
        npshr = op["npshr_m"]

    pw = PU.power(q_rated, duty.head_m, fluid.density,
                  req.pump_efficiency, req.motor_efficiency)
    bep = (U.to_si_vol_flow(req.bep_flow.value, req.bep_flow.unit)
           if req.bep_flow else None)
    checks = PU.assess(duty, npshr, op, q_rated, bep)

    if fluid.vapor_pressure_pa is None:
        warnings.append(
            "Tekanan uap tidak tersedia untuk fluida ini, sehingga NPSHa "
            "tidak dihitung. Masukkan tekanan uap secara manual di blok "
            "fluida bila perlu."
        )

    overall = "FAIL" if any(c["status"] == "FAIL" for c in checks) else (
        "WARN" if any(c["status"] == "WARN" for c in checks) else "PASS")

    return {
        "tag": req.tag,
        "unit_system": req.unit_system,
        "fluid": fluid.to_dict(),
        "rated_flow_m3s": q_rated,
        "duty": duty.to_dict(),
        "power": pw.to_dict(),
        "suction_line": suc_out.to_dict(),
        "discharge_line": dis_out.to_dict(),
        "system_curve": sys_curve,
        "pump_curve": [
            {"flow_m3s": p.flow_m3s, "head_m": p.head_m,
             "efficiency": p.efficiency, "npshr_m": p.npshr_m}
            for p in pump_points],
        "operating_point": op,
        "npsh_required_m": npshr,
        "checks": checks,
        "overall": overall,
        "warnings": warnings,
        "display": _pump_display(req, duty, pw, sys_curve, pump_points, op,
                                 suc_out, dis_out),
        "basis_note": (
            "TDH = (P_tujuan - P_sumber)/(rho*g) + (z_tujuan - z_sumber) "
            "+ rugi gesekan suction + rugi gesekan discharge. Kurva sistem "
            "dihitung ulang penuh di tiap laju, bukan diasumsikan H = a+bQ^2. "
            "Margin daya motor mengikuti API STD 610; kriteria BEP 80-110% "
            "adalah preferred operating region API 610."
        ),
    }


def _empty_criteria():
    from ..models.schemas import CriteriaInput
    return CriteriaInput()


def _rated_flow(req: PumpRequest, fluid: FluidProps) -> float:
    if req.flow is None:
        raise LineServiceError("Laju rated pompa wajib diisi.")
    return resolve_mass_flow(req.flow, fluid.density,
                             fluid.molar_mass) / fluid.density


def _pump_curve_points(req: PumpRequest,
                       warnings: list[str]) -> list[PU.CurvePoint]:
    pts: list[PU.CurvePoint] = []
    for p in req.curve:
        try:
            q = U.to_si_vol_flow(p.flow, req.curve_flow_unit)
            h = U.to_si_length(p.head, req.curve_head_unit)
        except U.UnitError as exc:
            raise LineServiceError("Satuan kurva pompa tidak valid: {}".format(exc))
        eff = p.efficiency
        if eff is not None and eff > 1.0:
            eff = eff / 100.0        # user memasukkan persen
        npshr = (U.to_si_length(p.npshr, req.curve_head_unit)
                 if p.npshr is not None else None)
        pts.append(PU.CurvePoint(flow_m3s=q, head_m=h, efficiency=eff,
                                 npshr_m=npshr))
    if 0 < len(pts) < 2:
        warnings.append(
            "Kurva pompa hanya berisi satu titik - butuh minimal dua titik "
            "untuk mencari titik operasi."
        )
    return pts


def _pump_display(req: PumpRequest, duty: PU.DutyPoint, pw: PU.PowerResult,
                  sys_curve: list[dict], pump_pts: list[PU.CurvePoint],
                  op: dict | None, suc: NW.LineOutcome,
                  dis: NW.LineOutcome) -> dict:
    us = U.UNIT_SETS[req.unit_system]
    q_u, l_u, dp_u = us["vol_flow"], us["length"], us["dp"]

    def q(x):
        return U.from_si_vol_flow(x, q_u)

    def h(x):
        return None if x is None else U.from_si_length(x, l_u)

    return {
        "units": {"flow": q_u, "head": l_u, "dp": dp_u,
                  "pressure": us["pressure"], "power": "kW"},
        "rated_flow": q(duty.flow_m3s),
        "head": h(duty.head_m),
        "static_head": h(duty.static_head_m),
        "pressure_head": h(duty.pressure_head_m),
        "friction_head": h(duty.friction_head_m),
        "h_f_suction": h(duty.h_f_suction_m),
        "h_f_discharge": h(duty.h_f_discharge_m),
        "npsha": h(duty.npsha_m),
        "p_suction_flange": U.from_si_pressure(duty.p_suction_flange_pa,
                                               us["pressure"]),
        "p_discharge_flange": U.from_si_pressure(duty.p_discharge_flange_pa,
                                                 us["pressure"]),
        "hydraulic_kw": pw.hydraulic_w / 1000.0,
        "shaft_kw": pw.shaft_w / 1000.0,
        "motor_rated_kw": pw.motor_rated_w / 1000.0,
        "system_curve": [
            {"flow": q(p["flow_m3s"]), "head": h(p["head_m"]),
             "static": h(p["static_head_m"]), "npsha": h(p["npsha_m"])}
            for p in sys_curve],
        "pump_curve": [
            {"flow": q(p.flow_m3s), "head": h(p.head_m),
             "efficiency": p.efficiency, "npshr": h(p.npshr_m)}
            for p in pump_pts],
        "operating_point": ({"flow": q(op["flow_m3s"]), "head": h(op["head_m"]),
                             "efficiency": op.get("efficiency"),
                             "npshr": h(op.get("npshr_m")),
                             "npsha": h(op.get("npsha_m"))}
                            if op and op.get("found") else None),
        "suction_dp": U.from_si_dp(suc.dp_total_pa, dp_u),
        "discharge_dp": U.from_si_dp(dis.dp_total_pa, dp_u),
    }
