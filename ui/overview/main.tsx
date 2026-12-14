import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './overview.css';

type Metric = {
  key: string;
  label: string;
  value: number | null;
  unit: string;
  comparison_label?: string;
  comparison_value?: number | null;
  source_url: string;
  note: string;
};

type Overview = {
  role: string;
  scope: { campus_id: number | null; campus_name: string | null; label: string };
  period: { year: number; quarter: number; label: string; annual_label: string };
  metrics: Metric[];
  attendance_reminders?: {title:string; missing:number; when:string; url:string}[];
  operations: { activity_count: number | null; activity_source_url: string };
  queue: Array<{ title: string; campus: string; evidence: string; code: string; url: string }>;
  queue_total: number;
  queue_url: string;
  ready_sources: Array<{ title: string; campus: string; reference: string; date: string; url: string }>;
  reporting: Array<{ campus: string; status: string; deadline: string; url: string }>;
  campuses: Array<{ id: number; name: string }>;
  unconfigured: Array<{ label: string; value: string; note: string }>;
};

type Failure = { message: string; signIn?: string };

const rootElement = document.getElementById('overview-root');

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeZone: 'UTC' })
    .format(new Date(`${value}T00:00:00Z`));
}

function toFiniteNumber(value: string | null, fallback: number) {
  if (value === null || value.trim() === '') return fallback;
  const parsed = Number(value);
  return Number.isInteger(parsed) ? parsed : fallback;
}

function useUrlFilters(data: Overview | null) {
  const url = new URL(window.location.href);
  const defaultYear = toFiniteNumber(rootElement?.dataset.defaultYear ?? null, new Date().getFullYear());
  const defaultQuarter = toFiniteNumber(rootElement?.dataset.defaultQuarter ?? null,
    Math.floor(new Date().getMonth() / 3) + 1);
  const year = toFiniteNumber(url.searchParams.get('year'), data?.period.year ?? defaultYear);
  const quarter = toFiniteNumber(url.searchParams.get('quarter'), data?.period.quarter ?? defaultQuarter);
  const campus = url.searchParams.get('campus_id') ?? '';
  return { year, quarter, campus };
}

