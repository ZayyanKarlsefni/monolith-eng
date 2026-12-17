import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { TOOLKIT_MODULES } from '../data/modules';
import { MetaProvider, useMeta } from '../context/MetaContext';
import { NoticeBox } from '../components/ui/NoticeBox';

const GROUPS = [
  'Process Hydraulics',
  'Valves & Relief',
  'Mechanical & Hygienic',
  'Batch & Acuan',
] as const;

function WorkspaceInner() {
  const { loading, error, reload } = useMeta();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const mobileMenuBtnRef = useRef<HTMLButtonElement>(null);
  const location = useLocation();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMobileOpen(false);
        mobileMenuBtnRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileOpen]);

  return (
    <div className={`ws-shell ${collapsed ? 'is-collapsed' : ''}`}>
      <div
        className={`ws-backdrop ${mobileOpen ? 'is-mobile-open' : ''}`}
        onClick={() => setMobileOpen(false)}
        aria-hidden="true"
      />

      <aside
        id="ws-sidebar"
        className={`ws-sidebar ${mobileOpen ? 'is-mobile-open' : ''}`}
        aria-label="Navigasi modul engineering"
      >
        <div className="ws-side-head">
          <Link to="/" className="ws-side-brand" title="Kembali ke Landing Page">
            <span className="nm-brand-square" aria-hidden="true" />
            {!collapsed ? <span>Monolith Eng</span> : null}
          </Link>
          <button
            type="button"
            className="ws-collapse-btn"
            aria-expanded={!collapsed}
            aria-label={collapsed ? 'Perluas sidebar modul' : 'Ciutkan sidebar modul'}
            onClick={() => setCollapsed((v) => !v)}
          >
            {collapsed ? '>>' : '<<'}
          </button>
        </div>

        <nav className="ws-nav-groups" aria-label="Daftar modul">
          {GROUPS.map((groupName) => {
            const items = TOOLKIT_MODULES.filter((m) => m.group === groupName);
            return (
              <div key={groupName}>
                {!collapsed ? <div className="ws-group-title">{groupName}</div> : null}
                <ul className="ws-nav-list">
                  {items.map((mod) => (
                    <li key={mod.id}>
                      <NavLink
                        to={mod.path}
                        title={mod.title}
                        className={({ isActive }) =>
                          `ws-nav-link ${isActive ? 'is-current' : ''}`
                        }
                      >
                        <span className="ws-nav-link-left">
                          <span className="ws-nav-code" aria-hidden="true">
                            {mod.code}
                          </span>
                          {!collapsed ? <span>{mod.title}</span> : null}
                        </span>
                        {!collapsed && !mod.activeInPhase1 ? (
                          <span className="ws-nav-phase">F2</span>
                        ) : null}
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </nav>

        <div className="ws-side-foot" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <Link to="/modul" className="btn btn-surface btn-sm" style={{ width: '100%' }}>
            {collapsed ? 'Mod' : 'Indeks Modul'}
          </Link>
          <Link to="/" className="btn btn-surface btn-sm" style={{ width: '100%' }}>
            {collapsed ? 'Home' : 'Halaman Utama'}
          </Link>
        </div>
      </aside>

      <div className="ws-content-wrap">
        <header className="ws-mobile-bar no-print">
          <Link to="/" className="nm-brand">
            <span className="nm-brand-square" aria-hidden="true" />
            <span>Monolith Eng</span>
          </Link>
          <button
            ref={mobileMenuBtnRef}
            type="button"
            className="btn btn-surface btn-sm"
            aria-expanded={mobileOpen}
            aria-controls="ws-sidebar"
            onClick={() => setMobileOpen((v) => !v)}
          >
            Menu Modul
          </button>
        </header>

        <main className="ws-main">
          {loading ? (
            <div className="lc-panel">
              <p>Memuat katalog fluida, pipa ASME, dan standar service dari server FastAPI...</p>
            </div>
          ) : error ? (
            <div className="lc-panel">
              <NoticeBox variant="err" title="Gagal memuat metadata server">
                {error}
              </NoticeBox>
              <button type="button" className="btn btn-primary" onClick={reload}>
                Coba Muat Ulang
              </button>
            </div>
          ) : (
            <Outlet />
          )}
        </main>

        <footer className="ws-footer no-print">
          Hasil perhitungan alat ini adalah bantuan engineering, bukan pengganti verifikasi oleh
          engineer yang kompeten dan piping specification proyek.
        </footer>
      </div>
    </div>
  );
}

export function WorkspaceLayout() {
  return (
    <MetaProvider>
      <WorkspaceInner />
    </MetaProvider>
  );
}
