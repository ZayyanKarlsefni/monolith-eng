import { useEffect, useState } from 'react';
import { fetchPsvMeta, runPsv } from '../api/client';
import { parseNumOrNull } from '../components/shared/FittingListEditor';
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
import type { ReliefRequest, UnitSystem } from '../types/api';

interface PsvFormState {
  tag: string;
  unitSystem: UnitSystem;
  phase: 'vapour' | 'liquid' | 'twophase';
  scenario: string;
  fluid: string;
  satTemp: boolean;
  tVal: string;
  tUnit: string;
  inletQuality: string;
  setVal: string;
  setUnit: string;
  opPct: string;
  sbpVal: string;
  sbpUnit: string;
  valveType: 'conventional' | 'balanced' | 'pilot';
  ruptureDisc: boolean;
  kd: string;
  orificeMax: string;
  basis: 'mass' | 'volumetric';
  flowVal: string;
  flowUnit: string;
  fireArea: string;
  fireEnv: string;
  fireDrain: boolean;
  inletLimitPct: string;
  sched: string;
  npsMax: string;
  lenUnit: string;
  dpUnit: string;
  inletLine: SegmentRowState[];
  dischargeLine: SegmentRowState[];
}

const DEFAULT_PSV_STATE: PsvFormState = {
  tag: '',
  unitSystem: 'SI',
  phase: 'vapour',
  scenario: 'blocked_outlet',
  fluid: 'Methane',
  satTemp: false,
  tVal: '120',
  tUnit: 'C',
  inletQuality: '',
  setVal: '12',
  setUnit: 'barg',
  opPct: '10',
  sbpVal: '0.5',
  sbpUnit: 'barg',
  valveType: 'conventional',
  ruptureDisc: false,
  kd: '',
  orificeMax: '',
  basis: 'mass',
  flowVal: '15',
  flowUnit: 't/h',
  fireArea: '100',
  fireEnv: 'bare_vessel',
  fireDrain: true,
  inletLimitPct: '3',
  sched: '40',
  npsMax: '24',
  lenUnit: 'm',
  dpUnit: 'bar',
  inletLine: [
    {
      id: 'vin-1',
      name: 'Vessel to PSV',
      nps: '6',
      schedule: '40',
      length: '4',
      elevation: '0',
      equipmentDp: '0',
      roughnessMaterial: '',
      fittings: [
        { id: 'vinf-1', key: 'elbow_90_lr', quantity: '1', beta: '', angleOrK: '' },
        { id: 'vinf-2', key: 'gate_valve', quantity: '1', beta: '', angleOrK: '' },
      ],
    },
  ],
  dischargeLine: [
    {
      id: 'vout-1',
      name: 'PSV to flare header',
      nps: '10',
      schedule: '40',
      length: '60',
      elevation: '0',
      equipmentDp: '0',
      roughnessMaterial: '',
      fittings: [{ id: 'voutf-1', key: 'elbow_90_lr', quantity: '4', beta: '', angleOrK: '' }],
    },
  ],
};

function fmt(v: number | null | undefined, nd = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(nd);
}

