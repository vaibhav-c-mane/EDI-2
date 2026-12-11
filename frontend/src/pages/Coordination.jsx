import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { AsyncBlock, ConfirmDialog, Empty, Field, HospitalSelect, PageHeader, Panel, Select } from '../components/ui.jsx';
import { PriorityBadge, StatusBadge } from '../components/Badges.jsx';
import { fmtDateTime } from '../utils/format.js';

export default function Coordination() {
  const [params, setParams] = useSearchParams();
  const selectedId = params.get('patient');
  const needing = useApi(() => api.coordination.needing(), []);
  const recs = useApi(() => api.coordination.recommendations(), []);

  return (
    <>
      <PageHeader title="Hospital coordination" description="When a hospital lacks a bed or resource, other hospitals with spare capacity are ranked with the reasons behind each score. Bed transfers also look 2 days ahead with the live demand forecast, so a hospital likely to fill up tomorrow (a boomerang transfer) loses up to 30 points." />
      <div className="notice warn" style={{ marginBottom: 16 }}>
        Recommendations are never carried out on their own. A patient moves only when staff press Transfer and confirm.
      </div>
      <div className="stack">
        <div className="grid-main-side" style={{ gridTemplateColumns: 'minmax(0,1fr) minmax(0,2fr)' }}>
          <Panel title="Patients with unmet needs" description="Local shortage first, then by priority." flush>
            <AsyncBlock loading={needing.loading && !needing.data} error={needing.error} onRetry={needing.reload}>
              {needing.data?.length === 0 ? <Empty>Every active patient's needs can be met locally.</Empty> : (
                <div className="list-select" style={{ maxHeight: 560, overflowY: 'auto' }}>
                  {(needing.data || []).map((p) => (
                    <button type="button" key={p.patient_id} className={String(p.patient_id) === selectedId ? 'selected' : ''}
                      onClick={() => setParams({ patient: String(p.patient_id) })}>
                      <div className="row"><strong>{p.patient_name}</strong><PriorityBadge level={p.priority_level} />
                        {p.local_shortage && <span className="badge badge-critical">Local shortage</span>}</div>
                      <div className="small muted">{p.hospital_name}: {p.unmet_needs.join(', ')}</div>
                    </button>
                  ))}
                </div>
              )}
            </AsyncBlock>
          </Panel>
          {selectedId
            ? <PatientNeeds key={selectedId} patientId={selectedId} onSaved={() => recs.reload({ silent: true })} />
            : <Panel title="Recommendations"><Empty>Select a patient to see ranked alternatives.</Empty></Panel>}
        </div>
        <CapacitySearch />
        <SavedRecommendations recs={recs} />
      </div>
    </>
  );
}

