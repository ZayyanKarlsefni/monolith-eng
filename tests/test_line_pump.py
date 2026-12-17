"""
Uji regresi line multi-segmen dan pump hydraulics.

Jalankan:  python -m tests.test_line_pump
"""
from __future__ import annotations

import sys

from backend.core import hydraulics as HY
from backend.core import network as NW
from backend.core import pump as PU
from backend.core.line_service import run_line, run_pump
from backend.core.pipe_data import get_pipe
from backend.models.schemas import (
    CriteriaInput, FittingInput, FluidInput, FlowInput, LineRequest,
    PumpCurvePoint, PumpRequest, Quantity, SegmentInput, SelectionInput,
)

PASSED = FAILED = 0
G = 9.80665


def check(name: str, got, want, tol=1e-6):
    global PASSED, FAILED
    if isinstance(want, (int, float)) and isinstance(got, (int, float)) \
            and not isinstance(want, bool) and not isinstance(got, bool):
        ok = abs(got - want) <= tol * max(1.0, abs(want))
    else:
        ok = got == want
    if ok:
        PASSED += 1
        print("  PASS  {}".format(name))
    else:
        FAILED += 1
        print("  FAIL  {}  ->  got {!r}, want {!r}".format(name, got, want))


def raises(name: str, fn, *a, **kw):
    global PASSED, FAILED
    try:
        fn(*a, **kw)
    except Exception:
        PASSED += 1
        print("  PASS  {}".format(name))
        return
    FAILED += 1
    print("  FAIL  {}  ->  tidak melempar exception".format(name))


def section(t: str):
    print("\n== {} ==".format(t))


WATER = FluidInput(name="Water / Steam",
                   pressure=Quantity(value=8, unit="barg"),
                   temperature=Quantity(value=40, unit="C"))


def line(segments, phase="liquid", fluid=None, flow=None, service="pump_discharge",
         **kw):
    return run_line(LineRequest(
        phase=phase, fluid=fluid or WATER,
        flow=flow or FlowInput(basis="volumetric", value=120, unit="m3/h"),
        criteria=CriteriaInput(service=service),
        selection=SelectionInput(schedule="40", nps_max="24"),
        segments=segments, **kw))


def seg(nps=None, length=100.0, **kw):
    return SegmentInput(nps=nps, schedule="40" if nps else None,
                        length=Quantity(value=length, unit="m"), **kw)


# ----------------------------------------------------- konsistensi dasar
section("Konsistensi marching")
r = line([seg("6", 100), seg("6", 100), seg("6", 100)])
segs = r["segments"]
check("tiga segmen terhitung", len(segs), 3)
check("p_out segmen 1 = p_in segmen 2", segs[0]["p_out_pa"], segs[1]["p_in_pa"], 1e-12)
check("p_out segmen 2 = p_in segmen 3", segs[1]["p_out_pa"], segs[2]["p_in_pa"], 1e-12)
check("jumlah dP segmen = dP total",
      sum(s["dp_total_pa"] for s in segs), r["dp_total_pa"], 1e-9)
check("panjang kumulatif benar", segs[-1]["cumulative_length_m"], 300.0, 1e-12)
check("total panjang = 300 m", r["total_length_m"], 300.0, 1e-12)
check("p_outlet line = p_out segmen terakhir",
      r["p_outlet_pa"], segs[-1]["p_out_pa"], 1e-12)

# liquid: 3 x 100 m harus identik dengan 1 x 300 m
r1 = line([seg("6", 300)])
check("liquid: 3x100 m == 1x300 m",
      r["dp_total_pa"], r1["dp_total_pa"], 1e-9)

# gas: pemecahan segmen harus konvergen ke hasil satu segmen
GAS = FluidInput(name="Methane", pressure=Quantity(value=40, unit="bara"),
                 temperature=Quantity(value=35, unit="C"))
gflow = FlowInput(basis="mass", value=20, unit="t/h")
g1 = line([seg("6", 3000)], phase="gas", fluid=GAS, flow=gflow,
          service="process_gas")
