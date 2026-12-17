import { Link } from 'react-router-dom';
import { SpecPlotterCard } from '../components/landing/SpecPlotterCard';

export function LandingPage() {
  return (
    <div className="lp-page">
      <header className="nm-header">
        <div className="nm-header-inner">
          <Link to="/" className="nm-brand">
            <span className="nm-brand-square" aria-hidden="true" />
            <span>Pipe Engineering Toolkit</span>
          </Link>

          <nav className="nm-nav" aria-label="Navigasi halaman utama">
            <Link to="/" className="nm-nav-link is-active" aria-current="page">
              Beranda
            </Link>
            <Link to="/modul" className="nm-nav-link">
              Modul
            </Link>
            <Link to="/app/sizing" className="btn btn-primary btn-sm">
              Buka Workspace
            </Link>
          </nav>
        </div>
      </header>

      <main className="lp-main">
        <section className="nm-hero" aria-labelledby="hero-title">
          <div className="nm-hero-copy-wrap">
            <div className="nm-hero-copy">
              <div className="nm-hero-meta">
                <span className="nm-status-dot nm-status-dot-rust" aria-hidden="true" />
                <span>[00] // Workbench Perpipaan Proses &amp; Mekanikal</span>
              </div>
              <h1 id="hero-title">
                Perhitungan Hidraulik, Relief, dan Ketebalan Pipa Presisi
              </h1>
              <p className="nm-hero-sub">
                Integrasi properti fluida CoolProp (IAPWS-95), tabel pipa ASME B36.10M/B36.19M,
                K-factor Crane TP-410, dan evaluasi ASME B31.3 dalam satu lembar kerja teknis.
              </p>
              <div className="nm-hero-actions">
                <Link to="/app/sizing" className="btn btn-primary">
                  Buka Pipe Sizing
                </Link>
                <Link to="/modul" className="btn btn-surface">
                  Lihat 9 Modul
                </Link>
              </div>
            </div>

            <SpecPlotterCard />
          </div>

          <div className="nm-hero-art">
            <img
              src="/hero-nordic.jpeg"
              width={1600}
              height={900}
              fetchPriority="high"
              alt="Ilustrasi Ligne Claire fasilitas industri dan pipa proses di lembah pegunungan"
              className="nm-hero-img"
            />
          </div>
        </section>
      </main>
    </div>
  );
}
