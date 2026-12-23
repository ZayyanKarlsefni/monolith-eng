import { useState } from 'react';
import { exportBatch, runBatch } from '../api/client';
import { parseNumOrNull, SCHEDULES_ORDER } from '../components/shared/FittingListEditor';
import { FieldSection } from '../components/ui/FieldSection';
import { NoticeBox } from '../components/ui/NoticeBox';
import { PrintHeader } from '../components/ui/PrintHeader';
import { QuantityField } from '../components/ui/QuantityField';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { useMeta } from '../context/MetaContext';
import { usePersistentState } from '../hooks/usePersistentState';
import type { UnitSystem } from '../types/api';

interface BatchFormState {
  unitSystem: UnitSystem;
  sched: string;
  service: string;
  npsMax: string;
  pdOn: boolean;
  pdMat: string;
  pdP: string;
  pdPUnit: string;
  pdT: string;
  pdTUnit: string;
  pdCa: string;
  pdCaUnit: string;
}

const DEFAULT_BATCH_STATE: BatchFormState = {
  unitSystem: 'SI',
  sched: '40',
  service: 'process_liquid',
  npsMax: '24',
  pdOn: false,
  pdMat: 'A106-B',
  pdP: '',
  pdPUnit: 'barg',
  pdT: '',
  pdTUnit: 'C',
  pdCa: '3',
  pdCaUnit: 'mm',
};

