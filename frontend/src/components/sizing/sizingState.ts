import type {
  FittingInput,
  FluidPhase,
  MetaResponse,
  Quantity,
  SizingMode,
  SizingRequest,
  UnitSystem,
} from '../../types/api';

export interface FittingRowState {
  id: string;
  key: string;
  quantity: string;
  beta: string;
  angleOrK: string;
}

export interface SizingFormState {
  tag: string;
  unitSystem: UnitSystem;
  mode: SizingMode;
  phase: FluidPhase;

  // Fluid (single-phase or quality two-phase)
  fluidSource: 'coolprop' | 'manual';
  fluidName: string;
  pVal: string;
  pUnit: string;
  tVal: string;
  tUnit: string;
  rhoVal: string;
  rhoUnit: string;
  muVal: string;
  muUnit: string;

  // Flow
  flowBasis: 'volumetric' | 'mass';
  flowVal: string;
  flowUnit: string;

  // Two-phase
  tpCorr: 'beggs_brill' | 'lockhart_martinelli' | 'homogeneous';
  tpDef: 'separate' | 'quality';
  tpX: string;
  tpSigma: string;
  tplSource: 'manual' | 'coolprop';
  tplName: string;
  tplRho: string;
  tplMu: string;
  tplP: string;
  tplPUnit: string;
  tplT: string;
  tplTUnit: string;
  tplFlow: string;
  tplFlowUnit: string;
  tplBasis: 'mass' | 'volumetric';
  tpgName: string;
  tpgP: string;
  tpgPUnit: string;
  tpgT: string;
  tpgTUnit: string;
  tpgFlow: string;
  tpgFlowUnit: string;
  tpgBasis: 'mass' | 'volumetric';

  // Line & fittings
  lenVal: string;
  lenUnit: string;
  elevVal: string;
  elevUnit: string;
  roughness: string;
  eqdpVal: string;
  eqdpUnit: string;
  fittings: FittingRowState[];

  // Size selection
  selSched: string;
  selNps: string;
  npsMin: string;
  npsMax: string;
  exclUncommon: boolean;

  // Criteria & overrides
  service: string;
  ovVmin: string;
  ovVmax: string;
  ovDp100: string;
  ovDpTot: string;
  ovMach: string;
  ovC: string;

  // Optional NPSH
  npshOn: boolean;
  npshP: string;
  npshPUnit: string;
  npshH: string;
  npshHUnit: string;
  npshR: string;
  npshRUnit: string;

  // Optional Pressure Design B31.3
  pdOn: boolean;
  pdP: string;
  pdPUnit: string;
  pdT: string;
  pdTUnit: string;
  pdMat: string;
  pdWeld: string;
  pdCa: string;
  pdCaUnit: string;
  pdMinSch: string;

  // Optional Support Spacing
  supOn: boolean;
  supCase: string;
  supDefl: string;
  supDeflUnit: string;
  supS: string;
  supSUnit: string;
  supIns: string;
  supHydro: boolean;

  // Optional Insulation & Heat Loss
  insOn: boolean;
  insMat: string;
  insTh: string;
  insThUnit: string;
  insK: string;
  insAmb: string;
  insAmbUnit: string;
  insClad: string;
  insWind: string;
  insTouch: string;
  insTouchUnit: string;
  insH: string;
}

export const DEFAULT_SIZING_STATE: SizingFormState = {
  tag: '',
  unitSystem: 'SI',
  mode: 'compare',
  phase: 'liquid',

  fluidSource: 'coolprop',
  fluidName: 'Water / Steam',
  pVal: '10',
  pUnit: 'barg',
  tVal: '40',
  tUnit: 'C',
  rhoVal: '',
  rhoUnit: 'kg/m3',
  muVal: '',
  muUnit: 'cP',

  flowBasis: 'volumetric',
  flowVal: '120',
  flowUnit: 'm3/h',

  tpCorr: 'beggs_brill',
  tpDef: 'separate',
  tpX: '0.15',
  tpSigma: '0.02',
  tplSource: 'manual',
  tplName: 'Water / Steam',
  tplRho: '850',
  tplMu: '4',
  tplP: '25',
  tplPUnit: 'bara',
  tplT: '40',
  tplTUnit: 'C',
  tplFlow: '60',
  tplFlowUnit: 't/h',
  tplBasis: 'mass',
  tpgName: 'Methane',
  tpgP: '25',
  tpgPUnit: 'bara',
  tpgT: '40',
  tpgTUnit: 'C',
  tpgFlow: '6',
  tpgFlowUnit: 't/h',
  tpgBasis: 'mass',

  lenVal: '250',
  lenUnit: 'm',
  elevVal: '0',
  elevUnit: 'm',
  roughness: 'Commercial / carbon steel (new)',
  eqdpVal: '0',
  eqdpUnit: 'bar',
  fittings: [
    { id: 'fit-1', key: 'elbow_90_lr', quantity: '8', beta: '', angleOrK: '' },
    { id: 'fit-2', key: 'gate_valve', quantity: '2', beta: '', angleOrK: '' },
  ],

  selSched: '40',
  selNps: '6',
  npsMin: '',
  npsMax: '24',
  exclUncommon: true,

  service: 'pump_discharge',
  ovVmin: '',
  ovVmax: '',
  ovDp100: '',
  ovDpTot: '',
  ovMach: '',
  ovC: '',

  npshOn: false,
  npshP: '',
  npshPUnit: 'barg',
  npshH: '3',
  npshHUnit: 'm',
  npshR: '',
  npshRUnit: 'm',

  pdOn: false,
  pdP: '',
  pdPUnit: 'barg',
  pdT: '',
  pdTUnit: 'C',
  pdMat: 'A106-B',
  pdWeld: 'seamless',
  pdCa: '3',
  pdCaUnit: 'mm',
  pdMinSch: '',

  supOn: false,
  supCase: 'continuous_3',
  supDefl: '2.5',
  supDeflUnit: 'mm',
  supS: '',
  supSUnit: 'MPa',
  supIns: '0',
  supHydro: false,

  insOn: false,
  insMat: 'mineral_wool',
  insTh: '50',
  insThUnit: 'mm',
  insK: '',
  insAmb: '25',
  insAmbUnit: 'C',
  insClad: '0.9',
  insWind: '0',
  insTouch: '60',
  insTouchUnit: 'C',
  insH: '',
};