g6 = line([seg("6", 500) for _ in range(6)], phase="gas", fluid=GAS,
          flow=gflow, service="process_gas")
check("gas: 6x500 m ~ 1x3000 m (dalam 1%)",
      g6["dp_total_pa"], g1["dp_total_pa"], 1e-2)

# gas: kecepatan naik ke hilir, densitas turun
gsegs = g6["segments"]
check("kecepatan gas naik sepanjang line",
      all(gsegs[i]["velocity_out"] > gsegs[i]["velocity_in"]
          for i in range(len(gsegs))), True)
check("kecepatan segmen terakhir > segmen pertama",
      gsegs[-1]["velocity_out"] > gsegs[0]["velocity_in"], True)
check("densitas gas turun sepanjang line",
      gsegs[-1]["density_out"] < gsegs[0]["density_in"], True)
check("liquid: densitas tetap", segs[0]["density_in"], segs[-1]["density_out"], 1e-12)

# ------------------------------------------------------------- elevasi
section("Elevasi dan head statik")
up = line([seg("6", 100, elevation_change=Quantity(value=20, unit="m"))])
down = line([seg("6", 100, elevation_change=Quantity(value=-20, unit="m"))])
flat = line([seg("6", 100)])
rho = flat["fluid"]["density"]
check("naik 20 m menambah rho*g*h",
      up["dp_static_pa"], rho * G * 20.0, 1e-9)
check("turun 20 m mengurangi rho*g*h",
      down["dp_static_pa"], -rho * G * 20.0, 1e-9)
check("dP naik - dP datar = head statik",
      up["dp_total_pa"] - flat["dp_total_pa"], rho * G * 20.0, 1e-9)
check("elevasi total dijumlahkan",
      line([seg("6", 50, elevation_change=Quantity(value=10, unit="m")),
            seg("6", 50, elevation_change=Quantity(value=-4, unit="m"))
            ])["total_elevation_m"], 6.0, 1e-12)

# ------------------------------------------------------ diameter berubah
section("Diameter berubah di tengah line")
mix = line([seg("6", 100), seg("4", 100)])
ms = mix["segments"]
a6, a4 = get_pipe("6", "40").area_m2, get_pipe("4", "40").area_m2
check("kecepatan berbanding terbalik dengan luas",
      ms[1]["velocity_in"] / ms[0]["velocity_in"], a6 / a4, 1e-9)
check("segmen 4 inci gradiennya lebih besar",
      ms[1]["dp_per_100m_pa"] > ms[0]["dp_per_100m_pa"], True)
check("segmen 4 inci gagal kriteria pump_discharge", ms[1]["verdict"], "FAIL")
check("verdict line ikut FAIL", mix["overall_verdict"], "FAIL")
check("segmen penentu adalah yang gagal",
      mix["governing_segment"], ms[1]["name"])

# --------------------------------------------------------------- fitting
section("Fitting per segmen")
nofit = line([seg("6", 100)])
withfit = line([seg("6", 100, fittings=[FittingInput(key="elbow_90_lr",
                                                     quantity=10)])])
check("fitting menambah dP",
      withfit["dp_fittings_pa"] > 0 and nofit["dp_fittings_pa"] == 0, True)
k_expected = 10 * 16 * 0.015          # 10 x elbow LR, f_T 6 inci = 0.015
check("K total sesuai Crane",
      withfit["segments"][0]["k_total"], k_expected, 1e-12)
v = withfit["segments"][0]["velocity_in"]
check("dP fitting = K * rho * v^2 / 2",
      withfit["dp_fittings_pa"], k_expected * 0.5 * rho * v ** 2, 1e-9)

eqdp = line([seg("6", 100, equipment_dp=Quantity(value=0.5, unit="bar"))])
check("dP peralatan diteruskan", eqdp["dp_equipment_pa"], 0.5e5, 1e-9)

