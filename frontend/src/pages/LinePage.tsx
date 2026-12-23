import { useRef, useState } from 'react';
import { runLine } from '../api/client';
import { parseNumOrNull, SCHEDULES_ORDER } from '../components/shared/FittingListEditor';
import {
  SegmentListEditor,
  serializeSegments,
  type SegmentRowState,
} from '../components/shared/SegmentListEditor';
import { FieldSection } from '../components/ui/FieldSection';
import { NoticeBox } from '../components/ui/NoticeBox';
import { PrintHeader } from '../components/ui/PrintHeader';
import { QuantityField } from '../components/ui/QuantityField';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { useMeta } from '../context/MetaContext';
import { usePersistentState } from '../hooks/usePersistentState';
import type { FluidPhase, LineRequest, UnitSystem } from '../types/api';

interface LineFormState {
  tag: string;
  unitSystem: UnitSystem;
  phase: FluidPhase;
  service: string;
  fluid: string;
  pVal: string;
  pUnit: string;
  tVal: string;
  tUnit: string;
  basis: 'volumetric' | 'mass';
  flowVal: string;
  flowUnit: string;
  sched: string;
  npsMax: string;
  lenUnit: string;
  dpUnit: string;
  segments: SegmentRowState[];
}

const DEFAULT_LINE_STATE: LineFormState = {
  tag: '',
  unitSystem: 'SI',
  phase: 'liquid',
  service: 'pump_discharge',
  fluid: 'Water / Steam',
  pVal: '8',
  pUnit: 'barg',
  tVal: '40',
  tUnit: 'C',
  basis: 'volumetric',
  flowVal: '120',
  flowUnit: 'm3/h',
  sched: '40',
  npsMax: '24',
  lenUnit: 'm',
  dpUnit: 'bar',
  segments: [
    {
      id: 'lseg-1',
      name: 'Pump to rack',
      nps: '6',
      schedule: '40',
      length: '45',
      elevation: '8',
      equipmentDp: '0',
      roughnessMaterial: '',
      fittings: [
        { id: 'lf-1', key: 'check_swing', quantity: '1', beta: '', angleOrK: '' },
        { id: 'lf-2', key: 'gate_valve', quantity: '2', beta: '', angleOrK: '' },
        { id: 'lf-3', key: 'elbow_90_lr', quantity: '5', beta: '', angleOrK: '' },
      ],
    },
    {
      id: 'lseg-2',
      name: 'Along rack',
      nps: '6',
      schedule: '40',
      length: '180',
      elevation: '0',
      equipmentDp: '0',
      roughnessMaterial: '',
      fittings: [{ id: 'lf-4', key: 'elbow_90_lr', quantity: '6', beta: '', angleOrK: '' }],
    },
    {
      id: 'lseg-3',
      name: 'Drop to vessel',
      nps: '4',
      schedule: '40',
      length: '30',
      elevation: '-6',
      equipmentDp: '0.4',
      roughnessMaterial: '',
      fittings: [{ id: 'lf-5', key: 'elbow_90_lr', quantity: '3', beta: '', angleOrK: '' }],
    },
  ],
};

function fmt(v: number | null | undefined, nd = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(nd);
}

