import { useState } from 'react';
import { runPump } from '../api/client';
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
import type { PumpCurvePoint, PumpRequest, UnitSystem } from '../types/api';

interface PumpFormState {
  tag: string;
  unitSystem: UnitSystem;
  fluid: string;
  pVal: string;
  pUnit: string;
  tVal: string;
  tUnit: string;
  basis: 'volumetric' | 'mass';
  flowVal: string;
  flowUnit: string;
  srcP: string;
  srcPUnit: string;
  dstP: string;
  dstPUnit: string;
  srcZ: string;
  srcZUnit: string;
  dstZ: string;
  dstZUnit: string;
  effPct: string;
  meffPct: string;
  npshr: string;
  npshrUnit: string;
  bepFlow: string;
  bepUnit: string;
  curveQUnit: string;
  curveHUnit: string;
  curveText: string;
  sched: string;
  npsMax: string;
  lenUnit: string;
  dpUnit: string;
  suction: SegmentRowState[];
  discharge: SegmentRowState[];
}

const DEFAULT_PUMP_STATE: PumpFormState = {
  tag: '',
  unitSystem: 'SI',
  fluid: 'Water / Steam',
  pVal: '1',
  pUnit: 'barg',
  tVal: '40',
  tUnit: 'C',
  basis: 'volumetric',
  flowVal: '120',
  flowUnit: 'm3/h',
  srcP: '0.2',
  srcPUnit: 'barg',
  dstP: '3.5',
  dstPUnit: 'barg',
  srcZ: '2.5',
  srcZUnit: 'm',
  dstZ: '12',
  dstZUnit: 'm',
  effPct: '75',
  meffPct: '95',
  npshr: '3.0',
  npshrUnit: 'm',
  bepFlow: '130',
  bepUnit: 'm3/h',
  curveQUnit: 'm3/h',
  curveHUnit: 'm',
  curveText: '0 62\n60 60\n120 53 75 3.0\n150 46 72 4.2\n180 35 62 6.0',
  sched: '40',
  npsMax: '24',
  lenUnit: 'm',
  dpUnit: 'bar',
  suction: [
    {
      id: 'psuc-1',
      name: 'Tank to pump',
      nps: '8',
      schedule: '40',
      length: '15',
      elevation: '0',
      equipmentDp: '0',
      roughnessMaterial: '',
      fittings: [
        { id: 'psf-1', key: 'entrance_sharp', quantity: '1', beta: '', angleOrK: '' },
        { id: 'psf-2', key: 'elbow_90_lr', quantity: '2', beta: '', angleOrK: '' },
        { id: 'psf-3', key: 'gate_valve', quantity: '1', beta: '', angleOrK: '' },
        { id: 'psf-4', key: 'strainer_basket', quantity: '1', beta: '', angleOrK: '' },
      ],
    },
  ],
  discharge: [
    {
      id: 'pdis-1',
      name: 'Pump to rack',
      nps: '6',
      schedule: '40',
      length: '45',
      elevation: '0',
      equipmentDp: '0',
      roughnessMaterial: '',
      fittings: [
        { id: 'pdf-1', key: 'check_swing', quantity: '1', beta: '', angleOrK: '' },
        { id: 'pdf-2', key: 'gate_valve', quantity: '2', beta: '', angleOrK: '' },
        { id: 'pdf-3', key: 'elbow_90_lr', quantity: '5', beta: '', angleOrK: '' },
      ],
    },
    {
      id: 'pdis-2',
      name: 'Rack to vessel',
      nps: '6',
      schedule: '40',
      length: '220',
      elevation: '0',
      equipmentDp: '0.5',
      roughnessMaterial: '',
      fittings: [
        { id: 'pdf-4', key: 'elbow_90_lr', quantity: '8', beta: '', angleOrK: '' },
        { id: 'pdf-5', key: 'tee_run', quantity: '2', beta: '', angleOrK: '' },
      ],
    },
  ],
};

function fmt(v: number | null | undefined, nd = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(nd);
}

