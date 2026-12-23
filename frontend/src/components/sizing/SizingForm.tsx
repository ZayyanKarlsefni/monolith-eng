import { useEffect, useState } from 'react';
import { fetchFluidPreview } from '../../api/client';
import type { FluidPreview, MetaResponse } from '../../types/api';
import { FieldSection } from '../ui/FieldSection';
import { QuantityField } from '../ui/QuantityField';
import {
  applyUnitSystemDefaults,
  parseNum,
  type FittingRowState,
  type SizingFormState,
} from './sizingState';

interface SizingFormProps {
  meta: MetaResponse;
  state: SizingFormState;
  setState: React.Dispatch<React.SetStateAction<SizingFormState>>;
  onSubmit: () => void;
  onReset: () => void;
  onPrint: () => void;
  submitting: boolean;
  hasResult: boolean;
}

const SCHEDULES_ORDER = [
  '5S', '10S', '10', '20', '30', 'STD', '40S', '40', 'XS',
  '80S', '60', '80', '100', '120', '140', '160', 'XXS',
];

function fmtPreview(v: number | null | undefined, nd = 3): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(nd);
}

export function SizingForm({
  meta,
  state,
  setState,
  onSubmit,
  onReset,
  onPrint,
  submitting,
  hasResult,
}: SizingFormProps) {
  const [fluidPreview, setFluidPreview] = useState<FluidPreview | null>(null);
  const [fluidPreviewErr, setFluidPreviewErr] = useState<string | null>(null);
  const [tplPreview, setTplPreview] = useState<FluidPreview | null>(null);
  const [tplPreviewErr, setTplPreviewErr] = useState<string | null>(null);

  const patch = (partial: Partial<SizingFormState>) => {
    setState((prev) => ({ ...prev, ...partial }));
  };

  // Live CoolProp preview for primary fluid
  useEffect(() => {
    if (state.fluidSource === 'manual' || state.phase === 'twophase') {
      setFluidPreview(null);
      setFluidPreviewErr(null);
      return;
    }
    const p = parseNum(state.pVal);
    const t = parseNum(state.tVal);
    if (p === null || t === null) {
      setFluidPreview(null);
      setFluidPreviewErr(null);
      return;
    }

    const controller = new AbortController();
    fetchFluidPreview(
      {
        name: state.fluidName,
        pressure: p,
        pressure_unit: state.pUnit,
        temperature: t,
        temperature_unit: state.tUnit,
      },
      controller.signal
    )
      .then((d) => {
        setFluidPreview(d);
        setFluidPreviewErr(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setFluidPreview(null);
        setFluidPreviewErr(err instanceof Error ? err.message : 'Lookup failed');
      });

    return () => controller.abort();
  }, [
    state.fluidSource,
    state.phase,
    state.fluidName,
    state.pVal,
    state.pUnit,
    state.tVal,
    state.tUnit,
  ]);

  // Live CoolProp preview for two-phase separate liquid stream
  useEffect(() => {
    if (
      state.phase !== 'twophase' ||
      state.tpDef !== 'separate' ||
      state.tplSource === 'manual'
    ) {
      setTplPreview(null);
      setTplPreviewErr(null);
      return;
    }
    const p = parseNum(state.tplP);
    const t = parseNum(state.tplT);
    if (p === null || t === null) {
      setTplPreview(null);
      setTplPreviewErr(null);
      return;
    }

    const controller = new AbortController();
    fetchFluidPreview(
      {
        name: state.tplName,
        pressure: p,
        pressure_unit: state.tplPUnit,
        temperature: t,
        temperature_unit: state.tplTUnit,
      },
      controller.signal
    )
      .then((d) => {
        setTplPreview(d);
        setTplPreviewErr(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setTplPreview(null);
        setTplPreviewErr(err instanceof Error ? err.message : 'Lookup failed');
      });

    return () => controller.abort();
  }, [
    state.phase,
    state.tpDef,
    state.tplSource,
    state.tplName,
    state.tplP,
    state.tplPUnit,
    state.tplT,
    state.tplTUnit,
  ]);

  const isTwoPhaseSeparate = state.phase === 'twophase' && state.tpDef === 'separate';
  const flowUnits = state.flowBasis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
  const tplFlowUnits = state.tplBasis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
  const tpgFlowUnits = state.tpgBasis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;

  const fittingGroups = meta.fittings.reduce<Record<string, typeof meta.fittings>>((acc, item) => {
    (acc[item.group] ??= []).push(item);
    return acc;
  }, {});

  const matchingServices = meta.services.filter((s) => s.phase === state.phase);
  const otherServices = meta.services.filter((s) => s.phase !== state.phase);
  const activeService = meta.services.find((s) => s.key === state.service);
  const activeBeamCase = meta.beam_cases.find((b) => b.key === state.supCase);
  const activeInsMat = meta.insulation_materials.find((m) => m.key === state.insMat);

  const handlePhaseChange = (nextPhase: SizingFormState['phase']) => {
    const matches = meta.services.filter((s) => s.phase === nextPhase);
    const keepCurrent = matches.some((s) => s.key === state.service);
    patch({
      phase: nextPhase,
      service: keepCurrent ? state.service : (matches[0]?.key ?? state.service),
    });
  };

  const handleFlowBasisChange = (
    field: 'flowBasis' | 'tplBasis' | 'tpgBasis',
    unitField: 'flowUnit' | 'tplFlowUnit' | 'tpgFlowUnit',
    nextBasis: 'volumetric' | 'mass',
    bulkDefault?: string
  ) => {
    const s = meta.unit_sets[state.unitSystem];
    const list = nextBasis === 'mass' ? meta.units.mass_flow : meta.units.vol_flow;
    const want = nextBasis === 'mass' ? (bulkDefault ?? s.mass_flow) : s.vol_flow;
    const nextUnit = list.includes(want) ? want : (nextBasis === 'mass' ? s.mass_flow : s.vol_flow);
    patch({ [field]: nextBasis, [unitField]: nextUnit } as Partial<SizingFormState>);
  };

  const updateFitting = (id: string, change: Partial<FittingRowState>) => {
    patch({
      fittings: state.fittings.map((row) => (row.id === id ? { ...row, ...change } : row)),
    });
  };

  const addFittingRow = () => {
    patch({
      fittings: [
        ...state.fittings,
        {
          id: `fit-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          key: meta.fittings[0]?.key ?? 'elbow_90_lr',
          quantity: '1',
          beta: '',
          angleOrK: '',
        },
      ],
    });
  };

  const removeFittingRow = (id: string) => {
    patch({ fittings: state.fittings.filter((row) => row.id !== id) });
  };

  const bulkUnitDefault = state.unitSystem === 'SI' ? 't/h' : 'lb/h';

  return (
    <form
      className="lc-panel sizing-input-col"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
    >
      <h2 className="panel-title">Input Parameters</h2>

      <FieldSection legend="General">
        <div className="form-grid form-grid-2">
          <div className="field-block">
            <label className="field-label" htmlFor="sz-tag">
              Tag / Line Number
            </label>
            <input
              id="sz-tag"
              type="text"
              value={state.tag}
              placeholder='e.g. P-1001-6"-CS'
              onChange={(e) => patch({ tag: e.target.value })}
            />
          </div>

          <div className="field-block">
            <label className="field-label" htmlFor="sz-unit-sys">
              Unit System
            </label>
            <select
              id="sz-unit-sys"
              value={state.unitSystem}
              onChange={(e) =>
                setState((prev) =>
                  applyUnitSystemDefaults(prev, e.target.value as SizingFormState['unitSystem'], meta)
                )
              }
            >
              <option value="SI">SI (m, bar, m/s)</option>
              <option value="US">US (ft, psi, ft/s)</option>
            </select>
          </div>

          <div className="field-block">
            <label className="field-label" htmlFor="sz-mode">
              Mode
            </label>
            <select
              id="sz-mode"
              value={state.mode}
              onChange={(e) => patch({ mode: e.target.value as SizingFormState['mode'] })}
            >
              <option value="auto">Auto-select minimum size</option>
              <option value="compare">Auto + comparison table</option>
              <option value="check">Check specified size</option>
            </select>
          </div>

          <div className="field-block">
            <label className="field-label" htmlFor="sz-phase">
              Phase
            </label>
            <select
              id="sz-phase"
              value={state.phase}
              onChange={(e) => handlePhaseChange(e.target.value as SizingFormState['phase'])}
            >
              <option value="liquid">Liquid</option>
              <option value="gas">Gas / vapor</option>
              <option value="steam">Steam</option>
              <option value="twophase">Two-phase (gas + liquid)</option>
            </select>
          </div>
        </div>
      </FieldSection>

      {!isTwoPhaseSeparate ? (
        <FieldSection legend="Fluid">
          <div className="form-grid">
            <div className="field-block">
              <label className="field-label" htmlFor="sz-fsrc">
                Property Source
              </label>
              <select
                id="sz-fsrc"
                value={state.fluidSource}
                onChange={(e) =>
                  patch({ fluidSource: e.target.value as SizingFormState['fluidSource'] })
                }
              >
                <option value="coolprop">CoolProp (auto from P &amp; T)</option>
                <option value="manual">Manual</option>
              </select>
            </div>

            <div className="field-block">
              <label className="field-label" htmlFor="sz-fname">
                Fluid
              </label>
              <select
                id="sz-fname"
                value={state.fluidName}
                onChange={(e) => patch({ fluidName: e.target.value })}
              >
                {meta.fluids.map((f) => (
                  <option key={f} value={f}>
                    {f}
                  </option>
                ))}
              </select>
            </div>

            <QuantityField
              label="Operating Pressure"
              value={state.pVal}
              onValueChange={(v) => patch({ pVal: v })}
              unit={state.pUnit}
              onUnitChange={(u) => patch({ pUnit: u })}
              units={meta.units.pressure}
            />

            <QuantityField
              label="Operating Temperature"
              value={state.tVal}
              onValueChange={(v) => patch({ tVal: v })}
              unit={state.tUnit}
              onUnitChange={(u) => patch({ tUnit: u })}
              units={meta.units.temperature}
            />

            <QuantityField
              label="Density"
              value={state.rhoVal}
              onValueChange={(v) => patch({ rhoVal: v })}
              unit={state.rhoUnit}
              onUnitChange={(u) => patch({ rhoUnit: u })}
              units={meta.units.density}
              placeholder={state.fluidSource === 'manual' ? 'required' : 'blank = CoolProp'}
            />

            <QuantityField
              label="Viscosity"
              value={state.muVal}
              onValueChange={(v) => patch({ muVal: v })}
              unit={state.muUnit}
              onUnitChange={(u) => patch({ muUnit: u })}
              units={meta.units.viscosity}
              placeholder={state.fluidSource === 'manual' ? 'required' : 'blank = CoolProp'}
            />
          </div>

          {fluidPreviewErr ? (
            <div className="preview-strip">[!] {fluidPreviewErr}</div>
          ) : fluidPreview ? (
            <div className="preview-strip">
              {`phase ${fluidPreview.phase}  |  rho ${fmtPreview(fluidPreview.density, 3)} kg/m3  |  mu ${fmtPreview(fluidPreview.viscosity_cP, 5)} cP  |  nu ${fmtPreview(fluidPreview.kinematic_viscosity_cSt, 4)} cSt`}
              {fluidPreview.compressible && fluidPreview.speed_of_sound
                ? `  |  a ${fmtPreview(fluidPreview.speed_of_sound, 1)} m/s`
                : ''}
              {fluidPreview.compressible && fluidPreview.z_factor
                ? `  |  Z ${fmtPreview(fluidPreview.z_factor, 4)}`
                : ''}
              {fluidPreview.vapor_pressure_pa
                ? `  |  Pvap ${fmtPreview(fluidPreview.vapor_pressure_pa / 1e5, 4)} bar-a`
                : ''}
            </div>
          ) : null}
        </FieldSection>
      ) : null}

      {!isTwoPhaseSeparate ? (
        <FieldSection legend="Flow Rate">
          <div className="form-grid">
            <div className="field-block">
              <label className="field-label" htmlFor="sz-fbasis">
                Basis
              </label>
              <select
                id="sz-fbasis"
                value={state.flowBasis}
                onChange={(e) =>
                  handleFlowBasisChange(
                    'flowBasis',
                    'flowUnit',
                    e.target.value as 'volumetric' | 'mass'
                  )
                }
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
      ) : null}

      {state.phase === 'twophase' ? (
        <FieldSection legend="Two-phase">
          <div className="form-grid">
            <div className="field-block">
              <label className="field-label" htmlFor="sz-tp-corr">
                Correlation
              </label>
              <select
                id="sz-tp-corr"
                value={state.tpCorr}
                onChange={(e) =>
                  patch({ tpCorr: e.target.value as SizingFormState['tpCorr'] })
                }
              >
                {Object.entries(meta.twophase_correlations).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </div>

            <div className="field-block">
              <label className="field-label" htmlFor="sz-tp-def">
                Mixture Definition
              </label>
              <select
                id="sz-tp-def"
                value={state.tpDef}
                onChange={(e) =>
                  patch({ tpDef: e.target.value as SizingFormState['tpDef'] })
                }
              >
                <option value="separate">Two separate streams (liquid + gas)</option>
                <option value="quality">Single fluid + vapor quality (saturated)</option>
              </select>
            </div>

            {state.tpDef === 'quality' ? (
              <div className="field-block">
                <label className="field-label" htmlFor="sz-tp-x">
                  Vapor quality x (0-1)
                </label>
                <input
                  id="sz-tp-x"
                  type="number"
                  step="any"
                  min="0"
                  max="1"
                  value={state.tpX}
                  onChange={(e) => patch({ tpX: e.target.value })}
                />
              </div>
            ) : null}

            <div className="field-block">
              <label className="field-label" htmlFor="sz-tp-sigma">
                Surface tension (N/m)
              </label>
              <input
                id="sz-tp-sigma"
                type="number"
                step="any"
                value={state.tpSigma}
                onChange={(e) => patch({ tpSigma: e.target.value })}
              />
            </div>
          </div>

          {state.tpDef === 'separate' ? (
            <div>
              <h3 className="sub-heading">Liquid phase</h3>
              <div className="form-grid">
                <div className="field-block">
                  <label className="field-label" htmlFor="sz-tpl-src">
                    Liquid source
                  </label>
                  <select
                    id="sz-tpl-src"
                    value={state.tplSource}
                    onChange={(e) =>
                      patch({ tplSource: e.target.value as 'manual' | 'coolprop' })
                    }
                  >
                    <option value="manual">Manual</option>
                    <option value="coolprop">CoolProp (auto from P &amp; T)</option>
                  </select>
                </div>

                <div className="field-block">
                  <label className="field-label" htmlFor="sz-tpl-name">
                    Liquid fluid
                  </label>
                  <select
                    id="sz-tpl-name"
                    value={state.tplName}
                    onChange={(e) => patch({ tplName: e.target.value })}
                  >
                    {meta.fluids.map((f) => (
                      <option key={f} value={f}>
                        {f}
                      </option>
                    ))}
                  </select>
                </div>

                {state.tplSource === 'manual' ? (
                  <>
                    <div className="field-block">
                      <label className="field-label" htmlFor="sz-tpl-rho">
                        Liquid density (kg/m3)
                      </label>
                      <input
                        id="sz-tpl-rho"
                        type="number"
                        step="any"
                        value={state.tplRho}
                        onChange={(e) => patch({ tplRho: e.target.value })}
                      />
                    </div>
                    <div className="field-block">
                      <label className="field-label" htmlFor="sz-tpl-mu">
                        Liquid viscosity (cP)
                      </label>
                      <input
                        id="sz-tpl-mu"
                        type="number"
                        step="any"
                        value={state.tplMu}
                        onChange={(e) => patch({ tplMu: e.target.value })}
                      />
                    </div>
                  </>
                ) : (
                  <>
                    <QuantityField
                      label="Liquid pressure"
                      value={state.tplP}
                      onValueChange={(v) => patch({ tplP: v })}
                      unit={state.tplPUnit}
                      onUnitChange={(u) => patch({ tplPUnit: u })}
                      units={meta.units.pressure}
                    />
                    <QuantityField
                      label="Liquid temperature"
                      value={state.tplT}
                      onValueChange={(v) => patch({ tplT: v })}
                      unit={state.tplTUnit}
                      onUnitChange={(u) => patch({ tplTUnit: u })}
                      units={meta.units.temperature}
                    />
                  </>
                )}

                <QuantityField
                  label="Liquid flow"
                  value={state.tplFlow}
                  onValueChange={(v) => patch({ tplFlow: v })}
                  unit={state.tplFlowUnit}
                  onUnitChange={(u) => patch({ tplFlowUnit: u })}
                  units={tplFlowUnits}
                />

                <div className="field-block">
                  <label className="field-label" htmlFor="sz-tpl-basis">
                    Liquid basis
                  </label>
                  <select
                    id="sz-tpl-basis"
                    value={state.tplBasis}
                    onChange={(e) =>
                      handleFlowBasisChange(
                        'tplBasis',
                        'tplFlowUnit',
                        e.target.value as 'mass' | 'volumetric',
                        bulkUnitDefault
                      )
                    }
                  >
                    <option value="mass">Mass</option>
                    <option value="volumetric">Volumetric</option>
                  </select>
                </div>
              </div>

              {tplPreviewErr ? (
                <div className="preview-strip">[!] {tplPreviewErr}</div>
              ) : tplPreview ? (
                <div className="preview-strip">
                  {`phase ${tplPreview.phase}  |  rho ${fmtPreview(tplPreview.density, 3)} kg/m3  |  mu ${fmtPreview(tplPreview.viscosity_cP, 5)} cP`}
                </div>
              ) : null}

              <h3 className="sub-heading">Gas phase</h3>
              <div className="form-grid">
                <div className="field-block">
                  <label className="field-label" htmlFor="sz-tpg-name">
                    Gas fluid
                  </label>
                  <select
                    id="sz-tpg-name"
                    value={state.tpgName}
                    onChange={(e) => patch({ tpgName: e.target.value })}
                  >
                    {meta.fluids.map((f) => (
                      <option key={f} value={f}>
                        {f}
                      </option>
                    ))}
                  </select>
                </div>

                <QuantityField
                  label="Gas pressure"
                  value={state.tpgP}
                  onValueChange={(v) => patch({ tpgP: v })}
                  unit={state.tpgPUnit}
                  onUnitChange={(u) => patch({ tpgPUnit: u })}
                  units={meta.units.pressure}
                />

                <QuantityField
                  label="Gas temperature"
                  value={state.tpgT}
                  onValueChange={(v) => patch({ tpgT: v })}
                  unit={state.tpgTUnit}
                  onUnitChange={(u) => patch({ tpgTUnit: u })}
                  units={meta.units.temperature}
                />

                <QuantityField
                  label="Gas flow"
                  value={state.tpgFlow}
                  onValueChange={(v) => patch({ tpgFlow: v })}
                  unit={state.tpgFlowUnit}
                  onUnitChange={(u) => patch({ tpgFlowUnit: u })}
                  units={tpgFlowUnits}
                />

                <div className="field-block">
                  <label className="field-label" htmlFor="sz-tpg-basis">
                    Gas basis
                  </label>
                  <select
                    id="sz-tpg-basis"
                    value={state.tpgBasis}
                    onChange={(e) =>
                      handleFlowBasisChange(
                        'tpgBasis',
                        'tpgFlowUnit',
                        e.target.value as 'mass' | 'volumetric',
                        bulkUnitDefault
                      )
                    }
                  >
                    <option value="mass">Mass</option>
                    <option value="volumetric">Volumetric</option>
                  </select>
                </div>
              </div>
            </div>
          ) : null}
        </FieldSection>
      ) : null}

      <FieldSection legend="Line &amp; Fittings">
        <div className="form-grid form-grid-2">
          <QuantityField
            label="Straight length"
            value={state.lenVal}
            onValueChange={(v) => patch({ lenVal: v })}
            unit={state.lenUnit}
            onUnitChange={(u) => patch({ lenUnit: u })}
            units={meta.units.length}
          />

          <QuantityField
            label="Elevation change (+ up)"
            value={state.elevVal}
            onValueChange={(v) => patch({ elevVal: v })}
            unit={state.elevUnit}
            onUnitChange={(u) => patch({ elevUnit: u })}
            units={meta.units.length}
          />

          <div className="field-block">
            <label className="field-label" htmlFor="sz-rough">
              Material / roughness
            </label>
            <select
              id="sz-rough"
              value={state.roughness}
              onChange={(e) => patch({ roughness: e.target.value })}
            >
              {Object.keys(meta.roughness).map((k) => (
                <option key={k} value={k}>
                  {k}
                </option>
              ))}
            </select>
          </div>

          <QuantityField
            label="Inline equipment dP"
            value={state.eqdpVal}
            onValueChange={(v) => patch({ eqdpVal: v })}
            unit={state.eqdpUnit}
            onUnitChange={(u) => patch({ eqdpUnit: u })}
            units={meta.units.dp}
          />
        </div>

        <h3 className="sub-heading">
          Fittings &amp; Valves <span className="field-hint">(Crane TP-410 K-factor)</span>
        </h3>

        {state.fittings.length > 0 ? (
          <div className="fitting-head" aria-hidden="true">
            <span>Fitting type</span>
            <span>Qty</span>
            <span>Beta</span>
            <span>Angle/K</span>
            <span>Remove</span>
          </div>
        ) : null}

        {state.fittings.map((row) => (
          <div key={row.id} className="fitting-row">
            <select
              aria-label="Fitting type"
              value={row.key}
              onChange={(e) => updateFitting(row.id, { key: e.target.value })}
            >
              {Object.entries(fittingGroups).map(([group, list]) => (
                <optgroup key={group} label={group}>
                  {list.map((f) => (
                    <option key={f.key} value={f.key}>
                      {f.label}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>

            <input
              type="number"
              min="0"
              step="1"
              aria-label="Fitting quantity"
              value={row.quantity}
              onChange={(e) => updateFitting(row.id, { quantity: e.target.value })}
            />

            <input
              type="number"
              step="any"
              aria-label="Beta diameter ratio"
              placeholder="beta"
              value={row.beta}
              onChange={(e) => updateFitting(row.id, { beta: e.target.value })}
            />

            <input
              type="number"
              step="any"
              aria-label="Angle or K override"
              placeholder="deg / K"
              value={row.angleOrK}
              onChange={(e) => updateFitting(row.id, { angleOrK: e.target.value })}
            />

            <button
              type="button"
              className="btn btn-surface btn-sm"
              aria-label="Remove fitting row"
              onClick={() => removeFittingRow(row.id)}
            >
              x
            </button>
          </div>
        ))}

        <button type="button" className="btn btn-surface btn-sm" onClick={addFittingRow}>
          + Add fitting
        </button>
      </FieldSection>

      <FieldSection legend="Size Selection">
        <div className="form-grid">
          <div className="field-block">
            <label className="field-label" htmlFor="sz-sched">
              Schedule
            </label>
            <select
              id="sz-sched"
              value={state.selSched}
              onChange={(e) => patch({ selSched: e.target.value })}
            >
              {SCHEDULES_ORDER.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          {state.mode === 'check' ? (
            <div className="field-block">
              <label className="field-label" htmlFor="sz-nps-chk">
                NPS (check mode)
              </label>
              <select
                id="sz-nps-chk"
                value={state.selNps}
                onChange={(e) => patch({ selNps: e.target.value })}
              >
                {meta.nps.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </div>
          ) : null}

          <div className="field-block">
            <label className="field-label" htmlFor="sz-nps-min">
              Minimum NPS
            </label>
            <select
              id="sz-nps-min"
              value={state.npsMin}
              onChange={(e) => patch({ npsMin: e.target.value })}
            >
              <option value="">(smallest)</option>
              {meta.nps.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </div>

          <div className="field-block">
            <label className="field-label" htmlFor="sz-nps-max">
              Maximum NPS
            </label>
            <select
              id="sz-nps-max"
              value={state.npsMax}
              onChange={(e) => patch({ npsMax: e.target.value })}
            >
              {meta.nps.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </div>
        </div>

        <label className="checkbox-row" htmlFor="sz-excl-uncommon">
          <input
            id="sz-excl-uncommon"
            type="checkbox"
            checked={state.exclUncommon}
            onChange={(e) => patch({ exclUncommon: e.target.checked })}
          />
          <span>Skip uncommon stocked NPS (1-1/4", 2-1/2", 3-1/2", 5", 22")</span>
        </label>
      </FieldSection>

      <FieldSection legend="Criteria">
        <div className="field-block">
          <label className="field-label" htmlFor="sz-service">
            Service
          </label>
          <select
            id="sz-service"
            value={state.service}
            onChange={(e) => patch({ service: e.target.value })}
          >
            {matchingServices.map((s) => (
              <option key={s.key} value={s.key}>
                {s.label}
              </option>
            ))}
            <option value="" disabled>
              -- other phase services --
            </option>
            {otherServices.map((s) => (
              <option key={s.key} value={s.key}>
                {s.label} [{s.phase}]
              </option>
            ))}
          </select>
        </div>

        {activeService ? (
          <div className="preview-strip">
            {[
              activeService.v_min !== null || activeService.v_max !== null
                ? `velocity ${activeService.v_min ?? '-'} .. ${activeService.v_max ?? '-'} m/s`
                : null,
              activeService.dp_per_100m_max_bar
                ? `dP <= ${activeService.dp_per_100m_max_bar} bar/100m`
                : null,
              activeService.mach_max ? `Mach <= ${activeService.mach_max}` : null,
              activeService.erosional_c ? `API RP 14E C = ${activeService.erosional_c}` : null,
            ]
              .filter(Boolean)
              .join('  |  ')}
            {`\nSource: ${activeService.source}`}
            {activeService.note ? `\n${activeService.note}` : ''}
          </div>
        ) : null}

        <details className="details-box">
          <summary>Override limits (blank = use service defaults)</summary>
          <div className="form-grid" style={{ marginTop: 8 }}>
            <div className="field-block">
              <label className="field-label" htmlFor="sz-ov-vmin">v minimum</label>
              <input id="sz-ov-vmin" type="number" step="any" value={state.ovVmin} onChange={(e) => patch({ ovVmin: e.target.value })} />
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="sz-ov-vmax">v maximum</label>
              <input id="sz-ov-vmax" type="number" step="any" value={state.ovVmax} onChange={(e) => patch({ ovVmax: e.target.value })} />
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="sz-ov-dp100">max dP per 100 m</label>
              <input id="sz-ov-dp100" type="number" step="any" value={state.ovDp100} onChange={(e) => patch({ ovDp100: e.target.value })} />
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="sz-ov-dptot">max total line dP</label>
              <input id="sz-ov-dptot" type="number" step="any" value={state.ovDpTot} onChange={(e) => patch({ ovDpTot: e.target.value })} />
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="sz-ov-mach">maximum Mach</label>
              <input id="sz-ov-mach" type="number" step="any" value={state.ovMach} onChange={(e) => patch({ ovMach: e.target.value })} />
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="sz-ov-c">C erosional (API RP 14E)</label>
              <input id="sz-ov-c" type="number" step="any" value={state.ovC} onChange={(e) => patch({ ovC: e.target.value })} />
            </div>
          </div>
        </details>
      </FieldSection>

      <FieldSection legend="NPSH (Optional, Pump Suction Line)">
        <label className="checkbox-row" htmlFor="sz-npsh-on">
          <input
            id="sz-npsh-on"
            type="checkbox"
            checked={state.npshOn}
            onChange={(e) => patch({ npshOn: e.target.checked })}
          />
          <span>Calculate NPSH available</span>
        </label>

        {state.npshOn ? (
          <div className="form-grid">
            <QuantityField
              label="Liquid surface pressure"
              value={state.npshP}
              onValueChange={(v) => patch({ npshP: v })}
              unit={state.npshPUnit}
              onUnitChange={(u) => patch({ npshPUnit: u })}
              units={meta.units.pressure}
            />
            <QuantityField
              label="Static head (+ above pump)"
              value={state.npshH}
              onValueChange={(v) => patch({ npshH: v })}
              unit={state.npshHUnit}
              onUnitChange={(u) => patch({ npshHUnit: u })}
              units={meta.units.length}
            />
            <QuantityField
              label="NPSH required (pump curve)"
              value={state.npshR}
              onValueChange={(v) => patch({ npshR: v })}
              unit={state.npshRUnit}
              onUnitChange={(u) => patch({ npshRUnit: u })}
              units={meta.units.length}
            />
          </div>
        ) : null}
      </FieldSection>

      <FieldSection legend="ASME B31.3 Pressure Design Check (Optional)">
        <label className="checkbox-row" htmlFor="sz-pd-on">
          <input
            id="sz-pd-on"
            type="checkbox"
            checked={state.pdOn}
            onChange={(e) => patch({ pdOn: e.target.checked })}
          />
          <span>Check wall thickness on selected pipe size</span>
        </label>

        {state.pdOn ? (
          <div className="form-grid">
            <QuantityField
              label="Design pressure"
              value={state.pdP}
              onValueChange={(v) => patch({ pdP: v })}
              unit={state.pdPUnit}
              onUnitChange={(u) => patch({ pdPUnit: u })}
              units={meta.units.pressure}
            />
            <QuantityField
              label="Design temperature"
              value={state.pdT}
              onValueChange={(v) => patch({ pdT: v })}
              unit={state.pdTUnit}
              onUnitChange={(u) => patch({ pdTUnit: u })}
              units={meta.units.temperature}
            />
            <div className="field-block">
              <label className="field-label" htmlFor="sz-pd-mat">Material</label>
              <select
                id="sz-pd-mat"
                value={state.pdMat}
                onChange={(e) => patch({ pdMat: e.target.value })}
              >
                {meta.materials.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}{m.status === 'verified' ? ' [verified]' : ''}
                  </option>
                ))}
              </select>
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="sz-pd-weld">Weld joint type</label>
              <select
                id="sz-pd-weld"
                value={state.pdWeld}
                onChange={(e) => patch({ pdWeld: e.target.value })}
              >
                {meta.weld_types.map((w) => (
                  <option key={w.key} value={w.key}>
                    {w.label} (E = {w.E.toFixed(2)})
                  </option>
                ))}
              </select>
            </div>
            <QuantityField
              label="Corrosion allowance"
              value={state.pdCa}
              onValueChange={(v) => patch({ pdCa: v })}
              unit={state.pdCaUnit}
              onUnitChange={(u) => patch({ pdCaUnit: u })}
              units={meta.units.length}
            />
            <div className="field-block">
              <label className="field-label" htmlFor="sz-pd-minsch">Minimum schedule (piping spec)</label>
              <select
                id="sz-pd-minsch"
                value={state.pdMinSch}
                onChange={(e) => patch({ pdMinSch: e.target.value })}
              >
                <option value="">(no minimum limit)</option>
                {SCHEDULES_ORDER.map((s) => (
                  <option key={s} value={s}>
                    Sch {s}
                  </option>
                ))}
              </select>
            </div>
          </div>
        ) : null}
      </FieldSection>

      <FieldSection legend="Support Span Spacing (Optional)">
        <label className="checkbox-row" htmlFor="sz-sup-on">
          <input
            id="sz-sup-on"
            type="checkbox"
            checked={state.supOn}
            onChange={(e) => patch({ supOn: e.target.checked })}
          />
          <span>Calculate support span on selected pipe size</span>
        </label>

        {state.supOn ? (
          <>
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="sz-sup-case">Support condition</label>
                <select
                  id="sz-sup-case"
                  value={state.supCase}
                  onChange={(e) => patch({ supCase: e.target.value })}
                >
                  {meta.beam_cases.map((c) => (
                    <option key={c.key} value={c.key}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Sag limit"
                value={state.supDefl}
                onValueChange={(v) => patch({ supDefl: v })}
                unit={state.supDeflUnit}
                onUnitChange={(u) => patch({ supDeflUnit: u })}
                units={meta.units.length}
              />
              <QuantityField
                label="Allowable stress"
                hint="blank = from B31.3"
                value={state.supS}
                onValueChange={(v) => patch({ supS: v })}
                unit={state.supSUnit}
                onUnitChange={(u) => patch({ supSUnit: u })}
                units={meta.units.stress}
                placeholder="blank = from B31.3"
              />
              <div className="field-block">
                <label className="field-label" htmlFor="sz-sup-ins">Insulation weight (kg/m)</label>
                <input
                  id="sz-sup-ins"
                  type="number"
                  step="any"
                  value={state.supIns}
                  onChange={(e) => patch({ supIns: e.target.value })}
                />
              </div>
            </div>
            <label className="checkbox-row" htmlFor="sz-sup-hydro">
              <input
                id="sz-sup-hydro"
                type="checkbox"
                checked={state.supHydro}
                onChange={(e) => patch({ supHydro: e.target.checked })}
              />
              <span>Include hydrostatic test water weight</span>
            </label>
            {activeBeamCase ? (
              <div className="preview-strip">
                {`M = wL^2/${activeBeamCase.cm}, sag = wL^4/(${activeBeamCase.cd}*EI). ${activeBeamCase.note}`}
              </div>
            ) : null}
          </>
        ) : null}
      </FieldSection>

      <FieldSection legend="Insulation &amp; Heat Loss (Optional)">
        <label className="checkbox-row" htmlFor="sz-ins-on">
          <input
            id="sz-ins-on"
            type="checkbox"
            checked={state.insOn}
            onChange={(e) => patch({ insOn: e.target.checked })}
          />
          <span>Calculate heat loss and surface temperature</span>
        </label>

        {state.insOn ? (
          <>
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="sz-ins-mat">Insulation material</label>
                <select
                  id="sz-ins-mat"
                  value={state.insMat}
                  onChange={(e) => patch({ insMat: e.target.value })}
                >
                  {meta.insulation_materials.map((m) => (
                    <option key={m.key} value={m.key}>
                      {m.label} (k {m.k})
                    </option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Thickness"
                value={state.insTh}
                onValueChange={(v) => patch({ insTh: v })}
                unit={state.insThUnit}
                onUnitChange={(u) => patch({ insThUnit: u })}
                units={meta.units.length}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="sz-ins-k">
                  Conductivity k <span className="field-hint">(blank = material default)</span>
                </label>
                <input
                  id="sz-ins-k"
                  type="number"
                  step="any"
                  placeholder="W/m.K"
                  value={state.insK}
                  onChange={(e) => patch({ insK: e.target.value })}
                />
              </div>
              <QuantityField
                label="Ambient temperature"
                value={state.insAmb}
                onValueChange={(v) => patch({ insAmb: v })}
                unit={state.insAmbUnit}
                onUnitChange={(u) => patch({ insAmbUnit: u })}
                units={meta.units.temperature}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="sz-ins-clad">Cladding (emissivity)</label>
                <select
                  id="sz-ins-clad"
                  value={state.insClad}
                  onChange={(e) => patch({ insClad: e.target.value })}
                >
                  {meta.cladding_types.map((c) => (
                    <option key={c.key} value={String(c.emissivity)}>
                      {c.label} (e {c.emissivity})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="sz-ins-wind">Wind speed (m/s)</label>
                <input
                  id="sz-ins-wind"
                  type="number"
                  step="any"
                  value={state.insWind}
                  onChange={(e) => patch({ insWind: e.target.value })}
                />
              </div>
              <QuantityField
                label="Touch temperature limit"
                value={state.insTouch}
                onValueChange={(v) => patch({ insTouch: v })}
                unit={state.insTouchUnit}
                onUnitChange={(u) => patch({ insTouchUnit: u })}
                units={meta.units.temperature}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="sz-ins-h">
                  Surface h <span className="field-hint">(blank = correlation)</span>
                </label>
                <input
                  id="sz-ins-h"
                  type="number"
                  step="any"
                  placeholder="W/m2.K"
                  value={state.insH}
                  onChange={(e) => patch({ insH: e.target.value })}
                />
              </div>
            </div>
            {activeInsMat ? (
              <div className="preview-strip">
                {`k = ${activeInsMat.k} W/m.K, max service ${activeInsMat.max_c} C. Data status: ${activeInsMat.status} (representative value; use vendor k(T) curve for final design).`}
              </div>
            ) : null}
          </>
        ) : null}
      </FieldSection>

      <div className="actions-bar">
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? 'Calculating...' : 'Calculate Pipe Size'}
        </button>
        <button type="button" className="btn btn-surface" onClick={onReset} disabled={submitting}>
          Reset Defaults
        </button>
        {hasResult ? (
          <button type="button" className="btn btn-surface" onClick={onPrint}>
            Print Datasheet
          </button>
        ) : null}
      </div>
    </form>
  );
}
