import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { AsyncBlock, PageHeader, Panel } from '../components/ui.jsx';
import { C, SERIES } from '../utils/colors.js';

const axis = { tick: { fontSize: 12, fill: C.axis } };
const f2 = (v) => (v === null || v === undefined ? '-' : Number(v).toFixed(2));
const f3 = (v) => (v === null || v === undefined ? '-' : Number(v).toFixed(3));
const pct = (v) => `${(v * 100).toFixed(1)}%`;

const MODEL_LABEL = {
  persistence: 'Persistence (today\'s occupancy)', ridge_occ: 'Linear, trained on occupancy',
  lgbm_occ: 'LightGBM, trained on occupancy', tobit: 'Tobit (censoring-aware, linear)',
  lgbm_tobit: 'LightGBM + Tobit loss (censoring-aware)',
};
const POLICY_LABEL = {
  greedy_today: 'Greedy, today only (current)', mip_naive: 'MIP 3-day, naive forecast',
  mip_corrected: 'MIP 3-day, censoring-aware forecast', mip_corrected_p80: 'MIP 3-day, censoring-aware p80',
  mip_oracle: 'MIP 3-day, perfect forecast (bound)', current_sequential: 'One-at-a-time (current)',
  greedy_bundle: 'Whole bundle, greedy, local', ip_bundle_local: 'Whole bundle, IP, local',
  ip_bundle_network: 'Whole bundle, IP, network + ambulance',
  ip_bundle_network_penalty2: 'Network IP, transfer cost 2.5',
  ip_bundle_network_penalty4: 'Network IP, transfer cost 4.5',
};

