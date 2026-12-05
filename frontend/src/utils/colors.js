// Chart colours mirror the CSS tokens in styles/global.css.
// Palette: #3C2D2A dark brown, #88C39F green, #F7EACE cream, #B1C8C1 sage.
// Lines and small marks use darker steps of the palette so they keep at least 3:1 contrast
// against the cream panels; priority/status colours stay red/orange/amber/green for meaning.
export const PRIORITY_COLORS = { Critical: '#b3261e', High: '#d9670b', Medium: '#d4ac0d', Low: '#2f7d4a' };
export const C = {
  primary: '#3d7a56',
  occupied: '#3c2d2a',
  available: '#4f9a6c',
  maintenance: '#b1c8c1',
  icuOccupied: '#7a5a4f',
  icuAvailable: '#88c39f',
  sage: '#5f8a7f',
  warn: '#d9670b',
  critical: '#b3261e',
  grid: '#efe5ce',
  axis: '#6b5a55',
};
export const SERIES = ['#3d7a56', '#3c2d2a', '#d9670b', '#5f8a7f', '#9c6b4e', '#88c39f'];
