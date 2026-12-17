"""
Orkestrator modul PSV: API STD 520 Part I & II dan API STD 521.

Tanggung jawab: konversi satuan, properti fluida pada kondisi relieving,
skenario relief, iterasi backpressure terhadap discharge line, pemeriksaan
3% inlet, lalu penyusunan hasil siap-tampil.

Iterasi backpressure
--------------------
Ada lingkaran sebab-akibat: backpressure mempengaruhi Kb, Kb mempengaruhi
luas yang dibutuhkan, luas menentukan orifice, orifice menentukan kapasitas
rated, dan kapasitas rated menentukan backpressure yang terbentuk di
discharge line. Modul ini menyelesaikannya dengan iterasi berulang sampai
orifice yang terpilih tidak berubah lagi.
"""
from __future__ import annotations

import math

from . import network as NW
from . import relief as RL
from . import relief_twophase as RTP
from . import units as U
from ..models.schemas import ReliefRequest
from .fluid import (
    FluidError, FluidProps, from_coolprop, from_coolprop_saturated,
)
from .line_service import LineServiceError, build_segments
from .sizing import resolve_criteria_overrides, resolve_fluid
from ..models.schemas import CriteriaInput

P_ATM = 101325.0


class ReliefServiceError(ValueError):
    pass


# ---------------------------------------------------- katalog skenario
SCENARIOS: dict[str, dict] = {
    "blocked_outlet": {
        "label": "Blocked outlet",
        "overpressure_pct": 10.0,
        "note": ("Laju relief = laju masuk maksimum ke sistem saat outlet "
                 "tertutup penuh. Perhatikan juga sumber panas yang tetap "
                 "bekerja."),
    },
    "control_valve_failure": {
        "label": "Control valve gagal terbuka",
        "overpressure_pct": 10.0,
        "note": ("Laju relief = kapasitas control valve terbuka penuh pada "
                 "tekanan upstream maksimum, dikurangi aliran keluar normal "
                 "yang masih tersedia."),
    },
    "power_failure": {
        "label": "Kegagalan listrik / utilitas",
        "overpressure_pct": 10.0,
        "note": ("Tinjau efeknya menyeluruh: pompa, kompresor, fan cooler, "
                 "dan reflux berhenti bersamaan."),
    },
    "cooling_failure": {
        "label": "Kegagalan pendinginan / reflux",
        "overpressure_pct": 10.0,
        "note": ("Untuk kolom, laju uap yang harus dilepas mendekati beban "
                 "kondenser yang hilang dibagi panas laten."),
    },
    "tube_rupture": {
        "label": "Tube rupture heat exchanger",
        "overpressure_pct": 10.0,
        "note": ("API 521: aliran melalui dua kali luas penampang tube yang "
                 "putus. Bila rasio tekanan sisi tinggi terhadap rendah "
                 "> 1.5, pertimbangkan aliran tercekik."),
    },
    "thermal_expansion": {
        "label": "Ekspansi termal cairan terkurung",
        "overpressure_pct": 10.0,
        "note": ("Laju relief biasanya sangat kecil; orifice terkecil "
                 "(API 526 D) hampir selalu memadai. Thermal relief valve "
                 "berukuran 3/4\\\" x 1\\\" lazim dipakai."),
    },
    "fire": {
        "label": "Kebakaran luar (external fire)",
        "overpressure_pct": 21.0,
        "requires_fire": True,
        "note": ("API 521: overpressure 21% diizinkan untuk skenario "
                 "kebakaran. Laju relief dihitung dari masukan panas "
                 "kebakaran dibagi panas laten pada kondisi relieving."),
    },
    "custom": {
        "label": "Skenario lain (laju dimasukkan manual)",
        "overpressure_pct": 10.0,
        "note": "Laju relief ditentukan sendiri oleh user.",
    },
}


def list_scenarios() -> list[dict]:
    return [{"key": k, **v} for k, v in SCENARIOS.items()]


# --------------------------------------------------------- kondisi relief
def _relieving_pressure(set_gauge_pa: float, overpressure_pct: float) -> float:
    """P1 absolut = set(gauge) * (1 + OP%) + atmosfer."""
    return set_gauge_pa * (1.0 + overpressure_pct / 100.0) + P_ATM


