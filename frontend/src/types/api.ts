export type UnitSystem = 'SI' | 'US';
export type SizingMode = 'auto' | 'compare' | 'check';
export type FluidPhase = 'liquid' | 'gas' | 'steam' | 'twophase';
export type VerdictStatus = 'PASS' | 'WARN' | 'FAIL' | 'ERROR' | 'NA' | 'INFO';

export interface Quantity {
  value: number;
  unit: string;
}

export interface FittingCatalogItem {
  key: string;
  group: string;
  label: string;
}

export interface ServiceItem {
  key: string;
  label: string;
  phase: FluidPhase;
  v_min: number | null;
  v_max: number | null;
  dp_per_100m_max_bar: number | null;
  mach_max: number | null;
  erosional_c: number | null;
  source: string;
  note?: string;
}

export interface MaterialItem {
  id: string;
  label: string;
  family: string;
  form: string;
  y_class: string;
  e_default: number;
  min_temp_c: number | null;
  max_temp_c: number;
  status: string;
  edition?: string;
}

export interface WeldTypeItem {
  key: string;
  E: number;
  label: string;
}

export interface BeamCaseItem {
  key: string;
  label: string;
  cm: number;
  cd: number;
  note: string;
}

export interface InsulationMaterialItem {
  key: string;
  label: string;
  k: number;
  max_c: number;
  status: string;
}

export interface CladdingTypeItem {
  key: string;
  label: string;
  emissivity: number;
}

export interface UnitSetDefaults {
  length: string;
  wall: string;
  vol_flow: string;
  mass_flow: string;
  pressure: string;
  dp: string;
  dp_per_length: string;
  velocity: string;
  density: string;
  viscosity: string;
  temperature: string;
  stress: string;
}

export interface MetaResponse {
  fluids: string[];
  coolprop_available: boolean;
  nps: string[];
  uncommon_nps: string[];
  schedules: string[];
  schedules_by_nps: Record<string, string[]>;
  od_mm: Record<string, number>;
  roughness: Record<string, number>;
  fittings: FittingCatalogItem[];
  services: ServiceItem[];
  twophase_correlations: Record<string, string>;
  unit_sets: Record<UnitSystem, UnitSetDefaults>;
  units: {
    length: string[];
    vol_flow: string[];
    standard_vol_flow: string[];
    mass_flow: string[];
    pressure: string[];
    dp: string[];
    dp_per_length: string[];
    velocity: string[];
    density: string[];
    viscosity: string[];
    temperature: string[];
    stress: string[];
  };
  materials: MaterialItem[];
  weld_types: WeldTypeItem[];
  y_classes: Record<string, string>;
  beam_cases: BeamCaseItem[];
  insulation_materials: InsulationMaterialItem[];
  cladding_types: CladdingTypeItem[];
  flange_groups: Array<{ key: string; label: string; status: string }>;
  flange_default_group: string;
  sanitary_tubes: Array<{ label: string; od_mm: number; wall_mm: number; id_mm: number }>;
  sanitary_series: Array<{ key: string; label: string; standard?: string; count: number; status: string }>;
  sanitary_default_series: string;
  sanitary_services: Array<{ key: string; label: string; v_min: number | null; v_max: number | null; basis: string }>;
  surface_finishes: Array<{ key: string; ra_um: number; note: string }>;
}

export interface SegmentInput {
  name?: string | null;
  nps?: string | null;
  schedule?: string | null;
  length: Quantity;
  elevation_change?: Quantity | null;
  roughness_material?: string | null;
  fittings: FittingInput[];
  equipment_dp?: Quantity | null;
}

export interface LineRequest {
  unit_system: UnitSystem;
  tag?: string | null;
  phase: FluidPhase;
  fluid: FluidInput;
  flow?: FlowInput | null;
  segments: SegmentInput[];
  criteria: CriteriaInput;
  selection: SelectionInput;
}

export interface PumpCurvePoint {
  flow: number;
  head: number;
  efficiency?: number | null;
  npshr?: number | null;
}

export interface PumpRequest {
  unit_system: UnitSystem;
  tag?: string | null;
  fluid: FluidInput;
  flow?: FlowInput | null;
  suction: SegmentInput[];
  discharge: SegmentInput[];
  source_pressure: Quantity;
  dest_pressure: Quantity;
  source_level: Quantity;
  dest_level: Quantity;
  pump_efficiency: number;
  motor_efficiency: number;
  npsh_required?: Quantity | null;
  curve: PumpCurvePoint[];
  curve_flow_unit: string;
  curve_head_unit: string;
  bep_flow?: Quantity | null;
  selection: SelectionInput;
}

