"""Skema request/response API (pydantic v2)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, ConfigDict


class Quantity(BaseModel):
    """Nilai bersatuan. Konversi ke SI terjadi di layer sizing."""
    model_config = ConfigDict(extra="forbid")
    value: float
    unit: str


class FluidInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["coolprop", "manual"] = "coolprop"
    name: str = "Water / Steam"
    pressure: Optional[Quantity] = None          # absolut atau gauge (dari unit)
    temperature: Optional[Quantity] = None
    # manual / override
    density: Optional[Quantity] = None
    viscosity: Optional[Quantity] = None
    molar_mass_kg_per_mol: Optional[float] = None
    gamma: Optional[float] = None
    vapor_pressure: Optional[Quantity] = None
    compressible: Optional[bool] = None
    surface_tension_n_per_m: Optional[float] = None


class FittingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str
    quantity: int = 1
    k_override: Optional[float] = None
    beta: Optional[float] = None
    angle_deg: Optional[float] = None


class LineInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    length: Quantity = Field(default_factory=lambda: Quantity(value=100.0, unit="m"))
    elevation_change: Optional[Quantity] = None       # positif = naik
    roughness: Optional[Quantity] = None
    roughness_material: Optional[str] = None
    fittings: list[FittingInput] = Field(default_factory=list)
    equipment_dp: Optional[Quantity] = None
    inclination_deg: Optional[float] = None           # untuk Beggs & Brill


class FlowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    basis: Literal["volumetric", "mass"] = "volumetric"
    value: float
    unit: str


class PipeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nps: str
    schedule: str = "40"


class SelectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schedule: str = "40"
    nps_min: Optional[str] = None
    nps_max: Optional[str] = "24"
    exclude_uncommon: bool = True
    neighbours: int = 2          # berapa ukuran di atas/bawah untuk tabel banding


class CriteriaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: str = "process_liquid"
    v_min: Optional[Quantity] = None
    v_max: Optional[Quantity] = None
    dp_per_100m_max: Optional[Quantity] = None      # unit gradien, mis. bar/100m
    dp_total_max: Optional[Quantity] = None
    mach_max: Optional[float] = None
    erosional_c: Optional[float] = None
    p_outlet_min: Optional[Quantity] = None


class TwoPhaseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    correlation: Literal["beggs_brill", "lockhart_martinelli",
                         "homogeneous"] = "beggs_brill"
    # Dua cara mendefinisikan campuran:
    #  (a) fluida tunggal pada saturasi + kualitas uap
    #  (b) dua stream terpisah (liquid & gas) dengan properti masing-masing
    definition: Literal["quality", "separate"] = "separate"
    vapor_quality: Optional[float] = None            # untuk mode "quality"
    liquid: Optional[FluidInput] = None
    gas: Optional[FluidInput] = None
    liquid_flow: Optional[FlowInput] = None
    gas_flow: Optional[FlowInput] = None
    surface_tension_n_per_m: float = 0.02
    payne_correction: bool = True


class NpshInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    vessel_pressure: Optional[Quantity] = None       # tekanan di permukaan cairan
    static_head: Optional[Quantity] = None           # + bila di atas pompa
    npsh_required: Optional[Quantity] = None
    vapor_pressure: Optional[Quantity] = None        # override; default dari CoolProp


class MaterialInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["database", "manual"] = "database"
    material_id: Optional[str] = "A106-B"
    # manual: S diberikan langsung, selalu mengalahkan database
    stress: Optional[Quantity] = None
    y_class: Literal["ferritic", "austenitic", "other_ductile",
                     "nickel_special", "cast_iron"] = "ferritic"
    label: Optional[str] = None


class PressureDesignInput(BaseModel):
    """
    Pemeriksaan ASME B31.3 yang menempel pada hasil sizing hidraulik.

    NPS dan schedule tidak ada di sini - keduanya diambil dari ukuran yang
    terpilih di modul sizing. Itulah gunanya: menjawab "ukuran yang lolos
    hidraulik ini, apakah juga kuat menahan tekanan?"
    """
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    design_pressure: Optional[Quantity] = None
    design_temperature: Optional[Quantity] = None
    material: MaterialInput = Field(default_factory=MaterialInput)
    weld_type: str = "seamless"
    quality_factor_e: Optional[float] = None
    weld_factor_w: Optional[float] = None
    corrosion_allowance: Optional[Quantity] = None
    mechanical_allowance: Optional[Quantity] = None
    mill_tolerance_pct: float = 12.5
    min_schedule: Optional[str] = None


class SupportInput(BaseModel):
    """
    Jarak antar support yang menempel pada hasil sizing hidraulik.

    Ukuran pipanya diambil dari yang terpilih di modul sizing, dan densitas
    isinya dari fluida yang sudah didefinisikan - jadi tinggal menjawab
    "ukuran ini perlu ditopang tiap berapa meter?"
    """
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    beam_case: str = "continuous_3"
    deflection_limit: Optional[Quantity] = None      # default 2,5 mm
    allowable_stress: Optional[Quantity] = None      # default dari material
    youngs_modulus: Optional[Quantity] = None        # default baja 203 GPa
    insulation_mass_per_length: Optional[float] = None   # kg/m
    # Pipa berisi air saat uji hidrostatik meski servicenya gas.
    use_hydrotest_fill: bool = False


class InsulationInput(BaseModel):
    """Rugi panas & suhu permukaan pada ukuran yang terpilih di sizing."""
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    thickness: Optional[Quantity] = None            # default 50 mm
    material: Optional[str] = "mineral_wool"
    conductivity: Optional[float] = None            # W/m.K, menimpa material
    ambient_temperature: Optional[Quantity] = None  # default 25 C
    emissivity: float = 0.9
    wind_speed: Optional[float] = None              # m/s, 0/None = udara diam
    h_surface_override: Optional[float] = None      # W/m2.K
    touch_limit: Optional[Quantity] = None          # default 60 C


class SizingRequest(BaseModel):
    # validate_assignment: agar `req.pipe = {...}` ikut dikoersi menjadi
    # PipeInput, bukan tersimpan sebagai dict mentah yang meledak belakangan.
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    unit_system: Literal["SI", "US"] = "SI"
    mode: Literal["auto", "check", "compare"] = "auto"
    phase: Literal["liquid", "gas", "steam", "twophase"] = "liquid"
    tag: Optional[str] = None                        # nomor line, untuk laporan

    fluid: FluidInput = Field(default_factory=FluidInput)
    flow: Optional[FlowInput] = None
    line: LineInput = Field(default_factory=LineInput)
    pipe: Optional[PipeInput] = None                 # wajib untuk mode "check"
    selection: SelectionInput = Field(default_factory=SelectionInput)
    criteria: CriteriaInput = Field(default_factory=CriteriaInput)
    two_phase: Optional[TwoPhaseInput] = None
    npsh: Optional[NpshInput] = None
    pressure_design: Optional[PressureDesignInput] = None
    support: Optional[SupportInput] = None
    insulation: Optional[InsulationInput] = None


class ThicknessRequest(BaseModel):
    """ASME B31.3 para. 304.1.2 - pressure design pipa lurus & bend."""
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    unit_system: Literal["SI", "US"] = "SI"
    tag: Optional[str] = None

    # Geometri: pakai NPS dari B36.10M, atau OD langsung untuk pipa non-standar
    nps: Optional[str] = "6"
    schedule: Optional[str] = None          # None = pilih otomatis
    od: Optional[Quantity] = None

    design_pressure: Quantity = Field(
        default_factory=lambda: Quantity(value=10.0, unit="barg"))
    design_temperature: Quantity = Field(
        default_factory=lambda: Quantity(value=100.0, unit="C"))

    material: MaterialInput = Field(default_factory=MaterialInput)
    weld_type: str = "seamless"             # kunci Table A-1B
    quality_factor_e: Optional[float] = None    # override E
    weld_factor_w: Optional[float] = None       # override W

    corrosion_allowance: Optional[Quantity] = None
    mechanical_allowance: Optional[Quantity] = None    # threading, grooving
    mill_tolerance_pct: float = 12.5

    bend_radius: Optional[Quantity] = None
    bend_location: Literal["intrados", "extrados", "sidewall"] = "intrados"

    allowed_schedules: Optional[list[str]] = None
    # Lantai schedule dari piping specification proyek. Hampir selalu ada
    # di proyek nyata, karena tekanan bukan penentu untuk pipa kecil.
    min_schedule: Optional[str] = None
    include_ladder: bool = True
    hydrotest: bool = True
    test_temperature: Optional[Quantity] = None

    # Rating flange ASME B16.5 pada kondisi desain yang sama
    flange_check: bool = False
    flange_group: Optional[str] = None      # None = default dari file data


# ====================================================== multi-segmen
class SegmentInput(BaseModel):
    """Satu segmen dalam line seri."""
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = None
    # nps kosong = biarkan aplikasi memilih ukuran untuk segmen ini
    nps: Optional[str] = None
    schedule: Optional[str] = None
    length: Quantity = Field(default_factory=lambda: Quantity(value=10.0, unit="m"))
    elevation_change: Optional[Quantity] = None
    roughness: Optional[Quantity] = None
    roughness_material: Optional[str] = None
    fittings: list[FittingInput] = Field(default_factory=list)
    equipment_dp: Optional[Quantity] = None


class LineRequest(BaseModel):
    """Hidraulik line multi-segmen dari titik A ke titik B."""
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    unit_system: Literal["SI", "US"] = "SI"
    tag: Optional[str] = None
    phase: Literal["liquid", "gas", "steam", "twophase"] = "liquid"

    fluid: FluidInput = Field(default_factory=FluidInput)
    flow: Optional[FlowInput] = None
    segments: list[SegmentInput] = Field(default_factory=list)
    criteria: CriteriaInput = Field(default_factory=CriteriaInput)
    selection: SelectionInput = Field(default_factory=SelectionInput)
    two_phase: Optional[TwoPhaseInput] = None
    pressure_design: Optional[PressureDesignInput] = None


# ============================================================== pompa
class PumpCurvePoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    flow: float
    head: float
    efficiency: Optional[float] = None      # fraksi 0-1, atau persen > 1
    npshr: Optional[float] = None


class PumpRequest(BaseModel):
    """Pump hydraulics: kurva sistem, TDH, titik operasi, daya."""
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    unit_system: Literal["SI", "US"] = "SI"
    tag: Optional[str] = None

    fluid: FluidInput = Field(default_factory=FluidInput)
    flow: Optional[FlowInput] = None            # laju rated

    suction: list[SegmentInput] = Field(default_factory=list)
    discharge: list[SegmentInput] = Field(default_factory=list)

    source_pressure: Quantity = Field(
        default_factory=lambda: Quantity(value=0.0, unit="barg"))
    dest_pressure: Quantity = Field(
        default_factory=lambda: Quantity(value=0.0, unit="barg"))
    # elevasi PERMUKAAN CAIRAN relatif terhadap centreline pompa
    source_level: Quantity = Field(
        default_factory=lambda: Quantity(value=0.0, unit="m"))
    dest_level: Quantity = Field(
        default_factory=lambda: Quantity(value=0.0, unit="m"))

    pump_efficiency: float = 0.70
    motor_efficiency: float = 0.95

    npsh_required: Optional[Quantity] = None
    curve: list[PumpCurvePoint] = Field(default_factory=list)
    curve_flow_unit: str = "m3/h"
    curve_head_unit: str = "m"
    bep_flow: Optional[Quantity] = None

    suction_service: str = "pump_suction"
    discharge_service: str = "pump_discharge"
    selection: SelectionInput = Field(default_factory=SelectionInput)
    system_curve_points: int = 15
    system_curve_max_ratio: float = 1.6      # sampai berapa kali laju rated


# ================================================ PSV / relief
class FireCaseInput(BaseModel):
    """Skenario kebakaran luar, API STD 521."""
    model_config = ConfigDict(extra="forbid")
    wetted_area: Quantity = Field(
        default_factory=lambda: Quantity(value=100.0, unit="m2"))
    environment: str = "bare_vessel"
    environment_factor: Optional[float] = None      # override F
    adequate_drainage: bool = True
    latent_heat_j_per_kg: Optional[float] = None    # override panas laten


class ReliefRequest(BaseModel):
    """Sizing PSV menurut API STD 520 Part I, dengan cek Part II & API 521."""
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    unit_system: Literal["SI", "US"] = "SI"
    tag: Optional[str] = None
    phase: Literal["vapour", "liquid", "twophase"] = "vapour"
    scenario: str = "blocked_outlet"

    fluid: FluidInput = Field(default_factory=FluidInput)
    # Suhu pada kondisi relieving; bila kosong dan use_saturation_temperature
    # aktif, dipakai suhu saturasi pada tekanan relieving.
    relieving_temperature: Optional[Quantity] = None
    use_saturation_temperature: bool = False

    required_flow: Optional[FlowInput] = None       # selain skenario fire
    fire: Optional[FireCaseInput] = None

    set_pressure: Quantity = Field(
        default_factory=lambda: Quantity(value=10.0, unit="barg"))
    overpressure_pct: Optional[float] = None        # default dari skenario
    superimposed_backpressure: Optional[Quantity] = None

    valve_type: Literal["conventional", "balanced", "pilot"] = "conventional"
    rupture_disc: bool = False
    kd: Optional[float] = None
    gamma: Optional[float] = None                   # override k
    z_factor: Optional[float] = None
    molar_mass_kg_per_kmol: Optional[float] = None
    allowed_orifices: Optional[list[str]] = None

    inlet_line: list[SegmentInput] = Field(default_factory=list)
    discharge_line: list[SegmentInput] = Field(default_factory=list)
    inlet_loss_limit_pct: float = 3.0
    selection: SelectionInput = Field(default_factory=SelectionInput)

    # ---- khusus phase="twophase": HEM numerik, lihat relief_twophase.py
    # Kualitas uap (fraksi massa) pada kondisi stagnasi, untuk mixture
    # jenuh. Kosongkan bila inlet berupa cairan (subcooled/saturated,
    # quality efektif 0) - pakai relieving_temperature seperti biasa.
    inlet_quality: Optional[float] = None
    kd_twophase: Optional[float] = None
    hem_points: int = 400


# ==================================================== control valve
class ValveCaseInput(BaseModel):
    """Satu kasus aliran pada datasheet control valve."""
    model_config = ConfigDict(extra="forbid")
    name: str = "normal"
    flow: FlowInput
    p1: Quantity
    p2: Quantity
    # Faktor bilangan Reynolds IEC 60534-2-1 untuk aliran belum turbulen.
    # Per-kasus karena Rev ikut berubah dengan laju. Modul tidak
    # menghitungnya (kurva berbayar) - isi dari kurva vendor.
    fr: Optional[float] = None


class ControlValveRequest(BaseModel):
    """Sizing control valve menurut IEC 60534-2-1."""
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    unit_system: Literal["SI", "US"] = "SI"
    tag: Optional[str] = None
    phase: Literal["liquid", "gas", "steam"] = "liquid"

    fluid: FluidInput = Field(default_factory=FluidInput)
    vapour_pressure: Optional[Quantity] = None     # override; default CoolProp
    gamma: Optional[float] = None                  # override k untuk gas

    cases: list[ValveCaseInput] = Field(default_factory=list)

    valve_style: str = "globe_parabolic_open"
    characteristic: Literal["linear", "equal_percentage",
                            "quick_opening"] = "equal_percentage"
    rangeability: float = 50.0

    fl_override: Optional[float] = None
    xt_override: Optional[float] = None
    fd_override: Optional[float] = None
    kc: Optional[float] = None                     # koefisien kavitasi awal

    kv_rated: Optional[float] = None
    cv_rated: Optional[float] = None
    valve_nps: Optional[str] = None
    valve_diameter: Optional[Quantity] = None
    pipe_nps: Optional[str] = None
    pipe_schedule: Optional[str] = "40"
    pipe_diameter: Optional[Quantity] = None


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    defaults: SizingRequest = Field(default_factory=SizingRequest)
    lines: list[dict] = Field(default_factory=list)


class DeadlegInput(BaseModel):
    """Satu cabang buntu pada line: tee instrumen, valve port, drain."""
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = None
    length: Quantity = Field(default_factory=lambda: Quantity(value=50.0, unit="mm"))
    branch_tube: Optional[str] = None      # None = seukuran line utama


class CustomTubeInput(BaseModel):
    """Tube di luar tabel: seri metrik yang belum dimasukkan, atau non-standar."""
    model_config = ConfigDict(extra="forbid")
    label: Optional[str] = None
    od: Quantity
    wall: Quantity


class SanitaryRequest(BaseModel):
    """Sizing tube higienis ASME BPE (sistem sanitary/bioproses)."""
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    unit_system: Literal["SI", "US"] = "SI"
    tag: Optional[str] = None
    mode: Literal["auto", "check"] = "auto"
    tube: Optional[str] = None             # wajib untuk mode "check"
    tube_series: Optional[str] = None      # None = default dari file data
    custom_tube: Optional[CustomTubeInput] = None   # menimpa tube/tube_series
    service: str = "wfi_loop"

    fluid: FluidInput = Field(default_factory=FluidInput)
    flow: FlowInput = Field(default_factory=lambda: FlowInput(
        basis="volumetric", value=5.0, unit="m3/h"))

    line: LineInput = Field(default_factory=LineInput)
    surface_finish: Optional[str] = None

    v_min: Optional[float] = None          # override batas service (m/s)
    v_max: Optional[float] = None

    deadlegs: list[DeadlegInput] = Field(default_factory=list)
    slope_mm_per_m: Optional[float] = None      # kemiringan drainase terpasang
