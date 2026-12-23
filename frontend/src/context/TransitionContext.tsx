import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { TOOLKIT_MODULES } from '../data/modules';

export type TransitionMode = 'editorial' | 'curtain' | 'menu' | 'workspace';
type CurtainStage = 'idle' | 'entering' | 'covered' | 'leaving';
type MenuPhase = 'closed' | 'opening' | 'open' | 'closing';
type ToolkitModule = (typeof TOOLKIT_MODULES)[number];

const MODULE_GROUPS = [
  'Process Hydraulics',
  'Valves & Relief',
  'Mechanical & Hygienic',
  'Batch & Reference',
] as const;

function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

interface TransitionContextValue {
  isTransitioning: boolean;
  progressActive: boolean;
  curtainStage: CurtainStage;
  menuPhase: MenuPhase;
  isMenuOpen: boolean;
  toggleMenu: () => void;
  closeMenu: () => void;
  navigateWithTransition: (to: string, mode?: TransitionMode) => void;
}

const TransitionContext = createContext<TransitionContextValue>({
  isTransitioning: false,
  progressActive: false,
  curtainStage: 'idle',
  menuPhase: 'closed',
  isMenuOpen: false,
  toggleMenu: () => {},
  closeMenu: () => {},
  navigateWithTransition: () => {},
});

export function usePageTransition() {
  return useContext(TransitionContext);
}

