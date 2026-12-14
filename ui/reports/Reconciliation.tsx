import { useEffect, useState } from 'react';
import './reconciliation.css';

export type Totals = {
  overall_count: number | null;
  attendance_verified: number | string | null;
  reported_volunteers: number | string | null;
  beneficiary_encounters: number | null;
  conducted_count?: number;
  participated_count?: number;
};

export function Figures({ totals, excluded }: { totals: Totals; excluded: number }) {
  const figures = [
    ['Activities', totals.overall_count], ['Exclusion entries', excluded],
    ['Conducted', totals.conducted_count], ['Participated', totals.participated_count],
    ['Recorded present', totals.attendance_verified], ['Reported volunteers', totals.reported_volunteers],
    ['Beneficiary encounters', totals.beneficiary_encounters],
  ];
  return <>
    <dl className="report-figures">{figures.map(([label, value]) => value !== undefined &&
      <div key={label}><dt>{label}</dt><dd>{value == null || value === '' ? 'Unavailable' : value}</dd></div>)}</dl>
    <p>Attendance counts visits across activities. Check reported volunteers separately. Encounters can include repeat beneficiaries.</p>
  </>;
}

type Preview = Totals & { excluded_count: number; overlaps: { title: string; sources: string[] }[] };

export function SourcePreview({ ids, year, quarter, csrf }: {
  ids: number[]; year: number; quarter: number; csrf: string;
}) {
  const [result, setResult] = useState<Preview | null>(null);
  const [error, setError] = useState('');
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      const body = new URLSearchParams({year: String(year), quarter: String(quarter || 0), csrf_token: csrf});
      ids.forEach(id => body.append('report_id', String(id)));
      try {
        const response = await fetch('/api/v1/workspaces/consolidation-preview', {method: 'POST', body, signal: controller.signal});
        const data = await response.json();
        if (controller.signal.aborted) return;
        if (response.ok && Array.isArray(data.overlaps)) setResult(data);
        else setError(data.error || 'Check that the selected versions are still current.');
      } catch {
        if (!controller.signal.aborted) setError('Could not load the preview. Check your connection.');
      }
    }, 200);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [ids, year, quarter, csrf, attempt]);
  return <section className="uc-panel report-preview" aria-live="polite">
    <h2>Selection preview · {ids.length} {ids.length === 1 ? 'report' : 'reports'}</h2>
    {error ? <p>{error} <button type="button" className="uc-button" onClick={() => { setError(''); retry(n => n + 1); }}>Retry preview</button></p>
      : !result ? <p>Checking selected reports…</p> : <>
        <Figures totals={result} excluded={result.excluded_count} />
        {result.overall_count == null && <p>Some versions lack full activity lists. Activity totals and overlap checks may be incomplete.</p>}
        {result.overlaps.length ? <div className="uc-banner is-warning">
          <strong>{result.overlaps.length} shared {result.overlaps.length === 1 ? 'activity' : 'activities'} · counted once each</strong>
          <p>The latest endorsement supplies attendance and encounters. Reported volunteer totals cannot be combined across overlapping reports.</p>
          <ul>{result.overlaps.map((row, index) => <li key={index}>{row.title} — {row.sources.join(' · ')}</li>)}</ul>
        </div> : <p>No shared activities found in the supplied lists.</p>}
      </>}
  </section>;
}