export function PsvPage() {
  const { meta } = useMeta();
  const [psvMeta, setPsvMeta] = useState<any>(null);
  const [psvMetaErr, setPsvMetaErr] = useState<string | null>(null);
  const [state, setState, resetState] = usePersistentState<PsvFormState>(
    'pipe_toolkit.psv.v1',
    DEFAULT_PSV_STATE
  );
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchPsvMeta(controller.signal)
      .then((d) => setPsvMeta(d))
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setPsvMetaErr(err instanceof Error ? err.message : 'Failed to load PSV metadata.');
      });
    return () => controller.abort();
  }, []);

  if (!meta) return null;

  const patch = (partial: Partial<PsvFormState>) =>
    setState((prev) => ({ ...prev, ...partial }));

  const isTwoPhase = state.phase === 'twophase';
  const scenarios: any[] = (psvMeta?.scenarios ?? []).filter(
    (s: any) => !(isTwoPhase && s.requires_fire)
  );
  const activeScenario = scenarios.find((s: any) => s.key === state.scenario) ?? scenarios[0];
  const isFire = Boolean(activeScenario?.requires_fire);
  const flowUnits = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;

  const handlePhaseChange = (nextPhase: PsvFormState['phase']) => {
    const nextTwo = nextPhase === 'twophase';
    const allowed = (psvMeta?.scenarios ?? []).filter((s: any) => !(nextTwo && s.requires_fire));
    const keepScenario = allowed.some((s: any) => s.key === state.scenario);
    const nextScen = keepScenario ? state.scenario : 'blocked_outlet';
    const scObj = allowed.find((s: any) => s.key === nextScen);
    patch({
      phase: nextPhase,
      scenario: nextScen,
      opPct: scObj ? String(scObj.overpressure_pct) : state.opPct,
    });
  };

  const handleScenarioChange = (nextKey: string) => {
    const scObj = scenarios.find((s: any) => s.key === nextKey);
    patch({
      scenario: nextKey,
      opPct: scObj ? String(scObj.overpressure_pct) : state.opPct,
    });
  };

  const handleUnitSystemChange = (nextSys: UnitSystem) => {
    const s = meta.unit_sets[nextSys];
    const list = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const want = state.basis === 'mass' ? 't/h' : s.vol_flow;
    patch({
      unitSystem: nextSys,
      setUnit: s.pressure,
      sbpUnit: s.pressure,
      tUnit: s.temperature,
      lenUnit: s.length,
      dpUnit: s.dp,
      flowUnit: list.includes(want) ? want : list[0],
    });
  };

  const handleBasisChange = (nextBasis: 'mass' | 'volumetric') => {
    const s = meta.unit_sets[state.unitSystem];
    const list = nextBasis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const want = nextBasis === 'mass' ? 't/h' : s.vol_flow;
    patch({
      basis: nextBasis,
      flowUnit: list.includes(want) ? want : list[0],
    });
  };

  const handleSubmit = async () => {
    setLoading(true);
    setError(null);
    try {
      const letters: string[] = (psvMeta?.orifices ?? []).map((o: any) => o.letter);
      const allowedOrifices =
        state.orificeMax && letters.includes(state.orificeMax)
          ? letters.slice(0, letters.indexOf(state.orificeMax) + 1)
          : null;

      const req: ReliefRequest = {
        unit_system: state.unitSystem,
        tag: state.tag.trim() || null,
        phase: state.phase,
        scenario: activeScenario?.key ?? state.scenario,
        fluid: { source: 'coolprop', name: state.fluid },
        use_saturation_temperature: state.satTemp,
        set_pressure: { value: parseNumOrNull(state.setVal) ?? 0, unit: state.setUnit },
        overpressure_pct: parseNumOrNull(state.opPct),
        superimposed_backpressure: {
          value: parseNumOrNull(state.sbpVal) ?? 0,
          unit: state.sbpUnit,
        },
        valve_type: state.valveType,
        rupture_disc: state.ruptureDisc,
        inlet_line: serializeSegments(state.inletLine, state.lenUnit, state.dpUnit),
        discharge_line: serializeSegments(state.dischargeLine, state.lenUnit, state.dpUnit),
        inlet_loss_limit_pct: parseNumOrNull(state.inletLimitPct) ?? 3.0,
        selection: {
          schedule: state.sched,
          nps_max: state.npsMax,
          exclude_uncommon: true,
          neighbours: 0,
        },
        ...(allowedOrifices ? { allowed_orifices: allowedOrifices } : {}),
      };

      if (!state.satTemp) {
        req.relieving_temperature = {
          value: parseNumOrNull(state.tVal) ?? 0,
          unit: state.tUnit,
        };
      }

      if (state.phase === 'twophase') {
        const q = parseNumOrNull(state.inletQuality);
        if (q !== null) {
          req.inlet_quality = q;
          req.use_saturation_temperature = false;
          delete req.relieving_temperature;
        }
      }

      const kdVal = parseNumOrNull(state.kd);
      if (kdVal !== null) req.kd = kdVal;

      if (isFire) {
        req.fire = {
          wetted_area: { value: parseNumOrNull(state.fireArea) ?? 0, unit: 'm2' },
          environment: state.fireEnv,
          adequate_drainage: state.fireDrain,
        };
      } else {
        req.required_flow = {
          basis: state.basis,
          value: parseNumOrNull(state.flowVal) ?? 0,
          unit: state.flowUnit,
        };
      }

      const res = await runPsv(req);
      setResult(res);
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'PSV calculation failed.');
    } finally {
      setLoading(false);
    }
  };

  const sz = result?.sizing;
  const disp = result?.display;
  const u = disp?.units;
  const hem = sz?.hem;
  const allWarnings: string[] = result
    ? [...(result.warnings ?? []), ...(sz?.warnings ?? [])]
    : [];

  return (
    <div>
      <PrintHeader
        moduleTitle="05. PSV &amp; Flare"
        tag={result?.tag ?? state.tag}
        unitSystem={state.unitSystem}
        standardRef="API STD 520 Part I &amp; II, API STD 521, API 526"
      />

      <div className="page-head no-print">
        <div>
          <h1>05. PSV &amp; Flare</h1>
          <p className="page-head-sub">
            API STD 520/526 orifice sizing, API 521 fire scenarios, 3% inlet loss check, flare
            backpressure, and numerical two-phase HEM sizing.
          </p>
        </div>
      </div>

      {psvMetaErr ? <NoticeBox variant="err">{psvMetaErr}</NoticeBox> : null}

      <div className="sizing-layout">
        <form
          className="lc-panel sizing-input-col"
          onSubmit={(e) => {
            e.preventDefault();
            handleSubmit();
          }}
        >
          <h2 className="panel-title">PSV &amp; Flare Parameters</h2>

          <FieldSection legend="General &amp; Scenario">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="psv-tag">PSV Tag</label>
                <input
                  id="psv-tag"
                  type="text"
                  value={state.tag}
                  placeholder="e.g. PSV-101"
                  onChange={(e) => patch({ tag: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-units">Unit System</label>
                <select
                  id="psv-units"
                  value={state.unitSystem}
                  onChange={(e) => handleUnitSystemChange(e.target.value as UnitSystem)}
                >
                  <option value="SI">SI</option>
                  <option value="US">US</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-phase">Phase</label>
                <select
                  id="psv-phase"
                  value={state.phase}
                  onChange={(e) => handlePhaseChange(e.target.value as PsvFormState['phase'])}
                >
                  <option value="vapour">Gas / Vapor / Steam</option>
                  <option value="liquid">Liquid</option>
                  <option value="twophase">Two-phase / Flashing (HEM)</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-scen">Scenario</label>
                <select
                  id="psv-scen"
                  value={activeScenario?.key ?? state.scenario}
                  onChange={(e) => handleScenarioChange(e.target.value)}
                >
                  {scenarios.map((s: any) => (
                    <option key={s.key} value={s.key}>{s.label}</option>
                  ))}
                </select>
              </div>
            </div>
            {activeScenario?.note ? (
              <div className="preview-strip">{activeScenario.note}</div>
            ) : null}
          </FieldSection>

          <FieldSection legend="Fluid &amp; Relieving Conditions">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="psv-fluid">Fluid</label>
                <select
                  id="psv-fluid"
                  value={state.fluid}
                  onChange={(e) => patch({ fluid: e.target.value })}
                >
                  {meta.fluids.map((f) => (
                    <option key={f} value={f}>{f}</option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Set Pressure"
                value={state.setVal}
                onValueChange={(v) => patch({ setVal: v })}
                unit={state.setUnit}
                onUnitChange={(u) => patch({ setUnit: u })}
                units={meta.units.pressure}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="psv-op">Overpressure (%)</label>
                <input
                  id="psv-op"
                  type="number"
                  step="any"
                  value={state.opPct}
                  onChange={(e) => patch({ opPct: e.target.value })}
                />
              </div>
              <QuantityField
                label="Superimposed Backpressure"
                value={state.sbpVal}
                onValueChange={(v) => patch({ sbpVal: v })}
                unit={state.sbpUnit}
                onUnitChange={(u) => patch({ sbpUnit: u })}
                units={meta.units.pressure}
              />
              {!state.satTemp ? (
                <QuantityField
                  label="Relieving Temperature"
                  value={state.tVal}
                  onValueChange={(v) => patch({ tVal: v })}
                  unit={state.tUnit}
                  onUnitChange={(u) => patch({ tUnit: u })}
                  units={meta.units.temperature}
                />
              ) : null}
              {isTwoPhase ? (
                <div className="field-block">
                  <label className="field-label" htmlFor="psv-qual">
                    Inlet Vapor Quality x (optional, 0-1)
                  </label>
                  <input
                    id="psv-qual"
                    type="number"
                    step="any"
                    min="0"
                    max="1"
                    placeholder="blank = use temperature"
                    value={state.inletQuality}
                    onChange={(e) => patch({ inletQuality: e.target.value })}
                  />
                </div>
              ) : null}
            </div>
            <label className="checkbox-row" htmlFor="psv-sat">
              <input
                id="psv-sat"
                type="checkbox"
                checked={state.satTemp}
                onChange={(e) => patch({ satTemp: e.target.checked })}
              />
              <span>Use saturation temperature at relieving pressure</span>
            </label>
          </FieldSection>

          <FieldSection legend={isFire ? 'Fire Scenario (API 521)' : 'Required Relief Flow'}>
            {isFire ? (
              <>
                <div className="form-grid">
                  <div className="field-block">
                    <label className="field-label" htmlFor="psv-area">Wetted Area (m2)</label>
                    <input
                      id="psv-area"
                      type="number"
                      step="any"
                      value={state.fireArea}
                      onChange={(e) => patch({ fireArea: e.target.value })}
                    />
                  </div>
                  <div className="field-block">
                    <label className="field-label" htmlFor="psv-fenv">Environment</label>
                    <select
                      id="psv-fenv"
                      value={state.fireEnv}
                      onChange={(e) => patch({ fireEnv: e.target.value })}
                    >
                      {Object.entries(psvMeta?.fire_environments ?? {}).map(([k, v]: any) => (
                        <option key={k} value={k}>{v}</option>
                      ))}
                    </select>
                  </div>
                </div>
                <label className="checkbox-row" htmlFor="psv-drain">
                  <input
                    id="psv-drain"
                    type="checkbox"
                    checked={state.fireDrain}
                    onChange={(e) => patch({ fireDrain: e.target.checked })}
                  />
                  <span>Adequate drainage &amp; firefighting provisions</span>
                </label>
              </>
            ) : (
              <div className="form-grid">
                <div className="field-block">
                  <label className="field-label" htmlFor="psv-basis">Flow Basis</label>
                  <select
                    id="psv-basis"
                    value={state.basis}
                    onChange={(e) => handleBasisChange(e.target.value as 'mass' | 'volumetric')}
                  >
                    <option value="mass">Mass</option>
                    <option value="volumetric">Volumetric</option>
                  </select>
                </div>
                <QuantityField
                  label="Required Relief Flow"
                  value={state.flowVal}
                  onValueChange={(v) => patch({ flowVal: v })}
                  unit={state.flowUnit}
                  onUnitChange={(u) => patch({ flowUnit: u })}
                  units={flowUnits}
                />
              </div>
            )}
          </FieldSection>

          <FieldSection legend="Valve Type &amp; Orifice">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="psv-vtype">PSV Type</label>
                <select
                  id="psv-vtype"
                  value={state.valveType}
                  onChange={(e) =>
                    patch({ valveType: e.target.value as PsvFormState['valveType'] })
                  }
                >
                  {Object.entries(psvMeta?.valve_types ?? {}).map(([k, v]: any) => (
                    <option key={k} value={k}>{v}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-kd">Kd Override (optional)</label>
                <input
                  id="psv-kd"
                  type="number"
                  step="any"
                  placeholder={isTwoPhase ? 'default 0.85' : 'API 520 default'}
                  value={state.kd}
                  onChange={(e) => patch({ kd: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-orif">Maximum Orifice</label>
                <select
                  id="psv-orif"
                  value={state.orificeMax}
                  onChange={(e) => patch({ orificeMax: e.target.value })}
                >
                  <option value="">(all up to T)</option>
                  {(psvMeta?.orifices ?? []).map((o: any) => (
                    <option key={o.letter} value={o.letter}>
                      {o.letter} - {o.area_mm2} mm2
                    </option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-inlim">Inlet Loss Limit (%)</label>
                <input
                  id="psv-inlim"
                  type="number"
                  step="any"
                  value={state.inletLimitPct}
                  onChange={(e) => patch({ inletLimitPct: e.target.value })}
                />
              </div>
            </div>
            <label className="checkbox-row" htmlFor="psv-rd">
              <input
                id="psv-rd"
                type="checkbox"
                checked={state.ruptureDisc}
                onChange={(e) => patch({ ruptureDisc: e.target.checked })}
              />
              <span>Combination with rupture disc (Kc = 0.9)</span>
            </label>
          </FieldSection>

          <FieldSection legend="Inlet Line &amp; Flare Discharge Line">
            <div className="form-grid" style={{ marginBottom: 12 }}>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-sched">Schedule</label>
                <select
                  id="psv-sched"
                  value={state.sched}
                  onChange={(e) => patch({ sched: e.target.value })}
                >
                  {['10', '20', '30', 'STD', '40S', '40', 'XS', '80S', '80'].map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-npsmax">Maximum NPS</label>
                <select
                  id="psv-npsmax"
                  value={state.npsMax}
                  onChange={(e) => patch({ npsMax: e.target.value })}
                >
                  {meta.nps.map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-lenu">Length Unit</label>
                <select
                  id="psv-lenu"
                  value={state.lenUnit}
                  onChange={(e) => patch({ lenUnit: e.target.value })}
                >
                  {meta.units.length.map((l) => (
                    <option key={l} value={l}>{l}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="psv-dpu">dP Unit</label>
                <select
                  id="psv-dpu"
                  value={state.dpUnit}
                  onChange={(e) => patch({ dpUnit: e.target.value })}
                >
                  {meta.units.dp.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>
            </div>

            <h3 className="sub-heading">Inlet Line</h3>
            <SegmentListEditor
              meta={meta}
              rows={state.inletLine}
              onChange={(inletLine) => patch({ inletLine })}
              addLabel="+ Add inlet segment"
            />

            <h3 className="sub-heading" style={{ marginTop: 16 }}>Discharge Line</h3>
            <SegmentListEditor
              meta={meta}
              rows={state.dischargeLine}
              onChange={(dischargeLine) => patch({ dischargeLine })}
              addLabel="+ Add discharge segment"
            />
          </FieldSection>

          <div className="actions-bar">
            <button type="submit" className="btn btn-primary" disabled={loading || !psvMeta}>
              {loading ? 'Calculating...' : 'Calculate PSV'}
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
              <h3>Sizing PSV orifice...</h3>
              <p>Evaluating relief capacity, 3% inlet loss, and flare backpressure.</p>
            </div>
          ) : error ? (
            <NoticeBox variant="err" title="Calculation failed">{error}</NoticeBox>
          ) : !result ? (
            <div className="empty-state">
              <h3>No PSV results yet</h3>
              <p>Set relieving conditions and scenario, then click <strong>Calculate PSV</strong>.</p>
            </div>
          ) : (
            <>
              <div className="result-headline">
                <div>
                  <div className="headline-size">
                    {sz.orifice ? `Orifice ${sz.orifice}` : '-'}
                  </div>
                  <div className="headline-meta">
                    {sz.orifice_area_mm2 ? `${fmt(sz.orifice_area_mm2, 1)} mm2 | ` : ''}
                    {sz.orifice_typical_size ? `${sz.orifice_typical_size} | ` : ''}
                    req {fmt(sz.area_required_mm2, 1)} mm2
                    {sz.utilisation_pct ? ` (util ${fmt(sz.utilisation_pct, 1)}%)` : ''}
                    {result.tag ? ` | tag: ${result.tag}` : ''}
                  </div>
                </div>
                <VerdictBadge status={result.overall} />
              </div>

              {result.phase === 'twophase' ? (
                <NoticeBox variant="info">
                  Two-phase / flashing flow uses the Homogeneous Equilibrium Model (HEM) solved
                  numerically from CoolProp properties along an isentropic path. Discharge-line
                  backpressure iteration and 3% inlet loss check are not supported for this phase.
                </NoticeBox>
              ) : null}

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Relieving P</div>
                  <div className="kpi-value">
                    {fmt(disp.relieving_pressure, 3)} <span className="kpi-unit">{u.pressure_abs}</span>
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Relief flow</div>
                  <div className="kpi-value">
                    {fmt(sz.required_flow_kg_s * 3.6, 3)} <span className="kpi-unit">t/h</span>
                  </div>
                </div>
                {sz.rated_flow_kg_s ? (
                  <div className="kpi-card">
                    <div className="kpi-label">Rated capacity</div>
                    <div className="kpi-value">
                      {fmt(sz.rated_flow_kg_s * 3.6, 3)} <span className="kpi-unit">t/h</span>
                    </div>
                  </div>
                ) : null}
                {result.phase === 'twophase' && hem ? (
                  <>
                    <div className="kpi-card">
                      <div className="kpi-label">Mass flux G*</div>
                      <div className="kpi-value">
                        {fmt(hem.mass_flux_kg_s_m2, 1)} <span className="kpi-unit">kg/m2s</span>
                      </div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Choke P</div>
                      <div className="kpi-value">
                        {fmt(disp.choke_pressure, 3)} <span className="kpi-unit">{u.pressure_abs}</span>
                      </div>
                    </div>
                  </>
                ) : (
                  <>
                    <div className="kpi-card">
                      <div className="kpi-label">Flow regime</div>
                      <div className="kpi-value" style={{ fontSize: 13 }}>{sz.flow_regime}</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Total backpressure</div>
                      <div className="kpi-value">
                        {fmt(disp.total_backpressure, 3)} <span className="kpi-unit">{u.pressure}</span>
                      </div>
                    </div>
                  </>
                )}
              </div>

              <h3 className="result-section-title">System Checks</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>Check</th>
                      {result.phase !== 'twophase' ? (
                        <>
                          <th className="num">Value</th>
                          <th className="num">Limit</th>
                        </>
                      ) : null}
                      <th>Status</th>
                      <th>Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(result.checks ?? []).map((c: any, idx: number) => (
                      <tr key={`${c.name}-${idx}`}>
                        <td>{c.name}</td>
                        {result.phase !== 'twophase' ? (
                          <>
                            <td className="num">
                              {c.value_pct === null || c.value_pct === undefined
                                ? '-'
                                : `${fmt(c.value_pct, 2)}%`}
                            </td>
                            <td className="num">
                              {c.limit_pct === null || c.limit_pct === undefined
                                ? '-'
                                : `${fmt(c.limit_pct, 1)}%`}
                            </td>
                          </>
                        ) : null}
                        <td><VerdictBadge status={c.status} /></td>
                        <td>{c.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {result.phase === 'twophase' && hem ? (
                <>
                  <h3 className="result-section-title">Relieving &amp; HEM Conditions</h3>
                  <div className="lc-table-wrap">
                    <table className="lc-table">
                      <thead>
                        <tr><th>Term</th><th className="num">Value</th><th>Basis</th></tr>
                      </thead>
                      <tbody>
                        <tr><td>Set pressure</td><td className="num">{fmt(disp.set_pressure, 4)} {u.pressure}</td><td>Input</td></tr>
                        <tr><td>Overpressure</td><td className="num">{fmt(result.overpressure_pct, 1)} %</td><td>{result.scenario.label}</td></tr>
                        <tr><td>Relieving P1 (abs)</td><td className="num">{fmt(disp.relieving_pressure, 4)} {u.pressure_abs}</td><td>set * (1 + OP%) + atm</td></tr>
                        <tr><td>Inlet temp / state</td><td className="num">{fmt(disp.inlet_temperature_c, 2)} C</td><td>{sz.inlet_quality !== null && sz.inlet_quality !== undefined ? `Saturated mixture x = ${fmt(sz.inlet_quality, 4)}` : 'Liquid'}</td></tr>
                        <tr><td>Inlet density</td><td className="num">{fmt(hem.inlet_density_kg_m3, 2)} kg/m3</td><td>CoolProp stagnation</td></tr>
                        <tr><td>Choke density</td><td className="num">{fmt(hem.choke_density_kg_m3, 3)} kg/m3</td><td>Flashing</td></tr>
                        <tr><td>Choke pressure ratio</td><td className="num">{fmt(hem.pressure_ratio_at_choke, 4)}</td><td>P_choke / P1</td></tr>
                      </tbody>
                    </table>
                  </div>
                </>
              ) : (
                <>
                  <h3 className="result-section-title">Relieving Conditions &amp; Factors</h3>
                  <div className="lc-table-wrap">
                    <table className="lc-table">
                      <thead>
                        <tr><th>Term</th><th className="num">Value</th><th>Basis</th></tr>
                      </thead>
                      <tbody>
                        <tr><td>Set pressure</td><td className="num">{fmt(disp.set_pressure, 4)} {u.pressure}</td><td>Input</td></tr>
                        <tr><td>Overpressure</td><td className="num">{fmt(result.overpressure_pct, 1)} %</td><td>{result.scenario.label}</td></tr>
                        <tr><td>Relieving P1 (abs)</td><td className="num">{fmt(disp.relieving_pressure, 4)} {u.pressure_abs}</td><td>set * (1 + OP%) + atm</td></tr>
                        <tr><td>Relieving temperature</td><td className="num">{fmt(sz.relieving_temperature_k - 273.15, 2)} C</td><td>{result.fluid.source}</td></tr>
                        <tr><td>Superimposed backpressure</td><td className="num">{fmt(disp.superimposed_backpressure, 4)} {u.pressure}</td><td>Input</td></tr>
                        <tr><td>Built-up backpressure</td><td className="num">{fmt(disp.built_up_backpressure, 4)} bar</td><td>{result.discharge_line ? 'Discharge line' : 'Not calculated'}</td></tr>
                        <tr><td>Kd / Kb / Kw / Kc / Kv</td><td className="num">{`${fmt(sz.kd, 3)} / ${fmt(sz.kb, 3)} / ${fmt(sz.kw, 3)} / ${fmt(sz.kc, 2)} / ${fmt(sz.kv, 3)}`}</td><td>API 520 factors</td></tr>
                      </tbody>
                    </table>
                  </div>
                </>
              )}

              {result.fire ? (
                <>
                  <h3 className="result-section-title">Fire Scenario (API STD 521)</h3>
                  <div className="lc-table-wrap">
                    <table className="lc-table">
                      <thead><tr><th>Term</th><th className="num">Value</th></tr></thead>
                      <tbody>
                        <tr><td>Wetted area</td><td className="num">{fmt(result.fire.wetted_area_m2, 1)} m2</td></tr>
                        <tr><td>Environment (F = {fmt(result.fire.environment_factor, 4)})</td><td className="num">{result.fire.environment_label}</td></tr>
                        <tr><td>Heat input Q</td><td className="num">{fmt(result.fire.heat_input_w / 1000, 1)} kW</td></tr>
                        <tr><td>Latent heat</td><td className="num">{fmt(result.fire.latent_heat_j_per_kg / 1000, 1)} kJ/kg</td></tr>
                      </tbody>
                    </table>
                  </div>
                </>
              ) : null}

              <h3 className="result-section-title">API STD 526 Standard Orifices</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>Orifice</th>
                      <th className="num">Area (mm2)</th>
                      <th>Typical size</th>
                      <th className="num">Utilization</th>
                      <th>Adequate</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(result.orifice_ladder ?? []).map((o: any) => (
                      <tr
                        key={o.letter}
                        className={o.letter === sz.orifice ? 'is-selected' : undefined}
                      >
                        <td>{o.letter}</td>
                        <td className="num">{fmt(o.area_mm2, 1)}</td>
                        <td>{o.typical_size}</td>
                        <td className="num">{o.adequate ? `${fmt(o.utilisation_pct, 1)}%` : '-'}</td>
                        <td>
                          <VerdictBadge
                            status={o.adequate ? 'PASS' : 'FAIL'}
                            label={o.adequate ? 'yes' : 'no'}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {result.iterations && result.iterations.length > 1 ? (
                <details className="details-box">
                  <summary>Backpressure &lt;-&gt; orifice iterations ({result.iterations.length} passes)</summary>
                  <div className="lc-table-wrap" style={{ marginTop: 8 }}>
                    <table className="lc-table">
                      <thead>
                        <tr>
                          <th>Pass</th>
                          <th>Orifice</th>
                          <th className="num">Built-up (bar)</th>
                          <th className="num">Total backpressure</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.iterations.map((it: any) => (
                          <tr key={it.iteration}>
                            <td>{it.iteration}</td>
                            <td>{it.orifice || '-'}</td>
                            <td className="num">{fmt(it.built_up_pa / 1e5, 4)}</td>
                            <td className="num">{fmt(it.backpressure_pct, 2)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </details>
              ) : null}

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
