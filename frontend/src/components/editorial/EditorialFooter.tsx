import { Link } from 'react-router-dom';
import { TOOLKIT_MODULES } from '../../data/modules';
import { WaveDivider } from './WaveDivider';

const PROCESS_MODULES = TOOLKIT_MODULES.slice(0, 5);
const MECHANICAL_MODULES = TOOLKIT_MODULES.slice(5);

const STANDARDS = [
  'CoolProp (IAPWS-95)',
  'ASME B36.10M / B36.19M',
  'Crane TP-410',
  'ASME B31.3 Process Piping',
  'API 520 Part I',
];

export function EditorialFooter() {
  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="ed-footer-shell">
      {/* Dark pre-footer band matching Superrb transition */}
      <WaveDivider direction="light-to-dark" />

      <div className="ed-footer-bridge">
        <div className="ed-container ed-footer-bridge-inner">
          <Link to="/app/sizing" data-transition="curtain" className="ed-bridge-cta">
            <span>Explore Workspace</span>
            <span aria-hidden="true">→</span>
          </Link>
        </div>

        {/* Sinusoidal wave back into Light Footer + Floating Hand-Drawn Flange-Tentacle Octopus */}
        <div className="ed-footer-wave-wrap">
          <WaveDivider direction="dark-to-light" />

          <svg
            className="ed-footer-mascot"
            viewBox="0 0 140 120"
            aria-hidden="true"
          >
            {/* Loose hand-drawn coral energy squiggles around head */}
            <g fill="none" stroke="#FF4D2D" strokeWidth="1.7" strokeLinecap="round">
              <path d="M 34 34 Q 27 29 22 23" />
              <path d="M 27 49 Q 19 48 14 51" />
              <path d="M 106 32 Q 113 27 118 21" />
              <path d="M 113 48 Q 121 47 126 50" />
            </g>

            {/* Floating Octopus with Flanged Tentacles */}
            <g className="ed-mascot-body">
              {/* 6 Tapered Coral Tentacles ending in Industrial Pipe Flanges */}
              {/* Outer Left Tentacle */}
              <g>
                <path
                  d="M 45 64 C 35 67, 26 65, 22 57 L 17 61 C 22 72, 34 75, 48 70 Z"
                  fill="#FF4D2D"
                  stroke="#121212"
                  strokeWidth="1.8"
                  strokeLinejoin="round"
                />
                <g transform="translate(18.5 57.5) rotate(-36)">
                  <rect x="-4.5" y="0.5" width="9" height="3" rx="1" fill="#D5D3CC" stroke="#121212" strokeWidth="1.4" />
                  <ellipse cx="0" cy="0" rx="6.2" ry="3.2" fill="#E6E5E1" stroke="#121212" strokeWidth="1.6" />
                  <ellipse cx="0" cy="0" rx="2.7" ry="1.3" fill="#121212" />
                </g>
              </g>

              {/* Outer Right Tentacle */}
              <g>
                <path
                  d="M 95 64 C 105 68, 114 64, 119 56 L 124 60 C 118 71, 106 75, 92 70 Z"
                  fill="#FF4D2D"
                  stroke="#121212"
                  strokeWidth="1.8"
                  strokeLinejoin="round"
                />
                <g transform="translate(122.5 56.5) rotate(36)">
                  <rect x="-4.5" y="0.5" width="9" height="3" rx="1" fill="#D5D3CC" stroke="#121212" strokeWidth="1.4" />
                  <ellipse cx="0" cy="0" rx="6.2" ry="3.2" fill="#E6E5E1" stroke="#121212" strokeWidth="1.6" />
                  <ellipse cx="0" cy="0" rx="2.7" ry="1.3" fill="#121212" />
                </g>
              </g>

              {/* Lower Left Tentacle */}
              <g>
                <path
                  d="M 50 69 C 45 81, 39 87, 31 90 L 35 95 C 45 91, 52 83, 57 72 Z"
                  fill="#FF4D2D"
                  stroke="#121212"
                  strokeWidth="1.8"
                  strokeLinejoin="round"
                />
                <g transform="translate(32 93.5) rotate(-130)">
                  <rect x="-4.5" y="0.5" width="9" height="3" rx="1" fill="#D5D3CC" stroke="#121212" strokeWidth="1.4" />
                  <ellipse cx="0" cy="0" rx="6.6" ry="3.4" fill="#E6E5E1" stroke="#121212" strokeWidth="1.6" />
                  <ellipse cx="0" cy="0" rx="2.9" ry="1.4" fill="#121212" />
                  <circle cx="-4.6" cy="0" r="0.65" fill="#121212" />
                  <circle cx="4.6" cy="0" r="0.65" fill="#121212" />
                </g>
              </g>

              {/* Lower Right Tentacle */}
              <g>
                <path
                  d="M 90 69 C 95 81, 101 87, 109 90 L 105 95 C 95 91, 88 83, 83 72 Z"
                  fill="#FF4D2D"
                  stroke="#121212"
                  strokeWidth="1.8"
                  strokeLinejoin="round"
                />
                <g transform="translate(108 93.5) rotate(130)">
                  <rect x="-4.5" y="0.5" width="9" height="3" rx="1" fill="#D5D3CC" stroke="#121212" strokeWidth="1.4" />
                  <ellipse cx="0" cy="0" rx="6.6" ry="3.4" fill="#E6E5E1" stroke="#121212" strokeWidth="1.6" />
                  <ellipse cx="0" cy="0" rx="2.9" ry="1.4" fill="#121212" />
                  <circle cx="-4.6" cy="0" r="0.65" fill="#121212" />
                  <circle cx="4.6" cy="0" r="0.65" fill="#121212" />
                </g>
              </g>

              {/* Center-Left Tentacle */}
              <g>
                <path
                  d="M 59 73 C 58 84, 55 91, 49 97 L 55 100 C 62 93, 65 84, 66 74 Z"
                  fill="#FF4D2D"
                  stroke="#121212"
                  strokeWidth="1.8"
                  strokeLinejoin="round"
                />
                <g transform="translate(51.5 99.5) rotate(-156)">
                  <rect x="-4.2" y="0.5" width="8.4" height="2.8" rx="1" fill="#D5D3CC" stroke="#121212" strokeWidth="1.4" />
                  <ellipse cx="0" cy="0" rx="6.4" ry="3.3" fill="#E6E5E1" stroke="#121212" strokeWidth="1.6" />
                  <ellipse cx="0" cy="0" rx="2.8" ry="1.35" fill="#121212" />
                  <circle cx="-4.4" cy="0" r="0.65" fill="#121212" />
                  <circle cx="4.4" cy="0" r="0.65" fill="#121212" />
                </g>
              </g>

              {/* Center-Right Tentacle */}
              <g>
                <path
                  d="M 81 73 C 82 84, 85 91, 91 97 L 85 100 C 78 93, 75 84, 74 74 Z"
                  fill="#FF4D2D"
                  stroke="#121212"
                  strokeWidth="1.8"
                  strokeLinejoin="round"
                />
                <g transform="translate(88.5 99.5) rotate(156)">
                  <rect x="-4.2" y="0.5" width="8.4" height="2.8" rx="1" fill="#D5D3CC" stroke="#121212" strokeWidth="1.4" />
                  <ellipse cx="0" cy="0" rx="6.4" ry="3.3" fill="#E6E5E1" stroke="#121212" strokeWidth="1.6" />
                  <ellipse cx="0" cy="0" rx="2.8" ry="1.35" fill="#121212" />
                  <circle cx="-4.4" cy="0" r="0.65" fill="#121212" />
                  <circle cx="4.4" cy="0" r="0.65" fill="#121212" />
                </g>
              </g>

              {/* Slightly asymmetric, hand-drawn octopus head mantle */}
              <path
                d="M 43 62 C 39 43, 50 25, 70 25 C 89 25, 100 41, 97 62 C 95 70, 84 75, 70 75 C 56 75, 45 70, 43 62 Z"
                fill="#FF4D2D"
                stroke="#121212"
                strokeWidth="2"
                strokeLinejoin="round"
              />

              {/* Subtle organic ink highlight stroke on head shoulder */}
              <path
                d="M 49 45 C 50 36, 56 31, 63 30"
                fill="none"
                stroke="#FFD6CD"
                strokeWidth="1.8"
                strokeLinecap="round"
              />

              {/* Expressive Half-Lidded Editorial Eyes */}
              <g className="ed-mascot-eyes">
                {/* Left Eye */}
                <ellipse cx="61.5" cy="50.5" rx="7.6" ry="6.8" fill="#F2F2F2" stroke="#121212" strokeWidth="1.8" />
                <path
                  d="M 54 49.5 A 7.6 6.8 0 0 1 69 49.5 Q 61.5 51.5 54 49.5 Z"
                  fill="#FF8A75"
                  stroke="#121212"
                  strokeWidth="1.6"
                  strokeLinejoin="round"
                />
                <circle cx="62.5" cy="53" r="1.9" fill="#121212" />

                {/* Right Eye */}
                <ellipse cx="77.5" cy="50" rx="7.3" ry="6.6" fill="#F2F2F2" stroke="#121212" strokeWidth="1.8" />
                <path
                  d="M 70.3 49 A 7.3 6.6 0 0 1 84.7 49 Q 77.5 51 70.3 49 Z"
                  fill="#FF8A75"
                  stroke="#121212"
                  strokeWidth="1.6"
                  strokeLinejoin="round"
                />
                <circle cx="78.5" cy="52.6" r="1.9" fill="#121212" />
              </g>

              {/* Relaxed Smirk */}
              <path
                d="M 56 61.5 Q 69 68 83 60"
                fill="none"
                stroke="#121212"
                strokeWidth="1.9"
                strokeLinecap="round"
              />
              <path
                d="M 82 58.5 Q 84.5 60 83.5 62"
                fill="none"
                stroke="#121212"
                strokeWidth="1.5"
                strokeLinecap="round"
              />
            </g>

            {/* Loose hand-drawn waterline ripples */}
            <path
              d="M 38 104 Q 48 99 57 104 T 75 104 T 93 104 T 104 101"
              fill="none"
              stroke="#121212"
              strokeWidth="1.85"
              strokeLinecap="round"
            />
          </svg>
        </div>
      </div>

      {/* Main Light Editorial Footer (#F2F2F2) */}
      <footer className="ed-footer">
        <div className="ed-container">
          <div className="ed-footer-top-grid">
            <div className="ed-footer-brand-col">
              <Link to="/" className="ed-logo">
                THE REYN
              </Link>
            </div>

            <div className="ed-footer-right-col">
              <p className="ed-footer-lead">
                Run your process &amp; vessel calculations ~{' '}
                <Link to="/app/sizing" className="ed-footer-lead-link">
                  Open Workspace
                </Link>
              </p>

              <div className="ed-footer-cols">
                <div className="ed-footer-col">
                  <h3 className="ed-footer-col-title">Process Modules</h3>
                  <ul className="ed-footer-list">
                    {PROCESS_MODULES.map((mod) => (
                      <li key={mod.id}>
                        <Link to={mod.path}>{mod.title}</Link>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="ed-footer-col">
                  <h3 className="ed-footer-col-title">Mechanical &amp; Batch</h3>
                  <ul className="ed-footer-list">
                    {MECHANICAL_MODULES.map((mod) => (
                      <li key={mod.id}>
                        <Link to={mod.path}>{mod.title}</Link>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="ed-footer-col">
                  <h3 className="ed-footer-col-title">Engineering Codes</h3>
                  <ul className="ed-footer-list ed-footer-list-static">
                    {STANDARDS.map((std) => (
                      <li key={std}>{std}</li>
                    ))}
                  </ul>
                </div>

                <div className="ed-footer-col">
                  <h3 className="ed-footer-col-title">Workbench</h3>
                  <ul className="ed-footer-list">
                    <li>
                      <Link to="/">Home</Link>
                    </li>
                    <li>
                      <Link to="/modul">9 Modules Index</Link>
                    </li>
                    <li>
                      <Link to="/app/sizing">Pipe Sizing Workspace</Link>
                    </li>
                    <li>
                      <Link to="/app/reference">References &amp; Limits</Link>
                    </li>
                  </ul>
                </div>
              </div>
            </div>
          </div>

          <div className="ed-footer-bottom">
            <p className="ed-footer-legal">
              © 2026 The Reyn. Process, Piping &amp; Vessel Engineering Workbench.
            </p>

            <div className="ed-footer-icons">
              <button
                type="button"
                onClick={scrollToTop}
                className="ed-footer-top-btn"
                aria-label="Back to top"
                title="Back to top"
              >
                ↑ Top
              </button>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