export function parseNum(raw: string): number | null {
  const s = raw.trim();
  if (!s) return null;
  const v = Number(s);
  return Number.isFinite(v) ? v : null;
}

function makeQty(raw: string, unit: string): Quantity | null {
  const v = parseNum(raw);
  return v === null ? null : { value: v, unit };
}

export function applyUnitSystemDefaults(
  prev: SizingFormState,
  unitSystem: UnitSystem,
  meta: MetaResponse
): SizingFormState {
  const s = meta.unit_sets[unitSystem];
  const bulkMass = unitSystem === 'SI' ? 't/h' : 'lb/h';
  const pickFlow = (basis: 'volumetric' | 'mass', massDefault?: string) => {
    if (basis === 'mass') {
      const list = meta.units.mass_flow;
      const want = massDefault ?? s.mass_flow;
      return list.includes(want) ? want : s.mass_flow;
    }
    const list = meta.units.vol_flow;
    return list.includes(s.vol_flow) ? s.vol_flow : list[0];
  };

  return {
    ...prev,
    unitSystem,
    pUnit: s.pressure,
    tUnit: s.temperature,
    rhoUnit: s.density,
    muUnit: s.viscosity,
    lenUnit: s.length,
    elevUnit: s.length,
    eqdpUnit: s.dp,
    npshPUnit: s.pressure,
    npshHUnit: s.length,
    npshRUnit: s.length,
    flowUnit: pickFlow(prev.flowBasis),
    tplFlowUnit: pickFlow(prev.tplBasis, bulkMass),
    tpgFlowUnit: pickFlow(prev.tpgBasis, bulkMass),
  };
}

