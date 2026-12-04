import { useState } from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, Kpi, Meter, PageHeader, Panel, Select } from '../components/ui.jsx';
import { StatusBadge, StockBadge } from '../components/Badges.jsx';
import { fmtDateTime, shortName } from '../utils/format.js';
import { C, PRIORITY_COLORS } from '../utils/colors.js';

const EXPORTS = [
  ['patients', 'Patients'], ['hospitals', 'Hospitals'], ['beds', 'Beds'], ['resources', 'Resources'],
  ['allocations', 'Allocation history'], ['alerts', 'Alerts'], ['shortages', 'Current shortages'], ['ambulances', 'Ambulances'],
];

export default function Reports() {
  const { data, loading, error, reload } = useApi(() => api.reports.summary(), []);
  return (
    <>
      <PageHeader title="Reports" description={`Generated from live data${data ? ` on ${fmtDateTime(new Date())}` : ''}. Use Print to save as PDF.`}>
        <button type="button" className="btn" onClick={() => reload()}>Refresh</button>
        <button type="button" className="btn btn-primary" onClick={() => window.print()}>Print report</button>
      </PageHeader>
      <Panel title="Export CSV" description="Downloads straight from the backend." className="no-print">
        <div className="row">
          {EXPORTS.map(([key, label]) => <a key={key} className="btn btn-sm" href={api.exportUrl(key)} download>{label}</a>)}
        </div>
      </Panel>
      <div style={{ height: 16 }} />
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        {data && <ReportBody data={data} />}
      </AsyncBlock>
    </>
  );
}

function CountTable({ title, counts }) {
  const rows = Object.entries(counts).map(([k, v]) => ({ id: k, k, v }));
  return (
    <div>
      <h3 style={{ marginBottom: 6 }}>{title}</h3>
      <table className="table"><tbody>
        {rows.map((r) => <tr key={r.id}><td>{r.k}</td><td className="num">{r.v}</td></tr>)}
      </tbody></table>
    </div>
  );
}

