import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, ConfirmDialog, Empty, Field, HospitalSelect, Loading, Modal, PageHeader, Panel, Select } from '../components/ui.jsx';
import { PriorityBadge, StatusBadge } from '../components/Badges.jsx';
import { fmtDateTime, fmtMinutes } from '../utils/format.js';

export default function Beds() {
  const { options, hospitals } = useAppData();
  const [filters, setFilters] = useState({ hospital_id: '', bed_type: '', status: '' });
  const { data, loading, error, reload } = useApi(() => api.beds.list(filters), [JSON.stringify(filters)]);
  const [selected, setSelected] = useState(null);
  const [adding, setAdding] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const set = (key) => (value) => setFilters((f) => ({ ...f, [key]: value }));

  // default to the first hospital so the board stays readable
  useEffect(() => {
    if (!filters.hospital_id && hospitals.length) setFilters((f) => ({ ...f, hospital_id: String(hospitals[0].id) }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hospitals.length]);

  const groups = useMemo(() => {
    const map = new Map();
    (data || []).forEach((b) => {
      const key = `${b.hospital_name}|${b.bed_type}`;
      if (!map.has(key)) map.set(key, { hospital: b.hospital_name, type: b.bed_type, beds: [] });
      map.get(key).beds.push(b);
    });
    return [...map.values()];
  }, [data]);

  const suggestionsQuery = { hospital_id: filters.hospital_id, limit: 50 };
  const suggestions = useApi(() => api.beds.suggestions(suggestionsQuery), [filters.hospital_id]);
  const reloadSuggestions = suggestions.reload;
  // Keep the board and the suggestions live: priorities and waiting times change on the server.
  useEffect(() => {
    const timer = setInterval(() => { reload({ silent: true }); reloadSuggestions({ silent: true }); }, 15000);
    return () => clearInterval(timer);
  }, [reload, reloadSuggestions]);

  const onChanged = () => { setSelected(null); reload({ silent: true }); reloadSuggestions({ silent: true }); };

  return (
    <>
      <PageHeader title="Beds" description="Click a bed to allocate, release or change its status. Every change is written to PostgreSQL immediately.">
        <button type="button" className="btn" onClick={() => setShowHistory((s) => !s)}>{showHistory ? 'Hide history' : 'Show history'}</button>
        <button type="button" className="btn btn-primary" onClick={() => setAdding(true)}>Add bed</button>
      </PageHeader>

      <div className="filters">
        <Field label="Hospital"><HospitalSelect hospitals={hospitals} value={filters.hospital_id} onChange={set('hospital_id')} /></Field>
        <Field label="Bed type"><Select value={filters.bed_type} onChange={set('bed_type')} options={options?.bed_types || []} placeholder="Any" /></Field>
        <Field label="Status"><Select value={filters.status} onChange={set('status')} options={options?.bed_statuses || []} placeholder="Any" /></Field>
        <div className="legend" style={{ marginLeft: 'auto', paddingBottom: 8 }}>
          <span><i style={{ background: 'var(--low)' }} />Available</span>
          <span><i style={{ background: '#e5484d' }} />Occupied</span>
          <span><i style={{ background: 'var(--faint)' }} />Maintenance</span>
        </div>
      </div>

      {showHistory && <BedHistory />}

      <LiveSuggestions state={suggestions} onChanged={onChanged} />

      <Panel>
        <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
          {groups.length === 0 ? <Empty>No beds match these filters.</Empty> : groups.map((g) => {
            const free = g.beds.filter((b) => b.status === 'Available').length;
            return (
              <div className="bed-section" key={`${g.hospital}${g.type}`}>
                <h3>{g.hospital}, {g.type} <span className="small muted">{free} of {g.beds.length} free</span></h3>
                <div className="bed-board">
                  {g.beds.map((b) => (
                    <button type="button" key={b.id} className={`bed-tile ${b.status}`} onClick={() => setSelected(b)}
                      aria-label={`Bed ${b.bed_number}, ${b.status}`}>
                      <span className="bed-no">{b.bed_number}</span>
                      <span className="small">{b.status}</span>
                      <span className="bed-who">{b.patient_name || b.ward}</span>
                    </button>
                  ))}
                </div>
              </div>
            );
          })}
        </AsyncBlock>
      </Panel>

      {selected && <BedActions bed={selected} onClose={() => setSelected(null)} onChanged={onChanged} />}
      {adding && <AddBed onClose={() => setAdding(false)} onSaved={() => { setAdding(false); reload({ silent: true }); }} />}
    </>
  );
}

/** Who should get the next bed, recomputed by the server every 15 s from current condition and free beds. */
function LiveSuggestions({ state, onChanged }) {
  const { data, loading, error, reload } = state;
  const { run, busy } = useAction();
  const [showAll, setShowAll] = useState(false);
  const [moving, setMoving] = useState(null);
  const items = data?.items || [];
  const shown = showAll ? items : items.slice(0, 6);
  const updated = data ? new Date(data.generated_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : null;

  const allocate = async (s) => {
    const res = await run(() => api.beds.allocate(s.bed_id, { patient_id: s.patient_id, notes: 'Accepted live suggestion' }),
      `Bed ${s.bed_number} allocated to ${s.full_name}.`);
    if (res.ok) onChanged(); else reload({ silent: true });
  };
  const transfer = async () => {
    const s = moving;
    const res = await run(() => api.coordination.transfer({ patient_id: s.patient_id, to_hospital_id: s.to_hospital_id }),
      (r) => `${r.patient_name} moved to ${r.to_hospital_name}${r.bed_number ? `, bed ${r.bed_number}` : ''}${r.ambulance ? `; ambulance ${r.ambulance} dispatched` : '; no free ambulance, arrange transport'}.`);
    setMoving(null);
    if (res.ok) onChanged(); else reload({ silent: true });
  };

  return (
    <Panel title="Live suggestions" className="suggest-panel"
      description="Who should get the next bed, ranked by condition and waiting time. Updates every 15 seconds; staff confirm each one."
      actions={<span className="live-pill"><i />Live{updated && ` · ${updated}`}</span>}>
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        {items.length === 0 ? <Empty>No waiting patient needs a bed right now.</Empty> : (
          <>
            <div className="table-wrap">
              <table className="table suggest-table">
                <thead><tr><th>#</th><th>Patient</th><th>Priority</th><th>Why</th><th>Waiting</th><th>Suggestion</th><th /></tr></thead>
                <tbody>
                  {shown.map((s, i) => (
                    <tr key={s.patient_id} className={s.incoming ? 'row-incoming' : undefined}>
                      <td className="muted">{i + 1}</td>
                      <td><div className="cell-main">{s.full_name}</div><div className="cell-sub">{s.patient_code} · {s.hospital_name}</div></td>
                      <td><PriorityBadge level={s.priority_level} score={s.priority_score} /></td>
                      <td className="small">{s.why.join(' · ')}</td>
                      <td className="nowrap small">{fmtMinutes(s.waiting_time_minutes)}</td>
                      <td className="small">
                        {s.action === 'allocate' && <>{s.required_bed_type} bed <b>{s.bed_number}</b> · {s.ward}</>}
                        {s.action === 'transfer' && !s.incoming && <>No free {s.required_bed_type} bed here. Transfer to <b>{s.to_hospital_name}</b> ({s.distance_km} km, {s.spare} spare{s.boomerang_risk != null && `, ${Math.round(s.boomerang_risk * 100)}% risk it fills up in 2 days`})</>}
                        {s.incoming && <><span className="badge badge-info">Incoming</span> from <b>{s.hospital_name}</b> for a {s.required_bed_type} bed here ({s.distance_km} km)</>}
                        {s.action === 'wait' && <span className="muted">Keep in queue: no spare {s.required_bed_type} bed in the network</span>}
                      </td>
                      <td className="actions">
                        {s.action === 'allocate' && <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={() => allocate(s)}>Allocate</button>}
                        {s.action === 'transfer' && (
                          <>
                            <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={() => setMoving(s)}>Transfer</button>
                            <Link className="btn btn-sm btn-ghost" to={`/coordination?patient=${s.patient_id}`}>Compare</Link>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {items.length > 6 && (
              <button type="button" className="btn btn-sm btn-ghost" style={{ marginTop: 8 }} onClick={() => setShowAll((v) => !v)}>
                {showAll ? 'Show top 6' : `Show all ${items.length}`}
              </button>
            )}
          </>
        )}
      </AsyncBlock>
      <ConfirmDialog open={!!moving} busy={busy} title="Transfer patient" confirmLabel="Transfer"
        message={moving ? `Move ${moving.full_name} from ${moving.hospital_name} to ${moving.to_hospital_name} (${moving.distance_km} km)? Their bed here is freed, a free ${moving.required_bed_type} bed there is allocated, a free ambulance is dispatched, and the transfer is logged as an accepted recommendation.` : ''}
        onConfirm={transfer} onCancel={() => setMoving(null)} />
    </Panel>
  );
}

function BedActions({ bed, onClose, onChanged }) {
  const { run, busy } = useAction();
  const [patientId, setPatientId] = useState('');
  const [notes, setNotes] = useState('');
  const [discharge, setDischarge] = useState(false);
  const [confirmRelease, setConfirmRelease] = useState(false);
  const eligible = useApi(() => (bed.status === 'Available' ? api.beds.eligible(bed.id) : Promise.resolve([])), [bed.id]);

  const allocate = async () => {
    const res = await run(() => api.beds.allocate(bed.id, { patient_id: Number(patientId), notes: notes || null }),
      (b) => `Bed ${b.bed_number} allocated to ${b.patient_name}.`);
    if (res.ok) onChanged();
  };
  const release = async () => {
    const res = await run(() => api.beds.release(bed.id, { discharge_patient: discharge, notes: notes || null }),
      discharge ? `Bed ${bed.bed_number} released and patient discharged.` : `Bed ${bed.bed_number} released; patient moved back to waiting.`);
    if (res.ok) onChanged();
  };
  const setStatus = async (status) => {
    const res = await run(() => api.beds.setStatus(bed.id, status), `Bed ${bed.bed_number} marked ${status.toLowerCase()}.`);
    if (res.ok) onChanged();
  };

  return (
    <Modal open title={`${bed.hospital_name}: ${bed.bed_type} bed ${bed.bed_number}`} onClose={onClose} width={620}>
      <div className="row" style={{ marginBottom: 14 }}>
        <StatusBadge value={bed.status} /><span className="muted small">{bed.ward}</span>
      </div>

      {bed.status === 'Available' && (
        <div className="stack">
          <h3>Allocate to a patient</h3>
          {eligible.loading ? <Loading /> : eligible.data?.length === 0 ? (
            <div className="notice">No waiting patient at this hospital needs a {bed.bed_type} bed right now.</div>
          ) : (
            <>
              <p className="small muted">Only patients of this hospital who need a {bed.bed_type} bed and hold no bed are listed, highest priority first.</p>
              <div className="table-wrap" style={{ maxHeight: 260, overflowY: 'auto', border: '1px solid var(--line)', borderRadius: 6 }}>
                <table className="table">
                  <tbody>
                    {(eligible.data || []).map((p) => (
                      <tr key={p.id} className={`triage-${p.priority_level}`}>
                        <td style={{ width: 32 }}>
                          <input type="radio" name="patient" aria-label={p.full_name} checked={patientId === String(p.id)} onChange={() => setPatientId(String(p.id))} />
                        </td>
                        <td><div className="cell-main">{p.full_name}</div><div className="cell-sub">{p.patient_code} · {p.condition}</div></td>
                        <td><PriorityBadge level={p.priority_level} score={p.priority_score} /></td>
                        <td className="nowrap small">{fmtMinutes(p.waiting_time_minutes)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Field label="Note (optional)"><input className="input" maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
              <div className="row">
                <button type="button" className="btn btn-primary" disabled={!patientId || busy} onClick={allocate}>{busy ? 'Allocating…' : 'Allocate bed'}</button>
              </div>
            </>
          )}
          <hr style={{ border: 0, borderTop: '1px solid var(--line-soft)', width: '100%' }} />
          <div className="row">
            <span className="muted small">Bed out of service?</span>
            <button type="button" className="btn btn-sm" disabled={busy} onClick={() => setStatus('Maintenance')}>Mark under maintenance</button>
          </div>
        </div>
      )}

      {bed.status === 'Occupied' && (
        <div className="stack">
          <dl className="details">
            <dt>Patient</dt><dd>{bed.patient_name} ({bed.patient_code})</dd>
            <dt>Assigned</dt><dd>{fmtDateTime(bed.assigned_at)}</dd>
          </dl>
          {!confirmRelease ? (
            <div className="row"><button type="button" className="btn btn-primary" onClick={() => setConfirmRelease(true)}>Release bed</button></div>
          ) : (
            <div className="notice warn">
              <p style={{ marginBottom: 8 }}>Release bed {bed.bed_number} from {bed.patient_name}?</p>
              <label className="check"><input type="checkbox" checked={discharge} onChange={(e) => setDischarge(e.target.checked)} />
                Also discharge the patient (returns reusable equipment to stock)</label>
              <p className="small muted" style={{ margin: '6px 0 8px' }}>Unchecked: the patient goes back to the waiting list.</p>
              <Field label="Note (optional)"><input className="input" maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
              <div className="row" style={{ marginTop: 10 }}>
                <button type="button" className="btn" onClick={() => setConfirmRelease(false)} disabled={busy}>Cancel</button>
                <button type="button" className="btn btn-danger" onClick={release} disabled={busy}>{busy ? 'Releasing…' : 'Confirm release'}</button>
              </div>
            </div>
          )}
        </div>
      )}

      {bed.status === 'Maintenance' && (
        <div className="row">
          <span className="muted">This bed is out of service.</span>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={() => setStatus('Available')}>Mark available</button>
        </div>
      )}
    </Modal>
  );
}

function AddBed({ onClose, onSaved }) {
  const { hospitals, options } = useAppData();
  const { run, busy } = useAction();
  const [form, setForm] = useState({ hospital_id: '', bed_number: '', bed_type: 'General', ward: '' });
  const [error, setError] = useState(null);
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));
  const submit = async (e) => {
    e.preventDefault();
    const res = await run(() => api.beds.create({ ...form, hospital_id: Number(form.hospital_id) }), 'Bed added.');
    if (res.ok) onSaved(); else setError(res.error);
  };
  return (
    <Modal open title="Add bed" onClose={onClose} width={480} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="bed-form" className="btn btn-primary" disabled={busy}>Add bed</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <form id="bed-form" className="form-grid" onSubmit={submit}>
        <Field label="Hospital" className="span-2"><HospitalSelect hospitals={hospitals} value={form.hospital_id} onChange={set('hospital_id')} placeholder="Select hospital" required /></Field>
        <Field label="Bed number" hint="Unique within the hospital, e.g. G-120"><input className="input" required maxLength={20} value={form.bed_number} onChange={(e) => set('bed_number')(e.target.value)} /></Field>
        <Field label="Type"><Select value={form.bed_type} onChange={set('bed_type')} options={options?.bed_types || []} /></Field>
        <Field label="Ward" className="span-2"><input className="input" required maxLength={60} value={form.ward} onChange={(e) => set('ward')(e.target.value)} /></Field>
      </form>
    </Modal>
  );
}

function BedHistory() {
  const { data, loading, error, reload } = useApi(() => api.beds.history({ limit: 100 }), []);
  return (
    <Panel title="Bed allocation history" description="Latest 100 allocations and releases." flush className="no-print"
      actions={<button type="button" className="btn btn-sm" onClick={() => reload()}>Refresh</button>}>
      <AsyncBlock loading={loading} error={error} onRetry={reload}>
        <div style={{ maxHeight: 320, overflowY: 'auto' }}>
          <DataTable rows={data || []} columns={[
            { key: 'performed_at', label: 'When', render: (l) => fmtDateTime(l.performed_at) },
            { key: 'action', label: 'Action', render: (l) => <StatusBadge value={l.action} /> },
            { key: 'bed', label: 'Bed', render: (l) => `${l.bed_type} ${l.bed_number}` },
            { key: 'patient_name', label: 'Patient' },
            { key: 'hospital_name', label: 'Hospital' },
            { key: 'notes', label: 'Note', render: (l) => l.notes || '—' },
          ]} />
        </div>
      </AsyncBlock>
      <div style={{ height: 16 }} />
    </Panel>
  );
}
