import { useState } from 'react';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, Empty, Field, HospitalSelect, Modal, PageHeader, Panel, Select } from '../components/ui.jsx';
import { StatusBadge } from '../components/Badges.jsx';
import { fmtDateTime } from '../utils/format.js';

const TYPE_LABEL = {
  ICU_SHORTAGE: 'ICU beds', GENERAL_BED_SHORTAGE: 'General beds', DOCTOR_SHORTAGE: 'Doctors',
  NURSE_SHORTAGE: 'Nurses', AMBULANCE_SHORTAGE: 'Ambulances', RESOURCE_SHORTAGE: 'Resource', MANUAL: 'Manual',
};

export default function Alerts() {
  const { options, hospitals } = useAppData();
  const shortages = useApi(() => api.shortages(), []);
  const [filters, setFilters] = useState({ status: '', severity: '', hospital_id: '', open_only: 'true' });
  const alerts = useApi(() => api.alerts.list(filters), [JSON.stringify(filters)]);
  const { run, busy } = useAction();
  const [resolving, setResolving] = useState(null);
  const [creating, setCreating] = useState(false);
  const set = (key) => (value) => setFilters((f) => ({ ...f, [key]: value }));
  const refresh = () => { shortages.reload({ silent: true }); alerts.reload({ silent: true }); };

  const scan = async () => {
    const res = await run(() => api.alerts.scan(),
      (r) => `Scan complete: ${r.shortages_detected} shortages, ${r.alerts_created} new, ${r.alerts_updated} updated, ${r.alerts_auto_resolved} auto-resolved.`);
    if (res.ok) refresh();
  };
  const acknowledge = async (a) => {
    const res = await run(() => api.alerts.acknowledge(a.id), 'Alert acknowledged.');
    if (res.ok) refresh();
  };

  return (
    <>
      <PageHeader title="Shortages and alerts" description="Shortages are detected from live data after every change. Alerts resolve automatically once the shortage clears.">
        <button type="button" className="btn" onClick={() => setCreating(true)}>Raise manual alert</button>
        <button type="button" className="btn btn-primary" onClick={scan} disabled={busy}>Run shortage scan</button>
      </PageHeader>
      <div className="stack">
        <Panel title="Detected right now" description="Computed on request from beds, staff, ambulances and stock." flush>
          <AsyncBlock loading={shortages.loading && !shortages.data} error={shortages.error} onRetry={shortages.reload}>
            {shortages.data?.length === 0 ? <Empty>No shortages detected.</Empty> : (shortages.data || []).map((s) => (
              <div className="alert-item" key={s.key}>
                <span className={`bar ${s.severity}`} />
                <div style={{ flex: 1 }}>
                  <div className="row"><strong>{s.title}</strong><StatusBadge value={s.severity} /><span className="badge badge-muted">{TYPE_LABEL[s.shortage_type]}</span></div>
                  <div className="small">{s.hospital_name}</div>
                  <div className="small muted">{s.message}</div>
                </div>
              </div>
            ))}
          </AsyncBlock>
        </Panel>

        <Panel title="Alert log" flush>
          <div className="filters" style={{ padding: '12px 16px 0' }}>
            <Field label="Show"><Select value={filters.open_only} onChange={set('open_only')} options={[{ value: 'true', label: 'Open alerts' }, { value: '', label: 'All alerts' }]} /></Field>
            <Field label="Status"><Select value={filters.status} onChange={set('status')} options={options?.alert_statuses || []} placeholder="Any" /></Field>
            <Field label="Severity"><Select value={filters.severity} onChange={set('severity')} options={options?.alert_severities || []} placeholder="Any" /></Field>
            <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={filters.hospital_id} onChange={set('hospital_id')} /></Field>
          </div>
          <AsyncBlock loading={alerts.loading && !alerts.data} error={alerts.error} onRetry={alerts.reload}>
            <DataTable rows={alerts.data || []} emptyText="No alerts match these filters." columns={[
              { key: 'severity', label: 'Severity', render: (a) => <StatusBadge value={a.severity} /> },
              { key: 'title', label: 'Alert', render: (a) => <><div className="cell-main">{a.title}</div><div className="cell-sub">{a.message}</div></> },
              { key: 'hospital_name', label: 'Hospital' },
              { key: 'source', label: 'Source', render: (a) => (a.source === 'AUTO' ? 'Automatic' : 'Manual') },
              { key: 'status', label: 'Status', render: (a) => (
                <><StatusBadge value={a.status} />{a.resolution_note && <div className="cell-sub">{a.resolution_note}</div>}</>
              ) },
              { key: 'created_at', label: 'Raised', render: (a) => <span className="small nowrap">{fmtDateTime(a.created_at)}</span> },
              { key: 'actions', label: '', className: 'actions', render: (a) => (a.status === 'Resolved' ? null : (
                <>
                  {a.status === 'Active' && <button type="button" className="btn btn-sm btn-ghost" disabled={busy} onClick={() => acknowledge(a)}>Acknowledge</button>}
                  <button type="button" className="btn btn-sm btn-ghost" onClick={() => setResolving(a)}>Resolve</button>
                </>
              )) },
            ]} />
          </AsyncBlock>
        </Panel>
      </div>
      {resolving && <ResolveAlert alert={resolving} onClose={() => setResolving(null)} onSaved={() => { setResolving(null); refresh(); }} />}
      {creating && <ManualAlert onClose={() => setCreating(false)} onSaved={() => { setCreating(false); refresh(); }} />}
    </>
  );
}

