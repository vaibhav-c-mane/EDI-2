import { NavLink } from 'react-router-dom';
import {
  Ambulance, BarChart3, BedDouble, Bell, Building2, ClipboardList, LayoutDashboard, Package,
  FlaskConical, Share2, Stethoscope, TrendingUp, Users,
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
      { to: '/allocation', label: 'Resource allocation', icon: ClipboardList },
      { to: '/coordination', label: 'Hospital coordination', icon: Share2 },
    ],
  },
  {
    label: 'Capacity',
    items: [
      { to: '/hospitals', label: 'Hospitals', icon: Building2 },
      { to: '/staff', label: 'Doctors & nurses', icon: Stethoscope },
      { to: '/ambulances', label: 'Ambulances', icon: Ambulance },
      { to: '/resources', label: 'Medical resources', icon: Package },
    ],
  },
  {
    label: 'Monitoring',
    items: [
      { to: '/alerts', label: 'Shortages & alerts', icon: Bell, badge: 'alerts' },
      { to: '/reports', label: 'Reports', icon: BarChart3 },
    ],
  },
  {
    label: 'Forecasting & research',
    items: [
      { to: '/prediction', label: 'Demand forecast', icon: TrendingUp },
      { to: '/research', label: 'Research results', icon: FlaskConical },
    ],
  },
];

export default function Sidebar({ open }) {
  const { alertCounts, backendOk } = useAppData();
  const { user, logout } = useAuth();
  return (
    <aside className={`sidebar ${open ? 'open' : ''}`}>
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">
          <svg width="18" height="18" viewBox="0 0 18 18"><path d="M6.5 1h5v5.5H17v5h-5.5V17h-5v-5.5H1v-5h5.5z" fill="#fff" /></svg>
        </div>
        <div>
          <div className="brand-title">Resource Allocation</div>
          <div className="brand-sub">Multi-hospital admin</div>
        </div>
      </div>
      <nav aria-label="Main">
        {GROUPS.map((group) => (
          <div className="nav-group" key={group.label}>
            <div className="nav-group-label">{group.label}</div>
            {group.items.map(({ to, label, icon: Icon, end, badge }) => (
              <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <Icon size={17} strokeWidth={1.8} aria-hidden="true" />
                <span>{label}</span>
                {badge === 'alerts' && alertCounts?.total > 0 && (
                  <span className="nav-count" title={`${alertCounts.total} open alerts`}>{alertCounts.total}</span>
                )}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-foot" style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <span className="small">{user?.username} ({user?.role})</span>
        <button type="button" className="btn btn-sm" onClick={logout}>Log out</button>
      </div>
      <div className="sidebar-foot">
        <span className={`status-dot ${backendOk ? 'ok' : backendOk === false ? 'down' : ''}`} />
        {backendOk ? 'Connected to PostgreSQL' : backendOk === false ? 'Backend offline' : 'Connecting…'}
      </div>
    </aside>
  );
}
