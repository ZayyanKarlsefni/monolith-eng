import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { TOOLKIT_MODULES } from '../../data/modules';

type MenuPhase = 'closed' | 'opening' | 'open' | 'closing';

function easeInOutExpoLike(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

export function EditorialHeader() {
  const [phase, setPhase] = useState<MenuPhase>('closed');
  const location = useLocation();
  const rafRef = useRef<number>(0);
  const pathRefs = useRef<Array<SVGPathElement | null>>([null, null, null]);

  const isOpenOrOpening = phase === 'opening' || phase === 'open';
  const showOverlay = phase !== 'closed';

  const clearCurtainPaths = useCallback(() => {
    pathRefs.current.forEach((p) => {
      if (p) p.setAttribute('d', '');
    });
  }, []);

  const runWaveCurtain = useCallback(
    (direction: 'open' | 'close') => {
      if (rafRef.current) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = 0;
      }

      const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (reduced) {
        if (direction === 'open') {
          pathRefs.current.forEach((p) => {
            if (p) p.setAttribute('d', 'M 0 0 V 100 C 50 100 50 100 100 100 V 0 H 0 Z');
          });
          setPhase('open');
        } else {
          clearCurtainPaths();
          setPhase('closed');
        }
        return;
      }

      const duration = 680;
      const stagger = 95;
      const totalDuration = duration + stagger * 2;
      const startTime = performance.now();

      setPhase(direction === 'open' ? 'opening' : 'closing');

      const tick = (now: number) => {
        const elapsed = now - startTime;

        // Open: lightest (#363636, index 0) leads -> #262626 -> #1A1A1A (index 2) trails.
        // Close: #1A1A1A (index 2) clears first -> #262626 -> #363636 (index 0) clears last.
        for (let i = 0; i < 3; i++) {
          const el = pathRefs.current[i];
          if (!el) continue;

          const delay = direction === 'open' ? i * stagger : (2 - i) * stagger;
          const rawT = Math.max(0, Math.min(1, (elapsed - delay) / duration));

          // Left edge leads right edge to form the diagonal cascading ocean wave
          const tLeft = easeInOutExpoLike(Math.min(1, rawT * 1.18));
          const tRight = easeInOutExpoLike(Math.max(0, (rawT - 0.14) / 0.86));

          const yL = (tLeft * 102).toFixed(2);
          const yR = (tRight * 102).toFixed(2);

          if (direction === 'open') {
            el.setAttribute(
              'd',
              `M 0 0 V ${yL} C 45 ${yL} 55 ${yR} 100 ${yR} V 0 H 0 Z`
            );
          } else {
            el.setAttribute(
              'd',
              `M 0 ${yL} C 45 ${yL} 55 ${yR} 100 ${yR} V 100 H 0 Z`
            );
          }
        }

        if (elapsed < totalDuration) {
          rafRef.current = window.requestAnimationFrame(tick);
        } else {
          rafRef.current = 0;
          if (direction === 'open') {
            setPhase('open');
          } else {
            clearCurtainPaths();
            setPhase('closed');
          }
        }
      };

      rafRef.current = window.requestAnimationFrame(tick);
    },
    [clearCurtainPaths]
  );

  const handleToggle = useCallback(() => {
    if (isOpenOrOpening) {
      runWaveCurtain('close');
    } else {
      runWaveCurtain('open');
    }
  }, [isOpenOrOpening, runWaveCurtain]);

  useEffect(() => {
    if (phase !== 'closed') {
      if (rafRef.current) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = 0;
      }
      clearCurtainPaths();
      setPhase('closed');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname]);

  useEffect(() => {
    if (!showOverlay) {
      document.body.style.overflow = '';
      return;
    }
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpenOrOpening) {
        runWaveCurtain('close');
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = '';
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [showOverlay, isOpenOrOpening, runWaveCurtain]);

  useEffect(() => {
    return () => {
      if (rafRef.current) window.cancelAnimationFrame(rafRef.current);
    };
  }, []);

  return (
    <>
      <header className={`ed-header ${isOpenOrOpening ? 'is-menu-open' : ''}`}>
        <div className="ed-header-inner">
          <Link
            to="/"
            className={`ed-logo ${isOpenOrOpening ? 'ed-logo-inverse' : ''}`}
            onClick={() => {
              if (isOpenOrOpening) runWaveCurtain('close');
            }}
          >
            MONOLITH ENG
          </Link>

          <div className="ed-header-actions">
            <Link
              to="/app/sizing"
              className={`btn btn-sm ${isOpenOrOpening ? 'ed-btn-inverse' : 'btn-primary'}`}
            >
              Buka Workspace
            </Link>

            <button
              type="button"
              className={`ed-menu-toggle ${isOpenOrOpening ? 'is-open' : ''}`}
              aria-expanded={isOpenOrOpening}
              aria-controls="ed-nav-drawer"
              onClick={handleToggle}
            >
              <span className="ed-menu-label">
                {isOpenOrOpening ? 'Close' : 'Menu'}
              </span>

              <svg className="ed-toggle-svg" viewBox="0 0 36 24" aria-hidden="true">
                <g className="ed-toggle-waves">
                  <path
                    d="M 0 8 Q 6 4, 12 8 T 24 8 T 36 8 T 48 8"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinecap="round"
                  />
                  <path
                    d="M 0 16 Q 6 12, 12 16 T 24 16 T 36 16 T 48 16"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinecap="round"
                  />
                </g>

                <g className="ed-toggle-close">
                  <path
                    d="M 10 4 L 26 20"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.75"
                    strokeLinecap="round"
                  />
                  <path
                    d="M 26 4 L 10 20"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.75"
                    strokeLinecap="round"
                  />
                </g>
              </svg>
            </button>
          </div>
        </div>
      </header>

      {/* 3-Layer Cascading SVG Wave Curtain */}
      <svg
        className="ed-wave-curtain"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path
          ref={(el) => {
            pathRefs.current[0] = el;
          }}
          fill="#363636"
        />
        <path
          ref={(el) => {
            pathRefs.current[1] = el;
          }}
          fill="#262626"
        />
        <path
          ref={(el) => {
            pathRefs.current[2] = el;
          }}
          fill="#1A1A1A"
        />
      </svg>

      {showOverlay ? (
        <div
          id="ed-nav-drawer"
          className={`ed-drawer ${phase === 'open' ? 'is-ready' : ''} ${
            phase === 'closing' ? 'is-closing' : ''
          }`}
          role="dialog"
          aria-modal="true"
          aria-label="Navigasi Monolith Eng"
        >
          <div className="ed-drawer-body">
            <div className="ed-drawer-primary">
              <span className="ed-drawer-kicker ed-stagger" style={{ '--stagger': 0 } as React.CSSProperties}>
                [ NAVIGASI UTAMA ]
              </span>
              <nav className="ed-drawer-links" aria-label="Menu utama">
                <Link to="/" className="ed-drawer-link ed-stagger" style={{ '--stagger': 1 } as React.CSSProperties}>
                  <span className="ed-drawer-num">01</span>
                  <span>Beranda</span>
                </Link>
                <Link to="/modul" className="ed-drawer-link ed-stagger" style={{ '--stagger': 2 } as React.CSSProperties}>
                  <span className="ed-drawer-num">02</span>
                  <span>Indeks 9 Modul</span>
                </Link>
                <Link to="/app/sizing" className="ed-drawer-link ed-stagger" style={{ '--stagger': 3 } as React.CSSProperties}>
                  <span className="ed-drawer-num">03</span>
                  <span>Workspace Engineering</span>
                </Link>
              </nav>
            </div>

            <div className="ed-drawer-modules">
              <span className="ed-drawer-kicker ed-stagger" style={{ '--stagger': 2 } as React.CSSProperties}>
                [ 09 MODUL TERSEDIA ]
              </span>
              <div className="ed-drawer-mod-grid">
                {TOOLKIT_MODULES.map((mod, idx) => (
                  <Link
                    key={mod.id}
                    to={mod.path}
                    className="ed-drawer-mod-item ed-stagger"
                    style={{ '--stagger': idx + 3 } as React.CSSProperties}
                  >
                    <span className="ed-drawer-mod-code">[{mod.code}]</span>
                    <span className="ed-drawer-mod-title">{mod.title}</span>
                  </Link>
                ))}
              </div>
            </div>
          </div>

          <svg className="ed-drawer-bg-wave" viewBox="0 0 600 260" aria-hidden="true">
            <path
              d="M 40 260 C 120 170, 220 190, 310 120 C 390 58, 490 95, 600 20 L 600 260 Z"
              fill="#262626"
            />
            <path
              d="M 140 260 C 220 195, 310 215, 410 148 C 485 96, 545 122, 600 76 L 600 260 Z"
              fill="#363636"
              opacity="0.65"
            />
          </svg>
        </div>
      ) : null}
    </>
  );
}
