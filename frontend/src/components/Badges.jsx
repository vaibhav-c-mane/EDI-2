const STATUS_TONE = {
  Available: 'ok', Occupied: 'info', Maintenance: 'muted',
  Busy: 'high', 'Off-Duty': 'muted', 'On-Trip': 'high',
  Waiting: 'high', Admitted: 'info', Discharged: 'muted',
  Active: 'critical', Acknowledged: 'high', Resolved: 'ok',
  Critical: 'critical', Warning: 'high', Info: 'info',
  Pending: 'high', 'Partially Allocated': 'medium', Fulfilled: 'ok',
  Proposed: 'info', Accepted: 'ok', Transferred: 'ok', Rejected: 'muted',
  ALLOCATE: 'info', RELEASE: 'muted',
};

export function StatusBadge({ value }) {
  if (!value) return null;
  return <span className={`badge badge-${STATUS_TONE[value] || 'muted'}`}>{value}</span>;
}

const PRIORITY_TONE = { Critical: 'critical', High: 'high', Medium: 'medium', Low: 'low' };

export function PriorityBadge({ level, score }) {
  return (
    <span className={`badge priority-tag badge-${PRIORITY_TONE[level] || 'muted'}`}>
      {level}{score !== undefined && <span className="score">· {score}</span>}
    </span>
  );
}

const STOCK_TONE = { Adequate: 'ok', Low: 'high', 'Out of Stock': 'critical' };

export function StockBadge({ value }) {
  return <span className={`badge badge-${STOCK_TONE[value] || 'muted'}`}>{value}</span>;
}
