import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Area, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, Pie, PieChart, ReferenceDot,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import {
  ArrowRight, ArrowUpRight, BedDouble, ChevronLeft, ChevronRight, Clock, Hourglass, Plus, RefreshCw,
  Stethoscope, TrendingUp, Users,
} from 'lucide-react';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { useAuth } from '../context/AuthContext.jsx';
import { AsyncBlock, Panel } from '../components/ui.jsx';
import Art from '../components/Art.jsx';
import CountUp from '../components/CountUp.jsx';
import { fmtMinutes, shortName } from '../utils/format.js';
import { C, PRIORITY_COLORS } from '../utils/colors.js';

const SEVERITIES = ['All', 'Mild', 'Moderate', 'Severe', 'Critical'];
const SEV_RANK = { Mild: 0, Moderate: 1, Severe: 2, Critical: 3 };
const RANGES = [
  { key: '7D', days: 7, label: 'Week' },
  { key: '30D', days: 30, label: 'Month' },
  { key: '90D', days: 91, label: 'Quarter', weekly: true },
];

const round = (v) => Math.round(Number(v) || 0);

/** false on the first paint, true right after: lets gauges animate up from 0. */
function useMounted() {
  const [m, setM] = useState(false);
  useEffect(() => { const id = requestAnimationFrame(() => setM(true)); return () => cancelAnimationFrame(id); }, []);
  return m;
}
const pctOf = (a, b) => (b ? Math.round((a / b) * 100) : 0);

function greeting() {
  const h = new Date().getHours();
  if (h < 5) return 'Good night';
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}

