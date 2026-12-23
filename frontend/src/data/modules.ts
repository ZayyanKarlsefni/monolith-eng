export interface ModuleDefinition {
  id: string;
  code: string;
  title: string;
  path: string;
  group: 'Process Hydraulics' | 'Valves & Relief' | 'Mechanical & Hygienic' | 'Batch & Reference';
  standards: string;
  summary: string;
  activeInPhase1: boolean;
}

export const TOOLKIT_MODULES: ModuleDefinition[] = [
  {
    id: 'sizing',
    code: '01',
    title: 'Single-Line Pipe Sizing',
    path: '/app/sizing',
    group: 'Process Hydraulics',
    standards: 'ASME B36.10M / B36.19M, Crane TP-410, API RP 14E',
    summary:
      'Minimum pipe size selection or line check for liquid, gas, steam, and two-phase flow with NPSHa, ASME B31.3, support spacing, and insulation checks.',
    activeInPhase1: true,
  },
  {
    id: 'line',
    code: '02',
    title: 'Multi-Segment Line Hydraulics',
    path: '/app/line',
    group: 'Process Hydraulics',
    standards: 'Darcy-Weisbach, Crane TP-410, Isothermal Marching',
    summary:
      'Series line hydraulics from point A to point B with distinct pipe diameters, elevations, and fittings per segment.',
    activeInPhase1: true,
  },
  {
    id: 'pump',
    code: '03',
    title: 'Pump & System Curve',
    path: '/app/pump',
    group: 'Process Hydraulics',
    standards: 'API STD 610, Hydraulic Institute NPSH',
    summary:
      'Total dynamic head (TDH), system vs. pump head curve, operating duty point, shaft/motor power, and NPSHa vs. NPSHr margin.',
    activeInPhase1: true,
  },
  {
    id: 'cv',
    code: '04',
    title: 'Control Valve Sizing',
    path: '/app/cv',
    group: 'Valves & Relief',
    standards: 'IEC 60534-2-1',
    summary:
      'Multi-case Kv/Cv sizing for liquid and gas service, including choked flow, cavitation, and flashing detection.',
    activeInPhase1: true,
  },
  {
    id: 'psv',
    code: '05',
    title: 'PSV & Flare',
    path: '/app/psv',
    group: 'Valves & Relief',
    standards: 'API STD 520 Part I & II, API STD 521, API 526',
    summary:
      'PSV orifice sizing, fire-case relief, 3% inlet pressure drop check, flare backpressure, and numerical two-phase HEM sizing.',
    activeInPhase1: true,
  },
  {
    id: 'sanitary',
    code: '06',
    title: 'Sanitary Tube (BPE)',
    path: '/app/sanitary',
    group: 'Mechanical & Hygienic',
    standards: 'ASME BPE',
    summary:
      'Hygienic tubing sizing (OD + wall gauge), dead-leg L/D verification, drainability slope, and CIP/SIP velocity check.',
    activeInPhase1: true,
  },
  {
    id: 'thickness',
    code: '07',
    title: 'Wall Thickness B31.3',
    path: '/app/thickness',
    group: 'Mechanical & Hygienic',
    standards: 'ASME B31.3 para. 304.1.2, ASME B16.5',
    summary:
      'Straight pipe and bend wall thickness calculation, hydrostatic test pressure, schedule MAWP comparison, and flange P-T rating.',
    activeInPhase1: true,
  },
  {
    id: 'batch',
    code: '08',
    title: 'Batch Line List',
    path: '/app/batch',
    group: 'Batch & Reference',
    standards: 'CSV / XLSX Import & Export',
    summary:
      'Simultaneous multi-line sizing from line-list spreadsheets with downloadable CSV templates and styled XLSX/CSV engineering reports.',
    activeInPhase1: true,
  },
  {
    id: 'reference',
    code: '09',
    title: 'References & Limits',
    path: '/app/reference',
    group: 'Batch & Reference',
    standards: 'ASME, API, IEC, CoolProp IAPWS-95',
    summary:
      'Summary of governing equations, physical property correlations, design assumptions, and applicable engineering limits.',
    activeInPhase1: true,
  },
];
