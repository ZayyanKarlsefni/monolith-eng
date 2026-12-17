import { useState } from 'react';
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
      name: 'Pompa ke rack',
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
      name: 'Sepanjang rack',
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
      name: 'Turun ke vessel',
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
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Grafik profil tekanan sepanjang line">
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
                stroke="#9AA2A4"
                strokeDasharray="2 3"
              />
              <text x={M.l - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#586163">
                {val.toFixed(2)}
              </text>
            </g>
          );
        })}
        <path d={pathD} fill="none" stroke="#A84A44" strokeWidth="2" />
        {pts.map((p, i) => (
          <g key={i}>
            <circle cx={sx(p.x)} cy={sy(p.y)} r="3.5" fill="#111415" />
            {i > 0 ? (
              <text x={sx(p.x)} y={H - M.b + 14} textAnchor="middle" fontSize="10" fill="#586163">
                {p.x.toFixed(0)}
              </text>
            ) : null}
          </g>
        ))}
        <text x={M.l - 6} y={M.t + 2} textAnchor="end" fontSize="10" fill="#586163">
          {data.display.units.pressure}
        </text>
        <text x={W - M.r} y={H - 4} textAnchor="end" fontSize="10" fill="#586163">
          panjang kumulatif ({data.display.units.length})
        </text>
      </svg>
    </div>
  );
}

