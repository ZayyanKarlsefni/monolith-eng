"""
Pump hydraulics: kurva sistem, total dynamic head, titik operasi, daya.

Formulasi head yang dipakai (semua dalam meter kolom cairan):

    H_suction  = P_source/(rho*g) + z_source - h_f_suction
    H_discharge= P_dest  /(rho*g) + z_dest   + h_f_discharge
    TDH        = H_discharge - H_suction
               = (P_dest - P_source)/(rho*g) + (z_dest - z_source)
                 + h_f_suction + h_f_discharge

    z_source / z_dest = elevasi PERMUKAAN CAIRAN sumber / tujuan relatif
    terhadap centreline pompa (positif bila di atas pompa).

PENTING soal elevasi: hanya z_source dan z_dest yang masuk ke perhitungan
head. Elevasi per segmen TIDAK dipakai untuk head - kalau dipakai juga,
head statiknya terhitung dua kali. Segmen hanya menyumbang rugi gesekan,
fitting, dan dP peralatan.

Daya:
    P_hidraulik = rho * g * Q * H
    P_poros     = P_hidraulik / eff_pompa
    P_motor     = P_poros / eff_motor, lalu diberi margin API 610

Referensi: API STD 610, Hydraulic Institute, Ludwig Vol. 1 Bab 3.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

from . import criteria as CR
from . import network as NW

G = 9.80665

# Tekanan acuan (bukan fisik) untuk marching discharge line saat menghitung
# rugi gesekan saja. Untuk cairan, dP per segmen (HY.solve_liquid) TIDAK
# bergantung pada tekanan inlet - jadi nilai ini murni untuk mencegah
# safeguard "tekanan habis" di NW.solve_line terpicu keliru. Memakai
# p_dest_pa (tekanan tujuan) di sini SALAH: itu bukan tekanan discharge
# pompa sungguhan (yang selalu >= dest + statik + gesekan), sehingga pada
# line discharge panjang/kecil dengan dest_pressure rendah, bookkeeping
# tekanan bisa jatuh ke nol di tengah line dan memotong sisa segmen -
# meremehkan h_f_discharge dan karenanya TDH, secara diam-diam.
_DISCHARGE_MARCH_REFERENCE_PA = 1e9


class PumpError(ValueError):
    pass


# ------------------------------------------------- margin motor API 610
# Daya rated motor minimum sebagai persen dari daya poros pada rated point.
_API610_MARGIN = [
    (22_000.0, 1.25),      # <= 22 kW  -> 125%
    (55_000.0, 1.15),      # 22-55 kW  -> 115%
    (float("inf"), 1.10),  # > 55 kW   -> 110%
]


def motor_margin(shaft_power_w: float) -> tuple[float, str]:
    for limit, factor in _API610_MARGIN:
        if shaft_power_w <= limit:
            return factor, ("API STD 610: daya motor minimum {:.0f}% dari "
                            "daya poros untuk rentang daya ini".format(factor * 100))
    return 1.10, "API STD 610"


@dataclass
class CurvePoint:
    flow_m3s: float
    head_m: float
    efficiency: float | None = None
    npshr_m: float | None = None


@dataclass
class DutyPoint:
    flow_m3s: float
    head_m: float
    static_head_m: float
    friction_head_m: float
    pressure_head_m: float
    h_f_suction_m: float
    h_f_discharge_m: float
    p_suction_flange_pa: float
    p_discharge_flange_pa: float
    npsha_m: float | None = None
    suction_verdict: str = "N/A"
    discharge_verdict: str = "N/A"

    def to_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------- inti
def duty_at_flow(flow_m3s: float,
                 *,
                 suction: list[NW.SegmentSpec],
                 discharge: list[NW.SegmentSpec],
                 density: float,
                 viscosity: float,
                 p_source_pa: float,
                 p_dest_pa: float,
                 z_source_m: float,
                 z_dest_m: float,
                 suction_service: str | None = None,
                 discharge_service: str | None = None,
                 overrides: CR.CriteriaOverrides | None = None,
                 vapor_pressure_pa: float | None = None
                 ) -> tuple[DutyPoint, NW.LineOutcome, NW.LineOutcome]:
    """Hitung satu titik duty pada laju tertentu."""
    if flow_m3s <= 0:
        raise PumpError("Laju aliran harus > 0.")
    m_dot = flow_m3s * density

    # Tekanan inlet untuk marching: mulai dari head total di permukaan sumber.
    p_start_suction = p_source_pa + density * G * z_source_m

    suc = NW.solve_line(
        _zero_elev(suction), m_dot, p_start_suction, phase="liquid",
        density_inlet=density, viscosity=viscosity,
        service_key=suction_service, overrides=overrides)

    # rugi gesekan murni (tanpa elevasi - elevasi ditangani z_source/z_dest)
    hf_s_pa = suc.dp_friction_pa + suc.dp_fittings_pa + suc.dp_equipment_pa
    hf_s = hf_s_pa / (density * G)

    p_suction_flange = p_source_pa + density * G * z_source_m - hf_s_pa

    dis = NW.solve_line(
        _zero_elev(discharge), m_dot, _DISCHARGE_MARCH_REFERENCE_PA,
        phase="liquid", density_inlet=density, viscosity=viscosity,
        service_key=discharge_service, overrides=overrides)
    hf_d_pa = dis.dp_friction_pa + dis.dp_fittings_pa + dis.dp_equipment_pa
    hf_d = hf_d_pa / (density * G)

    h_press = (p_dest_pa - p_source_pa) / (density * G)
    h_static = z_dest_m - z_source_m
    h_fric = hf_s + hf_d
    tdh = h_press + h_static + h_fric

    p_disch_flange = p_suction_flange + density * G * tdh

    npsha = None
    if vapor_pressure_pa is not None:
        npsha = ((p_source_pa - vapor_pressure_pa) / (density * G)
                 + z_source_m - hf_s)

    duty = DutyPoint(
        flow_m3s=flow_m3s, head_m=tdh,
        static_head_m=h_static, friction_head_m=h_fric,
        pressure_head_m=h_press,
        h_f_suction_m=hf_s, h_f_discharge_m=hf_d,
        p_suction_flange_pa=p_suction_flange,
        p_discharge_flange_pa=p_disch_flange,
        npsha_m=npsha,
        suction_verdict=suc.overall_verdict,
        discharge_verdict=dis.overall_verdict,
    )
    return duty, suc, dis


def _zero_elev(specs: list[NW.SegmentSpec]) -> list[NW.SegmentSpec]:
    """
    Salin segmen dengan elevasi dinolkan.

    Head statik seluruhnya diwakili z_source dan z_dest; membiarkan
    elevasi segmen ikut terhitung akan menghitungnya dua kali.
    """
    out = []
    for s in specs:
        out.append(NW.SegmentSpec(
            name=s.name, pipe=s.pipe, length_m=s.length_m,
            elevation_m=0.0, roughness_m=s.roughness_m,
            k_total=s.k_total, equipment_dp_pa=s.equipment_dp_pa,
            fitting_details=s.fitting_details,
            roughness_label=s.roughness_label,
        ))
    return out


# ------------------------------------------------------- kurva & operasi
def system_curve(flows: list[float], **kw) -> list[dict]:
    """
    Kurva sistem: head yang dibutuhkan pada beberapa laju.

    Head dihitung ulang penuh di tiap titik (bukan diasumsikan H = a + bQ^2),
    sehingga perubahan friction factor terhadap Reynolds ikut terwakili.
    """
    pts = []
    for q in flows:
        if q <= 0:
            continue
        try:
            duty, _, _ = duty_at_flow(q, **kw)
        except (PumpError, NW.NetworkError):
            continue
        pts.append({
            "flow_m3s": q,
            "head_m": duty.head_m,
            "static_head_m": duty.static_head_m + duty.pressure_head_m,
            "friction_head_m": duty.friction_head_m,
            "npsha_m": duty.npsha_m,
        })
    return pts


def interpolate_curve(points: list[CurvePoint], flow: float,
                      attr: str = "head_m") -> float | None:
    """Interpolasi linear pada kurva pompa; di luar rentang -> None."""
    pts = sorted([p for p in points if getattr(p, attr) is not None],
                 key=lambda p: p.flow_m3s)
    if len(pts) < 2:
        return None
    if flow < pts[0].flow_m3s or flow > pts[-1].flow_m3s:
        return None
    for i in range(1, len(pts)):
        if flow <= pts[i].flow_m3s:
            q0, q1 = pts[i - 1].flow_m3s, pts[i].flow_m3s
            y0, y1 = getattr(pts[i - 1], attr), getattr(pts[i], attr)
            if q1 == q0:
                return y1
            return y0 + (y1 - y0) * (flow - q0) / (q1 - q0)
    return getattr(pts[-1], attr)


def operating_point(pump_points: list[CurvePoint],
                    **kw) -> dict | None:
    """
    Titik potong kurva pompa dengan kurva sistem.

    Diselesaikan dengan bisection pada f(Q) = H_pompa(Q) - H_sistem(Q)
    di dalam rentang laju kurva pompa.
    """
    pts = sorted(pump_points, key=lambda p: p.flow_m3s)
    if len(pts) < 2:
        return None
    q_lo, q_hi = pts[0].flow_m3s, pts[-1].flow_m3s
    if q_hi <= 0:
        return None
    # Kurva pompa hampir selalu memuat titik shut-off Q = 0, sedangkan
    # kurva sistem tidak terdefinisi di sana (tidak ada aliran, tidak ada
    # gesekan). Geser batas bawah ke laju kecil positif.
    if q_lo <= 0:
        q_lo = q_hi * 1e-4

    def diff(q: float) -> float | None:
        h_pump = interpolate_curve(pts, q)
        if h_pump is None:
            return None
        try:
            duty, _, _ = duty_at_flow(q, **kw)
        except (PumpError, NW.NetworkError):
            return None
        return h_pump - duty.head_m

    d_lo, d_hi = diff(q_lo), diff(q_hi)
    if d_lo is None or d_hi is None:
        return None
    if d_lo * d_hi > 0:
        # tidak ada perpotongan di dalam rentang kurva
        return {
            "found": False,
            "reason": (
                "Kurva pompa tidak memotong kurva sistem di dalam rentang "
                "lajunya. " + (
                    "Head pompa selalu DI BAWAH kebutuhan sistem - pompa "
                    "terlalu kecil untuk sistem ini."
                    if d_lo < 0 else
                    "Head pompa selalu DI ATAS kebutuhan sistem - pompa akan "
                    "beroperasi di luar (kanan) ujung kurva, kondisi run-out. "
                    "Perlu throttling, impeller trim, atau pompa lain.")
            ),
        }

    for _ in range(80):
        q_mid = 0.5 * (q_lo + q_hi)
        d_mid = diff(q_mid)
        if d_mid is None:
            break
        if d_mid * d_lo <= 0:
            q_hi = q_mid
        else:
            q_lo, d_lo = q_mid, d_mid
        if q_hi - q_lo < 1e-12:
            break
    q_op = 0.5 * (q_lo + q_hi)

    duty, suc, dis = duty_at_flow(q_op, **kw)
    eff = interpolate_curve(pts, q_op, "efficiency")
    npshr = interpolate_curve(pts, q_op, "npshr_m")
    return {
        "found": True,
        "flow_m3s": q_op,
        "head_m": duty.head_m,
        "pump_head_m": interpolate_curve(pts, q_op),
        "efficiency": eff,
        "npshr_m": npshr,
        "npsha_m": duty.npsha_m,
        "duty": duty.to_dict(),
    }


# ---------------------------------------------------------------- daya
@dataclass
class PowerResult:
    hydraulic_w: float
    shaft_w: float
    motor_input_w: float
    motor_rated_w: float
    pump_efficiency: float
    motor_efficiency: float
    margin_factor: float
    margin_basis: str
    specific_energy_kwh_per_m3: float

    def to_dict(self) -> dict:
        return asdict(self)


def power(flow_m3s: float, head_m: float, density: float,
          pump_efficiency: float, motor_efficiency: float = 0.95) -> PowerResult:
    if not (0 < pump_efficiency <= 1.0):
        raise PumpError("Efisiensi pompa harus di rentang (0, 1].")
    if not (0 < motor_efficiency <= 1.0):
        raise PumpError("Efisiensi motor harus di rentang (0, 1].")

    p_hyd = density * G * flow_m3s * head_m
    p_shaft = p_hyd / pump_efficiency
    p_motor_in = p_shaft / motor_efficiency
    factor, basis = motor_margin(p_shaft)
    return PowerResult(
        hydraulic_w=p_hyd, shaft_w=p_shaft,
        motor_input_w=p_motor_in, motor_rated_w=p_shaft * factor,
        pump_efficiency=pump_efficiency, motor_efficiency=motor_efficiency,
        margin_factor=factor, margin_basis=basis,
        specific_energy_kwh_per_m3=(p_motor_in / 3.6e6 / flow_m3s
                                    if flow_m3s > 0 else 0.0),
    )


# ------------------------------------------------------------ evaluasi
def assess(duty: DutyPoint,
           npshr_m: float | None,
           op: dict | None,
           rated_flow_m3s: float,
           bep_flow_m3s: float | None = None) -> list[dict]:
    """Pemeriksaan tambahan khas pompa sentrifugal."""
    checks: list[dict] = []

    if duty.npsha_m is not None:
        if npshr_m is None:
            checks.append({
                "name": "NPSH", "status": "INFO",
                "message": ("NPSHa = {:.2f} m. Masukkan NPSHr dari kurva "
                            "pompa untuk menilai marginnya.".format(duty.npsha_m)),
            })
        else:
            margin = duty.npsha_m - npshr_m
            min_margin = max(1.0, 0.10 * npshr_m)
            if margin < 0:
                st, msg = "FAIL", ("NPSHa {:.2f} m DI BAWAH NPSHr {:.2f} m - "
                                   "pompa akan kavitasi.".format(duty.npsha_m, npshr_m))
            elif margin < min_margin:
                st, msg = "WARN", ("Margin NPSH hanya {:.2f} m; praktik "
                                   "Hydraulic Institute / API 610 meminta "
                                   "minimal {:.2f} m.".format(margin, min_margin))
            else:
                st, msg = "PASS", ("NPSHa {:.2f} m vs NPSHr {:.2f} m, margin "
                                   "{:.2f} m.".format(duty.npsha_m, npshr_m, margin))
            checks.append({"name": "NPSH margin", "status": st, "message": msg})

    if op and op.get("found"):
        q_op = op["flow_m3s"]
        dev = (q_op - rated_flow_m3s) / rated_flow_m3s * 100.0
        st = "PASS" if abs(dev) <= 10.0 else ("WARN" if abs(dev) <= 25.0 else "FAIL")
        checks.append({
            "name": "Titik operasi vs laju rated", "status": st,
            "message": ("Pompa akan beroperasi di {:.4g} m3/h, {:+.1f}% dari "
                        "laju rated. Sistem dan pompa {}.".format(
                            q_op * 3600, dev,
                            "cocok" if st == "PASS" else
                            "kurang cocok - pertimbangkan trim impeller, "
                            "ubah ukuran line, atau pilih pompa lain")),
        })
        if bep_flow_m3s and bep_flow_m3s > 0:
            ratio = q_op / bep_flow_m3s * 100.0
            if 80.0 <= ratio <= 110.0:
                st2, msg2 = "PASS", "dalam rentang preferred operating region"
            elif 70.0 <= ratio <= 120.0:
                st2, msg2 = "WARN", ("di luar preferred region (80-110% BEP) "
                                     "tetapi masih dalam allowable region")
            else:
                st2, msg2 = "FAIL", ("jauh dari BEP - risiko resirkulasi, "
                                     "getaran, dan keausan bearing/seal")
            checks.append({
                "name": "Posisi terhadap BEP", "status": st2,
                "message": "Operasi di {:.0f}% BEP, {} (API 610).".format(ratio, msg2),
            })
    elif op and not op.get("found"):
        checks.append({"name": "Titik operasi", "status": "FAIL",
                       "message": op.get("reason", "Tidak ada perpotongan.")})

    if duty.p_suction_flange_pa <= 0:
        checks.append({
            "name": "Tekanan flange suction", "status": "FAIL",
            "message": ("Tekanan di flange suction menjadi {:.4g} bar-a. "
                        "Suction line terlalu kecil/panjang, atau sumbernya "
                        "terlalu rendah.".format(duty.p_suction_flange_pa / 1e5)),
        })
    return checks
