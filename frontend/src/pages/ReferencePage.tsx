import { NoticeBox } from '../components/ui/NoticeBox';

const BASIS_ROWS: Array<[string, string]> = [
  ['Pipe dimensions (OD, wall, ID)', 'ASME B36.10M (carbon/alloy), ASME B36.19M (stainless, S schedules)'],
  ['Friction factor', 'Colebrook-White (turbulent), 64/Re (laminar), interpolation in transition zone Re 2000-4000'],
  ['Straight pipe pressure drop', 'Darcy-Weisbach'],
  ['Fittings & valves', 'Crane TP-410, K = (L/D) * f_T; reducers/expanders follow Crane geometric formulas'],
  ['Gas / steam flow', 'Isothermal compressible flow equations with choked flow and Mach number checks'],
  ['Two-phase flow', 'Beggs & Brill (1973) + Payne (1979) correction; alternatives: Lockhart-Martinelli/Chisholm and homogeneous no-slip'],
  ['Erosional velocity', 'API RP 14E, Ve = C / sqrt(rho)'],
  ['Fluid properties', 'CoolProp (water and steam use IAPWS-95 equation of state)'],
  ['Velocity & dP limits', 'Ludwig Vol. 1, GPSA Section 17, Perry Section 6 (industry guidelines, not code mandates)'],
  ['Multi-segment line', 'Segment-by-segment pressure marching; gas density is updated isothermally along the line'],
  ['Pump hydraulics', 'TDH = dP/(rho*g) + dz + suction & discharge friction; motor margin per API STD 610; POR 80-110% BEP'],
  ['Control valve', 'IEC 60534-2-1: Kv based on water at 1 bar dP, expansion factor Y, Fp, choked flow, cavitation, and flashing checks'],
  ['PSV sizing', 'API STD 520 Part I & II, API STD 526 orifices, API STD 521 fire & flare backpressure, plus numerical two-phase HEM'],
  ['NPSH margin', 'Hydraulic Institute / API 610: minimum margin = max(1.0 m, 10% NPSHr)'],
  ['Wall thickness & flanges', 'ASME B31.3 para. 304.1.2(a), Y factor Table 304.1.1, bends para. 304.2.1, hydrotest para. 345.4.2, ASME B16.5 flanges'],
  ['Supports & insulation', 'Beam bending theory (deflection & bending stress) and cylindrical radial conduction + radiation + CUI check'],
];

export function ReferencePage() {
  return (
    <div>
      <div className="page-head">
        <div>
          <h1>09. References &amp; Limits</h1>
          <p className="page-head-sub">
            Governing equations, engineering standards, and design assumptions across all modules.
          </p>
        </div>
      </div>

      <section className="lc-panel">
        <h2 className="panel-title">Calculation Basis &amp; Standards</h2>
        <div className="lc-table-wrap">
          <table className="lc-table">
            <thead>
              <tr>
                <th>Aspect</th>
                <th>Reference</th>
              </tr>
            </thead>
            <tbody>
              {BASIS_ROWS.map(([aspect, ref]) => (
                <tr key={aspect}>
                  <td style={{ width: '30%', fontWeight: 'var(--weight-medium)' }}>{aspect}</td>
                  <td>{ref}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div style={{ marginTop: 18 }}>
          <NoticeBox variant="info" title="Clarification on ASME B31 Codes">
            ASME B31.1 and B31.3 do not govern hydraulic pipe size selection. Those codes govern
            mechanical pressure design (wall thickness, pressure ratings, and allowable stresses).
            Velocity and pressure drop limits come from industry practice and must be verified
            against your project piping specifications.
          </NoticeBox>

          <NoticeBox variant="warn" title="Engineering Limits to Keep in Mind">
            <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
              <li>
                Single-line Pipe Sizing models a uniform pipe segment at inlet conditions. Use
                Multi-Segment Line Hydraulics for lines with diameter changes or elevation profiles.
              </li>
              <li>
                Two-phase correlations are empirical with typical pressure drop uncertainty of
                +-20-50%. Treat results as screening rather than a substitute for a dynamic multiphase
                simulator.
              </li>
              <li>
                Gas flow is modeled isothermally. High-velocity expansion or heavily insulated lines
                approach adiabatic behavior.
              </li>
              <li>
                Allowable stress entries marked indicative in <code>data/allowable_stress.json</code>{' '}
                must be verified against your project&apos;s edition of ASME B31.3 Table A-1.
              </li>
            </ul>
          </NoticeBox>
        </div>
      </section>
    </div>
  );
}
