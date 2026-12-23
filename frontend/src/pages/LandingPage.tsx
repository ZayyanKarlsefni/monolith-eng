import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { EditorialCursor } from '../components/editorial/EditorialCursor';
import { EditorialFooter } from '../components/editorial/EditorialFooter';
import { EditorialHeader } from '../components/editorial/EditorialHeader';
import { WaveDivider } from '../components/editorial/WaveDivider';
import { SpecPlotterCard } from '../components/landing/SpecPlotterCard';
import { TOOLKIT_MODULES } from '../data/modules';

const FEATURED_IDS = ['sizing', 'line', 'cv', 'thickness'] as const;

export function LandingPage() {
  const featuredModules = FEATURED_IDS.map((id) =>
    TOOLKIT_MODULES.find((m) => m.id === id)
  ).filter((m): m is NonNullable<typeof m> => Boolean(m));

  useEffect(() => {
    const els = Array.from(document.querySelectorAll<HTMLElement>('.ed-reveal'));
    if (!els.length) return;

    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced || typeof IntersectionObserver === 'undefined') {
      els.forEach((el) => el.classList.add('is-visible'));
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            observer.unobserve(entry.target);
          }
        }
      },
      { threshold: 0.14 }
    );

    els.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const titleEl = document.getElementById('hero-title');
    if (!titleEl) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) return;

    let rafId = 0;
    const updateWaveLevel = () => {
      rafId = 0;
      const rect = titleEl.getBoundingClientRect();
      const progress = Math.max(
        0,
        Math.min(1, window.scrollY / Math.max(1, rect.top + rect.height + 180))
      );
      const yPct = 76 - progress * 26;
      titleEl.style.backgroundPositionY = `${yPct.toFixed(1)}%`;
    };

    const onScroll = () => {
      if (!rafId) rafId = window.requestAnimationFrame(updateWaveLevel);
    };

    updateWaveLevel();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, []);

  useEffect(() => {
    const audio = new Audio('/audio/landing-theme.mp3');
    audio.loop = true;
    audio.volume = 0.55;
    let started = false;
    let disposed = false;

    const events = ['pointerdown', 'click', 'touchend', 'keydown'] as const;

    const removeListeners = () => {
      events.forEach((evt) => window.removeEventListener(evt, tryPlay));
    };

    function tryPlay() {
      if (disposed || started) return;
      audio
        .play()
        .then(() => {
          if (disposed) {
            audio.pause();
            return;
          }
          started = true;
          removeListeners();
        })
        .catch(() => {
          // Keep listeners active until a browser-accepted user gesture triggers playback.
        });
    }

    tryPlay();
    events.forEach((evt) => window.addEventListener(evt, tryPlay, { passive: true }));

    return () => {
      disposed = true;
      removeListeners();
      audio.pause();
      audio.src = '';
    };
  }, []);

  return (
    <div className="ed-page">
      <EditorialCursor />
      <EditorialHeader />

      <main>
        {/* SECTION 1: Light Editorial Hero (#F2F2F2) */}
        <section className="ed-hero" aria-labelledby="hero-title">
          <div className="ed-hero-inner">
            <span className="ed-kicker">
              00 · Process, Piping &amp; Vessel Workbench
            </span>

            <h1 id="hero-title" className="ed-hero-title">
              Precision Hydraulics, Relief &amp; Pipe Wall Thickness
            </h1>

            <p className="ed-hero-sub">
              CoolProp (IAPWS-95) fluid properties, ASME B36.10M/B36.19M pipe schedules, Crane
              TP-410 K-factors, and ASME B31.3 thickness checks in one engineering worksheet.
            </p>

            <div className="ed-hero-cta-wrap">
              <div className="ed-hand-callout" aria-hidden="true">
                <span className="ed-hand-note">start here</span>
                <svg
                  className="ed-hand-arrow"
                  viewBox="0 0 72 44"
                >
                  <path
                    d="M 4 8 C 22 4, 38 14, 48 34"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                  />
                  <path
                    d="M 40 31 L 49 36 L 52 26"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </div>

              <div className="ed-hero-actions">
                <Link to="/app/sizing" className="btn btn-primary">
                  Open Pipe Sizing
                </Link>
                <Link to="/modul" className="btn">
                  View 9 Modules
                </Link>
              </div>
            </div>
          </div>

          <WaveDivider direction="light-to-dark" />
        </section>

        {/* SECTION 2: Dark Showcase + Live CoolProp (#1A1A1A) */}
        <section className="ed-dark-section" aria-labelledby="dark-section-title">
          <div className="ed-container ed-dark-grid">
            <div className="ed-dark-copy ed-reveal">
              <span className="ed-kicker ed-kicker-inverse">
                01 · Thermodynamic Engine
              </span>
              <h2 id="dark-section-title" className="ed-h2 ed-h2-inverse">
                Real-Time Physics-Based Calculation
              </h2>
              <p className="ed-body-inverse">
                All calculations execute through deterministic SI physics kernels, with
                bidirectional SI and US Customary unit conversion across every input and datasheet.
              </p>

              <div className="ed-stat-list">
                <div className="ed-stat-item">
                  <span className="ed-stat-num">33</span>
                  <span className="ed-stat-label">CoolProp Fluids + Manual Override</span>
                </div>
                <div className="ed-stat-item">
                  <span className="ed-stat-num">09</span>
                  <span className="ed-stat-label">Process &amp; Mechanical Modules</span>
                </div>
                <div className="ed-stat-item">
                  <span className="ed-stat-num">08</span>
                  <span className="ed-stat-label">Industry Codes (ASME, API, IEC)</span>
                </div>
              </div>
            </div>

            <div className="ed-dark-widget ed-reveal">
              <SpecPlotterCard />
            </div>
          </div>

          <WaveDivider direction="dark-to-light" />
        </section>

        {/* SECTION 3: Asymmetrical 12-col Module Gallery (#F2F2F2) */}
        <section className="ed-gallery-section" aria-labelledby="gallery-title">
          <div className="ed-container">
            <div className="ed-gallery-head ed-reveal">
              <div>
                <span className="ed-kicker">02 · Featured Modules</span>
                <h2 id="gallery-title" className="ed-h2">
                  Nine Modules in One Workbench
                </h2>
              </div>
              <Link to="/modul" className="btn">
                All 9 Modules →
              </Link>
            </div>

            <div className="ed-asym-grid">
              {featuredModules.map((mod, idx) => {
                const isWide = idx === 0 || idx === 3;
                const isOffset = idx === 1 || idx === 3;
                return (
                  <Link
                    key={mod.id}
                    to={mod.path}
                    data-cursor="view"
                    data-transition="curtain"
                    className={`ed-module-card ed-reveal ${isWide ? 'is-col-7' : 'is-col-5'} ${
                      isOffset ? 'is-offset' : ''
                    }`}
                  >
                    <div className="ed-module-card-top">
                      <span className="ed-tag">
                        {mod.code} · {mod.group}
                      </span>
                      <span className="ed-module-arrow" aria-hidden="true">
                        ↗
                      </span>
                    </div>

                    <div className="ed-module-card-body">
                      <h3 className="ed-h3">{mod.title}</h3>
                      <p className="ed-card-desc">{mod.summary}</p>
                    </div>

                    <div className="ed-module-card-foot">
                      <span className="ed-module-std">{mod.standards}</span>
                    </div>
                  </Link>
                );
              })}
            </div>
          </div>
        </section>
      </main>

      <EditorialFooter />
    </div>
  );
}
