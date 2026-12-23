import { Link } from 'react-router-dom';
import { EditorialCursor } from '../components/editorial/EditorialCursor';
import { EditorialHeader } from '../components/editorial/EditorialHeader';
import { TOOLKIT_MODULES } from '../data/modules';

const GROUPS = [
  'Process Hydraulics',
  'Valves & Relief',
  'Mechanical & Hygienic',
  'Batch & Acuan',
] as const;

export function ModulesPage() {
  return (
    <div className="ed-page">
      <EditorialCursor />
      <EditorialHeader />

      <main className="ed-modules-main">
        <section className="ed-container" aria-labelledby="modul-page-title">
          <div className="ed-modules-head">
            <div>
              <span className="ed-kicker">[ INDEKS LENGKAP / 01 - 09 ]</span>
              <h1 id="modul-page-title" className="ed-h2">
                Sembilan Modul Engineering
              </h1>
              <p className="ed-modules-sub">
                Seluruh modul terhubung langsung ke backend FastAPI + CoolProp dengan dukungan
                satuan SI dan US Customary.
              </p>
            </div>
            <Link to="/app/sizing" className="btn btn-primary">
              Buka Pipe Sizing
            </Link>
          </div>

          <div className="ed-modules-groups">
            {GROUPS.map((groupName, gIdx) => {
              const items = TOOLKIT_MODULES.filter((m) => m.group === groupName);
              return (
                <section key={groupName} className="ed-group-block" aria-label={groupName}>
                  <div className="ed-group-head">
                    <h2 className="ed-group-title">
                      0{gIdx + 1} / {groupName}
                    </h2>
                    <span className="ed-tag">{items.length} Modul</span>
                  </div>

                  <div className="ed-modules-grid">
                    {items.map((mod) => (
                      <Link
                        key={mod.id}
                        to={mod.path}
                        data-cursor="view"
                        className="ed-module-card"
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
                    ))}
                  </div>
                </section>
              );
            })}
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
            <Link to="/">Beranda</Link>
            <Link to="/app/sizing">Pipe Sizing</Link>
            <Link to="/app/reference">Referensi Standar</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
