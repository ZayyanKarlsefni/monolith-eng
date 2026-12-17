"""
Orkestrator modul sanitary tube (ASME BPE).

Tanggung jawab: konversi satuan di boundary, resolusi fluida dan service,
pemanggilan engine sanitary.py + hydraulics.py, lalu penyusunan hasil
siap-tampil. Engine-nya sendiri tetap murni SI.
"""
from __future__ import annotations

import math

from . import hydraulics as HY
from . import sanitary as SA
from . import units as U
from ..models.schemas import SanitaryRequest
from .fluid import FluidProps
from .sizing import SizingError, resolve_fluid, resolve_mass_flow, total_k


class SanitaryServiceError(ValueError):
    pass


def _service(req: SanitaryRequest) -> dict:
    s = SA.SANITARY_SERVICES.get(req.service)
    if s is None:
        raise SanitaryServiceError(
            "Service sanitary {!r} tidak dikenal.".format(req.service))
    return s


def _limits(req: SanitaryRequest, svc: dict) -> tuple[float | None, float | None]:
    v_min = req.v_min if req.v_min is not None else svc["v_min"]
    v_max = req.v_max if req.v_max is not None else svc["v_max"]
    if v_min is not None and v_max is not None and v_min > v_max:
        raise SanitaryServiceError(
            "Batas kecepatan minimum ({:.3g} m/s) melebihi maksimum "
            "({:.3g} m/s).".format(v_min, v_max))
    return v_min, v_max


def _roughness_m(req: SanitaryRequest) -> tuple[float, float, str]:
    """
    (ks_m, ra_m, label) dari kelas surface finish.

    Colebrook butuh kekasaran ekivalen sand-grain, bukan Ra mentah dari
    profilometer - lihat catatan KS_OVER_RA di sanitary.py.
    """
    key = req.surface_finish or SA.DEFAULT_FINISH
    finish = SA.SURFACE_FINISHES.get(key)
    if finish is None:
        raise SanitaryServiceError(
            "Kelas surface finish {!r} tidak dikenal.".format(key))
    ra_m = finish["ra_um"] * 1e-6
    ks_m = SA.ks_from_ra(ra_m)
    return ks_m, ra_m, "{} (Ra {:.2f} um -> ks {:.2f} um)".format(
        key, finish["ra_um"], ks_m * 1e6)


def _nps_like(label: str) -> str:
    """Ubah label tube ('1-1/2\"') jadi string ala NPS untuk lookup f_T Crane."""
    return label.replace('"', "").strip()