function Candidates({ candidates, onSave, busy }) {
  if (!candidates.length) return <div className="notice danger">No other hospital currently has enough spare capacity for this need.</div>;
  return candidates.map((c, i) => (
    <div className={`candidate ${i === 0 ? 'top' : ''}`} key={c.hospital_id}>
      <div className="row">
        <strong>{i + 1}. {c.hospital_name}</strong>
        {i === 0 && <span className="badge badge-ok">Best match</span>}
        {c.boomerang_risk != null && (
          <span className={`badge ${c.boomerang_risk >= 0.5 ? 'badge-critical' : c.boomerang_risk >= 0.2 ? 'badge-high' : 'badge-muted'}`}
            title="Chance the ward is over capacity on day +1 or +2 after this transfer (live forecast)">
            {c.boomerang_risk >= 0.5 ? 'Boomerang risk' : 'Full in 2 days'}: {Math.round(c.boomerang_risk * 100)}%
          </span>
        )}
        <div className="spacer" />
        <span className="cell-main">Score {c.score}</span>
        {onSave && <button type="button" className="btn btn-sm" disabled={busy} onClick={() => onSave(c)}>Save recommendation</button>}
      </div>
      <div className="breakdown" style={{ marginTop: 4 }}>
        <span>Capacity {c.score_breakdown.capacity}/40</span><span>Proximity {c.score_breakdown.proximity}/30</span>
        <span>Load {c.score_breakdown.load}/20</span><span>Transport {c.score_breakdown.transport}/10</span>
        {c.score_breakdown.look_ahead != null && <span>Look-ahead {c.score_breakdown.look_ahead}</span>}
        <span>{c.distance_km} km</span><span>{c.spare_capacity} spare</span>
      </div>
      {c.lookahead_days?.length > 0 && (
        <div className="breakdown" style={{ marginTop: 2 }}>
          {c.lookahead_days.map((d) => (
            <span key={d.date}>{d.date.slice(5)}: demand {d.forecast_demand} ({Math.round(d.p_over_capacity * 100)}% over capacity)</span>
          ))}
        </div>
      )}
      <ul>{c.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
    </div>
  ));
}

function PatientNeeds({ patientId, onSaved }) {
  const { data, loading, error, reload } = useApi(() => api.coordination.patient(patientId), [patientId]);
  const { run, busy } = useAction();

  const save = async (need, candidate) => {
    const res = await run(() => api.coordination.save({
      patient_id: Number(patientId), to_hospital_id: candidate.hospital_id, need_type: need.need_type,
      resource_name: need.need_type === 'Resource' ? need.need_detail : null, quantity: need.quantity,
    }), `Recommendation saved: ${candidate.hospital_name}.`);
    if (res.ok) onSaved();
  };

  return (
    <Panel title={data ? `${data.patient_name} at ${data.hospital_name}` : 'Recommendations'}
      actions={<button type="button" className="btn btn-sm" onClick={() => reload()}>Recalculate</button>}>
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        {data && (data.needs.length === 0 ? <Empty>This patient has no unmet needs.</Empty> : (
          <div className="stack">
            {data.needs.map((n) => (
              <div key={`${n.need_type}${n.need_detail}`}>
                <div className="row" style={{ marginBottom: 6 }}>
                  <h3>{n.need_type === 'Resource' ? `${n.need_detail} × ${n.quantity}` : n.need_type}</h3>
                  <span className={`badge ${n.local_shortage ? 'badge-critical' : 'badge-ok'}`}>{n.local_available} available locally</span>
                </div>
                <p className="small muted" style={{ marginBottom: 8 }}>{n.message}</p>
                {n.local_shortage && <Candidates candidates={n.candidates} busy={busy} onSave={(c) => save(n, c)} />}
              </div>
            ))}
          </div>
        ))}
      </AsyncBlock>
    </Panel>
  );
}

function CapacitySearch() {
  const { hospitals, options } = useAppData();
  const [form, setForm] = useState({ hospital_id: '', need_type: 'ICU Bed', resource_name: '', quantity: '1' });
  const [result, setResult] = useState(null);
  const { run, busy } = useAction();
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));
  const search = async (e) => {
    e.preventDefault();
    const res = await run(() => api.coordination.search({ ...form, resource_name: form.need_type === 'Resource' ? form.resource_name : '' }));
    if (res.ok) setResult(res.data);
  };
  return (
    <Panel title="Capacity search" description="Ask which other hospitals can supply a bed type or resource.">
      <form className="filters" onSubmit={search}>
        <Field label="From hospital"><HospitalSelect hospitals={hospitals} value={form.hospital_id} onChange={set('hospital_id')} placeholder="Select hospital" required /></Field>
        <Field label="Need"><Select value={form.need_type} onChange={set('need_type')} options={options?.need_types || []} /></Field>
        {form.need_type === 'Resource' && (
          <Field label="Resource"><Select value={form.resource_name} onChange={set('resource_name')} placeholder="Select" required options={(options?.resource_catalog || []).map((c) => c.name)} /></Field>
        )}
        <Field label="Quantity"><input className="input" type="number" min={1} value={form.quantity} onChange={(e) => set('quantity')(e.target.value)} /></Field>
        <button type="submit" className="btn btn-primary" disabled={busy}>Search</button>
      </form>
      {result && (
        <div className="stack">
          <p className="small">{result.source_hospital_name} has <strong>{result.local_available}</strong> available locally
            {result.local_shortage ? ', which is not enough.' : ', which is enough; alternatives are shown for comparison.'}</p>
          <Candidates candidates={result.candidates} />
        </div>
      )}
    </Panel>
  );
}

