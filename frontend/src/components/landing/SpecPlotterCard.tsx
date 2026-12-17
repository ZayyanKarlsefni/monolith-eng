import { useState } from 'react';

interface SpecItem {
  code: string;
  category: string;
  title: string;
  detail: string;
}

const SPECS: SpecItem[] = [
  {
    code: '01',
    category: 'Properti Fluida',
    title: '33 Fluida CoolProp + Manual',
    detail:
      'Air dan steam memakai formulasi IAPWS-95. Tersedia override manual untuk crude oil, slurry, atau larutan proses khusus.',
  },
  {
    code: '02',
    category: 'Sistem Satuan',
    title: 'SI & US Customary',
    detail:
      'Konversi dua arah pada tiap field input dan output. Seluruh kernel fisika internal menghitung dalam satuan SI murni.',
  },
  {
    code: '03',
    category: 'Verifikasi Backend',
    title: '785 Uji Regresi (10 Suite)',
    detail:
      'Mencakup hidraulik satu-fasa, dua-fasa, control valve, PSV, sanitary BPE, wall thickness B31.3, support, dan insulasi.',
  },
];

function MicroSchematic({ index }: { index: number }) {
  if (index === 0) {
    return (
      <svg
        className="plotter-svg"
        viewBox="0 0 88 52"
        width="88"
        height="52"
        aria-hidden="true"
      >
        <path
          d="M 8 44 L 8 8 M 8 44 L 80 44"
          fill="none"
          stroke="#111415"
          strokeWidth="1.25"
        />
        <path
          className="plotter-draw"
          d="M 12 40 C 20 38, 26 20, 44 16 C 58 13, 66 24, 74 38"
          fill="none"
          stroke="#111415"
          strokeWidth="1.25"
        />
        <path
          className="plotter-draw-delayed"
          d="M 44 16 L 44 44"
          fill="none"
          stroke="#586163"
          strokeWidth="1"
          strokeDasharray="3 2"
        />
        <circle cx="44" cy="16" r="3" fill="#A84A44" stroke="#111415" strokeWidth="1" />
      </svg>
    );
  }

  if (index === 1) {
    return (
      <svg
        className="plotter-svg"
        viewBox="0 0 88 52"
        width="88"
        height="52"
        aria-hidden="true"
      >
        <line x1="8" y1="20" x2="80" y2="20" stroke="#111415" strokeWidth="1.25" />
        <line x1="8" y1="34" x2="80" y2="34" stroke="#111415" strokeWidth="1.25" />
        <path
          className="plotter-draw"
          d="M 14 14 V 20 M 28 16 V 20 M 42 14 V 20 M 56 16 V 20 M 70 14 V 20 M 14 34 V 40 M 32 34 V 38 M 50 34 V 40 M 68 34 V 38"
          fill="none"
          stroke="#111415"
          strokeWidth="1.25"
        />
        <g className="plotter-caliper">
          <rect
            x="40"
            y="12"
            width="10"
            height="30"
            fill="none"
            stroke="#A84A44"
            strokeWidth="1.5"
          />
          <line x1="45" y1="12" x2="45" y2="42" stroke="#A84A44" strokeWidth="1" />
        </g>
      </svg>
    );
  }

  return (
    <svg
      className="plotter-svg"
      viewBox="0 0 88 52"
      width="88"
      height="52"
      aria-hidden="true"
    >
      {Array.from({ length: 10 }, (_, idx) => {
        const col = idx % 5;
        const row = Math.floor(idx / 5);
        const x = 9 + col * 15;
        const y = 10 + row * 17;
        const isAnchor = idx === 9;
        return (
          <rect
            key={idx}
            x={x}
            y={y}
            width="11"
            height="12"
            fill={isAnchor ? '#A84A44' : '#D8DCD9'}
            stroke="#111415"
            strokeWidth="1.25"
            className="plotter-suite-cell"
            style={{ animationDelay: `${idx * 35}ms` }}
          />
        );
      })}
    </svg>
  );
}

export function SpecPlotterCard() {
  const [activeIndex, setActiveIndex] = useState(0);
  const current = SPECS[activeIndex];

  return (
    <aside
      className="plotter-card"
      aria-label="Ringkasan spesifikasi mesin perhitungan"
    >
      <div className="plotter-head">
        <div className="plotter-index-wrap">
          <span className="nm-status-dot nm-status-dot-rust" aria-hidden="true" />
          <div className="plotter-odometer" aria-hidden="true">
            <div
              className="plotter-odometer-track"
              style={{ transform: `translateY(-${activeIndex * 20}px)` }}
            >
              {SPECS.map((s) => (
                <div key={s.code} className="plotter-odometer-digit">
                  [{s.code}]
                </div>
              ))}
            </div>
          </div>
          <span className="plotter-category">// {current.category}</span>
        </div>

        <span className="plotter-counter-meta">{current.code} / 03</span>
      </div>

      <div key={current.code} className="plotter-stage" aria-live="polite">
        <div className="plotter-wipe-cursor" aria-hidden="true" />
        <div className="plotter-stage-inner">
          <div className="plotter-top-row">
            <h2 className="plotter-title">{current.title}</h2>
            <MicroSchematic index={activeIndex} />
          </div>
          <p className="plotter-detail">{current.detail}</p>
        </div>
      </div>

      <div className="plotter-controls" role="group" aria-label="Pilih spesifikasi">
        {SPECS.map((spec, idx) => (
          <button
            key={spec.code}
            type="button"
            className={`plotter-step-btn ${idx === activeIndex ? 'is-active' : ''}`}
            aria-pressed={idx === activeIndex}
            onClick={() => setActiveIndex(idx)}
          >
            {spec.code}
          </button>
        ))}
        <span className="plotter-step-caption">Mesin FastAPI</span>
      </div>
    </aside>
  );
}
