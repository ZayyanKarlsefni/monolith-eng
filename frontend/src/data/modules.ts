export interface ModuleDefinition {
  id: string;
  code: string;
  title: string;
  path: string;
  group: 'Process Hydraulics' | 'Valves & Relief' | 'Mechanical & Hygienic' | 'Batch & Acuan';
  standards: string;
  summary: string;
  activeInPhase1: boolean;
}

export const TOOLKIT_MODULES: ModuleDefinition[] = [
  {
    id: 'sizing',
    code: '01',
    title: 'Pipe Sizing Satu Line',
    path: '/app/sizing',
    group: 'Process Hydraulics',
    standards: 'ASME B36.10M / B36.19M, Crane TP-410, API RP 14E',
    summary:
      'Pemilihan ukuran pipa minimum atau check ukuran untuk liquid, gas, steam, dan two-phase beserta cek NPSHa, B31.3, support spacing, dan insulasi.',
    activeInPhase1: true,
  },
  {
    id: 'line',
    code: '02',
    title: 'Line Multi-Segmen',
    path: '/app/line',
    group: 'Process Hydraulics',
    standards: 'Darcy-Weisbach, Crane TP-410, Isothermal Marching',
    summary:
      'Hidraulik line seri dari titik A ke titik B dengan diameter, elevasi, dan fitting berbeda tiap segmen.',
    activeInPhase1: true,
  },
  {
    id: 'pump',
    code: '03',
    title: 'Pompa & Kurva Sistem',
    path: '/app/pump',
    group: 'Process Hydraulics',
    standards: 'API STD 610, Hydraulic Institute NPSH',
    summary:
      'Perhitungan TDH, kurva sistem vs kurva pompa, titik operasi, daya motor, serta margin NPSHa terhadap NPSHr.',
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
      'Sizing Kv/Cv multi-kasus untuk aliran liquid dan gas, termasuk deteksi choked flow, kavitasi, dan flashing.',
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
      'Sizing orifice PSV, skenario kebakaran, evaluasi rugi tekan inlet 3%, backpressure flare, dan dua-fasa HEM numerik.',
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
      'Sizing tube higienis (OD + wall gauge), evaluasi dead-leg L/D, drainabilitas, dan laju alir sanitasi.',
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
      'Perhitungan ketebalan dinding pipa lurus dan bend, tekanan uji hidrostatik, MAWP per schedule, dan rating flange.',
    activeInPhase1: true,
  },
  {
    id: 'batch',
    code: '08',
    title: 'Batch Line List',
    path: '/app/batch',
    group: 'Batch & Acuan',
    standards: 'CSV / XLSX Import & Export',
    summary:
      'Sizing serentak banyak line dari file line list dengan template CSV serta ekspor laporan berwarna ke XLSX dan CSV.',
    activeInPhase1: true,
  },
  {
    id: 'reference',
    code: '09',
    title: 'Referensi & Batasan',
    path: '/app/reference',
    group: 'Batch & Acuan',
    standards: 'ASME, API, IEC, CoolProp IAPWS-95',
    summary:
      'Ringkasan persamaan, sumber data, asumsi metode perhitungan, dan batasan engineering yang berlaku.',
    activeInPhase1: true,
  },
];
