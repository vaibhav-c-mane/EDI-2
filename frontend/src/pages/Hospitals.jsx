import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, Field, Modal, PageHeader, Panel, Select } from '../components/ui.jsx';

const EMPTY = { name: '', hospital_type: 'Government', address: '', city: '', phone: '', latitude: '', longitude: '', emergency_capable: true };

export default function Hospitals() {
  const { data, loading, error, reload } = useApi(async () => {
    const [list, capacity] = await Promise.all([api.hospitals.list(), api.hospitals.capacity()]);
    const byId = Object.fromEntries(capacity.map((c) => [c.hospital_id, c]));
    return list.map((h) => ({ ...h, cap: byId[h.id] }));
  }, []);
  const [editing, setEditing] = useState(null);

  const columns = [
    { key: 'name', label: 'Hospital', sortable: true, render: (h) => (
      <><div className="cell-main"><Link to={`/hospitals/${h.id}`}>{h.name}</Link></div><div className="cell-sub">{h.address}</div></>
    ) },
    { key: 'hospital_type', label: 'Type', sortable: true },
    { key: 'active', label: 'Active patients', align: 'right', sortable: true, sortValue: (h) => h.cap.active_patients, render: (h) => h.cap.active_patients },
    { key: 'general', label: 'General free', align: 'right', sortable: true, sortValue: (h) => h.cap.general_available,
      render: (h) => `${h.cap.general_available} / ${h.cap.general_total}` },
    { key: 'icu', label: 'ICU free', align: 'right', sortable: true, sortValue: (h) => h.cap.icu_available,
      render: (h) => <span style={{ color: h.cap.icu_available === 0 ? 'var(--critical)' : undefined }}>{h.cap.icu_available} / {h.cap.icu_total}</span> },
    { key: 'doctors', label: 'Doctors free', align: 'right', render: (h) => `${h.cap.doctors_available} / ${h.cap.doctors_total}` },
    { key: 'nurses', label: 'Nurses free', align: 'right', render: (h) => `${h.cap.nurses_available} / ${h.cap.nurses_total}` },
    { key: 'amb', label: 'Ambulances free', align: 'right', render: (h) => `${h.cap.ambulances_available} / ${h.cap.ambulances_total}` },
    { key: 'actions', label: '', className: 'actions', render: (h) => (
      <>
        <Link className="btn btn-sm btn-ghost" to={`/hospitals/${h.id}`}>View</Link>
        <button type="button" className="btn btn-sm btn-ghost" onClick={() => setEditing(h)}>Edit</button>
      </>
    ) },
  ];

  return (
    <>
      <PageHeader title="Hospitals" description="Every hospital in the network with its live capacity.">
        <button type="button" className="btn btn-primary" onClick={() => setEditing(EMPTY)}>Add hospital</button>
      </PageHeader>
      <Panel flush>
        <AsyncBlock loading={loading} error={error} onRetry={reload}>
          <DataTable columns={columns} rows={data || []} />
        </AsyncBlock>
      </Panel>
      {editing && <HospitalForm hospital={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
    </>
  );
}

function HospitalForm({ hospital, onClose, onSaved }) {
  const isNew = !hospital.id;
  const { options, refreshHospitals } = useAppData();
  const { run, busy } = useAction();
  const [form, setForm] = useState({ ...EMPTY, ...hospital });
  const [error, setError] = useState(null);
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (e) => {
    e.preventDefault();
    const payload = {
      name: form.name.trim(), hospital_type: form.hospital_type, address: form.address.trim(), city: form.city.trim(),
      phone: form.phone.trim(), latitude: Number(form.latitude), longitude: Number(form.longitude),
      emergency_capable: Boolean(form.emergency_capable),
    };
    if (form.latitude === '' || form.longitude === '') { setError('Latitude and longitude are required (used for distance in coordination).'); return; }
    const res = await run(() => (isNew ? api.hospitals.create(payload) : api.hospitals.update(hospital.id, payload)),
      isNew ? 'Hospital added.' : 'Hospital updated.');
    if (res.ok) { refreshHospitals(); onSaved(); } else setError(res.error);
  };

  return (
    <Modal open title={isNew ? 'Add hospital' : `Edit ${hospital.name}`} onClose={onClose} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="hospital-form" className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : isNew ? 'Add hospital' : 'Save changes'}</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <form id="hospital-form" className="form-grid" onSubmit={submit}>
        <Field label="Name" className="span-2"><input className="input" required minLength={3} value={form.name} onChange={(e) => set('name')(e.target.value)} /></Field>
        <Field label="Type"><Select value={form.hospital_type} onChange={set('hospital_type')} options={options?.hospital_types || []} /></Field>
        <Field label="Phone"><input className="input" required minLength={5} value={form.phone} onChange={(e) => set('phone')(e.target.value)} /></Field>
        <Field label="Address" className="span-2"><input className="input" required minLength={3} value={form.address} onChange={(e) => set('address')(e.target.value)} /></Field>
        <Field label="City"><input className="input" required minLength={2} value={form.city} onChange={(e) => set('city')(e.target.value)} /></Field>
        <Field label="Emergency department">
          <label className="check"><input type="checkbox" checked={form.emergency_capable} onChange={(e) => set('emergency_capable')(e.target.checked)} /> Accepts emergency cases</label>
        </Field>
        <Field label="Latitude" hint="-90 to 90"><input className="input" type="number" step="0.0001" min={-90} max={90} value={form.latitude} onChange={(e) => set('latitude')(e.target.value)} /></Field>
        <Field label="Longitude" hint="-180 to 180"><input className="input" type="number" step="0.0001" min={-180} max={180} value={form.longitude} onChange={(e) => set('longitude')(e.target.value)} /></Field>
      </form>
    </Modal>
  );
}
