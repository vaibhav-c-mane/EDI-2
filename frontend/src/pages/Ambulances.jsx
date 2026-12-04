import { useState } from 'react';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, ConfirmDialog, Field, HospitalSelect, Modal, PageHeader, Panel, Select } from '../components/ui.jsx';
import { StatusBadge } from '../components/Badges.jsx';
import { fmtDateTime } from '../utils/format.js';

const EMPTY = { vehicle_number: '', hospital_id: '', ambulance_type: 'BLS', current_location: '', status: 'Available', driver_name: '', driver_phone: '' };

export default function Ambulances() {
  const { options, hospitals } = useAppData();
  const [filters, setFilters] = useState({ hospital_id: '', status: '', ambulance_type: '' });
  const { data, loading, error, reload } = useApi(() => api.ambulances.list(filters), [JSON.stringify(filters)]);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const { run, busy } = useAction();
  const set = (key) => (value) => setFilters((f) => ({ ...f, [key]: value }));

  const changeStatus = async (a, status) => {
    const res = await run(() => api.ambulances.setStatus(a.id, { status }), `${a.vehicle_number} is now ${status.toLowerCase()}.`);
    if (res.ok) reload({ silent: true });
  };
  const remove = async () => {
    const res = await run(() => api.ambulances.remove(deleting.id), `${deleting.vehicle_number} removed.`);
    if (res.ok) { setDeleting(null); reload({ silent: true }); }
  };

  const available = (data || []).filter((a) => a.status === 'Available').length;

  return (
    <>
      <PageHeader title="Ambulances" description="Fleet status per hospital. A hospital with no free ambulance raises an alert automatically.">
        <button type="button" className="btn btn-primary" onClick={() => setEditing(EMPTY)}>Add ambulance</button>
      </PageHeader>
      <div className="filters">
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={filters.hospital_id} onChange={set('hospital_id')} /></Field>
        <Field label="Status"><Select value={filters.status} onChange={set('status')} options={options?.ambulance_statuses || []} placeholder="Any" /></Field>
        <Field label="Type"><Select value={filters.ambulance_type} onChange={set('ambulance_type')} options={options?.ambulance_types || []} placeholder="Any" /></Field>
      </div>
      <Panel flush title={`${data?.length ?? 0} ambulances`} description={`${available} available right now`}>
        <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
          <DataTable rows={data || []} columns={[
            { key: 'vehicle_number', label: 'Vehicle', sortable: true, render: (a) => <span className="cell-main">{a.vehicle_number}</span> },
            { key: 'hospital_name', label: 'Hospital', sortable: true },
            { key: 'ambulance_type', label: 'Type', sortable: true },
            { key: 'current_location', label: 'Location' },
            { key: 'driver_name', label: 'Driver', render: (a) => a.driver_name || '—' },
            { key: 'status', label: 'Status', sortable: true, render: (a) => <StatusBadge value={a.status} /> },
            { key: 'change', label: 'Set status', render: (a) => (
              <Select className="select inline-select" value={a.status} onChange={(v) => changeStatus(a, v)}
                options={options?.ambulance_statuses || []} aria-label={`Status of ${a.vehicle_number}`} disabled={busy} />
            ) },
            { key: 'updated_at', label: 'Updated', render: (a) => <span className="small muted">{fmtDateTime(a.updated_at)}</span> },
            { key: 'actions', label: '', className: 'actions', render: (a) => (
              <>
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => setEditing(a)}>Edit</button>
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => setDeleting(a)}>Remove</button>
              </>
            ) },
          ]} emptyText="No ambulances match these filters." />
        </AsyncBlock>
      </Panel>
      {editing && <AmbulanceForm ambulance={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload({ silent: true }); }} />}
      <ConfirmDialog open={!!deleting} tone="danger" title="Remove ambulance" confirmLabel="Remove" busy={busy}
        message={deleting ? `Remove ${deleting.vehicle_number} from the fleet?` : ''} onConfirm={remove} onCancel={() => setDeleting(null)} />
    </>
  );
}

function AmbulanceForm({ ambulance, onClose, onSaved }) {
  const isNew = !ambulance.id;
  const { options, hospitals } = useAppData();
  const { run, busy } = useAction();
  const [error, setError] = useState(null);
  const [form, setForm] = useState({ ...EMPTY, ...ambulance, hospital_id: String(ambulance.hospital_id || ''),
    driver_name: ambulance.driver_name || '', driver_phone: ambulance.driver_phone || '' });
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (e) => {
    e.preventDefault();
    const payload = {
      vehicle_number: form.vehicle_number.trim(), hospital_id: Number(form.hospital_id), ambulance_type: form.ambulance_type,
      current_location: form.current_location.trim(), status: form.status,
      driver_name: form.driver_name.trim() || null, driver_phone: form.driver_phone.trim() || null,
    };
    const res = await run(() => (isNew ? api.ambulances.create(payload) : api.ambulances.update(ambulance.id, payload)),
      isNew ? 'Ambulance added.' : 'Changes saved.');
    if (res.ok) onSaved(); else setError(res.error);
  };

  return (
    <Modal open title={isNew ? 'Add ambulance' : `Edit ${ambulance.vehicle_number}`} onClose={onClose} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="amb-form" className="btn btn-primary" disabled={busy}>{isNew ? 'Add ambulance' : 'Save changes'}</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <form id="amb-form" className="form-grid" onSubmit={submit}>
        <Field label="Vehicle number"><input className="input" required minLength={3} maxLength={20} value={form.vehicle_number} onChange={(e) => set('vehicle_number')(e.target.value)} /></Field>
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={form.hospital_id} onChange={set('hospital_id')} placeholder="Select hospital" required /></Field>
        <Field label="Type"><Select value={form.ambulance_type} onChange={set('ambulance_type')} options={options?.ambulance_types || []} /></Field>
        <Field label="Status"><Select value={form.status} onChange={set('status')} options={options?.ambulance_statuses || []} /></Field>
        <Field label="Current location" className="span-2"><input className="input" required minLength={2} maxLength={150} value={form.current_location} onChange={(e) => set('current_location')(e.target.value)} /></Field>
        <Field label="Driver name"><input className="input" maxLength={120} value={form.driver_name} onChange={(e) => set('driver_name')(e.target.value)} /></Field>
        <Field label="Driver phone"><input className="input" maxLength={20} value={form.driver_phone} onChange={(e) => set('driver_phone')(e.target.value)} /></Field>
      </form>
    </Modal>
  );
}
