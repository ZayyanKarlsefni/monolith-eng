"""Endpoint HTTP untuk modul pipe sizing."""
from __future__ import annotations

import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse, Response

from ..core import batch as B
from ..core import criteria as CR
from ..core import fittings as FT
from ..core import flange as FLG
from ..core import fluid as FL
from ..core import insulation as INS
from ..core import materials as MAT
from ..core import pipe_data as PD
from ..core import line_service as LS
from ..core import network as NW
from ..core import pressure_design as PDN
from ..core import control_valve as CVV
from ..core import cv_service as CVS
from ..core import relief as RL
from ..core import relief_service as RS
from ..core import pump as PU
from ..core import sanitary as SA
from ..core import sanitary_service as SAS
from ..core import support as SUP
from ..core import thickness as TH
from ..core import twophase as TP
from ..core import units as U
from ..core.sizing import SizingError, run
from ..models.schemas import (
    ControlValveRequest, LineRequest, PumpRequest, ReliefRequest,
    SanitaryRequest, SizingRequest, ThicknessRequest,
)

router = APIRouter()


# --------------------------------------------------------------- metadata
@router.get("/meta")
def meta() -> dict:
    """Semua data referensi yang dibutuhkan frontend untuk membangun form."""
    return {
        "fluids": FL.list_fluids(),
        "coolprop_available": FL.COOLPROP_AVAILABLE,
        "nps": PD.NPS_ORDER,
        "uncommon_nps": PD.UNCOMMON_NPS,
        "schedules": PD.SCHEDULE_ORDER,
        "schedules_by_nps": {n: PD.available_schedules(n) for n in PD.NPS_ORDER},
        "od_mm": PD.OD_MM,
        "roughness": PD.ROUGHNESS_MM,
        "fittings": FT.catalog(),
        "services": CR.list_services(),
        "twophase_correlations": TP.CORRELATIONS,
        "unit_sets": U.UNIT_SETS,
        "units": {
            "length": sorted(U.LENGTH),
            "vol_flow": sorted(U.VOL_FLOW) + sorted(U.STANDARD_VOL_FLOW),
            "standard_vol_flow": sorted(U.STANDARD_VOL_FLOW),
            "mass_flow": sorted(U.MASS_FLOW),
            "pressure": sorted(U.PRESSURE),
            "dp": sorted(U.DP),
            "dp_per_length": ["bar/100m", "kPa/100m", "Pa/m", "psi/100ft", "psi/ft"],
            "velocity": sorted(U.VELOCITY),
            "density": sorted(U.DENSITY),
            "viscosity": sorted(U.VISCOSITY_DYNAMIC),
            "temperature": ["C", "F", "K", "R"],
            "stress": sorted(U.STRESS),
        },
        "batch_columns": [{"name": n, "description": d} for n, d in B.COLUMNS],
        "materials": MAT.list_materials(),
        "weld_types": [{"key": k, "E": v["E"], "label": v["label"]}
                       for k, v in MAT.WELD_QUALITY_FACTORS.items()],
        "y_classes": MAT.Y_CLASSES,
        "beam_cases": SUP.beam_case_list(),
        "insulation_materials": INS.material_list(),
        "cladding_types": INS.cladding_list(),
        "flange_groups": FLG.group_list(),
        "flange_default_group": FLG.default_group(),
        "sanitary_tubes": [t.to_dict() for t in SA.all_tubes()],
        "sanitary_series": SA.series_list(),
        "sanitary_default_series": SA.default_series(),
        "sanitary_services": SA.service_list(),
        "surface_finishes": [{"key": k, "ra_um": v["ra_um"], "note": v["note"]}
                             for k, v in SA.SURFACE_FINISHES.items()],
    }


@router.get("/pipe/{nps}/{schedule}")
def pipe_lookup(nps: str, schedule: str) -> dict:
    try:
        return PD.get_pipe(nps, schedule).to_dict()
    except PD.PipeDataError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/fluid")
