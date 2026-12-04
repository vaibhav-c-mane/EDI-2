/* Small shared building blocks used across pages. */
import { useEffect } from 'react';

export function PageHeader({ title, description, children }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {children && <div className="row no-print">{children}</div>}
    </div>
  );
}

export function Panel({ title, description, actions, children, flush = false, className = '' }) {
  return (
    <section className={`panel ${className}`}>
      {(title || actions) && (
        <div className="panel-head">
          <div>
            {title && <h2>{title}</h2>}
            {description && <p>{description}</p>}
          </div>
          {actions && <><div className="spacer" /><div className="row">{actions}</div></>}
        </div>
      )}
      <div className={`panel-body ${flush ? 'flush' : ''}`}>{children}</div>
    </section>
  );
}

export function Loading({ label = 'Loading…' }) {
  return <div className="state"><div className="spinner" />{label}</div>;
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="state state-error">
      <p>{message}</p>
      {onRetry && <button type="button" className="btn" style={{ marginTop: 10 }} onClick={() => onRetry()}>Try again</button>}
    </div>
  );
}

export function Empty({ children }) {
  return <div className="state">{children}</div>;
}

/** Renders loading / error / content in one place. */
export function AsyncBlock({ loading, error, onRetry, children }) {
  if (loading) return <Loading />;
  if (error) return <ErrorState message={error} onRetry={onRetry} />;
  return children;
}

export function Field({ label, hint, error, children, className = '' }) {
  return (
    <label className={`field ${className}`}>
      <span className="label">{label}</span>
      {children}
      {hint && !error && <span className="hint">{hint}</span>}
      {error && <span className="field-error">{error}</span>}
    </label>
  );
}

export function Select({ value, onChange, options = [], placeholder, className = 'select', ...rest }) {
  return (
    <select className={className} value={value ?? ''} onChange={(e) => onChange(e.target.value)} {...rest}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((o) => {
        const opt = typeof o === 'object' ? o : { value: o, label: o };
        return <option key={opt.value} value={opt.value}>{opt.label}</option>;
      })}
    </select>
  );
}

export function HospitalSelect({ hospitals, value, onChange, placeholder = 'All hospitals', ...rest }) {
  return (
    <Select value={value} onChange={onChange} placeholder={placeholder}
      options={hospitals.map((h) => ({ value: String(h.id), label: h.name }))} {...rest} />
  );
}

export function Modal({ open, title, onClose, children, footer, width = 560 }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} style={{ maxWidth: width }}>
        <div className="modal-head">
          <h2>{title}</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">×</button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

export function ConfirmDialog({
  open, title, message, confirmLabel = 'Confirm', tone = 'primary', busy = false, onConfirm, onCancel, children,
}) {
  return (
    <Modal open={open} title={title} onClose={onCancel} width={460} footer={(
      <>
        <button type="button" className="btn" onClick={onCancel} disabled={busy}>Cancel</button>
        <button type="button" className={`btn ${tone === 'danger' ? 'btn-danger' : 'btn-primary'}`}
          onClick={onConfirm} disabled={busy}>{busy ? 'Working…' : confirmLabel}</button>
      </>
    )}>
      <p>{message}</p>
      {children && <div style={{ marginTop: 14 }}>{children}</div>}
    </Modal>
  );
}

export function Tabs({ tabs, active, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} type="button" role="tab" aria-selected={active === t.value}
          className={`tab ${active === t.value ? 'active' : ''}`} onClick={() => onChange(t.value)}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function Meter({ value, max, danger = 90, warn = 75 }) {
  const p = max ? Math.min(100, Math.round((value / max) * 100)) : 0;
  const cls = p >= danger ? 'danger' : p >= warn ? 'warn' : '';
  return (
    <div className={`meter ${cls}`} title={`${p}%`} role="meter" aria-valuenow={p} aria-valuemin={0} aria-valuemax={100}>
      <span style={{ width: `${p}%` }} />
    </div>
  );
}

export function Kpi({ label, value, of, note, alarm = false }) {
  return (
    <div className={`kpi ${alarm ? 'alarm' : ''}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">
        {value}{of !== undefined && <span className="of"> / {of}</span>}
      </div>
      {note && <div className="kpi-note">{note}</div>}
    </div>
  );
}