function timeAgo(value) {
  if (!value) return '';
  const mins = Math.max(0, Math.round((Date.now() - new Date(value).getTime()) / 60000));
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins} min ago`;
  const h = Math.round(mins / 60);
  if (h < 24) return `${h} h ago`;
  return `${Math.round(h / 24)} d ago`;
}

export default function Dashboard() {
  const { data, loading, error, reload } = useApi(() => api.dashboard(), []);
  const forecast = useApi(() => api.predictionLive(), []);
  const { user } = useAuth();

  return (
    <>
      <div className="welcome">
        <div>
          <h1>{greeting()}, <span className="grad" style={{ textTransform: 'capitalize' }}>{user?.username || 'there'}</span></h1>
          <p>
            {data
              ? `${data.kpis.active_patients} active patients across ${data.kpis.total_hospitals} hospitals · ${data.kpis.open_alerts} open alerts · live from PostgreSQL.`
              : 'Here is the live picture of your hospital network.'}
          </p>
        </div>
        <div className="row no-print">
          <span className="pill-note"><span className="live-dot" /> Live · updated {new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}</span>
          <button type="button" className="btn" onClick={() => { reload(); forecast.reload({ silent: true }); }}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        {data && <DashboardBody data={data} forecast={forecast} />}
      </AsyncBlock>
    </>
  );
}

function DashboardBody({ data, forecast }) {
  return (
    <div className="dash-in">
      <div className="dash-top">
        <Hero data={data} />
        <div className="dash-right">
          <StatCards data={data} />
          <AdmissionTrend trend={data.census_trend} />
        </div>
      </div>
      <DarkBand data={data} forecast={forecast.data} />
      <ForecastStrip forecast={forecast} />
      <NetworkDetail data={data} />
    </div>
  );
}

/* ---------------------------------------------------------------- hero */
function ArcGauge({ value }) {
  // semicircle gauge, 0–100
  const mounted = useMounted();
  const r = 34; const len = Math.PI * r;
  const v = mounted ? Math.max(0, Math.min(100, value)) : 0;
  return (
    <svg width="84" height="48" viewBox="0 0 84 48" aria-hidden="true">
      <defs>
        <linearGradient id="arcG" x1="0" x2="1"><stop offset="0" stopColor="#2fc19a" /><stop offset="1" stopColor="#3d7cf5" /></linearGradient>
      </defs>
      <path d="M8 42 A34 34 0 0 1 76 42" fill="none" stroke="rgba(16,16,16,0.08)" strokeWidth="7" strokeLinecap="round" />
      <path d="M8 42 A34 34 0 0 1 76 42" fill="none" stroke="url(#arcG)" strokeWidth="7" strokeLinecap="round"
        strokeDasharray={`${(v / 100) * len} ${len}`} style={{ transition: 'stroke-dasharray 0.8s' }} />
    </svg>
  );
}

function Hero({ data }) {
  const { patient_status: ps, care, hospital_performance: hp } = data;
  const active = ps.Waiting + ps.Admitted;
  const inBed = pctOf(ps.Admitted, active);
  const totalAll = ps.Waiting + ps.Admitted + ps.Discharged;
  const cov = round(care.priority_coverage_pct);
  const util = round(care.bed_utilization_pct);
  const ring = 2 * Math.PI * 90;
  const mounted = useMounted();
  const m = (v) => (mounted ? v : 0);
  const groups = [
    { key: 'Waiting', label: 'Waiting', to: '/patients?status=Waiting' },
    { key: 'Admitted', label: 'Admitted', to: '/patients?status=Admitted' },
    { key: 'Discharged', label: 'Discharged', to: '/patients?status=Discharged' },
  ];
  return (
    <section className="hero" aria-label="Care indicators">
      <Art />
      <div className="hero-metrics">
        <div>
          <div className="hero-label">Patients in a bed</div>
          <div className="hero-sub">Admitted share of active patients</div>
          <div className="gauge">
            <ArcGauge value={inBed} />
            <div className="hero-value"><CountUp value={inBed} /><small>/100%</small></div>
          </div>
        </div>
        <div>
          <div className="hero-label">Bed utilisation</div>
          <div className="hero-sub">{care.bed_occupied} of {care.beds_in_service} in-service beds occupied</div>
          <div className="linear-gauge" role="meter" aria-valuenow={util} aria-valuemin={0} aria-valuemax={100} aria-label="Bed utilisation">
            <div className="track" />
            <div className="fill" style={{ width: `${m(util)}%` }} />
            <div className="knob" style={{ left: `${m(util)}%` }} />
            <div className="ticks"><span>0</span><span>50</span><span>100</span></div>
          </div>
          <div className="hero-value" style={{ marginTop: 2 }}><CountUp value={util} /><small>/100%</small></div>
        </div>
      </div>

      <div className="hero-center">
        <Link to="/patients?priority_level=Critical" className="efficiency" style={{ color: 'inherit', textDecoration: 'none' }}
          title="Critical and high priority patients who already hold a bed">
          <span className="orbit" aria-hidden="true" />
          <svg viewBox="0 0 200 200" aria-hidden="true">
            <defs><linearGradient id="effG" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#1fbf9a" /><stop offset="0.55" stopColor="#2f7cf6" /><stop offset="1" stopColor="#7a5cf5" /></linearGradient></defs>
            <circle cx="100" cy="100" r="90" fill="none" stroke="rgba(255,255,255,0.65)" strokeWidth="2" strokeDasharray="2 5" />
            <circle cx="100" cy="100" r="90" fill="none" stroke="url(#effG)" strokeWidth="4" strokeLinecap="round"
              strokeDasharray={`${(m(cov) / 100) * ring} ${ring}`} transform="rotate(-90 100 100)" style={{ transition: 'stroke-dasharray 0.9s' }} />
          </svg>
          <div>
            <strong><CountUp value={cov} /><small>%</small></strong>
            <span>Care efficiency</span>
            <span style={{ marginTop: 0, fontSize: '0.66rem' }}>{care.priority_admitted}/{care.priority_active} urgent in a bed</span>
          </div>
        </Link>
      </div>

      <div className="hero-breakdown glass">
        {groups.map((g) => {
          const max = Math.max(1, ...hp.map((h) => h.status[g.key] || 0));
          return (
            <Link key={g.key} to={g.to} title={`${g.label} patients per hospital`}>
              <div className="hb-label">{g.label}:<b>{pctOf(ps[g.key], totalAll)}%</b> <span className="muted">({ps[g.key]})</span></div>
              <div className="micro-bars" aria-hidden="true">
                {hp.flatMap((h) => {
                  const v = h.status[g.key] || 0;
                  // each hospital = a small cluster of bars, height ∝ its count
                  return [0.55, 1, 0.75].map((f, i) => (
                    <i key={`${h.hospital_id}-${i}`} className={v === 0 ? 'dim' : ''}
                      style={{ height: `${mounted ? Math.max(8, (v / max) * 100 * f) : 4}%`, transitionDelay: `${i * 40}ms` }} />
                  ));
                })}
              </div>
            </Link>
          );
        })}
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------- stat cards */
function smoothPath(pts) {
  if (pts.length < 2) return '';
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 0; i < pts.length - 1; i += 1) {
    const p0 = pts[i - 1] || pts[i]; const p1 = pts[i]; const p2 = pts[i + 1]; const p3 = pts[i + 2] || p2;
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += ` C${c1[0].toFixed(1)},${c1[1].toFixed(1)} ${c2[0].toFixed(1)},${c2[1].toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;
  }
  return d;
}

