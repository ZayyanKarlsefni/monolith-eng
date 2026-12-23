import { useState } from 'react';
import { runThickness } from '../api/client';
import { parseNumOrNull } from '../components/shared/FittingListEditor';
import { FieldSection } from '../components/ui/FieldSection';
import { NoticeBox } from '../components/ui/NoticeBox';
import { PrintHeader } from '../components/ui/PrintHeader';
import { QuantityField } from '../components/ui/QuantityField';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { useMeta } from '../context/MetaContext';
import { usePersistentState } from '../hooks/usePersistentState';
import type { ThicknessRequest, UnitSystem } from '../types/api';

interface ThicknessFormState {
  tag: string;
  unitSystem: UnitSystem;
  nps: string;
  schedule: string;
  minSchedule: string;
  millTolPct: string;
  pVal: string;
  pUnit: string;
  tVal: string;
  tUnit: string;
  matSource: 'database' | 'manual';
  matId: string;
  manualS: string;
  manualSUnit: string;
  yClass: 'ferritic' | 'austenitic' | 'other_ductile' | 'nickel_special' | 'cast_iron';
  weldType: string;
  caVal: string;
  caUnit: string;
  maVal: string;
  maUnit: string;
  bendRadius: string;
  bendUnit: string;
  bendLoc: 'intrados' | 'extrados' | 'sidewall';
  hydrotest: boolean;
  testTemp: string;
  testTempUnit: string;
  flangeCheck: boolean;
  flangeGroup: string;
}

const DEFAULT_THICKNESS_STATE: ThicknessFormState = {
  tag: '',
  unitSystem: 'SI',
  nps: '6',
  schedule: '',
  minSchedule: '',
  millTolPct: '12.5',
  pVal: '18',
  pUnit: 'barg',
  tVal: '150',
  tUnit: 'C',
  matSource: 'database',
  matId: 'A106-B',
  manualS: '',
  manualSUnit: 'MPa',
  yClass: 'ferritic',
  weldType: 'seamless',
  caVal: '3',
  caUnit: 'mm',
  maVal: '0',
  maUnit: 'mm',
  bendRadius: '',
  bendUnit: 'mm',
  bendLoc: 'intrados',
  hydrotest: true,
  testTemp: '20',
  testTempUnit: 'C',
  flangeCheck: false,
  flangeGroup: '1.1',
};

function fmt(v: number | null | undefined, nd = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(nd);
}

