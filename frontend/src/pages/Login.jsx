import { useEffect, useRef, useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';
import client, { errorMessage } from '../api/client.js';
import LoginPanels from '../components/LoginPanels.jsx';
import heroObject from '../assets/hra-object.png';

const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

export default function Login({ onEnter }) {
  const { signIn, commit } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [going, setGoing] = useState(false);
  const [health, setHealth] = useState(null);
  const timer = useRef(null);

  // /health is public: shows whether the backend and database are up, and how many hospitals it serves.
  useEffect(() => {
    client.get('/health').then((r) => setHealth(r.data)).catch(() => setHealth({ status: 'down' }));
    return () => clearTimeout(timer.current);
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const session = await signIn(username, password);
      if (reducedMotion()) { commit(session); return; }
      setGoing(true); // button fills, form fades, the 3D cross zooms away
      timer.current = setTimeout(() => { onEnter?.(); commit(session); }, 1050); // then the doors open
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };

  const dbUp = health?.database === 'connected';
  return (
    <div className={`lp ${going ? 'go' : ''}`}>
      <header className="lp-nav">
        <div className="lp-logo"><span className="lp-mark" aria-hidden="true">
          <svg width="15" height="15" viewBox="0 0 18 18"><path d="M6.5 1h5v5.5H17v5h-5.5V17h-5v-5.5H1v-5h5.5z" fill="currentColor" /></svg>
        </span>HRA</div>
        <div className="lp-status">
          {health && <span><i className={dbUp ? 'ok' : 'down'} />{dbUp ? 'Database connected' : 'Backend offline'}</span>}
          {health?.version && <span>v{health.version.split('-')[0]}</span>}
        </div>
      </header>

      <LoginPanels id="login" />
      <img className="lp-obj" src={heroObject} alt="" aria-hidden="true" />

      <main className="lp-body">
        <form className="lp-form" onSubmit={submit}>
          <span className="hex-tag"><i />Staff sign in</span>
          <h1>Every bed.<br />Every patient.<br />On time.</h1>
          <p className="lp-sub">Sign in to see live beds, doctors and resources across your hospital network.</p>
          <label className="lp-field"><span>Username</span>
            <input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required autoFocus />
          </label>
          <label className="lp-field"><span>Password</span>
            <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </label>
          {error && <div className="notice danger">{error}</div>}
          <button className="lp-btn" type="submit" disabled={busy}>
            <span>{going ? 'Welcome' : busy ? 'Signing in…' : 'Log in'} <ArrowRight size={16} /></span>
          </button>
          <p className="lp-hint">Roles: admin · staff · viewer. Accounts are created by an admin.</p>
        </form>
      </main>

      <div className="lp-tags" aria-hidden="true">
        {dbUp && <span className="hex-tag" style={{ left: '63%', top: '16%' }}>Live · PostgreSQL</span>}
        <span className="hex-tag on-red" style={{ right: '3.5%', top: '70%' }}>7-day shortage forecast</span>
        {health?.hospitals > 0 && <span className="hex-tag" style={{ left: '58%', bottom: '6%' }}>{health.hospitals} hospitals connected</span>}
      </div>
    </div>
  );
}