function PressureProfileChart({ data }: { data: any }) {
  const W = 640;
  const H = 200;
  const M = { l: 56, r: 16, t: 16, b: 34 };
  const pts: Array<{ x: number; y: number }> = [{ x: 0, y: data.display.p_inlet }];
  (data.display.segments ?? []).forEach((s: any) => {
    pts.push({ x: s.cumulative_length, y: s.p_out });
  });
  const xs = pts.map((p) => p.x);
  const ys = pts.map((p) => p.y);
  const x1 = Math.max(...xs, 1);
  let y0 = Math.min(...ys);
  let y1 = Math.max(...ys);
  if (y1 - y0 < 1e-9) y1 = y0 + 1;
  const pad = (y1 - y0) * 0.1;
  y0 -= pad;
  y1 += pad;

  const sx = (v: number) => M.l + (v / x1) * (W - M.l - M.r);
  const sy = (v: number) => H - M.b - ((v - y0) / (y1 - y0)) * (H - M.t - M.b);
  const pathD = pts
    .map((p, i) => `${i === 0 ? 'M' : 'L'}${sx(p.x).toFixed(1)} ${sy(p.y).toFixed(1)}`)
    .join(' ');

  return (
    <div className="chart-box">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Line pressure profile chart">
        {[0, 1, 2, 3, 4].map((i) => {
          const val = y0 + ((y1 - y0) * i) / 4;
          const y = sy(val);
          return (
            <g key={i}>
              <line
                x1={M.l}
                y1={y}
                x2={W - M.r}
                y2={y}
                stroke="#767570"
                strokeDasharray="2 3"
              />
              <text x={M.l - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#6E6E6E">
                {val.toFixed(2)}
              </text>
            </g>
          );
        })}
        <path d={pathD} fill="none" stroke="#FF4D2D" strokeWidth="2.2" />
        {pts.map((p, i) => (
          <g key={i}>
            <circle cx={sx(p.x)} cy={sy(p.y)} r="3.5" fill="#121212" />
            {i > 0 ? (
              <text x={sx(p.x)} y={H - M.b + 14} textAnchor="middle" fontSize="10" fill="#6E6E6E">
                {p.x.toFixed(0)}
              </text>
            ) : null}
          </g>
        ))}
        <text x={M.l - 6} y={M.t + 2} textAnchor="end" fontSize="10" fill="#6E6E6E">
          {data.display.units.pressure}
        </text>
        <text x={W - M.r} y={H - 4} textAnchor="end" fontSize="10" fill="#6E6E6E">
          cumulative length ({data.display.units.length})
        </text>
      </svg>
    </div>
  );
}

export function LinePage() {
  const { meta } = useMeta();
  const [state, setState, resetState] = usePersistentState<LineFormState>(
    'pipe_toolkit.line.v2',
    DEFAULT_LINE_STATE
  );
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const resultsRef = useRef<HTMLElement | null>(null);

  if (!meta) return null;

  const patch = (partial: Partial<LineFormState>) =>
    setState((prev) => ({ ...prev, ...partial }));

  const flowUnits = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;

  const handleUnitSystemChange = (nextSys: UnitSystem) => {
    const s = meta.unit_sets[nextSys];
    const list = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const want = state.basis === 'mass' ? s.mass_flow : s.vol_flow;
    patch({
      unitSystem: nextSys,
      pUnit: s.pressure,
      tUnit: s.temperature,
      lenUnit: s.length,
      dpUnit: s.dp,
      flowUnit: list.includes(want) ? want : list[0],
    });
  };

  const handleBasisChange = (nextBasis: 'volumetric' | 'mass') => {
    const s = meta.unit_sets[state.unitSystem];
    const list = nextBasis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const want = nextBasis === 'mass' ? s.mass_flow : s.vol_flow;
    patch({
      basis: nextBasis,
      flowUnit: list.includes(want) ? want : list[0],
    });
  };

  const executeLine = async (targetState: LineFormState) => {
    setLoading(true);
    setError(null);
    try {
      const req: LineRequest = {
        unit_system: targetState.unitSystem,
        tag: targetState.tag.trim() || null,
        phase: targetState.phase,
        fluid: {
          source: 'coolprop',
          name: targetState.fluid,
          pressure: { value: parseNumOrNull(targetState.pVal) ?? 0, unit: targetState.pUnit },
          temperature: { value: parseNumOrNull(targetState.tVal) ?? 0, unit: targetState.tUnit },
        },
        flow: {
          basis: targetState.basis,
          value: parseNumOrNull(targetState.flowVal) ?? 0,
          unit: targetState.flowUnit,
        },
        criteria: { service: targetState.service },
        selection: {
          schedule: targetState.sched,
          nps_max: targetState.npsMax,
          exclude_uncommon: true,
          neighbours: 0,
        },
        segments: serializeSegments(targetState.segments, targetState.lenUnit, targetState.dpUnit),
      };
      const res = await runLine(req);
      setResult(res);
      if (window.innerWidth <= 1080) {
        window.requestAnimationFrame(() => {
          resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
      }
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Line calculation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = () => executeLine(state);

  const handleRunSample = () => {
    const sampleState: LineFormState = { ...DEFAULT_LINE_STATE, tag: 'LINE-104-CS' };
    setState(sampleState);
    executeLine(sampleState);
  };

  const disp = result?.display;
  const u = disp?.units;
  const totDp = disp && Math.abs(disp.dp_total) > 1e-12 ? disp.dp_total : null;
  const allWarnings: string[] = result
    ? [
        ...(result.warnings ?? []),
        ...(result.segments ?? []).flatMap((seg: any) =>
          (seg.warnings ?? []).map((w: string) => `[${seg.name}] ${w}`)
        ),
      ]
    : [];

  return (
    <div>
      <PrintHeader
        moduleTitle="02. Multi-Segment Line Hydraulics"
        tag={result?.tag ?? state.tag}
        unitSystem={state.unitSystem}
        standardRef="Darcy-Weisbach, Crane TP-410, Isothermal Marching"
      />

      <div className="page-head no-print">
        <div>
          <h1>02. Multi-Segment Line Hydraulics</h1>
          <p className="page-head-sub">
            Segment-by-segment pressure marching from point A to B (for gases, fluid density is
            updated isothermally along the line).
          </p>
        </div>
      </div>

      <div className="sizing-layout">
        <form
          className="lc-panel sizing-input-col"
          onSubmit={(e) => {
            e.preventDefault();
            handleSubmit();
          }}
        >
          <h2 className="panel-title">Line Parameters</h2>

          <FieldSection legend="General">
            <div className="form-grid form-grid-2">
              <div className="field-block">
                <label className="field-label" htmlFor="ln-tag">Tag / Line Number</label>
                <input
                  id="ln-tag"
                  type="text"
                  value={state.tag}
                  placeholder="e.g. LINE-A-B"
                  onChange={(e) => patch({ tag: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="ln-units">Unit System</label>
                <select
                  id="ln-units"
                  value={state.unitSystem}
                  onChange={(e) => handleUnitSystemChange(e.target.value as UnitSystem)}
                >
                  <option value="SI">SI</option>
                  <option value="US">US</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="ln-phase">Phase</label>
                <select
                  id="ln-phase"
                  value={state.phase}
                  onChange={(e) => patch({ phase: e.target.value as FluidPhase })}
                >
                  <option value="liquid">Liquid</option>
                  <option value="gas">Gas / vapor</option>
                  <option value="steam">Steam</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="ln-service">Service (Criteria)</label>
                <select
                  id="ln-service"
                  value={state.service}
                  onChange={(e) => patch({ service: e.target.value })}
                >
                  {meta.services.map((s) => (
                    <option key={s.key} value={s.key}>
                      {s.label} [{s.phase}]
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </FieldSection>

          <FieldSection legend="Fluid &amp; Flow Rate">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="ln-fluid">Fluid</label>
                <select
                  id="ln-fluid"
                  value={state.fluid}
                  onChange={(e) => patch({ fluid: e.target.value })}
                >
                  {meta.fluids.map((f) => (
                    <option key={f} value={f}>{f}</option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Inlet Pressure"
                value={state.pVal}
                onValueChange={(v) => patch({ pVal: v })}
                unit={state.pUnit}
                onUnitChange={(u) => patch({ pUnit: u })}
                units={meta.units.pressure}
              />
              <QuantityField
                label="Temperature"
                value={state.tVal}
                onValueChange={(v) => patch({ tVal: v })}
                unit={state.tUnit}
                onUnitChange={(u) => patch({ tUnit: u })}
                units={meta.units.temperature}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="ln-basis">Flow Basis</label>
                <select
                  id="ln-basis"
                  value={state.basis}
                  onChange={(e) => handleBasisChange(e.target.value as 'volumetric' | 'mass')}
                >
                  <option value="volumetric">Volumetric</option>
                  <option value="mass">Mass</option>
                </select>
              </div>
              <QuantityField
                label="Flow"
                value={state.flowVal}
                onValueChange={(v) => patch({ flowVal: v })}
                unit={state.flowUnit}
                onUnitChange={(u) => patch({ flowUnit: u })}
                units={flowUnits}
              />
            </div>
          </FieldSection>

          <FieldSection legend="Segment Defaults &amp; Units">
            <div className="form-grid form-grid-2">
              <div className="field-block">
                <label className="field-label" htmlFor="ln-sched">Default Schedule</label>
                <select
                  id="ln-sched"
                  value={state.sched}
                  onChange={(e) => patch({ sched: e.target.value })}
                >
                  {SCHEDULES_ORDER.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="ln-npsmax">Maximum NPS</label>
                <select
                  id="ln-npsmax"
                  value={state.npsMax}
                  onChange={(e) => patch({ npsMax: e.target.value })}
                >
                  {meta.nps.map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="ln-lenunit">Length &amp; Elevation Unit</label>
                <select
                  id="ln-lenunit"
                  value={state.lenUnit}
                  onChange={(e) => patch({ lenUnit: e.target.value })}
                >
                  {meta.units.length.map((l) => (
                    <option key={l} value={l}>{l}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="ln-dpunit">Equipment dP Unit</label>
                <select
                  id="ln-dpunit"
                  value={state.dpUnit}
                  onChange={(e) => patch({ dpUnit: e.target.value })}
                >
                  {meta.units.dp.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>
            </div>
          </FieldSection>

          <FieldSection legend="Segment List (In Order)">
            <SegmentListEditor
              meta={meta}
              rows={state.segments}
              lenUnit={state.lenUnit}
              dpUnit={state.dpUnit}
              onChange={(segments) => patch({ segments })}
            />
          </FieldSection>

          <div className="actions-bar">
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Calculating...' : 'Calculate Line'}
            </button>
            <button
              type="button"
              className="btn btn-surface"
              disabled={loading}
              onClick={() => {
                resetState();
                setResult(null);
                setError(null);
              }}
            >
              Reset Defaults
            </button>
            {result ? (
              <button type="button" className="btn btn-surface" onClick={() => window.print()}>
                Print Datasheet
              </button>
            ) : null}
          </div>
        </form>

        <section ref={resultsRef} className="lc-panel" aria-live="polite">
          <h2 className="panel-title">Calculation Results</h2>
          {loading ? (
            <div className="empty-state">
              <h3>Calculating line profile...</h3>
              <p>Evaluating sequential pipe segments and CoolProp fluid properties.</p>
            </div>
          ) : error ? (
            <NoticeBox variant="err" title="Calculation failed">{error}</NoticeBox>
          ) : !result ? (
            <div className="empty-state">
              <h3>Ready to march line pressure</h3>
              <p>
                Configure pipe segments from inlet to outlet on the left panel, run the current
                line immediately, or evaluate the default multi-segment route.
              </p>
              <div className="empty-state-actions">
                <button type="button" className="btn btn-primary btn-sm" onClick={handleSubmit}>
                  Calculate Line
                </button>
                <button type="button" className="btn btn-sm" onClick={handleRunSample}>
                  Sample: Pump → Rack → Vessel
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="result-headline">
                <div>
                  <div className="headline-size">
                    {fmt(disp.dp_total, 4)} <span className="kpi-unit">{u.dp}</span>
                  </div>
                  <div className="headline-meta">
                    {result.segments.length} segments | {fmt(disp.total_length, 1)} {u.length} straight +{' '}
                    {fmt(disp.total_equivalent_length, 1)} {u.length} equivalent | elevation{' '}
                    {disp.total_elevation >= 0 ? '+' : ''}
                    {fmt(disp.total_elevation, 1)} {u.length}
                    {result.tag ? ` | tag: ${result.tag}` : ''}
                  </div>
                </div>
                <VerdictBadge status={result.overall_verdict} />
              </div>

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Inlet P</div>
                  <div className="kpi-value">{fmt(disp.p_inlet, 3)} <span className="kpi-unit">{u.pressure}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Outlet P</div>
                  <div className="kpi-value">{fmt(disp.p_outlet, 3)} <span className="kpi-unit">{u.pressure}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Max velocity</div>
                  <div className="kpi-value">{fmt(disp.velocity_max, 2)} <span className="kpi-unit">{u.velocity}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Governing segment</div>
                  <div className="kpi-value" style={{ fontSize: 13 }}>{result.governing_segment}</div>
                </div>
              </div>

              <h3 className="result-section-title">Segment Breakdown</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Segment</th>
                      <th>Size</th>
                      <th className="num">L ({u.length})</th>
                      <th className="num">dz</th>
                      <th className="num">Sum K</th>
                      <th className="num">v in</th>
                      <th className="num">v out</th>
                      <th className="num">dP ({u.dp})</th>
                      <th className="num">{u.dp_per_length}</th>
                      <th className="num">P out</th>
                      <th>Verdict</th>
                    </tr>
                  </thead>
                  <tbody>
                    {disp.segments.map((s: any, idx: number) => (
                      <tr
                        key={`${s.name}-${idx}`}
                        className={s.name === result.governing_segment ? 'is-selected' : undefined}
                      >
                        <td>{idx + 1}</td>
                        <td>{s.name}</td>
                        <td>{s.label}</td>
                        <td className="num">{fmt(s.length, 1)}</td>
                        <td className="num">{s.elevation >= 0 ? '+' : ''}{fmt(s.elevation, 1)}</td>
                        <td className="num">{fmt(result.segments[idx]?.k_total, 2)}</td>
                        <td className="num">{fmt(s.velocity_in, 3)}</td>
                        <td className="num">{fmt(s.velocity_out, 3)}</td>
                        <td className="num">{fmt(s.dp_total, 4)}</td>
                        <td className="num">{fmt(s.dp_per_100, 4)}</td>
                        <td className="num">{fmt(s.p_out, 3)}</td>
                        <td><VerdictBadge status={s.verdict} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <h3 className="result-section-title">Pressure Drop Breakdown</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>Component</th>
                      <th className="num">{u.dp}</th>
                      <th className="num">%</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      ['Straight pipe friction', disp.dp_friction],
                      ['Fittings & valves', disp.dp_fittings],
                      ['Elevation (static)', disp.dp_static],
                      ['Inline equipment', disp.dp_equipment],
                    ].map(([k, v]: any) => (
                      <tr key={k}>
                        <td>{k}</td>
                        <td className="num">{fmt(v, 5)}</td>
                        <td className="num">{totDp ? fmt((v / totDp) * 100, 1) : '-'}</td>
                      </tr>
                    ))}
                    <tr className="is-selected">
                      <td>Total</td>
                      <td className="num">{fmt(disp.dp_total, 5)}</td>
                      <td className="num">100</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <h3 className="result-section-title">Pressure Profile Along Line</h3>
              <PressureProfileChart data={result} />

              {allWarnings.map((w, idx) => (
                <NoticeBox key={`${w}-${idx}`} variant="warn">{w}</NoticeBox>
              ))}

              <details className="details-box">
                <summary>Calculation basis</summary>
                <div className="preview-strip">{result.basis_note}</div>
              </details>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
