import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, ConfirmDialog, Field, HospitalSelect, Modal, PageHeader, Panel, Select, Tabs } from '../components/ui.jsx';
import { PriorityBadge, StatusBadge } from '../components/Badges.jsx';
import { fmtDateTime } from '../utils/format.js';

export default function Allocation() {
  const [tab, setTab] = useState('requirements');
  return (
    <>
      <PageHeader title="Resource allocation" description="What each patient needs, what the patient's hospital has, and every allocation made. Quantities update in PostgreSQL instantly and can never go negative." />
      <Tabs active={tab} onChange={setTab} tabs={[{ value: 'requirements', label: 'Patient requirements' }, { value: 'history', label: 'Allocation history' }]} />
      {tab === 'requirements' ? <Requirements /> : <History />}
    </>
  );
}

function Requirements() {
  const { options, hospitals } = useAppData();
  const [filters, setFilters] = useState({ hospital_id: '', status: '' });
  const { data, loading, error, reload } = useApi(() => api.requirements.list(filters), [JSON.stringify(filters)]);
  const [modal, setModal] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const { run, busy } = useAction();
  const set = (key) => (value) => setFilters((f) => ({ ...f, [key]: value }));
  const done = () => { setModal(null); reload({ silent: true }); };

  const remove = async () => {
    const res = await run(() => api.requirements.remove(deleting.id), 'Requirement removed.');
    if (res.ok) { setDeleting(null); reload({ silent: true }); }
  };

  return (
    <>
      <div className="filters">
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={filters.hospital_id} onChange={set('hospital_id')} /></Field>
        <Field label="Status"><Select value={filters.status} onChange={set('status')} options={options?.requirement_statuses || []} placeholder="Any" /></Field>
        <div className="spacer" />
        <button type="button" className="btn btn-primary" onClick={() => setModal({ type: 'add' })}>Add requirement</button>
      </div>
      <Panel flush>
        <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
          <DataTable rows={data || []} rowClassName={(r) => `triage-${r.priority_level}`} emptyText="No requirements match these filters." columns={[
            { key: 'patient_name', label: 'Patient', render: (r) => <><div className="cell-main">{r.patient_name}</div><div className="cell-sub">{r.patient_code} · {r.hospital_name}</div></> },
            { key: 'priority_level', label: 'Priority', render: (r) => <PriorityBadge level={r.priority_level} /> },
            { key: 'resource_name', label: 'Resource', render: (r) => <><div>{r.resource_name}</div><div className="cell-sub">{r.is_reusable ? 'Reusable' : 'Consumable'}</div></> },
            { key: 'quantity', label: 'Allocated / required', align: 'right', render: (r) => `${r.quantity_allocated} / ${r.quantity_required} ${r.unit}` },
            { key: 'local_available', label: 'Available at hospital', align: 'right', render: (r) => (
              <span style={{ color: r.remaining_quantity > r.local_available ? 'var(--critical)' : undefined, fontWeight: 500 }}>{r.local_available}</span>
            ) },
            { key: 'status', label: 'Status', render: (r) => <StatusBadge value={r.status} /> },
            { key: 'actions', label: '', className: 'actions', render: (r) => (
              <>
                {r.remaining_quantity > 0 && r.local_available > 0 && (
                  <button type="button" className="btn btn-sm btn-primary" onClick={() => setModal({ type: 'allocate', req: r })}>Allocate</button>
                )}
                {r.remaining_quantity > r.local_available && (
                  <Link className="btn btn-sm btn-ghost" to={`/coordination?patient=${r.patient_id}`}>Find elsewhere</Link>
                )}
                {r.is_reusable && r.quantity_allocated > 0 && (
                  <button type="button" className="btn btn-sm btn-ghost" onClick={() => setModal({ type: 'release', req: r })}>Release</button>
                )}
                {r.quantity_allocated === 0 && (
                  <button type="button" className="btn btn-sm btn-ghost" onClick={() => setDeleting(r)}>Remove</button>
                )}
              </>
            ) },
          ]} />
        </AsyncBlock>
      </Panel>
      {modal?.type === 'add' && <AddRequirement onClose={() => setModal(null)} onSaved={done} />}
      {modal?.type === 'allocate' && <QuantityAction req={modal.req} mode="allocate" onClose={() => setModal(null)} onSaved={done} />}
      {modal?.type === 'release' && <QuantityAction req={modal.req} mode="release" onClose={() => setModal(null)} onSaved={done} />}
      <ConfirmDialog open={!!deleting} tone="danger" title="Remove requirement" confirmLabel="Remove" busy={busy}
        message={deleting ? `Remove the ${deleting.resource_name} requirement for ${deleting.patient_name}?` : ''}
        onConfirm={remove} onCancel={() => setDeleting(null)} />
    </>
  );
}