def _evaluate_tube(tube: SA.Tube,
                   mass_flow: float,
                   fluid: FluidProps,
                   req: SanitaryRequest,
                   roughness_m: float,
                   v_min: float | None,
                   v_max: float | None) -> dict:
    """Hidraulik + verdict kecepatan untuk satu ukuran tube."""
    id_m = tube.id_mm / 1000.0
    length_m = U.to_si_length(req.line.length.value, req.line.length.unit)
    elev_m = (U.to_si_length(req.line.elevation_change.value,
                             req.line.elevation_change.unit)
              if req.line.elevation_change else 0.0)
    dp_eq = (U.to_si_dp(req.line.equipment_dp.value,
                        req.line.equipment_dp.unit)
             if req.line.equipment_dp else 0.0)
    p_in = (U.to_si_pressure(req.fluid.pressure.value, req.fluid.pressure.unit)
            if req.fluid.pressure else 101325.0)

    k_total_val, fit_rows = total_k(req.line.fittings, _nps_like(tube.label),
                                    id_m, 1.0)

    res = HY.solve_liquid(
        id_m=id_m, area_m2=tube.area_m2, mass_flow=mass_flow,
        density=fluid.density, viscosity=fluid.viscosity,
        length_m=length_m, roughness_m=roughness_m, k_total=k_total_val,
        elevation_change_m=elev_m, p_inlet_pa=p_in, dp_equipment_pa=dp_eq)

    v = res.velocity
    checks = []
    status = "PASS"
    if v_max is not None and v > v_max:
        status = "FAIL"
        checks.append(("Kecepatan maksimum", "FAIL",
                       "{:.2f} m/s melebihi batas {:.2f} m/s.".format(v, v_max)))
    elif v_min is not None and v < v_min:
        status = "FAIL"
        checks.append(("Kecepatan minimum", "FAIL",
                       "{:.2f} m/s di bawah batas {:.2f} m/s - risiko "
                       "stagnasi dan CIP tidak efektif.".format(v, v_min)))
    else:
        checks.append(("Kecepatan", "PASS",
                       "{:.2f} m/s dalam rentang.".format(v)))

    if res.reynolds < 4000.0:
        status = "FAIL" if status == "PASS" else status
        checks.append(("Rezim aliran", "FAIL",
                       "Re {:.3g} - aliran tidak turbulen penuh. CIP "
                       "mengandalkan turbulensi.".format(res.reynolds)))
    elif res.reynolds < 1e4:
        if status == "PASS":
            status = "WARN"
        checks.append(("Rezim aliran", "WARN",
                       "Re {:.3g} - turbulen transisi.".format(res.reynolds)))
    else:
        checks.append(("Rezim aliran", "PASS",
                       "Re {:.3g} turbulen.".format(res.reynolds)))

    ks_plus, regime, regime_msg = SA.hydraulic_regime(
        roughness_m, id_m, res.reynolds, res.friction_factor)

    return {
        "tube": tube.to_dict(),
        "velocity": v,
        "reynolds": res.reynolds,
        "friction_factor": res.friction_factor,
        "ks_plus": ks_plus,
        "roughness_regime": regime,
        "roughness_regime_message": regime_msg,
        "dp_total_pa": res.dp_total_pa,
        "dp_friction_pa": res.dp_friction_pa,
        "dp_fittings_pa": res.dp_fittings_pa,
        "dp_static_pa": res.dp_static_pa,
        "dp_equipment_pa": res.dp_equipment_pa,
        "dp_per_100m_pa": res.dp_per_100m_pa,
        "p_outlet_pa": res.p_outlet_pa,
        "k_total": k_total_val,
        "fittings": [f.__dict__ for f in fit_rows],
        # tau_w = (f/8) * rho * v^2 (Darcy f), ukuran aksi mekanis CIP
        "wall_shear_pa": res.friction_factor / 8.0 * fluid.density * v * v,
        "status": status,
        "checks": [{"name": n, "status": s, "message": m} for n, s, m in checks],
    }


def _deadlegs(req: SanitaryRequest,
              chosen: dict) -> tuple[list[dict], list[SA.DeadlegResult]]:
    out: list[dict] = []
    raw: list[SA.DeadlegResult] = []
    line_id_mm = chosen["tube"]["id_mm"]
    re_loop = chosen["reynolds"]
    for dl in req.deadlegs:
        l_m = U.to_si_length(dl.length.value, dl.length.unit)
        if dl.branch_tube:
            branch = SA.tube(dl.branch_tube)
            branch_id_mm = branch.id_mm
            reduced = branch_id_mm < line_id_mm - 1e-9
            branch_label = branch.label
        else:
            branch_id_mm = line_id_mm
            reduced = False
            branch_label = chosen["tube"]["label"]
        r = SA.evaluate_deadleg(
            branch_id_m=branch_id_mm / 1000.0,
            branch_length_m=l_m,
            reynolds_loop=re_loop,
            branch_is_reduced=reduced)
        d = r.to_dict()
        d["name"] = dl.name or "Dead-leg"
        d["branch_tube"] = branch_label
        out.append(d)
        raw.append(r)
    return out, raw


MIN_SLOPE_MM_PER_M = 10.0        # 1% - praktik drainability lazim