function ReportBody({ data }) {
  const s = data.patient_statistics;
  const [resHospital, setResHospital] = useState('');
  const resourceRows = data.resource_utilization
    .map((r, i) => ({ ...r, id: i }))
    .filter((r) => !resHospital || r.hospital === resHospital);
  const beds = data.bed_utilization.map((b) => ({ ...b, name: shortName(b.hospital) }));

  return (
    <div className="stack">
      <Panel title="Patient statistics">
        <div className="kpis" style={{ marginBottom: 16 }}>
          <Kpi label="Total patients" value={s.total} />
          <Kpi label="Active" value={s.active} />
          <Kpi label="Emergency cases (active)" value={s.emergency_cases} />
          <Kpi label="Average waiting" value={`${s.average_waiting_minutes} min`} />
          <Kpi label="Average priority score" value={s.average_priority_score} />
        </div>
        <div className="grid-3">
          <CountTable title="By status" counts={s.by_status} />
          <CountTable title="By severity (active)" counts={s.by_severity} />
          <CountTable title="By age group (active)" counts={s.by_age_group} />
        </div>
      </Panel>

      <div className="grid-2">
        <Panel title="Priority distribution">
          <div className="chart-box">
            <ResponsiveContainer>
              <BarChart data={data.priority_distribution} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                <XAxis dataKey="level" tick={{ fontSize: 12, fill: C.axis }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: C.axis }} />
                <Tooltip />
                <Bar dataKey="count" name="Patients">
                  {data.priority_distribution.map((p) => <Cell key={p.level} fill={PRIORITY_COLORS[p.level]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <Panel title="Bed and ICU utilisation">
          <div className="chart-box">
            <ResponsiveContainer>
              <BarChart data={beds} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: C.axis }} />
                <YAxis unit="%" domain={[0, 100]} tick={{ fontSize: 12, fill: C.axis }} />
                <Tooltip formatter={(v) => `${v}%`} />
                <Legend />
                <Bar dataKey="general_utilization" name="General" fill={C.occupied} />
                <Bar dataKey="icu_utilization" name="ICU" fill={C.icuOccupied} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <Panel title="Hospital comparison" flush>
        <DataTable rowKey="hospital" rows={data.hospital_comparison} columns={[
          { key: 'hospital', label: 'Hospital', sortable: true },
          { key: 'active_patients', label: 'Active patients', align: 'right', sortable: true },
          { key: 'critical_patients', label: 'Critical', align: 'right', sortable: true },
          { key: 'beds_available', label: 'Beds free', align: 'right', sortable: true },
          { key: 'icu_available', label: 'ICU free', align: 'right', sortable: true },
          { key: 'general_utilization', label: 'General util.', align: 'right', sortable: true, render: (h) => `${h.general_utilization}%` },
          { key: 'icu_utilization', label: 'ICU util.', align: 'right', sortable: true, render: (h) => `${h.icu_utilization}%` },
          { key: 'doctors_available', label: 'Doctors free', align: 'right' },
          { key: 'nurses_available', label: 'Nurses free', align: 'right' },
          { key: 'ambulances_available', label: 'Ambulances free', align: 'right' },
        ]} />
      </Panel>

      <Panel title="Bed utilisation detail" flush>
        <DataTable rowKey="hospital" rows={data.bed_utilization} columns={[
          { key: 'hospital', label: 'Hospital' },
          { key: 'general', label: 'General occupied / total', align: 'right', render: (b) => `${b.general_occupied} / ${b.general_total}` },
          { key: 'general_maintenance', label: 'General maint.', align: 'right' },
          { key: 'icu', label: 'ICU occupied / total', align: 'right', render: (b) => `${b.icu_occupied} / ${b.icu_total}` },
          { key: 'icu_maintenance', label: 'ICU maint.', align: 'right' },
          { key: 'icu_utilization', label: 'ICU utilisation', render: (b) => <Meter value={b.icu_utilization} max={100} /> },
        ]} />
      </Panel>

      <Panel title="Resource utilisation" flush actions={(
        <Select className="select inline-select" value={resHospital} onChange={setResHospital} placeholder="All hospitals"
          options={data.hospital_comparison.map((h) => h.hospital)} aria-label="Filter by hospital" />
      )}>
        <DataTable rows={resourceRows} columns={[
          { key: 'hospital', label: 'Hospital', sortable: true },
          { key: 'resource', label: 'Resource', sortable: true },
          { key: 'available', label: 'Available', align: 'right', sortable: true },
          { key: 'used', label: 'In use', align: 'right' },
          { key: 'total', label: 'Total', align: 'right' },
          { key: 'threshold', label: 'Threshold', align: 'right' },
          { key: 'utilization_pct', label: 'Utilisation', align: 'right', sortable: true, render: (r) => `${r.utilization_pct}%` },
          { key: 'status', label: 'Stock', render: (r) => <StockBadge value={r.status} /> },
        ]} />
      </Panel>

      <div className="grid-2">
        <Panel title="Staff availability" flush>
          <DataTable rowKey="hospital" rows={data.staff_availability} columns={[
            { key: 'hospital', label: 'Hospital', render: (h) => shortName(h.hospital) },
            { key: 'd', label: 'Doctors avail. / busy / off', align: 'right', render: (h) => `${h.doctors_available} / ${h.doctors_busy} / ${h.doctors_off_duty}` },
            { key: 'n', label: 'Nurses avail. / busy / off', align: 'right', render: (h) => `${h.nurses_available} / ${h.nurses_busy} / ${h.nurses_off_duty}` },
          ]} />
        </Panel>
        <Panel title="Ambulance availability" flush>
          <DataTable rowKey="hospital" rows={data.ambulance_availability} columns={[
            { key: 'hospital', label: 'Hospital', render: (h) => shortName(h.hospital) },
            { key: 'available', label: 'Available', align: 'right' },
            { key: 'on_trip', label: 'On trip', align: 'right' },
            { key: 'maintenance', label: 'Maintenance', align: 'right' },
          ]} />
        </Panel>
      </div>

      <Panel title={`Current shortages (${data.shortages.length})`} flush>
        <DataTable rowKey="key" rows={data.shortages} emptyText="No shortages detected." columns={[
          { key: 'severity', label: 'Severity', render: (x) => <StatusBadge value={x.severity} /> },
          { key: 'hospital_name', label: 'Hospital' },
          { key: 'title', label: 'Shortage' },
          { key: 'message', label: 'Detail', render: (x) => <span className="small">{x.message}</span> },
        ]} />
      </Panel>

      <Panel title="Allocation history (latest 50)" flush>
        <DataTable rowKey="idx" rows={data.allocation_history.map((h, idx) => ({ ...h, idx }))} emptyText="No allocations yet." columns={[
          { key: 'performed_at', label: 'When', render: (h) => <span className="small nowrap">{fmtDateTime(h.performed_at)}</span> },
          { key: 'kind', label: 'Type' },
          { key: 'action', label: 'Action', render: (h) => <StatusBadge value={h.action} /> },
          { key: 'patient', label: 'Patient' },
          { key: 'item', label: 'Item' },
          { key: 'quantity', label: 'Qty', align: 'right' },
          { key: 'hospital', label: 'Hospital', render: (h) => shortName(h.hospital) },
        ]} />
      </Panel>
    </div>
  );
}
