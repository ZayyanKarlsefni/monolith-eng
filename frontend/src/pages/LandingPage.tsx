import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { EditorialCursor } from '../components/editorial/EditorialCursor';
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

  return (
    <div className="ed-page">
      <EditorialCursor />
      <EditorialHeader />

      <main>
        {/* SECTION 1: Light Editorial Hero (#F2F2F2) */}
        <section className="ed-hero" aria-labelledby="hero-title">
          <div className="ed-hero-inner">
            <span className="ed-kicker">
              [ 00 / WORKBENCH PERPIPAAN PROSES &amp; MEKANIKAL ]
            </span>

            <h1 id="hero-title" className="ed-hero-title">
              Presisi Hidraulik, Relief &amp; Ketebalan Pipa
            </h1>

            <p className="ed-hero-sub">
              Integrasi properti fluida CoolProp (IAPWS-95), tabel pipa ASME B36.10M/B36.19M,
              K-factor Crane TP-410, dan evaluasi ASME B31.3 dalam satu lembar kerja teknis.
            </p>

            <div className="ed-hero-cta-wrap">
              <svg
                className="ed-hand-arrow"
                viewBox="0 0 72 44"
                aria-hidden="true"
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

              <div className="ed-hero-actions">
                <Link to="/app/sizing" className="btn btn-primary">
                  Buka Pipe Sizing
                </Link>
                <Link to="/modul" className="btn">
                  Lihat 9 Modul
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
                [ 01 / MESIN TERMODINAMIKA ]
              </span>
              <h2 id="dark-section-title" className="ed-h2 ed-h2-inverse">
                Kalkulasi Real-Time Berbasis Fisika Murni
              </h2>
              <p className="ed-body-inverse">
                Seluruh perhitungan berjalan di backend FastAPI dalam satuan SI murni, dengan
                konversi dua arah SI dan US Customary pada setiap field input serta output.
              </p>

              <div className="ed-stat-list">
                <div className="ed-stat-item">
                  <span className="ed-stat-num">33</span>
                  <span className="ed-stat-label">Fluida CoolProp + Manual Override</span>
                </div>
                <div className="ed-stat-item">
                  <span className="ed-stat-num">09</span>
                  <span className="ed-stat-label">Modul Proses &amp; Mekanikal</span>
                </div>
                <div className="ed-stat-item">
                  <span className="ed-stat-num">785</span>
                  <span className="ed-stat-label">Uji Regresi Terverifikasi</span>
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
                <span className="ed-kicker">[ 02 / MODUL UNGGULAN ]</span>
                <h2 id="gallery-title" className="ed-h2">
                  Sembilan Modul dalam Satu Workbench
                </h2>
              </div>
              <Link to="/modul" className="btn">
                Semua 9 Modul →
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
                    className={`ed-module-card ed-reveal ${isWide ? 'is-col-7' : 'is-col-5'} ${
                      isOffset ? 'is-offset' : ''
                    }`}
                  >
                    <div className="ed-module-card-top">
                      <span className="ed-tag">
                        [ {mod.code} / {mod.group.toUpperCase()} ]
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

      <footer className="ed-footer">
        <div className="ed-container ed-footer-inner">
          <div>
            <Link to="/" className="ed-logo ed-logo-inverse">
              MONOLITH ENG
            </Link>
            <p className="ed-footer-note">
              Hasil perhitungan adalah alat bantu engineering, bukan pengganti verifikasi engineer
              kompeten dan piping specification proyek.
            </p>
          </div>

          <div className="ed-footer-links">
            <Link to="/modul">Indeks 9 Modul</Link>
            <Link to="/app/sizing">Pipe Sizing</Link>
            <Link to="/app/reference">Referensi Standar</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
