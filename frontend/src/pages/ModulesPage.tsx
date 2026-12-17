import { Link } from 'react-router-dom';
import { VerdictBadge } from '../components/ui/VerdictBadge';
import { TOOLKIT_MODULES } from '../data/modules';

const GROUPS = [
  'Process Hydraulics',
  'Valves & Relief',
  'Mechanical & Hygienic',
  'Batch & Acuan',
] as const;

export function ModulesPage() {
  return (
    <div className="lp-page">
      <header className="nm-header">
        <div className="nm-header-inner">
          <Link to="/" className="nm-brand">
            <span className="nm-brand-square" aria-hidden="true" />
            <span>Pipe Engineering Toolkit</span>
          </Link>

          <nav className="nm-nav" aria-label="Navigasi halaman modul">
            <Link to="/" className="nm-nav-link">
              Beranda
            </Link>
            <Link to="/modul" className="nm-nav-link is-active" aria-current="page">
              Modul
            </Link>
            <Link to="/app/sizing" className="btn btn-primary btn-sm">
              Buka Workspace
            </Link>
          </nav>
        </div>
      </header>

      <main className="lp-main">
        <section className="lp-section" aria-labelledby="modul-page-title">
          <div className="page-head">
            <div>
              <h1 id="modul-page-title">Indeks 9 Modul Engineering</h1>
              <p className="page-head-sub">
                Seluruh 9 modul perhitungan engineering telah aktif dan terhubung ke backend
                FastAPI + CoolProp.
              </p>
            </div>
            <Link to="/app/sizing" className="btn btn-primary btn-sm">
              Buka Pipe Sizing
            </Link>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 32 }}>
            {GROUPS.map((groupName, gIdx) => {
              const items = TOOLKIT_MODULES.filter((m) => m.group === groupName);
              return (
                <section key={groupName} aria-label={groupName}>
                  <div className="lp-section-head">
                    <h2>
                      0{gIdx + 1} // {groupName}
                    </h2>
                    <p className="lp-section-sub">{items.length} modul</p>
                  </div>

                  <div className="lp-module-grid">
                    {items.map((mod) => (
                      <Link
                        key={mod.id}
                        to={mod.path}
                        className={`lp-module-card ${mod.activeInPhase1 ? 'is-active-module' : ''}`}
                      >
                        <div>
                          <div className="nm-card-index">
                            <span className="nm-card-index-left">
                              <span
                                className={`nm-status-dot ${
                                  mod.activeInPhase1 ? 'nm-status-dot-rust' : 'nm-status-dot-sage'
                                }`}
                                aria-hidden="true"
                              />
                              <span>[{mod.code}] // {mod.group}</span>
                            </span>
                            {mod.activeInPhase1 ? (
                              <VerdictBadge status="SELECTED" label="Aktif" />
                            ) : (
                              <VerdictBadge status="INFO" label="Fase 2" />
                            )}
                          </div>
                          <h3 className="nm-card-title">{mod.title}</h3>
                          <p className="nm-card-body">{mod.summary}</p>
                        </div>
                        <div className="lp-module-std">{mod.standards}</div>
                      </Link>
                    ))}
                  </div>
                </section>
              );
            })}
          </div>
        </section>
      </main>

      <footer className="lp-footer">
        <div className="lp-footer-inner">
          <span>
            Pipe Engineering Toolkit. Hasil perhitungan adalah bantuan engineering, bukan pengganti
            verifikasi engineer kompeten dan piping specification proyek.
          </span>
          <span>Backend API: /docs</span>
        </div>
      </footer>
    </div>
  );
}