export function ThicknessPage() {
  const { meta } = useMeta();
  const [state, setState, resetState] = usePersistentState<ThicknessFormState>(
    'pipe_toolkit.thickness.v1',
    DEFAULT_THICKNESS_STATE
  );
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!meta) return null;

  const patch = (partial: Partial<ThicknessFormState>) =>
    setState((prev) => ({ ...prev, ...partial }));

  const availSchedules = meta.schedules_by_nps[state.nps] ?? [];
  const activeMat = meta.materials.find((m) => m.id === state.matId);
  const unverifiedCount = meta.materials.filter((m) => m.status !== 'verified').length;

  const handleNpsChange = (nextNps: string) => {
    const nextList = meta.schedules_by_nps[nextNps] ?? [];
    patch({
      nps: nextNps,
      schedule: nextList.includes(state.schedule) ? state.schedule : '',
      minSchedule: nextList.includes(state.minSchedule) ? state.minSchedule : '',
    });
  };

  const handleUnitSystemChange = (nextSys: UnitSystem) => {
    const s = meta.unit_sets[nextSys];
    patch({
      unitSystem: nextSys,
      pUnit: s.pressure,
      tUnit: s.temperature,
      testTempUnit: s.temperature,
      manualSUnit: s.stress,
      caUnit: s.wall,
      maUnit: s.wall,
      bendUnit: s.wall,
    });
  };

  const handleSubmit = async () => {
    setLoading(true);
    setError(null);
    try {
      const brVal = parseNumOrNull(state.bendRadius);
      const mill = parseNumOrNull(state.millTolPct);
      const req: ThicknessRequest = {
        unit_system: state.unitSystem,
        tag: state.tag.trim() || null,
        nps: state.nps,
        schedule: state.schedule || null,
        design_pressure: { value: parseNumOrNull(state.pVal) ?? 0, unit: state.pUnit },
        design_temperature: { value: parseNumOrNull(state.tVal) ?? 0, unit: state.tUnit },
        material:
          state.matSource === 'manual'
            ? {
                source: 'manual',
                stress: { value: parseNumOrNull(state.manualS) ?? 0, unit: state.manualSUnit },
                y_class: state.yClass,
                label: 'Custom (S manual)',
              }
            : { source: 'database', material_id: state.matId },
        weld_type: state.weldType,
        corrosion_allowance: { value: parseNumOrNull(state.caVal) ?? 0, unit: state.caUnit },
        mechanical_allowance: { value: parseNumOrNull(state.maVal) ?? 0, unit: state.maUnit },
        mill_tolerance_pct: mill === null ? 12.5 : mill,
        min_schedule: state.minSchedule || null,
        bend_radius: brVal !== null ? { value: brVal, unit: state.bendUnit } : null,
        bend_location: state.bendLoc,
        include_ladder: true,
        hydrotest: state.hydrotest,
        test_temperature: {
          value: parseNumOrNull(state.testTemp) ?? 20,
          unit: state.testTempUnit,
        },
        flange_check: state.flangeCheck,
        flange_group: state.flangeCheck
          ? state.flangeGroup || meta.flange_default_group
          : null,
      };
      const res = await runThickness(req);
      setResult(res);
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Thickness calculation failed.');
    } finally {
      setLoading(false);
    }
  };

  const disp = result?.display;
  const u = disp?.units;

  return (
    <div>
      <PrintHeader
        moduleTitle="07. Wall Thickness ASME B31.3"
        tag={result?.tag ?? state.tag}
        unitSystem={state.unitSystem}
        standardRef="ASME B31.3 para. 304.1.2, para. 304.2.1, ASME B16.5"
      />

      <div className="page-head no-print">
        <div>
          <h1>07. Wall Thickness (ASME B31.3)</h1>
          <p className="page-head-sub">
            Straight pipe &amp; bend pressure design, hydrostatic test pressure, schedule MAWP
            comparison, and ASME B16.5 flange rating check.
          </p>
        </div>
      </div>

      {unverifiedCount > 0 ? (
        <NoticeBox variant="warn">
          <strong>
            {unverifiedCount} of {meta.materials.length} materials are marked indicative.
          </strong>{' '}
          Allowable stresses have not been verified against your project&apos;s ASME B31.3 edition.
          Verify against Table A-1 in <code>data/allowable_stress.json</code> or enter S manually.
        </NoticeBox>
      ) : null}

      <div className="sizing-layout">
        <form
          className="lc-panel sizing-input-col"
          onSubmit={(e) => {
            e.preventDefault();
            handleSubmit();
          }}
        >
          <h2 className="panel-title">Pressure Design Parameters</h2>

          <FieldSection legend="General &amp; Design Conditions">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="th-tag">Tag / Line Number</label>
                <input
                  id="th-tag"
                  type="text"
                  value={state.tag}
                  placeholder="e.g. P-101-6in"
                  onChange={(e) => patch({ tag: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="th-units">Unit System</label>
                <select
                  id="th-units"
                  value={state.unitSystem}
                  onChange={(e) => handleUnitSystemChange(e.target.value as UnitSystem)}
                >
                  <option value="SI">SI</option>
                  <option value="US">US</option>
                </select>
              </div>
              <QuantityField
                label="Design Pressure"
                value={state.pVal}
                onValueChange={(v) => patch({ pVal: v })}
                unit={state.pUnit}
                onUnitChange={(u) => patch({ pUnit: u })}
                units={meta.units.pressure}
              />
              <QuantityField
                label="Design Temperature"
                value={state.tVal}
                onValueChange={(v) => patch({ tVal: v })}
                unit={state.tUnit}
                onUnitChange={(u) => patch({ tUnit: u })}
                units={meta.units.temperature}
              />
            </div>
          </FieldSection>

          <FieldSection legend="Geometry">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="th-nps">NPS</label>
                <select
                  id="th-nps"
                  value={state.nps}
                  onChange={(e) => handleNpsChange(e.target.value)}
                >
                  {meta.nps.map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="th-sch">Schedule</label>
                <select
                  id="th-sch"
                  value={state.schedule}
                  onChange={(e) => patch({ schedule: e.target.value })}
                >
                  <option value="">(auto-select thinnest passing)</option>
                  {availSchedules.map((s) => (
                    <option key={s} value={s}>Sch {s}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="th-minsch">Spec Minimum Schedule</label>
                <select
                  id="th-minsch"
                  value={state.minSchedule}
                  onChange={(e) => patch({ minSchedule: e.target.value })}
                >
                  <option value="">(no minimum limit)</option>
                  {availSchedules.map((s) => (
                    <option key={s} value={s}>Sch {s}</option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="th-mill">Mill Tolerance (%)</label>
                <input
                  id="th-mill"
                  type="number"
                  step="any"
                  value={state.millTolPct}
                  onChange={(e) => patch({ millTolPct: e.target.value })}
                />
              </div>
            </div>
          </FieldSection>

          <FieldSection legend="Material">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="th-msrc">Allowable Stress S Source</label>
                <select
                  id="th-msrc"
                  value={state.matSource}
                  onChange={(e) =>
                    patch({ matSource: e.target.value as 'database' | 'manual' })
                  }
                >
                  <option value="database">Material database</option>
                  <option value="manual">Enter S manually</option>
                </select>
              </div>

              {state.matSource === 'database' ? (
                <div className="field-block">
                  <label className="field-label" htmlFor="th-mat">Material</label>
                  <select
                    id="th-mat"
                    value={state.matId}
                    onChange={(e) => patch({ matId: e.target.value })}
                  >
                    {meta.materials.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.label}{m.status === 'verified' ? ' [verified]' : ''}
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <>
                  <QuantityField
                    label="Allowable Stress S"
                    value={state.manualS}
                    onValueChange={(v) => patch({ manualS: v })}
                    unit={state.manualSUnit}
                    onUnitChange={(u) => patch({ manualSUnit: u })}
                    units={meta.units.stress}
                    placeholder="e.g. 137.9"
                  />
                  <div className="field-block">
                    <label className="field-label" htmlFor="th-ycls">Y Class (Table 304.1.1)</label>
                    <select
                      id="th-ycls"
                      value={state.yClass}
                      onChange={(e) =>
                        patch({ yClass: e.target.value as ThicknessFormState['yClass'] })
                      }
                    >
                      {Object.entries(meta.y_classes).map(([k, v]) => (
                        <option key={k} value={k}>{v}</option>
                      ))}
                    </select>
                  </div>
                </>
              )}

              <div className="field-block">
                <label className="field-label" htmlFor="th-weld">Weld Joint Type (Factor E)</label>
                <select
                  id="th-weld"
                  value={state.weldType}
                  onChange={(e) => patch({ weldType: e.target.value })}
                >
                  {meta.weld_types.map((w) => (
                    <option key={w.key} value={w.key}>
                      {w.label} - E = {w.E.toFixed(2)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="preview-strip">
              {state.matSource === 'manual'
                ? 'S entered manually (overrides database without verification warning).'
                : activeMat
                  ? `${activeMat.family} | ${activeMat.form}\nY class: ${activeMat.y_class} | default Ej: ${activeMat.e_default}\ntemp range: ${activeMat.min_temp_c ?? '-'} .. ${activeMat.max_temp_c} C | status: ${activeMat.status}`
                  : ''}
            </div>
          </FieldSection>

          <FieldSection legend="Allowances &amp; Bend">
            <div className="form-grid">
              <QuantityField
                label="Corrosion Allowance"
                value={state.caVal}
                onValueChange={(v) => patch({ caVal: v })}
                unit={state.caUnit}
                onUnitChange={(u) => patch({ caUnit: u })}
                units={meta.units.length}
              />
              <QuantityField
                label="Mechanical Allowance"
                value={state.maVal}
                onValueChange={(v) => patch({ maVal: v })}
                unit={state.maUnit}
                onUnitChange={(u) => patch({ maUnit: u })}
                units={meta.units.length}
              />
              <QuantityField
                label="Bend Radius (optional)"
                value={state.bendRadius}
                onValueChange={(v) => patch({ bendRadius: v })}
                unit={state.bendUnit}
                onUnitChange={(u) => patch({ bendUnit: u })}
                units={meta.units.length}
                placeholder="blank = straight pipe"
              />
              <div className="field-block">
                <label className="field-label" htmlFor="th-bloc">Bend Location</label>
                <select
                  id="th-bloc"
                  value={state.bendLoc}
                  onChange={(e) =>
                    patch({ bendLoc: e.target.value as ThicknessFormState['bendLoc'] })
                  }
                >
                  <option value="intrados">Intrados (inner side - most critical)</option>
                  <option value="extrados">Extrados (outer side)</option>
                  <option value="sidewall">Sidewall (neutral axis)</option>
                </select>
              </div>
            </div>
          </FieldSection>

          <FieldSection legend="Hydrotest &amp; ASME B16.5 Flange">
            <label className="checkbox-row" htmlFor="th-hydro">
              <input
                id="th-hydro"
                type="checkbox"
                checked={state.hydrotest}
                onChange={(e) => patch({ hydrotest: e.target.checked })}
              />
              <span>Calculate hydrostatic test pressure (para. 345.4.2)</span>
            </label>
            <label className="checkbox-row" htmlFor="th-flange">
              <input
                id="th-flange"
                type="checkbox"
                checked={state.flangeCheck}
                onChange={(e) => patch({ flangeCheck: e.target.checked })}
              />
              <span>Check ASME B16.5 flange P-T rating</span>
            </label>
            <div className="form-grid">
              <QuantityField
                label="Test Temperature"
                value={state.testTemp}
                onValueChange={(v) => patch({ testTemp: v })}
                unit={state.testTempUnit}
                onUnitChange={(u) => patch({ testTempUnit: u })}
                units={meta.units.temperature}
              />
              {state.flangeCheck ? (
                <div className="field-block">
                  <label className="field-label" htmlFor="th-fgrp">Flange Material Group</label>
                  <select
                    id="th-fgrp"
                    value={state.flangeGroup || meta.flange_default_group}
                    onChange={(e) => patch({ flangeGroup: e.target.value })}
                  >
                    {(meta.flange_groups ?? []).map((g) => (
                      <option key={g.key} value={g.key}>
                        {g.label} [{g.status}]
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}
            </div>
          </FieldSection>

          <div className="actions-bar">
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Calculating...' : 'Calculate Thickness'}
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
              <h3>Calculating ASME B31.3 thickness...</h3>
              <p>Interpolating allowable stress and evaluating pipe schedules.</p>
            </div>
          ) : error ? (
            <NoticeBox variant="err" title="Calculation failed">{error}</NoticeBox>
          ) : !result ? (
            <div className="empty-state">
              <h3>No wall thickness results yet</h3>
              <p>Enter design conditions, then click <strong>Calculate Thickness</strong>.</p>
            </div>
          ) : (
            <>
              <div className="result-headline">
                <div>
                  <div className="headline-size">
                    {result.selected_schedule ? `Sch ${result.selected_schedule}` : '-'}
                  </div>
                  <div className="headline-meta">
                    {result.nps ? `${result.nps}" | ` : ''}
                    OD {fmt(disp.od, 2)} {u.wall}
                    {disp.selected_wall ? ` | wall ${fmt(disp.selected_wall, 2)} ${u.wall}` : ''}
                    {disp.selected_id ? ` | ID ${fmt(disp.selected_id, 2)} ${u.wall}` : ''}
                    {result.tag ? ` | tag: ${result.tag}` : ''}
                  </div>
                </div>
                <VerdictBadge status={result.verdict} />
              </div>

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">t (pressure)</div>
                  <div className="kpi-value">{fmt(disp.t_pressure, 3)} <span className="kpi-unit">{u.wall}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">tm = t + c</div>
                  <div className="kpi-value">{fmt(disp.t_minimum, 3)} <span className="kpi-unit">{u.wall}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Req nominal T</div>
                  <div className="kpi-value">{fmt(disp.t_nominal_required, 3)} <span className="kpi-unit">{u.wall}</span></div>
                </div>
                {disp.wall_after_allowances !== null && disp.wall_after_allowances !== undefined ? (
                  <div className="kpi-card">
                    <div className="kpi-label">Remaining wall</div>
                    <div className="kpi-value">{fmt(disp.wall_after_allowances, 3)} <span className="kpi-unit">{u.wall}</span></div>
                  </div>
                ) : null}
                {result.utilisation_pct !== null && Number.isFinite(result.utilisation_pct) ? (
                  <div className="kpi-card">
                    <div className="kpi-label">Utilization</div>
                    <div className="kpi-value">{fmt(result.utilisation_pct, 1)} <span className="kpi-unit">%</span></div>
                  </div>
                ) : null}
                {disp.mawp !== null && disp.mawp !== undefined ? (
                  <div className="kpi-card">
                    <div className="kpi-label">MAWP</div>
                    <div className="kpi-value">{fmt(disp.mawp, 2)} <span className="kpi-unit">{u.pressure}</span></div>
                  </div>
                ) : null}
              </div>

              <h3 className="result-section-title">Formulas &amp; Factors</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr><th>Term</th><th className="num">Value</th><th>Basis</th></tr>
                  </thead>
                  <tbody>
                    <tr><td>P - design pressure (gauge)</td><td className="num">{fmt(disp.design_pressure, 4)} {u.pressure}</td><td>Input</td></tr>
                    <tr><td>D - outside diameter</td><td className="num">{fmt(disp.od, 3)} {u.wall}</td><td>ASME B36.10M</td></tr>
                    <tr><td>S - allowable stress</td><td className="num">{fmt(disp.stress, 2)} {u.stress}</td><td>{result.material.label} @ {fmt(disp.design_temperature, 0)} {u.temperature} ({result.material.source})</td></tr>
                    <tr><td>E - quality factor</td><td className="num">{fmt(result.quality_factor_e, 3)}</td><td>{result.factors.e_basis}</td></tr>
                    <tr><td>W - weld strength reduction</td><td className="num">{fmt(result.weld_factor_w, 3)}</td><td>{result.factors.w_basis}</td></tr>
                    <tr><td>Y - coefficient</td><td className="num">{fmt(result.y_coefficient, 4)}</td><td>{result.y_basis}</td></tr>
                    <tr><td>c - corrosion allowance</td><td className="num">{fmt(disp.corrosion_allowance, 3)} {u.wall}</td><td>Input</td></tr>
                    <tr><td>c - mechanical allowance</td><td className="num">{fmt(disp.mechanical_allowance, 3)} {u.wall}</td><td>Threading / grooving</td></tr>
                    <tr><td>Mill tolerance</td><td className="num">{fmt(result.mill_tolerance_pct, 1)} %</td><td>Pipe mill tolerance</td></tr>
                    {disp.hoop_stress !== null && disp.hoop_stress !== undefined ? (
                      <tr><td>Actual hoop stress</td><td className="num">{fmt(disp.hoop_stress, 2)} {u.stress}</td><td>On remaining wall vs S</td></tr>
                    ) : null}
                  </tbody>
                </table>
              </div>

              {result.hydrotest && !result.hydrotest.error ? (
                <>
                  <h3 className="result-section-title">Hydrostatic Leak Test (para. 345.4.2)</h3>
                  <NoticeBox variant="info">
                    Test pressure = 1.5 * P_design * (S_test/S_design) = 1.5 *{' '}
                    {fmt(disp.design_pressure, 3)} * {fmt(result.hydrotest.ratio, 4)} ={' '}
                    <strong>
                      {fmt(result.hydrotest.test_pressure_display, 3)} {u.pressure}
                    </strong>{' '}
                    (at {fmt(result.hydrotest.test_temperature_c, 0)} C)
                  </NoticeBox>
                </>
              ) : result.hydrotest?.error ? (
                <NoticeBox variant="warn">{result.hydrotest.error}</NoticeBox>
              ) : null}

              {result.flange ? (
                <>
                  <h3 className="result-section-title">ASME B16.5 Flange Rating</h3>
                  {result.flange.error ? (
                    <NoticeBox variant="err">{result.flange.error}</NoticeBox>
                  ) : (
                    <>
                      <NoticeBox variant={result.flange.status_verdict === 'PASS' ? 'info' : 'err'}>
                        <VerdictBadge status={result.flange.status_verdict} />{' '}
                        {result.flange.message}
                      </NoticeBox>
                      <div className="lc-table-wrap">
                        <table className="lc-table">
                          <thead>
                            <tr>
                              <th>Class</th>
                              <th className="num">Rating (barg)</th>
                              <th className="num">Margin</th>
                              <th>Adequate</th>
                            </tr>
                          </thead>
                          <tbody>
                            {result.flange.candidates.map((c: any) => (
                              <tr
                                key={c.class}
                                className={
                                  c.class === result.flange.selected_class ? 'is-selected' : undefined
                                }
                              >
                                <td>Class {c.class}</td>
                                <td className="num">{fmt(c.rating_barg, 2)}</td>
                                <td className="num">{c.adequate ? `${fmt(c.margin_pct, 1)}%` : '-'}</td>
                                <td>
                                  <VerdictBadge
                                    status={c.adequate ? 'PASS' : 'FAIL'}
                                    label={c.adequate ? 'yes' : 'no'}
                                  />
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </>
                  )}
                </>
              ) : null}

              {result.ladder?.length ? (
                <>
                  <h3 className="result-section-title">MAWP by Schedule</h3>
                  <div className="lc-table-wrap">
                    <table className="lc-table">
                      <thead>
                        <tr>
                          <th>Schedule</th>
                          <th className="num">Wall ({u.wall})</th>
                          <th className="num">ID ({u.wall})</th>
                          <th className="num">Remaining (mm)</th>
                          <th className="num">MAWP ({u.pressure})</th>
                          <th>Passing</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.ladder.map((r: any) => (
                          <tr
                            key={r.schedule}
                            className={
                              r.schedule === result.selected_schedule ? 'is-selected' : undefined
                            }
                          >
                            <td>Sch {r.schedule}</td>
                            <td className="num">{fmt(r.wall_display, 2)}</td>
                            <td className="num">{fmt(r.id_display, 2)}</td>
                            <td className="num">{fmt(r.wall_after_allowances_mm, 3)}</td>
                            <td className="num">{fmt(r.mawp_display, 2)}</td>
                            <td>
                              <VerdictBadge
                                status={r.adequate ? 'PASS' : 'FAIL'}
                                label={r.adequate ? 'yes' : 'no'}
                              />
                            </td>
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

              {result.notes?.length ? (
                <details className="details-box">
                  <summary>Notes &amp; limits</summary>
                  <div className="preview-strip">
                    {`${result.notes.join('\n\n')}\n\n${result.basis_note}`}
                  </div>
                </details>
              ) : null}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
