import { useState } from 'react';
import { runSizing } from '../api/client';
import { SizingForm } from '../components/sizing/SizingForm';
import { SizingResults } from '../components/sizing/SizingResults';
import {
  buildSizingRequest,
  DEFAULT_SIZING_STATE,
  type SizingFormState,
} from '../components/sizing/sizingState';
import { PrintHeader } from '../components/ui/PrintHeader';
import { useMeta } from '../context/MetaContext';
import { usePersistentState } from '../hooks/usePersistentState';
import type { SizingResponse } from '../types/api';

const STORAGE_KEY = 'pipe_toolkit.sizing.v1';

export function SizingPage() {
  const { meta } = useMeta();
  const [formState, setFormState, resetForm] = usePersistentState<SizingFormState>(
    STORAGE_KEY,
    DEFAULT_SIZING_STATE
  );
  const [result, setResult] = useState<SizingResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!meta) return null;

  const handleCalculate = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const payload = buildSizingRequest(formState, meta);
      const res = await runSizing(payload);
      setResult(res);
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Calculation failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = () => {
    resetForm();
    setResult(null);
    setError(null);
  };

  const handlePrint = () => {
    window.print();
  };

  return (
    <div>
      <PrintHeader
        moduleTitle="01. Single-Line Pipe Sizing"
        tag={result?.tag ?? formState.tag}
        unitSystem={formState.unitSystem}
        standardRef="ASME B36.10M/B36.19M, Crane TP-410, API RP 14E, B31.3"
      />

      <div className="page-head no-print">
        <div>
          <h1>01. Single-Line Pipe Sizing</h1>
          <p className="page-head-sub">
            ASME B36.10M / B36.19M, Crane TP-410, API RP 14E, CoolProp. Inputs are auto-saved in
            your browser.
          </p>
        </div>
      </div>

      <div className="sizing-layout">
        <SizingForm
          meta={meta}
          state={formState}
          setState={setFormState}
          onSubmit={handleCalculate}
          onReset={handleReset}
          onPrint={handlePrint}
          submitting={submitting}
          hasResult={result !== null}
        />

        <SizingResults data={result} loading={submitting} error={error} />
      </div>
    </div>
  );
}