function Sparkline({ values, color = '#171717', label }) {
  const w = 130; const h = 44; const pad = 5;
  if (!values || values.length < 2) return <div className="spark" />;
  const min = Math.min(...values); const max = Math.max(...values);
  const span = max - min || 1;
  const pts = values.map((v, i) => [pad + (i / (values.length - 1)) * (w - 2 * pad), h - pad - ((v - min) / span) * (h - 2 * pad)]);
  const last = pts[pts.length - 1]; const first = pts[0];
  return (
    <svg className="spark" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" role="img" aria-label={label}>
      <line x1={pad} x2={w - pad} y1={h - pad} y2={h - pad} stroke="#e3e5e0" strokeDasharray="2 3" />
      <path className="spark-line" pathLength="1" d={smoothPath(pts)} fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
      <circle cx={first[0]} cy={first[1]} r="2.6" fill="#fff" stroke="#171717" strokeWidth="1.2" vectorEffect="non-scaling-stroke" />
      <circle cx={last[0]} cy={last[1]} r="3.2" fill="#171717" />
    </svg>
  );
}

function StatCard({ title, icon: Icon, tone, value, chip, chipLight, foot, to, children }) {
  return (
    <article className="stat-card">
      <div className="stat-head">
        <span className={`stat-icon ${tone}`}><Icon size={15} strokeWidth={2} /></span>
        <span className="stat-title">{title}</span>
        <Link to={to} className="stat-more" aria-label={`Open ${title}`}><ArrowUpRight size={16} /></Link>
      </div>
      <div className="stat-body">
        <div>
          <div className="stat-value">{typeof value === 'number' ? <CountUp value={value} /> : value}{chip && <span className={`stat-chip ${chipLight ? 'light' : ''}`}>{chip}</span>}</div>
          {foot && <div className="stat-foot">{foot}</div>}
        </div>
        {children}
      </div>
    </article>
  );
}

