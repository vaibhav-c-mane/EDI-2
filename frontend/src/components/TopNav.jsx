import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import {
  Ambulance, BarChart3, BedDouble, Bell, Building2, ChevronDown, ClipboardList, FlaskConical, LayoutDashboard,
  KeyRound, LogOut, Menu, Package, UserCog, RefreshCw, ScanSearch, Settings, Share2, Stethoscope, TrendingUp, Users, X,
} from 'lucide-react';
import { useAppData } from '../context/AppDataContext.jsx';
import { useAuth } from '../context/AuthContext.jsx';
import { api } from '../api/endpoints.js';
import { useAction } from '../hooks/useAction.js';
import Logo from './Logo.jsx';
import ChangePassword from './ChangePassword.jsx';

/* Every route of the app, grouped. Primary items are pills in the top bar; the rest live in
   the "Analytics" and "More" menus on desktop and in the drawer on tablet / mobile. */
const ITEMS = {
  dashboard: { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  patients: { to: '/patients', label: 'Patients', icon: Users, sub: 'Register, prioritise, discharge' },
  beds: { to: '/beds', label: 'Beds', icon: BedDouble, sub: 'Bed board and allocation' },
  staff: { to: '/staff', label: 'Doctors', long: '& nurses', icon: Stethoscope, sub: 'Doctors and nurses on duty' },
  hospitals: { to: '/hospitals', label: 'Hospitals', icon: Building2, sub: 'Network capacity' },
  allocation: { to: '/allocation', label: 'Allocation', icon: ClipboardList, sub: 'Resources per patient (whole-set)' },
  coordination: { to: '/coordination', label: 'Coordination', icon: Share2, sub: 'Transfers & look-ahead' },
  prediction: { to: '/prediction', label: 'Demand forecast', icon: TrendingUp, sub: 'Live 7-day forecast' },
  research: { to: '/research', label: 'Research results', icon: FlaskConical, sub: 'Five research gaps' },
  reports: { to: '/reports', label: 'Reports', icon: BarChart3, sub: 'Summaries and CSV export' },
  ambulances: { to: '/ambulances', label: 'Ambulances', icon: Ambulance, sub: 'Fleet status' },
  resources: { to: '/resources', label: 'Medical resources', icon: Package, sub: 'Stock and restock' },
  alerts: { to: '/alerts', label: 'Shortages & alerts', icon: Bell, sub: 'Open alerts', badge: true },
};
const PRIMARY = ['dashboard', 'patients', 'beds', 'staff', 'hospitals', 'allocation', 'coordination'];
const MENUS = [
  { key: 'analytics', label: 'Analytics', items: ['prediction', 'research', 'reports'] },
  { key: 'more', label: 'More', items: ['ambulances', 'resources', 'alerts'] },
];
const DRAWER = [
  { label: 'Overview', items: ['dashboard', 'alerts'] },
  { label: 'Patient flow', items: ['patients', 'beds', 'allocation', 'coordination'] },
  { label: 'Capacity', items: ['hospitals', 'staff', 'ambulances', 'resources'] },
  { label: 'Analytics', items: ['prediction', 'research', 'reports'] },
];
const isActive = (pathname, item) => (item.end ? pathname === item.to : pathname.startsWith(item.to));

function useOutside(ref, onOutside) {
  useEffect(() => {
    const handler = (e) => { if (ref.current && !ref.current.contains(e.target)) onOutside(); };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [ref, onOutside]);
}

function MenuLink({ id, onClick }) {
  const { alertCounts } = useAppData();
  const item = ITEMS[id];
  const Icon = item.icon;
  return (
    <NavLink to={item.to} end={item.end} onClick={onClick} className={({ isActive: a }) => `menu-item ${a ? 'active' : ''}`}>
      <span className="menu-ico"><Icon size={16} strokeWidth={1.8} aria-hidden="true" /></span>
      <span style={{ flex: 1 }}>{item.label}{item.long ? ` ${item.long}` : ''}{item.sub && <span className="menu-sub">{item.sub}</span>}</span>
      {item.badge && alertCounts?.total > 0 && <span className="nav-count">{alertCounts.total}</span>}
    </NavLink>
  );
}

function Dropdown({ label, trigger, children, align = 'center', active = false, className = 'nav-trigger' }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  const { pathname } = useLocation();
  useOutside(ref, () => setOpen(false));
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') setOpen(false); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);
  return (
    <div className="nav-menu" ref={ref}>
      <button type="button" className={`${className} ${active || open ? 'active' : ''}`} aria-expanded={open}
        aria-haspopup="menu" aria-label={label} onClick={() => setOpen((o) => !o)}>
        {trigger}
      </button>
      {open && <div className={`nav-dropdown ${align === 'right' ? 'right' : ''}`} role="menu">{children(() => setOpen(false))}</div>}
    </div>
  );
}

export default function TopNav({ open, onToggle }) {
  const { alertCounts, backendOk, retry, refreshCounts } = useAppData();
  const { user, logout, isViewer } = useAuth();
  const { pathname } = useLocation();
  const { run, busy } = useAction();
  const alerts = alertCounts?.total || 0;
  const initials = (user?.username || '?').slice(0, 2);
  const [pwOpen, setPwOpen] = useState(false);

  const rescan = async (close) => {
    close();
    const res = await run(() => api.alerts.scan(), 'Shortage scan finished. Alerts are up to date.');
    if (res.ok) refreshCounts();
  };

  return (
    <>
      <ChangePassword open={pwOpen} onClose={() => setPwOpen(false)} />
      <header className="topbar">
        <div className="topbar-row">
          <Link to="/" className="brand" aria-label="HRA home">
            <div className="brand-mark" aria-hidden="true">
              <Logo size={34} />
            </div>
            <div>
              <div className="brand-title">HRA</div>
              <div className="brand-sub">Healthcare Resource Allocation</div>
            </div>
          </Link>

          <nav className="topnav" aria-label="Main">
            {PRIMARY.map((id) => {
              const { to, label, long, end } = ITEMS[id];
              return (
                <NavLink key={to} to={to} end={end} className={({ isActive: a }) => `nav-link ${a ? 'active' : ''}`}>
                  {label}
                </NavLink>
              );
            })}
            {MENUS.map((m) => (
              <Dropdown key={m.key} label={m.label} active={m.items.some((id) => isActive(pathname, ITEMS[id]))}
                trigger={<>{m.label}{m.key === 'more' && alerts > 0 && <span className="nav-count">{alerts}</span>}<ChevronDown size={14} aria-hidden="true" /></>}>
                {(close) => m.items.map((id) => <MenuLink key={id} id={id} onClick={close} />)}
              </Dropdown>
            ))}
          </nav>

          <div className="topbar-actions">
            <Link to="/alerts" className={`round-btn ${pathname.startsWith('/alerts') ? 'active' : ''}`}
              aria-label={`Alerts, ${alerts} open`} title={`${alerts} open alerts`}>
              <Bell size={17} strokeWidth={1.8} />
              {alerts > 0 && <span className="dot">{alerts}</span>}
            </Link>
            <div className="hide-sm">
              <Dropdown label="Settings" align="right" className="round-btn" trigger={<Settings size={17} strokeWidth={1.8} />}>
                {(close) => (
                  <>
                    <div className="menu-head">System</div>
                    <div className="menu-item" style={{ cursor: 'default' }}>
                      <span className={`status-dot ${backendOk ? 'ok' : backendOk === false ? 'down' : ''}`} />
                      <span>{backendOk ? 'Connected to PostgreSQL' : backendOk === false ? 'Backend offline' : 'Connecting…'}</span>
                    </div>
                    <button type="button" className="menu-item" onClick={() => { close(); retry(); }}>
                      <span className="menu-ico"><RefreshCw size={15} /></span>Reload shared data
                    </button>
                    {!isViewer && (
                      <button type="button" className="menu-item" disabled={busy} onClick={() => rescan(close)}>
                        <span className="menu-ico"><ScanSearch size={15} /></span>Run shortage scan
                      </button>
                    )}
                    <Link to="/reports" className="menu-item" onClick={close}>
                      <span className="menu-ico"><BarChart3 size={15} /></span>Reports & CSV export
                    </Link>
                  </>
                )}
              </Dropdown>
            </div>
            <Dropdown label="Account" align="right" className="avatar" trigger={<span>{initials}</span>}>
              {(close) => (
                <>
                  <div className="menu-item" style={{ cursor: 'default' }}>
                    <span className="menu-ico" style={{ background: 'var(--ink)', color: '#fff', textTransform: 'uppercase', fontSize: '0.75rem', fontWeight: 600 }}>{initials}</span>
                    <span>{user?.username}<span className="menu-sub">Role: {user?.role}</span></span>
                  </div>
                  <div className="menu-sep" />
                  {!isViewer && (
                    <button type="button" className="menu-item" onClick={() => { close(); setPwOpen(true); }}>
                      <span className="menu-ico"><KeyRound size={15} /></span>Change password
                    </button>
                  )}
                  {user?.role === 'admin' && (
                    <Link to="/users" className="menu-item" onClick={close}>
                      <span className="menu-ico"><UserCog size={15} /></span>Users
                    </Link>
                  )}
                  <div className="menu-sep" />
                  <button type="button" className="menu-item" onClick={logout}>
                    <span className="menu-ico"><LogOut size={15} /></span>Log out
                  </button>
                </>
              )}
            </Dropdown>
            <button type="button" className="round-btn menu-toggle" onClick={onToggle} aria-expanded={open} aria-controls="drawer-nav" aria-label="Open menu">
              <Menu size={18} />
            </button>
          </div>
        </div>
      </header>

      {open && (
        <>
          <div className="drawer-backdrop" onClick={onToggle} />
          <nav id="drawer-nav" className="drawer" aria-label="All pages">
            <div className="drawer-head">
              <div className="row">
                <span className={`status-dot ${backendOk ? 'ok' : backendOk === false ? 'down' : ''}`} />
                <span className="small muted">{backendOk ? 'Connected' : backendOk === false ? 'Backend offline' : 'Connecting…'}</span>
              </div>
              <button type="button" className="round-btn" onClick={onToggle} aria-label="Close menu"><X size={18} /></button>
            </div>
            {DRAWER.map((g) => (
              <div key={g.label} role="group" aria-label={g.label}>
                <div className="menu-head">{g.label}</div>
                {g.items.map((id) => <MenuLink key={id} id={id} />)}
              </div>
            ))}
            <div className="menu-sep" />
            {!isViewer && (
              <>
                <button type="button" className="menu-item" disabled={busy} onClick={() => rescan(() => {})}>
                  <span className="menu-ico"><ScanSearch size={15} /></span>Run shortage scan
                </button>
                <button type="button" className="menu-item" onClick={() => { onToggle(); setPwOpen(true); }}>
                  <span className="menu-ico"><KeyRound size={15} /></span>Change password
                </button>
              </>
            )}
            {user?.role === 'admin' && (
              <Link to="/users" className="menu-item" onClick={onToggle}>
                <span className="menu-ico"><UserCog size={15} /></span>Users
              </Link>
            )}
            <button type="button" className="menu-item" onClick={logout}>
              <span className="menu-ico"><LogOut size={15} /></span>Log out ({user?.username})
            </button>
          </nav>
        </>
      )}

      <nav className="tabbar" aria-label="Quick">
        {[ITEMS.dashboard, ITEMS.patients, ITEMS.beds, ITEMS.alerts].map((item) => {
          const Icon = item.icon;
          return (
            <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive: a }) => (a ? 'active' : '')}>
              <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
              {item.to === '/alerts' ? 'Alerts' : item.label}
              {item.badge && alerts > 0 && <span className="nav-count">{alerts}</span>}
            </NavLink>
          );
        })}
        <button type="button" onClick={onToggle} aria-label="All pages"><Menu size={18} aria-hidden="true" />More</button>
      </nav>
    </>
  );
}
