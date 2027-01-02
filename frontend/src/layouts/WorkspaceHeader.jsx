import { NavLink } from 'react-router-dom';

const destinations = [
  ['/', 'Overview'],
  ['/explorer', 'Fire Explorer'],
  ['/studio', 'Research Studio'],
  ['/runs', 'Processing Runs'],
  ['/historical', 'Historical Activity'],
  ['/evidence', 'Evidence Inspector'],
];

export function WorkspaceHeader({ theme, onThemeChange, settingsRef, onSettings, onNavigate }) {
  const nextTheme = theme === 'light' ? 'dark' : 'light';

  return (
    <header className="app-header">
      <div className="app-header__inner">
        <NavLink to="/" end className="brand" onClick={onNavigate} aria-label="SANYAM-HX home">
          <span className="brand__mark" aria-hidden="true">✳</span>
          <h1 className="brand__title">SANYAM<span className="brand__suffix">·HX</span></h1>
        </NavLink>
        <nav className="primary-nav" aria-label="Primary navigation">
          {destinations.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === '/'} className="nav-link" onClick={onNavigate}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="app-header__settings">
          <button type="button" className="btn theme-toggle" aria-label={`Switch to ${nextTheme} theme`}
            onClick={() => onThemeChange(nextTheme)}>
            <span aria-hidden="true">◐</span>
          </button>
          <button type="button" className="btn workspace-settings-trigger" aria-haspopup="dialog"
            ref={settingsRef} onClick={onSettings}>
            <span aria-hidden="true">⚙</span> Settings
          </button>
        </div>
      </div>
    </header>
  );
}
