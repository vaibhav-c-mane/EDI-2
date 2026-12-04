import { Link } from 'react-router-dom';
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { AsyncBlock, Empty, Kpi, PageHeader, Panel } from '../components/ui.jsx';
import { StatusBadge } from '../components/Badges.jsx';
import { fmtDateTime, shortName } from '../utils/format.js';
import { C, PRIORITY_COLORS } from '../utils/colors.js';

export default function Dashboard() {
  const { data, loading, error, reload } = useApi(() => api.dashboard(), []);

  return (
    <>
      <PageHeader title="Dashboard" description="Live capacity, priority and shortages across all hospitals, read directly from PostgreSQL.">
        <button type="button" className="btn" onClick={() => reload()}>Refresh</button>
      </PageHeader>
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        {data && <DashboardBody data={data} />}
      </AsyncBlock>
    </>
  );
}

function DashboardBody({ data }) {
  const k = data.kpis;
  const beds = data.bed_utilization.map((b) => ({ ...b, name: shortName(b.hospital) }));
  const comparison = data.hospital_comparison.map((h) => ({ ...h, name: shortName(h.hospital) }));
  const resources = data.resource_summary.map((r) => ({ ...r, name: r.resource.replace('Blood Unit ', 'Blood ') }));

  return (
    <div className="stack">
      <div className="kpis">
        <Kpi label="Hospitals" value={k.total_hospitals} />
        <Kpi label="Active patients" value={k.active_patients} note={`${k.waiting_patients} waiting · ${k.total_patients} total`} />
        <Kpi label="Critical / high priority" value={k.critical_patients + k.high_priority_patients}
          note={`${k.critical_patients} critical`} alarm={k.critical_patients > 0} />
        <Kpi label="General beds free" value={k.general_beds_available} of={k.general_beds_total} />
        <Kpi label="ICU beds free" value={k.icu_beds_available} of={k.icu_beds_total} alarm={k.icu_beds_available === 0} />
        <Kpi label="Doctors available" value={k.doctors_available} of={k.doctors_total} />
        <Kpi label="Nurses available" value={k.nurses_available} of={k.nurses_total} />
        <Kpi label="Ambulances available" value={k.ambulances_available} of={k.ambulances_total} />
        <Kpi label="Open alerts" value={k.open_alerts} note={`${k.critical_alerts} critical · ${k.low_stock_resources} low-stock items`}
          alarm={k.critical_alerts > 0} />
      </div>

      <div className="grid-main-side">
        <Panel title="Needs attention now" description="Open shortage alerts, most severe first."
          actions={<Link className="btn btn-sm" to="/alerts">All alerts</Link>} flush>
          {data.recent_alerts.length === 0 ? (
            <Empty>No open alerts. All hospitals are within their thresholds.</Empty>
          ) : data.recent_alerts.map((a) => (
            <div className="alert-item" key={a.id}>
              <span className={`bar ${a.severity}`} />
              <div style={{ flex: 1 }}>
                <div className="row">
                  <strong>{a.title}</strong><StatusBadge value={a.severity} /><StatusBadge value={a.status} />
                </div>
                <div className="small">{a.hospital_name}</div>
                <div className="small muted">{a.message}</div>
              </div>
              <div className="small muted nowrap">{fmtDateTime(a.created_at)}</div>
            </div>
          ))}
        </Panel>

        <Panel title="Patient priority" description="Active patients by triage level.">
          <div className="chart-box">
            <ResponsiveContainer>
              <PieChart>
                <Pie data={data.priority_distribution} dataKey="count" nameKey="level" innerRadius={60} outerRadius={100} paddingAngle={2}>
                  {data.priority_distribution.map((p) => <Cell key={p.level} fill={PRIORITY_COLORS[p.level]} />)}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <div className="grid-2">
        <Panel title="Bed utilisation" description="Occupied and free beds per hospital.">
          <div className="chart-box">
            <ResponsiveContainer>
              <BarChart data={beds} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: C.axis }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: C.axis }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="general_occupied" name="General occupied" stackId="g" fill={C.occupied} />
                <Bar dataKey="general_available" name="General free" stackId="g" fill={C.available} />
                <Bar dataKey="icu_occupied" name="ICU occupied" stackId="i" fill={C.icuOccupied} />
                <Bar dataKey="icu_available" name="ICU free" stackId="i" fill={C.icuAvailable} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Resource utilisation" description="Share of total stock in use, all hospitals combined.">
          <div className="chart-box">
            <ResponsiveContainer>
              <BarChart data={resources} layout="vertical" margin={{ top: 4, right: 16, left: 20, bottom: 0 }}>
                <CartesianGrid stroke={C.grid} horizontal={false} />
                <XAxis type="number" domain={[0, 100]} unit="%" tick={{ fontSize: 12, fill: C.axis }} />
                <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 12, fill: C.axis }} />
                <Tooltip formatter={(v) => `${v}%`} />
                <Bar dataKey="utilization_pct" name="In use">
                  {resources.map((r) => (
                    <Cell key={r.name} fill={r.utilization_pct >= 85 ? C.critical : r.utilization_pct >= 70 ? C.warn : C.primary} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <Panel title="Hospital comparison" description="Current load and free capacity side by side.">
        <div className="chart-box">
          <ResponsiveContainer>
            <BarChart data={comparison} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <XAxis dataKey="name" tick={{ fontSize: 12, fill: C.axis }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: C.axis }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="active_patients" name="Active patients" fill={C.icuOccupied} />
              <Bar dataKey="available_beds" name="Free beds" fill={C.available} />
              <Bar dataKey="available_doctors" name="Doctors free" fill={C.primary} />
              <Bar dataKey="available_nurses" name="Nurses free" fill={C.icuAvailable} />
              <Bar dataKey="available_ambulances" name="Ambulances free" fill={C.warn} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Panel>
    </div>
  );
}