def _fluid_at_relieving(req: ReliefRequest, p1_pa: float) -> FluidProps:
    """
    Properti fluida pada kondisi RELIEVING, bukan kondisi operasi.

    Bila user memberi suhu relieving, dipakai suhu itu. Bila tidak dan
    fluidanya menguap (fire / blocked outlet pada cairan mendidih),
    dipakai suhu saturasi pada P1.
    """
    spec = req.fluid.model_copy(deep=True)
    spec.pressure = None
    if req.relieving_temperature is not None:
        t_k = U.to_si_temperature(req.relieving_temperature.value,
                                  req.relieving_temperature.unit)
    elif req.use_saturation_temperature and spec.source == "coolprop":
        # Ambil properti langsung di garis saturasi. Memakai pasangan (P, T)
        # di titik ini akan gagal, karena tepat di garis saturasi CoolProp
        # tidak bisa membedakan fasa.
        try:
            props = from_coolprop_saturated(
                spec.name, p1_pa, quality=0 if req.phase == "liquid" else 1)
        except FluidError as exc:
            raise ReliefServiceError(str(exc)) from exc
        if spec.density:
            props.density = U.to_si_density(spec.density.value,
                                            spec.density.unit)
            props.source = "CoolProp (saturasi) + override manual"
        if spec.viscosity:
            props.viscosity = U.to_si_viscosity(spec.viscosity.value,
                                                spec.viscosity.unit)
            props.source = "CoolProp (saturasi) + override manual"
        return props
    elif spec.temperature is not None:
        t_k = U.to_si_temperature(spec.temperature.value, spec.temperature.unit)
    else:
        raise ReliefServiceError(
            "Suhu relieving wajib diisi (atau aktifkan pemakaian suhu "
            "saturasi pada tekanan relieving).")

    from ..models.schemas import Quantity
    spec.pressure = Quantity(value=p1_pa, unit="Pa")
    spec.temperature = Quantity(value=t_k, unit="K")
    hint = "liquid" if req.phase == "liquid" else "gas"
    return resolve_fluid(spec, hint)


def _latent_heat(name: str, p1_pa: float) -> float:
    from CoolProp.CoolProp import PropsSI
    from .fluid import FLUID_CATALOG
    cp_name = FLUID_CATALOG.get(name, name)
    try:
        h_l = float(PropsSI("H", "P", p1_pa, "Q", 0, cp_name))
        h_v = float(PropsSI("H", "P", p1_pa, "Q", 1, cp_name))
    except Exception as exc:
        raise ReliefServiceError(
            "Panas laten {} pada {:.4g} bar-a tidak tersedia: {}. Masukkan "
            "panas laten secara manual.".format(name, p1_pa / 1e5, exc)) from exc
    return h_v - h_l


# ------------------------------------------------ discharge backpressure
def _discharge_backpressure(specs: list[NW.SegmentSpec],
                            mass_flow: float,
                            p_header_pa: float,
                            fluid: FluidProps,
                            p1_pa: float) -> tuple[float, NW.LineOutcome | None,
                                                   list[str]]:
    """
    Cari tekanan di outlet valve (built-up backpressure) untuk laju relief
    tertentu.

    Bukan sekadar mencocokkan tekanan keluar dengan tekanan header. Pada
    laju relief, discharge line sering TERCEKIK, dan di kondisi tercekik
    tekanan keluar pipa terkunci di nilai choke - tidak lagi bergantung
    pada tekanan di outlet valve. Mencocokkan tekanan keluar akan buntu di
    sana dan menghasilkan backpressure nol yang keliru.

    Yang dicari karena itu adalah tekanan outlet valve TERKECIL yang masih
    layak, dengan syarat kelayakan:
        (a) tidak ada segmen yang tercekik, dan
        (b) tekanan keluar line >= tekanan header.
    Kelayakan bersifat monoton terhadap tekanan outlet valve (tekanan lebih
    tinggi -> densitas lebih besar -> kecepatan lebih rendah), sehingga bisa
    diselesaikan dengan bisection.
    """
    warns: list[str] = []
    if not specs:
        return p_header_pa, None, warns

    rt = p1_pa / fluid.density if fluid.density > 0 else None

    def march(p_vo: float) -> NW.LineOutcome:
        rho = p_vo / rt if rt else fluid.density
        return NW.solve_line(
            specs, mass_flow, p_vo, phase="gas",
            density_inlet=rho, viscosity=fluid.viscosity,
            temperature_k=fluid.temperature_k, gamma=fluid.gamma,
            speed_of_sound=fluid.speed_of_sound,
            molar_mass=fluid.molar_mass, z_factor=fluid.z_factor)

    def feasible(p_vo: float):
        try:
            out = march(p_vo)
        except (NW.NetworkError, ValueError):
            return False, None
        if any(sg.choked for sg in out.segments):
            return False, out
        if out.p_outlet_pa < p_header_pa:
            return False, out
        return True, out

    lo = p_header_pa
    hi = max(p1_pa, p_header_pa * 1.001)

    ok_lo, out_lo = feasible(lo)
    if ok_lo:
        # Line sangat lapang: tekanan header sendiri sudah cukup, tidak ada
        # built-up backpressure yang berarti.
        return lo, out_lo, warns

    ok_hi, out_hi = feasible(hi)
    if not ok_hi:
        warns.append(
            "Discharge line tidak mampu melewatkan laju relief bahkan dengan "
            "tekanan di outlet valve setara tekanan relieving - aliran "
            "tercekik di sepanjang rentang. Perbesar discharge line; "
            "backpressure yang dilaporkan adalah batas bawah, bukan nilai "
            "sebenarnya.")
        return hi, out_hi, warns

    out = out_hi
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        ok, o = feasible(mid)
        if ok:
            hi, out = mid, o
        else:
            lo = mid
        if hi - lo < max(1.0, p_header_pa * 1e-9):
            break
    return hi, out, warns


