import { NavLink } from 'react-router-dom';
import {
  Ambulance, BarChart3, BedDouble, Bell, Building2, ClipboardList, LayoutDashboard, LogOut, Menu, Package,
  FlaskConical, Share2, Stethoscope, TrendingUp, Users, X,
} from 'lucide-react';
import { useAppData } from '../context/AppDataContext.jsx';
import { useAuth } from '../context/AuthContext.jsx';

const GROUPS = [
  { label: 'Overview', items: [{ to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true }] },
  {
    label: 'Patient flow',
    items: [
      { to: '/patients', label: 'Patients', icon: Users },
      { to: '/beds', label: 'Beds', icon: BedDouble },
      { to: '/allocation', label: 'Allocation', icon: ClipboardList, title: 'Resource allocation' },
      { to: '/coordination', label: 'Coordination', icon: Share2, title: 'Hospital coordination' },
    ],
  },
  {
    label: 'Capacity',
    items: [
      { to: '/hospitals', label: 'Hospitals', icon: Building2 },
      { to: '/staff', label: 'Staff', icon: Stethoscope, title: 'Doctors & nurses' },
      { to: '/ambulances', label: 'Ambulances', icon: Ambulance },
      { to: '/resources', label: 'Resources', icon: Package, title: 'Medical resources' },
    ],
  },
  {
    label: 'Monitoring',
    items: [
      { to: '/alerts', label: 'Alerts', icon: Bell, badge: 'alerts', title: 'Shortages & alerts' },
      { to: '/reports', label: 'Reports', icon: BarChart3 },
    ],
  },
  {
    label: 'Forecasting & research',
    items: [
      { to: '/prediction', label: 'Forecast', icon: TrendingUp, title: 'Demand forecast' },
      { to: '/research', label: 'Research', icon: FlaskConical, title: 'Research results' },
    ],
  },
];

export default function TopNav({ open, onToggle }) {
  const { alertCounts, backendOk } = useAppData();
  const { user, logout } = useAuth();
  return (
    <header className={`topbar ${open ? 'open' : ''}`}>
      <div className="topbar-row">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 18 18"><path d="M6.5 1h5v5.5H17v5h-5.5V17h-5v-5.5H1v-5h5.5z" fill="currentColor" /></svg>
          </div>
          <div>
            <div className="brand-title">Resource Allocation</div>
            <div className="brand-sub">Multi-hospital admin</div>
          </div>
        </div>
        <div className="spacer" />
        <div className="topbar-status" title={backendOk ? 'Connected to PostgreSQL' : backendOk === false ? 'Backend offline' : 'Connecting…'}>
          <span className={`status-dot ${backendOk ? 'ok' : backendOk === false ? 'down' : ''}`} />
          <span className="topbar-status-text">{backendOk ? 'Connected' : backendOk === false ? 'Backend offline' : 'Connecting…'}</span>
        </div>
        <span className="topbar-user">{user?.username} <span className="topbar-role">{user?.role}</span></span>
        <button type="button" className="topbar-btn" onClick={logout}>
          <LogOut size={15} aria-hidden="true" /><span>Log out</span>
        </button>
        <button type="button" className="topbar-btn menu-toggle" onClick={onToggle} aria-expanded={open} aria-controls="main-nav" aria-label="Toggle menu">
          {open ? <X size={18} aria-hidden="true" /> : <Menu size={18} aria-hidden="true" />}
        </button>
      </div>
      <nav id="main-nav" className="topnav" aria-label="Main">
        {GROUPS.map((group) => (
          <div className="nav-group" key={group.label} role="group" aria-label={group.label}>
            <span className="nav-group-label">{group.label}</span>
            {group.items.map(({ to, label, icon: Icon, end, badge, title }) => (
              <NavLink key={to} to={to} end={end} title={title} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <Icon size={16} strokeWidth={1.8} aria-hidden="true" />
                <span>{label}</span>
                {badge === 'alerts' && alertCounts?.total > 0 && (
                  <span className="nav-count" title={`${alertCounts.total} open alerts`}>{alertCounts.total}</span>
                )}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
    </header>
  );
}