function StatCards({ data }) {
  const k = data.kpis; const d = data.doctors;
  const last14 = data.census_trend.slice(-14);
  const demand = last14.map((r) => r.occupied + r.waiting);
  const free = last14.map((r) => r.capacity - r.occupied);
  const waiting = last14.map((r) => r.waiting);
  const bedsFree = k.general_beds_available + k.icu_beds_available;
  return (
    <>
      <StatCard title="Total patients" icon={Users} tone="blue" value={k.total_patients} chip={`${k.active_patients} active`}
        foot={`${k.critical_patients} critical · ${k.high_priority_patients} high`} to="/patients">
        <Sparkline values={demand} color="#3d7cf5" label="Bed demand, last 14 days" />
      </StatCard>
      <StatCard title="Available beds" icon={BedDouble} tone="green" value={bedsFree} chip={`ICU ${k.icu_beds_available}`} chipLight
        foot={`of ${k.general_beds_total + k.icu_beds_total} beds`} to="/beds">
        <Sparkline values={free} color="#2fc19a" label="Free beds, last 14 days" />
      </StatCard>
      <StatCard title="Duty doctors" icon={Stethoscope} tone="violet" value={d.on_duty} chip={`${d.available} free`} chipLight
        foot={`${d.busy} busy · ${d.off_duty} off duty`} to="/staff">
        <div style={{ width: '46%', maxWidth: 130 }} className="duty-wrap">
          <div className="duty-bar" style={{ width: '100%' }} title={`${d.available} available, ${d.busy} busy, ${d.off_duty} off duty`}>
            <span style={{ width: `${pctOf(d.available, d.total)}%`, background: '#2fc19a' }} />
            <span style={{ width: `${pctOf(d.busy, d.total)}%`, background: '#f5934a' }} />
            <span style={{ width: `${pctOf(d.off_duty, d.total)}%`, background: 'rgba(16,16,16,0.12)' }} />
          </div>
          <div className="small muted" style={{ fontSize: '0.68rem' }}>{pctOf(d.on_duty, d.total)}% of {d.total} on shift</div>
        </div>
      </StatCard>
      <StatCard title="Waiting queue" icon={Hourglass} tone="orange" value={k.waiting_patients}
        chip={data.care.avg_wait_minutes ? `${fmtMinutes(data.care.avg_wait_minutes)} avg` : 'no wait'} chipLight
        foot="patients waiting for a bed" to="/patients?status=Waiting">
        <Sparkline values={waiting} color="#f5934a" label="Waiting patients, last 14 days" />
      </StatCard>
    </>
  );
}

/* ---------------------------------------------------------------- admission trend */
function bucket(rows, range) {
  if (!range.weekly) return rows;
  const out = [];
  for (let i = 0; i < rows.length; i += 7) {
    const chunk = rows.slice(i, i + 7);
    out.push({ date: chunk[0].date, new_arrivals: chunk.reduce((s, r) => s + r.new_arrivals, 0) });
  }
  return out;
}

function TrendTip({ active, payload, range }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="dark-tip">
      <div className="muted">{range.weekly ? `Week of ${p.full}` : p.full}</div>
      <b>{p.current}</b> arrivals{p.previous !== undefined && <span className="muted"> · prev {p.previous}</span>}
    </div>
  );
}

