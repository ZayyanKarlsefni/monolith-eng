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
        setError(err instanceof Error ? err.message : 'Backend tidak terjangkau');
        setLoading(false);
      });

    return () => controller.abort();
  }, [preset.fluidName, preset.pressureBar, currentTemp]);

  const handleSelectPreset = (idx: number) => {
    setPresetIdx(idx);
    setTempOffset(0);
  };

  return (
    <aside className="live-wrap" aria-label="Pembacaan properti fluida CoolProp">
      <div className="live-head">
        <span className="live-head-left">
          <span className={`live-dot ${error ? 'is-err' : ''}`} aria-hidden="true" />
          [01] // {preset.eosLabel}
        </span>
        <span className="live-status">
          {loading ? 'Menghitung...' : error ? 'API Offline' : 'FastAPI'}
        </span>
      </div>

      <div className="live-controls">
        <div className="live-presets" role="group" aria-label="Pilih fluida contoh">
          {PRESETS.map((item, idx) => (
            <button
              key={item.id}
              type="button"
              className={`live-preset-btn ${idx === presetIdx ? 'is-active' : ''}`}
              aria-pressed={idx === presetIdx}
              onClick={() => handleSelectPreset(idx)}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="live-temp-ctrl" aria-label="Atur temperatur">
          <button
            type="button"
            className="live-step-btn"
            aria-label="Turunkan suhu 10 derajat Celsius"
            onClick={() => setTempOffset((v) => v - 10)}
          >
            -10°
          </button>
          <span className="live-cond">
            {preset.pressureBar} bar · {currentTemp} °C
          </span>
          <button
            type="button"
            className="live-step-btn"
            aria-label="Naikkan suhu 10 derajat Celsius"
            onClick={() => setTempOffset((v) => v + 10)}
          >
            +10°
          </button>
        </div>
      </div>

      {error ? (
        <div className="live-error">{error}</div>
      ) : (
        <div className={`live-metrics ${loading ? 'is-loading' : ''}`}>
          <div className="live-cell">
            <span className="live-label">Densitas</span>
            <span className="live-val">
              {data ? `${data.density.toFixed(2)} kg/m³` : '...'}
            </span>
          </div>
          <div className="live-cell">
            <span className="live-label">Viskositas</span>
            <span className="live-val">
              {data ? `${data.viscosity_cP.toFixed(4)} cP` : '...'}
            </span>
          </div>
          <div className="live-cell">
            <span className="live-label">Fasa</span>
            <span className="live-val">{data ? formatPhase(data.phase) : '...'}</span>
          </div>
        </div>
      )}

      <div className="live-foot">
        <span>33 Fluida CoolProp · SI & US</span>
        <Link to="/app/sizing" className="live-link">
          Buka Sizing →
        </Link>
      </div>
    </aside>
  );
}
