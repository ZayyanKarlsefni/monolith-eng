import { useEffect, useState } from 'react';
import { fetchCvMeta, runCv } from '../api/client';
import { parseNumOrNull, SCHEDULES_ORDER } from '../components/shared/FittingListEditor';
import { FieldSection } from '../components/ui/FieldSection';
import { NoticeBox } from '../components/ui/NoticeBox';
import { PrintHeader } from '../components/ui/PrintHeader';
import { QuantityField } from '../components/ui/QuantityField';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { useMeta } from '../context/MetaContext';
import { usePersistentState } from '../hooks/usePersistentState';
import type { ControlValveRequest, UnitSystem } from '../types/api';

interface CvCaseRow {
  id: string;
  name: string;
  flow: string;
  unit: string;
  p1: string;
  p2: string;
  fr: string;
}

interface CvFormState {
  tag: string;
  unitSystem: UnitSystem;
  phase: 'liquid' | 'gas' | 'steam';
  fluid: string;
  tVal: string;
  tUnit: string;
  pUnit: string;
  pvVal: string;
  pvUnit: string;
  basis: 'volumetric' | 'mass';
  valveStyle: string;
  characteristic: 'linear' | 'equal_percentage' | 'quick_opening';
  rangeability: string;
  kvRated: string;
  valveNps: string;
  pipeNps: string;
  pipeSched: string;
  flOverride: string;
  xtOverride: string;
  kc: string;
  cases: CvCaseRow[];
}

const DEFAULT_CV_STATE: CvFormState = {
  tag: '',
  unitSystem: 'SI',
  phase: 'liquid',
  fluid: 'Water / Steam',
  tVal: '40',
  tUnit: 'C',
  pUnit: 'bara',
  pvVal: '',
  pvUnit: 'bara',
  basis: 'volumetric',
  valveStyle: 'globe_parabolic_open',
  characteristic: 'equal_percentage',
  rangeability: '50',
  kvRated: '',
  valveNps: '',
  pipeNps: '4',
  pipeSched: '40',
  flOverride: '',
  xtOverride: '',
  kc: '',
  cases: [
    { id: 'cv-1', name: 'minimum', flow: '30', unit: 'm3/h', p1: '12.0', p2: '9.0', fr: '' },
    { id: 'cv-2', name: 'normal', flow: '90', unit: 'm3/h', p1: '11.5', p2: '8.5', fr: '' },
    { id: 'cv-3', name: 'maximum', flow: '130', unit: 'm3/h', p1: '11.0', p2: '8.0', fr: '' },
  ],
};

const RISK_BADGE: Record<string, 'PASS' | 'WARN' | 'FAIL'> = {
  none: 'PASS',
  incipient: 'WARN',
  severe: 'FAIL',
  flashing: 'FAIL',
};

const RISK_LABEL: Record<string, string> = {
  none: 'safe',
  incipient: 'incipient cavitation',
  severe: 'severe cavitation',
  flashing: 'flashing',
};

function fmt(v: number | null | undefined, nd = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(nd);
}

