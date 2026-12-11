import { useEffect, useState } from 'react';
import { api } from '../api/endpoints.js';
import { useDebounced } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAppData } from '../context/AppDataContext.jsx';
import { Field, HospitalSelect, Modal, Select } from './ui.jsx';
import { PriorityBadge } from './Badges.jsx';
import { toNumberOrNull } from '../utils/format.js';

const EMPTY = {
  full_name: '', age: '', gender: 'Male', condition: '', severity: 'Moderate', is_emergency: false,
  waiting_time_minutes: '0', spo2: '', heart_rate: '', hospital_id: '', required_bed_type: 'General', notes: '', status: 'Waiting',
};

const toForm = (p) => ({
  ...EMPTY, ...p,
  age: String(p.age), waiting_time_minutes: String(p.waiting_time_minutes),
  spo2: p.spo2 ?? '', heart_rate: p.heart_rate ?? '', hospital_id: String(p.hospital_id), notes: p.notes ?? '',
});

/** Add / edit patient with a live, server-computed priority preview. */
export default function PatientForm({ patient, onClose, onSaved }) {
  const isNew = !patient;
  const { options, hospitals } = useAppData();
  const { run, busy } = useAction();
  const [form, setForm] = useState(isNew ? EMPTY : toForm(patient));
  const [error, setError] = useState(null);
  const [preview, setPreview] = useState(null);
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  const scoring = useDebounced(JSON.stringify({
    age: form.age, severity: form.severity, is_emergency: form.is_emergency,
    waiting_time_minutes: form.waiting_time_minutes, spo2: form.spo2, heart_rate: form.heart_rate,
  }), 350);

  useEffect(() => {
    const s = JSON.parse(scoring);
    const age = toNumberOrNull(s.age);
    if (age === null || age < 0 || age > 120) { setPreview(null); return; }
    let cancelled = false;
    api.patients.preview({
      age, severity: s.severity, is_emergency: s.is_emergency,
      waiting_time_minutes: toNumberOrNull(s.waiting_time_minutes) ?? 0,
      spo2: toNumberOrNull(s.spo2), heart_rate: toNumberOrNull(s.heart_rate),
    }).then((r) => { if (!cancelled) setPreview(r); }).catch(() => { if (!cancelled) setPreview(null); });
    return () => { cancelled = true; };
  }, [scoring]);

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    if (!form.hospital_id) { setError('Select a hospital.'); return; }
    const payload = {
      full_name: form.full_name.trim(), age: Number(form.age), gender: form.gender, condition: form.condition.trim(),
      severity: form.severity, is_emergency: form.is_emergency,
      waiting_time_minutes: toNumberOrNull(form.waiting_time_minutes) ?? 0,
      spo2: toNumberOrNull(form.spo2), heart_rate: toNumberOrNull(form.heart_rate),
      hospital_id: Number(form.hospital_id), required_bed_type: form.required_bed_type,
      notes: form.notes.trim() || null,
    };
    if (!isNew && form.status !== patient.status) payload.status = form.status;
    // The server keeps waiting time counting up; only send it when staff actually changed it,
    // so saving other edits doesn't reset the clock to the value shown when the form opened.
    if (!isNew && form.waiting_time_minutes === String(patient.waiting_time_minutes)) delete payload.waiting_time_minutes;
    const res = await run(() => (isNew ? api.patients.create(payload) : api.patients.update(patient.id, payload)),
      (p) => (isNew ? `Patient ${p.patient_code} registered with ${p.priority_level} priority.` : 'Patient updated.'));
    if (res.ok) onSaved(res.data); else setError(res.error);
  };

  return (
    <Modal open title={isNew ? 'Register patient' : `Edit ${patient.full_name}`} onClose={onClose} width={860} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="patient-form" className="btn btn-primary" disabled={busy}>
          {busy ? 'Saving…' : isNew ? 'Register patient' : 'Save changes'}
        </button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <div className="grid-main-side">
        <form id="patient-form" className="form-grid" onSubmit={submit}>
          <Field label="Full name (fictional)" className="span-2">
            <input className="input" required minLength={2} maxLength={120} value={form.full_name} onChange={(e) => set('full_name')(e.target.value)} />
          </Field>
          <Field label="Age"><input className="input" type="number" required min={0} max={120} value={form.age} onChange={(e) => set('age')(e.target.value)} /></Field>
          <Field label="Gender"><Select value={form.gender} onChange={set('gender')} options={options?.genders || []} /></Field>
          <Field label="Condition" className="span-2">
            <input className="input" required minLength={2} maxLength={150} value={form.condition} onChange={(e) => set('condition')(e.target.value)} />
          </Field>
          <Field label="Severity"><Select value={form.severity} onChange={set('severity')} options={options?.severities || []} /></Field>
          <Field label="Waiting time (minutes)"><input className="input" type="number" min={0} max={10080} value={form.waiting_time_minutes} onChange={(e) => set('waiting_time_minutes')(e.target.value)} /></Field>
          <Field label="SpO₂ (%)" hint="Optional, 50–100"><input className="input" type="number" min={50} max={100} value={form.spo2} onChange={(e) => set('spo2')(e.target.value)} /></Field>
          <Field label="Heart rate (bpm)" hint="Optional, 20–250"><input className="input" type="number" min={20} max={250} value={form.heart_rate} onChange={(e) => set('heart_rate')(e.target.value)} /></Field>
          <Field label="Emergency" className="span-2">
            <label className="check"><input type="checkbox" checked={form.is_emergency} onChange={(e) => set('is_emergency')(e.target.checked)} /> Arrived as an emergency case</label>
          </Field>
          <Field label="Hospital">
            <HospitalSelect hospitals={hospitals} value={form.hospital_id} onChange={set('hospital_id')} placeholder="Select hospital" required />
          </Field>
          <Field label="Required bed"><Select value={form.required_bed_type} onChange={set('required_bed_type')} options={options?.required_bed_types || []} /></Field>
          {!isNew && (
            <Field label="Status" hint="Admission happens by allocating a bed on the Beds page.">
              <Select value={form.status} onChange={set('status')} options={options?.patient_statuses || []} />
            </Field>
          )}
          <Field label="Notes" className="span-2">
            <textarea className="textarea" maxLength={2000} value={form.notes} onChange={(e) => set('notes')(e.target.value)} />
          </Field>
        </form>
        <aside>
          <h3 style={{ marginBottom: 8 }}>Priority preview</h3>
          {preview ? (
            <>
              <div className="score-dial">
                <span className="big">{preview.score}</span><span className="muted">/ 100</span>
                <PriorityBadge level={preview.level} />
              </div>
              <ul className="reasons" style={{ marginTop: 8 }}>
                {preview.reasons.map((r, i) => (
                  <li key={i}><span className="pts">{r.points ? `+${r.points}` : '!'}</span><span>{r.detail}</span></li>
                ))}
              </ul>
              <p className="small muted" style={{ marginTop: 8 }}>Calculated by the backend with the same rules used when saving.</p>
            </>
          ) : <p className="muted small">Enter an age to see the score.</p>}
        </aside>
      </div>
    </Modal>
  );
}