function AdmissionTrend({ trend }) {
  const [rangeKey, setRangeKey] = useState('7D');
  const range = RANGES.find((r) => r.key === rangeKey);
  const series = useMemo(() => {
    const cur = bucket(trend.slice(-range.days), range);
    const prev = bucket(trend.slice(-2 * range.days, -range.days), range);
    return cur.map((r, i) => {
      const d = new Date(`${r.date}T00:00:00`);
      const isToday = !range.weekly && r.date === new Date().toLocaleDateString('en-CA');
      return {
        label: isToday ? 'Today' : range.key === '7D' ? d.toLocaleDateString('en-IN', { weekday: 'short' }) : d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }),
        full: `${d.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })}${isToday ? ' (so far today)' : ''}`,
        current: r.new_arrivals,
        previous: prev.length === cur.length ? prev[i]?.new_arrivals : undefined,
      };
    });
  }, [trend, range]);
  const peak = series.reduce((m, r) => (r.current > (m?.current ?? -1) ? r : m), null);
  const total = series.reduce((s, r) => s + r.current, 0);
  const prevTotal = series.reduce((s, r) => s + (r.previous || 0), 0);
  const change = prevTotal ? Math.round(((total - prevTotal) / prevTotal) * 1000) / 10 : null;

  return (
    <section className="trend-card" aria-label="Patient admission trend">
      <div className="trend-head">
        <h2>Patient admission trend</h2>
        <div className="seg" role="tablist" aria-label="Range">
          {RANGES.map((r) => (
            <button key={r.key} type="button" role="tab" aria-selected={r.key === rangeKey} className={r.key === rangeKey ? 'on' : ''}
              onClick={() => setRangeKey(r.key)}>{r.label}</button>
          ))}
        </div>
      </div>
      <div className="trend-legend">
        <span><i />This {range.label.toLowerCase()}: <b style={{ color: 'var(--ink)' }}>{total}</b> new arrivals</span>
        <span><i className="dash" />Previous {range.label.toLowerCase()}{change !== null && ` (${change > 0 ? '+' : ''}${change}%)`}</span>
      </div>
      {series.length === 0 ? <div className="state">No daily census yet. Open the Demand forecast page once to record today.</div> : (
        <div className="trend-box">
          <ResponsiveContainer>
            <ComposedChart data={series} margin={{ top: 22, right: 8, left: -18, bottom: 0 }}>
              <defs>
                <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#3d7cf5" stopOpacity={0.35} />
                  <stop offset="100%" stopColor="#3d7cf5" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: C.axis }} axisLine={false} tickLine={false} interval="preserveStartEnd" minTickGap={14} />
              <YAxis tick={{ fontSize: 11, fill: C.axis }} axisLine={false} tickLine={false} allowDecimals={false} />
              <Tooltip content={<TrendTip range={range} />} cursor={{ stroke: '#3d7cf5', strokeWidth: 10, strokeOpacity: 0.12 }} />
              <Area type="monotone" dataKey="current" name="This period" stroke="#3d7cf5" strokeWidth={2.2} fill="url(#trendFill)" isAnimationActive={false}
                activeDot={{ r: 5, fill: '#171717', stroke: '#fff', strokeWidth: 2 }} />
              <Line type="monotone" dataKey="previous" name="Previous period" stroke="#9aa7bf" strokeWidth={1.6} strokeDasharray="5 5" dot={false} isAnimationActive={false} />
              {peak && (
                <ReferenceDot x={peak.label} y={peak.current} r={4} fill="#171717" stroke="#fff" strokeWidth={2}
                  label={{ value: peak.current, position: 'top', fill: '#171717', fontSize: 11, fontWeight: 600, offset: 10 }} />
              )}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}

/* ---------------------------------------------------------------- dark band */
function DarkBand({ data, forecast }) {
  return (
    <section className="dark-band" aria-label="Clinical overview">
      <PatientConditions conditions={data.conditions} />
      <div className="band-dept"><HospitalPerformance hospitals={data.hospital_performance} /></div>
      <CriticalAlerts alerts={data.recent_alerts} forecast={forecast} />
    </section>
  );
}

function PatientConditions({ conditions }) {
  const [sev, setSev] = useState(0);
  const navigate = useNavigate();
  const level = SEVERITIES[sev];
  const tags = useMemo(() => {
    const rows = level === 'All' ? conditions : conditions.filter((c) => c.severity === level);
    const map = new Map();
    rows.forEach((c) => {
      const cur = map.get(c.condition) || { condition: c.condition, count: 0, severity: c.severity };
      cur.count += c.count;
      if (SEV_RANK[c.severity] > SEV_RANK[cur.severity]) cur.severity = c.severity;
      map.set(c.condition, cur);
    });
    return [...map.values()].sort((a, b) => SEV_RANK[b.severity] - SEV_RANK[a.severity] || b.count - a.count);
  }, [conditions, level]);
  const shown = tags.slice(0, 9);
  const patients = tags.reduce((s, t) => s + t.count, 0);
  const pos = (i) => `calc(6px + (100% - 12px) * ${i / (SEVERITIES.length - 1)})`;
  const query = level === 'All' ? '' : `?severity=${level}`;

  return (
    <div>
      <div className="band-title"><h2>Patient conditions</h2><Link to={`/patients${query}`}>All <ArrowRight size={13} /></Link></div>
      <div className="dark-card">
        <div className="tag-cloud">
          {shown.length === 0 && <span className="dark-empty">No active patients at this severity.</span>}
          {shown.map((t) => (
            <Link key={t.condition} className="sym-tag" to={`/patients?search=${encodeURIComponent(t.condition)}`}
              title={`${t.count} active patient(s), worst severity ${t.severity}`}>
              <i className={`sev-${t.severity}`} />{t.condition}<em>×{t.count}</em>
            </Link>
          ))}
          {tags.length > shown.length && (
            <Link className="sym-tag" to={`/patients${query}`}>+{tags.length - shown.length} more</Link>
          )}
        </div>
        <div className="severity">
          <div className="severity-label"><span>Severity level: <b>{level}</b></span><span>{patients} patients</span></div>
          <div className="sev-slider">
            <div className="rail" />
            <div className="rail-fill" style={{ width: `calc((100% - 12px) * ${sev / (SEVERITIES.length - 1)})` }} />
            {SEVERITIES.map((s, i) => (
              <button key={s} type="button" aria-label={`Show ${s}`} aria-pressed={i === sev} title={s}
                className={i === sev ? 'current' : i < sev ? 'passed' : ''} style={{ left: pos(i) }} onClick={() => setSev(i)} />
            ))}
          </div>
          <div className="sev-ticks">{SEVERITIES.map((s) => <span key={s}>{s}</span>)}</div>
        </div>
        <div className="band-actions">
          <button type="button" className="btn btn-sm btn-dark" onClick={() => navigate(`/patients${query}`)}>View patients</button>
          <span className="spacer" />
          <Link to="/patients?new=1" className="round-dark" aria-label="Register a patient" title="Register a patient"><Plus size={15} /></Link>
        </div>
      </div>
    </div>
  );
}

