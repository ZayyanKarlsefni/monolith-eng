import { useRef, useState } from 'react';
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
  const resultsRef = useRef<HTMLElement | null>(null);

  if (!meta) return null;

  const executeSizing = async (targetState: SizingFormState) => {
    setSubmitting(true);
    setError(null);
    try {
      const payload = buildSizingRequest(targetState, meta);
      const res = await runSizing(payload);
      setResult(res);
      if (window.innerWidth <= 1080) {
        window.requestAnimationFrame(() => {
          resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
      }
    } catch (err: unknown) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Calculation failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCalculate = () => executeSizing(formState);

  const handleRunSample = (sample: 'water' | 'gas') => {
    const gasService =
      meta.services.find((s) => s.phase === 'gas')?.key ?? DEFAULT_SIZING_STATE.service;
    const nextState: SizingFormState =
      sample === 'water'
        ? { ...DEFAULT_SIZING_STATE, tag: 'CW-101-6"-CS' }
        : {
            ...DEFAULT_SIZING_STATE,
            tag: 'FG-204-8"-CS',
            phase: 'gas',
            fluidName: 'Methane',
            pVal: '25',
            pUnit: 'barg',
            tVal: '35',
            tUnit: 'C',
            flowBasis: 'mass',
            flowVal: '15',
            flowUnit: 't/h',
            service: gasService,
          };
    setFormState(nextState);
    executeSizing(nextState);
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

        <SizingResults
          data={result}
          loading={submitting}
          error={error}
          resultsRef={resultsRef}
          onRunCurrent={handleCalculate}
          onRunSample={handleRunSample}
        />
      </div>
    </div>
  );
}
