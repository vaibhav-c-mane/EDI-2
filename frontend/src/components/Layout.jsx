import { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Sidebar from './Sidebar.jsx';
import { useAppData } from '../context/AppDataContext.jsx';
import { API_BASE } from '../api/client.js';

export default function Layout() {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const { backendOk, retry, refreshCounts } = useAppData();

  useEffect(() => {
    setOpen(false);
    refreshCounts();
    window.scrollTo(0, 0);
  }, [location.pathname, refreshCounts]);

  return (
    <div className="app">
      <Sidebar open={open} />
      <div className="main">
        <div className="mobile-bar">
          <button type="button" onClick={() => setOpen((o) => !o)} aria-label="Toggle menu">Menu</button>
          <strong>Healthcare Resource Allocation</strong>
        </div>
        <main className="content">
          {backendOk === false && (
            <div className="notice danger" style={{ marginBottom: 16 }}>
              <strong>Backend not reachable.</strong> The app expects the API at {API_BASE}. Start it with{' '}
              <code>uvicorn app.main:app --reload --port 8000</code> inside <code>backend/</code>, then{' '}
              <button type="button" className="btn btn-sm" onClick={retry}>Retry connection</button>
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