function QuantityAction({ req, mode, onClose, onSaved }) {
  const { run, busy } = useAction();
  const [error, setError] = useState(null);
  const max = mode === 'allocate' ? Math.min(req.remaining_quantity, req.local_available) : req.quantity_allocated;
  const [qty, setQty] = useState(String(max));
  const [notes, setNotes] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    const body = { quantity: Number(qty), notes: notes || null };
    const res = await run(
      () => (mode === 'allocate' ? api.requirements.allocate(req.id, body) : api.requirements.release(req.id, body)),
      mode === 'allocate' ? `Allocated ${qty} ${req.unit} of ${req.resource_name} to ${req.patient_name}.`
        : `Released ${qty} ${req.unit} of ${req.resource_name} back to stock.`,
    );
    if (res.ok) onSaved(); else setError(res.error);
  };
  return (
    <Modal open title={`${mode === 'allocate' ? 'Allocate' : 'Release'} ${req.resource_name}`} onClose={onClose} width={480} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="qty-form" className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : mode === 'allocate' ? 'Allocate' : 'Release'}</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <form id="qty-form" className="stack" onSubmit={submit}>
        <dl className="details">
          <dt>Patient</dt><dd>{req.patient_name} ({req.patient_code})</dd>
          <dt>Hospital</dt><dd>{req.hospital_name}</dd>
          <dt>Still required</dt><dd>{req.remaining_quantity} {req.unit}</dd>
          <dt>Available there</dt><dd>{req.local_available} {req.unit}</dd>
          <dt>Allocated so far</dt><dd>{req.quantity_allocated} {req.unit}</dd>
        </dl>
        <Field label={`Quantity (max ${max})`}><input className="input" type="number" min={1} max={max} required value={qty} onChange={(e) => setQty(e.target.value)} /></Field>
        <Field label="Note (optional)"><input className="input" maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
      </form>
    </Modal>
  );
}

function AddRequirement({ onClose, onSaved }) {
  const { options } = useAppData();
  const { run, busy } = useAction();
  const [error, setError] = useState(null);
  const [form, setForm] = useState({ patient_id: '', resource_name: '', quantity_required: '1', notes: '' });
  const patients = useApi(() => api.patients.list({ sort_by: 'priority_score', sort_order: 'desc' }), []);
  const active = (patients.data || []).filter((p) => p.status !== 'Discharged');
  const selectedPatient = active.find((p) => String(p.id) === form.patient_id);
  const stock = useApi(() => (selectedPatient && form.resource_name
    ? api.resources.list({ hospital_id: selectedPatient.hospital_id, name: form.resource_name })
    : Promise.resolve(null)), [form.patient_id, form.resource_name]);
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (e) => {
    e.preventDefault();
    const res = await run(() => api.requirements.create({
      patient_id: Number(form.patient_id), resource_name: form.resource_name,
      quantity_required: Number(form.quantity_required), notes: form.notes || null,
    }), 'Requirement recorded.');
    if (res.ok) onSaved(); else setError(res.error);
  };

  const stockRow = stock.data?.[0];
  return (
    <Modal open title="Add patient requirement" onClose={onClose} width={520} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="req-form" className="btn btn-primary" disabled={busy}>Add requirement</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <form id="req-form" className="form-grid" onSubmit={submit}>
        <Field label="Patient" className="span-2">
          <Select value={form.patient_id} onChange={set('patient_id')} placeholder={patients.loading ? 'Loading…' : 'Select patient'} required
            options={active.map((p) => ({ value: String(p.id), label: `${p.full_name} (${p.patient_code}), ${p.priority_level}, ${p.hospital_name}` }))} />
        </Field>
        <Field label="Resource"><Select value={form.resource_name} onChange={set('resource_name')} placeholder="Select resource" required options={(options?.resource_catalog || []).map((c) => c.name)} /></Field>
        <Field label="Quantity required"><input className="input" type="number" min={1} max={1000} required value={form.quantity_required} onChange={(e) => set('quantity_required')(e.target.value)} /></Field>
        <Field label="Note (optional)" className="span-2"><input className="input" maxLength={500} value={form.notes} onChange={(e) => set('notes')(e.target.value)} /></Field>
        {selectedPatient && form.resource_name && (
          <div className={`notice span-2 ${stockRow && stockRow.available_quantity > 0 ? '' : 'warn'}`}>
            {stockRow
              ? `${selectedPatient.hospital_name} has ${stockRow.available_quantity} of ${stockRow.total_quantity} ${stockRow.unit} available.`
              : `${selectedPatient.hospital_name} does not stock ${form.resource_name}. Use hospital coordination after saving.`}
          </div>
        )}
      </form>
    </Modal>
  );
}

function History() {
  const { hospitals } = useAppData();
  const [hospitalId, setHospitalId] = useState('');
  const { data, loading, error, reload } = useApi(() => api.allocations({ hospital_id: hospitalId, limit: 500 }), [hospitalId]);
  return (
    <>
      <div className="filters">
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={hospitalId} onChange={setHospitalId} /></Field>
        <button type="button" className="btn" onClick={() => reload()}>Refresh</button>
      </div>
      <Panel flush>
        <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
          <DataTable rows={data || []} emptyText="No allocations recorded yet." columns={[
            { key: 'performed_at', label: 'When', render: (a) => fmtDateTime(a.performed_at) },
            { key: 'action', label: 'Action', render: (a) => <StatusBadge value={a.action} /> },
            { key: 'patient_name', label: 'Patient' },
            { key: 'resource_name', label: 'Resource' },
            { key: 'quantity', label: 'Quantity', align: 'right', render: (a) => `${a.quantity} ${a.unit}` },
            { key: 'hospital_name', label: 'Hospital' },
            { key: 'notes', label: 'Note', render: (a) => a.notes || '—' },
          ]} />
        </AsyncBlock>
      </Panel>
    </>
  );
}