export interface ControlValveRequest {
  unit_system: UnitSystem;
  tag?: string | null;
  phase: 'liquid' | 'gas' | 'steam';
  fluid: FluidInput;
  vapour_pressure?: Quantity | null;
  cases: Array<{
    name: string;
    flow: FlowInput;
    p1: Quantity;
    p2: Quantity;
    fr?: number | null;
  }>;
  valve_style: string;
  characteristic: 'linear' | 'equal_percentage' | 'quick_opening';
  rangeability: number;
  fl_override?: number | null;
  xt_override?: number | null;
  kc?: number | null;
  kv_rated?: number | null;
  valve_nps?: string | null;
  pipe_nps?: string | null;
  pipe_schedule?: string | null;
}

export interface ReliefRequest {
  unit_system: UnitSystem;
  tag?: string | null;
  phase: 'vapour' | 'liquid' | 'twophase';
  scenario: string;
  fluid: FluidInput;
  relieving_temperature?: Quantity | null;
  use_saturation_temperature: boolean;
  required_flow?: FlowInput | null;
  fire?: {
    wetted_area: Quantity;
    environment: string;
    adequate_drainage: boolean;
  } | null;
  set_pressure: Quantity;
  overpressure_pct?: number | null;
  superimposed_backpressure?: Quantity | null;
  valve_type: 'conventional' | 'balanced' | 'pilot';
  rupture_disc: boolean;
  kd?: number | null;
  allowed_orifices?: string[] | null;
  inlet_line: SegmentInput[];
  discharge_line: SegmentInput[];
  inlet_loss_limit_pct: number;
  selection: SelectionInput;
  inlet_quality?: number | null;
}

export interface SanitaryRequest {
  unit_system: UnitSystem;
  tag?: string | null;
  mode: 'auto' | 'check';
  tube?: string | null;
  tube_series?: string | null;
  custom_tube?: { label?: string | null; od: Quantity; wall: Quantity } | null;
  service: string;
  fluid: FluidInput;
  flow: FlowInput;
  line: LineInput;
  surface_finish?: string | null;
  deadlegs: Array<{ name?: string | null; length: Quantity; branch_tube?: string | null }>;
  slope_mm_per_m?: number | null;
}

export interface ThicknessRequest {
  unit_system: UnitSystem;
  tag?: string | null;
  nps?: string | null;
  schedule?: string | null;
  design_pressure: Quantity;
  design_temperature: Quantity;
  material: {
    source: 'database' | 'manual';
    material_id?: string | null;
    stress?: Quantity | null;
    y_class?: 'ferritic' | 'austenitic' | 'other_ductile' | 'nickel_special' | 'cast_iron';
    label?: string | null;
  };
  weld_type: string;
  corrosion_allowance?: Quantity | null;
  mechanical_allowance?: Quantity | null;
  mill_tolerance_pct: number;
  min_schedule?: string | null;
  bend_radius?: Quantity | null;
  bend_location: 'intrados' | 'extrados' | 'sidewall';
  include_ladder: boolean;
  hydrotest: boolean;
  test_temperature?: Quantity | null;
  flange_check: boolean;
  flange_group?: string | null;
}

export interface FluidPreview {
  name: string;
  source: string;
  phase: string;
  density: number;
  viscosity_cP: number;
  kinematic_viscosity_cSt: number;
  compressible: boolean;
  speed_of_sound?: number | null;
  z_factor?: number | null;
  vapor_pressure_pa?: number | null;
}

export interface FluidInput {
  source: 'coolprop' | 'manual';
  name: string;
  pressure?: Quantity | null;
  temperature?: Quantity | null;
  density?: Quantity | null;
  viscosity?: Quantity | null;
}

export interface FittingInput {
  key: string;
  quantity: number;
  k_override?: number | null;
  beta?: number | null;
  angle_deg?: number | null;
}

export interface LineInput {
  length: Quantity;
  elevation_change?: Quantity | null;
  roughness_material?: string | null;
  equipment_dp?: Quantity | null;
  fittings: FittingInput[];
}

export interface FlowInput {
  basis: 'volumetric' | 'mass';
  value: number;
  unit: string;
}

export interface SelectionInput {
  schedule: string;
  nps_min?: string | null;
  nps_max?: string | null;
  exclude_uncommon: boolean;
  neighbours: number;
}

export interface CriteriaInput {
  service: string;
  v_min?: Quantity | null;
  v_max?: Quantity | null;
  dp_per_100m_max?: Quantity | null;
  dp_total_max?: Quantity | null;
  mach_max?: number | null;
  erosional_c?: number | null;
}

export interface TwoPhaseInput {
  correlation: 'beggs_brill' | 'lockhart_martinelli' | 'homogeneous';
  definition: 'quality' | 'separate';
  vapor_quality?: number | null;
  liquid?: FluidInput | null;
  gas?: FluidInput | null;
  liquid_flow?: FlowInput | null;
  gas_flow?: FlowInput | null;
  surface_tension_n_per_m: number;
  payne_correction: boolean;
}

export interface NpshInput {
  enabled: boolean;
  vessel_pressure?: Quantity | null;
  static_head?: Quantity | null;
  npsh_required?: Quantity | null;
}

