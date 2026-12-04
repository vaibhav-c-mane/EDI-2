import { useState } from 'react';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, Field, HospitalSelect, Meter, Modal, PageHeader, Panel, Select } from '../components/ui.jsx';
import { StockBadge } from '../components/Badges.jsx';

export default function Resources() {
  const { options, hospitals } = useAppData();
  const [filters, setFilters] = useState({ hospital_id: '', name: '', stock_status: '' });
  const { data, loading, error, reload } = useApi(() => api.resources.list(filters), [JSON.stringify(filters)]);
  const [modal, setModal] = useState(null); // {type: 'add'|'edit'|'restock', resource}
  const set = (key) => (value) => setFilters((f) => ({ ...f, [key]: value }));
  const done = () => { setModal(null); reload({ silent: true }); };
  const catalog = options?.resource_catalog || [];

  return (
    <>
      <PageHeader title="Medical resources" description="Stock per hospital. Items at or below their threshold are flagged and raise alerts.">
        <button type="button" className="btn btn-primary" onClick={() => setModal({ type: 'add' })}>Track new resource</button>
      </PageHeader>
      <div className="filters">
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={filters.hospital_id} onChange={set('hospital_id')} /></Field>
        <Field label="Resource"><Select value={filters.name} onChange={set('name')} options={catalog.map((c) => c.name)} placeholder="Any" /></Field>
        <Field label="Stock"><Select value={filters.stock_status} onChange={set('stock_status')} options={['Adequate', 'Low', 'Out of Stock']} placeholder="Any" /></Field>
      </div>
      <Panel flush>
        <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
          <DataTable rows={data || []} emptyText="No resources match these filters." columns={[
            { key: 'hospital_name', label: 'Hospital', sortable: true },
            { key: 'name', label: 'Resource', sortable: true, render: (r) => <><div className="cell-main">{r.name}</div><div className="cell-sub">{r.category}{r.is_reusable ? ', reusable' : ', consumable'}</div></> },
            { key: 'available_quantity', label: 'Available', align: 'right', sortable: true },
            { key: 'used_quantity', label: 'In use', align: 'right', sortable: true },
            { key: 'total_quantity', label: 'Total', align: 'right', sortable: true },
            { key: 'threshold', label: 'Threshold', align: 'right' },
            { key: 'unit', label: 'Unit' },
            { key: 'usage', label: 'Usage', render: (r) => <Meter value={r.used_quantity} max={r.total_quantity} /> },
            { key: 'stock_status', label: 'Stock', sortable: true, render: (r) => <StockBadge value={r.stock_status} /> },
            { key: 'actions', label: '', className: 'actions', render: (r) => (
              <>
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => setModal({ type: 'restock', resource: r })}>Restock</button>
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => setModal({ type: 'edit', resource: r })}>Edit</button>
              </>
            ) },
          ]} />
        </AsyncBlock>
      </Panel>
      {modal?.type === 'add' && <AddResource onClose={() => setModal(null)} onSaved={done} />}
      {modal?.type === 'edit' && <EditResource resource={modal.resource} onClose={() => setModal(null)} onSaved={done} />}
      {modal?.type === 'restock' && <Restock resource={modal.resource} onClose={() => setModal(null)} onSaved={done} />}
    </>
  );
}

function FormModal({ title, formId, submitLabel, busy, error, onClose, children }) {
  return (
    <Modal open title={title} onClose={onClose} width={500} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form={formId} className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : submitLabel}</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      {children}
    </Modal>
  );
}