# ------------------------------------------------------------ auto-size
section("Auto-size per segmen")
auto = line([seg(None, 100), seg(None, 100)])
check("kedua segmen dapat ukuran", all(
    s["pipe"]["nps"] for s in auto["segments"]), True)
check("auto-size lolos kriteria", auto["overall_verdict"] in ("PASS", "WARN"), True)
check("auto-size memilih 6 inci untuk 120 m3/h",
      auto["segments"][0]["pipe"]["nps"], "6")

# ---------------------------------------------------------- penanganan
section("Penanganan input")
raises("line tanpa segmen ditolak", line, [])
raises("panjang negatif ditolak", line,
       [SegmentInput(nps="6", schedule="40",
                     length=Quantity(value=-5, unit="m"))])
tiny = line([seg("1/2", 100)], service="pump_discharge")
check("pipa jauh terlalu kecil -> FAIL", tiny["overall_verdict"], "FAIL")
check("peringatan tekanan habis muncul",
      any("Tekanan" in w for w in tiny["warnings"]), True)

# =========================================================== POMPA
section("Motor margin API 610")
check("<= 22 kW -> 125%", PU.motor_margin(10_000.0)[0], 1.25)
check("22-55 kW -> 115%", PU.motor_margin(40_000.0)[0], 1.15)
check("> 55 kW -> 110%", PU.motor_margin(90_000.0)[0], 1.10)
check("tepat di 22 kW -> 125%", PU.motor_margin(22_000.0)[0], 1.25)

section("Daya")
p = PU.power(0.03, 80.0, 1000.0, 0.75, 0.95)
check("daya hidraulik = rho*g*Q*H", p.hydraulic_w, 1000.0 * G * 0.03 * 80.0, 1e-9)
check("daya poros = hidraulik / eff", p.shaft_w, p.hydraulic_w / 0.75, 1e-12)
check("daya motor = poros / eff motor", p.motor_input_w, p.shaft_w / 0.95, 1e-12)
check("motor rated = poros x margin",
      p.motor_rated_w, p.shaft_w * p.margin_factor, 1e-12)
raises("efisiensi 0 ditolak", PU.power, 0.03, 80.0, 1000.0, 0.0)
raises("efisiensi > 1 ditolak", PU.power, 0.03, 80.0, 1000.0, 1.5)


def pump(**kw):
    base = dict(
        fluid=FluidInput(name="Water / Steam",
                         pressure=Quantity(value=0, unit="barg"),
                         temperature=Quantity(value=40, unit="C")),
        flow=FlowInput(basis="volumetric", value=120, unit="m3/h"),
        suction=[SegmentInput(nps="8", schedule="40",
                              length=Quantity(value=15, unit="m"))],
        discharge=[SegmentInput(nps="6", schedule="40",
                                length=Quantity(value=200, unit="m"))],
        source_pressure=Quantity(value=0, unit="barg"),
        dest_pressure=Quantity(value=6, unit="barg"),
        source_level=Quantity(value=3, unit="m"),
        dest_level=Quantity(value=18, unit="m"),
        pump_efficiency=0.72, motor_efficiency=0.95,
        selection=SelectionInput(schedule="40", nps_max="24"),
    )
    base.update(kw)
    return run_pump(PumpRequest(**base))


section("Total dynamic head")
r = pump()
d = r["duty"]
rho = r["fluid"]["density"]
check("head tekanan = dP/(rho g)",
      d["pressure_head_m"], 6e5 / (rho * G), 1e-9)
check("head statik = z_tujuan - z_sumber", d["static_head_m"], 15.0, 1e-12)
check("head gesekan = suction + discharge",
      d["friction_head_m"], d["h_f_suction_m"] + d["h_f_discharge_m"], 1e-12)
check("TDH = tekanan + statik + gesekan", d["head_m"],
      d["pressure_head_m"] + d["static_head_m"] + d["friction_head_m"], 1e-12)