def _slope_check(req: SanitaryRequest) -> dict | None:
    if req.slope_mm_per_m is None:
        return None
    s = req.slope_mm_per_m
    if s <= 0:
        status, msg = "FAIL", (
            "Kemiringan {:.1f} mm/m: line datar atau berlawanan tidak bisa "
            "dikosongkan sendiri, menyisakan genangan.".format(s))
    elif s < MIN_SLOPE_MM_PER_M:
        status, msg = "WARN", (
            "Kemiringan {:.1f} mm/m di bawah praktik lazim {:.0f} mm/m "
            "(1%).".format(s, MIN_SLOPE_MM_PER_M))
    else:
        status, msg = "PASS", (
            "Kemiringan {:.1f} mm/m memenuhi praktik drainabilitas.".format(s))
    return {"name": "Drainabilitas (self-draining)", "status": status,
            "message": msg, "value": s, "limit_low": MIN_SLOPE_MM_PER_M,
            "unit": "mm/m"}


def run(req: SanitaryRequest) -> dict:
    svc = _service(req)
    v_min, v_max = _limits(req, svc)
    warnings: list[str] = []

    try:
        fluid = resolve_fluid(req.fluid, "liquid")
    except SizingError as exc:
        raise SanitaryServiceError(str(exc)) from exc
    warnings.extend(fluid.warnings)
    if fluid.compressible:
        raise SanitaryServiceError(
            "Modul sanitary hanya menangani cairan. Untuk gas/uap proses "
            "gunakan tab Pipe Sizing.")

    try:
        mass_flow = resolve_mass_flow(req.flow, fluid.density,
                                      fluid.molar_mass)
    except SizingError as exc:
        raise SanitaryServiceError(str(exc)) from exc
    if mass_flow <= 0:
        raise SanitaryServiceError("Laju aliran harus > 0.")

    roughness_m, ra_m, finish_label = _roughness_m(req)

    if req.custom_tube:
        ct = req.custom_tube
        od_mm = U.to_si_length(ct.od.value, ct.od.unit) * 1000.0
        wall_mm = U.to_si_length(ct.wall.value, ct.wall.unit) * 1000.0
        custom = SA.custom_tube(od_mm, wall_mm, ct.label)
        chosen = _evaluate_tube(custom, mass_flow, fluid, req,
                                roughness_m, v_min, v_max)
        candidates = [chosen]
        warnings.append(
            "Tube kustom dipakai (OD {:.4g} mm, wall {:.4g} mm, ID {:.4g} mm). "
            "Dimensi ini dari Anda, tidak dicek terhadap tabel mana pun.".format(
                custom.od_mm, custom.wall_mm, custom.id_mm))
    else:
        candidates = [_evaluate_tube(t, mass_flow, fluid, req, roughness_m,
                                     v_min, v_max)
                      for t in SA.all_tubes(req.tube_series)]
        if req.mode == "check":
            if not req.tube:
                raise SanitaryServiceError(
                    "Mode 'check' membutuhkan ukuran tube yang dipilih.")
            chosen = next((c for c in candidates
                           if c["tube"]["label"] == req.tube), None)
            if chosen is None:
                raise SanitaryServiceError(
                    "Ukuran tube {!r} tidak ada di seri ini.".format(req.tube))
        else:
            chosen = (next((c for c in candidates if c["status"] == "PASS"), None)
                      or next((c for c in candidates if c["status"] == "WARN"), None))
            if chosen is None:
                raise SanitaryServiceError(
                    "Tidak ada ukuran tube di tabel yang memenuhi batas "
                    "kecepatan {}-{} m/s pada laju ini. Periksa laju alir, "
                    "longgarkan batas service, atau pakai tube kustom.".format(
                        v_min, v_max))

    deadlegs, deadlegs_raw = _deadlegs(req, chosen)
    hold = SA.holdup(
        area_m2=math.pi * (chosen["tube"]["id_mm"] / 1000.0) ** 2 / 4.0,
        length_m=U.to_si_length(req.line.length.value, req.line.length.unit),
        deadlegs=deadlegs_raw,
        volumetric_flow_m3s=mass_flow / fluid.density if fluid.density else None)
    slope = _slope_check(req)
    thermal_status, thermal_msg = SA.thermal_note(
        U.from_si_temperature(
            U.to_si_temperature(req.fluid.temperature.value,
                                req.fluid.temperature.unit), "C")
        if req.fluid.temperature else None)

    overall = chosen["status"]
    if any(d["status"] == "FAIL" for d in deadlegs):
        overall = "FAIL"
    if slope and slope["status"] == "FAIL":
        overall = "FAIL"
    if overall == "PASS":
        if (slope and slope["status"] == "WARN") or thermal_status == "WARN":
            overall = "WARN"

    warnings.append(SA.VELOCITY_CAVEAT)
    tube_status = chosen["tube"].get("status", "indicative")
    if tube_status == "indicative":
        warnings.append(
            "Dimensi tube seri '{}' berstatus 'indicative' - belum "
            "diverifikasi ke teks standar mana pun (semuanya berbayar: ASME "
            "BPE DT-3, ASTM A270, ISO 2037, DIN 11850, BS 4825). Cocokkan ke "
            "salinan standar proyek Anda lalu tandai seri itu 'verified' di "
            "data/sanitary_tubes.json. Untuk seri metrik yang belum ada, "
            "tambahkan sendiri di file itu atau pakai tube kustom.".format(
                chosen["tube"].get("series", "?")))
    if chosen["roughness_regime"] == "smooth":
        warnings.append(
            "Kekasaran: " + chosen["roughness_regime_message"])
    else:
        warnings.append(
            "Kekasaran: " + chosen["roughness_regime_message"]
            + " Konversi Ra->ks memakai faktor {:.3f} yang berstatus '{}' "
              "(dilaporkan Adams dkk. 2012, tidak dapat saya verifikasi "
              "mandiri).".format(SA.KS_OVER_RA, SA.KS_OVER_RA_STATUS))
    if req.line.fittings:
        warnings.append(
            "K-factor fitting memakai Crane TP-410, yang disusun untuk "
            "fitting industri (berulir/flange), bukan fitting higienis "
            "tri-clamp bore-matched yang jauh lebih mulus. Rugi minor di "
            "sini cenderung TERLALU BESAR untuk sistem sanitary.")

    us = U.UNIT_SETS[req.unit_system]

    def disp(c: dict) -> dict:
        return {
            "label": c["tube"]["label"],
            "id_mm": c["tube"]["id_mm"],
            "od_mm": c["tube"]["od_mm"],
            "wall_mm": c["tube"]["wall_mm"],
            "velocity": U.from_si_velocity(c["velocity"], us["velocity"]),
            "reynolds": c["reynolds"],
            "dp_total": U.from_si_dp(c["dp_total_pa"], us["dp"]),
            "dp_per_100m": U.dp_per_length_from_si(
                c["dp_per_100m_pa"] / 100.0, us["dp_per_length"]),
            "wall_shear_pa": c["wall_shear_pa"],
            "status": c["status"],
        }

    return {
        "module": "sanitary",
        "tag": req.tag,
        "unit_system": req.unit_system,
        "service": {"key": req.service, "label": svc["label"],
                    "basis": svc["basis"], "v_min": v_min, "v_max": v_max},
        "fluid": {"name": fluid.name, "density": fluid.density,
                  "viscosity": fluid.viscosity, "phase": fluid.phase},
        "mass_flow_kg_s": mass_flow,
        "surface_finish": finish_label,
        "roughness_ks_m": roughness_m,
        "roughness_ra_m": ra_m,
        "ks_over_ra": SA.KS_OVER_RA,
        "selected": {
            **chosen,
            "display": disp(chosen),
        },
        "comparison": [disp(c) for c in candidates],
        "deadlegs": deadlegs,
        "holdup": hold.to_dict(),
        "slope": slope,
        "thermal": {"status": thermal_status, "message": thermal_msg},
        "overall": overall,
        "tube_table_status": tube_status,
        "tube_series": chosen["tube"].get("series", ""),
        "warnings": warnings,
        "units": {"velocity": us["velocity"], "dp": us["dp"],
                  "dp_per_length": us["dp_per_length"],
                  "diameter": us["diameter"], "temperature": us["temperature"]},
    }
