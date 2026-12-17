"""
Orkestrator pipe sizing.

Menyatukan: properti fluida -> dimensi pipa -> hidraulik -> kriteria,
lalu menjalankannya dalam salah satu dari tiga mode:

  auto    : cari NPS terkecil yang lolos SEMUA kriteria
  check   : verifikasi satu ukuran yang sudah ditentukan
  compare : tabel beberapa ukuran di sekitar hasil rekomendasi
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import units as U
from . import criteria as CR
from . import fittings as FT
from . import hydraulics as HY
from . import twophase as TP
from ..models.schemas import (
    CriteriaInput, FluidInput, FlowInput, LineInput, Quantity, SizingRequest,
)
from .fluid import (
    FluidError, FluidProps, from_coolprop, from_manual, saturated_phases,
)
from .pipe_data import (
    DEFAULT_ROUGHNESS_MM, PipeSize, ROUGHNESS_MM, UNCOMMON_NPS,
    candidate_sizes, get_pipe,
)


class SizingError(ValueError):
    pass


# ------------------------------------------------------------ resolver
def resolve_fluid(spec: FluidInput, phase_hint: str) -> FluidProps:
    """Bangun FluidProps dari input, gabungkan CoolProp + override manual."""
    p_pa = U.to_si_pressure(spec.pressure.value, spec.pressure.unit) \
        if spec.pressure else 101325.0
    t_k = U.to_si_temperature(spec.temperature.value, spec.temperature.unit) \
        if spec.temperature else 288.15

    if spec.source == "manual":
        if not (spec.density and spec.viscosity):
            raise SizingError(
                "Mode properti manual membutuhkan densitas dan viskositas."
            )
        return from_manual(
            name=spec.name,
            density=U.to_si_density(spec.density.value, spec.density.unit),
            viscosity=U.to_si_viscosity(spec.viscosity.value, spec.viscosity.unit),
            pressure_pa=p_pa, temperature_k=t_k,
            compressible=(spec.compressible if spec.compressible is not None
                          else phase_hint in ("gas", "steam")),
            molar_mass=spec.molar_mass_kg_per_mol,
            gamma=spec.gamma,
            vapor_pressure_pa=(U.to_si_pressure(spec.vapor_pressure.value,
                                                spec.vapor_pressure.unit)
                               if spec.vapor_pressure else None),
        )

    props = from_coolprop(spec.name, p_pa, t_k)

    # Override opsional di atas hasil CoolProp
    touched = False
    if spec.density:
        props.density = U.to_si_density(spec.density.value, spec.density.unit)
        touched = True
    if spec.viscosity:
        props.viscosity = U.to_si_viscosity(spec.viscosity.value, spec.viscosity.unit)
        touched = True
    if spec.vapor_pressure:
        props.vapor_pressure_pa = U.to_si_pressure(spec.vapor_pressure.value,
                                                   spec.vapor_pressure.unit)
        touched = True
    if touched:
        props.source = "CoolProp + override manual"

    # Konsistensi fasa: peringatkan bila user memilih fasa yang berbeda
    if phase_hint == "liquid" and props.compressible:
        props.warnings.append(
            "Fasa dipilih 'liquid' tetapi CoolProp mengembalikan fasa {} pada "
            "kondisi ini. Perhitungan tetap dijalankan sebagai incompressible - "
            "periksa tekanan/suhu masukan.".format(props.phase)
        )
    if phase_hint in ("gas", "steam") and not props.compressible:
        props.warnings.append(
            "Fasa dipilih '{}' tetapi CoolProp mengembalikan fasa {}. "
            "Perhitungan compressible tetap dijalankan.".format(
                phase_hint, props.phase)
        )
        props.compressible = True
    return props


def resolve_mass_flow(flow: FlowInput, density: float,
                      molar_mass: float | None = None) -> float:
    """
    Kembalikan laju massa kg/s.

    Satuan kondisi standar (Nm3/h, Sm3/h, MMscfd, scfm, ...) menyatakan
    volume pada kondisi standar, bukan kondisi operasi, sehingga diubah
    memakai densitas standar dari massa molar - bukan densitas operasi.
    """
    if flow is None:
        raise SizingError("Laju aliran wajib diisi.")
    if flow.basis == "mass":
        return U.to_si_mass_flow(flow.value, flow.unit)
    if U.is_standard_flow(flow.unit):
        try:
            return U.to_si_standard_flow(flow.value, flow.unit, molar_mass)
        except U.UnitError as exc:
            raise SizingError(str(exc)) from exc
    q = U.to_si_vol_flow(flow.value, flow.unit)
    return q * density


@dataclass
class LineParams:
    length_m: float
    elevation_m: float
    roughness_m: float
    roughness_label: str
    equipment_dp_pa: float
    inclination_deg: float


def resolve_line(line: LineInput) -> LineParams:
    length = U.to_si_length(line.length.value, line.length.unit)
    if length < 0:
        raise SizingError("Panjang pipa tidak boleh negatif.")

    elev = (U.to_si_length(line.elevation_change.value, line.elevation_change.unit)
            if line.elevation_change else 0.0)

    if line.roughness:
        rough = U.to_si_length(line.roughness.value, line.roughness.unit)
        label = "{:.4g} mm (input langsung)".format(rough * 1000)
    elif line.roughness_material:
        mm = ROUGHNESS_MM.get(line.roughness_material)
        if mm is None:
            raise SizingError(
                "Material {!r} tidak ada di tabel kekasaran. "
                "Lihat /api/roughness.".format(line.roughness_material)
            )
        rough, label = mm / 1000.0, "{} ({:.4g} mm)".format(line.roughness_material, mm)
    else:
        rough = DEFAULT_ROUGHNESS_MM / 1000.0
        label = "Commercial / carbon steel baru ({:.3g} mm, default)".format(
            DEFAULT_ROUGHNESS_MM)

    eq_dp = (U.to_si_dp(line.equipment_dp.value, line.equipment_dp.unit)
             if line.equipment_dp else 0.0)

    # Inklinasi: bila tidak diberikan eksplisit, turunkan dari elevasi/panjang
    if line.inclination_deg is not None:
        incl = line.inclination_deg
    elif length > 0 and abs(elev) > 1e-9:
        ratio = max(-1.0, min(1.0, elev / length))
        incl = math.degrees(math.asin(ratio))
    else:
        incl = 0.0

    return LineParams(length, elev, rough, label, eq_dp, incl)


def resolve_criteria_overrides(c: CriteriaInput) -> CR.CriteriaOverrides:
    return CR.CriteriaOverrides(
        v_min=U.to_si_velocity(c.v_min.value, c.v_min.unit) if c.v_min else None,
        v_max=U.to_si_velocity(c.v_max.value, c.v_max.unit) if c.v_max else None,
        dp_per_100m_max=(U.dp_per_length_si(c.dp_per_100m_max.value,
                                            c.dp_per_100m_max.unit) * 100.0
                         if c.dp_per_100m_max else None),
        dp_total_max=(U.to_si_dp(c.dp_total_max.value, c.dp_total_max.unit)
                      if c.dp_total_max else None),
        mach_max=c.mach_max,
        erosional_c=c.erosional_c,
        p_outlet_min=(U.to_si_pressure(c.p_outlet_min.value, c.p_outlet_min.unit)
                      if c.p_outlet_min else None),
    )


def total_k(fitting_inputs, nps: str, id_m: float, f_darcy: float):
    """Kembalikan (K_total, daftar rincian fitting)."""
    details = []
    k_sum = 0.0
    for fi in fitting_inputs:
        item = FT.FittingItem(key=fi.key, quantity=fi.quantity,
                              k_override=fi.k_override, beta=fi.beta,
                              angle_deg=fi.angle_deg)
        res = FT.resolve_k(item, nps, f_darcy, id_m)
        k_sum += res.k_total
        details.append(res)
    return k_sum, details


# --------------------------------------------------------- satu ukuran
def evaluate_size(req: SizingRequest,
                  pipe: PipeSize,
                  fluid: FluidProps,
                  lp: LineParams,
                  mass_flow: float,
                  overrides: CR.CriteriaOverrides,
                  tp_data: dict | None = None) -> dict:
    """Hitung hidraulik + verdict untuk satu ukuran pipa."""
    k_total, _ = total_k(req.line.fittings, pipe.nps, pipe.id_m, 1.0)

    if req.phase == "twophase":
        res = _run_twophase(req, pipe, lp, k_total, tp_data)
        hyd = res.to_dict()
        v_eval = res.v_mix
        v_out = None
        mach = None
        rho_ero = res.density_noslip
        dp_total = res.dp_total_pa
        dp_100 = res.dp_per_100m_pa
        # Tekanan referensi campuran diambil dari fasa gas: itu tekanan
        # sistem sebenarnya. Properti liquid manual bisa saja tidak
        # membawa tekanan.
        p_in = tp_data.get("pressure_pa") if tp_data else fluid.pressure_pa
        p_out = p_in - dp_total
        hyd["p_inlet_pa"] = p_in
        hyd["p_outlet_pa"] = p_out
        hyd["reynolds"] = res.reynolds_noslip
        hyd["friction_factor"] = res.friction_factor_tp
    elif fluid.compressible:
        res = HY.solve_gas(
            id_m=pipe.id_m, area_m2=pipe.area_m2, mass_flow=mass_flow,
            density_inlet=fluid.density, viscosity=fluid.viscosity,
            length_m=lp.length_m, roughness_m=lp.roughness_m,
            p_inlet_pa=fluid.pressure_pa, temperature_k=fluid.temperature_k,
            molar_mass=fluid.molar_mass, z_factor=fluid.z_factor,
            gamma=fluid.gamma, speed_of_sound=fluid.speed_of_sound,
            k_total=k_total, elevation_change_m=lp.elevation_m,
            dp_equipment_pa=lp.equipment_dp_pa,
        )
        hyd = res.to_dict()
        v_eval, v_out = res.velocity, res.velocity_outlet
        mach = res.mach_outlet if res.mach_outlet is not None else res.mach_inlet
        rho_ero = res.density_outlet or fluid.density
        dp_total, dp_100, p_out = res.dp_total_pa, res.dp_per_100m_pa, res.p_outlet_pa
    else:
        res = HY.solve_liquid(
            id_m=pipe.id_m, area_m2=pipe.area_m2, mass_flow=mass_flow,
            density=fluid.density, viscosity=fluid.viscosity,
            length_m=lp.length_m, roughness_m=lp.roughness_m,
            k_total=k_total, elevation_change_m=lp.elevation_m,
            p_inlet_pa=fluid.pressure_pa, dp_equipment_pa=lp.equipment_dp_pa,
        )
        hyd = res.to_dict()
        v_eval, v_out, mach = res.velocity, None, None
        rho_ero = fluid.density
        dp_total, dp_100, p_out = res.dp_total_pa, res.dp_per_100m_pa, res.p_outlet_pa

    # Engine liquid/gas sudah memberi peringatannya sendiri; two-phase belum.
    if req.phase == "twophase" and p_out is not None and p_out <= 0:
        hyd.setdefault("warnings", []).append(
            "Tekanan keluar menjadi non-fisik ({:.3g} bar-a): pressure drop "
            "melebihi tekanan yang tersedia. Ukuran ini tidak dapat "
            "dipakai.".format(p_out / 1e5)
        )

    # rincian fitting dengan friction factor sebenarnya
    f_actual = hyd.get("friction_factor") or hyd.get("friction_factor_tp") or 0.02
    _, details = total_k(req.line.fittings, pipe.nps, pipe.id_m, max(f_actual, 1e-6))

    verdict = CR.evaluate(
        service_key=req.criteria.service,
        velocity=v_eval,
        dp_per_100m=dp_100,
        dp_total=dp_total,
        density_for_erosion=rho_ero,
        overrides=overrides,
        mach=mach,
        p_outlet=p_out,
        velocity_outlet=v_out,
    )

    return {
        "pipe": pipe.to_dict(),
        "hydraulics": hyd,
        "fittings": [f.__dict__ for f in details],
        "k_total": k_total,
        "verdict": verdict.to_dict(),
        "display": _display(hyd, pipe, req.unit_system, req.phase),
    }


def _run_twophase(req: SizingRequest, pipe: PipeSize, lp: LineParams,
                  k_total: float, tp: dict | None) -> TP.TwoPhaseResult:
    if tp is None:
        raise SizingError("Perhitungan two-phase membutuhkan blok two_phase.")
    cfg = req.two_phase
    common = dict(
        id_m=pipe.id_m, area_m2=pipe.area_m2,
        m_liquid=tp["m_liquid"], m_gas=tp["m_gas"],
        rho_l=tp["rho_l"], rho_g=tp["rho_g"],
        mu_l=tp["mu_l"], mu_g=tp["mu_g"],
        length_m=lp.length_m, roughness_m=lp.roughness_m,
        k_total=k_total,
        c_factor=(req.criteria.erosional_c or 100.0),
    )
    if cfg.correlation == "beggs_brill":
        return TP.beggs_brill(
            surface_tension=cfg.surface_tension_n_per_m,
            inclination_deg=lp.inclination_deg,
            pressure_pa=tp["pressure_pa"],
            payne_correction=cfg.payne_correction,
            **common,
        )
    if cfg.correlation == "lockhart_martinelli":
        return TP.lockhart_martinelli(elevation_change_m=lp.elevation_m, **common)
    return TP.homogeneous(elevation_change_m=lp.elevation_m, **common)


def _display(hyd: dict, pipe: PipeSize, system: str, phase: str) -> dict:
    """Nilai siap-tampil dalam sistem satuan pilihan user."""
    us = U.UNIT_SETS[system]
    v_u, dp_u, g_u = us["velocity"], us["dp"], us["dp_per_length"]

    def vel(x):
        return None if x is None else U.from_si_velocity(x, v_u)

    def dp(x):
        return None if x is None else U.from_si_dp(x, dp_u)

    out = {
        "units": {"velocity": v_u, "dp": dp_u, "dp_per_length": g_u,
                  "diameter": us["diameter"], "length": us["length"],
                  "pressure": us["pressure"]},
        "id": (pipe.id_mm if system == "SI" else pipe.id_mm / 25.4),
        "velocity": vel(hyd.get("velocity") or hyd.get("v_mix")),
        "velocity_outlet": vel(hyd.get("velocity_outlet")),
        "dp_friction": dp(hyd.get("dp_friction_pa")),
        "dp_fittings": dp(hyd.get("dp_fittings_pa")),
        "dp_static": dp(hyd.get("dp_static_pa")),
        "dp_equipment": dp(hyd.get("dp_equipment_pa", 0.0)),
        "dp_total": dp(hyd.get("dp_total_pa")),
        "dp_per_100": U.dp_per_length_from_si(hyd.get("dp_per_100m_pa", 0.0) / 100.0, g_u),
        "p_inlet": U.from_si_pressure(hyd.get("p_inlet_pa", 101325.0), us["pressure"]),
        "p_outlet": U.from_si_pressure(hyd.get("p_outlet_pa", 101325.0), us["pressure"]),
    }
    if phase == "twophase":
        out["v_sl"] = vel(hyd.get("v_sl"))
        out["v_sg"] = vel(hyd.get("v_sg"))
        out["erosional_velocity"] = vel(hyd.get("erosional_velocity"))
    return out


# ------------------------------------------------------------ mode utama
def run(req: SizingRequest) -> dict:
    warnings: list[str] = []

    # --- fluida & laju massa
    tp_data = None
    if req.phase == "twophase":
        fluid, tp_data = _resolve_twophase_inputs(req)
        mass_flow = tp_data["m_liquid"] + tp_data["m_gas"]
    else:
        fluid = resolve_fluid(req.fluid, req.phase)
        mass_flow = resolve_mass_flow(req.flow, fluid.density,
                                      fluid.molar_mass)
    warnings.extend(fluid.warnings)

    if mass_flow <= 0:
        raise SizingError("Laju aliran harus > 0.")

    lp = resolve_line(req.line)
    ov = resolve_criteria_overrides(req.criteria)

    svc = CR.SERVICES.get(req.criteria.service)
    if svc and svc.phase != req.phase and not (
            svc.phase == "steam" and req.phase == "gas") and not (
            svc.phase == "gas" and req.phase == "steam"):
        warnings.append(
            "Service '{}' didefinisikan untuk fasa {}, tetapi perhitungan "
            "dijalankan untuk fasa {}. Pastikan kriterianya memang "
            "dimaksudkan.".format(svc.label, svc.phase, req.phase)
        )

    # --- mode
    if req.mode == "check":
        if not req.pipe:
            raise SizingError("Mode 'check' membutuhkan blok pipe (nps + schedule).")
        pipe = get_pipe(req.pipe.nps, req.pipe.schedule)
        result = evaluate_size(req, pipe, fluid, lp, mass_flow, ov, tp_data)
        payload = {"mode": "check", "selected": result, "candidates": [result]}
    else:
        cands = candidate_sizes(
            req.selection.schedule,
            req.selection.nps_min, req.selection.nps_max,
            exclude_nps=UNCOMMON_NPS if req.selection.exclude_uncommon else None,
        )
        if not cands:
            raise SizingError(
                "Tidak ada ukuran pipa dengan Schedule {!r} dalam rentang NPS "
                "yang diminta.".format(req.selection.schedule)
            )
        evaluated = []
        selected_idx = None
        for i, p in enumerate(cands):
            try:
                r = evaluate_size(req, p, fluid, lp, mass_flow, ov, tp_data)
            except (HY.HydraulicError, TP.TwoPhaseError) as exc:
                r = {"pipe": p.to_dict(), "error": str(exc),
                     "verdict": {"overall": "FAIL", "checks": []}}
            evaluated.append(r)
            if selected_idx is None and r.get("verdict", {}).get("overall") in ("PASS", "WARN"):
                selected_idx = i

        if selected_idx is None:
            warnings.append(
                "Tidak ada ukuran dalam rentang NPS {}-{} Sch {} yang lolos "
                "semua kriteria. Yang ditampilkan adalah ukuran dengan "
                "pelanggaran paling sedikit - longgarkan kriteria, perlebar "
                "rentang NPS, atau tinjau ulang laju aliran.".format(
                    req.selection.nps_min or "terkecil",
                    req.selection.nps_max or "terbesar",
                    req.selection.schedule)
            )
            selected_idx = _least_bad(evaluated)

        n = max(int(req.selection.neighbours), 0)
        lo = max(0, selected_idx - n)
        hi = min(len(evaluated), selected_idx + n + 1)
        payload = {
            "mode": req.mode,
            "selected": evaluated[selected_idx],
            "candidates": evaluated[lo:hi] if req.mode == "compare" else [evaluated[selected_idx]],
            "comparison": evaluated[lo:hi],
            "scanned": len(evaluated),
        }

    # --- NPSH opsional
    npsh = None
    if req.npsh and req.npsh.enabled:
        npsh = _run_npsh(req, fluid, payload["selected"])

    # --- pemeriksaan ASME B31.3 pada ukuran terpilih (opsional)
    pdesign = None
    if req.pressure_design and req.pressure_design.enabled:
        pdesign, pd_warns = _run_pressure_design(req, fluid, payload["selected"])
        warnings.extend(pd_warns)

    # --- jarak support pada ukuran terpilih (opsional)
    support = None
    if req.support and req.support.enabled:
        support, sup_warns = _run_support(req, fluid, payload["selected"],
                                          pdesign)
        warnings.extend(sup_warns)

    # --- insulasi pada ukuran terpilih (opsional)
    insul = None
    if req.insulation and req.insulation.enabled:
        insul, ins_warns = _run_insulation(req, fluid, payload["selected"])
        warnings.extend(ins_warns)

    payload.update({
        "tag": req.tag,
        "phase": req.phase,
        "fluid": fluid.to_dict(),
        "support": support,
        "insulation": insul,
        "line": {
            "length_m": lp.length_m,
            "elevation_change_m": lp.elevation_m,
            "inclination_deg": lp.inclination_deg,
            "roughness_m": lp.roughness_m,
            "roughness_label": lp.roughness_label,
            "equipment_dp_pa": lp.equipment_dp_pa,
        },
        "mass_flow_kg_s": mass_flow,
        "service": svc.to_dict() if svc else None,
        "npsh": npsh.to_dict() if npsh else None,
        "pressure_design": pdesign,
        "warnings": warnings,
        "unit_system": req.unit_system,
        "basis_note": (
            "Dimensi pipa: ASME B36.10M / B36.19M. Hidraulik: Darcy-Weisbach "
            "dengan Colebrook-White dan K-factor Crane TP-410. Kecepatan "
            "erosional: API RP 14E. Batas kecepatan dan pressure drop adalah "
            "default praktik industri (Ludwig / GPSA) - BUKAN persyaratan "
            "ASME B31.3 - dan harus diverifikasi terhadap piping specification "
            "proyek."
        ),
    })
    return payload


def _least_bad(evaluated: list[dict]) -> int:
    """Pilih kandidat dengan jumlah kegagalan paling sedikit."""
    def score(r: dict) -> tuple[int, int]:
        checks = r.get("verdict", {}).get("checks", [])
        fails = sum(1 for c in checks if c.get("status") == "FAIL")
        warns = sum(1 for c in checks if c.get("status") == "WARN")
        return (fails, warns)
    best = min(range(len(evaluated)), key=lambda i: score(evaluated[i]))
    return best


def _run_npsh(req: SizingRequest, fluid: FluidProps, selected: dict):
    n = req.npsh
    hyd = selected.get("hydraulics", {})
    # Rugi gesekan pada suction line = gesekan pipa + fitting (tanpa elevasi;
    # elevasi masuk sebagai static_head yang diberikan user).
    fric = hyd.get("dp_friction_pa", 0.0) + hyd.get("dp_fittings_pa", 0.0) \
        + hyd.get("dp_equipment_pa", 0.0)

    p_vessel = (U.to_si_pressure(n.vessel_pressure.value, n.vessel_pressure.unit)
                if n.vessel_pressure else fluid.pressure_pa)
    p_vap = (U.to_si_pressure(n.vapor_pressure.value, n.vapor_pressure.unit)
             if n.vapor_pressure else fluid.vapor_pressure_pa)
    if p_vap is None:
        raise SizingError(
            "Perhitungan NPSH membutuhkan tekanan uap. CoolProp tidak dapat "
            "memberikannya untuk fluida/kondisi ini (mungkin di atas suhu "
            "kritis) - masukkan secara manual."
        )
    head = (U.to_si_length(n.static_head.value, n.static_head.unit)
            if n.static_head else 0.0)
    npshr = (U.to_si_length(n.npsh_required.value, n.npsh_required.unit)
             if n.npsh_required else None)

    return CR.npsh_available(
        p_suction_vessel_pa=p_vessel,
        vapor_pressure_pa=p_vap,
        density=fluid.density,
        static_head_m=head,
        friction_loss_pa=fric,
        npsh_required_m=npshr,
    )


def _run_insulation(req: SizingRequest,
                    fluid: FluidProps,
                    selected: dict) -> tuple[dict | None, list[str]]:
    """Rugi panas dan suhu permukaan untuk ukuran yang dipilih sizing."""
    from . import insulation as INS

    ins = req.insulation
    warns: list[str] = []
    pipe = selected.get("pipe") or {}
    od_mm, wall_mm = pipe.get("od_mm"), pipe.get("wall_mm")
    if not od_mm:
        return None, ["Insulasi dilewati: ukuran pipa belum terpilih."]

    if ins.conductivity is not None:
        k_ins, k_basis, t_max = ins.conductivity, "diisi user", None
    else:
        try:
            k_ins, t_max, label = INS.material_k(ins.material or "mineral_wool")
        except INS.InsulationError as exc:
            return None, [str(exc)]
        k_basis = "{} (k = {:.3g} W/m.K, status {})".format(
            label, k_ins, INS.MATERIAL_STATUS)

    thick_m = (U.to_si_length(ins.thickness.value, ins.thickness.unit)
               if ins.thickness else 0.050)
    amb_c = (U.to_si_temperature(ins.ambient_temperature.value,
                                 ins.ambient_temperature.unit) - 273.15
             if ins.ambient_temperature else 25.0)
    touch_c = (U.to_si_temperature(ins.touch_limit.value,
                                   ins.touch_limit.unit) - 273.15
               if ins.touch_limit else INS.DEFAULT_TOUCH_LIMIT_C)
    fluid_c = fluid.temperature_k - 273.15

    try:
        res = INS.solve(
            od_pipe_m=od_mm / 1000.0, insulation_thickness_m=thick_m,
            fluid_temp_c=fluid_c, ambient_temp_c=amb_c, insulation_k=k_ins,
            emissivity=ins.emissivity, wind_m_s=ins.wind_speed or 0.0,
            h_surface_override=ins.h_surface_override,
            pipe_wall_m=(wall_mm or 0.0) / 1000.0,
            touch_limit_c=touch_c)
    except INS.InsulationError as exc:
        return None, ["Insulasi gagal dihitung: {}".format(exc)]

    out = res.to_dict()
    out["k_basis"] = k_basis
    out["thickness_mm"] = thick_m * 1000.0
    if t_max is not None and fluid_c > t_max:
        warns.append(
            "Suhu fluida {:.0f} C melebihi batas pakai bahan insulasi ini "
            "({:.0f} C) - pilih bahan lain.".format(fluid_c, t_max))
    warns.extend(res.warnings)
    return out, warns


def _run_support(req: SizingRequest,
                 fluid: FluidProps,
                 selected: dict,
                 pdesign: dict | None) -> tuple[dict | None, list[str]]:
    """
    Jarak antar support untuk ukuran yang dipilih modul sizing.

    Tegangan izin diambil berurutan: nilai yang diisi user, lalu S dari
    hasil pressure design bila fiturnya aktif. Kalau dua-duanya tidak ada,
    fitur ini tidak bisa dijalankan - menebak tegangan izin akan membuat
    bentang yang dilaporkan tidak berdasar.
    """
    from . import support as SUP

    sp = req.support
    warns: list[str] = []
    pipe = selected.get("pipe") or {}
    od_mm, wall_mm = pipe.get("od_mm"), pipe.get("wall_mm")
    if not od_mm or not wall_mm:
        return None, ["Jarak support dilewati: ukuran pipa belum terpilih."]

    if sp.allowable_stress is not None:
        s_pa = U.to_si_stress(sp.allowable_stress.value,
                              sp.allowable_stress.unit)
        s_basis = "diisi user"
    elif pdesign and pdesign.get("stress_mpa"):
        s_pa = pdesign["stress_mpa"] * 1e6
        s_basis = "S dari pressure design ({})".format(
            pdesign.get("material_label") or pdesign.get("material") or "material")
    else:
        return None, [
            "Jarak support dilewati: tegangan izin tidak diketahui. Isi "
            "allowable_stress, atau aktifkan pemeriksaan pressure design "
            "agar S material bisa dipakai."]

    if sp.use_hydrotest_fill:
        rho_fill, fill_basis = 1000.0, "air uji hidrostatik"
    else:
        rho_fill = fluid.density
        fill_basis = "isi operasi ({})".format(fluid.name)

    defl_m = (U.to_si_length(sp.deflection_limit.value,
                             sp.deflection_limit.unit)
              if sp.deflection_limit
              else SUP.DEFAULT_DEFLECTION_LIMIT_MM / 1000.0)
    e_pa = (U.to_si_stress(sp.youngs_modulus.value, sp.youngs_modulus.unit)
            if sp.youngs_modulus else SUP.STEEL_E_PA)

    try:
        res = SUP.support_spacing(
            od_mm=od_mm, wall_mm=wall_mm, allowable_stress_pa=s_pa,
            fluid_density=rho_fill,
            insulation_kg_per_m=sp.insulation_mass_per_length or 0.0,
            deflection_limit_m=defl_m, beam_case=sp.beam_case,
            youngs_modulus_pa=e_pa)
    except SUP.SupportError as exc:
        return None, ["Jarak support gagal dihitung: {}".format(exc)]

    out = res.to_dict()
    out["stress_basis"] = s_basis
    out["fill_basis"] = fill_basis
    us = U.UNIT_SETS[req.unit_system]
    out["display"] = {
        "units": {"length": us["length"], "stress": us["stress"],
                  "wall": us["wall"]},
        "span": U.from_si_length(res.span_m, us["length"]),
        "span_stress": U.from_si_length(res.span_stress_m, us["length"]),
        "span_deflection": U.from_si_length(res.span_deflection_m, us["length"]),
        "deflection_at_span_mm": res.deflection_at_span_m * 1000.0,
        "stress_at_span": U.from_si_stress(res.stress_at_span_pa, us["stress"]),
        "allowable_stress": U.from_si_stress(s_pa, us["stress"]),
    }
    warns.extend(res.warnings)
    return out, warns


def _run_pressure_design(req: SizingRequest,
                         fluid: FluidProps,
                         selected: dict) -> tuple[dict | None, list[str]]:
    """
    Jalankan pemeriksaan ASME B31.3 pada ukuran yang dipilih modul sizing.

    Import dilakukan di dalam fungsi agar modul thickness hanya dimuat
    bila fitur ini benar-benar dipakai.
    """
    from ..models.schemas import ThicknessRequest
    from . import pressure_design as PDN

    pd = req.pressure_design
    warns: list[str] = []
    pipe = selected.get("pipe") or {}
    if not pipe.get("nps"):
        return None, ["Pemeriksaan B31.3 dilewati: ukuran pipa belum terpilih."]

    p_design = pd.design_pressure
    if p_design is None:
        us = U.UNIT_SETS[req.unit_system]
        p_design = Quantity(
            value=U.from_si_gauge_pressure(
                max(fluid.pressure_pa - 101325.0, 1.0), us["pressure"]),
            unit=us["pressure"],
        )
        warns.append(
            "Tekanan desain B31.3 tidak diisi, sehingga dipakai tekanan "
            "OPERASI line ({:.4g} {}). Ini hampir selalu keliru: tekanan "
            "desain harus mencakup margin di atas operasi (praktik umum "
            "operasi + 10% atau + 1.7-3.5 bar, mana yang lebih besar, atau "
            "mengikuti settingan PSV). Isi tekanan desain secara "
            "eksplisit.".format(p_design.value, p_design.unit)
        )

    t_design = pd.design_temperature
    if t_design is None:
        us = U.UNIT_SETS[req.unit_system]
        t_design = Quantity(
            value=U.from_si_temperature(fluid.temperature_k, us["temperature"]),
            unit=us["temperature"],
        )
        warns.append(
            "Suhu desain B31.3 tidak diisi, sehingga dipakai suhu OPERASI. "
            "Suhu desain umumnya lebih tinggi daripada operasi."
        )

    treq = ThicknessRequest(
        unit_system=req.unit_system,
        tag=req.tag,
        nps=pipe["nps"],
        schedule=pipe["schedule"],
        design_pressure=p_design,
        design_temperature=t_design,
        material=pd.material,
        weld_type=pd.weld_type,
        quality_factor_e=pd.quality_factor_e,
        weld_factor_w=pd.weld_factor_w,
        corrosion_allowance=pd.corrosion_allowance,
        mechanical_allowance=pd.mechanical_allowance,
        mill_tolerance_pct=pd.mill_tolerance_pct,
        min_schedule=pd.min_schedule,
        include_ladder=True,
        hydrotest=True,
    )
    try:
        out = PDN.run(treq)
    except (PDN.PressureDesignError, ValueError) as exc:
        return {"error": str(exc)}, warns

    # Bila schedule hidraulik tidak kuat, sarankan yang paling tipis yang kuat
    if out.get("verdict") == "FAIL" and out.get("ladder"):
        ok = [r for r in out["ladder"] if r["adequate"]]
        if ok:
            out["suggested_schedule"] = ok[0]["schedule"]
            warns.append(
                'Ukuran {} lolos hidraulik tetapi TIDAK memenuhi pressure '
                "design B31.3. Schedule paling tipis yang memenuhi: Sch {}. "
                "Perhatikan schedule yang lebih tebal memperkecil ID, "
                "sehingga hidrauliknya perlu dihitung ulang.".format(
                    pipe.get("label", pipe["nps"]), ok[0]["schedule"])
            )
        else:
            warns.append(
                'Tidak ada schedule pada NPS {}" yang memenuhi pressure '
                "design B31.3 pada kondisi ini.".format(pipe["nps"])
            )
    return out, warns


def _resolve_twophase_inputs(req: SizingRequest):
    """Kembalikan (fluid_ref, dict properti dua-fasa dalam SI)."""
    cfg = req.two_phase
    if cfg is None:
        raise SizingError("Fasa 'twophase' membutuhkan blok two_phase.")

    if cfg.definition == "quality":
        if cfg.vapor_quality is None or not (0.0 < cfg.vapor_quality < 1.0):
            raise SizingError(
                "Mode 'quality' membutuhkan vapor_quality antara 0 dan 1 "
                "(eksklusif). Gunakan mode fasa tunggal untuk x=0 atau x=1."
            )
        if not req.fluid.pressure:
            raise SizingError("Mode 'quality' membutuhkan tekanan fluida.")
        p_pa = U.to_si_pressure(req.fluid.pressure.value, req.fluid.pressure.unit)
        liq, vap, tsat = saturated_phases(req.fluid.name, p_pa)
        m_total = resolve_mass_flow(req.flow, liq.density, liq.molar_mass)
        x = cfg.vapor_quality
        m_gas, m_liq = m_total * x, m_total * (1.0 - x)
        ref = liq
        st_before = cfg.surface_tension_n_per_m
        try:
            from CoolProp.CoolProp import PropsSI
            from .fluid import FLUID_CATALOG
            st = float(PropsSI("I", "P", p_pa, "Q", 0,
                               FLUID_CATALOG.get(req.fluid.name, req.fluid.name)))
            cfg.surface_tension_n_per_m = st
        except Exception as exc:
            # CoolProp tidak selalu punya korelasi tegangan permukaan untuk
            # setiap fluida. Tanpa peringatan ini, hasil diam-diam memakai
            # nilai generik 0.02 N/m (default schemas.py) tanpa user tahu
            # itu bukan properti fluida sebenarnya - padahal regime aliran
            # Beggs & Brill peka terhadap tegangan permukaan.
            liq.warnings.append(
                "Tegangan permukaan {} pada {:.4g} bar-a tidak tersedia di "
                "CoolProp ({}). Dipakai nilai default {:.4g} N/m - bila ini "
                "bukan perkiraan yang wajar untuk fluida Anda, masukkan "
                "surface_tension_n_per_m secara manual.".format(
                    req.fluid.name, p_pa / 1e5, exc, st_before)
            )
        return ref, {
            "m_liquid": m_liq, "m_gas": m_gas,
            "rho_l": liq.density, "rho_g": vap.density,
            "mu_l": liq.viscosity, "mu_g": vap.viscosity,
            "pressure_pa": p_pa, "t_sat_k": tsat,
        }

    # --- dua stream terpisah
    if not (cfg.liquid and cfg.gas and cfg.liquid_flow and cfg.gas_flow):
        raise SizingError(
            "Mode two-phase 'separate' membutuhkan liquid, gas, liquid_flow, "
            "dan gas_flow."
        )
    lprops = resolve_fluid(cfg.liquid, "liquid")
    gprops = resolve_fluid(cfg.gas, "gas")
    m_liq = resolve_mass_flow(cfg.liquid_flow, lprops.density,
                              lprops.molar_mass)
    m_gas = resolve_mass_flow(cfg.gas_flow, gprops.density,
                              gprops.molar_mass)
    if m_liq <= 0 or m_gas <= 0:
        raise SizingError(
            "Kedua fasa harus punya laju > 0. Untuk satu fasa saja, "
            "gunakan mode liquid atau gas."
        )
    return lprops, {
        "m_liquid": m_liq, "m_gas": m_gas,
        "rho_l": lprops.density, "rho_g": gprops.density,
        "mu_l": lprops.viscosity, "mu_g": gprops.viscosity,
        "pressure_pa": gprops.pressure_pa,
    }