function HospitalPerformance({ hospitals }) {
  const sorted = useMemo(() => [...hospitals].sort((a, b) => b.occupancy_pct - a.occupancy_pct), [hospitals]);
  const [start, setStart] = useState(0);
  const per = 3;
  const page = sorted.slice(start, start + per);
  return (
    <div>
      <div className="band-title">
        <h2>Hospital performance</h2>
        <div className="dept-nav">
          <button type="button" className="round-dark" aria-label="Previous hospitals" disabled={start === 0}
            onClick={() => setStart((s) => Math.max(0, s - 1))}><ChevronLeft size={15} /></button>
          <button type="button" className="round-dark" aria-label="Next hospitals" disabled={start + per >= sorted.length}
            onClick={() => setStart((s) => Math.min(sorted.length - per, s + 1))}><ChevronRight size={15} /></button>
        </div>
      </div>
      <div className="dept-row">
        {page.map((h) => {
          const occ = round(h.occupancy_pct);
          const state = occ >= 90 ? 'full' : occ >= 70 ? 'busy' : 'ok';
          return (
            <Link key={h.hospital_id} to={`/hospitals/${h.hospital_id}`} className={`dept-card ${state}`}
              title={`${h.hospital}: ${h.occupied} of ${h.beds_in_service} in-service beds occupied`}>
              <div className="dept-name">{h.hospital.replace(/ Hospital$/, '')}</div>
              <div className="dept-pct"><CountUp value={round(h.occupancy_pct)} /><small>%</small></div>
              <div className="dept-cap">Occupancy</div>
              <div className="dept-meta">
                <span><Users size={12} /> {h.active_patients} patients</span>
                <span><Clock size={12} /> {h.waiting_patients ? `${fmtMinutes(h.avg_wait_minutes)} wait` : 'no queue'}</span>
              </div>
            </Link>
          );
        })}
      </div>
      <div className="small" style={{ color: 'var(--dark-muted)', marginTop: 10, fontSize: '0.72rem' }}>
        Showing {start + 1}–{Math.min(start + per, sorted.length)} of {sorted.length}, busiest first · wait = average of patients still waiting
      </div>
    </div>
  );
}

