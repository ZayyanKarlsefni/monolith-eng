import { Link } from 'react-router-dom';
import { usePageTransition } from '../../context/TransitionContext';

export function EditorialHeader() {
  const { isMenuOpen, toggleMenu } = usePageTransition();

  return (
    <header className="ed-header">
      <div className="ed-header-inner">
        <Link to="/" className="ed-logo">
          MONOLITH ENG
        </Link>

        <div className="ed-header-actions">
          <Link to="/app/sizing" className="btn btn-sm btn-primary">
            Open Workspace
          </Link>

          <button
            type="button"
            className="ed-menu-toggle"
            aria-expanded={isMenuOpen}
            aria-controls="ed-nav-drawer"
            onClick={toggleMenu}
          >
            <span className="ed-menu-label">Menu</span>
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
            </svg>
          </button>
        </div>
      </div>
    </header>
  );
}
