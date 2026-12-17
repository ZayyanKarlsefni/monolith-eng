"""
Sizing massal dari line list (CSV / Excel).

Satu baris = satu line. Kolom yang tidak diisi memakai nilai default dari
blok `defaults` pada request, sehingga line list bisa ringkas.

Kolom fitting memakai awalan `fit_`, misal `fit_elbow_90_lr` = 12.
Daftar key fitting yang sah ada di endpoint /api/meta.
"""
from __future__ import annotations

import csv
import io
import math
from typing import Any

from ..models.schemas import (
    CriteriaInput, FittingInput, FluidInput, FlowInput, LineInput,
    MaterialInput, PressureDesignInput, Quantity, SelectionInput,
    SizingRequest,
)
from . import units as U
from .sizing import SizingError, run

# --------------------------------------------------------------- kolom
COLUMNS: list[tuple[str, str]] = [
    ("tag", "Nomor line / tag (bebas)"),
    ("phase", "liquid | gas | steam | twophase"),
    ("service", "Key service, mis. pump_discharge (lihat /api/meta)"),
    ("fluid", "Nama fluida CoolProp, mis. Water / Steam"),
    ("fluid_source", "coolprop | manual"),
    ("pressure", "Tekanan operasi"),
    ("pressure_unit", "barg | bara | psig | psia | kPa ..."),
    ("temperature", "Suhu operasi"),
    ("temperature_unit", "C | F | K"),
    ("density", "Densitas (isi bila fluid_source=manual atau ingin override)"),
    ("density_unit", "kg/m3 | lb/ft3"),
    ("viscosity", "Viskositas dinamik"),
    ("viscosity_unit", "cP | Pa.s"),
    ("flow_basis", "volumetric | mass"),
    ("flow", "Laju aliran"),
    ("flow_unit", "m3/h | gpm | kg/h | lb/h | t/h ..."),
    ("length", "Panjang pipa lurus"),
    ("length_unit", "m | ft"),
    ("elevation_change", "Perubahan elevasi (+ naik)"),
    ("elevation_unit", "m | ft"),
    ("roughness_material", "Material untuk kekasaran (lihat /api/meta)"),
    ("equipment_dp", "dP peralatan inline"),
    ("equipment_dp_unit", "bar | psi | kPa"),
    ("schedule", "Schedule pipa untuk pencarian, mis. 40"),
    ("nps_min", "Batas bawah NPS pencarian"),
    ("nps_max", "Batas atas NPS pencarian"),
    ("nps", "Isi hanya untuk mode check (ukuran sudah ditentukan)"),
    ("v_max", "Override batas kecepatan maksimum (m/s atau ft/s)"),
    ("dp_per_100m_max", "Override batas gradien, satuan mengikuti unit_system"),
    ("dp_total_max", "Override batas dP total line"),
    ("erosional_c", "Override konstanta C API RP 14E"),
    # --- pressure design ASME B31.3 (opsional; kosongkan bila tidak dipakai)
    ("material", "Material B31.3, mis. A106-B (lihat /api/materials)"),
    ("design_pressure", "Tekanan desain B31.3 - GAUGE, bukan operasi"),
    ("design_pressure_unit", "barg | psig | bara | psia ..."),
    ("design_temperature", "Suhu desain B31.3"),
    ("design_temperature_unit", "C | F | K"),
    ("corrosion_allowance", "Corrosion allowance"),
    ("corrosion_allowance_unit", "mm | in"),
    ("min_schedule", "Schedule minimum dari piping spec, mis. 40"),
    ("weld_type", "seamless | erw | efw_dbl_100rt | ... (lihat /api/materials)"),
    ("mill_tolerance_pct", "Mill tolerance dalam persen (default 12.5)"),
    ("allowable_stress", "Isi bila ingin S manual - mengalahkan database material"),
    ("allowable_stress_unit", "MPa | ksi | psi"),
]

REQUIRED = {"flow", "length"}

RESULT_COLUMNS = [
    "tag", "status", "nps", "schedule", "id_mm", "velocity", "velocity_unit",
    "reynolds", "flow_regime", "friction_factor", "k_total",
    "equivalent_length_m", "dp_friction", "dp_fittings", "dp_static",
    "dp_total", "dp_unit", "dp_per_100", "dp_per_100_unit",
    "p_inlet", "p_outlet", "pressure_unit", "verdict", "failed_checks",
    # --- hasil pressure design B31.3 (kosong bila tidak diminta)
    "pd_verdict", "pd_schedule", "pd_wall_mm", "pd_t_pressure_mm",
    "pd_t_required_mm", "pd_wall_remaining_mm", "pd_utilisation_pct",
    "pd_mawp", "pd_suggested_schedule", "pd_material", "pd_material_status",
    "warnings", "error",
]