function Table({ head, rows }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

function Gap1({ g }) {
  return (
    <Panel title="1. Censored-demand forecasting"
      description={`Error against TRUE demand on test days (all horizons 1-7). Lower MASE is better. ${g.n_capped_test_rows} test forecasts fall on days the ward was full. Selected for serving: ${g.selected_model}.`}>
      <Table head={['Model', 'MASE all days', 'MASE full-ward days', 'MASE shortage days', 'Bias on full-ward days']}
        rows={g.models.map((m) => [MODEL_LABEL[m.model] || m.model, f3(m.all_MASE), f3(m.capped_days_MASE), f3(m.shortage_days_MASE), f2(m.capped_bias)])} />
      <p className="small muted">Censoring-aware models cut error on full-ward days relative to the same model trained on occupancy; all models still under-forecast during shortages because today&apos;s occupancy is itself capped.</p>
    </Panel>
  );
}

function Gap2({ g }) {
  return (
    <Panel title="2. Calibrated shortage alerts (adaptive conformal)"
      description={`90% intervals: ACI coverage ${pct(g.coverage.aci.coverage)} vs static split-conformal ${pct(g.coverage.static.coverage)} (target ${pct(g.coverage.target)}).`}>
      <Table head={['Forecast', 'Window', 'Method', 'Precision', 'Recall', 'F1', 'False alarms', 'Brier']}
        rows={g.rows.map((r) => [r.forecast, `${r.window_days} d`, r.method === 'fixed_threshold_rule' ? 'Current fixed threshold' : 'Conformal P >= tau',
          f3(r.precision), f3(r.recall), f3(r.F1), r.false_alarms, f3(r.brier)])} />
    </Panel>
  );
}

function Gap3({ g }) {
  const data = g.total.map((r) => ({ name: POLICY_LABEL[r.policy] || r.policy, boomerangs: r.boomerangs, transfers: r.transfers }));
  return (
    <Panel title="3. Look-ahead transfer planning (3-day MIP)" description="Test days 511-598, ICU + general. A boomerang = transferred-in patient at a hospital that overflows again.">
      <div className="chart-box">
        <ResponsiveContainer>
          <BarChart data={data} layout="vertical" margin={{ left: 120, right: 16 }}>
            <CartesianGrid stroke={C.grid} horizontal={false} />
            <XAxis type="number" {...axis} /><YAxis type="category" dataKey="name" width={220} {...axis} />
            <Tooltip /><Legend />
            <Bar dataKey="boomerangs" name="Boomerang transfers" fill={C.critical} />
            <Bar dataKey="transfers" name="Transfers" fill={C.occupied} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Panel>
  );
}

function Gap4({ g }) {
  const pols = ['top1', 'soft_reserve', 'topk_prop', 'soft_topk'];
  const names = { top1: 'Top-1 (current)', soft_reserve: 'Soft reservation', topk_prop: 'Top-k proportional', soft_topk: 'Soft reservation + top-k' };
  const byLoad = (load) => g.rows.filter((r) => r.load === load);
  return (
    <Panel title="4. Stale bed data and herding"
      description={`Over-capacity arrivals per 90 days vs age of bed data (hours); mean of ${g.seeds} simulation seeds, ICU network.`}>
      <div className="grid-2">
        {['normal', 'surge'].map((load) => (
          <div key={load}>
            <h3 style={{ marginBottom: 6 }}>{load === 'surge' ? 'Surge load (x1.3)' : 'Normal load'}</h3>
            <div className="chart-box">
              <ResponsiveContainer>
                <LineChart data={byLoad(load)} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis dataKey="delay_h" {...axis} /><YAxis {...axis} /><Tooltip /><Legend />
                  {pols.map((p, i) => <Line key={p} dataKey={p} name={names[p]} stroke={SERIES[i]} strokeWidth={2} dot={false} />)}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        ))}
      </div>
    </Panel>
  );
}

function Gap5({ g }) {
  return (
    <Panel title="5. Whole-set resource allocation" description="Bed + ventilator + oxygen + nurse time + ambulance; test days 511-600. Stranded = units given to patients whose bundle is incomplete.">
      <Table head={['Policy', 'Fully served', 'Critical served', 'Priority-weighted', 'Units allocated', 'Stranded units', 'Stranded share', 'Transfers']}
        rows={g.total.map((r) => [POLICY_LABEL[r.policy] || r.policy, `${r.fully_served}/${r.patients}`, `${r.served_Critical}/${r.total_Critical}`,
          r.weighted_served, r.allocated_units, r.stranded_units, pct(r.stranded_share), r.transfers])} />
    </Panel>
  );
}

function RealData({ g }) {
  return (
    <Panel title="Real-data validation of gaps 1, 2 and 3 (Italian regional hospitals)"
      description={`${g.series} real daily series (general ward + ICU, 21 regions), ${g.days} days, official Protezione Civile data (CC-BY-4.0). Forward-chaining test blocks: ${g.folds.join(', ')}. Capacity is imposed at a quantile of each series; models see only the capped occupancy and real case counts, and are scored against the real occupancy.`}>
      <h3 style={{ marginBottom: 6 }}>Forecast error (MASE, mean over test blocks; lower is better)</h3>
      <Table head={['Capacity at quantile', 'Days', 'Persistence', 'LightGBM on occupancy', 'Tobit', 'LightGBM + Tobit loss']}
        rows={g.mase.map((r) => [`${r.capacity_quantile} (${r.subset === 'all' ? 'all days' : 'full-ward days'})`, r.n,
          f3(r.persistence), f3(r.lgbm_occ), f3(r.tobit), f3(r.lgbm_tobit)])} />
      <h3 style={{ margin: '14px 0 6px' }}>Shortage alerts (capacity at 75th percentile)</h3>
      <Table head={['Window', 'Method', 'Precision', 'Recall', 'F1', 'False alarms']}
        rows={g.alerts.map((r) => [r.window, r.method, f3(r.precision), f3(r.recall), f3(r.F1), r.false_alarms])} />
      {g.gap3_total && (<>
        <h3 style={{ margin: '14px 0 6px' }}>Gap 3 on real data: transfers between regions (all three test blocks)</h3>
        <Table head={['Policy', 'Transfers', 'Boomerangs', 'Boomerang rate', 'km']}
          rows={g.gap3_total.map((r) => [POLICY_LABEL[r.policy] || r.policy, r.transfers, r.boomerangs, pct(r.boomerang_rate), Math.round(r.km).toLocaleString()])} />
      </>)}
      <p className="small muted">90% interval coverage, adaptive conformal vs static: {g.coverage.map((c) => `${c.fold} ${pct(c.aci)} vs ${pct(c.static)}`).join('; ')}.</p>
    </Panel>
  );
}

export default function ResearchResults() {
  const { data, loading, error, reload } = useApi(() => api.research(), []);
  return (
    <>
      <PageHeader title="Research Results" description="Evaluation of the five research gaps implemented in the End-Semester phase." />
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        {data && (
          <div className="stack">
            <div className="notice warn"><strong>Gaps 1-3 are validated on REAL hospital data (first panel). All five gaps are also evaluated on the synthetic 5-hospital dataset: {data.notice}</strong></div>
            {data.real && <RealData g={data.real} />}
            {data.gap1 && <Gap1 g={data.gap1} />}
            {data.gap2 && <Gap2 g={data.gap2} />}
            {data.gap3 && <Gap3 g={data.gap3} />}
            {data.gap4 && <Gap4 g={data.gap4} />}
            {data.gap5 && <Gap5 g={data.gap5} />}
          </div>
        )}
      </AsyncBlock>
    </>
  );
}
