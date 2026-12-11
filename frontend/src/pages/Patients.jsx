import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../api/endpoints.js';
import { useApi, useDebounced } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import PatientForm from '../components/PatientForm.jsx';
import { AsyncBlock, ConfirmDialog, Field, HospitalSelect, Modal, PageHeader, Panel, Select } from '../components/ui.jsx';
import { PriorityBadge, StatusBadge } from '../components/Badges.jsx';
import { fmtDateTime, fmtMinutes } from '../utils/format.js';

const SORTS = [
  { value: 'priority_score', label: 'Priority score' },
  { value: 'waiting_time_minutes', label: 'Waiting time' },
  { value: 'age', label: 'Age' },
  { value: 'full_name', label: 'Name' },
  { value: 'created_at', label: 'Registered' },
];

const INITIAL = {
  search: '', hospital_id: '', priority_level: '', severity: '', status: '', required_bed_type: '',
  is_emergency: '', sort_by: 'priority_score', sort_order: 'desc',
};

export default function Patients() {
  const { options, hospitals } = useAppData();
  const [params, setParams] = useSearchParams();
  // Dashboard links pre-filter this list, e.g. /patients?severity=Severe or ?status=Waiting
  const fromUrl = () => Object.fromEntries(Object.keys(INITIAL).filter((k) => params.get(k)).map((k) => [k, params.get(k)]));
  const [filters, setFilters] = useState(() => ({ ...INITIAL, ...fromUrl() }));
  const paramKey = params.toString();
  useEffect(() => {
    setFilters({ ...INITIAL, ...fromUrl() });
    if (params.get('new') === '1') {
      setEditing(null);
      const next = new URLSearchParams(params); next.delete('new'); setParams(next, { replace: true });
    }
  }, [paramKey]); // eslint-disable-line react-hooks/exhaustive-deps
  const search = useDebounced(filters.search, 300);
  const query = { ...filters, search };
  const { data, loading, error, reload } = useApi(() => api.patients.list(query), [JSON.stringify(query)]);
  // Waiting time goes up with real time on the server, so refresh the list every minute.
  useEffect(() => {
    const timer = setInterval(() => reload({ silent: true }), 60000);
    return () => clearInterval(timer);
  }, [reload]);
  const [editing, setEditing] = useState(undefined); // undefined = closed, null = new
  const [viewing, setViewing] = useState(null);
  const [discharging, setDischarging] = useState(null);
  const { run, busy } = useAction();
  const set = (key) => (value) => setFilters((f) => ({ ...f, [key]: value }));

  const discharge = async () => {
    const res = await run(() => api.patients.discharge(discharging.id),
      `${discharging.full_name} discharged. Bed and reusable equipment returned.`);
    if (res.ok) { setDischarging(null); reload({ silent: true }); }
  };

  const columns = [
    { key: 'full_name', label: 'Patient', render: (p) => (
      <><div className="cell-main">{p.full_name}</div><div className="cell-sub">{p.patient_code} · {p.age} y · {p.gender}</div></>
    ) },
    { key: 'condition', label: 'Condition', render: (p) => (
      <><div>{p.condition}</div><div className="cell-sub">{p.severity}{p.is_emergency ? ' · emergency' : ''}</div></>
    ) },
    { key: 'hospital_name', label: 'Hospital' },
    { key: 'priority', label: 'Priority', render: (p) => <PriorityBadge level={p.priority_level} score={p.priority_score} /> },
    { key: 'wait', label: 'Waiting', className: 'nowrap', render: (p) => fmtMinutes(p.waiting_time_minutes) },
    { key: 'bed', label: 'Bed', className: 'nowrap', render: (p) => (p.bed_number
      ? <span>{p.bed_number}</span>
      : p.required_bed_type === 'None' ? <span className="muted">Not needed</span>
        : p.status === 'Discharged' ? '—' : <span style={{ color: 'var(--high)' }}>Needs {p.required_bed_type}</span>) },
    { key: 'status', label: 'Status', render: (p) => <StatusBadge value={p.status} /> },
    { key: 'actions', label: '', className: 'actions', render: (p) => (
      <>
        <button type="button" className="btn btn-sm btn-ghost" onClick={() => setViewing(p.id)}>View</button>
        <button type="button" className="btn btn-sm btn-ghost" onClick={() => setEditing(p)}>Edit</button>
        {p.status !== 'Discharged' && (
          <button type="button" className="btn btn-sm btn-ghost" onClick={() => setDischarging(p)}>Discharge</button>
        )}
      </>
    ) },
  ];

  return (
    <>
      <PageHeader title="Patients" description="Fictional demo patients, ranked by a transparent priority score. The coloured edge on each row is the triage level.">
        <button type="button" className="btn btn-primary" onClick={() => setEditing(null)}>Register patient</button>
      </PageHeader>

      <div className="filters no-print">
        <Field label="Search"><input className="input" placeholder="Name, code or condition" value={filters.search} onChange={(e) => set('search')(e.target.value)} /></Field>
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={filters.hospital_id} onChange={set('hospital_id')} /></Field>
        <Field label="Priority"><Select value={filters.priority_level} onChange={set('priority_level')} options={options?.priority_levels || []} placeholder="Any" /></Field>
        <Field label="Severity"><Select value={filters.severity} onChange={set('severity')} options={options?.severities || []} placeholder="Any" /></Field>
        <Field label="Status"><Select value={filters.status} onChange={set('status')} options={options?.patient_statuses || []} placeholder="Any" /></Field>
        <Field label="Bed needed"><Select value={filters.required_bed_type} onChange={set('required_bed_type')} options={options?.required_bed_types || []} placeholder="Any" /></Field>
        <Field label="Emergency"><Select value={filters.is_emergency} onChange={set('is_emergency')} options={[{ value: 'true', label: 'Emergency' }, { value: 'false', label: 'Non-emergency' }]} placeholder="Any" /></Field>
        <Field label="Sort by"><Select value={filters.sort_by} onChange={set('sort_by')} options={SORTS} /></Field>
        <Field label="Order"><Select value={filters.sort_order} onChange={set('sort_order')} options={[{ value: 'desc', label: 'Descending' }, { value: 'asc', label: 'Ascending' }]} /></Field>
        <button type="button" className="btn" onClick={() => setFilters(INITIAL)}>Clear filters</button>
      </div>

      <Panel flush title={data ? `${data.length} patient${data.length === 1 ? '' : 's'}` : 'Patients'}>
        <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
          <DataTable columns={columns} rows={data || []} rowClassName={(p) => `triage-${p.priority_level}`}
            emptyText="No patients match these filters." />
        </AsyncBlock>
      </Panel>

      {editing !== undefined && (
        <PatientForm patient={editing} onClose={() => setEditing(undefined)}
          onSaved={() => { setEditing(undefined); reload({ silent: true }); }} />
      )}
      {viewing && <PatientView id={viewing} onClose={() => setViewing(null)} />}
      <ConfirmDialog open={!!discharging} title="Discharge patient" tone="danger" busy={busy} confirmLabel="Discharge"
        message={discharging ? `Discharge ${discharging.full_name} (${discharging.patient_code})? Their bed will be freed and reusable equipment returned to stock.` : ''}
        onConfirm={discharge} onCancel={() => setDischarging(null)} />
    </>
  );
}