# ----------------------------------------------------------------- utama
def run(req: ReliefRequest) -> dict:
    if req.phase == "twophase":
        return _run_twophase(req)

    warnings: list[str] = []
    us = U.UNIT_SETS[req.unit_system]

    scen = SCENARIOS.get(req.scenario)
    if scen is None:
        raise ReliefServiceError(
            "Skenario {!r} tidak dikenal. Lihat /api/psv/scenarios.".format(
                req.scenario))

    op_pct = (req.overpressure_pct if req.overpressure_pct is not None
              else scen["overpressure_pct"])
    p_set_g = U.to_si_gauge_pressure(req.set_pressure.value,
                                     req.set_pressure.unit)
    if p_set_g <= 0:
        raise ReliefServiceError(
            "Set pressure gauge harus > 0. Untuk relief vakum, gunakan "
            "vacuum relief valve - belum ada di modul ini.")
    p1 = _relieving_pressure(p_set_g, op_pct)

    p_super_g = (U.to_si_gauge_pressure(req.superimposed_backpressure.value,
                                        req.superimposed_backpressure.unit)
                 if req.superimposed_backpressure else 0.0)
    if p_super_g < 0:
        raise ReliefServiceError("Superimposed backpressure tidak boleh negatif.")

    fluid = _fluid_at_relieving(req, p1)
    warnings.extend(fluid.warnings)

    # ------------------------------------------------ laju relief
    fire_info = None
    if scen.get("requires_fire"):
        if req.fire is None:
            raise ReliefServiceError(
                "Skenario kebakaran membutuhkan data luas basah (wetted area).")
        area_ws = _area_to_m2(req.fire.wetted_area)
        f_env = (req.fire.environment_factor
                 if req.fire.environment_factor is not None
                 else RL.FIRE_ENV_FACTORS.get(req.fire.environment, 1.0))
        q_fire, basis = RL.fire_heat_input(area_ws, f_env,
                                           req.fire.adequate_drainage)
        if req.fire.latent_heat_j_per_kg:
            lat = req.fire.latent_heat_j_per_kg
            lat_src = "input manual"
        else:
            lat = _latent_heat(req.fluid.name, p1)
            lat_src = "CoolProp pada tekanan relieving"
        mass_flow = RL.fire_vapour_rate(q_fire, lat)
        fire_info = {
            "wetted_area_m2": area_ws,
            "environment": req.fire.environment,
            "environment_label": RL.FIRE_ENV_LABELS.get(
                req.fire.environment, req.fire.environment),
            "environment_factor": f_env,
            "adequate_drainage": req.fire.adequate_drainage,
            "heat_input_w": q_fire,
            "latent_heat_j_per_kg": lat,
            "latent_heat_source": lat_src,
            "basis": basis,
        }
        if req.phase == "liquid":
            warnings.append(
                "Skenario kebakaran menghasilkan UAP, tetapi fasa dipilih "
                "'liquid'. Sizing kebakaran hampir selalu memakai fasa uap.")
    else:
        if req.required_flow is None:
            raise ReliefServiceError(
                "Laju relief wajib diisi untuk skenario ini.")
        from .sizing import resolve_mass_flow
        mass_flow = resolve_mass_flow(req.required_flow, fluid.density,
                                      fluid.molar_mass)
    if mass_flow <= 0:
        raise ReliefServiceError("Laju relief harus > 0.")

    # ------------------------------------------------ faktor tetap
    kd = req.kd if req.kd is not None else RL.KD_DEFAULTS[
        "liquid" if req.phase == "liquid" else "vapour"]
    kc = 0.9 if req.rupture_disc else 1.0
    if req.rupture_disc:
        warnings.append(
            "Kombinasi rupture disc + PSV: Kc = 0.9 dipakai. Kombinasi ini "
            "harus bersertifikat; bila tidak, API 520 meminta Kc = 0.9 dan "
            "ruang antara disc dan valve wajib dilengkapi indikator tekanan.")

    # ----------------------------- segmen inlet & discharge (opsional)
    ov = resolve_criteria_overrides(CriteriaInput())
    inlet_specs = []
    disch_specs = []
    if req.inlet_line:
        inlet_specs = build_segments(
            req.inlet_line, unit_system=req.unit_system,
            selection=req.selection, mass_flow=mass_flow,
            density=fluid.density, viscosity=fluid.viscosity,
            service_key="psv_inlet", overrides=ov,
            compressible=(req.phase != "liquid"), p_ref_pa=p1,
            warnings=warnings, prefix="Inlet")
    if req.discharge_line:
        disch_specs = build_segments(
            req.discharge_line, unit_system=req.unit_system,
            selection=req.selection, mass_flow=mass_flow,
            density=fluid.density, viscosity=fluid.viscosity,
            service_key="flare_header", overrides=ov,
            compressible=True, p_ref_pa=max(p_super_g + P_ATM, P_ATM),
            warnings=warnings, prefix="Discharge")

    # ------------------------------- iterasi backpressure <-> orifice
    built_up = 0.0
    result = None
    disch_line = None
    last_orifice = None
    iterations = []
    for it in range(8):
        p2_abs = p_super_g + built_up + P_ATM
        bp_pct = (p_super_g + built_up) / p_set_g * 100.0
        result = _size_once(req, fluid, mass_flow, p1, p2_abs, bp_pct,
                            kd, kc, scen)
        if not disch_specs or result.orifice is None:
            break
        rated = result.rated_flow_kg_s or mass_flow
        p_vo, disch_line, dwarn = _discharge_backpressure(
            disch_specs, rated, p_super_g + P_ATM, fluid, p1)
        for w in dwarn:
            if w not in warnings:
                warnings.append(w)
        built_up = max(p_vo - (p_super_g + P_ATM), 0.0)
        iterations.append({
            "iteration": it + 1, "orifice": result.orifice,
            "built_up_pa": built_up,
            "backpressure_pct": (p_super_g + built_up) / p_set_g * 100.0,
        })
        if result.orifice == last_orifice:
            break
        last_orifice = result.orifice
    else:
        warnings.append(
            "Iterasi backpressure tidak menyatu pada satu orifice setelah 8 "
            "putaran - hasil di bawah adalah putaran terakhir.")

    if disch_specs and result is not None and result.orifice is not None:
        # `result` di titik loop berhenti dihitung dengan `built_up` dari
        # SEBELUM update terakhir (built_up masih diperbarui sekali lagi
        # setelah result dihitung, sebelum break dicek) - sehingga kb dan
        # backpressure_pct di dalam `result` bisa tertinggal satu langkah
        # di belakang built_up_backpressure_pa yang dilaporkan dan yang
        # dipakai backpressure_check() untuk verdict. Hitung ulang sekali
        # lagi dengan built_up FINAL supaya semuanya konsisten.
        p2_final = p_super_g + built_up + P_ATM
        bp_pct_final = (p_super_g + built_up) / p_set_g * 100.0
        result = _size_once(req, fluid, mass_flow, p1, p2_final, bp_pct_final,
                            kd, kc, scen)

    # ------------------------------------------------ pemeriksaan sistem
    checks: list[dict] = []
    inlet_line = None
    if inlet_specs:
        rated = result.rated_flow_kg_s or mass_flow
        try:
            if req.phase == "liquid":
                inlet_line = NW.solve_line(
                    inlet_specs, rated, p1, phase="liquid",
                    density_inlet=fluid.density, viscosity=fluid.viscosity)
            else:
                inlet_line = NW.solve_line(
                    inlet_specs, rated, p1, phase="gas",
                    density_inlet=fluid.density, viscosity=fluid.viscosity,
                    temperature_k=fluid.temperature_k, gamma=fluid.gamma,
                    speed_of_sound=fluid.speed_of_sound,
                    molar_mass=fluid.molar_mass, z_factor=fluid.z_factor)
            dp_in = (inlet_line.dp_friction_pa + inlet_line.dp_fittings_pa
                     + inlet_line.dp_equipment_pa)
            checks.append(RL.inlet_loss_check(dp_in, p_set_g, req.valve_type,
                                              req.inlet_loss_limit_pct))
        except (NW.NetworkError, ValueError) as exc:
            warnings.append("Perhitungan inlet line gagal: {}".format(exc))

    if p_set_g > 0:
        checks.append(RL.backpressure_check(built_up, p_super_g, p_set_g,
                                            req.valve_type))

    if disch_line:
        mach = max((s.mach_out or 0.0) for s in disch_line.segments)
        limit = 0.5
        st = "PASS" if mach <= limit else ("WARN" if mach <= 0.7 else "FAIL")
        checks.append({
            "name": "Mach discharge / flare header (API STD 521)",
            "status": st, "value_pct": mach * 100.0, "limit_pct": limit * 100.0,
            "message": ("Mach maksimum {:.3f} di discharge line. API STD 521 "
                        "membatasi 0.5 untuk header flare (0.7 dapat "
                        "diterima untuk kondisi lepas sesaat) demi mencegah "
                        "getaran akustik.".format(mach)),
        })

    if result.orifice is None:
        checks.append({
            "name": "Pemilihan orifice", "status": "FAIL", "value_pct": None,
            "limit_pct": None,
            "message": ("Luas yang dibutuhkan {:.0f} mm2 melebihi orifice "
                        "terbesar API 526 (T = 16774 mm2). Perlu beberapa "
                        "valve paralel, atau valve khusus di luar API 526."
                        .format(result.area_required_mm2)),
        })

    overall = "FAIL" if any(c["status"] == "FAIL" for c in checks) else (
        "WARN" if any(c["status"] == "WARN" for c in checks) else "PASS")

    warnings.extend(result.warnings)
    if op_pct != scen["overpressure_pct"]:
        warnings.append(
            "Overpressure {:.0f}% dipakai, berbeda dari nilai lazim {:.0f}% "
            "untuk skenario ini.".format(op_pct, scen["overpressure_pct"]))

    return {
        "tag": req.tag,
        "unit_system": req.unit_system,
        "scenario": {"key": req.scenario, **scen},
        "overpressure_pct": op_pct,
        "set_pressure_gauge_pa": p_set_g,
        "relieving_pressure_pa": p1,
        "superimposed_backpressure_pa": p_super_g,
        "built_up_backpressure_pa": built_up,
        "fluid": fluid.to_dict(),
        "fire": fire_info,
        "sizing": result.to_dict(),
        "orifice_ladder": RL.orifice_ladder(result.area_required_mm2),
        "inlet_line": inlet_line.to_dict() if inlet_line else None,
        "discharge_line": disch_line.to_dict() if disch_line else None,
        "iterations": iterations,
        "checks": checks,
        "overall": overall,
        "warnings": warnings,
        "display": _display(req, result, p_set_g, p1, p_super_g, built_up,
                            mass_flow, fire_info),
        "basis_note": (
            "Luas orifice dihitung dari fisika nozzle (API STD 520 Part I), "
            "dengan Z dan k dari properti fluida sebenarnya pada kondisi "
            "relieving. Koefisien C API dihitung ulang sebagai pemeriksaan "
            "silang. Orifice dipilih dari daftar standar API STD 526. "
            "Aturan 3% inlet mengikuti API STD 520 Part II dan dievaluasi "
            "pada kapasitas RATED valve, bukan laju yang dibutuhkan. "
            "Batas Mach header flare mengikuti API STD 521. "
            "Kapasitas yang mengikat tetap kapasitas bersertifikat vendor."
        ),
    }


