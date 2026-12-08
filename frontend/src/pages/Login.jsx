import { useState } from 'react';
import { useAuth } from '../context/AuthContext.jsx';
import { errorMessage } from '../api/client.js';
import Art from '../components/Art.jsx';
import Logo, { LogoMark } from '../components/Logo.jsx';

export default function Login() {
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(username, password);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-page">
      <section className="login-art">
        <Art dark />
        <div className="brand"><Logo light /></div>
        <div>
          <h1>Healthcare Resource Allocation</h1>
          <p>Prioritise patients, allocate beds and resources, and see shortages coming with live demand forecasts across your hospital network.</p>
        </div>
      </section>
      <div className="login-form-wrap">
        <form className="login-form" onSubmit={submit}>
          <div>
            <div style={{ marginBottom: 18 }}><LogoMark size={48} /></div>
            <h1>Welcome back</h1>
            <p className="muted" style={{ marginTop: 6 }}>Sign in to continue to the dashboard.</p>
          </div>
          <label className="field"><span className="label">Username</span>
            <input className="input" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
          </label>
          <label className="field"><span className="label">Password</span>
            <input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </label>
          {error && <div className="notice danger">{error}</div>}
          <button className="btn btn-primary" type="submit" disabled={busy} style={{ padding: '11px 16px' }}>{busy ? 'Signing in…' : 'Sign in'}</button>
          <p className="small muted">Accounts are created by an admin. The first admin comes from ADMIN_USERNAME / ADMIN_PASSWORD when the database is initialised.</p>
        </form>
      </div>
    </div>
  );
}