function PatientView({ id, onClose }) {
  const { data, loading, error, reload } = useApi(() => api.patients.get(id), [id]);
  return (
    <Modal open title={data ? `${data.full_name} (${data.patient_code})` : 'Patient'} onClose={onClose} width={760}>
      <AsyncBlock loading={loading} error={error} onRetry={reload}>
        {data && (
          <div className="grid-2">
            <div>
              <dl className="details">
                <dt>Hospital</dt><dd>{data.hospital_name}</dd>
                <dt>Age / gender</dt><dd>{data.age} y, {data.gender}</dd>
                <dt>Condition</dt><dd>{data.condition}</dd>
                <dt>Severity</dt><dd>{data.severity}{data.is_emergency ? ', emergency' : ''}</dd>
                <dt>Vitals</dt><dd>SpO₂ {data.spo2 ?? '—'}%, HR {data.heart_rate ?? '—'} bpm</dd>
                <dt>Waiting</dt><dd>{fmtMinutes(data.waiting_time_minutes)}</dd>
                <dt>Bed</dt><dd>{data.bed_number || `None (needs ${data.required_bed_type})`}</dd>
                <dt>Status</dt><dd><StatusBadge value={data.status} /></dd>
                <dt>Admitted</dt><dd>{fmtDateTime(data.admitted_at)}</dd>
                <dt>Discharged</dt><dd>{fmtDateTime(data.discharged_at)}</dd>
              </dl>
              <h3 style={{ margin: '16px 0 6px' }}>Resource requirements</h3>
              {data.requirements.length === 0 ? <p className="muted small">None recorded.</p> : (
                <ul className="reasons">
                  {data.requirements.map((r) => (
                    <li key={r.id}><span style={{ flex: 1 }}>{r.resource_name}</span>
                      <span>{r.quantity_allocated}/{r.quantity_required}</span><StatusBadge value={r.status} /></li>
                  ))}
                </ul>
              )}
              <div className="row" style={{ marginTop: 12 }}>
                <Link className="btn btn-sm" to="/allocation">Allocate resources</Link>
                <Link className="btn btn-sm" to={`/coordination?patient=${data.id}`}>Find capacity elsewhere</Link>
              </div>
            </div>
            <div>
              <div className="score-dial">
                <span className="big">{data.priority_score}</span><span className="muted">/ 100</span>
                <PriorityBadge level={data.priority_level} />
              </div>
              <h3 style={{ margin: '10px 0 4px' }}>Why this priority</h3>
              <ul className="reasons">
                {data.priority_reasons.map((r, i) => (
                  <li key={i}><span className="pts">{r.points ? `+${r.points}` : '!'}</span><span><strong>{r.factor}.</strong> {r.detail}</span></li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </AsyncBlock>
    </Modal>
  );
}