def _run_twophase(req: ReliefRequest) -> dict:
    """
    PSV dua-fasa/flashing via HEM numerik - lihat relief_twophase.py untuk
    penjelasan lengkap kenapa metode omega Leung/DIERS tidak dipakai, dan
    kenapa HEM murni adalah baseline yang AMAN (bukan berbahaya) untuk
    sizing luas orifice.

    Cakupannya sengaja lebih sempit daripada _run_twophase's vapour/liquid
    counterpart: tidak ada iterasi backpressure terhadap discharge line,
    dan skenario kebakaran belum didukung (fire case dua-fasa perlu
    perlakuan khusus - lihat error di bawah).
    """
    warnings: list[str] = []
    us = U.UNIT_SETS[req.unit_system]

    scen = SCENARIOS.get(req.scenario)
    if scen is None:
        raise ReliefServiceError(
            "Skenario {!r} tidak dikenal. Lihat /api/psv/scenarios.".format(
                req.scenario))
    if scen.get("requires_fire"):
        raise ReliefServiceError(
            "Skenario kebakaran untuk fasa 'twophase' belum didukung. "
            "Skenario fire mengasumsikan boil-off UAP JENUH (quality=1) - "
            "hitung laju uapnya dengan phase='vapour', atau bila memang "
            "perlu me-relief campuran, hitung laju massa relief secara "
            "manual lalu masukkan lewat required_flow dengan skenario "
            "'custom'."
        )
    if req.fluid.source != "coolprop":
        raise ReliefServiceError(
            "Sizing dua-fasa membutuhkan properti di sepanjang lintasan "
            "tekanan (bukan satu titik), sehingga mode fluida manual "
            "tidak didukung - pilih fluida dari CoolProp."
        )
    if req.discharge_line:
        warnings.append(
            "discharge_line diisi tetapi TIDAK diproses untuk fasa "
            "twophase - iterasi backpressure dari discharge line belum "
            "didukung di sini (lihat docstring relief_twophase.py). "
            "Backpressure dianggap tetap dari superimposed_backpressure "
            "saja."
        )
    if req.inlet_line:
        warnings.append(
            "inlet_line diisi tetapi TIDAK diproses untuk fasa twophase - "
            "aturan 3% API 520 Part II belum dihitung untuk service ini."
        )

    op_pct = (req.overpressure_pct if req.overpressure_pct is not None
              else scen["overpressure_pct"])
    p_set_g = U.to_si_gauge_pressure(req.set_pressure.value,
                                     req.set_pressure.unit)
    if p_set_g <= 0:
        raise ReliefServiceError("Set pressure gauge harus > 0.")
    p1 = _relieving_pressure(p_set_g, op_pct)

    p_super_g = (U.to_si_gauge_pressure(req.superimposed_backpressure.value,
                                        req.superimposed_backpressure.unit)
                 if req.superimposed_backpressure else 0.0)
    if p_super_g < 0:
        raise ReliefServiceError("Superimposed backpressure tidak boleh negatif.")
    p2 = p_super_g + P_ATM

    if req.required_flow is None:
        raise ReliefServiceError(
            "Laju relief wajib diisi untuk fasa twophase (skenario "
            "kebakaran belum didukung)."
        )

    t1_k = (U.to_si_temperature(req.relieving_temperature.value,
                                req.relieving_temperature.unit)
            if req.relieving_temperature else None)
    quality = req.inlet_quality
    if quality is None and t1_k is None and req.use_saturation_temperature:
        quality = 0.0
    if quality is None and t1_k is None:
        raise ReliefServiceError(
            "Isi salah satu: relieving_temperature (cairan subcooled/"
            "saturated), inlet_quality (campuran jenuh), atau aktifkan "
            "use_saturation_temperature."
        )

    # laju massa - resolve_mass_flow butuh densitas & MW; untuk twophase
    # ambil sekadar sebagai basis konversi volumetrik->massa bila user
    # memberi laju dalam basis volumetrik (jarang, tapi didukung).
    from .sizing import resolve_mass_flow
    from CoolProp.CoolProp import PropsSI
    from .fluid import FLUID_CATALOG
    cp_name = FLUID_CATALOG.get(req.fluid.name, req.fluid.name)
    try:
        rho_ref = float(PropsSI("D", "P", p1, "Q", quality if quality is not None else 0.0,
                                cp_name))
        mm_ref = float(PropsSI("M", cp_name))
    except Exception:
        rho_ref, mm_ref = 1.0, None
    mass_flow = resolve_mass_flow(req.required_flow, rho_ref, mm_ref)
    if mass_flow <= 0:
        raise ReliefServiceError("Laju relief harus > 0.")

    kd = req.kd if req.kd is not None else RTP.KD_DEFAULT_TWOPHASE

    try:
        result = RTP.size_twophase(
            req.fluid.name, mass_flow, p1, p2, t1_k=t1_k, quality=quality,
            kd=kd, allowed_orifices=req.allowed_orifices,
            n_points=max(req.hem_points, 20))
    except RTP.TwoPhaseReliefError as exc:
        raise ReliefServiceError(str(exc)) from exc
    warnings.extend(result.warnings)

    checks: list[dict] = []
    if p_set_g > 0:
        checks.append(RL.backpressure_check(0.0, p_super_g, p_set_g,
                                            req.valve_type))
    if result.orifice is None:
        checks.append({
            "name": "Pemilihan orifice", "status": "FAIL", "value_pct": None,
            "limit_pct": None,
            "message": ("Luas yang dibutuhkan {:.0f} mm2 melebihi orifice "
                        "terbesar API 526 (T = 16774 mm2). Perlu beberapa "
                        "valve paralel.".format(result.area_required_mm2)),
        })
    if not result.hem.choked:
        checks.append({
            "name": "Status aliran", "status": "WARN", "value_pct": None,
            "limit_pct": None,
            "message": ("Aliran tidak tercekik pada backpressure yang "
                        "diberikan - hasil valid untuk kondisi ini saja, "
                        "bukan kapasitas maksimum mutlak valve."),
        })

    overall = "FAIL" if any(c["status"] == "FAIL" for c in checks) else (
        "WARN" if any(c["status"] == "WARN" for c in checks) else "PASS")

    pu = "bara" if req.unit_system == "SI" else "psia"
    mu = us["mass_flow"]
    area_u = "mm2" if req.unit_system == "SI" else "in2"

    def area_disp(x):
        return None if x is None else (x if req.unit_system == "SI" else x / 645.16)

    display = {
        "units": {"pressure": us["pressure"], "pressure_abs": pu,
                  "mass_flow": mu, "area": area_u},
        "set_pressure": U.from_si_gauge_pressure(p_set_g, us["pressure"]),
        "relieving_pressure": U.from_si_pressure(p1, pu),
        "backpressure": U.from_si_pressure(p2, pu),
        "required_flow": U.from_si_mass_flow(mass_flow, mu),
        "rated_flow": (U.from_si_mass_flow(result.rated_flow_kg_s, mu)
                      if result.rated_flow_kg_s else None),
        "area_required": area_disp(result.area_required_mm2),
        "orifice_area": area_disp(result.orifice_area_mm2),
        "inlet_temperature_c": result.t1_k - 273.15,
        "choke_pressure": U.from_si_pressure(result.hem.choke_pressure_pa, pu),
    }

    return {
        "tag": req.tag,
        "unit_system": req.unit_system,
        "phase": "twophase",
        "scenario": {"key": req.scenario, **scen},
        "overpressure_pct": op_pct,
        "set_pressure_gauge_pa": p_set_g,
        "relieving_pressure_pa": p1,
        "superimposed_backpressure_pa": p_super_g,
        "built_up_backpressure_pa": 0.0,
        "sizing": result.to_dict(),
        "orifice_ladder": RL.orifice_ladder(result.area_required_mm2),
        "inlet_line": None,
        "discharge_line": None,
        "iterations": [],
        "checks": checks,
        "overall": overall,
        "warnings": warnings,
        "display": display,
        "basis_note": (
            "Fasa dua-fasa/flashing: luas orifice dihitung dari Homogeneous "
            "Equilibrium Model (HEM) MURNI, diselesaikan NUMERIK sepanjang "
            "lintasan isentropik dari properti CoolProp sesungguhnya - "
            "bukan metode omega Leung/DIERS (sumber primernya tidak dapat "
            "diverifikasi dari akses terbuka). HEM murni meremehkan fluks "
            "massa kritis dekat saturasi (efek non-equilibrium), yang "
            "untuk SIZING LUAS berarti hasil ini cenderung memberi valve "
            "SEDIKIT LEBIH BESAR daripada yang sebenarnya perlu - "
            "konservatif untuk soal kapasitas, dengan kemungkinan risiko "
            "chatter akibat oversizing yang perlu diperiksa terpisah. "
            "Verifikasi ke software bersertifikat (SuperChems, Visual "
            "Flare, dll) untuk pembelian valve final."
        ),
    }


