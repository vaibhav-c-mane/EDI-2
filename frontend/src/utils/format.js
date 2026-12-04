export function fmtDateTime(value) {
  if (!value) return '—';
  return new Date(value).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
}

export function fmtMinutes(minutes) {
  if (minutes === null || minutes === undefined) return '—';
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

const SUFFIXES = [' General', ' Multispeciality', ' Community', ' District', ' Trauma', ' Hospital', ' Medical'];

/** Short hospital label for chart axes: "Green Valley Community Hospital" -> "Green Valley". */
export function shortName(name = '') {
  let cut = name.length;
  for (const s of SUFFIXES) {
    const i = name.indexOf(s);
    if (i > 0 && i < cut) cut = i;
  }
  const short = name.slice(0, cut);
  return short.length > 16 ? `${short.slice(0, 15)}…` : short;
}

export function pct(part, whole) {
  return whole ? Math.round((part / whole) * 100) : 0;
}

/** Convert '' -> null and numeric strings -> numbers for API payloads. */
export function toNumberOrNull(v) {
  if (v === '' || v === null || v === undefined) return null;
  const n = Number(v);
  return Number.isNaN(n) ? null : n;
}