function OverviewApp() {
  const [data, setData] = useState<Overview | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState(true);
  const [readyVisible, setReadyVisible] = useState(10);
  const [readyOpen, setReadyOpen] = useState(false);
  const filters = useUrlFilters(data);

  useEffect(() => {
    if (!rootElement) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]);
    async function load() {
      setBusy(true);
      setFailure(null);
      try {
        const sessionResponse = await fetch(rootElement!.dataset.sessionUrl!, {
          credentials: 'same-origin', signal, redirect: 'error',
          headers: { Accept: 'application/json' },
        });
        if (!sessionResponse.ok) {
          const sessionBody = await sessionResponse.json().catch(() => ({}));
          throw { message: 'Your session ended. Sign in again to continue.',
            signIn: sessionBody.sign_in_url } satisfies Failure;
        }
        const sessionBody = await sessionResponse.json();
        const query = new URLSearchParams({ year: String(filters.year), quarter: String(filters.quarter) });
        if (filters.campus) query.set('campus_id', filters.campus);
        const response = await fetch(`${rootElement!.dataset.apiUrl}?${query}`, {
          credentials: 'same-origin', signal, redirect: 'error',
          headers: { Accept: 'application/json', 'X-CSRFToken': sessionBody.csrf_token },
        });
        if (!response.ok) {
          const body = await response.json().catch(() => ({}));
          throw { message: body.error ?? 'Overview could not be loaded.',
            signIn: body.sign_in_url } satisfies Failure;
        }
        setData(await response.json());
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof DOMException && error.name === 'TimeoutError') {
          setFailure({ message: 'The request took too long. Check your connection and try again.' });
          return;
        }
        if (typeof error === 'object' && error && 'message' in error) {
          setFailure(error as Failure);
        } else {
          setFailure({ message: 'Overview could not be loaded. Check your connection and try again.' });
        }
      } finally {
        if (!controller.signal.aborted) setBusy(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [filters.year, filters.quarter, filters.campus]);

  function applyFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const next = new URL(window.location.href);
    next.searchParams.set('year', String(form.get('year')));
    next.searchParams.set('quarter', String(form.get('quarter')));
    const campus = String(form.get('campus_id') ?? '');
    if (campus) next.searchParams.set('campus_id', campus);
    else next.searchParams.delete('campus_id');
    window.location.assign(next.toString());
  }

  if (failure) {
    return <section className="overview-error" role="alert">
      <h1>Overview unavailable</h1><p>{failure.message}</p>
      {failure.signIn && <a className="overview-button" href={failure.signIn}>Sign in again</a>}
      <button className="overview-button overview-button--quiet" type="button" onClick={() => window.location.reload()}>Try again</button>
    </section>;
  }

  const role = data?.role ?? rootElement?.dataset.role;
  return <div className="overview-page" aria-busy={busy}>
    <p className="overview-session" role="status" aria-live="polite">
      {busy ? 'Loading overview…' : data ? `Overview loaded for ${data.period.label}.` : ''}
    </p>
    <header className="overview-heading">
      <div>
        <p className="overview-eyebrow">{data?.scope.label ?? 'Staff workspace'} · Q{filters.quarter} {filters.year}</p>
        <h1>{role === 'director' ? 'Director overview' : role === 'admin' ? 'Staff overview' : 'Coordinator overview'}</h1>
        <p className="overview-subtitle">{role === 'director' || role === 'admin'
          ? 'Reporting coverage and decisions across campuses.'
          : 'Current reporting progress and work that needs your attention.'}</p>
      </div>
      <form className="overview-filters" onSubmit={applyFilters} aria-label="Overview period and campus filters">
        <label>Year<input name="year" type="number" min="2000" max="9999" autoComplete="off" defaultValue={filters.year} /></label>
        <label>Quarter<select name="quarter" defaultValue={filters.quarter}>
          {[1, 2, 3, 4].map(quarter => <option key={quarter} value={quarter}>Q{quarter}</option>)}
        </select></label>
        {(data?.role === 'director' || data?.role === 'admin') && <label>Campus<select name="campus_id" defaultValue={filters.campus}>
          <option value="">All campuses</option>
          {data.campuses.map(campus => <option key={campus.id} value={campus.id}>{campus.name}</option>)}
        </select></label>}
        <button className="overview-button" type="submit">Apply filters</button>
      </form>
    </header>

    {busy && !data ? <div className="overview-loading" aria-hidden="true">Loading your overview…</div> : data && <>
      {!!data.attendance_reminders?.length && <section className="overview-section" aria-labelledby="attendance-title">
        <h2 id="attendance-title">Attendance reminders</h2>
        <ul>{data.attendance_reminders.map(row => <li key={row.url}>
          <a className="overview-text-link" href={row.url}>{row.title} · {row.missing} unmarked</a>
          <span> {row.when} (Philippine time)</span>
        </li>)}</ul>
      </section>}
      <section className="overview-section" aria-labelledby="summary-title">
        <div className="overview-section-heading"><div><p className="overview-eyebrow">{data.period.label}</p><h2 id="summary-title">{data.scope.campus_id ? 'Campus Summary' : 'University Summary'}</h2></div>
          <a className="overview-text-link" href={data.operations.activity_source_url}>Activities in scope: {data.operations.activity_count ?? 'Not recorded'}</a>
        </div>
        <div className="overview-metrics">
          {data.metrics.map(metric => <article className="overview-metric" key={metric.key}>
            <p>{metric.label}</p><a className="overview-metric-value" href={metric.source_url}
              onClick={metric.key === 'report-ready' ? () => setReadyOpen(true) : undefined}>
              {metric.value === null ? 'Not recorded' : metric.value.toLocaleString()}
              {metric.value !== null && <span> {metric.unit}</span>}
            </a>
            {metric.key === 'annual' && <p className="overview-comparison">
              {metric.comparison_label}: {metric.comparison_value === null || metric.comparison_value === undefined
                ? 'Not recorded' : `${metric.comparison_value.toLocaleString()} activities`}
            </p>}
            <p className="overview-note">{metric.note}</p>
          </article>)}
        </div>
        {data.unconfigured.map(item => <p className="overview-muted" key={item.label}><strong>{item.label}:</strong> {item.value}. {item.note}</p>)}
        <details className="overview-source" id="report-ready-source" open={readyOpen}
          onToggle={event => setReadyOpen(event.currentTarget.open)}>
          <summary>View report-ready source records ({data.ready_sources.length})</summary>
          {data.ready_sources.length ? <ul className="overview-source-list">{data.ready_sources.slice(0, readyVisible).map((row, index) => <li key={`${row.reference}-${index}`}>
            <a href={row.url}>{row.title}</a><span>{row.campus} · {formatDate(row.date)} · {row.reference}</span>
          </li>)}</ul> : <p className="overview-empty">No report-ready activities in this period.</p>}
          {readyVisible < data.ready_sources.length && <button className="overview-button overview-button--quiet" type="button"
            onClick={() => setReadyVisible(current => Math.min(current + 10, data.ready_sources.length))}>
            Show 10 more ({data.ready_sources.length - readyVisible} remaining)
          </button>}
        </details>
      </section>

      <div className="overview-columns">
        <section className="overview-section" id="needs-attention-source" aria-labelledby="actions-title">
          <div className="overview-section-heading"><div><p className="overview-eyebrow">Your next actions · {data.period.label}</p><h2 id="actions-title">Needs Attention</h2></div>
            <a className="overview-text-link" href={data.queue_url}>Open full queue ({data.queue_total})</a></div>
          {data.queue.length ? <ul className="overview-list">{data.queue.map((item, index) => <li key={`${item.code}-${item.url}-${index}`}>
            <div><p className="overview-record-title">{item.title}</p><p className="overview-record-meta">{item.campus} · {item.code.replaceAll('_', ' ')}</p>
              <p className="overview-note">{item.evidence}</p></div>
            <a href={item.url} aria-label={`Review: ${item.title}`}>Review</a>
          </li>)}</ul> : <p className="overview-empty">No Needs Attention items for this period.</p>}
        </section>

        {data.role === 'director' || data.role === 'admin' ? <section className="overview-section" aria-labelledby="coverage-title">
          <div className="overview-section-heading"><div><p className="overview-eyebrow">{data.period.label}</p><h2 id="coverage-title">Campus reporting</h2></div>
            <a className="overview-text-link" href={`/workspaces/reports?tab=reports&year=${data.period.year}&quarter=${data.period.quarter}`}>Open reports</a></div>
          <div className="overview-table-scroll" role="region" aria-label="Campus reporting coverage" tabIndex={0}>
            <table><thead><tr><th scope="col">Campus</th><th scope="col">Report status</th><th scope="col">Recorded deadline</th></tr></thead>
              <tbody>{data.reporting.map(row => <tr key={row.campus}><th scope="row">{row.campus}</th><td>{row.status}</td><td>{row.deadline}</td></tr>)}</tbody>
            </table>
          </div>
          <p className="overview-note">Coverage shows report status only. Campus-private draft report contents are not shown.</p>
        </section> : null}
      </div>
    </>}
  </div>;
}

if (rootElement) createRoot(rootElement).render(<OverviewApp />);