export function ControlValvePage() {
  const { meta } = useMeta();
  const [cvMeta, setCvMeta] = useState<any>(null);
  const [cvMetaErr, setCvMetaErr] = useState<string | null>(null);
  const [state, setState, resetState] = usePersistentState<CvFormState>(
    'pipe_toolkit.cv.v1',
    DEFAULT_CV_STATE
  );
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchCvMeta(controller.signal)
      .then((d) => setCvMeta(d))
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setCvMetaErr(err instanceof Error ? err.message : 'Failed to load control valve metadata.');
      });
    return () => controller.abort();
  }, []);

  if (!meta) return null;

  const patch = (partial: Partial<CvFormState>) =>
    setState((prev) => ({ ...prev, ...partial }));

  const flowUnits = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;

  const handleUnitSystemChange = (nextSys: UnitSystem) => {
    const s = meta.unit_sets[nextSys];
    const pAbs = s.pressure === 'barg' ? 'bara' : 'psia';
    const list = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const defUnit = state.basis === 'mass' ? s.mass_flow : s.vol_flow;
    patch({
      unitSystem: nextSys,
      pUnit: pAbs,
      pvUnit: pAbs,
      tUnit: s.temperature,
      cases: state.cases.map((c) => ({
        ...c,
        unit: list.includes(c.unit) ? c.unit : defUnit,
      })),
    });
  };

  const handleBasisChange = (nextBasis: 'volumetric' | 'mass') => {
    const s = meta.unit_sets[state.unitSystem];
    const list = nextBasis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const defUnit = nextBasis === 'mass' ? s.mass_flow : s.vol_flow;
    patch({
      basis: nextBasis,
      cases: state.cases.map((c) => ({
        ...c,
        unit: list.includes(c.unit) ? c.unit : defUnit,
      })),
    });
  };

  const updateCase = (id: string, change: Partial<CvCaseRow>) => {
    patch({
      cases: state.cases.map((c) => (c.id === id ? { ...c, ...change } : c)),
    });
  };

  const addCase = () => {
    const s = meta.unit_sets[state.unitSystem];
    const defUnit = state.basis === 'mass' ? s.mass_flow : s.vol_flow;
    patch({
      cases: [
        ...state.cases,
        {
          id: `cv-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          name: '',
          flow: '',
          unit: flowUnits.includes(defUnit) ? defUnit : flowUnits[0],
          p1: '',
          p2: '',
          fr: '',
        },
      ],
    });
  };

  const handleSubmit = async () => {
    setLoading(true);
    setError(null);
    try {
      const pvVal = parseNumOrNull(state.pvVal);
      const validCases = state.cases
        .map((c) => {
          const f = parseNumOrNull(c.flow);
          const p1 = parseNumOrNull(c.p1);
          const p2 = parseNumOrNull(c.p2);
          if (f === null || p1 === null || p2 === null) return null;
          return {
            name: c.name.trim() || 'case',
            flow: { basis: state.basis, value: f, unit: c.unit },
            p1: { value: p1, unit: state.pUnit },
            p2: { value: p2, unit: state.pUnit },
            fr: parseNumOrNull(c.fr),
          };
        })
        .filter((x): x is NonNullable<typeof x> => x !== null);

      const req: ControlValveRequest = {
        unit_system: state.unitSystem,
        tag: state.tag.trim() || null,
        phase: state.phase,
        fluid: {
          source: 'coolprop',
          name: state.fluid,
          temperature: { value: parseNumOrNull(state.tVal) ?? 0, unit: state.tUnit },
        },
        cases: validCases,
        valve_style: state.valveStyle,
        characteristic: state.characteristic,
        rangeability: parseNumOrNull(state.rangeability) ?? 50,
        pipe_schedule: state.pipeSched,
        ...(pvVal !== null ? { vapour_pressure: { value: pvVal, unit: state.pvUnit } } : {}),
        ...(state.valveNps ? { valve_nps: state.valveNps } : {}),
        ...(state.pipeNps ? { pipe_nps: state.pipeNps } : {}),
        ...(parseNumOrNull(state.kvRated) !== null ? { kv_rated: parseNumOrNull(state.kvRated) } : {}),
        ...(parseNumOrNull(state.flOverride) !== null
          ? { fl_override: parseNumOrNull(state.flOverride) }
          : {}),
        ...(parseNumOrNull(state.xtOverride) !== null
          ? { xt_override: parseNumOrNull(state.xtOverride) }
          : {}),
        ...(parseNumOrNull(state.kc) !== null ? { kc: parseNumOrNull(state.kc) } : {}),
      };
      const res = await runCv(req);
      setResult(res);
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Control valve calculation failed.');
    } finally {
      setLoading(false);
    }
  };

  const activeStyle = (cvMeta?.styles ?? []).find((x: any) => x.key === state.valveStyle);
  const disp = result?.display;
  const u = disp?.units;
  const kvMax = disp?.cases?.length
    ? Math.max(...disp.cases.map((c: any) => c.kv))
    : 0;
  const allWarnings: string[] = result
    ? [
        ...(result.warnings ?? []),
        ...(result.cases ?? []).flatMap((c: any) =>
          (c.warnings ?? []).map((w: string) => `[${c.name}] ${w}`)
        ),
      ]
    : [];

  return (
    <div>
      <PrintHeader
        moduleTitle="04. Control Valve Sizing"
        tag={result?.tag ?? state.tag}
        unitSystem={state.unitSystem}
        standardRef="IEC 60534-2-1"
      />

      <div className="page-head no-print">
        <div>
          <h1>04. Control Valve Sizing</h1>
          <p className="page-head-sub">
            Multi-case Kv and Cv sizing per IEC 60534-2-1 with choked flow, cavitation, and flashing
            checks.
          </p>
        </div>
      </div>

      {cvMetaErr ? <NoticeBox variant="err">{cvMetaErr}</NoticeBox> : null}

      <div className="sizing-layout">
        <form
          className="lc-panel sizing-input-col"
          onSubmit={(e) => {
            e.preventDefault();
            handleSubmit();
          }}
        >
          <h2 className="panel-title">Control Valve Parameters</h2>

          <FieldSection legend="General &amp; Fluid">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="cv-tag">Valve Tag</label>
                <input
                  id="cv-tag"
                  type="text"
                  value={state.tag}
                  placeholder="e.g. FCV-101"
                  onChange={(e) => patch({ tag: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-units">Unit System</label>
                <select
                  id="cv-units"
                  value={state.unitSystem}
                  onChange={(e) => handleUnitSystemChange(e.target.value as UnitSystem)}
                >
                  <option value="SI">SI</option>
                  <option value="US">US</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-phase">Phase</label>
                <select
                  id="cv-phase"
                  value={state.phase}
                  onChange={(e) => patch({ phase: e.target.value as CvFormState['phase'] })}
                >
                  <option value="liquid">Liquid</option>
                  <option value="gas">Gas / vapor</option>
                  <option value="steam">Steam</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-fluid">Fluid</label>
                <select
                  id="cv-fluid"
                  value={state.fluid}
                  onChange={(e) => patch({ fluid: e.target.value })}
                >
                  {meta.fluids.map((f) => (
                    <option key={f} value={f}>{f}</option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Temperature"
                value={state.tVal}
                onValueChange={(v) => patch({ tVal: v })}
                unit={state.tUnit}
                onUnitChange={(u) => patch({ tUnit: u })}
                units={meta.units.temperature}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="cv-punit">Pressure Unit (P1, P2)</label>
                <select
                  id="cv-punit"
                  value={state.pUnit}
                  onChange={(e) => patch({ pUnit: e.target.value })}
                >
                  {meta.units.pressure.map((p) => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Pvap Override"
                hint="blank = CoolProp"
                value={state.pvVal}
                onValueChange={(v) => patch({ pvVal: v })}
                unit={state.pvUnit}
                onUnitChange={(u) => patch({ pvUnit: u })}
                units={meta.units.pressure}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="cv-basis">Flow Basis</label>
                <select
                  id="cv-basis"
                  value={state.basis}
                  onChange={(e) => handleBasisChange(e.target.value as 'volumetric' | 'mass')}
                >
                  <option value="volumetric">Volumetric</option>
                  <option value="mass">Mass</option>
                </select>
              </div>
            </div>
          </FieldSection>

          <FieldSection legend="Flow Cases">
            {state.cases.length > 0 ? (
              <div className="cv-legend" aria-hidden="true">
                <span>Case</span>
                <span>Flow</span>
                <span>Unit</span>
                <span>P1</span>
                <span>P2</span>
                <span>FR</span>
                <span>Remove</span>
              </div>
            ) : null}

            {state.cases.map((c, idx) => (
              <div key={c.id} className="cv-case-row">
                <input
                  type="text"
                  aria-label={`Case ${idx + 1} name`}
                  placeholder="case name"
                  value={c.name}
                  onChange={(e) => updateCase(c.id, { name: e.target.value })}
                />
                <input
                  type="number"
                  step="any"
                  aria-label={`Case ${idx + 1} flow`}
                  placeholder="flow"
                  value={c.flow}
                  onChange={(e) => updateCase(c.id, { flow: e.target.value })}
                />
                <select
                  aria-label={`Case ${idx + 1} flow unit`}
                  value={c.unit}
                  onChange={(e) => updateCase(c.id, { unit: e.target.value })}
                >
                  {flowUnits.map((u) => (
                    <option key={u} value={u}>{u}</option>
                  ))}
                </select>
                <input
                  type="number"
                  step="any"
                  aria-label={`Case ${idx + 1} P1`}
                  placeholder="P1"
                  value={c.p1}
                  onChange={(e) => updateCase(c.id, { p1: e.target.value })}
                />
                <input
                  type="number"
                  step="any"
                  aria-label={`Case ${idx + 1} P2`}
                  placeholder="P2"
                  value={c.p2}
                  onChange={(e) => updateCase(c.id, { p2: e.target.value })}
                />
                <input
                  type="number"
                  step="any"
                  min="0"
                  max="1"
                  aria-label={`Case ${idx + 1} FR factor`}
                  placeholder="FR"
                  value={c.fr}
                  onChange={(e) => updateCase(c.id, { fr: e.target.value })}
                />
                <button
                  type="button"
                  className="btn btn-surface btn-sm"
                  aria-label={`Remove case ${idx + 1}`}
                  onClick={() => patch({ cases: state.cases.filter((x) => x.id !== c.id) })}
                >
                  x
                </button>
              </div>
            ))}

            <button type="button" className="btn btn-surface btn-sm" onClick={addCase}>
              + Add case
            </button>
          </FieldSection>

          <FieldSection legend="Valve Style &amp; Pipe Geometry">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="cv-style">Valve Style</label>
                <select
                  id="cv-style"
                  value={state.valveStyle}
                  onChange={(e) => patch({ valveStyle: e.target.value })}
                >
                  {(cvMeta?.styles ?? []).map((s: any) => (
                    <option key={s.key} value={s.key}>
                      {s.label} (FL {s.fl.toFixed(2)}, xT {s.xt.toFixed(2)})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-char">Characteristic</label>
                <select
                  id="cv-char"
                  value={state.characteristic}
                  onChange={(e) =>
                    patch({ characteristic: e.target.value as CvFormState['characteristic'] })
                  }
                >
                  {Object.entries(cvMeta?.characteristics ?? {}).map(([k, v]: any) => (
                    <option key={k} value={k}>{v}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-range">Rangeability</label>
                <input
                  id="cv-range"
                  type="number"
                  step="any"
                  value={state.rangeability}
                  onChange={(e) => patch({ rangeability: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-kvrated">Kv Rated (optional)</label>
                <input
                  id="cv-kvrated"
                  type="number"
                  step="any"
                  placeholder="for % opening check"
                  value={state.kvRated}
                  onChange={(e) => patch({ kvRated: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-vnps">Valve NPS</label>
                <select
                  id="cv-vnps"
                  value={state.valveNps}
                  onChange={(e) => patch({ valveNps: e.target.value })}
                >
                  <option value="">(unspecified)</option>
                  {meta.nps.map((n) => (
                    <option key={n} value={n}>{n}"</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-pnps">Pipe NPS</label>
                <select
                  id="cv-pnps"
                  value={state.pipeNps}
                  onChange={(e) => patch({ pipeNps: e.target.value })}
                >
                  <option value="">(unspecified)</option>
                  {meta.nps.map((n) => (
                    <option key={n} value={n}>{n}"</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="cv-psch">Pipe Schedule</label>
                <select
                  id="cv-psch"
                  value={state.pipeSched}
                  onChange={(e) => patch({ pipeSched: e.target.value })}
                >
                  {SCHEDULES_ORDER.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
            </div>

            {activeStyle ? (
              <div className="preview-strip">
                {`FL = ${activeStyle.fl} | xT = ${activeStyle.xt} | Fd = ${activeStyle.fd}`}
                {activeStyle.note ? `\n${activeStyle.note}` : ''}
                {'\nTypical values per valve style; use vendor datasheet values for final design.'}
              </div>
            ) : null}

            <details className="details-box">
              <summary>Override FL, xT, and Kc</summary>
              <div className="form-grid" style={{ marginTop: 8 }}>
                <div className="field-block">
                  <label className="field-label" htmlFor="cv-fl">FL override</label>
                  <input
                    id="cv-fl"
                    type="number"
                    step="any"
                    value={state.flOverride}
                    onChange={(e) => patch({ flOverride: e.target.value })}
                  />
                </div>
                <div className="field-block">
                  <label className="field-label" htmlFor="cv-xt">xT override</label>
                  <input
                    id="cv-xt"
                    type="number"
                    step="any"
                    value={state.xtOverride}
                    onChange={(e) => patch({ xtOverride: e.target.value })}
                  />
                </div>
                <div className="field-block">
                  <label className="field-label" htmlFor="cv-kc">Kc (incipient cavitation)</label>
                  <input
                    id="cv-kc"
                    type="number"
                    step="any"
                    value={state.kc}
                    onChange={(e) => patch({ kc: e.target.value })}
                  />
                </div>
              </div>
            </details>
          </FieldSection>

          <div className="actions-bar">
            <button type="submit" className="btn btn-primary" disabled={loading || !cvMeta}>
              {loading ? 'Calculating...' : 'Calculate Control Valve'}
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
              <h3>Calculating Kv / Cv...</h3>
              <p>Evaluating all flow cases per IEC 60534-2-1.</p>
            </div>
          ) : error ? (
            <NoticeBox variant="err" title="Calculation failed">{error}</NoticeBox>
          ) : !result ? (
            <div className="empty-state">
              <h3>No control valve results yet</h3>
              <p>Enter flow cases (flow, P1, P2), then click <strong>Calculate Control Valve</strong>.</p>
            </div>
          ) : (
            <>
              <div className="result-headline">
                <div>
                  <div className="headline-size">Kv {fmt(kvMax, 2)}</div>
                  <div className="headline-meta">
                    Cv {fmt(kvMax * 1.156, 2)} at governing case | {result.style.label}
                    {result.tag ? ` | tag: ${result.tag}` : ''}
                  </div>
                </div>
                <VerdictBadge status={result.overall} />
              </div>

              {disp.suggested_kv_rated ? (
                <NoticeBox variant="info">
                  Suggested min Kv rated <strong>{fmt(disp.suggested_kv_rated, 2)}</strong> (Cv{' '}
                  {fmt(disp.suggested_cv_rated, 2)}) - {result.suggestion.basis}
                </NoticeBox>
              ) : null}

              <h3 className="result-section-title">Case Summary</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>Case</th>
                      <th className="num">Flow</th>
                      <th className="num">P1 ({u.pressure})</th>
                      <th className="num">P2 ({u.pressure})</th>
                      <th className="num">dP ({u.dp})</th>
                      <th className="num">Kv</th>
                      <th className="num">Cv</th>
                      <th className="num">Fp</th>
                      <th className="num">FR</th>
                      <th className="num">{result.phase === 'liquid' ? 'sigma' : 'Y'}</th>
                      <th>Choked</th>
                      <th>Condition</th>
                      {disp.kv_rated ? <th className="num">Opening</th> : null}
                    </tr>
                  </thead>
                  <tbody>
                    {disp.cases.map((c: any, idx: number) => (
                      <tr key={`${c.name}-${idx}`}>
                        <td>{c.name}</td>
                        <td className="num">{fmt(c.flow, 2)}</td>
                        <td className="num">{fmt(c.p1, 3)}</td>
                        <td className="num">{fmt(c.p2, 3)}</td>
                        <td className="num">{fmt(c.dp, 4)}</td>
                        <td className="num">{fmt(c.kv, 3)}</td>
                        <td className="num">{fmt(c.cv, 3)}</td>
                        <td className="num">{fmt(c.fp, 4)}</td>
                        <td className="num">
                          {c.fr !== null && c.fr !== undefined ? (
                            fmt(c.fr, 3)
                          ) : c.fr_needed ? (
                            <VerdictBadge status="FAIL" label="required" />
                          ) : (
                            '-'
                          )}
                        </td>
                        <td className="num">
                          {result.phase === 'liquid'
                            ? c.sigma === null
                              ? '-'
                              : fmt(c.sigma, 3)
                            : fmt(c.y, 4)}
                        </td>
                        <td>
                          {c.choked ? <VerdictBadge status="FAIL" label="yes" /> : '-'}
                        </td>
                        <td>
                          <VerdictBadge
                            status={RISK_BADGE[c.cavitation_risk] ?? 'NA'}
                            label={RISK_LABEL[c.cavitation_risk] ?? c.cavitation_risk}
                          />
                        </td>
                        {disp.kv_rated ? (
                          <td className="num">
                            {c.opening_pct === null ? '-' : `${fmt(c.opening_pct, 1)}%`}
                          </td>
                        ) : null}
                      </tr>
                    ))}
                  </tbody>
                </table>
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

              <details className="details-box">
                <summary>Case details &amp; basis</summary>
                <div className="lc-table-wrap" style={{ marginTop: 8 }}>
                  <table className="lc-table">
                    <thead>
                      <tr>
                        <th>Case</th>
                        <th className="num">Effective dP</th>
                        <th className="num">Outlet v ({u.velocity})</th>
                        <th className="num">Outlet Mach</th>
                        <th className="num">x</th>
                        <th className="num">x choked</th>
                        <th className="num">Valve Re</th>
                      </tr>
                    </thead>
                    <tbody>
                      {disp.cases.map((c: any, idx: number) => (
                        <tr key={`${c.name}-${idx}`}>
                          <td>{c.name}</td>
                          <td className="num">{fmt(c.dp_effective, 4)}</td>
                          <td className="num">
                            {c.outlet_velocity === null ? '-' : fmt(c.outlet_velocity, 2)}
                          </td>
                          <td className="num">
                            {c.outlet_mach === null || c.outlet_mach === undefined
                              ? '-'
                              : fmt(c.outlet_mach, 4)}
                          </td>
                          <td className="num">{c.x === null ? '-' : fmt(c.x, 4)}</td>
                          <td className="num">
                            {c.x_choked === null ? '-' : fmt(c.x_choked, 4)}
                          </td>
                          <td className="num">
                            {c.reynolds === null || c.reynolds === undefined
                              ? '-'
                              : Number(c.reynolds).toExponential(2)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="preview-strip">
                  {`FL = ${result.style.fl} | xT = ${result.style.xt} | Fd = ${result.style.fd}\nCharacteristic: ${result.characteristic} | rangeability R = ${result.rangeability}\n\n${result.basis_note}`}
                </div>
              </details>

              {allWarnings.map((w, idx) => (
                <NoticeBox key={`${w}-${idx}`} variant="warn">{w}</NoticeBox>
              ))}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