check("gesekan discharge > gesekan suction (line lebih panjang & kecil)",
      d["h_f_discharge_m"] > d["h_f_suction_m"], True)

# elevasi segmen tidak boleh menambah head (anti double-count)
r_elev = pump(discharge=[SegmentInput(
    nps="6", schedule="40", length=Quantity(value=200, unit="m"),
    elevation_change=Quantity(value=15, unit="m"))])
check("elevasi segmen tidak menambah TDH",
      r_elev["duty"]["head_m"], d["head_m"], 1e-9)
check("peringatan double-count muncul",
      any("dua kali" in w for w in r_elev["warnings"]), True)

# head statik ikut z
r_z = pump(dest_level=Quantity(value=28, unit="m"))
check("naikkan z tujuan 10 m -> TDH naik 10 m",
      r_z["duty"]["head_m"] - d["head_m"], 10.0, 1e-9)

# Regresi: discharge line panjang/kecil dengan dest_pressure RENDAH relatif
# terhadap gesekan totalnya. Sebelum diperbaiki, marching discharge line
# dimulai dari dest_pressure itu sendiri (bukan tekanan acuan besar),
# sehingga bookkeeping tekanan jatuh ke nol di tengah line dan MEMOTONG
# sisa segmen - meremehkan h_f_discharge dan TDH secara diam-diam tanpa
# error apa pun. Di sini gesekan total 4 segmen jauh melebihi dest_pressure
# (0.5 barg = 50000 Pa), jadi ini persis memicu kondisi tersebut.
r_trunc = pump(
    discharge=[SegmentInput(nps="4", schedule="40",
                            length=Quantity(value=500, unit="m"))
              for _ in range(4)],
    dest_pressure=Quantity(value=0.5, unit="barg"))
check("keempat segmen discharge diproses (tidak terpotong)",
      len(r_trunc["discharge_line"]["segments"]), 4)
check("tidak ada peringatan 'tekanan habis' di tengah line",
      not any("habis" in w for w in r_trunc["warnings"]), True)

# Bandingkan h_f_discharge terhadap perhitungan independen: gesekan cairan
# tidak bergantung pada tekanan inlet, jadi HY.solve_liquid dengan tekanan
# dummy besar untuk 1 segmen, dikali 4, harus sama persis dengan yang
# dilaporkan pompa (dalam presisi float).
_p4 = get_pipe("4", "40")
_rho = r_trunc["fluid"]["density"]
_mu = r_trunc["fluid"]["viscosity"]
_q = 120 / 3600.0
_one_seg = HY.solve_liquid(
    id_m=_p4.id_m, area_m2=_p4.area_m2, mass_flow=_q * _rho, density=_rho,
    viscosity=_mu, length_m=500.0, roughness_m=0.045e-3, p_inlet_pa=1e9)
_hf_expected_pa = 4 * (_one_seg.dp_friction_pa + _one_seg.dp_fittings_pa)
check("h_f_discharge cocok dengan perhitungan independen 4x segmen",
      r_trunc["duty"]["h_f_discharge_m"],
      _hf_expected_pa / (_rho * G), 1e-6)

section("NPSH")
check("NPSHa dihitung", d["npsha_m"] is not None, True)
pvap = r["fluid"]["vapor_pressure_pa"]
check("NPSHa = (P-Pvap)/(rho g) + z - hf",
      d["npsha_m"],
      (101325.0 - pvap) / (rho * G) + 3.0 - d["h_f_suction_m"], 1e-9)
r_low = pump(source_level=Quantity(value=-6, unit="m"))
check("suction lift menurunkan NPSHa",
      r_low["duty"]["npsha_m"] < d["npsha_m"], True)
r_npshr = pump(npsh_required=Quantity(value=50, unit="m"))
check("NPSHr besar -> check NPSH FAIL",
      [c["status"] for c in r_npshr["checks"] if "NPSH" in c["name"]][0], "FAIL")

