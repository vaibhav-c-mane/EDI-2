import { useState } from 'react';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAction } from '../hooks/useAction.js';
import { useAuth } from '../context/AuthContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { fmtDateTime } from '../utils/format.js';
import { AsyncBlock, ConfirmDialog, Field, Modal, PageHeader, Panel, Select } from '../components/ui.jsx';

const ROLES = ['admin', 'staff', 'viewer'];
const ROLE_TEXT = { admin: 'Full access and user management', staff: 'Can read and change data', viewer: 'Read only' };

/** Admin only: hospital accounts are created by the admin (no self sign-up), and a forgotten
 *  password is reset here, because a hashed password can never be read back. */
export default function Users() {
  const { user } = useAuth();
  const { data, loading, error, reload } = useApi(() => api.users.list(), []);
  const { run, busy } = useAction();
  const [adding, setAdding] = useState(false);
  const [resetting, setResetting] = useState(null);
  const [deleting, setDeleting] = useState(null);

  if (user?.role !== 'admin') {
    return <><PageHeader title="Users" /><Panel><p>Only an admin can manage user accounts.</p></Panel></>;
  }

  const remove = async () => {
    const res = await run(() => api.users.remove(deleting.id), `${deleting.username} removed.`);
    if (res.ok) { setDeleting(null); reload({ silent: true }); }
  };

  return (
    <>
      <PageHeader title="Users" description="Hospital staff accounts. There is no self sign-up: the admin creates each account and resets a forgotten password. Passwords are stored only as salted hashes, so nobody can read them.">
        <button type="button" className="btn btn-primary" onClick={() => setAdding(true)}>Add user</button>
      </PageHeader>
      <Panel flush>
        <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
          <DataTable rows={data || []} emptyText="No users yet." columns={[
            { key: 'username', label: 'Username', render: (u) => <><div className="cell-main">{u.username}</div>{u.full_name && <div className="cell-sub">{u.full_name}</div>}</> },
            { key: 'role', label: 'Role', render: (u) => <><span className={`badge ${u.role === 'admin' ? 'badge-info' : u.role === 'viewer' ? 'badge-muted' : 'badge-ok'}`}>{u.role}</span><div className="cell-sub">{ROLE_TEXT[u.role]}</div></> },
            { key: 'actions', label: '', className: 'actions', render: (u) => (
              <>
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => setResetting(u)}>Reset password</button>
                {u.username !== user.username && <button type="button" className="btn btn-sm btn-ghost" onClick={() => setDeleting(u)}>Remove</button>}
              </>
            ) },
          ]} />
        </AsyncBlock>
      </Panel>
      <Activity />
      {adding && <AddUser onClose={() => setAdding(false)} onSaved={() => { setAdding(false); reload({ silent: true }); }} />}
      {resetting && <ResetPassword target={resetting} onClose={() => setResetting(null)} />}
      <ConfirmDialog open={!!deleting} tone="danger" title="Remove user" confirmLabel="Remove" busy={busy}
        message={deleting ? `Remove the account ${deleting.username}? They will no longer be able to log in.` : ''}
        onConfirm={remove} onCancel={() => setDeleting(null)} />
    </>
  );
}

function AddUser({ onClose, onSaved }) {
  const { run, busy } = useAction();
  const [form, setForm] = useState({ username: '', full_name: '', role: 'staff', password: '' });
  const [error, setError] = useState(null);
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }));
  const submit = async (e) => {
    e.preventDefault();
    const res = await run(() => api.users.create({ ...form, username: form.username.trim(), full_name: form.full_name.trim() }),
      `Account ${form.username.trim()} created.`);
    if (res.ok) onSaved(); else setError(res.error);
  };
  return (
    <Modal open title="Add user" onClose={onClose} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="user-form" className="btn btn-primary" disabled={busy}>Add user</button>
      </>
    )}>
      {error && <div className="notice danger modal-error">{error}</div>}
      <form id="user-form" className="form-grid" onSubmit={submit}>
        <Field label="Username"><input className="input" required minLength={3} maxLength={60} value={form.username} onChange={(e) => set('username')(e.target.value)} /></Field>
        <Field label="Full name"><input className="input" maxLength={120} value={form.full_name} onChange={(e) => set('full_name')(e.target.value)} /></Field>
        <Field label="Role" hint={ROLE_TEXT[form.role]}><Select value={form.role} onChange={set('role')} options={ROLES} /></Field>
        <Field label="First password" hint="At least 8 characters; they can change it after logging in"><input className="input" type="password" autoComplete="new-password" required minLength={8} value={form.password} onChange={(e) => set('password')(e.target.value)} /></Field>
      </form>
    </Modal>
  );
}

function ResetPassword({ target, onClose }) {
  const { run, busy } = useAction();
  const [password, setPassword] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    const res = await run(() => api.users.resetPassword(target.id, password), `New password set for ${target.username}.`);
    if (res.ok) onClose();
  };
  return (
    <Modal open title={`Reset password for ${target.username}`} onClose={onClose} width={420} footer={(
      <>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
        <button type="submit" form="reset-form" className="btn btn-primary" disabled={busy || password.length < 8}>Set new password</button>
      </>
    )}>
      <p className="small muted" style={{ marginBottom: 12 }}>The old password cannot be shown, because only its hash is stored. Set a new one and give it to the user; they can change it from the account menu.</p>
      <form id="reset-form" onSubmit={submit}>
        <Field label="New password" hint="At least 8 characters"><input className="input" type="password" autoComplete="new-password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
      </form>
    </Modal>
  );
}

/** Audit trail: every change made through the app, with who made it and when. */
function Activity() {
  const [who, setWho] = useState('');
  const { data, loading, error, reload } = useApi(() => api.users.activity({ limit: 100, username: who }), [who]);
  const users = [...new Set((data || []).map((a) => a.username))];
  return (
    <Panel className="panel-gap" title="Recent activity" description="Who changed what, newest first. Every allocation, transfer, discharge, alert and account change is recorded with the user who made it; viewing pages is not."
      actions={<Select value={who} onChange={setWho} placeholder="All users" options={who && !users.includes(who) ? [who, ...users] : users} />} flush>
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        <DataTable rows={data || []} emptyText="No changes recorded yet." columns={[
          { key: 'created_at', label: 'When', render: (a) => <span className="small nowrap">{fmtDateTime(a.created_at)}</span> },
          { key: 'username', label: 'User', render: (a) => <>{a.username}<div className="cell-sub">{a.role}</div></> },
          { key: 'action', label: 'Action' },
          { key: 'path', label: 'Record', render: (a) => <span className="small muted">{a.method} {a.path.replace('/api', '')}</span> },
        ]} />
      </AsyncBlock>
    </Panel>
  );
}
