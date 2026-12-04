import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { api } from '../api/endpoints.js';
import { useApi } from '../hooks/useApi.js';
import { AsyncBlock, PageHeader, Panel } from '../components/ui.jsx';
import { C } from '../utils/colors.js';

function DemoChart({ title, children }) {
  return (
    <Panel title={title} className="demo-watermark">
      <div className="chart-box">
        <ResponsiveContainer>{children}</ResponsiveContainer>
      </div>
    </Panel>
  );
}

const axis = { tick: { fontSize: 12, fill: C.axis } };

export default function Prediction() {
  const { data, loading, error, reload } = useApi(() => api.prediction(), []);
  return (
    <>
      <PageHeader title="Prediction Module — Phase 2 Prototype"
        description="A preview of the forecasting screen planned for the End-Semester phase." />
      <div className="notice demo" style={{ marginBottom: 16 }}>
        <strong>Actual ML model will be trained and integrated during the End-Semester phase. Current values are demonstration data.</strong>
        <p className="small" style={{ marginTop: 4 }}>No model is trained or run in this build. The numbers below are fixed sample values served by <code>/api/prediction/demo</code>.</p>
      </div>
      <AsyncBlock loading={loading && !data} error={error} onRetry={reload}>
        {data && (
          <div className="stack">
            <div className="grid-2">
              <DemoChart title="Future general-bed demand (next 7 days)">
                <LineChart data={data.general_bed_demand} margin={{ top: 28, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis dataKey="day" {...axis} /><YAxis {...axis} /><Tooltip />
                  <Line type="monotone" dataKey="demand" name="Beds needed" stroke={C.occupied} strokeWidth={2} strokeDasharray="6 4" />
                </LineChart>
              </DemoChart>
              <DemoChart title="Future ICU demand (next 7 days)">
                <LineChart data={data.icu_demand} margin={{ top: 28, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis dataKey="day" {...axis} /><YAxis {...axis} /><Tooltip />
                  <Line type="monotone" dataKey="demand" name="ICU beds needed" stroke={C.icuOccupied} strokeWidth={2} strokeDasharray="6 4" />
                </LineChart>
              </DemoChart>
            </div>
            <div className="grid-2">
              <DemoChart title="Expected admissions">
                <BarChart data={data.expected_admissions} margin={{ top: 28, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis dataKey="day" {...axis} /><YAxis {...axis} /><Tooltip />
                  <Bar dataKey="admissions" name="Admissions" fill={C.primary} fillOpacity={0.55} stroke={C.primary} strokeDasharray="4 3" />
                </BarChart>
              </DemoChart>
              <DemoChart title="Resource demand trends">
                <LineChart data={data.resource_demand_trends} margin={{ top: 28, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <XAxis dataKey="day" {...axis} /><YAxis {...axis} /><Tooltip /><Legend />
                  <Line type="monotone" dataKey="oxygen_cylinders" name="Oxygen cylinders" stroke={C.primary} strokeDasharray="6 4" />
                  <Line type="monotone" dataKey="ventilators" name="Ventilators" stroke={C.icuOccupied} strokeDasharray="6 4" />
                  <Line type="monotone" dataKey="blood_units" name="Blood units" stroke={C.critical} strokeDasharray="6 4" />
                </LineChart>
              </DemoChart>
            </div>
            <Panel title="Plan for the End-Semester phase">
              <div className="grid-3">
                <div><h3 style={{ marginBottom: 6 }}>Candidate models</h3><ul>{data.planned_approach.candidate_models.map((m) => <li key={m}>{m}</li>)}</ul></div>
                <div><h3 style={{ marginBottom: 6 }}>Planned features</h3><ul>{data.planned_approach.planned_features.map((m) => <li key={m}>{m}</li>)}</ul></div>
                <div><h3 style={{ marginBottom: 6 }}>Evaluation</h3><ul>{data.planned_approach.evaluation_metrics.map((m) => <li key={m}>{m}</li>)}</ul>
                  <p className="small muted">{data.planned_approach.data_source}</p></div>
              </div>
            </Panel>
          </div>
        )}
      </AsyncBlock>
    </>
  );
}