def _area_to_m2(q) -> float:
    """Luas basah: terima m2 atau ft2."""
    unit = (q.unit or "m2").strip().lower()
    if unit in ("m2", "m^2", "sqm"):
        return q.value
    if unit in ("ft2", "ft^2", "sqft"):
        return q.value * 0.09290304
    raise ReliefServiceError(
        "Satuan luas {!r} tidak dikenal. Pakai m2 atau ft2.".format(q.unit))


def _size_once(req: ReliefRequest, fluid: FluidProps, mass_flow: float,
               p1: float, p2: float, bp_pct: float, kd: float,
               kc: float, scen: dict) -> RL.ReliefResult:
    """Satu putaran sizing pada backpressure tertentu."""
    notes: list[str] = []
    warns: list[str] = []

    if req.phase == "liquid":
        kb = 1.0
        kw, kw_note, kw_warn = RL.backpressure_factor_liquid(
            req.valve_type, bp_pct)
        notes.append(kw_note)
        warns.extend(kw_warn)
        q = mass_flow / fluid.density
        area_m2, kv, re = RL.area_liquid(q, p1, p2, fluid.density,
                                         fluid.viscosity, kd, kw, kc)
        notes.append("Kd = {:.3f}{}".format(
            kd, " (nilai praperkiraan API 520 untuk cairan tanpa sertifikat)"
            if abs(kd - 0.65) < 1e-9 else ""))
        if kv < 0.98:
            notes.append(
                "Kv = {:.4f} pada Re nozzle {:.0f} - viskositas menurunkan "
                "kapasitas secara nyata.".format(kv, re))
        area_mm2 = area_m2 * 1e6
        letter, o_area = RL.select_orifice(area_mm2, req.allowed_orifices)
        rated = None
        util = None
        if o_area:
            rated_q = RL.liquid_capacity(o_area / 1e6, p1, p2, fluid.density,
                                         kd, kw, kc, kv)
            rated = rated_q * fluid.density
            util = area_mm2 / o_area * 100.0
        return RL.ReliefResult(
            phase="liquid", scenario=req.scenario,
            required_flow_kg_s=mass_flow, relieving_pressure_pa=p1,
            relieving_temperature_k=fluid.temperature_k,
            backpressure_pa=p2, backpressure_pct=bp_pct,
            area_required_mm2=area_mm2, mass_flux_kg_s_m2=None,
            flow_regime="liquid", critical_pressure_ratio=None,
            pressure_ratio=p2 / p1,
            kd=kd, kb=kb, kw=kw, kc=kc, kv=kv, api_c=None,
            orifice=letter, orifice_area_mm2=o_area,
            orifice_typical_size=RL.API526_TYPICAL_SIZES.get(letter or ""),
            rated_flow_kg_s=rated, utilisation_pct=util,
            method="API STD 520 Part I, cairan: A = Q/(Kd*Kw*Kc*Kv*sqrt(2*dP/rho))",
            factor_notes=notes, warnings=warns)

    # ---- gas / uap / steam
    kw = 1.0
    kb, kb_note, kb_warn = RL.backpressure_factor_vapour(req.valve_type, bp_pct)
    notes.append(kb_note)
    warns.extend(kb_warn)

    k = req.gamma if req.gamma is not None else fluid.gamma
    if k is None:
        raise ReliefServiceError(
            "Rasio panas jenis k tidak tersedia untuk fluida ini - masukkan "
            "secara manual.")
    z = req.z_factor if req.z_factor is not None else (fluid.z_factor or 1.0)
    mm = req.molar_mass_kg_per_kmol / 1000.0 if req.molar_mass_kg_per_kmol \
        else fluid.molar_mass
    if not mm:
        raise ReliefServiceError(
            "Massa molar tidak tersedia - masukkan secara manual.")

    area_m2, flux, regime, r_crit, r = RL.area_vapour(
        mass_flow, p1, p2, fluid.temperature_k, mm, k, z, kd, kb, kc)
    area_mm2 = area_m2 * 1e6
    c_api = RL.api_c_coefficient(k)
    notes.append("Kd = {:.3f}, k = {:.4f}, Z = {:.4f}, M = {:.3f} kg/kmol"
                 .format(kd, k, z, mm * 1000))
    notes.append("Koefisien C ekuivalen API = {:.1f} (pemeriksaan silang)"
                 .format(c_api))
    if regime == "subcritical":
        warns.append(
            "Aliran TIDAK tercekik (P2/P1 = {:.4f} > rasio kritis {:.4f}). "
            "Backpressure cukup tinggi untuk membatasi aliran - luas yang "
            "dibutuhkan menjadi lebih besar."
            .format(r, r_crit))

    letter, o_area = RL.select_orifice(area_mm2, req.allowed_orifices)
    rated = util = None
    if o_area:
        rated = RL.vapour_capacity(o_area / 1e6, p1, p2, fluid.temperature_k,
                                   mm, k, z, kd, kb, kc)
        util = area_mm2 / o_area * 100.0

    return RL.ReliefResult(
        phase="vapour", scenario=req.scenario,
        required_flow_kg_s=mass_flow, relieving_pressure_pa=p1,
        relieving_temperature_k=fluid.temperature_k,
        backpressure_pa=p2, backpressure_pct=bp_pct,
        area_required_mm2=area_mm2, mass_flux_kg_s_m2=flux,
        flow_regime=regime, critical_pressure_ratio=r_crit, pressure_ratio=r,
        kd=kd, kb=kb, kw=kw, kc=kc, kv=1.0, api_c=c_api,
        orifice=letter, orifice_area_mm2=o_area,
        orifice_typical_size=RL.API526_TYPICAL_SIZES.get(letter or ""),
        rated_flow_kg_s=rated, utilisation_pct=util,
        method=("API STD 520 Part I, gas/uap ({}): A = W/(G*Kb*Kc), "
                "G dari fisika nozzle".format(regime)),
        factor_notes=notes, warnings=warns)


