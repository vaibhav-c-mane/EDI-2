import { useState } from 'react';
import { api } from '../api/endpoints.js';
import { useApi, useDebounced } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, ConfirmDialog, Field, HospitalSelect, Modal, PageHeader, Panel, Select, Tabs } from '../components/ui.jsx';
import { StatusBadge } from '../components/Badges.jsx';

const CONFIG = {
  doctors: { api: api.doctors, singular: 'doctor', areaKey: 'specialization', areaLabel: 'Specialisation' },
  nurses: { api: api.nurses, singular: 'nurse', areaKey: 'department', areaLabel: 'Department' },
};

export default function Staff() {
  const [tab, setTab] = useState('doctors');
  return (
    <>
      <PageHeader title="Doctors and nurses" description="Availability feeds shortage detection: changing a status updates alerts immediately." />
      <Tabs active={tab} onChange={setTab} tabs={[{ value: 'doctors', label: 'Doctors' }, { value: 'nurses', label: 'Nurses' }]} />
      <StaffList key={tab} kind={tab} />
    </>
  );
}

function StaffList({ kind }) {
  const cfg = CONFIG[kind];
  const { options, hospitals } = useAppData();
  const [filters, setFilters] = useState({ hospital_id: '', status: '', search: '' });
  const search = useDebounced(filters.search);
  const query = { ...filters, search };
  const { data, loading, error, reload } = useApi(() => cfg.api.list(query), [kind, JSON.stringify(query)]);
  const [editing, setEditing] = useState(undefined);
  const [deleting, setDeleting] = useState(null);
  const { run, busy } = useAction();
  const set = (key) => (value) => setFilters((f) => ({ ...f, [key]: value }));

  const changeStatus = async (person, status) => {
    const res = await run(() => cfg.api.setStatus(person.id, status), `${person.full_name} is now ${status.toLowerCase()}.`);
    if (res.ok) reload({ silent: true });
  };
  const remove = async () => {
    const res = await run(() => cfg.api.remove(deleting.id), `${deleting.full_name} removed.`);
    if (res.ok) { setDeleting(null); reload({ silent: true }); }
  };

  const counts = (data || []).reduce((acc, p) => ({ ...acc, [p.status]: (acc[p.status] || 0) + 1 }), {});

  const columns = [
    { key: 'full_name', label: 'Name', sortable: true, render: (p) => <><div className="cell-main">{p.full_name}</div><div className="cell-sub">{p.phone || ''}</div></> },
    { key: 'hospital_name', label: 'Hospital', sortable: true },
    { key: cfg.areaKey, label: cfg.areaLabel, sortable: true },
    ...(kind === 'doctors' ? [{ key: 'years_experience', label: 'Experience', align: 'right', sortable: true, render: (p) => `${p.years_experience} y` }] : []),
    { key: 'shift', label: 'Shift', sortable: true },
    { key: 'status', label: 'Status', sortable: true, render: (p) => <StatusBadge value={p.status} /> },
    { key: 'change', label: 'Set status', render: (p) => (
      <Select className="select inline-select" value={p.status} onChange={(v) => changeStatus(p, v)}
        options={options?.staff_statuses || []} aria-label={`Status of ${p.full_name}`} disabled={busy} />
    ) },
    { key: 'actions', label: '', className: 'actions', render: (p) => (
      <>
        <button type="button" className="btn btn-sm btn-ghost" onClick={() => setEditing(p)}>Edit</button>
        <button type="button" className="btn btn-sm btn-ghost" onClick={() => setDeleting(p)}>Remove</button>
      </>
    ) },
  ];

  return (
    <>
      <div className="filters">
        <Field label="Search"><input className="input" placeholder={`Name or ${cfg.areaLabel.toLowerCase()}`} value={filters.search} onChange={(e) => set('search')(e.target.value)} /></Field>
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={filters.hospital_id} onChange={set('hospital_id')} /></Field>
        <Field label="Status"><Select value={filters.status} onChange={set('status')} options={options?.staff_statuses || []} placeholder="Any" /></Field>
        <div className="spacer" />
        <button type="button" className="btn btn-primary" onClick={() => setEditing(null)}>Add {cfg.singular}</button>
      </div>
      <Panel flush title={`${data?.length ?? 0} ${kind}`}
        description={`${counts.Available || 0} available, ${counts.Busy || 0} busy, ${counts['Off-Duty'] || 0} off duty`}>
        <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
          <DataTable columns={columns} rows={data || []} emptyText={`No ${kind} match these filters.`} />
        </AsyncBlock>
      </Panel>
      {editing !== undefined && (
        <StaffForm kind={kind} person={editing} onClose={() => setEditing(undefined)} onSaved={() => { setEditing(undefined); reload({ silent: true }); }} />
      )}
      <ConfirmDialog open={!!deleting} tone="danger" title={`Remove ${cfg.singular}`} confirmLabel="Remove" busy={busy}
        message={deleting ? `Remove ${deleting.full_name} from ${deleting.hospital_name}? This cannot be undone.` : ''}
        onConfirm={remove} onCancel={() => setDeleting(null)} />
    </>
  );
}