def fluid_lookup(name: str, pressure: float, pressure_unit: str = "bara",
                 temperature: float = 20.0,
                 temperature_unit: str = "C") -> dict:
    """Pratinjau properti fluida untuk kondisi tertentu."""
    try:
        p = U.to_si_pressure(pressure, pressure_unit)
        t = U.to_si_temperature(temperature, temperature_unit)
        return FL.from_coolprop(name, p, t).to_dict()
    except (FL.FluidError, U.UnitError) as exc:
        raise HTTPException(400, str(exc)) from exc


# ------------------------------------------------------------------ sizing
@router.post("/size")
def size(req: SizingRequest) -> dict:
    try:
        return run(req)
    except (SizingError, FL.FluidError, PD.PipeDataError,
            U.UnitError, TP.TwoPhaseError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


# --------------------------------------------- sanitary tube (ASME BPE)
@router.post("/sanitary")
def sanitary(req: SanitaryRequest) -> dict:
    """Sizing tube higienis + evaluasi dead-leg, drainabilitas, sanitasi."""
    try:
        return SAS.run(req)
    except (SAS.SanitaryServiceError, SA.SanitaryError, SizingError,
            FL.FluidError, U.UnitError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


# ------------------------------------------------- line multi-segmen
@router.post("/line")
def line(req: LineRequest) -> dict:
    """Hidraulik line seri multi-segmen, dihitung segmen demi segmen."""
    try:
        return LS.run_line(req)
    except (LS.LineServiceError, SizingError, NW.NetworkError,
            FL.FluidError, PD.PipeDataError, U.UnitError,
            TP.TwoPhaseError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


# ------------------------------------------------------------- pompa
@router.post("/pump")
def pump(req: PumpRequest) -> dict:
    """Kurva sistem, TDH, titik operasi, daya, dan NPSH."""
    try:
        return LS.run_pump(req)
    except (LS.LineServiceError, SizingError, NW.NetworkError, PU.PumpError,
            FL.FluidError, PD.PipeDataError, U.UnitError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


# ------------------------------------------------- control valve
@router.get("/cv/meta")
def cv_meta() -> dict:
    """Data referensi modul control valve: jenis valve dan karakteristik."""
    return {
        "styles": CVV.list_styles(),
        "characteristics": CVV.CHARACTERISTICS,
        "cv_per_kv": CVV.CV_PER_KV,
        "note": (
            "FL, xT, dan Fd adalah nilai TIPIKAL per jenis valve, bukan data "
            "merek tertentu. Untuk desain, ambil dari datasheet vendor."
        ),
    }


@router.post("/cv")
def control_valve(req: ControlValveRequest) -> dict:
    """Sizing control valve IEC 60534-2-1 untuk beberapa kasus aliran."""
    try:
        return CVS.run(req)
    except (CVS.CvServiceError, CVV.ControlValveError, SizingError,
            FL.FluidError, PD.PipeDataError, U.UnitError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


# --------------------------------------------------- PSV / relief
@router.get("/psv/meta")
def psv_meta() -> dict:
    """Data referensi modul PSV: skenario, orifice API 526, faktor."""
    return {
        "scenarios": RS.list_scenarios(),
        "orifices": [{"letter": k, "area_mm2": a,
                      "typical_size": RL.API526_TYPICAL_SIZES.get(k, "")}
                     for k, a in RL.API526_ORIFICES],
        "valve_types": RL.VALVE_TYPES,
        "kd_defaults": RL.KD_DEFAULTS,
        "fire_environments": RL.FIRE_ENV_LABELS,
        "fire_environment_factors": RL.FIRE_ENV_FACTORS,
    }


@router.post("/psv")
def psv(req: ReliefRequest) -> dict:
    """Sizing PSV API STD 520 + cek 3% inlet dan backpressure API 521."""
    try:
        return RS.run(req)
    except (RS.ReliefServiceError, RL.ReliefError, SizingError,
            NW.NetworkError, FL.FluidError, PD.PipeDataError,
            U.UnitError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


# -------------------------------------------------- wall thickness B31.3
@router.get("/materials")
def materials() -> dict:
    """Katalog material + faktor untuk modul pressure design."""
    try:
        mats = MAT.list_materials()
        unverified = sum(1 for m in mats if m["status"] != "verified")
    except MAT.MaterialError as exc:
        raise HTTPException(500, str(exc)) from exc
    return {
        "materials": mats,
        "weld_types": [{"key": k, "E": v["E"], "label": v["label"]}
                       for k, v in MAT.WELD_QUALITY_FACTORS.items()],
        "y_classes": MAT.Y_CLASSES,
        "stress_units": sorted(U.STRESS),
        "unverified_count": unverified,
        "total_count": len(mats),
        "data_file": str(MAT.DATA_FILE),
        "disclaimer": (
            "Allowable stress berasal dari file data yang dapat diedit. "
            "Material berstatus 'indicative' BELUM diverifikasi terhadap "
            "edisi ASME B31.3 proyek Anda - cocokkan dengan Table A-1 dan "
            "ubah status menjadi 'verified', atau masukkan S secara manual."
        ),
    }


@router.post("/thickness")
def thickness(req: ThicknessRequest) -> dict:
    try:
        return PDN.run(req)
    except (PDN.PressureDesignError, MAT.MaterialError, TH.ThicknessError,
            PD.PipeDataError, U.UnitError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


# ------------------------------------------------------------------- batch
@router.get("/batch/template.csv", response_class=PlainTextResponse)
def batch_template() -> Response:
    return Response(
        content=B.template_csv(),
        media_type="text/csv",
        headers={"Content-Disposition":
                 'attachment; filename="line_list_template.csv"'},
    )


@router.post("/batch")
async def batch_run(file: UploadFile = File(...),
                    defaults: str = Form("{}")) -> dict:
    """
    Jalankan sizing untuk seluruh baris pada line list.

    `defaults` adalah SizingRequest berbentuk JSON; nilainya dipakai untuk
    kolom yang dikosongkan di file.
    """
    try:
        d = json.loads(defaults) if defaults.strip() else {}
        base = SizingRequest(**d)
    except Exception as exc:                        # noqa: BLE001
        raise HTTPException(400, "defaults tidak valid: {}".format(exc)) from exc

    data = await file.read()
    name = (file.filename or "").lower()
    try:
        if name.endswith((".xlsx", ".xlsm")):
            rows = B.parse_xlsx(data)
        else:
            rows = B.parse_csv(data.decode("utf-8-sig", errors="replace"))
    except Exception as exc:                        # noqa: BLE001
        raise HTTPException(400, "Gagal membaca file: {}".format(exc)) from exc

    if not rows:
        raise HTTPException(
            400, "Tidak ada baris data yang terbaca. Pastikan baris pertama "
                 "adalah header kolom - unduh template untuk contohnya."
        )

    results = B.run_batch(rows, base)
    summary = {"total": len(results)}
    for v in ("PASS", "WARN", "FAIL", "ERROR"):
        summary[v.lower()] = sum(1 for r in results if r.get("verdict") == v)
    return {"summary": summary, "results": results,
            "columns": B.RESULT_COLUMNS}


@router.post("/batch/export")
def batch_export(payload: dict) -> Response:
    """Ubah hasil batch (dari /api/batch) menjadi file CSV atau XLSX."""
    results = payload.get("results") or []
    fmt = (payload.get("format") or "xlsx").lower()
    if not results:
        raise HTTPException(400, "Tidak ada hasil untuk diekspor.")
    if fmt == "csv":
        return Response(
            content=B.results_to_csv(results), media_type="text/csv",
            headers={"Content-Disposition":
                     'attachment; filename="pipe_sizing_results.csv"'},
        )
    return Response(
        content=B.results_to_xlsx(results),
        media_type="application/vnd.openxmlformats-officedocument."
                   "spreadsheetml.sheet",
        headers={"Content-Disposition":
                 'attachment; filename="pipe_sizing_results.xlsx"'},
    )
