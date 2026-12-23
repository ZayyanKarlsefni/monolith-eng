import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchFluidPreview } from '../../api/client';
import type { FluidPreview } from '../../types/api';

interface FluidPreset {
  id: string;
  label: string;
  fluidName: string;
  eosLabel: string;
  pressureBar: number;
  tempC: number;
}

const PRESETS: FluidPreset[] = [
  { id: 'water', label: 'Water', fluidName: 'Water', eosLabel: 'CoolProp IAPWS-95', pressureBar: 10, tempC: 25 },
  { id: 'steam', label: 'Steam', fluidName: 'Water', eosLabel: 'CoolProp IAPWS-95', pressureBar: 10, tempC: 200 },
  { id: 'methane', label: 'Methane', fluidName: 'Methane', eosLabel: 'CoolProp EOS', pressureBar: 30, tempC: 25 },
];

function formatPhase(phase: string): string {
  if (!phase) return '-';
  return phase.charAt(0).toUpperCase() + phase.slice(1);
}

export function SpecPlotterCard() {
  const [presetIdx, setPresetIdx] = useState(0);
  const [tempOffset, setTempOffset] = useState(0);
  const [data, setData] = useState<FluidPreview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const preset = PRESETS[presetIdx];
  const currentTemp = preset.tempC + tempOffset;

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchFluidPreview(
      {
        name: preset.fluidName,
        pressure: preset.pressureBar,
        pressure_unit: 'bar',
        temperature: currentTemp,
        temperature_unit: 'C',
      },
      controller.signal
    )
      .then((res) => {
        setData(res);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setError(err instanceof Error ? err.message : 'Backend unreachable');
        setLoading(false);
      });

    return () => controller.abort();
  }, [preset.fluidName, preset.pressureBar, currentTemp]);

  const handleSelectPreset = (idx: number) => {
    setPresetIdx(idx);
    setTempOffset(0);
  };

  return (
    <aside className="ed-coolprop-card" aria-label="CoolProp fluid property readout">
      <div className="ed-coolprop-head">
        <span className="ed-coolprop-kicker">
          <span className={`ed-coolprop-dot ${error ? 'is-err' : ''}`} aria-hidden="true" />
          01 · {preset.eosLabel}
        </span>
        <span className="ed-coolprop-status">
          {loading ? 'Calculating...' : error ? 'Solver Offline' : 'EOS Live'}
        </span>
      </div>

      <div className="ed-coolprop-controls">
        <div className="ed-coolprop-presets" role="group" aria-label="Select preset fluid">
          {PRESETS.map((item, idx) => (
            <button
              key={item.id}
              type="button"
              className={`ed-coolprop-pill ${idx === presetIdx ? 'is-active' : ''}`}
              aria-pressed={idx === presetIdx}
              onClick={() => handleSelectPreset(idx)}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="ed-coolprop-temp" aria-label="Adjust temperature">
          <button
            type="button"
            className="ed-coolprop-step"
            aria-label="Decrease temperature by 10 degrees Celsius"
            onClick={() => setTempOffset((v) => v - 10)}
          >
            -10°
          </button>
          <span className="ed-coolprop-cond">
            {preset.pressureBar} bar · {currentTemp} °C
          </span>
          <button
            type="button"
            className="ed-coolprop-step"
            aria-label="Increase temperature by 10 degrees Celsius"
            onClick={() => setTempOffset((v) => v + 10)}
          >
            +10°
          </button>
        </div>
      </div>

      {error ? (
        <div className="ed-coolprop-error">{error}</div>
      ) : (
        <div className={`ed-coolprop-metrics ${loading ? 'is-loading' : ''}`}>
          <div className="ed-coolprop-cell">
            <span className="ed-coolprop-label">Density</span>
            <span className="ed-coolprop-val">
              {data ? `${data.density.toFixed(2)} kg/m³` : '...'}
            </span>
          </div>
          <div className="ed-coolprop-cell">
            <span className="ed-coolprop-label">Viscosity</span>
            <span className="ed-coolprop-val">
              {data ? `${data.viscosity_cP.toFixed(4)} cP` : '...'}
            </span>
          </div>
          <div className="ed-coolprop-cell">
            <span className="ed-coolprop-label">Phase</span>
            <span className="ed-coolprop-val">{data ? formatPhase(data.phase) : '...'}</span>
          </div>
        </div>
      )}

      <div className="ed-coolprop-foot">
        <span>33 CoolProp Fluids · SI &amp; US</span>
        <Link to="/app/sizing" className="ed-coolprop-link">
          Open Sizing →
        </Link>
      </div>
    </aside>
  );
}
