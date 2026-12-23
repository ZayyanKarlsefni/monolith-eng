import { useEffect, useState } from 'react';
import { fetchFluidPreview, runSanitary } from '../api/client';
import {
  FittingListEditor,
  parseNumOrNull,
  serializeFittings,
  type FittingRowState,
} from '../components/shared/FittingListEditor';
import { FieldSection } from '../components/ui/FieldSection';
import { NoticeBox } from '../components/ui/NoticeBox';
import { PrintHeader } from '../components/ui/PrintHeader';
import { QuantityField } from '../components/ui/QuantityField';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { useMeta } from '../context/MetaContext';
import { usePersistentState } from '../hooks/usePersistentState';
import type { FluidPreview, SanitaryRequest, UnitSystem } from '../types/api';

interface DeadlegRowState {
  id: string;
  name: string;
  lengthMm: string;
  branchTube: string;
}

interface SanitaryFormState {
  tag: string;
  unitSystem: UnitSystem;
  mode: 'auto' | 'check' | 'custom';
  tubeSeries: string;
  tube: string;
  odVal: string;
  odUnit: string;
  wallVal: string;
  wallUnit: string;
  service: string;
  surfaceFinish: string;
  fluid: string;
  pVal: string;
  pUnit: string;
  tVal: string;
  tUnit: string;
  basis: 'volumetric' | 'mass';
  flowVal: string;
  flowUnit: string;
  lenVal: string;
  lenUnit: string;
  elevVal: string;
  elevUnit: string;
  slopeMmPerM: string;
  fittings: FittingRowState[];
  deadlegs: DeadlegRowState[];
}

const DEFAULT_SANITARY_STATE: SanitaryFormState = {
  tag: '',
  unitSystem: 'SI',
  mode: 'auto',
  tubeSeries: 'bpe_inch',
  tube: '1-1/2"',
  odVal: '38.1',
  odUnit: 'mm',
  wallVal: '1.65',
  wallUnit: 'mm',
  service: 'wfi_loop',
  surfaceFinish: 'SF4 (mechanically polished)',
  fluid: 'Water / Steam',
  pVal: '3',
  pUnit: 'barg',
  tVal: '80',
  tUnit: 'C',
  basis: 'volumetric',
  flowVal: '6',
  flowUnit: 'm3/h',
  lenVal: '80',
  lenUnit: 'm',
  elevVal: '0',
  elevUnit: 'm',
  slopeMmPerM: '10',
  fittings: [
    { id: 'sf-1', key: 'elbow_90_lr', quantity: '8', beta: '', angleOrK: '' },
    { id: 'sf-2', key: 'tee_run', quantity: '4', beta: '', angleOrK: '' },
    { id: 'sf-3', key: 'diaphragm_valve', quantity: '2', beta: '', angleOrK: '' },
  ],
  deadlegs: [
    { id: 'dl-1', name: 'Tee sampling', lengthMm: '40', branchTube: '' },
    { id: 'dl-2', name: 'Drain point', lengthMm: '120', branchTube: '' },
  ],
};

function fmt(v: number | null | undefined, nd = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(nd);
}