function AddResource({ onClose, onSaved }) {
  const { options, hospitals } = useAppData();
  const { run, busy } = useAction();
  const [error, setError] = useState(null);
  const [form, setForm] = useState({ hospital_id: '', name: '', total_quantity: '', available_quantity: '', threshold: '0' });
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));
  const submit = async (e) => {
    e.preventDefault();
    if (Number(form.available_quantity) > Number(form.total_quantity)) { setError('Available cannot exceed total.'); return; }
    const res = await run(() => api.resources.create({
      hospital_id: Number(form.hospital_id), name: form.name, total_quantity: Number(form.total_quantity),
      available_quantity: Number(form.available_quantity), threshold: Number(form.threshold),
    }), 'Resource added.');
    if (res.ok) onSaved(); else setError(res.error);
  };
  return (
    <FormModal title="Track new resource" formId="res-add" submitLabel="Add resource" busy={busy} error={error} onClose={onClose}>
      <form id="res-add" className="form-grid" onSubmit={submit}>
        <Field label="Hospital" className="span-2"><HospitalSelect hospitals={hospitals} value={form.hospital_id} onChange={set('hospital_id')} placeholder="Select hospital" required /></Field>
        <Field label="Resource" className="span-2" hint="Unit and category come from the catalogue.">
          <Select value={form.name} onChange={set('name')} placeholder="Select resource" required options={(options?.resource_catalog || []).map((c) => ({ value: c.name, label: `${c.name} (${c.unit})` }))} />
        </Field>
        <Field label="Total quantity"><input className="input" type="number" min={0} required value={form.total_quantity} onChange={(e) => set('total_quantity')(e.target.value)} /></Field>
        <Field label="Available now"><input className="input" type="number" min={0} required value={form.available_quantity} onChange={(e) => set('available_quantity')(e.target.value)} /></Field>
        <Field label="Low-stock threshold"><input className="input" type="number" min={0} required value={form.threshold} onChange={(e) => set('threshold')(e.target.value)} /></Field>
      </form>
    </FormModal>
  );
}

function EditResource({ resource, onClose, onSaved }) {
  const { run, busy } = useAction();
  const [error, setError] = useState(null);
  const [form, setForm] = useState({ total_quantity: String(resource.total_quantity), available_quantity: String(resource.available_quantity), threshold: String(resource.threshold) });
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));
  const submit = async (e) => {
    e.preventDefault();
    const res = await run(() => api.resources.update(resource.id, {
      total_quantity: Number(form.total_quantity), available_quantity: Number(form.available_quantity), threshold: Number(form.threshold),
    }), 'Stock updated.');
    if (res.ok) onSaved(); else setError(res.error);
  };
  return (
    <FormModal title={`${resource.name} at ${resource.hospital_name}`} formId="res-edit" submitLabel="Save stock" busy={busy} error={error} onClose={onClose}>
      <form id="res-edit" className="form-grid" onSubmit={submit}>
        <Field label={`Total (${resource.unit})`}><input className="input" type="number" min={0} required value={form.total_quantity} onChange={(e) => set('total_quantity')(e.target.value)} /></Field>
        <Field label={`Available (${resource.unit})`}><input className="input" type="number" min={0} required value={form.available_quantity} onChange={(e) => set('available_quantity')(e.target.value)} /></Field>
        <Field label="Low-stock threshold"><input className="input" type="number" min={0} required value={form.threshold} onChange={(e) => set('threshold')(e.target.value)} /></Field>
        <p className="small muted span-2">Available can never exceed total or go below zero, and equipment currently allocated to patients stays counted as in use.</p>
      </form>
    </FormModal>
  );
}

function Restock({ resource, onClose, onSaved }) {
  const { run, busy } = useAction();
  const [error, setError] = useState(null);
  const [qty, setQty] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    const res = await run(() => api.resources.restock(resource.id, Number(qty)), `Added ${qty} ${resource.unit} of ${resource.name}.`);
    if (res.ok) onSaved(); else setError(res.error);
  };
  return (
    <FormModal title={`Restock ${resource.name}`} formId="res-restock" submitLabel="Add stock" busy={busy} error={error} onClose={onClose}>
      <form id="res-restock" className="stack" onSubmit={submit}>
        <p className="muted">{resource.hospital_name} currently has {resource.available_quantity} of {resource.total_quantity} {resource.unit} available.</p>
        <Field label={`Quantity received (${resource.unit})`}><input className="input" type="number" min={1} required value={qty} onChange={(e) => setQty(e.target.value)} /></Field>
      </form>
    </FormModal>
  );
}
