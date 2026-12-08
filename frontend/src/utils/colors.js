// Chart colours mirror the CSS tokens in styles/global.css (HRA design system:
// one meaning per colour: green free, blue in use, orange busy, red critical, violet AI).
// Priority/status colours stay red/orange/amber/green so they keep their meaning.
export const PRIORITY_COLORS = { Critical: '#ef5a5a', High: '#f5934a', Medium: '#f3c34a', Low: '#2fc19a' };
export const C = {
  primary: '#3d7cf5',
  occupied: '#3d7cf5',
  available: '#2fc19a',
  maintenance: '#d6d9d3',
  icuOccupied: '#2557c9',
  icuAvailable: '#a6e6d3',
  sage: '#2fc19a',
  blue: '#3d7cf5',
  orange: '#f5934a',
  yellow: '#f3c34a',
  violet: '#7a5cf5',
  warn: '#f5934a',
  critical: '#ef5a5a',
  grid: 'rgba(16,16,16,0.06)',
  axis: '#8a8a87',
};
export const SERIES = ['#171717', '#3d7cf5', '#2fc19a', '#f5934a', '#f3c34a', '#7a5cf5'];
