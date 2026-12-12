import { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import TopNav from './TopNav.jsx';
import { useAppData } from '../context/AppDataContext.jsx';
import { API_BASE } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';

export default function Layout() {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const { backendOk, retry, refreshCounts } = useAppData();
  const { isViewer, user, logout } = useAuth();

  useEffect(() => {
    setOpen(false);
    refreshCounts();
    window.scrollTo(0, 0);
  }, [location.pathname, refreshCounts]);

  return (
    <div className="app">
      <TopNav open={open} onToggle={() => setOpen((o) => !o)} />
      <div className="main">
        <main className="content">
          {backendOk === false && (
            <div className="notice danger" style={{ marginBottom: 16 }}>
              <strong>Backend not reachable.</strong> The app expects the API at {API_BASE}. Start it with{' '}
              <code>uvicorn app.main:app --reload --port 8000</code> inside <code>backend/</code>, then{' '}
              <button type="button" className="btn btn-sm" onClick={retry}>Retry connection</button>
            </div>
          )}
          {isViewer && (
            <div className="demo-banner">
              <span><strong>{user?.username === 'guest' ? 'Demo mode' : 'View-only account'}.</strong> Look around every page freely: the data is live, but changes are turned off.</span>
              {user?.username === 'guest' && <button type="button" className="btn btn-sm" onClick={logout}>Staff log in</button>}
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