FIT_COLUMNS = ["fit_elbow_90_lr", "fit_gate_valve", "fit_tee_run",
               "fit_check_swing"]
FIT_DESCRIPTIONS = {
    "fit_elbow_90_lr": "Jumlah elbow 90 long radius",
    "fit_gate_valve": "Jumlah gate valve",
    "fit_tee_run": "Jumlah tee (aliran lurus)",
    "fit_check_swing": "Jumlah swing check valve",
}

# Baris contoh ditulis sebagai dict agar penambahan kolom tidak pernah
# membuat header dan baris data jadi tidak sejajar.
_EXAMPLES: list[dict[str, str]] = [
    {
        "tag": "P-1001", "phase": "liquid", "service": "pump_discharge",
        "fluid": "Water / Steam", "fluid_source": "coolprop",
        "pressure": "8", "pressure_unit": "barg",
        "temperature": "40", "temperature_unit": "C",
        "flow_basis": "volumetric", "flow": "120", "flow_unit": "m3/h",
        "length": "250", "length_unit": "m",
        "elevation_change": "12", "elevation_unit": "m",
        "roughness_material": "Commercial / carbon steel (new)",
        "schedule": "40", "nps_max": "16",
        "material": "A106-B",
        "design_pressure": "16", "design_pressure_unit": "barg",
        "design_temperature": "80", "design_temperature_unit": "C",
        "corrosion_allowance": "3", "corrosion_allowance_unit": "mm",
        "min_schedule": "40", "weld_type": "seamless",
        "fit_elbow_90_lr": "10", "fit_gate_valve": "4",
        "fit_tee_run": "3", "fit_check_swing": "1",
    },
    {
        "tag": "G-2001", "phase": "gas", "service": "process_gas",
        "fluid": "Methane", "fluid_source": "coolprop",
        "pressure": "40", "pressure_unit": "bara",
        "temperature": "35", "temperature_unit": "C",
        "flow_basis": "mass", "flow": "20", "flow_unit": "t/h",
        "length": "800", "length_unit": "m",
        "elevation_change": "0", "elevation_unit": "m",
        "roughness_material": "Commercial / carbon steel (new)",
        "schedule": "40", "nps_max": "24",
        "material": "A106-B",
        "design_pressure": "48", "design_pressure_unit": "barg",
        "design_temperature": "60", "design_temperature_unit": "C",
        "corrosion_allowance": "3", "corrosion_allowance_unit": "mm",
        "min_schedule": "40", "weld_type": "seamless",
        "fit_elbow_90_lr": "12", "fit_gate_valve": "2",
    },
    {
        "tag": "S-3001", "phase": "steam", "service": "steam_superheated",
        "fluid": "Water / Steam", "fluid_source": "coolprop",
        "pressure": "20", "pressure_unit": "bara",
        "temperature": "350", "temperature_unit": "C",
        "flow_basis": "mass", "flow": "15", "flow_unit": "t/h",
        "length": "150", "length_unit": "m",
        "elevation_change": "0", "elevation_unit": "m",
        "roughness_material": "Commercial / carbon steel (new)",
        "schedule": "80", "nps_max": "16",
        "material": "A335-P11",
        "design_pressure": "24", "design_pressure_unit": "barg",
        "design_temperature": "400", "design_temperature_unit": "C",
        "corrosion_allowance": "1.5", "corrosion_allowance_unit": "mm",
        "min_schedule": "40", "weld_type": "seamless",
        "fit_elbow_90_lr": "8", "fit_gate_valve": "2",
    },
]


def template_csv() -> str:
    header = [c for c, _ in COLUMNS] + FIT_COLUMNS
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator=chr(10))
    w.writerow(header)
    # baris keterangan; diawali "#" sehingga dilewati saat file diunggah
    desc = dict(COLUMNS)
    desc.update(FIT_DESCRIPTIONS)
    w.writerow(["# " + desc.get(c, "") for c in header])
    for ex in _EXAMPLES:
        w.writerow([ex.get(c, "") for c in header])
    return buf.getvalue()


# ---------------------------------------------------------------- parsing
def _num(v: Any) -> float | None:
    if v is None:
        return None
    s = str(v).strip().replace(",", ".")
    if s == "" or s.startswith("#"):
        return None
    try:
        f = float(s)
    except ValueError:
        return None
    return None if math.isnan(f) else f