export interface PressureDesignInput {
  enabled: boolean;
  design_pressure?: Quantity | null;
  design_temperature?: Quantity | null;
  material: {
    source: 'database' | 'manual';
    material_id?: string | null;
  };
  weld_type: string;
  corrosion_allowance?: Quantity | null;
  min_schedule?: string | null;
}

export interface SupportInput {
  enabled: boolean;
  beam_case: string;
  deflection_limit?: Quantity | null;
  allowable_stress?: Quantity | null;
  insulation_mass_per_length?: number | null;
  use_hydrotest_fill: boolean;
}

export interface InsulationInput {
  enabled: boolean;
  thickness?: Quantity | null;
  material?: string | null;
  conductivity?: number | null;
  ambient_temperature?: Quantity | null;
  emissivity: number;
  wind_speed?: number | null;
  h_surface_override?: number | null;
  touch_limit?: Quantity | null;
}

export interface SizingRequest {
  unit_system: UnitSystem;
  mode: SizingMode;
  phase: FluidPhase;
  tag?: string | null;
  fluid: FluidInput;
  flow?: FlowInput | null;
  line: LineInput;
  pipe?: { nps: string; schedule: string } | null;
  selection: SelectionInput;
  criteria: CriteriaInput;
  two_phase?: TwoPhaseInput | null;
  npsh?: NpshInput | null;
  pressure_design?: PressureDesignInput | null;
  support?: SupportInput | null;
  insulation?: InsulationInput | null;
}

export interface VerdictCheck {
  name: string;
  value: number | null;
  unit: string;
  limit_low: number | null;
  limit_high: number | null;
  status: VerdictStatus;
  basis: string;
}

export interface CandidateResult {
  pipe: {
    label: string;
    standard: string;
    od_mm: number;
    wall_mm: number;
    id_mm: number;
    id_in: number;
  };
  verdict: {
    overall: VerdictStatus;
    checks: VerdictCheck[];
  };
  hydraulics: {
    reynolds?: number | null;
    mach_outlet?: number | null;
    holdup_l?: number | null;
    equivalent_length_m: number;
    total_length_m: number;
    method?: string;
    correlation?: string;
    warnings?: string[];
  };
  display: {
    velocity: number;
    velocity_outlet?: number | null;
    dp_total: number;
    dp_per_100: number;
    p_outlet: number | null;
    dp_friction?: number | null;
    dp_fittings?: number | null;
    dp_static?: number | null;
    dp_equipment?: number | null;
    units: {
      velocity: string;
      dp: string;
      dp_per_length: string;
      pressure: string;
    };
  };
  k_total?: number;
  fittings?: Array<{
    label: string;
    quantity: number;
    k_each: number;
    k_total: number;
    equivalent_length_m: number;
    basis: string;
  }>;
}

export interface SizingResponse {
  tag?: string | null;
  selected: CandidateResult;
  comparison?: CandidateResult[];
  npsh?: {
    status: VerdictStatus;
    message: string;
    terms: Record<string, number>;
  } | null;
  pressure_design?: {
    error?: string;
    verdict: VerdictStatus;
    suggested_schedule?: string | null;
    display: {
      t_pressure: number;
      t_nominal_required: number;
      selected_wall: number;
      mawp: number;
      units: { wall: string; pressure: string };
    };
  } | null;
  insulation?: {
    heat_loss_w_per_m: number;
    surface_temp_c: number;
    h_total: number;
    h_convection: number;
    h_radiation: number;
    surface_resistance: number;
    ambient_c: number;
    thickness_mm: number;
    touch_status: VerdictStatus;
    touch_message: string;
    cui_risk: boolean;
    cui_message: string;
    h_basis: string;
    k_basis: string;
    layers: Array<{
      label: string;
      resistance: number;
      t_in_c: number;
      t_out_c: number;
    }>;
    sensitivity: Array<{
      h: number;
      heat_loss_w_per_m: number;
      surface_temp_c: number;
    }>;
  } | null;
  support?: {
    governed_by: 'deflection' | 'stress';
    cm: number;
    cd: number;
    stress_basis: string;
    deflection_limit_m: number;
    inertia_m4: number;
    modulus_m3: number;
    beam_case_label: string;
    fill_basis: string;
    load: {
      pipe_kg_per_m: number;
      fluid_kg_per_m: number;
      insulation_kg_per_m: number;
      total_kg_per_m: number;
      w_n_per_m: number;
    };
    display: {
      span: number;
      deflection_at_span_mm: number;
      stress_at_span: number;
      span_stress: number;
      span_deflection: number;
      allowable_stress: number;
      units: { length: string; stress: string };
    };
  } | null;
  fluid?: FluidPreview | null;
  line: {
    roughness_label: string;
    length_m: number;
  };
  mass_flow_kg_s: number;
  basis_note: string;
  warnings: string[];
}
