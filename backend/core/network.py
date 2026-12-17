"""
Hidraulik line multi-segmen.

Sebuah line adalah rangkaian segmen seri dari titik A ke titik B. Tiap
segmen punya diameter, panjang, elevasi, kekasaran, fitting, dan dP
peralatan sendiri.

Cara kerjanya adalah *marching*: tekanan keluar segmen N menjadi tekanan
masuk segmen N+1. Ini penting untuk gas - densitas ikut turun sepanjang
line, dan menghitungnya sebagai satu segmen seragam akan meremehkan
kecepatan di ujung hilir.

Asumsi:
  - Aliran seri, satu jalur. Tidak ada percabangan, tidak ada loop.
  - Laju massa konstan (tidak ada aliran masuk/keluar di tengah).
  - Isotermal: suhu dianggap tetap sepanjang line. Untuk gas, densitas
    tiap segmen diturunkan dari tekanan lokal, rho = P / (Z*R*T/M),
    dengan Z*R*T/M diambil dari kondisi inlet line.

Semua satuan SI.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field

from . import criteria as CR
from . import hydraulics as HY
from . import twophase as TP
from .pipe_data import PipeSize


class NetworkError(ValueError):
    pass


@dataclass
class SegmentSpec:
    """Definisi satu segmen, sudah dalam SI."""
    name: str
    pipe: PipeSize
    length_m: float
    elevation_m: float = 0.0
    roughness_m: float = 4.5e-5
    k_total: float = 0.0
    equipment_dp_pa: float = 0.0
    fitting_details: list = field(default_factory=list)
    roughness_label: str = ""


@dataclass
class SegmentOutcome:
    index: int
    name: str
    pipe: dict
    length_m: float
    elevation_m: float
    k_total: float
    equivalent_length_m: float

    velocity_in: float
    velocity_out: float
    reynolds: float
    friction_factor: float
    flow_regime: str
    density_in: float
    density_out: float

    dp_friction_pa: float
    dp_fittings_pa: float
    dp_static_pa: float
    dp_equipment_pa: float
    dp_total_pa: float
    dp_per_100m_pa: float

    p_in_pa: float
    p_out_pa: float
    cumulative_length_m: float
    cumulative_dp_pa: float
    cumulative_elevation_m: float

    mach_out: float | None = None
    holdup_l: float | None = None
    choked: bool = False
    verdict: str = "N/A"
    checks: list = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class LineOutcome:
    segments: list[SegmentOutcome]
    total_length_m: float
    total_equivalent_length_m: float
    total_elevation_m: float
    dp_friction_pa: float
    dp_fittings_pa: float
    dp_static_pa: float
    dp_equipment_pa: float
    dp_total_pa: float
    p_inlet_pa: float
    p_outlet_pa: float
    mass_flow: float
    velocity_max: float
    velocity_max_segment: str
    governing_segment: str
    overall_verdict: str
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["segments"] = [s.to_dict() for s in self.segments]
        return d


# ------------------------------------------------------------- marching
def solve_line(segments: list[SegmentSpec],
               mass_flow: float,
               p_inlet_pa: float,
               *,
               phase: str,
               density_inlet: float,
               viscosity: float,
               temperature_k: float = 288.15,
               gamma: float | None = None,
               speed_of_sound: float | None = None,
               molar_mass: float | None = None,
               z_factor: float | None = None,
               twophase_data: dict | None = None,
               twophase_config: dict | None = None,
               service_key: str | None = None,
               overrides: CR.CriteriaOverrides | None = None) -> LineOutcome:
    """
    Hitung seluruh line segmen demi segmen.

    phase: "liquid" | "gas" | "steam" | "twophase"
    """
    if not segments:
        raise NetworkError("Line harus punya minimal satu segmen.")
    if mass_flow <= 0:
        raise NetworkError("Laju massa harus > 0.")
    if p_inlet_pa <= 0:
        raise NetworkError("Tekanan inlet harus > 0 (absolut).")

    compressible = phase in ("gas", "steam")
    rt = p_inlet_pa / density_inlet if compressible else None

    p_cur = p_inlet_pa
    cum_len = cum_dp = cum_elev = 0.0
    tot_fric = tot_fit = tot_static = tot_eq = 0.0
    tot_leq = 0.0
    outcomes: list[SegmentOutcome] = []
    line_warnings: list[str] = []
    v_max, v_max_seg = 0.0, ""

    for i, seg in enumerate(segments):
        if seg.length_m < 0:
            raise NetworkError(
                "Panjang segmen {!r} tidak boleh negatif.".format(seg.name))
        if p_cur <= 0:
            line_warnings.append(
                "Tekanan sudah habis sebelum segmen {!r}; segmen sisanya "
                "tidak dihitung.".format(seg.name)
            )
            break

        if phase == "twophase":
            res, extra = _solve_twophase_segment(
                seg, p_cur, twophase_data, twophase_config, p_inlet_pa)
            rho_in = rho_out = res.density_noslip
            v_in = v_out = res.v_mix
            re = res.reynolds_noslip
            f = res.friction_factor_tp
            regime = res.flow_regime
            dp_fric, dp_fit = res.dp_friction_pa, res.dp_fittings_pa
            dp_static = res.dp_static_pa
            dp_eq = seg.equipment_dp_pa
            dp_tot = res.dp_total_pa + dp_eq
            dp_100 = res.dp_per_100m_pa
            mach_out = None
            choked = False
            holdup = res.holdup_l
            warns = list(res.warnings)
            leq = (seg.k_total * seg.pipe.id_m / f) if f > 0 else 0.0
            rho_ero = res.density_noslip
            v_eval = res.v_mix

        elif compressible:
            rho_in = p_cur / rt
            res = HY.solve_gas(
                id_m=seg.pipe.id_m, area_m2=seg.pipe.area_m2,
                mass_flow=mass_flow, density_inlet=rho_in,
                viscosity=viscosity, length_m=seg.length_m,
                roughness_m=seg.roughness_m, p_inlet_pa=p_cur,
                temperature_k=temperature_k, molar_mass=molar_mass,
                z_factor=z_factor, gamma=gamma,
                speed_of_sound=speed_of_sound, k_total=seg.k_total,
                elevation_change_m=seg.elevation_m,
                dp_equipment_pa=seg.equipment_dp_pa,
            )
            rho_out = res.density_outlet or rho_in
            v_in, v_out = res.velocity, res.velocity_outlet or res.velocity
            re, f, regime = res.reynolds, res.friction_factor, res.flow_regime
            dp_fric, dp_fit = res.dp_friction_pa, res.dp_fittings_pa
            dp_static, dp_eq = res.dp_static_pa, res.dp_equipment_pa
            dp_tot, dp_100 = res.dp_total_pa, res.dp_per_100m_pa
            mach_out, holdup = res.mach_outlet, None
            choked = res.choked
            warns = list(res.warnings)
            leq = res.equivalent_length_m
            rho_ero = rho_out
            v_eval = max(v_in, v_out)

        else:
            res = HY.solve_liquid(
                id_m=seg.pipe.id_m, area_m2=seg.pipe.area_m2,
                mass_flow=mass_flow, density=density_inlet,
                viscosity=viscosity, length_m=seg.length_m,
                roughness_m=seg.roughness_m, k_total=seg.k_total,
                elevation_change_m=seg.elevation_m, p_inlet_pa=p_cur,
                dp_equipment_pa=seg.equipment_dp_pa,
            )
            rho_in = rho_out = density_inlet
            v_in = v_out = res.velocity
            re, f, regime = res.reynolds, res.friction_factor, res.flow_regime
            dp_fric, dp_fit = res.dp_friction_pa, res.dp_fittings_pa
            dp_static, dp_eq = res.dp_static_pa, res.dp_equipment_pa
            dp_tot, dp_100 = res.dp_total_pa, res.dp_per_100m_pa
            mach_out, holdup = None, None
            warns = list(res.warnings)
            leq = res.equivalent_length_m
            rho_ero = density_inlet
            v_eval = res.velocity
            choked = False

        p_out = p_cur - dp_tot
        cum_len += seg.length_m
        cum_dp += dp_tot
        cum_elev += seg.elevation_m
        tot_fric += dp_fric
        tot_fit += dp_fit
        tot_static += dp_static
        tot_eq += dp_eq
        tot_leq += leq

        verdict = "N/A"
        checks: list = []
        if service_key:
            v = CR.evaluate(
                service_key=service_key, velocity=v_in,
                dp_per_100m=dp_100, dp_total=dp_tot,
                density_for_erosion=rho_ero, overrides=overrides,
                mach=mach_out, p_outlet=p_out,
                velocity_outlet=v_out if v_out != v_in else None,
            )
            verdict, checks = v.overall, [c.to_dict() for c in v.checks]

        if v_eval > v_max:
            v_max, v_max_seg = v_eval, seg.name

        outcomes.append(SegmentOutcome(
            index=i, name=seg.name, pipe=seg.pipe.to_dict(),
            length_m=seg.length_m, elevation_m=seg.elevation_m,
            k_total=seg.k_total, equivalent_length_m=leq,
            velocity_in=v_in, velocity_out=v_out, reynolds=re,
            friction_factor=f, flow_regime=regime,
            density_in=rho_in, density_out=rho_out,
            dp_friction_pa=dp_fric, dp_fittings_pa=dp_fit,
            dp_static_pa=dp_static, dp_equipment_pa=dp_eq,
            dp_total_pa=dp_tot, dp_per_100m_pa=dp_100,
            p_in_pa=p_cur, p_out_pa=p_out,
            cumulative_length_m=cum_len, cumulative_dp_pa=cum_dp,
            cumulative_elevation_m=cum_elev,
            mach_out=mach_out, holdup_l=holdup, choked=choked,
            verdict=verdict, checks=checks, warnings=warns,
        ))
        p_cur = p_out

    if not outcomes:
        raise NetworkError("Tidak ada segmen yang berhasil dihitung.")

    # segmen penentu: yang FAIL pertama, atau yang gradiennya terbesar
    failed = [o for o in outcomes if o.verdict == "FAIL"]
    if failed:
        governing = failed[0].name
        overall = "FAIL"
    else:
        governing = max(outcomes, key=lambda o: o.dp_per_100m_pa).name
        overall = "WARN" if any(o.verdict == "WARN" for o in outcomes) else (
            "PASS" if any(o.verdict == "PASS" for o in outcomes) else "N/A")

    if p_cur <= 0:
        line_warnings.append(
            "Tekanan keluar line menjadi {:.4g} bar-a. Line tidak dapat "
            "mengalirkan laju ini dari tekanan inlet yang tersedia - "
            "perbesar diameter, kurangi panjang/fitting, atau naikkan "
            "tekanan sumber.".format(p_cur / 1e5)
        )

    return LineOutcome(
        segments=outcomes,
        total_length_m=cum_len,
        total_equivalent_length_m=tot_leq,
        total_elevation_m=cum_elev,
        dp_friction_pa=tot_fric, dp_fittings_pa=tot_fit,
        dp_static_pa=tot_static, dp_equipment_pa=tot_eq,
        dp_total_pa=cum_dp,
        p_inlet_pa=p_inlet_pa, p_outlet_pa=p_cur,
        mass_flow=mass_flow,
        velocity_max=v_max, velocity_max_segment=v_max_seg,
        governing_segment=governing, overall_verdict=overall,
        warnings=line_warnings,
    )


def _solve_twophase_segment(seg: SegmentSpec, p_cur: float,
                            tp_data: dict | None, cfg: dict | None,
                            p_line_in: float):
    """
    Satu segmen dua-fasa. Densitas gas diperbarui mengikuti tekanan lokal
    (isotermal); densitas cairan dianggap tetap.
    """
    if not tp_data:
        raise NetworkError("Fasa two-phase membutuhkan data properti campuran.")
    cfg = cfg or {}
    scale = p_cur / tp_data["pressure_pa"] if tp_data["pressure_pa"] > 0 else 1.0
    rho_g = tp_data["rho_g"] * max(scale, 1e-6)

    common = dict(
        id_m=seg.pipe.id_m, area_m2=seg.pipe.area_m2,
        m_liquid=tp_data["m_liquid"], m_gas=tp_data["m_gas"],
        rho_l=tp_data["rho_l"], rho_g=rho_g,
        mu_l=tp_data["mu_l"], mu_g=tp_data["mu_g"],
        length_m=seg.length_m, roughness_m=seg.roughness_m,
        k_total=seg.k_total, c_factor=cfg.get("c_factor", 100.0),
    )
    corr = cfg.get("correlation", "beggs_brill")
    if corr == "beggs_brill":
        import math
        incl = (math.degrees(math.asin(
            max(-1.0, min(1.0, seg.elevation_m / seg.length_m))))
            if seg.length_m > 0 and abs(seg.elevation_m) > 1e-12 else 0.0)
        res = TP.beggs_brill(
            surface_tension=cfg.get("surface_tension", 0.02),
            inclination_deg=incl, pressure_pa=p_cur,
            payne_correction=cfg.get("payne", True), **common)
    elif corr == "lockhart_martinelli":
        res = TP.lockhart_martinelli(elevation_change_m=seg.elevation_m, **common)
    else:
        res = TP.homogeneous(elevation_change_m=seg.elevation_m, **common)
    return res, None