export function LinePage() {
  const { meta } = useMeta();
  const [state, setState, resetState] = usePersistentState<LineFormState>(
    'pipe_toolkit.line.v1',
    DEFAULT_LINE_STATE
  );
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  const handleSubmit = async () => {
    setLoading(true);
    setError(null);
    try {
      const req: LineRequest = {
        unit_system: state.unitSystem,
        tag: state.tag.trim() || null,
        phase: state.phase,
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
        criteria: { service: state.service },
        selection: {
          schedule: state.sched,
          nps_max: state.npsMax,
          exclude_uncommon: true,
          neighbours: 0,
        },
        segments: serializeSegments(state.segments, state.lenUnit, state.dpUnit),
      };
      const res = await runLine(req);
      setResult(res);
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Perhitungan line gagal.');
    } finally {
      setLoading(false);
    }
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
        moduleTitle="02. Line Multi-Segmen"
        tag={result?.tag ?? state.tag}
        unitSystem={state.unitSystem}
        standardRef="Darcy-Weisbach, Crane TP-410, Isothermal Marching"
      />

      <div className="page-head no-print">
        <div>
          <h1>02. Line Multi-Segmen</h1>
          <p className="page-head-sub">
            Marching tekanan segmen demi segmen dari titik A ke B (untuk gas, densitas diperbarui
            secara isotermal sepanjang line).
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
          <h2 className="panel-title">Parameter Line</h2>

          <FieldSection legend="Umum">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="ln-tag">Tag / Nomor Line</label>
                <input
                  id="ln-tag"
                  type="text"
                  value={state.tag}
                  placeholder="mis. LINE-A-B"
                  onChange={(e) => patch({ tag: e.target.value })}
                />
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="ln-units">Sistem Satuan</label>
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
                <label className="field-label" htmlFor="ln-phase">Fasa</label>
                <select
                  id="ln-phase"
                  value={state.phase}
                  onChange={(e) => patch({ phase: e.target.value as FluidPhase })}
                >
                  <option value="liquid">Liquid</option>
                  <option value="gas">Gas / vapour</option>
                  <option value="steam">Steam</option>
                </select>
              </div>
              <div className="field-block">
                <label className="field-label" htmlFor="ln-service">Service (Kriteria)</label>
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

          <FieldSection legend="Fluida &amp; Laju">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="ln-fluid">Fluida</label>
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
                label="Tekanan Titik Masuk"
                value={state.pVal}
                onValueChange={(v) => patch({ pVal: v })}
                unit={state.pUnit}
                onUnitChange={(u) => patch({ pUnit: u })}
                units={meta.units.pressure}
              />
              <QuantityField
                label="Suhu"
                value={state.tVal}
                onValueChange={(v) => patch({ tVal: v })}
                unit={state.tUnit}
                onUnitChange={(u) => patch({ tUnit: u })}
                units={meta.units.temperature}
              />
              <div className="field-block">
                <label className="field-label" htmlFor="ln-basis">Basis Laju</label>
                <select
                  id="ln-basis"
                  value={state.basis}
                  onChange={(e) => handleBasisChange(e.target.value as 'volumetric' | 'mass')}
                >
                  <option value="volumetric">Volumetrik</option>
                  <option value="mass">Massa</option>
                </select>
              </div>
              <QuantityField
                label="Laju"
                value={state.flowVal}
                onValueChange={(v) => patch({ flowVal: v })}
                unit={state.flowUnit}
                onUnitChange={(u) => patch({ flowUnit: u })}
                units={flowUnits}
              />
            </div>
          </FieldSection>

          <FieldSection legend="Default Ukuran &amp; Satuan Segmen">
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="ln-sched">Schedule Default</label>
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
                <label className="field-label" htmlFor="ln-npsmax">NPS Maksimum</label>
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
                <label className="field-label" htmlFor="ln-lenunit">Satuan Panjang &amp; Elevasi</label>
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
                <label className="field-label" htmlFor="ln-dpunit">Satuan dP Peralatan</label>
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

          <FieldSection legend="Daftar Segmen (Berurutan)">
            <SegmentListEditor
              meta={meta}
              rows={state.segments}
              onChange={(segments) => patch({ segments })}
            />
          </FieldSection>

          <div className="actions-bar">
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Menghitung...' : 'Hitung Line'}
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
              Reset Default
            </button>
            {result ? (
              <button type="button" className="btn btn-surface" onClick={() => window.print()}>
                Cetak Datasheet
              </button>
            ) : null}
          </div>
        </form>

        <section className="lc-panel" aria-live="polite">
          <h2 className="panel-title">Hasil Perhitungan</h2>
          {loading ? (
            <div className="empty-state">
              <h3>Menghitung profil line...</h3>
              <p>Memproses segmen berurutan dengan CoolProp di backend FastAPI.</p>
            </div>
          ) : error ? (
            <NoticeBox variant="err" title="Perhitungan gagal">{error}</NoticeBox>
          ) : !result ? (
            <div className="empty-state">
              <h3>Belum ada hasil line</h3>
              <p>Susun segmen pipa dari titik masuk ke keluar, lalu tekan <strong>Hitung Line</strong>.</p>
            </div>
          ) : (
            <>
              <div className="result-headline">
                <div>
                  <div className="headline-size">
                    {fmt(disp.dp_total, 4)} <span className="kpi-unit">{u.dp}</span>
                  </div>
                  <div className="headline-meta">
                    {result.segments.length} segmen | {fmt(disp.total_length, 1)} {u.length} lurus +{' '}
                    {fmt(disp.total_equivalent_length, 1)} {u.length} equivalent | elevasi{' '}
                    {disp.total_elevation >= 0 ? '+' : ''}
                    {fmt(disp.total_elevation, 1)} {u.length}
                    {result.tag ? ` | tag: ${result.tag}` : ''}
                  </div>
                </div>
                <VerdictBadge status={result.overall_verdict} />
              </div>

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">P masuk</div>
                  <div className="kpi-value">{fmt(disp.p_inlet, 3)} <span className="kpi-unit">{u.pressure}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">P keluar</div>
                  <div className="kpi-value">{fmt(disp.p_outlet, 3)} <span className="kpi-unit">{u.pressure}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">v maksimum</div>
                  <div className="kpi-value">{fmt(disp.velocity_max, 2)} <span className="kpi-unit">{u.velocity}</span></div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Segmen penentu</div>
                  <div className="kpi-value" style={{ fontSize: 13 }}>{result.governing_segment}</div>
                </div>
              </div>

              <h3 className="result-section-title">Per Segmen</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Segmen</th>
                      <th>Ukuran</th>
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

              <h3 className="result-section-title">Rincian Pressure Drop</h3>
              <div className="lc-table-wrap">
                <table className="lc-table">
                  <thead>
                    <tr>
                      <th>Komponen</th>
                      <th className="num">{u.dp}</th>
                      <th className="num">%</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      ['Gesekan pipa lurus', disp.dp_friction],
                      ['Fitting & valve', disp.dp_fittings],
                      ['Elevasi (statik)', disp.dp_static],
                      ['Peralatan inline', disp.dp_equipment],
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

              <h3 className="result-section-title">Profil Tekanan Sepanjang Line</h3>
              <PressureProfileChart data={result} />

              {allWarnings.map((w, idx) => (
                <NoticeBox key={`${w}-${idx}`} variant="warn">{w}</NoticeBox>
              ))}

              <details className="details-box">
                <summary>Basis perhitungan</summary>
                <div className="preview-strip">{result.basis_note}</div>
              </details>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
