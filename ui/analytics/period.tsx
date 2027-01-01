import { useState, type FormEvent } from 'react';

const url = new URL(location.href);
const params = url.searchParams;
const defaults = document.getElementById('analytics-root')!.dataset;
export const year = defaults.year!;
export const quarter = defaults.quarter!;
if (params.has('year')) params.set('year', year);
if (params.has('quarter')) params.set('quarter', quarter);

function comparisonParam(key: string, min: number, max: number) {
  const raw = params.get(key);
  if (raw && /^\d+$/.test(raw) && Number(raw) >= min && Number(raw) <= max) {
    return String(Number(raw));
  }
  params.delete(key);
}

function previous(y: string, q: string) {
  const priorYear = Number(y) - (Number(q) <= 1 ? 1 : 0);
  return {
    year: priorYear >= 2000 ? String(priorYear) : '',
    quarter: q === '1' ? '4' : String(Math.max(0, Number(q) - 1)),
  };
}

const automatic = previous(year, quarter);
const customYear = comparisonParam('compare_year', 2000, 9998);
const customQuarter = comparisonParam('compare_quarter', 0, 4);
const custom = customYear || customQuarter
  ? { year: customYear ?? automatic.year, quarter: customQuarter ?? automatic.quarter }
  : undefined;
if (url.href !== location.href) history.replaceState(history.state, '', url);

export const { year: compareYear, quarter: compareQuarter } = custom ?? automatic;
export const canCompare = !!compareYear && (year !== compareYear || quarter !== compareQuarter);

export function useComparison(active: boolean, selectedYear: string, selectedQuarter: string) {
  const [override, setOverride] = useState(custom);
  const draft = override ?? previous(selectedYear, selectedQuarter);
  const pending = active && (selectedYear !== year || selectedQuarter !== quarter ||
    draft.year !== compareYear || draft.quarter !== compareQuarter);
  const message = !active ? '' : !draft.year
    ? 'Choose a comparison year from 2000 to 9998. Earlier periods are unavailable.'
    : Number(draft.year) === Number(selectedYear) && draft.quarter === selectedQuarter
      ? 'Choose a different comparison period. Both periods are the same.' : '';

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (message) return;
    const next = new URL(location.href);
    const query = next.searchParams;
    query.set('tab', 'analytics');
    query.delete('metric');
    new FormData(event.currentTarget).forEach((value, key) => query.set(key, String(value)));
    if (active && !override) {
      query.delete('compare_year');
      query.delete('compare_quarter');
    }
    location.assign(next.href);
  }

  const fields = active && <>
    <label>Compare year<input type="number" inputMode="numeric" name="compare_year" min="2000" max="9998" required
      aria-describedby={message ? "comparison-warning" : undefined}
      value={draft.year} onChange={event => setOverride({...draft, year: event.target.value})} /></label>
    <label>Compare quarter<select name="compare_quarter" aria-describedby={message ? "comparison-warning" : undefined}
      value={draft.quarter}
      onChange={event => setOverride({...draft, quarter: event.target.value})}>
      {[0, 1, 2, 3, 4].map(q => <option key={q} value={q}>{q ? `Q${q}` : 'Full year'}</option>)}
    </select></label>
  </>;
  return { fields, pending, message, apply };
}
