import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, Kpi, PageHeader, Panel, Tabs } from '../components/ui.jsx';
import { PriorityBadge, StatusBadge, StockBadge } from '../components/Badges.jsx';
import { fmtMinutes } from '../utils/format.js';

export default function HospitalDetail() {
  const { id } = useParams();
  const { data, loading, error, reload } = useApi(() => api.hospitals.overview(id), [id]);
  const [tab, setTab] = useState('patients');

  return (
    <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
      {data && (
        <>
          <PageHeader title={data.hospital.name}
            description={`${data.hospital.hospital_type} hospital · ${data.hospital.address}, ${data.hospital.city} · ${data.hospital.phone}`}>
            <Link to="/hospitals" className="btn">All hospitals</Link>
            <button type="button" className="btn" onClick={() => reload()}>Refresh</button>
          </PageHeader>
          <div className="stack">
            <div className="kpis">
              <Kpi label="Active patients" value={data.capacity.active_patients} note={`${data.capacity.waiting_patients} waiting`} />
              <Kpi label="General beds free" value={data.capacity.general_available} of={data.capacity.general_total}
                note={`${data.capacity.general_utilization}% utilised`} alarm={data.capacity.general_available === 0} />
              <Kpi label="ICU beds free" value={data.capacity.icu_available} of={data.capacity.icu_total}
                note={`${data.capacity.icu_utilization}% utilised`} alarm={data.capacity.icu_available === 0} />
              <Kpi label="Doctors available" value={data.capacity.doctors_available} of={data.capacity.doctors_total} />
              <Kpi label="Nurses available" value={data.capacity.nurses_available} of={data.capacity.nurses_total} />
              <Kpi label="Ambulances available" value={data.capacity.ambulances_available} of={data.capacity.ambulances_total}
                alarm={data.capacity.ambulances_available === 0} />
            </div>
            <Panel flush>
              <div style={{ padding: '4px 16px 0' }}>
                <Tabs active={tab} onChange={setTab} tabs={[
                  { value: 'patients', label: `Patients (${data.patients.length})` },
                  { value: 'beds', label: `Beds (${data.beds.length})` },
                  { value: 'staff', label: `Staff (${data.doctors.length + data.nurses.length})` },
                  { value: 'ambulances', label: `Ambulances (${data.ambulances.length})` },
                  { value: 'resources', label: `Resources (${data.resources.length})` },
                ]} />
              </div>
              {tab === 'patients' && (
                <DataTable rows={data.patients} rowClassName={(p) => `triage-${p.priority_level}`} columns={[
                  { key: 'full_name', label: 'Patient', render: (p) => <><div className="cell-main">{p.full_name}</div><div className="cell-sub">{p.patient_code} · {p.age} y · {p.gender}</div></> },
                  { key: 'condition', label: 'Condition' },
                  { key: 'priority', label: 'Priority', render: (p) => <PriorityBadge level={p.priority_level} score={p.priority_score} /> },
                  { key: 'wait', label: 'Waiting', render: (p) => fmtMinutes(p.waiting_time_minutes) },
                  { key: 'bed', label: 'Bed', render: (p) => p.bed_number || (p.required_bed_type === 'None' ? '—' : `Needs ${p.required_bed_type}`) },
                  { key: 'status', label: 'Status', render: (p) => <StatusBadge value={p.status} /> },
                ]} />
              )}
              {tab === 'beds' && (
                <DataTable rows={data.beds} columns={[
                  { key: 'bed_number', label: 'Bed', sortable: true },
                  { key: 'bed_type', label: 'Type', sortable: true },
                  { key: 'ward', label: 'Ward' },
                  { key: 'status', label: 'Status', sortable: true, render: (b) => <StatusBadge value={b.status} /> },
                  { key: 'patient_name', label: 'Patient', render: (b) => b.patient_name || '—' },
                ]} />
              )}
              {tab === 'staff' && (
                <DataTable rowKey="key" rows={[
                  ...data.doctors.map((d) => ({ ...d, key: `d${d.id}`, role: 'Doctor', area: d.specialization })),
                  ...data.nurses.map((n) => ({ ...n, key: `n${n.id}`, role: 'Nurse', area: n.department })),
                ]} columns={[
                  { key: 'full_name', label: 'Name', sortable: true },
                  { key: 'role', label: 'Role', sortable: true },
                  { key: 'area', label: 'Specialisation / department' },
                  { key: 'shift', label: 'Shift' },
                  { key: 'status', label: 'Status', sortable: true, render: (s) => <StatusBadge value={s.status} /> },
                ]} />
              )}
              {tab === 'ambulances' && (
                <DataTable rows={data.ambulances} columns={[
                  { key: 'vehicle_number', label: 'Vehicle' },
                  { key: 'ambulance_type', label: 'Type' },
                  { key: 'current_location', label: 'Location' },
                  { key: 'status', label: 'Status', render: (a) => <StatusBadge value={a.status} /> },
                ]} />
              )}
              {tab === 'resources' && (
                <DataTable rows={data.resources} columns={[
                  { key: 'name', label: 'Resource' },
                  { key: 'available_quantity', label: 'Available', align: 'right' },
                  { key: 'used_quantity', label: 'In use', align: 'right' },
                  { key: 'total_quantity', label: 'Total', align: 'right' },
                  { key: 'threshold', label: 'Threshold', align: 'right' },
                  { key: 'unit', label: 'Unit' },
                  { key: 'stock_status', label: 'Stock', render: (r) => <StockBadge value={r.stock_status} /> },
                ]} />
              )}
            </Panel>
          </div>
        </>
      )}
    </AsyncBlock>
  );
}