def _display(req: ReliefRequest, r: RL.ReliefResult, p_set_g: float,
             p1: float, p_super: float, built_up: float,
             mass_flow: float, fire: dict | None) -> dict:
    us = U.UNIT_SETS[req.unit_system]
    pu, mu = us["pressure"], us["mass_flow"]
    # Tekanan relieving adalah besaran ABSOLUT - jangan dilaporkan dalam
    # satuan gauge, karena selisihnya satu atmosfer penuh.
    pu_abs = "bara" if req.unit_system == "SI" else "psia"
    area_u = "mm2" if req.unit_system == "SI" else "in2"

    def area(x):
        return None if x is None else (x if req.unit_system == "SI"
                                       else x / 645.16)

    def mflow(x):
        return None if x is None else U.from_si_mass_flow(x, mu)

    return {
        "units": {"pressure": pu, "pressure_abs": pu_abs,
                  "mass_flow": mu, "area": area_u},
        "set_pressure": U.from_si_gauge_pressure(p_set_g, pu),
        "relieving_pressure": U.from_si_pressure(p1, pu_abs),
        "superimposed_backpressure": U.from_si_gauge_pressure(p_super, pu),
        "built_up_backpressure": U.from_si_dp(
            built_up, us["dp"]) if built_up else 0.0,
        "total_backpressure": U.from_si_gauge_pressure(p_super + built_up, pu),
        "required_flow": mflow(mass_flow),
        "rated_flow": mflow(r.rated_flow_kg_s),
        "area_required": area(r.area_required_mm2),
        "orifice_area": area(r.orifice_area_mm2),
        "fire_heat_input_kw": (fire["heat_input_w"] / 1000.0) if fire else None,
    }