function CriticalAlerts({ alerts, forecast }) {
  const SEV_W = { Critical: 78, Warning: 58, Info: 40 };
  const items = alerts.map((a) => ({
    key: `a${a.id}`, sev: a.severity, cat: a.severity, title: a.title, sub: a.hospital_name, when: timeAgo(a.created_at), width: SEV_W[a.severity] || 40,
  }));
  // Conformal shortage alerts from the live forecast (research gap 2) join the list.
  (forecast?.hospitals || []).forEach((h) => {
    ['icu', 'general'].forEach((ward) => {
      const p = h.wards?.[ward]?.p_shortage_within_days?.['3'];
      if (p?.alert) {
        items.push({
          key: `f${h.hospital_id}${ward}`, sev: 'Forecast', cat: 'Forecast',
          title: `${ward === 'icu' ? 'ICU' : 'General'} shortage likely in 3 days`,
          sub: `${shortName(h.hospital_name)} · p = ${Math.round(p.probability * 100)}%`, when: 'next 3 d',
          width: Math.round(p.probability * 100),
        });
      }
    });
  });
  const shown = items.slice(0, 6);
  return (
    <div>
      <div className="band-title"><h2>Critical alerts</h2><Link to="/alerts">All <ArrowRight size={13} /></Link></div>
      <div className="alert-list">
        {shown.length === 0 && <div className="dark-empty">No open alerts. Every hospital is within its thresholds.</div>}
        {shown.map((a) => (
          <Link key={a.key} to={a.sev === 'Forecast' ? '/prediction' : '/alerts'} className="alert-row">
            <span className="glow" style={{ width: `${a.width}%` }} />
            <span className={`sev ${a.sev}`} />
            <span className="txt"><b>{a.title}</b><span>{a.sub}</span></span>
            <span className={`cat ${a.cat}`}>{a.cat}</span>
            <span className="when">{a.when}</span>
          </Link>
        ))}
        {items.length > shown.length && <Link to="/alerts" className="band-link">+{items.length - shown.length} more alerts</Link>}
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- forecast strip */
function ForecastStrip({ forecast }) {
  const { data, loading, error } = forecast;
  return (
    <>
      <div className="section-title">
        <h2>7-day shortage outlook</h2>
        <span className="ai-chip">AI forecast</span>
        <p>Live forecast from the real-data model (censored demand + conformal alerts) for each hospital.</p>
        <span className="spacer" />
        <Link to="/prediction" className="btn btn-sm"><TrendingUp size={14} /> Open forecast</Link>
      </div>
      {loading && !data && <div className="forecast-strip">{[0, 1, 2, 3, 4].map((i) => <div key={i} className="skeleton" style={{ height: 110 }} />)}</div>}
      {error && <div className="notice warn">Forecast not available: {error}</div>}
      {data && (
        <div className="forecast-strip">
          {data.hospitals.map((h) => (
            <Link key={h.hospital_id} to="/prediction" className="fc-card">
              <div className="fc-name">{h.hospital_name}</div>
              {['icu', 'general'].map((w) => {
                const ward = h.wards[w];
                const p = ward?.p_shortage_within_days?.['7'];
                const prob = Math.round((p?.probability || 0) * 100);
                const color = p?.alert ? '#ef5a5a' : prob >= 25 ? '#f5934a' : '#2fc19a';
                return (
                  <div key={w}>
                    <div className="fc-row"><span>{w === 'icu' ? 'ICU' : 'General'} · {ward.occupied_today}/{ward.capacity}</span><b style={{ color }}>{prob}%</b></div>
                    <div className="prob-bar"><span style={{ width: `${Math.max(3, prob)}%`, background: color }} /></div>
                  </div>
                );
              })}
            </Link>
          ))}
        </div>
      )}
    </>
  );
}

/* ---------------------------------------------------------------- network detail (original charts) */
function NetworkDetail({ data }) {
  const beds = data.bed_utilization.map((b) => ({ ...b, name: shortName(b.hospital) }));
  const comparison = data.hospital_comparison.map((h) => ({ ...h, name: shortName(h.hospital) }));
  const resources = data.resource_summary.map((r) => ({ ...r, name: r.resource.replace('Blood Unit ', 'Blood ') }));
  const axis = { fontSize: 11, fill: C.axis };
  const totalPriority = data.priority_distribution.reduce((s, p) => s + p.count, 0);
  return (
    <>
      <div className="section-title">
        <h2>Network detail</h2>
        <p>Priority mix, beds, resources and per-hospital load.</p>
      </div>
      <div className="stack">
        <div className="grid-main-side">
          <Panel title="Bed utilisation" description="Occupied and free beds per hospital.">
            <div className="chart-box">
              <ResponsiveContainer>
                <BarChart data={beds} margin={{ top: 8, right: 8, left: -16, bottom: 0 }} barGap={3}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis dataKey="name" tick={axis} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={axis} axisLine={false} tickLine={false} />
                  <Tooltip cursor={{ fill: 'rgba(16,16,16,0.04)' }} />
                  <Legend iconType="circle" iconSize={8} />
                  <Bar dataKey="general_occupied" name="General occupied" stackId="g" fill={C.occupied} />
                  <Bar dataKey="general_available" name="General free" stackId="g" fill={C.available} radius={[6, 6, 0, 0]} />
                  <Bar dataKey="icu_occupied" name="ICU occupied" stackId="i" fill={C.icuOccupied} />
                  <Bar dataKey="icu_available" name="ICU free" stackId="i" fill={C.icuAvailable} radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>
          <Panel title="Patient priority" description="Active patients by triage level.">
            <div className="chart-box" style={{ position: 'relative' }}>
              <ResponsiveContainer>
                <PieChart>
                  <Pie data={data.priority_distribution} dataKey="count" nameKey="level" innerRadius={68} outerRadius={98} paddingAngle={3} cornerRadius={6} stroke="none">
                    {data.priority_distribution.map((p) => <Cell key={p.level} fill={PRIORITY_COLORS[p.level]} />)}
                  </Pie>
                  <Tooltip />
                  <Legend iconType="circle" iconSize={8} />
                </PieChart>
              </ResponsiveContainer>
              <div style={{ position: 'absolute', left: 0, right: 0, top: 'calc(50% - 30px)', textAlign: 'center', pointerEvents: 'none' }}>
                <div style={{ fontSize: '1.7rem', letterSpacing: '-0.03em' }}>{totalPriority}</div>
                <div className="small muted">active</div>
              </div>
            </div>
          </Panel>
        </div>
        <div className="grid-2">
          <Panel title="Resource utilisation" description="Share of total stock in use, all hospitals combined."
            actions={<Link className="btn btn-sm" to="/resources">Resources</Link>}>
            <div className="chart-box">
              <ResponsiveContainer>
                <BarChart data={resources} layout="vertical" margin={{ top: 4, right: 16, left: 12, bottom: 0 }}>
                  <CartesianGrid stroke={C.grid} horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} unit="%" tick={axis} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="name" width={110} tick={axis} axisLine={false} tickLine={false} />
                  <Tooltip formatter={(v) => `${v}%`} cursor={{ fill: 'rgba(16,16,16,0.04)' }} />
                  <Bar dataKey="utilization_pct" name="In use" radius={[0, 6, 6, 0]} barSize={12}>
                    {resources.map((r) => (
                      <Cell key={r.name} fill={r.utilization_pct >= 85 ? C.critical : r.utilization_pct >= 70 ? C.warn : C.primary} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>
          <Panel title="Hospital comparison" description="Current load and free capacity side by side."
            actions={<Link className="btn btn-sm" to="/hospitals">Hospitals</Link>}>
            <div className="chart-box">
              <ResponsiveContainer>
                <BarChart data={comparison} margin={{ top: 8, right: 8, left: -16, bottom: 0 }} barGap={2}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis dataKey="name" tick={axis} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={axis} axisLine={false} tickLine={false} />
                  <Tooltip cursor={{ fill: 'rgba(16,16,16,0.04)' }} />
                  <Legend iconType="circle" iconSize={8} />
                  <Bar dataKey="active_patients" name="Active patients" fill={C.occupied} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="available_beds" name="Free beds" fill={C.available} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="available_doctors" name="Doctors free" fill="#101010" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="available_nurses" name="Nurses free" fill={C.yellow} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="available_ambulances" name="Ambulances free" fill={C.orange} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>
        </div>
      </div>
    </>
  );
}