export function TransitionProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const location = useLocation();

  const [curtainStage, setCurtainStage] = useState<CurtainStage>('idle');
  const [bodyFading, setBodyFading] = useState(false);
  const [progressActive, setProgressActive] = useState(false);

  const [menuPhase, setMenuPhase] = useState<MenuPhase>('closed');
  const [previewMod, setPreviewMod] = useState<ToolkitModule>(TOOLKIT_MODULES[0]);

  const timersRef = useRef<number[]>([]);
  const waveRafRef = useRef<number>(0);
  const pathRefs = useRef<Array<SVGPathElement | null>>([null, null, null]);

  const isMenuOpen = menuPhase === 'opening' || menuPhase === 'open';
  const showMenuOverlay = menuPhase !== 'closed';

  const clearTimers = useCallback(() => {
    timersRef.current.forEach((id) => window.clearTimeout(id));
    timersRef.current = [];
  }, []);

  const schedule = useCallback((fn: () => void, ms: number) => {
    const id = window.setTimeout(fn, ms);
    timersRef.current.push(id);
  }, []);

  const clearWavePaths = useCallback(() => {
    pathRefs.current.forEach((p) => {
      if (p) p.setAttribute('d', '');
    });
  }, []);

  const runWaveCurtain = useCallback(
    (direction: 'open' | 'close') => {
      if (waveRafRef.current) {
        window.cancelAnimationFrame(waveRafRef.current);
        waveRafRef.current = 0;
      }

      const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (reduced) {
        if (direction === 'open') {
          pathRefs.current.forEach((p) => {
            if (p) p.setAttribute('d', 'M 0 0 V 100 C 50 100 50 100 100 100 V 0 H 0 Z');
          });
          setMenuPhase('open');
        } else {
          clearWavePaths();
          setMenuPhase('closed');
        }
        return;
      }

      const duration = 640;
      const stagger = 90;
      const totalDuration = duration + stagger * 2;
      const startTime = performance.now();

      setMenuPhase(direction === 'open' ? 'opening' : 'closing');

      const tick = (now: number) => {
        const elapsed = now - startTime;

        for (let i = 0; i < 3; i++) {
          const el = pathRefs.current[i];
          if (!el) continue;

          const delay = direction === 'open' ? i * stagger : (2 - i) * stagger;
          const rawT = Math.max(0, Math.min(1, (elapsed - delay) / duration));

          const tLeft = easeInOutCubic(Math.min(1, rawT * 1.18));
          const tRight = easeInOutCubic(Math.max(0, (rawT - 0.14) / 0.86));

          const yL = (tLeft * 102).toFixed(2);
          const yR = (tRight * 102).toFixed(2);

          if (direction === 'open') {
            el.setAttribute('d', `M 0 0 V ${yL} C 45 ${yL} 55 ${yR} 100 ${yR} V 0 H 0 Z`);
          } else {
            el.setAttribute('d', `M 0 ${yL} C 45 ${yL} 55 ${yR} 100 ${yR} V 100 H 0 Z`);
          }
        }

        if (elapsed < totalDuration) {
          waveRafRef.current = window.requestAnimationFrame(tick);
        } else {
          waveRafRef.current = 0;
          if (direction === 'open') {
            setMenuPhase('open');
          } else {
            clearWavePaths();
            setMenuPhase('closed');
          }
        }
      };

      waveRafRef.current = window.requestAnimationFrame(tick);
    },
    [clearWavePaths]
  );

  const toggleMenu = useCallback(() => {
    if (isMenuOpen) {
      runWaveCurtain('close');
    } else {
      runWaveCurtain('open');
    }
  }, [isMenuOpen, runWaveCurtain]);

  const closeMenu = useCallback(() => {
    if (isMenuOpen) runWaveCurtain('close');
  }, [isMenuOpen, runWaveCurtain]);

  const navigateWithTransition = useCallback(
    (to: string, mode: TransitionMode = 'editorial') => {
      const targetUrl = new URL(to, window.location.origin);
      const targetPath = `${targetUrl.pathname}${targetUrl.search}${targetUrl.hash}`;
      const currentPath = `${location.pathname}${location.search}${location.hash}`;

      if (targetPath === currentPath) {
        if (isMenuOpen) runWaveCurtain('close');
        window.scrollTo({ top: 0, behavior: 'smooth' });
        return;
      }

      const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (reduced) {
        if (isMenuOpen) runWaveCurtain('close');
        navigate(targetPath);
        window.scrollTo(0, 0);
        return;
      }

      clearTimers();
      setProgressActive(true);

      if (mode === 'curtain') {
        setCurtainStage('entering');

        schedule(() => {
          setCurtainStage('covered');
          navigate(targetPath);
          window.scrollTo(0, 0);
        }, 560);

        schedule(() => {
          setCurtainStage('leaving');
        }, 650);

        schedule(() => {
          setCurtainStage('idle');
          setProgressActive(false);
        }, 1150);
        return;
      }

      if (mode === 'menu') {
        // Navigate immediately behind the active 3-layer wave curtain, then sweep the wave open
        navigate(targetPath);
        window.scrollTo(0, 0);
        schedule(() => {
          runWaveCurtain('close');
        }, 60);
        schedule(() => {
          setProgressActive(false);
        }, 720);
        return;
      }

      const exitMs = mode === 'workspace' ? 140 : 240;
      setBodyFading(true);

      schedule(() => {
        navigate(targetPath);
        window.scrollTo(0, 0);
      }, exitMs);

      schedule(() => {
        setBodyFading(false);
        setProgressActive(false);
      }, exitMs + 220);
    },
    [clearTimers, isMenuOpen, location.hash, location.pathname, location.search, navigate, runWaveCurtain, schedule]
  );

  // Sync active module preview with current path
  useEffect(() => {
    const matched = TOOLKIT_MODULES.find((m) => m.path === location.pathname);
    if (matched) setPreviewMod(matched);
  }, [location.pathname]);

  // Body scroll lock & Escape handler while menu is visible
  useEffect(() => {
    if (!showMenuOverlay) {
      document.body.style.overflow = '';
      return;
    }
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isMenuOpen) {
        runWaveCurtain('close');
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = '';
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [showMenuOverlay, isMenuOpen, runWaveCurtain]);

  useEffect(() => {
    const root = document.documentElement;
    if (bodyFading) {
      root.classList.add('ed-page-fading');
    } else {
      root.classList.remove('ed-page-fading');
    }
  }, [bodyFading]);

  useEffect(() => {
    return () => {
      clearTimers();
      if (waveRafRef.current) window.cancelAnimationFrame(waveRafRef.current);
      document.documentElement.classList.remove('ed-page-fading');
      document.body.style.overflow = '';
    };
  }, [clearTimers]);

  // Intercept normal left-clicks on internal React Router links to apply Superrb transitions
  useEffect(() => {
    const onDocumentClick = (e: MouseEvent) => {
      if (
        e.defaultPrevented ||
        e.button !== 0 ||
        e.metaKey ||
        e.ctrlKey ||
        e.shiftKey ||
        e.altKey
      ) {
        return;
      }

      const target = e.target as HTMLElement | null;
      const anchor = target?.closest('a[href]') as HTMLAnchorElement | null;
      if (!anchor) return;

      if (anchor.hasAttribute('download')) return;
      const targetAttr = anchor.getAttribute('target');
      if (targetAttr && targetAttr !== '_self') return;

      let url: URL;
      try {
        url = new URL(anchor.href, window.location.origin);
      } catch {
        return;
      }

      if (url.origin !== window.location.origin) return;
      if (url.pathname.startsWith('/docs') || url.pathname.startsWith('/api')) return;

      const explicitMode = anchor.getAttribute('data-transition') as TransitionMode | null;
      const inMenu = Boolean(anchor.closest('#ed-nav-drawer') || anchor.closest('.ed-drawer-top-bar'));
      const bothInWorkspace =
        location.pathname.startsWith('/app') && url.pathname.startsWith('/app');

      const mode: TransitionMode =
        explicitMode ?? (inMenu ? 'menu' : bothInWorkspace ? 'workspace' : 'editorial');

      e.preventDefault();
      e.stopPropagation();
      navigateWithTransition(`${url.pathname}${url.search}${url.hash}`, mode);
    };

    document.addEventListener('click', onDocumentClick, true);
    return () => document.removeEventListener('click', onDocumentClick, true);
  }, [location.pathname, navigateWithTransition]);

  return (
    <TransitionContext.Provider
      value={{
        isTransitioning: bodyFading || curtainStage !== 'idle',
        progressActive,
        curtainStage,
        menuPhase,
        isMenuOpen,
        toggleMenu,
        closeMenu,
        navigateWithTransition,
      }}
    >
      {/* Top coral-red progress bar matching Superrb's Turbolinks bar */}
      <div
        className={`ed-progress-bar ${progressActive ? 'is-active' : ''}`}
        aria-hidden="true"
      />

      {/* Two-stage Superrb curtain (#363636 mid + #1A1A1A foreground) */}
      <div className={`ed-page-curtain stage-${curtainStage}`} aria-hidden="true">
        <div className="ed-curtain-mid" />
        <div className="ed-curtain-main" />
      </div>

      {/* Persistent 3-Layer Cascading SVG Wave Curtain for Menu & Menu->Route */}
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

      {showMenuOverlay ? (
        <>
          <div className={`ed-drawer-top-bar ${isMenuOpen ? 'is-visible' : ''}`}>
            <div className="ed-header-inner">
              <Link to="/" className="ed-logo ed-logo-inverse">
                THE REYN
              </Link>

              <button
                type="button"
                className="ed-menu-toggle is-open"
                aria-expanded={isMenuOpen}
                aria-controls="ed-nav-drawer"
                onClick={closeMenu}
              >
                <span className="ed-menu-label">Close</span>
                <svg className="ed-toggle-svg" viewBox="0 0 36 24" aria-hidden="true">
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

          <div
            id="ed-nav-drawer"
            className={`ed-drawer ${menuPhase === 'open' ? 'is-ready' : ''} ${
              menuPhase === 'closing' ? 'is-closing' : ''
            }`}
            role="dialog"
            aria-modal="true"
            aria-label="The Reyn Navigation"
          >
            <div className="ed-drawer-shell">
              <div className="ed-drawer-grid">
                {/* Left Column: Primary Routes + Live Module Hover Preview */}
                <div className="ed-drawer-left">
                  <div className="ed-drawer-primary">
                    <span
                      className="ed-drawer-kicker ed-stagger"
                      style={{ '--stagger': 0 } as React.CSSProperties}
                    >
                      Navigation
                    </span>

                    <nav className="ed-drawer-links" aria-label="Main navigation">
                      <Link
                        to="/"
                        className={`ed-drawer-link ed-stagger ${
                          location.pathname === '/' ? 'is-current' : ''
                        }`}
                        style={{ '--stagger': 1 } as React.CSSProperties}
                      >
                        <span className="ed-drawer-num">01</span>
                        <span>Home</span>
                      </Link>

                      <Link
                        to="/modul"
                        className={`ed-drawer-link ed-stagger ${
                          location.pathname === '/modul' ? 'is-current' : ''
                        }`}
                        style={{ '--stagger': 2 } as React.CSSProperties}
                      >
                        <span className="ed-drawer-num">02</span>
                        <span>9 Modules Index</span>
                      </Link>

                      <Link
                        to="/app/sizing"
                        className={`ed-drawer-link ed-stagger ${
                          location.pathname.startsWith('/app') && location.pathname !== '/app/reference'
                            ? 'is-current'
                            : ''
                        }`}
                        style={{ '--stagger': 3 } as React.CSSProperties}
                      >
                        <span className="ed-drawer-num">03</span>
                        <span>Engineering Workspace</span>
                      </Link>

                      <Link
                        to="/app/reference"
                        className={`ed-drawer-link ed-stagger ${
                          location.pathname === '/app/reference' ? 'is-current' : ''
                        }`}
                        style={{ '--stagger': 4 } as React.CSSProperties}
                      >
                        <span className="ed-drawer-num">04</span>
                        <span>References &amp; Limits</span>
                      </Link>
                    </nav>
                  </div>

                  <div
                    className="ed-drawer-preview ed-stagger"
                    style={{ '--stagger': 5 } as React.CSSProperties}
                    aria-live="polite"
                  >
                    <div className="ed-preview-head">
                      <span className="ed-preview-code">
                        {previewMod.code} · {previewMod.group}
                      </span>
                      <span className="ed-preview-std">{previewMod.standards}</span>
                    </div>
                    <p className="ed-preview-title">{previewMod.title}</p>
                    <p className="ed-preview-summary">{previewMod.summary}</p>
                  </div>
                </div>

                {/* Right Column: Borderless 2x2 Discipline Grid */}
                <div className="ed-drawer-right">
                  <span
                    className="ed-drawer-kicker ed-stagger"
                    style={{ '--stagger': 1 } as React.CSSProperties}
                  >
                    Modules by Discipline
                  </span>

                  <div className="ed-drawer-disciplines">
                    {MODULE_GROUPS.map((groupName, gIdx) => {
                      const items = TOOLKIT_MODULES.filter((m) => m.group === groupName);
                      return (
                        <section
                          key={groupName}
                          className="ed-discipline-block ed-stagger"
                          style={{ '--stagger': gIdx + 2 } as React.CSSProperties}
                          aria-label={groupName}
                        >
                          <h3 className="ed-discipline-title">{groupName}</h3>
                          <ul className="ed-discipline-list">
                            {items.map((mod) => {
                              const isCurrent = location.pathname === mod.path;
                              return (
                                <li key={mod.id}>
                                  <Link
                                    to={mod.path}
                                    className={`ed-discipline-link ${
                                      isCurrent ? 'is-current' : ''
                                    }`}
                                    onMouseEnter={() => setPreviewMod(mod)}
                                    onFocus={() => setPreviewMod(mod)}
                                  >
                                    <span className="ed-discipline-code">{mod.code}</span>
                                    <span className="ed-discipline-name">{mod.title}</span>
                                  </Link>
                                </li>
                              );
                            })}
                          </ul>
                        </section>
                      );
                    })}
                  </div>
                </div>
              </div>

              <div
                className="ed-drawer-footer ed-stagger"
                style={{ '--stagger': 6 } as React.CSSProperties}
              >
                <span>33 CoolProp Fluids · SI &amp; US Customary · ASME · API · IEC</span>
                <span>Press Esc to close</span>
              </div>
            </div>
          </div>
        </>
      ) : null}

      {children}
    </TransitionContext.Provider>
  );
}
