import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { TOOLKIT_MODULES } from '../data/modules';
import { MetaProvider, useMeta } from '../context/MetaContext';
import { NoticeBox } from '../components/ui/NoticeBox';

const GROUPS = [
  'Process Hydraulics',
  'Valves & Relief',
  'Mechanical & Hygienic',
  'Batch & Reference',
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
        aria-label="Engineering module navigation"
      >
        <div className="ws-side-head">
          <Link to="/" className="ed-ws-brand" title="Back to Landing Page">
            {collapsed ? 'ME' : 'MONOLITH ENG'}
          </Link>
          <button
            type="button"
            className="ws-collapse-btn"
            aria-expanded={!collapsed}
            aria-label={collapsed ? 'Expand module sidebar' : 'Collapse module sidebar'}
            onClick={() => setCollapsed((v) => !v)}
          >
            {collapsed ? '>>' : '<<'}
          </button>
        </div>

        <nav className="ws-nav-groups" aria-label="Module list">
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
            {collapsed ? 'Mod' : 'Module Index'}
          </Link>
          <Link to="/" className="btn btn-surface btn-sm" style={{ width: '100%' }}>
            {collapsed ? 'Home' : 'Main Page'}
          </Link>
        </div>
      </aside>

      <div className="ws-content-wrap">
        <header className="ws-mobile-bar no-print">
          <Link to="/" className="ed-ws-brand">
            MONOLITH ENG
          </Link>
          <button
            ref={mobileMenuBtnRef}
            type="button"
            className="btn btn-surface btn-sm"
            aria-expanded={mobileOpen}
            aria-controls="ws-sidebar"
            onClick={() => setMobileOpen((v) => !v)}
          >
            Modules
          </button>
        </header>

        <main className="ws-main">
          {loading ? (
            <div className="lc-panel">
              <p>Loading fluid catalog, ASME pipe tables, and service limits from FastAPI...</p>
            </div>
          ) : error ? (
            <div className="lc-panel">
              <NoticeBox variant="err" title="Failed to load server metadata">
                {error}
              </NoticeBox>
              <button type="button" className="btn btn-primary" onClick={reload}>
                Retry
              </button>
            </div>
          ) : (
            <Outlet />
          )}
        </main>

        <footer className="ws-footer no-print">
          Calculation results are an engineering aid and do not substitute for verification by a
          qualified engineer or project piping specifications.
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
