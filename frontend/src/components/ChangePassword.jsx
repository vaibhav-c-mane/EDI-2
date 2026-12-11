import { useState } from 'react';
import { api } from '../api/endpoints.js';
import { useAction } from '../hooks/useAction.js';
import { Field, Modal } from './ui.jsx';

/** Any signed-in user changes their own password. The current one is checked by the server. */
export default function ChangePassword({ open, onClose }) {
  const { run, busy } = useAction();
  const [form, setForm] = useState({ current: '', next: '', repeat: '' });
  const [error, setError] = useState('');
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const close = () => { setForm({ current: '', next: '', repeat: '' }); setError(''); onClose(); };

  const save = async () => {
    if (form.next.length < 8) { setError('The new password needs at least 8 characters.'); return; }
    if (form.next !== form.repeat) { setError('The two new passwords do not match.'); return; }
    setError('');
    const res = await run(() => api.users.changeMyPassword(form.current, form.next), 'Password changed.');
    if (res.ok) close();
  };

  return (
    <Modal open={open} title="Change password" onClose={close} width={420} footer={(
      <>
        <button type="button" className="btn" onClick={close} disabled={busy}>Cancel</button>
        <button type="button" className="btn btn-primary" onClick={save} disabled={busy || !form.current || !form.next}>
          {busy ? 'Saving…' : 'Change password'}
        </button>
      </>
    )}>
      <div style={{ display: "grid", gap: 12 }}>
        <Field label="Current password"><input className="input" type="password" autoComplete="current-password" value={form.current} onChange={set('current')} /></Field>
        <Field label="New password" hint="At least 8 characters"><input className="input" type="password" autoComplete="new-password" value={form.next} onChange={set('next')} /></Field>
        <Field label="Repeat new password" error={error}><input className="input" type="password" autoComplete="new-password" value={form.repeat} onChange={set('repeat')} /></Field>
      </div>
    </Modal>
  );
}