export function SanitaryPage() {
  const { meta } = useMeta();
  const [state, setState, resetState] = usePersistentState<SanitaryFormState>(
    'pipe_toolkit.sanitary.v1',
    DEFAULT_SANITARY_STATE
  );
  const [preview, setPreview] = useState<FluidPreview | null>(null);
  const [previewErr, setPreviewErr] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const p = parseNumOrNull(state.pVal);
    const t = parseNumOrNull(state.tVal);
    if (p === null || t === null) {
      setPreview(null);
      setPreviewErr(null);
      return;
    }
    const controller = new AbortController();
    fetchFluidPreview(
      {
        name: state.fluid,
        pressure: p,
        pressure_unit: state.pUnit,
        temperature: t,
        temperature_unit: state.tUnit,
      },
      controller.signal
    )
      .then((d) => {
        setPreview(d);
        setPreviewErr(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setPreview(null);
        setPreviewErr(err instanceof Error ? err.message : 'Lookup failed');
      });
    return () => controller.abort();
  }, [state.fluid, state.pVal, state.pUnit, state.tVal, state.tUnit]);

  if (!meta) return null;

  const patch = (partial: Partial<SanitaryFormState>) =>
    setState((prev) => ({ ...prev, ...partial }));

  const flowUnits = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
  const effectiveSeries = (meta.sanitary_series ?? []).some((s) => s.key === state.tubeSeries)
    ? state.tubeSeries
    : meta.sanitary_default_series;
  const activeSeries = (meta.sanitary_series ?? []).find((s) => s.key === effectiveSeries);
  const activeService = (meta.sanitary_services ?? []).find((s) => s.key === state.service);

  const handleUnitSystemChange = (nextSys: UnitSystem) => {
    const s = meta.unit_sets[nextSys];
    const list = state.basis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const want = state.basis === 'mass' ? s.mass_flow : s.vol_flow;
    patch({
      unitSystem: nextSys,
      pUnit: s.pressure,
      tUnit: s.temperature,
      lenUnit: s.length,
      elevUnit: s.length,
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
      const req: SanitaryRequest = {
        unit_system: state.unitSystem,
        tag: state.tag.trim() || null,
        mode: state.mode === 'custom' ? 'check' : state.mode,
        tube: state.mode === 'check' ? state.tube : null,
        tube_series: state.mode === 'custom' ? null : effectiveSeries,
        custom_tube: state.mode === 'custom'
          ? {
              label: null,
              od: { value: parseNumOrNull(state.odVal) ?? 0, unit: state.odUnit },
              wall: { value: parseNumOrNull(state.wallVal) ?? 0, unit: state.wallUnit },
            }
          : null,
        service: state.service,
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
        line: {
          length: { value: parseNumOrNull(state.lenVal) ?? 0, unit: state.lenUnit },
          elevation_change: { value: parseNumOrNull(state.elevVal) ?? 0, unit: state.elevUnit },
          fittings: serializeFittings(state.fittings),
        },
        surface_finish: state.surfaceFinish,
        deadlegs: state.deadlegs
          .map((d) => ({
            name: d.name.trim() || null,
            length: { value: parseNumOrNull(d.lengthMm) ?? 0, unit: 'mm' },
            branch_tube: d.branchTube || null,
          }))
          .filter((d) => d.length.value > 0),
        slope_mm_per_m: parseNumOrNull(state.slopeMmPerM),
      };
      const res = await runSanitary(req);
      setResult(res);
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Sanitary tube calculation failed.');
    } finally {
      setLoading(false);
    }
  };

  const s = result?.selected;
  const disp = s?.display;
  const u = result?.units;

  return (
    <div>
      <PrintHeader
        moduleTitle="06. Sanitary Tube (ASME BPE)"
        tag={result?.tag ?? state.tag}
        unitSystem={state.unitSystem}
        standardRef="ASME BPE"
      />

      <div className="page-head no-print">
        <div>
          <h1>06. Sanitary Tube (ASME BPE)</h1>
          <p className="page-head-sub">
            Hygienic tubing sizing (OD + wall gauge), dead-leg L/d verification, drainability
            slope, and thermal sanitization checks.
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
          <h2 className="panel-title">Sanitary Tube Parameters</h2>

          <FieldSection legend="General &amp; Tube">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="sa-tag">Tag / Loop</label>
                <input
                  id="sa-tag"
                  type="text"
                  value={state.tag}
                  placeholder="e.g. WFI-LOOP-01"
                  onChange={(e) => patch({ tag: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="sa-units">Unit System</label>
                <select
                  id="sa-units"
                  value={state.unitSystem}
                  onChange={(e) => handleUnitSystemChange(e.target.value as UnitSystem)}
                >
                  <option value="SI">SI</option>
                  <option value="US">US</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="sa-mode">Mode</label>
                <select
                  id="sa-mode"
                  value={state.mode}
                  onChange={(e) => patch({ mode: e.target.value as SanitaryFormState['mode'] })}
                >
                  <option value="auto">Auto-select tube</option>
                  <option value="check">Check specified tube</option>
                  <option value="custom">Custom tube (OD &amp; wall)</option>
                </select>
              </div>

              {state.mode !== 'custom' ? (
                <div className="field-block">
                  <label className="field-label" htmlFor="sa-series">Tube Series</label>
                  <select
                    id="sa-series"
                    value={effectiveSeries}
                    onChange={(e) => patch({ tubeSeries: e.target.value })}
                  >
                    {(meta.sanitary_series ?? []).map((sr) => (
                      <option key={sr.key} value={sr.key}>
                        {sr.label} [{sr.status}]
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}

              {state.mode === 'check' ? (
                <div className="field-block">
                  <label className="field-label" htmlFor="sa-tube">Tube Size</label>
                  <select
                    id="sa-tube"
                    value={state.tube}
                    onChange={(e) => patch({ tube: e.target.value })}
                  >
                    {(meta.sanitary_tubes ?? []).map((t) => (
                      <option key={t.label} value={t.label}>{t.label}</option>
                    ))}
                  </select>
                </div>
              ) : null}

              {state.mode === 'custom' ? (
                <>
                  <QuantityField
                    label="Custom OD"
                    value={state.odVal}
                    onValueChange={(v) => patch({ odVal: v })}
                    unit={state.odUnit}
                    onUnitChange={(u) => patch({ odUnit: u })}
                    units={meta.units.length}
                  />
                  <QuantityField
                    label="Wall Thickness"
                    value={state.wallVal}
                    onValueChange={(v) => patch({ wallVal: v })}
                    unit={state.wallUnit}
                    onUnitChange={(u) => patch({ wallUnit: u })}
                    units={meta.units.length}
                  />
                </>
              ) : null}

              <div className="field-block">
                <label className="field-label" htmlFor="sa-service">Service</label>
                <select
                  id="sa-service"
                  value={state.service}
                  onChange={(e) => patch({ service: e.target.value })}
                >
                  {(meta.sanitary_services ?? []).map((sv) => (
                    <option key={sv.key} value={sv.key}>{sv.label}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="sa-finish">Surface Finish</label>
                <select
                  id="sa-finish"
                  value={state.surfaceFinish}
                  onChange={(e) => patch({ surfaceFinish: e.target.value })}
                >
                  {(meta.surface_finishes ?? []).map((f) => (
                    <option key={f.key} value={f.key}>{f.key}</option>
                  ))}
                </select>
              </div>
            </div>

            {activeSeries && state.mode !== 'custom' ? (
              <div className="preview-strip">
                {`${activeSeries.standard ? `${activeSeries.standard} - ` : ''}${activeSeries.count} sizes, status ${activeSeries.status}.`}
              </div>
            ) : null}
            {activeService ? (
              <div className="preview-strip">
                {`Velocity limits ${activeService.v_min ?? '-'} .. ${activeService.v_max ?? '-'} m/s. ${activeService.basis}`}
              </div>
            ) : null}
          </FieldSection>

          <FieldSection legend="Fluid &amp; Flow Rate">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="sa-fluid">Fluid</label>
                <select
                  id="sa-fluid"
                  value={state.fluid}
                  onChange={(e) => patch({ fluid: e.target.value })}
                >
                  {meta.fluids.map((f) => (
                    <option key={f} value={f}>{f}</option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Pressure"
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
                <label className="field-label" htmlFor="sa-basis">Flow Basis</label>
                <select
                  id="sa-basis"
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

            {previewErr ? (
              <div className="preview-strip">[!] {previewErr}</div>
            ) : preview ? (
              <div className="preview-strip">
                {`phase ${preview.phase} | rho ${fmt(preview.density, 2)} kg/m3 | mu ${fmt(preview.viscosity_cP, 4)} cP`}
              </div>
            ) : null}
          </FieldSection>

          <FieldSection legend="Loop, Drainability, &amp; Fittings">
            <div className="form-grid" style={{ marginBottom: 12 }}>
              <QuantityField
                label="Loop Length"
                value={state.lenVal}
                onValueChange={(v) => patch({ lenVal: v })}
                unit={state.lenUnit}
                onUnitChange={(u) => patch({ lenUnit: u })}
                units={meta.units.length}
              />
              <QuantityField
                label="Elevation"
                value={state.elevVal}
                onValueChange={(v) => patch({ elevVal: v })}
                unit={state.elevUnit}
                onUnitChange={(u) => patch({ elevUnit: u })}
                units={meta.units.length}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="sa-slope">Drainability Slope (mm/m)</label>
                <input
                  id="sa-slope"
                  type="number"
                  step="any"
                  value={state.slopeMmPerM}
                  onChange={(e) => patch({ slopeMmPerM: e.target.value })}
                />
              </div>
            </div>

            <h3 className="sub-heading">Fittings &amp; Valves</h3>
            <FittingListEditor
              meta={meta}
              rows={state.fittings}
              onChange={(fittings) => patch({ fittings })}
            />
          </FieldSection>

          <FieldSection legend="Dead-Leg Evaluation">
            {state.deadlegs.map((dl, idx) => (
              <div key={dl.id} className="dl-row">
                <input
                  type="text"
                  aria-label={`Dead-leg ${idx + 1} name`}
                  placeholder={`Dead-leg ${idx + 1}`}
                  value={dl.name}
                  onChange={(e) =>
                    patch({
                      deadlegs: state.deadlegs.map((x) =>
                        x.id === dl.id ? { ...x, name: e.target.value } : x
                      ),
                    })
                  }
                />
                <input
                  type="number"
                  step="any"
                  aria-label={`Dead-leg ${idx + 1} length (mm)`}
                  placeholder="mm"
                  value={dl.lengthMm}
                  onChange={(e) =>
                    patch({
                      deadlegs: state.deadlegs.map((x) =>
                        x.id === dl.id ? { ...x, lengthMm: e.target.value } : x
                      ),
                    })
                  }
                />
                <select
                  aria-label={`Dead-leg ${idx + 1} branch size`}
                  value={dl.branchTube}
                  onChange={(e) =>
                    patch({
                      deadlegs: state.deadlegs.map((x) =>
                        x.id === dl.id ? { ...x, branchTube: e.target.value } : x
                      ),
                    })
                  }
                >
                  <option value="">(= line)</option>
                  {(meta.sanitary_tubes ?? []).map((t) => (
                    <option key={t.label} value={t.label}>{t.label}</option>
                  ))}
                </select>
                <button
                  type="button"
                  className="btn btn-surface btn-sm"
                  aria-label={`Remove dead-leg ${idx + 1}`}
                  onClick={() =>
                    patch({ deadlegs: state.deadlegs.filter((x) => x.id !== dl.id) })
                  }
                >
                  x
                </button>
              </div>
            ))}

            <button
              type="button"
              className="btn btn-surface btn-sm"
              onClick={() =>
                patch({
                  deadlegs: [
                    ...state.deadlegs,
                    {
                      id: `dl-${Date.now()}`,
                      name: '',
                      lengthMm: '50',
                      branchTube: '',
                    },
                  ],
                })
              }
            >
              + Add dead-leg
            </button>
          </FieldSection>

          <div className="actions-bar">
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Calculating...' : 'Calculate Sanitary Tube'}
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
              <h3>Calculating sanitary tube...</h3>
              <p>Evaluating hygienic velocity, dead-leg L/d, and hold-up volume.</p>
            </div>
          ) : error ? (
            <NoticeBox variant="err" title="Calculation failed">{error}</NoticeBox>
          ) : !result ? (
            <div className="empty-state">
              <h3>No sanitary results yet</h3>
              <p>Enter loop and dead-leg parameters, then click <strong>Calculate Sanitary Tube</strong>.</p>
            </div>
          ) : (
            <>
              <div className="result-headline">
                <div>
                  <div className="headline-size">{disp.label}</div>
                  <div className="headline-meta">
                    OD {fmt(disp.od_mm, 2)} mm | wall {fmt(disp.wall_mm, 3)} mm | ID{' '}
                    {fmt(disp.id_mm, 2)} mm | {result.service.label}
                    {result.tag ? ` | tag: ${result.tag}` : ''}
                  </div>
                </div>
                <VerdictBadge status={result.overall} />
              </div>

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Velocity</div>
                  <div className="kpi-value">{fmt(disp.velocity, 2)} <span className="kpi-unit">{u.velocity}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Reynolds</div>
                  <div className="kpi-value">{Number(s.reynolds).toExponential(2)}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Wall shear</div>
                  <div className="kpi-value">{fmt(s.wall_shear_pa, 2)} <span className="kpi-unit">Pa</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Total dP</div>
                  <div className="kpi-value">{fmt(disp.dp_total, 4)} <span className="kpi-unit">{u.dp}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Gradient</div>
                  <div className="kpi-value">{fmt(disp.dp_per_100m, 4)} <span className="kpi-unit">{u.dp_per_length}</span></div>
                </div>
              </div>

              <h3 className="result-section-title">Hydraulic Criteria</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr><th>Check</th><th>Status</th><th>Notes</th></tr>
                  </thead>
                  <tbody>
                    {(s.checks ?? []).map((c: any, idx: number) => (
                      <tr key={`${c.name}-${idx}`}>
                        <td>{c.name}</td>
                        <td><VerdictBadge status={c.status} /></td>
                        <td>{c.message}</td>
                      </tr>
                    ))}
                    {result.slope ? (
                      <tr>
                        <td>{result.slope.name}</td>
                        <td><VerdictBadge status={result.slope.status} /></td>
                        <td>{result.slope.message}</td>
                      </tr>
                    ) : null}
                    <tr>
                      <td>Thermal sanitization</td>
                      <td><VerdictBadge status={result.thermal.status} /></td>
                      <td>{result.thermal.message}</td>
                    </tr>
                    <tr>
                      <td>Roughness regime</td>
                      <td>
                        <VerdictBadge
                          status={s.roughness_regime === 'smooth' ? 'PASS' : 'WARN'}
                          label={s.roughness_regime}
                        />
                      </td>
                      <td>{s.roughness_regime_message}</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              {result.deadlegs?.length ? (
                <>
                  <h3 className="result-section-title">Dead-Legs</h3>
                  <div className="lc-table-wrap">
                    <table className="lc-table">
                      <thead>
                        <tr>
                          <th>Name</th>
                          <th>Branch</th>
                          <th className="num">L/d</th>
                          <th className="num">Penetration</th>
                          <th className="num">Stagnant zone</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.deadlegs.map((x: any, idx: number) => (
                          <tr key={`${x.name}-${idx}`}>
                            <td>{x.name}</td>
                            <td>{x.branch_tube}</td>
                            <td className="num">{fmt(x.l_over_d, 2)}</td>
                            <td className="num">{fmt(x.penetration_mm, 1)} mm</td>
                            <td className="num">{fmt(x.stagnant_mm, 1)} mm</td>
                            <td><VerdictBadge status={x.status} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : null}

              {result.holdup ? (
                <>
                  <h3 className="result-section-title">Hold-Up Volume</h3>
                  <div className="kpi-grid">
                    <div className="kpi-card">
                      <div className="kpi-label">Line volume</div>
                      <div className="kpi-value">{fmt(result.holdup.line_volume_l, 2)} <span className="kpi-unit">L</span></div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Dead-leg volume</div>
                      <div className="kpi-value">{fmt(result.holdup.deadleg_volume_l, 3)} <span className="kpi-unit">L</span></div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Total</div>
                      <div className="kpi-value">{fmt(result.holdup.total_volume_l, 2)} <span className="kpi-unit">L</span></div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Stagnant volume</div>
                      <div className="kpi-value">{fmt(result.holdup.stagnant_volume_l, 3)} <span className="kpi-unit">L</span></div>
                    </div>
                  </div>
                  <NoticeBox variant={result.holdup.stagnant_volume_l > 0 ? 'warn' : 'info'}>
                    {result.holdup.message}
                  </NoticeBox>
                </>
              ) : null}

              {result.comparison?.length ? (
                <>
                  <h3 className="result-section-title">Size Comparison Table</h3>
                  <div className="lc-table-wrap">
                    <table className="lc-table">
                      <thead>
                        <tr>
                          <th>Tube</th>
                          <th className="num">ID (mm)</th>
                          <th className="num">v ({u.velocity})</th>
                          <th className="num">Re</th>
                          <th className="num">tw (Pa)</th>
                          <th className="num">dP ({u.dp})</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.comparison.map((c: any) => (
                          <tr
                            key={c.label}
                            className={c.label === disp.label ? 'is-selected' : undefined}
                          >
                            <td>{c.label}</td>
                            <td className="num">{fmt(c.id_mm, 2)}</td>
                            <td className="num">{fmt(c.velocity, 2)}</td>
                            <td className="num">{Number(c.reynolds).toExponential(2)}</td>
                            <td className="num">{fmt(c.wall_shear_pa, 2)}</td>
                            <td className="num">{fmt(c.dp_total, 4)}</td>
                            <td><VerdictBadge status={c.status} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : null}

              {(result.warnings ?? []).map((w: string, idx: number) => (
                <NoticeBox key={`${w}-${idx}`} variant="warn">{w}</NoticeBox>
              ))}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