function SavedRecommendations({ recs }) {
  const { run, busy } = useAction();
  const [deciding, setDeciding] = useState(null);
  const [moving, setMoving] = useState(null);
  const transfer = async () => {
    const r = moving;
    const res = await run(() => api.coordination.transfer({ patient_id: r.patient_id, to_hospital_id: r.to_hospital_id, recommendation_id: r.id }),
      (out) => out.message);
    if (res.ok) { setMoving(null); recs.reload({ silent: true }); }
  };
  const decide = async () => {
    const res = await run(() => api.coordination.decide(deciding.rec.id, { status: deciding.status }), `Recommendation ${deciding.status.toLowerCase()}.`);
    if (res.ok) { setDeciding(null); recs.reload({ silent: true }); }
  };
  return (
    <Panel title="Saved recommendations" flush>
      <AsyncBlock loading={recs.loading && !recs.data} error={recs.error} onRetry={recs.reload}>
        <DataTable rows={recs.data || []} emptyText="No recommendations saved yet." columns={[
          { key: 'created_at', label: 'Saved', render: (r) => <span className="small nowrap">{fmtDateTime(r.created_at)}</span> },
          { key: 'patient_name', label: 'Patient' },
          { key: 'need', label: 'Need', render: (r) => (r.need_type === 'Resource' ? `${r.need_detail} × ${r.quantity}` : r.need_type) },
          { key: 'route', label: 'From → to', render: (r) => <>{r.from_hospital_name}<div className="cell-sub">to {r.to_hospital_name} ({r.distance_km} km)</div></> },
          { key: 'score', label: 'Score', align: 'right' },
          { key: 'status', label: 'Status', render: (r) => <><StatusBadge value={r.transferred ? 'Transferred' : r.status} />{r.decision_note && <div className="cell-sub">{r.decision_note}</div>}</> },
          { key: 'actions', label: '', className: 'actions', render: (r) => (r.status === 'Rejected' || r.transferred ? null : (
            <>
              <button type="button" className="btn btn-sm btn-primary" onClick={() => setMoving(r)}>Transfer</button>
              {r.status === 'Proposed' && <>
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => setDeciding({ rec: r, status: 'Accepted' })}>Accept</button>
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => setDeciding({ rec: r, status: 'Rejected' })}>Reject</button>
              </>}
            </>
          )) },
        ]} />
      </AsyncBlock>
      <ConfirmDialog open={!!deciding} busy={busy} tone={deciding?.status === 'Rejected' ? 'danger' : 'primary'}
        title={deciding ? `${deciding.status === 'Accepted' ? 'Accept' : 'Reject'} recommendation` : ''}
        confirmLabel={deciding?.status === 'Accepted' ? 'Accept' : 'Reject'}
        message={deciding ? `${deciding.status === 'Accepted' ? 'Accept' : 'Reject'} the recommendation to use ${deciding.rec.to_hospital_name} for ${deciding.rec.patient_name}? This only records the decision; use Transfer to move the patient.` : ''}
        onConfirm={decide} onCancel={() => setDeciding(null)} />
      <ConfirmDialog open={!!moving} busy={busy} title="Transfer patient" confirmLabel="Transfer"
        message={moving ? `Move ${moving.patient_name} from ${moving.from_hospital_name} to ${moving.to_hospital_name} (${moving.distance_km} km)? Their bed is freed, a free bed of the right type at ${moving.to_hospital_name} is allocated, a free ambulance is dispatched, and this recommendation is marked Accepted.` : ''}
        onConfirm={transfer} onCancel={() => setMoving(null)} />
    </Panel>
  );
}