export function BatchPage() {
  const { meta } = useMeta();
  const [state, setState, resetState] = usePersistentState<BatchFormState>(
    'pipe_toolkit.batch.v1',
    DEFAULT_BATCH_STATE
  );
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!meta) return null;

  const patch = (partial: Partial<BatchFormState>) =>
    setState((prev) => ({ ...prev, ...partial }));

  const handleUnitSystemChange = (nextSys: UnitSystem) => {
    const s = meta.unit_sets[nextSys];
    patch({
      unitSystem: nextSys,
      pdPUnit: s.pressure,
      pdTUnit: s.temperature,
      pdCaUnit: s.wall,
    });
  };

  const handleRun = async () => {
    if (!selectedFile) {
      setError('Please select a line list file (CSV or XLSX) first.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const defaults: Record<string, unknown> = {
        unit_system: state.unitSystem,
        mode: 'auto',
        selection: {
          schedule: state.sched,
          nps_max: state.npsMax,
          exclude_uncommon: true,
          neighbours: 0,
        },
        criteria: { service: state.service },
      };
      if (state.pdOn) {
        const pVal = parseNumOrNull(state.pdP);
        const tVal = parseNumOrNull(state.pdT);
        const caVal = parseNumOrNull(state.pdCa);
        defaults.pressure_design = {
          enabled: true,
          design_pressure: pVal !== null ? { value: pVal, unit: state.pdPUnit } : null,
          design_temperature: tVal !== null ? { value: tVal, unit: state.pdTUnit } : null,
          material: { source: 'database', material_id: state.pdMat },
          corrosion_allowance: caVal !== null ? { value: caVal, unit: state.pdCaUnit } : null,
        };
      }
      const res = await runBatch(selectedFile, defaults);
      setResult(res);
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Batch processing failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async (fmt: 'xlsx' | 'csv') => {
    if (!result?.results) return;
    setExporting(true);
    try {
      const blob = await exportBatch(result.results, fmt);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `pipe_sizing_results.${fmt}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Export failed.');
    } finally {
      setExporting(false);
    }
  };

  const hasPd = Boolean(result?.results?.some((r: any) => r.pd_verdict));
  const cols = [
    'tag',
    'nps',
    'schedule',
    'id_mm',
    'velocity',
    'dp_total',
    'dp_per_100',
    'verdict',
    ...(hasPd
      ? ['pd_verdict', 'pd_t_required_mm', 'pd_wall_mm', 'pd_mawp', 'pd_suggested_schedule']
      : []),
    'failed_checks',
    'error',
  ];

  const pdRows = (result?.results ?? []).filter((r: any) => r.pd_verdict);
  const pdFailCount = pdRows.filter((r: any) => r.pd_verdict === 'FAIL').length;

  return (
    <div>
      <PrintHeader
        moduleTitle="08. Batch Line List Sizing"
        unitSystem={state.unitSystem}
        standardRef="CSV / XLSX Batch Line List"
      />

      <div className="page-head no-print">
        <div>
          <h1>08. Batch Line List Sizing</h1>
          <p className="page-head-sub">
            Upload a CSV/XLSX line list file for simultaneous multi-line sizing and export
            color-coded results to Excel.
          </p>
        </div>
      </div>

      <section className="lc-panel">
        <h2 className="panel-title">Upload &amp; Line List Defaults</h2>
        <ol style={{ marginTop: 0, paddingLeft: 20, fontSize: 'var(--text-ui)' }}>
          <li>Download the CSV template and enter one row per line. Blank cells use the defaults below.</li>
          <li>Upload the completed CSV or XLSX file.</li>
          <li>Review the sizing results, then export to XLSX or CSV.</li>
        </ol>
        <p>
          <a href="/api/batch/template.csv" className="btn btn-surface btn-sm">
            Download CSV Template
          </a>
        </p>

        <FieldSection legend="File &amp; Sizing Defaults">
          <div className="form-grid">
            <div className="field-block">
              <label className="field-label" htmlFor="bt-file">Line List File (.csv, .xlsx)</label>
              <input
                id="bt-file"
                type="file"
                accept=".csv,.xlsx,.xlsm"
                onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              />
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="bt-units">Default Unit System</label>
              <select
                id="bt-units"
                value={state.unitSystem}
                onChange={(e) => handleUnitSystemChange(e.target.value as UnitSystem)}
              >
                <option value="SI">SI</option>
                <option value="US">US</option>
              </select>
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="bt-sched">Default Schedule</label>
              <select
                id="bt-sched"
                value={state.sched}
                onChange={(e) => patch({ sched: e.target.value })}
              >
                {SCHEDULES_ORDER.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="bt-service">Default Service</label>
              <select
                id="bt-service"
                value={state.service}
                onChange={(e) => patch({ service: e.target.value })}
              >
                {meta.services.map((s) => (
                  <option key={s.key} value={s.key}>{s.label} [{s.phase}]</option>
                ))}
              </select>
            </div>
            <div className="field-block">
              <label className="field-label" htmlFor="bt-npsmax">Default Maximum NPS</label>
              <select
                id="bt-npsmax"
                value={state.npsMax}
                onChange={(e) => patch({ npsMax: e.target.value })}
              >
                {meta.nps.map((n) => (
                  <option key={n} value={n}>{n}</option>
                ))}
              </select>
            </div>
          </div>
        </FieldSection>

        <FieldSection legend="ASME B31.3 Pressure Design Defaults">
          <label className="checkbox-row" htmlFor="bt-pdon">
            <input
              id="bt-pdon"
              type="checkbox"
              checked={state.pdOn}
              onChange={(e) => patch({ pdOn: e.target.checked })}
            />
            <span>Check B31.3 for all lines (rows specifying design_pressure are always checked)</span>
          </label>
          {state.pdOn ? (
            <div className="form-grid">
              <div className="field-block">
                <label className="field-label" htmlFor="bt-mat">Material</label>
                <select
                  id="bt-mat"
                  value={state.pdMat}
                  onChange={(e) => patch({ pdMat: e.target.value })}
                >
                  {meta.materials.map((m) => (
                    <option key={m.id} value={m.id}>{m.label}</option>
                  ))}
                </select>
              </div>
              <QuantityField
                label="Design Pressure"
                value={state.pdP}
                onValueChange={(v) => patch({ pdP: v })}
                unit={state.pdPUnit}
                onUnitChange={(u) => patch({ pdPUnit: u })}
                units={meta.units.pressure}
              />
              <QuantityField
                label="Design Temperature"
                value={state.pdT}
                onValueChange={(v) => patch({ pdT: v })}
                unit={state.pdTUnit}
                onUnitChange={(u) => patch({ pdTUnit: u })}
                units={meta.units.temperature}
              />
              <QuantityField
                label="Corrosion Allowance"
                value={state.pdCa}
                onValueChange={(v) => patch({ pdCa: v })}
                unit={state.pdCaUnit}
                onUnitChange={(u) => patch({ pdCaUnit: u })}
                units={meta.units.length}
              />
            </div>
          ) : null}
        </FieldSection>

        <div className="actions-bar no-print">
          <button type="button" className="btn btn-primary" disabled={loading} onClick={handleRun}>
            {loading ? 'Processing...' : 'Run Batch'}
          </button>
          <button
            type="button"
            className="btn btn-surface"
            disabled={!result?.results || exporting}
            onClick={() => handleExport('xlsx')}
          >
            Export XLSX
          </button>
          <button
            type="button"
            className="btn btn-surface"
            disabled={!result?.results || exporting}
            onClick={() => handleExport('csv')}
          >
            Export CSV
          </button>
          <button
            type="button"
            className="btn btn-surface"
            disabled={loading}
            onClick={() => {
              resetState();
              setSelectedFile(null);
              setResult(null);
              setError(null);
            }}
          >
            Reset Defaults
          </button>
        </div>

        {error ? <NoticeBox variant="err" title="Batch failed">{error}</NoticeBox> : null}

        {result ? (
          <div style={{ marginTop: 18 }}>
            <NoticeBox variant="info">
              {result.summary.total} lines processed:{' '}
              <VerdictBadge status="PASS" label={`PASS ${result.summary.pass}`} />{' '}
              <VerdictBadge status="WARN" label={`WARN ${result.summary.warn}`} />{' '}
              <VerdictBadge status="FAIL" label={`FAIL ${result.summary.fail}`} />{' '}
              <VerdictBadge status="ERROR" label={`ERROR ${result.summary.error}`} />
            </NoticeBox>

            {pdRows.length > 0 ? (
              <NoticeBox variant={pdFailCount > 0 ? 'warn' : 'info'}>
                B31.3 pressure design checked for {pdRows.length} lines ({pdFailCount} FAIL).
              </NoticeBox>
            ) : null}

            <div className="lc-table-wrap">
              <table className="lc-table">
                <thead>
                  <tr>
                    {cols.map((c) => (
                      <th key={c}>{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.results.map((row: any, idx: number) => (
                    <tr key={`${row.tag ?? 'row'}-${idx}`}>
                      {cols.map((c) => {
                        if (c === 'verdict' || c === 'pd_verdict') {
                          return (
                            <td key={c}>
                              {row[c] ? <VerdictBadge status={row[c]} /> : '-'}
                            </td>
                          );
                        }
                        const v = row[c];
                        const isNum = typeof v === 'number';
                        return (
                          <td key={c} className={isNum ? 'num' : undefined}>
                            {v == null ? '' : String(v)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}
      </section>
    </div>
  );
}