function StaffForm({ kind, person, onClose, onSaved }) {
  const cfg = CONFIG[kind];
  const isNew = !person;
  const { options, hospitals } = useAppData();
  const { run, busy } = useAction();
  const [error, setError] = useState(null);
  const [form, setForm] = useState(isNew
    ? { full_name: '', hospital_id: '', [cfg.areaKey]: '', status: 'Available', shift: 'Morning', phone: '', years_experience: '0' }
    : { ...person, hospital_id: String(person.hospital_id), phone: person.phone || '', years_experience: String(person.years_experience ?? 0) });
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (e) => {
    e.preventDefault();
    const payload = {
      full_name: form.full_name.trim(), hospital_id: Number(form.hospital_id), [cfg.areaKey]: form[cfg.areaKey].trim(),
      status: form.status, shift: form.shift, phone: form.phone.trim() || null,
    };
    if (kind === 'doctors') payload.years_experience = Number(form.years_experience || 0);
    const res = await run(() => (isNew ? cfg.api.create(payload) : cfg.api.update(person.id, payload)),
      isNew ? `${payload.full_name} added.` : 'Changes saved.');
    if (res.ok) onSaved(); else setError(res.error);
  };

  return (
    <Modal open title={isNew ? `Add ${cfg.singular}` : `Edit ${person.full_name}`} onClose={onClose} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="staff-form" className="btn btn-primary" disabled={busy}>{isNew ? `Add ${cfg.singular}` : 'Save changes'}</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <form id="staff-form" className="form-grid" onSubmit={submit}>
        <Field label="Full name" className="span-2"><input className="input" required minLength={2} maxLength={120} value={form.full_name} onChange={(e) => set('full_name')(e.target.value)} /></Field>
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={form.hospital_id} onChange={set('hospital_id')} placeholder="Select hospital" required /></Field>
        <Field label={cfg.areaLabel}><input className="input" required minLength={2} maxLength={80} value={form[cfg.areaKey]} onChange={(e) => set(cfg.areaKey)(e.target.value)} /></Field>
        <Field label="Status"><Select value={form.status} onChange={set('status')} options={options?.staff_statuses || []} /></Field>
        <Field label="Shift"><Select value={form.shift} onChange={set('shift')} options={options?.shifts || []} /></Field>
        <Field label="Phone"><input className="input" maxLength={20} value={form.phone} onChange={(e) => set('phone')(e.target.value)} /></Field>
        {kind === 'doctors' && (
          <Field label="Years of experience"><input className="input" type="number" min={0} max={60} value={form.years_experience} onChange={(e) => set('years_experience')(e.target.value)} /></Field>
        )}
      </form>
    </Modal>
  );
}