section("Kurva sistem dan titik operasi")
CURVE = [PumpCurvePoint(flow=0, head=118, efficiency=0, npshr=1.5),
         PumpCurvePoint(flow=40, head=115, efficiency=45, npshr=1.8),
         PumpCurvePoint(flow=80, head=108, efficiency=64, npshr=2.4),
         PumpCurvePoint(flow=120, head=96, efficiency=72, npshr=3.2),
         PumpCurvePoint(flow=160, head=78, efficiency=70, npshr=4.5),
         PumpCurvePoint(flow=200, head=52, efficiency=60, npshr=6.5)]
rc = pump(curve=CURVE, bep_flow=Quantity(value=125, unit="m3/h"))
sc = rc["system_curve"]
check("kurva sistem punya banyak titik", len(sc) >= 10, True)
check("head sistem naik terhadap laju",
      all(sc[i]["head_m"] <= sc[i + 1]["head_m"] + 1e-9
          for i in range(len(sc) - 1)), True)
check("head statik+tekanan konstan sepanjang kurva",
      abs(sc[0]["static_head_m"] - sc[-1]["static_head_m"]) < 1e-9, True)

op = rc["operating_point"]
check("titik operasi ditemukan", op["found"], True)
check("head pompa = head sistem di titik operasi",
      op["pump_head_m"], op["head_m"], 1e-6)
check("titik operasi di dalam rentang kurva",
      0 < op["flow_m3s"] * 3600 <= 200, True)
# interpolasi kurva pompa harus cocok dengan hitungan tangan
q_op_h = op["flow_m3s"] * 3600
h_expect = 96 + (78 - 96) * (q_op_h - 120) / 40 if 120 <= q_op_h <= 160 else None
if h_expect is not None:
    check("interpolasi kurva pompa benar", op["pump_head_m"], h_expect, 1e-6)
check("efisiensi persen dikonversi ke fraksi",
      0.0 < op["efficiency"] <= 1.0, True)
check("NPSHr diambil dari kurva", op["npshr_m"] > 0, True)
check("check BEP hadir",
      any("BEP" in c["name"] for c in rc["checks"]), True)

# titik shut-off Q=0 tidak boleh menggagalkan pencarian
check("kurva dengan titik Q=0 tetap menemukan titik operasi",
      rc["operating_point"]["found"], True)

# pompa terlalu kecil -> tidak ada perpotongan, dengan alasan yang jelas
weak = pump(curve=[PumpCurvePoint(flow=40, head=20),
                   PumpCurvePoint(flow=120, head=10)])
check("pompa terlalu kecil -> tidak ada titik operasi",
      weak["operating_point"]["found"], False)
check("alasan disebutkan",
      "terlalu kecil" in weak["operating_point"]["reason"], True)

section("Satuan")
r_si = pump()
r_us = pump(
    unit_system="US",
    flow=FlowInput(basis="volumetric", value=120 * 4.402867539, unit="gpm"),
    suction=[SegmentInput(nps="8", schedule="40",
                          length=Quantity(value=15 / 0.3048, unit="ft"))],
    discharge=[SegmentInput(nps="6", schedule="40",
                            length=Quantity(value=200 / 0.3048, unit="ft"))],
    dest_pressure=Quantity(value=6e5 / 6894.757293, unit="psig"),
    source_level=Quantity(value=3 / 0.3048, unit="ft"),
    dest_level=Quantity(value=18 / 0.3048, unit="ft"))
check("TDH sama di SI dan US",
      r_us["duty"]["head_m"], r_si["duty"]["head_m"], 1e-4)
check("daya poros sama di SI dan US",
      r_us["power"]["shaft_w"], r_si["power"]["shaft_w"], 1e-4)

section("Penanganan input pompa")
raises("laju rated kosong ditolak", pump, flow=None)
raises("suction kosong ditolak", pump, suction=[])
raises("efisiensi pompa 0 ditolak", pump, pump_efficiency=0.0)

print("\n{} passed, {} failed".format(PASSED, FAILED))
sys.exit(1 if FAILED else 0)
