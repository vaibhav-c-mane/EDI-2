import { useMemo, useState } from 'react';
import {
  Area, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { AsyncBlock, PageHeader, Panel } from '../components/ui.jsx';
import { C } from '../utils/colors.js';

const axis = { tick: { fontSize: 12, fill: C.axis } };
const pct = (p) => `${Math.round(p * 100)}%`;

function WardChart({ ward, label, live }) {
  const raw = ward.history || [];
  const hist = raw.map((d, i) => {
    if (!live) return { day: d.date.slice(5), recorded: d.occupied };
    const next = raw[i + 1];
    return {
      day: d.date.slice(5),
      seeded: d.source === 'seeded' ? d.occupied : undefined,
      // repeat the last seeded point so the two lines join
      recorded: d.source === 'live' || (next && next.source === 'live') ? d.occupied : undefined,
    };
  });
  const rows = [...hist, ...ward.forecast.map((d) => ({
    day: hist.length ? d.date.slice(5) : d.day, demand: d.demand, naive: d.naive_occupancy_forecast, band: d.interval_80,
  }))];
  return (
    <Panel title={`${label} beds: forecast demand vs capacity (${ward.capacity})`}
      description={`Occupied today: ${ward.occupied_today}/${ward.capacity}. ${live
        ? 'Solid line with dots = demand recorded from this app (occupied + waiting); dotted line = seeded back-fill history; then the 7-day forecast. '
        : hist.length ? 'Dark line = last 60 days of recorded occupancy; then the 7-day forecast. ' : ''}Shaded band = 80% conformal interval.`}>
      <div className="chart-box">
        <ResponsiveContainer>
          <ComposedChart data={rows} margin={{ top: 12, right: 12, left: -12, bottom: 0 }}>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="day" {...axis} /><YAxis {...axis} allowDecimals={false} /><Tooltip /><Legend />
            {live && <Line dataKey="seeded" name="Seeded history (back-fill)" stroke={C.sage} strokeWidth={1.5} strokeDasharray="2 3" dot={false} />}
            {hist.length > 0 && <Line dataKey="recorded" name={live ? 'Recorded in this app (live)' : 'Recorded occupancy (real data)'} stroke={C.icuOccupied} strokeWidth={live ? 2 : 1.5} dot={live ? { r: 3 } : false} />}
            <Area dataKey="band" name="80% interval" stroke="none" fill={C.icuAvailable} fillOpacity={0.3} />
            <Line dataKey="demand" name="Demand (censoring-aware)" stroke={C.occupied} strokeWidth={2} />
            <Line dataKey="naive" name="Naive (occupancy-trained)" stroke={C.axis} strokeDasharray="5 4" />
            <ReferenceLine y={ward.capacity} stroke={C.critical} strokeDasharray="3 3" label={{ value: 'capacity', fontSize: 11, fill: C.critical }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </Panel>
  );
}

function RiskTable({ hospitals }) {
  return (
    <Panel title="Shortage risk: P(demand > capacity) within 1 / 3 / 7 days"
      description="Alert when the probability reaches the calibrated threshold (Research gap 2)." flush>
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Hospital / region</th><th>Ward</th><th>Occupied today</th><th>1 day</th><th>3 days</th><th>7 days</th></tr></thead>
          <tbody>
            {hospitals.flatMap((h) => Object.entries(h.wards).map(([w, ward]) => (
              <tr key={`${h.hospital_id}-${w}`}>
                <td>{h.hospital_name}</td><td>{w === 'icu' ? 'ICU' : 'General'}</td>
                <td>{ward.occupied_today}/{ward.capacity}</td>
                {['1', '3', '7'].map((k) => {
                  const r = ward.p_shortage_within_days[k];
                  return (
                    <td key={k} style={{ color: r.alert ? C.critical : undefined, fontWeight: r.alert ? 600 : 400 }}>
                      {pct(r.probability)}{r.alert ? ' ⚠ alert' : ''}
                    </td>
                  );
                })}
              </tr>
            )))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

export default function Prediction() {
  const [dataset, setDataset] = useState('live');
  const { data, loading, error, reload } = useApi(
    () => (dataset === 'live' ? api.predictionLive() : dataset === 'real' ? api.predictionReal() : api.prediction()), [dataset]);
  const live = dataset === 'live';
  const [hid, setHid] = useState(null);
  const hospital = useMemo(() => {
    if (!data) return null;
    return data.hospitals.find((h) => h.hospital_id === hid) || data.hospitals[0];
  }, [data, hid]);
  return (
    <>
      <PageHeader title="Demand Forecast"
        description="7-day bed-demand forecast from the censoring-aware model (LightGBM with Tobit likelihood) trained on real hospital data, run on this app's own hospitals by default." />
      {loading && data && <p className="small muted">Loading…</p>}
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        {data && (
          <div className="stack">
            <div className="notice">
              <strong>{data.notice}</strong>
              <p className="small" style={{ marginTop: 4 }}>
                Model <code>{data.model}</code>, trained on days {data.trained_on_days}; {live ? 'forecast made from' : 'history up to'} {data.data_as_of}.
                {data.census && (
                  <> Daily census: {data.census.live_days} day{data.census.live_days === 1 ? '' : 's'} recorded live from this app
                    {data.census.first_live_date ? ` (since ${data.census.first_live_date})` : ''} and {data.census.seeded_days} seeded
                    back-fill days before that; one more live day is added each day the app is used.</>
                )}
                {data.test_accuracy?.capped_days && (
                  <> Test MASE on days when the ward was full: censoring-aware {data.test_accuracy.capped_days.lgbm_tobit.toFixed(2)} vs
                    naive {data.test_accuracy.capped_days.lgbm_occ.toFixed(2)} (lower is better).</>
                )}
              </p>
            </div>
            <div className="row">
              <label className="small muted" htmlFor="ds">Dataset</label>
              <select id="ds" className="select" value={dataset}
                onChange={(e) => { setDataset(e.target.value); setHid(null); }}>
                <option value="live">Our hospitals (live app data), forecast by the real-data model</option>
                <option value="real">Real data: 21 Italian regions (official daily occupancy)</option>
                <option value="fictional">Demo hospitals (synthetic history file, synthetic-data model)</option>
              </select>
              <label className="small muted" htmlFor="hosp">{dataset === 'real' ? 'Region' : 'Hospital'}</label>
              <select id="hosp" className="select" value={hospital?.hospital_id}
                onChange={(e) => setHid(Number(e.target.value))}>
                {data.hospitals.map((h) => <option key={h.hospital_id} value={h.hospital_id}>{h.hospital_name}</option>)}
              </select>
            </div>
            {hospital && (
              <div className="grid-2">
                <WardChart ward={hospital.wards.general} label="General" live={live} />
                <WardChart ward={hospital.wards.icu} label="ICU" live={live} />
              </div>
            )}
            <RiskTable hospitals={data.hospitals} />
          </div>
        )}
      </AsyncBlock>
    </>
  );
}