export function buildSizingRequest(
  st: SizingFormState,
  meta: MetaResponse
): SizingRequest {
  const s = meta.unit_sets[st.unitSystem];
  const fittings: FittingInput[] = st.fittings
    .map((row) => {
      const qtyInt = parseInt(row.quantity || '1', 10);
      const isRed = row.key.startsWith('reducer_') || row.key.startsWith('expander_');
      const out: FittingInput = { key: row.key, quantity: Number.isFinite(qtyInt) ? qtyInt : 0 };
      const betaVal = parseNum(row.beta);
      const angVal = parseNum(row.angleOrK);
      if (isRed) {
        if (betaVal !== null) out.beta = betaVal;
        if (angVal !== null) out.angle_deg = angVal;
      } else if (angVal !== null) {
        out.k_override = angVal;
      }
      return out;
    })
    .filter((f) => f.quantity > 0);

  const req: SizingRequest = {
    unit_system: st.unitSystem,
    mode: st.mode,
    phase: st.phase,
    tag: st.tag.trim() || null,
    fluid: {
      source: st.fluidSource,
      name: st.fluidName,
      pressure: makeQty(st.pVal, st.pUnit),
      temperature: makeQty(st.tVal, st.tUnit),
      ...(makeQty(st.rhoVal, st.rhoUnit) ? { density: makeQty(st.rhoVal, st.rhoUnit) } : {}),
      ...(makeQty(st.muVal, st.muUnit) ? { viscosity: makeQty(st.muVal, st.muUnit) } : {}),
    },
    flow: {
      basis: st.flowBasis,
      value: parseNum(st.flowVal) ?? 0,
      unit: st.flowUnit,
    },
    line: {
      length: makeQty(st.lenVal, st.lenUnit) ?? { value: 0, unit: 'm' },
      elevation_change: makeQty(st.elevVal, st.elevUnit),
      roughness_material: st.roughness,
      equipment_dp: makeQty(st.eqdpVal, st.eqdpUnit),
      fittings,
    },
    selection: {
      schedule: st.selSched,
      nps_min: st.npsMin || null,
      nps_max: st.npsMax,
      exclude_uncommon: st.exclUncommon,
      neighbours: 2,
    },
    criteria: {
      service: st.service,
    },
  };

  if (st.mode === 'check') {
    req.pipe = { nps: st.selNps, schedule: st.selSched };
  }

  const ovVmin = parseNum(st.ovVmin);
  const ovVmax = parseNum(st.ovVmax);
  const ovDp100 = parseNum(st.ovDp100);
  const ovDpTot = parseNum(st.ovDpTot);
  const ovMach = parseNum(st.ovMach);
  const ovC = parseNum(st.ovC);
  if (ovVmin !== null) req.criteria.v_min = { value: ovVmin, unit: s.velocity };
  if (ovVmax !== null) req.criteria.v_max = { value: ovVmax, unit: s.velocity };
  if (ovDp100 !== null) req.criteria.dp_per_100m_max = { value: ovDp100, unit: s.dp_per_length };
  if (ovDpTot !== null) req.criteria.dp_total_max = { value: ovDpTot, unit: s.dp };
  if (ovMach !== null) req.criteria.mach_max = ovMach;
  if (ovC !== null) req.criteria.erosional_c = ovC;

  if (st.phase === 'twophase') {
    req.two_phase = {
      correlation: st.tpCorr,
      definition: st.tpDef,
      surface_tension_n_per_m: parseNum(st.tpSigma) ?? 0.02,
      payne_correction: true,
    };

    if (st.tpDef === 'quality') {
      req.two_phase.vapor_quality = parseNum(st.tpX);
    } else {
      // Do not send density/viscosity when CoolProp is selected, or backend treats them as overrides.
      if (st.tplSource === 'manual') {
        req.two_phase.liquid = {
          source: 'manual',
          name: st.tplName,
          density: { value: parseNum(st.tplRho) ?? 0, unit: 'kg/m3' },
          viscosity: { value: parseNum(st.tplMu) ?? 0, unit: 'cP' },
        };
      } else {
        req.two_phase.liquid = {
          source: 'coolprop',
          name: st.tplName,
          pressure: makeQty(st.tplP, st.tplPUnit),
          temperature: makeQty(st.tplT, st.tplTUnit),
        };
      }

      req.two_phase.gas = {
        source: 'coolprop',
        name: st.tpgName,
        pressure: makeQty(st.tpgP, st.tpgPUnit),
        temperature: makeQty(st.tpgT, st.tpgTUnit),
      };

      req.two_phase.liquid_flow = {
        basis: st.tplBasis,
        value: parseNum(st.tplFlow) ?? 0,
        unit: st.tplFlowUnit,
      };
      req.two_phase.gas_flow = {
        basis: st.tpgBasis,
        value: parseNum(st.tpgFlow) ?? 0,
        unit: st.tpgFlowUnit,
      };

      req.flow = null;
      req.fluid = {
        source: 'manual',
        name: 'n/a',
        density: { value: 1, unit: 'kg/m3' },
        viscosity: { value: 1, unit: 'cP' },
      };
    }
  }

  if (st.npshOn) {
    req.npsh = {
      enabled: true,
      vessel_pressure: makeQty(st.npshP, st.npshPUnit),
      static_head: makeQty(st.npshH, st.npshHUnit),
      npsh_required: makeQty(st.npshR, st.npshRUnit),
    };
  }

  if (st.pdOn) {
    req.pressure_design = {
      enabled: true,
      design_pressure: makeQty(st.pdP, st.pdPUnit),
      design_temperature: makeQty(st.pdT, st.pdTUnit),
      material: { source: 'database', material_id: st.pdMat },
      weld_type: st.pdWeld,
      corrosion_allowance: makeQty(st.pdCa, st.pdCaUnit),
      min_schedule: st.pdMinSch || null,
    };
  }

  if (st.supOn) {
    req.support = {
      enabled: true,
      beam_case: st.supCase,
      deflection_limit: makeQty(st.supDefl, st.supDeflUnit),
      allowable_stress: makeQty(st.supS, st.supSUnit),
      insulation_mass_per_length: parseNum(st.supIns),
      use_hydrotest_fill: st.supHydro,
    };
  }

  if (st.insOn) {
    req.insulation = {
      enabled: true,
      material: st.insMat,
      conductivity: parseNum(st.insK),
      thickness: makeQty(st.insTh, st.insThUnit),
      ambient_temperature: makeQty(st.insAmb, st.insAmbUnit),
      emissivity: parseFloat(st.insClad),
      wind_speed: parseNum(st.insWind),
      h_surface_override: parseNum(st.insH),
      touch_limit: makeQty(st.insTouch, st.insTouchUnit),
    };
  }

  return req;
}