def _txt(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return None if s == "" or s.startswith("#") else s


def parse_csv(text: str) -> list[dict]:
    rdr = csv.DictReader(io.StringIO(text))
    rows = []
    for raw in rdr:
        if raw is None:
            continue
        cleaned = {(k or "").strip(): v for k, v in raw.items() if k}
        # lewati baris komentar / kosong
        first = _txt(cleaned.get("tag")) or _txt(cleaned.get("flow"))
        if first is None:
            continue
        rows.append(cleaned)
    return rows


def parse_xlsx(data: bytes) -> list[dict]:
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    ws = wb.active
    it = ws.iter_rows(values_only=True)
    try:
        header = [str(h).strip() if h is not None else "" for h in next(it)]
    except StopIteration:
        return []
    rows = []
    for r in it:
        d = {header[i]: r[i] for i in range(min(len(header), len(r))) if header[i]}
        if _txt(d.get("tag")) is None and _txt(d.get("flow")) is None:
            continue
        rows.append(d)
    wb.close()
    return rows


# ------------------------------------------------------- baris -> request
def _q(value: Any, unit: Any, default_unit: str) -> Quantity | None:
    v = _num(value)
    if v is None:
        return None
    return Quantity(value=v, unit=(_txt(unit) or default_unit))


def row_to_request(row: dict, defaults: SizingRequest) -> SizingRequest:
    d = defaults
    us = U.UNIT_SETS[d.unit_system]

    phase = _txt(row.get("phase")) or d.phase
    fluid_source = _txt(row.get("fluid_source")) or d.fluid.source

    fluid = FluidInput(
        source=fluid_source,
        name=_txt(row.get("fluid")) or d.fluid.name,
        pressure=_q(row.get("pressure"), row.get("pressure_unit"),
                    us["pressure"]) or d.fluid.pressure,
        temperature=_q(row.get("temperature"), row.get("temperature_unit"),
                       us["temperature"]) or d.fluid.temperature,
        density=_q(row.get("density"), row.get("density_unit"), us["density"]),
        viscosity=_q(row.get("viscosity"), row.get("viscosity_unit"),
                     us["viscosity"]),
    )

    fits: list[FittingInput] = list(d.line.fittings)
    for key, val in row.items():
        if not key or not str(key).startswith("fit_"):
            continue
        n = _num(val)
        # n is None -> kolom kosong, pertahankan default. n == 0 (bukan
        # None) berarti baris ini SENGAJA menyatakan tidak ada fitting itu -
        # harus tetap menghapus default, beda dari sekadar kolom kosong.
        # `if n and n > 0` sebelumnya keliru: n=0.0 falsy, jadi override
        # eksplisit "0 fitting" pada satu baris diam-diam mewarisi default
        # global (mis. 4 gate valve) alih-alih benar-benar nol.
        if n is not None:
            fits = [f for f in fits if f.key != str(key)[4:]]
            if n > 0:
                fits.append(FittingInput(key=str(key)[4:], quantity=int(n)))

    line = LineInput(
        length=_q(row.get("length"), row.get("length_unit"), us["length"])
        or d.line.length,
        elevation_change=_q(row.get("elevation_change"), row.get("elevation_unit"),
                            us["length"]) or d.line.elevation_change,
        roughness_material=(_txt(row.get("roughness_material"))
                            or d.line.roughness_material),
        equipment_dp=_q(row.get("equipment_dp"), row.get("equipment_dp_unit"),
                        us["dp"]) or d.line.equipment_dp,
        fittings=fits,
    )

    flow_val = _num(row.get("flow"))
    flow = (FlowInput(basis=_txt(row.get("flow_basis")) or (d.flow.basis if d.flow else "volumetric"),
                      value=flow_val,
                      unit=_txt(row.get("flow_unit"))
                      or (d.flow.unit if d.flow else us["vol_flow"]))
            if flow_val is not None else d.flow)

    nps = _txt(row.get("nps"))
    mode = "check" if nps else ("auto" if d.mode == "check" else d.mode)

    sel = SelectionInput(
        schedule=_txt(row.get("schedule")) or d.selection.schedule,
        nps_min=_txt(row.get("nps_min")) or d.selection.nps_min,
        nps_max=_txt(row.get("nps_max")) or d.selection.nps_max,
        exclude_uncommon=d.selection.exclude_uncommon,
        neighbours=0,
    )

    erosional_c_row = _num(row.get("erosional_c"))
    crit = CriteriaInput(
        service=_txt(row.get("service")) or d.criteria.service,
        v_min=d.criteria.v_min,
        v_max=_q(row.get("v_max"), None, us["velocity"]) or d.criteria.v_max,
        dp_per_100m_max=_q(row.get("dp_per_100m_max"), None,
                           us["dp_per_length"]) or d.criteria.dp_per_100m_max,
        dp_total_max=_q(row.get("dp_total_max"), None, us["dp"])
        or d.criteria.dp_total_max,
        mach_max=d.criteria.mach_max,
        erosional_c=(erosional_c_row if erosional_c_row is not None
                    else d.criteria.erosional_c),
    )

    return SizingRequest(
        unit_system=d.unit_system, mode=mode, phase=phase,
        tag=_txt(row.get("tag")),
        fluid=fluid, flow=flow, line=line,
        pipe=({"nps": nps, "schedule": sel.schedule} if nps else None),
        selection=sel, criteria=crit,
        two_phase=d.two_phase, npsh=None,
        pressure_design=_pressure_design_for_row(row, d, us),
    )


def _pressure_design_for_row(row: dict, d: SizingRequest,
                             us: dict) -> PressureDesignInput | None:
    """
    Bangun blok B31.3 untuk satu baris.

    Aktif bila blok defaults mengaktifkannya, ATAU baris ini mengisi salah
    satu kolom pressure design. Dengan begitu satu line list bisa memuat
    campuran line yang dicek B31.3 dan yang tidak.
    """
    base = d.pressure_design
    row_keys = ("material", "design_pressure", "design_temperature",
                "corrosion_allowance", "min_schedule", "weld_type",
                "allowable_stress", "mill_tolerance_pct")
    row_has = any(_txt(row.get(k)) is not None for k in row_keys)
    if not row_has and not (base and base.enabled):
        return None

    s_manual = _q(row.get("allowable_stress"), row.get("allowable_stress_unit"),
                  us["stress"])
    if s_manual is not None:
        material = MaterialInput(source="manual", stress=s_manual,
                                 y_class=(base.material.y_class if base
                                          else "ferritic"),
                                 label="S manual dari line list")
    else:
        mat_id = _txt(row.get("material")) or (
            base.material.material_id if base else "A106-B")
        material = MaterialInput(source="database", material_id=mat_id)

    mill = _num(row.get("mill_tolerance_pct"))
    return PressureDesignInput(
        enabled=True,
        design_pressure=_q(row.get("design_pressure"),
                           row.get("design_pressure_unit"), us["pressure"])
        or (base.design_pressure if base else None),
        design_temperature=_q(row.get("design_temperature"),
                              row.get("design_temperature_unit"),
                              us["temperature"])
        or (base.design_temperature if base else None),
        material=material,
        weld_type=_txt(row.get("weld_type")) or (base.weld_type if base
                                                 else "seamless"),
        quality_factor_e=base.quality_factor_e if base else None,
        weld_factor_w=base.weld_factor_w if base else None,
        corrosion_allowance=_q(row.get("corrosion_allowance"),
                               row.get("corrosion_allowance_unit"), us["wall"])
        or (base.corrosion_allowance if base else None),
        mechanical_allowance=base.mechanical_allowance if base else None,
        mill_tolerance_pct=(mill if mill is not None
                            else (base.mill_tolerance_pct if base else 12.5)),
        min_schedule=_txt(row.get("min_schedule")) or (base.min_schedule
                                                       if base else None),
    )


# ------------------------------------------------------------- eksekusi
def run_batch(rows: list[dict], defaults: SizingRequest) -> list[dict]:
    out = []
    for i, row in enumerate(rows, start=1):
        tag = _txt(row.get("tag")) or "line-{}".format(i)
        try:
            req = row_to_request(row, defaults)
            if req.flow is None:
                raise SizingError("Kolom 'flow' wajib diisi.")
            res = run(req)
            out.append(_flatten(tag, res))
        except Exception as exc:                    # noqa: BLE001
            out.append({"tag": tag, "status": "ERROR", "error": str(exc),
                        "verdict": "ERROR"})
    return out


def _flatten(tag: str, res: dict) -> dict:
    s = res["selected"]
    p, h, d = s["pipe"], s.get("hydraulics", {}), s.get("display", {})
    v = s["verdict"]
    failed = [c["name"] for c in v.get("checks", []) if c["status"] == "FAIL"]
    warns = list(res.get("warnings", [])) + list(h.get("warnings", []))
    uu = d.get("units", {})
    return {
        "tag": tag,
        "status": "OK",
        "nps": p["nps"],
        "schedule": p["schedule"],
        "id_mm": round(p["id_mm"], 2),
        "velocity": _r(d.get("velocity")),
        "velocity_unit": uu.get("velocity"),
        "reynolds": _r(h.get("reynolds"), 0),
        "flow_regime": h.get("flow_regime") or h.get("correlation"),
        "friction_factor": _r(h.get("friction_factor")
                              or h.get("friction_factor_tp"), 5),
        "k_total": _r(s.get("k_total"), 3),
        "equivalent_length_m": _r(h.get("equivalent_length_m"), 2),
        "dp_friction": _r(d.get("dp_friction"), 5),
        "dp_fittings": _r(d.get("dp_fittings"), 5),
        "dp_static": _r(d.get("dp_static"), 5),
        "dp_total": _r(d.get("dp_total"), 5),
        "dp_unit": uu.get("dp"),
        "dp_per_100": _r(d.get("dp_per_100"), 5),
        "dp_per_100_unit": uu.get("dp_per_length"),
        "p_inlet": _r(d.get("p_inlet"), 4),
        "p_outlet": _r(d.get("p_outlet"), 4),
        "pressure_unit": uu.get("pressure"),
        "verdict": v["overall"],
        "failed_checks": "; ".join(failed),
        "warnings": " | ".join(warns[:3]),
        "error": "",
        **_flatten_pressure_design(res.get("pressure_design")),
    }


def _flatten_pressure_design(pd: dict | None) -> dict:
    """Kolom hasil B31.3; semua kosong bila pemeriksaan tidak diminta."""
    blank = {
        "pd_verdict": "", "pd_schedule": "", "pd_wall_mm": None,
        "pd_t_pressure_mm": None, "pd_t_required_mm": None,
        "pd_wall_remaining_mm": None, "pd_utilisation_pct": None,
        "pd_mawp": None, "pd_suggested_schedule": "",
        "pd_material": "", "pd_material_status": "",
    }
    if not pd:
        return blank
    if pd.get("error"):
        blank["pd_verdict"] = "ERROR"
        blank["pd_material"] = pd["error"][:120]
        return blank
    disp = pd.get("display", {})
    blank.update({
        "pd_verdict": pd.get("verdict", ""),
        "pd_schedule": pd.get("selected_schedule") or "",
        "pd_wall_mm": _r(pd.get("selected_wall_mm"), 2),
        "pd_t_pressure_mm": _r(pd.get("t_pressure_mm"), 4),
        "pd_t_required_mm": _r(pd.get("t_nominal_required_mm"), 4),
        "pd_wall_remaining_mm": _r(pd.get("wall_after_allowances_mm"), 4),
        "pd_utilisation_pct": _r(pd.get("utilisation_pct"), 1),
        "pd_mawp": _r(disp.get("mawp"), 3),
        "pd_suggested_schedule": pd.get("suggested_schedule") or "",
        "pd_material": pd.get("material", {}).get("label", ""),
        "pd_material_status": pd.get("material", {}).get("status", ""),
    })
    return blank


def _r(x, nd: int = 4):
    if x is None:
        return None
    try:
        return round(float(x), nd)
    except (TypeError, ValueError):
        return None


def results_to_csv(results: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=RESULT_COLUMNS,
                       extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in results:
        w.writerow(r)
    return buf.getvalue()


def results_to_xlsx(results: list[dict]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Sizing Results"
    ws.append(RESULT_COLUMNS)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")
        c.alignment = Alignment(horizontal="center")

    fills = {
        "PASS": PatternFill("solid", fgColor="C6EFCE"),
        "WARN": PatternFill("solid", fgColor="FFEB9C"),
        "FAIL": PatternFill("solid", fgColor="FFC7CE"),
        "ERROR": PatternFill("solid", fgColor="FFC7CE"),
    }
    vcols = [RESULT_COLUMNS.index(c) + 1 for c in ("verdict", "pd_verdict")]
    for r in results:
        ws.append([r.get(c) for c in RESULT_COLUMNS])
        for vcol in vcols:
            cell = ws.cell(row=ws.max_row, column=vcol)
            if cell.value in fills:
                cell.fill = fills[cell.value]
                cell.font = Font(bold=True)

    for i, name in enumerate(RESULT_COLUMNS, start=1):
        width = 40 if name in ("warnings", "failed_checks", "error") else \
            max(11, min(20, len(name) + 3))
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = width
    ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