function parseCurvePoints(text: string): PumpCurvePoint[] {
  const pts: PumpCurvePoint[] = [];
  text.split(/\r?\n/).forEach((rawLine) => {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) return;
    const nums = line
      .split(/[\s,;]+/)
      .map(Number)
      .filter((n) => Number.isFinite(n));
    if (nums.length < 2) return;
    pts.push({
      flow: nums[0],
      head: nums[1],
      efficiency: nums.length > 2 ? nums[2] : null,
      npshr: nums.length > 3 ? nums[3] : null,
    });
  });
  return pts;
}

function PumpCurveChart({ disp }: { disp: any }) {
  const W = 640;
  const H = 300;
  const M = { l: 58, r: 16, t: 18, b: 42 };
  const sys: Array<{ flow: number; head: number }> = disp.system_curve ?? [];
  const pmp: Array<{ flow: number; head: number }> = disp.pump_curve ?? [];
  const all = [...sys, ...pmp];
  if (!all.length) return null;

  const x1 = Math.max(...all.map((p) => p.flow), 1) * 1.02;
  const y1 = Math.max(...all.map((p) => p.head), 1) * 1.08;
  const sx = (v: number) => M.l + (v / x1) * (W - M.l - M.r);
  const sy = (v: number) => H - M.b - (v / y1) * (H - M.t - M.b);
  const pathFrom = (pts: Array<{ flow: number; head: number }>) =>
    pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${sx(p.flow).toFixed(1)} ${sy(p.head).toFixed(1)}`).join(' ');

  const op = disp.operating_point;

  return (
    <div className="chart-box">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="System curve vs pump curve">
        {[0, 1, 2, 3, 4].map((i) => {
          const vy = (y1 * i) / 4;
          const y = sy(vy);
          const vx = (x1 * i) / 4;
          const x = sx(vx);
          return (
            <g key={i}>
              <line x1={M.l} y1={y} x2={W - M.r} y2={y} stroke="#9AA2A4" strokeDasharray="2 3" />
              <text x={M.l - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#586163">
                {vy.toFixed(0)}
              </text>
              <text x={x} y={H - M.b + 15} textAnchor="middle" fontSize="10" fill="#586163">
                {vx.toFixed(0)}
              </text>
            </g>
          );
        })}

        {pmp.length > 0 ? (
          <path d={pathFrom(pmp)} fill="none" stroke="#A84A44" strokeWidth="2.2" />
        ) : null}
        <path d={pathFrom(sys)} fill="none" stroke="#111415" strokeWidth="2" />

        {op ? (
          <g>
            <line
              x1={sx(op.flow)}
              y1={H - M.b}
              x2={sx(op.flow)}
              y2={sy(op.head)}
              stroke="#A84A44"
              strokeDasharray="3 3"
            />
            <circle cx={sx(op.flow)} cy={sy(op.head)} r="5" fill="#A84A44" stroke="#111415" strokeWidth="1.5" />
            <text x={sx(op.flow) + 8} y={sy(op.head) - 8} fontSize="11" fill="#111415">
              {op.flow.toFixed(1)} / {op.head.toFixed(1)}
            </text>
          </g>
        ) : null}

        <text x={M.l - 6} y={M.t + 2} textAnchor="end" fontSize="10" fill="#586163">
          {disp.units.head}
        </text>
        <text x={W - M.r} y={H - 6} textAnchor="end" fontSize="10" fill="#586163">
          {disp.units.flow}
        </text>

        <rect x={M.l + 8} y={M.t + 4} width="12" height="3" fill="#A84A44" />
        <text x={M.l + 25} y={M.t + 9} fontSize="10" fill="#111415">pump curve</text>
        <rect x={M.l + 114} y={M.t + 4} width="12" height="3" fill="#111415" />
        <text x={M.l + 131} y={M.t + 9} fontSize="10" fill="#111415">system curve</text>
      </svg>
    </div>
  );
}

export function PumpPage() {
  const { meta } = useMeta();
  const [state, setState, resetState] = usePersistentState<PumpFormState>(
    'pipe_toolkit.pump.v1',
    DEFAULT_PUMP_STATE
  );
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!meta) return null;

  const patch = (partial: Partial<PumpFormState>) =>
    setState((prev) => ({ ...prev, ...partial }));

  const flowUnits = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;

  const handleUnitSystemChange = (nextSys: UnitSystem) => {
    const s = meta.unit_sets[nextSys];
    const list = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const want = state.basis === 'mass' ? s.mass_flow : s.vol_flow;
    patch({
      unitSystem: nextSys,
      pUnit: s.pressure,
      srcPUnit: s.pressure,
      dstPUnit: s.pressure,
      tUnit: s.temperature,
      lenUnit: s.length,
      srcZUnit: s.length,
      dstZUnit: s.length,
      npshrUnit: s.length,
      curveHUnit: s.length,
      dpUnit: s.dp,
      bepUnit: s.vol_flow,
      curveQUnit: s.vol_flow,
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

  const handleSubmit = async () => {
    setLoading(true);
    setError(null);
    try {
      const bepVal = parseNumOrNull(state.bepFlow);
      const npshrVal = parseNumOrNull(state.npshr);
      const req: PumpRequest = {
        unit_system: state.unitSystem,
        tag: state.tag.trim() || null,
        fluid: {
          source: 'coolprop',
          name: state.fluid,
          pressure: { value: parseNumOrNull(state.pVal) ?? 0, unit: state.pUnit },
          temperature: { value: parseNumOrNull(state.tVal) ?? 0, unit: state.tUnit },
        },
        flow: {
          basis: state.basis,
          value: parseNumOrNull(state.flowVal) ?? 0,
          unit: state.flowUnit,
        },
        suction: serializeSegments(state.suction, state.lenUnit, state.dpUnit),
        discharge: serializeSegments(state.discharge, state.lenUnit, state.dpUnit),
        source_pressure: { value: parseNumOrNull(state.srcP) ?? 0, unit: state.srcPUnit },
        dest_pressure: { value: parseNumOrNull(state.dstP) ?? 0, unit: state.dstPUnit },
        source_level: { value: parseNumOrNull(state.srcZ) ?? 0, unit: state.srcZUnit },
        dest_level: { value: parseNumOrNull(state.dstZ) ?? 0, unit: state.dstZUnit },
        pump_efficiency: (parseNumOrNull(state.effPct) ?? 70) / 100,
        motor_efficiency: (parseNumOrNull(state.meffPct) ?? 95) / 100,
        npsh_required: npshrVal !== null ? { value: npshrVal, unit: state.npshrUnit } : null,
        curve: parseCurvePoints(state.curveText),
        curve_flow_unit: state.curveQUnit,
        curve_head_unit: state.curveHUnit,
        bep_flow: bepVal !== null ? { value: bepVal, unit: state.bepUnit } : null,
        selection: {
          schedule: state.sched,
          nps_max: state.npsMax,
          exclude_uncommon: true,
          neighbours: 0,
        },
      };
      const res = await runPump(req);
      setResult(res);
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Pump calculation failed.');
    } finally {
      setLoading(false);
    }
  };

  const disp = result?.display;
  const u = disp?.units;

  return (
    <div>
      <PrintHeader
        moduleTitle="03. Pump &amp; System Curve"
        tag={result?.tag ?? state.tag}
        unitSystem={state.unitSystem}
        standardRef="API STD 610, Hydraulic Institute NPSH"
      />

      <div className="page-head no-print">
        <div>
          <h1>03. Pump &amp; System Curve</h1>
          <p className="page-head-sub">
            Total Dynamic Head, system vs. pump head curve, operating point, API 610 motor power,
            and NPSHa.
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
          <h2 className="panel-title">Pump Parameters</h2>

          <FieldSection legend="General &amp; Fluid">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="pm-tag">Pump Tag</label>
                <input
                  id="pm-tag"
                  type="text"
                  value={state.tag}
                  placeholder="e.g. P-101A"
                  onChange={(e) => patch({ tag: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="pm-units">Unit System</label>
                <select
                  id="pm-units"
                  value={state.unitSystem}
                  onChange={(e) => handleUnitSystemChange(e.target.value as UnitSystem)}
                >
                  <option value="SI">SI</option>
                  <option value="US">US</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="pm-fluid">Fluid</label>
                <select
                  id="pm-fluid"
                  value={state.fluid}
                  onChange={(e) => patch({ fluid: e.target.value })}
                >
                  {meta.fluids.map((f) => (
                    <option key={f} value={f}>{f}</option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Fluid Pressure"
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
                <label className="field-label" htmlFor="pm-basis">Rated Flow Basis</label>
                <select
                  id="pm-basis"
                  value={state.basis}
                  onChange={(e) => handleBasisChange(e.target.value as 'volumetric' | 'mass')}
                >
                  <option value="volumetric">Volumetric</option>
                  <option value="mass">Mass</option>
                </select>
              </div>
              <QuantityField
                label="Rated Flow"
                value={state.flowVal}
                onValueChange={(v) => patch({ flowVal: v })}
                unit={state.flowUnit}
                onUnitChange={(u) => patch({ flowUnit: u })}
                units={flowUnits}
              />
            </div>
          </FieldSection>

          <FieldSection legend="Source &amp; Destination Vessels">
            <div className="form-grid">
              <QuantityField
                label="Source P"
                value={state.srcP}
                onValueChange={(v) => patch({ srcP: v })}
                unit={state.srcPUnit}
                onUnitChange={(u) => patch({ srcPUnit: u })}
                units={meta.units.pressure}
              />
              <QuantityField
                label="Destination P"
                value={state.dstP}
                onValueChange={(v) => patch({ dstP: v })}
                unit={state.dstPUnit}
                onUnitChange={(u) => patch({ dstPUnit: u })}
                units={meta.units.pressure}
              />
              <QuantityField
                label="Source Liquid Level (rel. pump)"
                value={state.srcZ}
                onValueChange={(v) => patch({ srcZ: v })}
                unit={state.srcZUnit}
                onUnitChange={(u) => patch({ srcZUnit: u })}
                units={meta.units.length}
              />
              <QuantityField
                label="Destination Liquid Level (rel. pump)"
                value={state.dstZ}
                onValueChange={(v) => patch({ dstZ: v })}
                unit={state.dstZUnit}
                onUnitChange={(u) => patch({ dstZUnit: u })}
                units={meta.units.length}
              />
            </div>
          </FieldSection>

          <FieldSection legend="Efficiency, NPSHr, &amp; Pump Curve">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="pm-eff">Pump Efficiency (%)</label>
                <input
                  id="pm-eff"
                  type="number"
                  step="any"
                  value={state.effPct}
                  onChange={(e) => patch({ effPct: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="pm-meff">Motor Efficiency (%)</label>
                <input
                  id="pm-meff"
                  type="number"
                  step="any"
                  value={state.meffPct}
                  onChange={(e) => patch({ meffPct: e.target.value })}
                />
              </div>
              <QuantityField
                label="NPSHr"
                value={state.npshr}
                onValueChange={(v) => patch({ npshr: v })}
                unit={state.npshrUnit}
                onUnitChange={(u) => patch({ npshrUnit: u })}
                units={meta.units.length}
              />
              <QuantityField
                label="BEP Flow (optional)"
                value={state.bepFlow}
                onValueChange={(v) => patch({ bepFlow: v })}
                unit={state.bepUnit}
                onUnitChange={(u) => patch({ bepUnit: u })}
                units={meta.units.vol_flow}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="pm-cq">Curve Flow Unit</label>
                <select
                  id="pm-cq"
                  value={state.curveQUnit}
                  onChange={(e) => patch({ curveQUnit: e.target.value })}
                >
                  {meta.units.vol_flow.map((v) => (
                    <option key={v} value={v}>{v}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="pm-ch">Curve Head Unit</label>
                <select
                  id="pm-ch"
                  value={state.curveHUnit}
                  onChange={(e) => patch({ curveHUnit: e.target.value })}
                >
                  {meta.units.length.map((v) => (
                    <option key={v} value={v}>{v}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="field-block" style={{ marginTop: 10 }}>
              <label className="field-label" htmlFor="pm-curve">
                Pump Curve Points (per line: flow head [efficiency%] [npshr])
              </label>
              <textarea
                id="pm-curve"
                rows={4}
                value={state.curveText}
                onChange={(e) => patch({ curveText: e.target.value })}
              />
            </div>
          </FieldSection>

          <FieldSection legend="Segment Defaults &amp; Suction / Discharge Lines">
            <div className="form-grid" style={{ marginBottom: 12 }}>
              <div className="field-block">
                <label className="field-label" htmlFor="pm-sched">Default Schedule</label>
                <select
                  id="pm-sched"
                  value={state.sched}
                  onChange={(e) => patch({ sched: e.target.value })}
                >
                  {SCHEDULES_ORDER.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="pm-npsmax">Maximum NPS</label>
                <select
                  id="pm-npsmax"
                  value={state.npsMax}
                  onChange={(e) => patch({ npsMax: e.target.value })}
                >
                  {meta.nps.map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="pm-lenunit">Length Unit</label>
                <select
                  id="pm-lenunit"
                  value={state.lenUnit}
                  onChange={(e) => patch({ lenUnit: e.target.value })}
                >
                  {meta.units.length.map((l) => (
                    <option key={l} value={l}>{l}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="pm-dpunit">Equipment dP Unit</label>
                <select
                  id="pm-dpunit"
                  value={state.dpUnit}
                  onChange={(e) => patch({ dpUnit: e.target.value })}
                >
                  {meta.units.dp.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>
            </div>

            <h3 className="sub-heading">Suction Line</h3>
            <SegmentListEditor
              meta={meta}
              rows={state.suction}
              onChange={(suction) => patch({ suction })}
              addLabel="+ Add suction segment"
            />

            <h3 className="sub-heading" style={{ marginTop: 16 }}>Discharge Line</h3>
            <SegmentListEditor
              meta={meta}
              rows={state.discharge}
              onChange={(discharge) => patch({ discharge })}
              addLabel="+ Add discharge segment"
            />
          </FieldSection>

          <div className="actions-bar">
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Calculating...' : 'Calculate Pump'}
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

        <section className="lc-panel" aria-live="polite">
          <h2 className="panel-title">Calculation Results</h2>
          {loading ? (
            <div className="empty-state">
              <h3>Calculating TDH &amp; system curve...</h3>
              <p>Evaluating suction/discharge friction losses and pump operating point.</p>
            </div>
          ) : error ? (
            <NoticeBox variant="err" title="Calculation failed">{error}</NoticeBox>
          ) : !result ? (
            <div className="empty-state">
              <h3>No pump results yet</h3>
              <p>Enter source/destination conditions and line segments, then click <strong>Calculate Pump</strong>.</p>
            </div>
          ) : (
            <>
              <div className="result-headline">
                <div>
                  <div className="headline-size">
                    {fmt(disp.head, 2)} <span className="kpi-unit">{u.head}</span>
                  </div>
                  <div className="headline-meta">
                    TDH at {fmt(disp.rated_flow, 1)} {u.flow} | motor rated{' '}
                    {fmt(disp.motor_rated_kw, 1)} kW
                    {result.tag ? ` | tag: ${result.tag}` : ''}
                  </div>
                </div>
                <VerdictBadge status={result.overall} />
              </div>

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Static head</div>
                  <div className="kpi-value">{fmt(disp.static_head, 2)} <span className="kpi-unit">{u.head}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Pressure head</div>
                  <div className="kpi-value">{fmt(disp.pressure_head, 2)} <span className="kpi-unit">{u.head}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Friction head</div>
                  <div className="kpi-value">{fmt(disp.friction_head, 2)} <span className="kpi-unit">{u.head}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Shaft power</div>
                  <div className="kpi-value">{fmt(disp.shaft_kw, 2)} <span className="kpi-unit">kW</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Motor rated</div>
                  <div className="kpi-value">{fmt(disp.motor_rated_kw, 1)} <span className="kpi-unit">kW</span></div>
                </div>
                {disp.npsha !== null && disp.npsha !== undefined ? (
                  <div className="kpi-card">
                    <div className="kpi-label">NPSHa</div>
                    <div className="kpi-value">{fmt(disp.npsha, 2)} <span className="kpi-unit">{u.head}</span></div>
                  </div>
                ) : null}
              </div>

              <h3 className="result-section-title">Checks</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>Check</th>
                      <th>Status</th>
                      <th>Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(result.checks ?? []).map((c: any, idx: number) => (
                      <tr key={`${c.name}-${idx}`}>
                        <td>{c.name}</td>
                        <td><VerdictBadge status={c.status} /></td>
                        <td>{c.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <h3 className="result-section-title">Total Dynamic Head Breakdown</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>Term</th>
                      <th className="num">{u.head}</th>
                      <th>Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>Pressure head (P dest - P src)</td>
                      <td className="num">{fmt(disp.pressure_head, 3)}</td>
                      <td>Pressure differential between destination and source vessels</td>
                    </tr>
                    <tr>
                      <td>Static head (z dest - z src)</td>
                      <td className="num">{fmt(disp.static_head, 3)}</td>
                      <td>Liquid elevation difference relative to pump centerline</td>
                    </tr>
                    <tr>
                      <td>Suction friction loss</td>
                      <td className="num">{fmt(disp.h_f_suction, 3)}</td>
                      <td>Friction + fittings + equipment on suction side</td>
                    </tr>
                    <tr>
                      <td>Discharge friction loss</td>
                      <td className="num">{fmt(disp.h_f_discharge, 3)}</td>
                      <td>Friction + fittings + equipment on discharge side</td>
                    </tr>
                    <tr className="is-selected">
                      <td>Total dynamic head</td>
                      <td className="num">{fmt(disp.head, 3)}</td>
                      <td>Required pump total head</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              {disp.system_curve?.length ? (
                <>
                  <h3 className="result-section-title">System Curve vs. Pump Curve</h3>
                  <PumpCurveChart disp={disp} />
                </>
              ) : null}

              <h3 className="result-section-title">Power</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>Term</th>
                      <th className="num">kW</th>
                      <th>Basis</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>Hydraulic power</td>
                      <td className="num">{fmt(result.power.hydraulic_w / 1000, 3)}</td>
                      <td>rho * g * Q * H</td>
                    </tr>
                    <tr>
                      <td>Shaft power</td>
                      <td className="num">{fmt(result.power.shaft_w / 1000, 3)}</td>
                      <td>hydraulic power / pump efficiency ({(result.power.pump_efficiency * 100).toFixed(0)}%)</td>
                    </tr>
                    <tr>
                      <td>Motor input power</td>
                      <td className="num">{fmt(result.power.motor_input_w / 1000, 3)}</td>
                      <td>shaft power / motor efficiency ({(result.power.motor_efficiency * 100).toFixed(0)}%)</td>
                    </tr>
                    <tr>
                      <td>Minimum rated motor</td>
                      <td className="num">{fmt(result.power.motor_rated_w / 1000, 3)}</td>
                      <td>{result.power.margin_basis} (x{result.power.margin_factor.toFixed(2)})</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              {(['suction_line', 'discharge_line'] as const).map((lineKey) => {
                const ln = result[lineKey];
                if (!ln || !ln.segments?.length) return null;
                return (
                  <details key={lineKey} className="details-box">
                    <summary>
                      {lineKey === 'suction_line' ? 'Suction segments' : 'Discharge segments'} (
                      {ln.segments.length} segments, dP{' '}
                      {fmt(lineKey === 'suction_line' ? disp.suction_dp : disp.discharge_dp, 4)}{' '}
                      {u.dp})
                    </summary>
                    <div className="lc-table-wrap" style={{ marginTop: 8 }}>
                      <table className="lc-table">
                        <thead>
                          <tr>
                            <th>Segment</th>
                            <th>Size</th>
                            <th className="num">L (m)</th>
                            <th className="num">v (m/s)</th>
                            <th className="num">Sum K</th>
                            <th className="num">dP (bar)</th>
                            <th>Verdict</th>
                          </tr>
                        </thead>
                        <tbody>
                          {ln.segments.map((s: any, idx: number) => (
                            <tr key={`${s.name}-${idx}`}>
                              <td>{s.name}</td>
                              <td>{s.pipe.label}</td>
                              <td className="num">{fmt(s.length_m, 1)}</td>
                              <td className="num">{fmt(s.velocity_in, 3)}</td>
                              <td className="num">{fmt(s.k_total, 2)}</td>
                              <td className="num">{fmt(s.dp_total_pa / 1e5, 4)}</td>
                              <td><VerdictBadge status={s.verdict} /></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </details>
                );
              })}

              {(result.warnings ?? []).map((w: string, idx: number) => (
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