function ResolveAlert({ alert, onClose, onSaved }) {
  const { run, busy } = useAction();
  const [note, setNote] = useState('');
  const [error, setError] = useState(null);
  const submit = async () => {
    const res = await run(() => api.alerts.resolve(alert.id, note || null), 'Alert resolved.');
    if (res.ok) onSaved(); else setError(res.error);
  };
  return (
    <Modal open title="Resolve alert" onClose={onClose} width={500} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="button" className="btn btn-primary" onClick={submit} disabled={busy}>Resolve alert</button>
      </>
    )}>
      {error && <div className="notice warn modal-error">{error}</div>}
      <p style={{ marginBottom: 10 }}><strong>{alert.title}</strong> at {alert.hospital_name}</p>
      {alert.source === 'AUTO' && <p className="small muted" style={{ marginBottom: 10 }}>Automatic alerts can only be resolved once the shortage is gone from the data.</p>}
      <Field label="Resolution note (optional)"><textarea className="textarea" maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
    </Modal>
  );
}

function ManualAlert({ onClose, onSaved }) {
  const { hospitals, options } = useAppData();
  const { run, busy } = useAction();
  const [error, setError] = useState(null);
  const [form, setForm] = useState({ hospital_id: '', severity: 'Warning', title: '', message: '' });
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));
  const submit = async (e) => {
    e.preventDefault();
    const res = await run(() => api.alerts.create({ ...form, hospital_id: Number(form.hospital_id) }), 'Alert raised.');
    if (res.ok) onSaved(); else setError(res.error);
  };
  return (
    <Modal open title="Raise manual alert" onClose={onClose} width={520} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="alert-form" className="btn btn-primary" disabled={busy}>Raise alert</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <form id="alert-form" className="form-grid" onSubmit={submit}>
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={form.hospital_id} onChange={set('hospital_id')} placeholder="Select hospital" required /></Field>
        <Field label="Severity"><Select value={form.severity} onChange={set('severity')} options={options?.alert_severities || []} /></Field>
        <Field label="Title" className="span-2"><input className="input" required minLength={3} maxLength={150} value={form.title} onChange={(e) => set('title')(e.target.value)} /></Field>
        <Field label="Message" className="span-2"><textarea className="textarea" required minLength={3} maxLength={2000} value={form.message} onChange={(e) => set('message')(e.target.value)} /></Field>
      </form>
    </Modal>
  );
}
