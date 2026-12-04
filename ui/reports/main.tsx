import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ActionForm } from '../shared/ActionForm';
import './reports.css';
import { ConsolidationPackage, type SavedPackage } from './ConsolidationPackage';
import { useInlineNavigation } from '../shared/useInlineNavigation';

type Report = { id: number; reference: string; version: number; title: string;
  campus: string; scope: string; year: number; quarter: number | null; status: string;
  saved_on: string | null; endorsed_on: string | null; submitted_on: string | null;
  receipt_recorded: boolean; url: string; selection_url: string;
  item_count: number; exclusion_count: number };
type ReportSelection = Report & { results: Record<string, string | number | null> | null;
  include_url: string | null; eligible_activities: Array<{ id: number; reference: string; title: string }>;
  evidence_complete: boolean | null; endorsed_by: string | null;
  export_urls: Partial<Record<'pdf' | 'xlsx', string>>;
  expected: Record<string, string>; actual: Record<string, string>;
  form_statuses: Record<string, { status?: string; reason?: string }>;
  form_kinds: string[]; form_labels: Record<string, string>;
  form_urls: Record<string, { view: string; download: string; name: string }>;
  frozen: Record<string, any>; exclusions: Array<{ activity_id: number; reason: string }>;
  items: Array<{ id: number; activity_id: number; reference: string; title: string; category: string;
    conducted: boolean; participated: boolean; beneficiary_encounters: number | null;
    distinct_person_supported: boolean; category_codes: string[]; save_url: string }>;
  category_groups: Array<{ code: string; label: string; items: Array<{ code: string; label: string }> }>;
  actions: Partial<Record<'forms' | 'results' | 'exclusions' | 'endorse' | 'return_report' |
    'ovprei' | 'receipt' | 'revise', string>>;
  timeline: Array<{ id: number; action: string; actor: string; recorded_at: string | null }>;
  receipt: { reference: string; received_at: string } | null;
  deadline: { configured: boolean; label: string; reference?: string | null } };
type Workspace = {
  role: string; year: number; quarter: number; campus_id: number | null; campus_name: string | null;
  reports: Report[];
  selected: ReportSelection | null;
  consolidations: Array<{ id: number; reference: string; version: number; year: number;
    quarter: number | null; status: string; saved_on: string | null; url: string }>;
  consolidation_candidates: Array<{ id: number; reference: string; version: number; title: string;
    campus: string; quarter: number | null; scope: string; status: string; selected: boolean }>;
  selected_consolidation: SavedPackage | null;
  consolidate_url: string | null;
  consolidation_save_url: string | null;
  deadline_url: string | null;
  templates_url: string | null;
  deadline: { configured: boolean; label: string; reference?: string | null };
  preparation: null | { quarterly_url: string; project_url: string; annual_url: string;
    activities: Array<{ id: number; title: string }>;
    reports: Array<{ id: number; title: string; reference: string; version: number }> };
  campuses: Array<{ id: number; name: string }>;
  analytics_url: string;
  annual_progress: null | { target: number; actual: number };
  history: Report[];
  directory: Report[];
};
type Failure = { message: string; signIn?: string };
const root = document.getElementById('reports-root');

function DirectorReportsBoard({ data, filters, apply }: {
  data: Workspace; filters: ReturnType<typeof stateFromUrl>;
  apply: (event: React.FormEvent<HTMLFormElement>) => void;
}) {
  const reports = data.reports || [];
  const forwarded = (status: string) => ['endorsed', 'submitted']
    .some(state => status.toLowerCase().includes(state));
  const endorsed = reports.filter(report => forwarded(report.status)).length;
  const consolidation = data.selected_consolidation || data.consolidations[0];
  const period = filters.quarter === '0' ? 'annual' : `Q${filters.quarter}`;
  const scopeCampuses = data.campus_id ? 1 : data.campuses.length;
  const deadlineLabel = data.deadline.configured ? data.deadline.label : 'Reporting deadline not configured';
  const analytics = new URL(location.href);
  analytics.searchParams.set('tab', 'analytics');
  return <div className="rp-board">
    <header className="rp-head">
      <div><p className="rp-eyebrow">
        <span>{data.campus_id ? (data.campuses.find(c => c.id === data.campus_id)?.name || 'Campus') : 'University-Wide'} · {filters.year} reporting year</span></p>
        <h1>Reports &amp; analytics</h1>
        <p>Review endorsed campus reports, consolidate the university package, and separate live operational information from official accomplishments.</p></div>
      <a className="rp-primary" href={data.consolidate_url || `/workspaces/reports?tab=consolidation&year=${filters.year}&quarter=${filters.quarter}`}>Open consolidation</a>
    </header>
    <nav className="rp-tabs" aria-label="Report sections">
      <a href={`${location.pathname}?${new URLSearchParams({ year: filters.year, quarter: filters.quarter, tab: 'reports' })}`} aria-current="page">Reports</a>
      <a href={data.analytics_url || analytics.toString()}>Analytics</a>
    </nav>
    <form className="rp-filters" onSubmit={apply} aria-label="Report filters">
      <label>Year<input name="year" type="number" min="2000" max="9999" defaultValue={filters.year} /></label>
      <label>Period<select name="quarter" defaultValue={filters.quarter}>
        <option value="0">Full year</option>{[1, 2, 3, 4].map(q => <option key={q} value={q}>Q{q} ({['', 'Jan–Mar', 'Apr–Jun', 'Jul–Sep', 'Oct–Dec'][q]})</option>)}
      </select></label>
      <label>Campus<select name="campus_id" defaultValue={filters.campus}>
        <option value="">All campuses</option>{data.campuses.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select></label>
      <span className="rp-badge rp-badge--warning">{deadlineLabel}</span>
      <button type="submit" className="rp-primary">Apply filters</button>
    </form>
    <div className="rp-metrics">
      <div className="rp-metric"><span className="rp-metric-top"><span>Endorsed {period} reports</span><span className="rp-badge rp-badge--success">Endorsed</span></span>
        <strong>{endorsed} / {scopeCampuses}</strong><span className="rp-metric-src">{period} · Source: campus report directory</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>Consolidation package</span><span className="rp-badge rp-badge--gold">Saved version</span></span>
        <strong>{consolidation ? `${consolidation.reference} v${consolidation.version}` : 'Not recorded'}</strong>
        <span className="rp-metric-src">{period} · {consolidation ? `${consolidation.status}` : 'No saved package'}</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>Campuses without an endorsed report</span><span className="rp-badge rp-badge--warning">Coverage gap</span></span>
        <strong>{Math.max(0, scopeCampuses - endorsed)}</strong><span className="rp-metric-src">{period} · Campus-private drafts are excluded until endorsed.</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>Reporting deadline</span><span className={`rp-badge rp-badge--${data.deadline.configured ? 'success' : 'warning'}`}>{data.deadline.configured ? 'Configured' : 'Unconfigured'}</span></span>
        <strong>{data.deadline.configured ? data.deadline.label : 'Not configured'}</strong>
        <span className="rp-metric-src">{data.deadline.reference ? `Reference ${data.deadline.reference}` : 'Campus endorsement and submission dates not supplied'}</span></div>
    </div>
    <section className="rp-section" aria-labelledby="rp-directory-title">
      <div className="rp-section-head"><div><h2 id="rp-directory-title">Campus report directory</h2>
        <p>Endorsed versions are frozen and exportable. Drafts remain campus-private.</p></div></div>
      <div className="rp-table-wrap" tabIndex={0} role="region" aria-label="Campus report directory">
        <table><thead><tr><th scope="col">Campus</th><th scope="col">Q4 report</th><th scope="col">State</th>
          <th scope="col">Coverage</th><th scope="col">Action</th></tr></thead><tbody>
          {reports.length ? reports.map(report => <tr key={report.id}>
            <th scope="row">{report.campus}</th>
            <td className="rp-mono">{report.reference} v{report.version}</td>
            <td><span className={`rp-badge rp-badge--${forwarded(report.status) ? 'success' : report.status.toLowerCase().includes('draft') ? 'warning' : 'danger'}`}>{report.status}</span></td>
            <td>{forwarded(report.status) ? 'Endorsed report in scope' : report.status.toLowerCase().includes('draft') ? 'Campus-private draft' : 'Not created'}</td>
            <td><a className="rp-action" href={report.url}>{forwarded(report.status) ? 'Open frozen report' : 'Inspect'}</a></td>
          </tr>) : <tr><td colSpan={5}>No report versions are available for this period.</td></tr>}
        </tbody></table>
      </div>
      <div className="rp-table-foot"><span>Director access begins after campus endorsement.</span>
        <span className="rp-badge rp-badge--warning">{deadlineLabel}</span></div>
    </section>
    <section className="rp-section rp-consolidation" aria-labelledby="rp-consolidation-title">
      <div className="rp-section-head"><div><h2 id="rp-consolidation-title">University consolidation</h2>
        <p>{endorsed} endorsed campus {endorsed === 1 ? 'version is' : 'versions are'} available; {data.campuses.length - endorsed} campuses are excluded.</p></div>
        <a className="rp-primary" href={data.consolidate_url || `/workspaces/reports?tab=consolidation&year=${filters.year}&quarter=${filters.quarter}`}>Open consolidation package</a></div>
      <div className="rp-notice"><strong>Exporting is not submission</strong>
        <p>Exporting the saved package does not mark onward submission complete. OVPREI submission and receipt are recorded on each endorsed campus report, not on this consolidated package.</p></div>
    </section>
  </div>;
}

function CoordinatorReportsBoard({ data, filters, apply, csrf }: {
  data: Workspace; filters: ReturnType<typeof stateFromUrl>;
  apply: (event: React.FormEvent<HTMLFormElement>) => void; csrf: string;
}) {
  const reports = data.reports || [];
  const directory = data.directory || [];
  const history = data.history || [];
  const year = Number(filters.year);
  const quarter = Number(filters.quarter);
  const period = quarter ? `Q${quarter}` : 'Annual';
  const campus = data.campus_name || directory[0]?.campus || 'Campus';
  const drafts = reports.filter(row => row.status.toLowerCase().includes('draft'));
  const endorsedQuarterly = directory.filter(row => ['Endorsed', 'Submitted'].includes(row.status)
    && row.year === year && (row.scope === 'quarterly' || row.quarter !== null));
  const endorsedPeriods = Array.from(new Set(endorsedQuarterly.map(row => row.quarter).filter(Boolean))).sort();
  const prior = directory.filter(row => ['Endorsed', 'Submitted'].includes(row.status)
    && row.year === year && row.quarter !== null && row.quarter !== quarter);
  const annual = directory.filter(row => row.scope === 'annual' || row.quarter === null);
  const progress = data.annual_progress;

  function periodText(row: Report) {
    return `${row.quarter ? `Q${row.quarter}` : 'Annual'} ${row.year} · ${row.campus}`;
  }
  function actionText(row: Report) {
    if (row.status.toLowerCase().includes('draft')) return 'Resume draft';
    if (row.status.toLowerCase().includes('returned')) return 'Open report';
    return 'View endorsed version';
  }
  function coverage(row: Report) {
    const parts = [`${row.item_count} included`];
    if (row.exclusion_count) parts.push(`${row.exclusion_count} excluded`);
    return parts.join(' · ');
  }
  function reportTable(label: string, rows: Report[], headYear: string) {
    return <div className="rp-table-wrap" tabIndex={0} role="region" aria-label={label}>
      <table><thead><tr><th scope="col">Report reference</th>
        <th scope="col">{headYear === 'annual' ? 'Annual cycle & campus' : 'Period & campus'}</th>
        <th scope="col">Version</th><th scope="col">Status</th><th scope="col">Coverage</th>
        <th scope="col">{headYear === 'selected' ? 'Next action' : 'Action'}</th></tr></thead>
        <tbody>{rows.length ? rows.map(row => <tr key={row.id}>
          <th scope="row" className="rp-mono">{row.reference}</th>
          <td>{periodText(row)}</td><td className="rp-mono">v{row.version}</td>
          <td><span className={`rp-badge rp-badge--${row.status.toLowerCase().includes('endorsed') ? 'success'
            : row.status.toLowerCase().includes('draft') ? 'warning' : 'danger'}`}>{row.status}</span></td>
          <td>{coverage(row)}</td>
          <td><a className="rp-action" href={row.selection_url}>{actionText(row)}</a></td>
        </tr>) : <tr><td colSpan={6}>No report versions match this section.</td></tr>}</tbody>
      </table>
    </div>;
  }

  return <div className="rp-board">
    <header className="rp-head">
      <div><p className="rp-eyebrow"><span>{campus} · {year} reporting year</span></p>
        <h1>Reports &amp; analytics</h1>
        <p>Manage {campus} accomplishment reports, endorse versions, and inspect annual report history separately.</p></div>
      {data.preparation && <details className="rp-create"><summary>Create campus report</summary>
        <ActionForm action={data.preparation.quarterly_url} csrf={csrf} label="Create quarterly draft"
          className="rp-create-form">
          <input type="hidden" name="year" value={year} />
          <p>Includes ended campus activities that meet attendance and evidence requirements.</p>
          <label>Quarter<select name="quarter" required defaultValue={quarter || 4}>
            {[1, 2, 3, 4].map(q => <option key={q} value={q}>Q{q} ({['', 'Jan–Mar', 'Apr–Jun', 'Jul–Sep', 'Oct–Dec'][q]})</option>)}
          </select></label>
        </ActionForm>
      </details>}
    </header>
    <nav className="rp-tabs" aria-label="Report sections">
      <a href={`${location.pathname}?${new URLSearchParams({ tab: 'reports', year: filters.year, quarter: filters.quarter })}`} aria-current="page">Reports</a>
      <a href={data.analytics_url}>Analytics</a>
    </nav>
    <form className="rp-filters" onSubmit={apply} aria-label="Report filters">
      <label>Year<select name="year" defaultValue={filters.year} onChange={event => {
        const quarter = event.currentTarget.form?.elements.namedItem('quarter') as HTMLSelectElement | null;
        if (quarter) quarter.value = '0';
      }}>
        {Array.from(new Set([2027, year, year - 1])).sort((a, b) => b - a).map(value => <option key={value} value={value}>{value}</option>)}
      </select></label>
      <label>Period<select name="quarter" defaultValue={filters.quarter}>
        {[[4, 'Q4 (Oct–Dec)'], [3, 'Q3 (Jul–Sep)'], [2, 'Q2 (Apr–Jun)'], [1, 'Q1 (Jan–Mar)'], [0, 'Annual']]
          .map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <span className="rp-badge rp-badge--warning">{data.deadline.configured ? data.deadline.label : 'Reporting deadline not configured'}</span>
      <button type="submit" className="rp-primary">Apply filters</button>
    </form>
    <div className="rp-metrics">
      <div className="rp-metric"><span className="rp-metric-top"><span>Selected quarter drafts</span><span className="rp-badge rp-badge--warning">Draft</span></span>
        <strong>{drafts.length}</strong><span className="rp-metric-src">Campus-private · not visible to the Director</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>Endorsed versions ({year})</span><span className="rp-badge rp-badge--success">Endorsed</span></span>
        <strong>{endorsedQuarterly.length}</strong>
        <span className="rp-metric-src">{endorsedPeriods.length
          ? `${endorsedPeriods.map(q => `Q${q}`).join('–')} ${year} quarterly reports`
          : `No endorsed quarterly reports for ${year}`}</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>Annual accomplishments</span><span className="rp-badge rp-badge--gold">{year} annual</span></span>
        <strong>{progress ? `${progress.actual} / ${progress.target}` : 'Not configured'}</strong>
        <span className="rp-metric-src">Endorsed quarterly accomplishments vs. campus call</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>Deadline status</span><span className={`rp-badge rp-badge--${data.deadline.configured ? 'success' : 'warning'}`}>{data.deadline.configured ? 'Configured' : 'Unconfigured'}</span></span>
        <strong>{data.deadline.configured ? data.deadline.label : 'Not configured'}</strong>
        <span className="rp-metric-src">{data.deadline.reference ? `Reference ${data.deadline.reference}` : 'Campus endorsement and submission dates not supplied'}</span></div>
    </div>

    <section className="rp-section" aria-labelledby="rp-selected-title">
      <div className="rp-section-head"><h2 id="rp-selected-title">Selected period: {period} {year} campus accomplishment report</h2>
        <p>Matches the selected quarter and year. A draft is not an official accomplishment.</p></div>
      {reportTable('Selected period reports', reports, 'selected')}
      <div className="rp-table-foot"><span>Drafts stay campus-private until endorsed.</span>
        <span>Version-freezing applies at endorsement.</span></div>
    </section>

    <section className="rp-section" aria-labelledby="rp-prior-title">
      <div className="rp-section-head"><h2 id="rp-prior-title">Prior quarterly accomplishment reports — {year}</h2>
        <p>Endorsed Q1–Q3 {year} quarterly reports.</p></div>
      {reportTable('Prior quarterly reports', prior, 'quarter')}
    </section>

    <section className="rp-section" aria-labelledby="rp-annual-title">
      <div className="rp-section-head"><h2 id="rp-annual-title">Annual accomplishment reports</h2>
        <p>Distinct from quarterly accomplishment reports.</p></div>
      {reportTable('Annual accomplishment reports', annual, 'annual')}
      <details className="rp-disclose"><summary>Superseded report versions (history · {history.length})</summary>
        <div className="rp-disclose-body">{history.length ? history.map(row => <div key={row.id} className="rp-history-row">
          <div><span className="rp-mono">{row.reference} · v{row.version}</span>
            <p>Superseded · {row.status}</p><small>The endorsed version remains the official record; this version is retained for history.</small></div>
          <a className="rp-action" href={row.selection_url}>View historical version</a>
        </div>) : <p>No superseded versions are recorded.</p>}</div>
      </details>
    </section>
  </div>;
}

function stateFromUrl() {
  const params = new URL(location.href).searchParams;
  return { year: params.get('year') || root?.dataset.year || String(new Date().getFullYear()),
    quarter: params.get('quarter') || root?.dataset.quarter || '0', campus: params.get('campus_id') || '',
    record: params.get('record') || '', rtab: params.get('rtab') || 'summary' };
}

function ReportsApp() {
  const filters = stateFromUrl();
  const [data, setData] = useState<Workspace | null>(null);
  useInlineNavigation(root, ['record', 'rtab', 'consolidation_id', 'ctab', 'source_page', 'saved_page'], data);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState(true);
  const [csrf, setCsrf] = useState('');
  const screen = new URL(location.href).searchParams.get('tab') || 'reports';
  useEffect(() => {
    if (!root) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]);
    async function load() {
      setBusy(true); setFailure(null);
      try {
        const sessionResponse = await fetch(root!.dataset.sessionUrl!, { credentials: 'same-origin',
          redirect: 'error', signal, headers: { Accept: 'application/json' } });
        const session = await sessionResponse.json().catch(() => ({}));
        if (!sessionResponse.ok) throw { message: 'Your session ended. Sign in again.', signIn: session.sign_in_url };
        setCsrf(session.csrf_token || '');
        const query = new URLSearchParams({ year: filters.year, quarter: filters.quarter });
        if (filters.campus) query.set('campus_id', filters.campus);
        if (filters.record) query.set('record', filters.record);
        const consolidationId = new URL(location.href).searchParams.get('consolidation_id');
        if (consolidationId) query.set('consolidation_id', consolidationId);
        const response = await fetch(`${root!.dataset.apiUrl}?${query}`, { credentials: 'same-origin',
          redirect: 'error', signal, headers: { Accept: 'application/json', 'X-CSRFToken': session.csrf_token } });
        const body = await response.json().catch(() => ({}));
        if (!response.ok) throw { message: body.error || 'Reports could not be loaded.', signIn: body.sign_in_url };
        setData(body as Workspace);
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof DOMException && error.name === 'TimeoutError') setFailure({ message: 'Request took too long. Check connection and try again.' });
        else if (typeof error === 'object' && error && 'message' in error) setFailure(error as Failure);
        else setFailure({ message: 'Reports could not be loaded. Check connection and try again.' });
      } finally { if (!controller.signal.aborted) setBusy(false); }
    }
    void load(); return () => controller.abort();
  }, [filters.year, filters.quarter, filters.campus, filters.record, new URLSearchParams(location.search).get('consolidation_id')]);

  function apply(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); const values = new FormData(event.currentTarget); const next = new URL(location.href);
    next.searchParams.set('year', String(values.get('year')));
    next.searchParams.set('quarter', String(values.get('quarter')));
    const campus = String(values.get('campus_id') || '');
    campus ? next.searchParams.set('campus_id', campus) : next.searchParams.delete('campus_id');
    next.searchParams.delete('record'); next.searchParams.delete('rtab'); location.assign(next.toString());
  }
  function detailUrl(tab: string) {
    const next = new URL(location.href);
    next.searchParams.set('tab', 'reports'); next.searchParams.set('view', 'react');
    next.searchParams.set('record', filters.record); next.searchParams.set('rtab', tab);
    return next.toString();
  }
  function backToReports() {
    const next = new URL(location.href);
    next.searchParams.delete('record'); next.searchParams.delete('rtab');
    next.searchParams.set('tab', 'reports'); next.searchParams.set('view', 'react');
    return next.toString();
  }

  if (failure) return <section className="reports-error" role="alert"><h1>Reports unavailable</h1><p>{failure.message}</p>
    {failure.signIn && <a className="reports-button" href={failure.signIn}>Sign in again</a>}
    <button className="reports-button" type="button" onClick={() => location.reload()}>Try again</button></section>;

  const role = data?.role || root?.dataset.role;
  const quarterLabel = filters.quarter === '0' ? 'Full year' : `Q${filters.quarter}`;
  const selected = data?.selected;
  if (screen === 'reports' && data) {
    return <div className="reports-workspace" aria-busy={busy}>
      {role === 'coordinator'
        ? <CoordinatorReportsBoard data={data} filters={filters} apply={apply} csrf={csrf} />
        : <DirectorReportsBoard data={data} filters={filters} apply={apply} />}
      {selected && <section className="reports-inline-detail" aria-label="Selected campus report">
        <ReportDetailScreen key={selected.id} report={selected} csrf={csrf} rtab={filters.rtab}
          tabUrl={detailUrl} backUrl={backToReports()} role={role || ''} />
      </section>}
    </div>;
  }
  if (screen === 'consolidation') return <div className="reports-workspace">
    <ReportsNav screen="consolidation" year={filters.year} quarter={filters.quarter} canConsolidate />
    {busy && !data ? <p role="status">Loading consolidation…</p> : <div aria-busy={busy}><ConsolidationWorkspace data={data} csrf={csrf} year={filters.year} quarter={filters.quarter} /></div>}
  </div>;
  return <div className="reports-workspace">
    <ReportsNav screen="reports" year={filters.year} quarter={filters.quarter}
      canConsolidate={role === 'director' || role === 'admin'} />
    <p className="reports-live" role="status" aria-live="polite">{busy ? 'Loading Reports…' : `${data?.reports.length || 0} report versions for ${filters.year} · ${quarterLabel}.`}</p>
    <header className="reports-header"><div><p className="reports-kicker">{role === 'coordinator' ? 'Campus workspace' : 'University workspace'} · {filters.year}</p>
      <h1>Reports</h1><p>Review reported results and endorsed versions for the selected period.</p></div>
      <form className="reports-filters" onSubmit={apply} aria-label="Report filters">
        <label>Calendar year<input name="year" type="number" min="2000" max="9998" defaultValue={filters.year} /></label>
        <label>Period<select name="quarter" defaultValue={filters.quarter}><option value="0">Full year</option>
          {[1, 2, 3, 4].map(q => <option value={q} key={q}>Q{q}</option>)}</select></label>
        {(role === 'director' || role === 'admin') && <label>Campus<select name="campus_id" defaultValue={filters.campus}>
          <option value="">All campuses</option>{data?.campuses.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select></label>}
        <button className="reports-button">Apply filters</button>
      </form>
    </header>
    {data?.analytics_url && <p><a className="reports-text-link" href={data.analytics_url}>Open Analytics</a></p>}

    <section className="reports-deadline" aria-label="Reporting deadline"><div><p className="reports-kicker">Reporting schedule</p>
      <h2>{data?.deadline.configured ? data.deadline.label : 'Reporting deadline not configured'}</h2></div>
      <p>{data?.deadline.reference || 'No dated reporting reference is recorded for this period.'}</p>
    </section>
    {data?.deadline_url && <section className="reports-panel">
      <details className="reports-draft-form"><summary>Record reporting dates</summary>
        <ActionForm action={data.deadline_url} csrf={csrf} label="Save reporting dates">
          <input type="hidden" name="year" value={data.year} />
          <input type="hidden" name="quarter" value={data.quarter || ''} />
          <label>Campus<select name="campus_id" defaultValue={filters.campus}>
            <option value="">University-wide</option>
            {data.campuses.map(campus => <option key={campus.id} value={campus.id}>{campus.name}</option>)}
          </select></label>
          <label>Reporting reference<input name="reference" required maxLength={120} /></label>
          <label>Campus endorsement date<input name="endorsement_due" type="date" /></label>
          <label>University submission date<input name="submission_due" type="date" /></label>
        </ActionForm>
      </details>
    </section>}
    {data?.templates_url && <p><a className="reports-text-link" href={data.templates_url}>Working evidence templates</a></p>}

    {data?.preparation && <ReportPreparation data={data.preparation}
      csrf={csrf} year={data.year} quarter={data.quarter} />}

    <section className="reports-panel" aria-labelledby="reports-table-title"><div className="reports-panel-heading">
      <div><p className="reports-kicker">Campus submissions</p><h2 id="reports-table-title">Report versions</h2></div>
    </div>
    <div className="reports-table-wrap" role="region" aria-label="Campus report versions" tabIndex={0}>
      <table><thead><tr><th scope="col">Reference</th>{(role === 'director' || role === 'admin') && <th scope="col">Campus</th>}
        <th scope="col">Report</th><th scope="col">Scope</th><th scope="col">Status</th><th scope="col">Saved on</th><th scope="col">Endorsed on</th>
        {role === 'director' && <><th scope="col">OVPREI submission</th><th scope="col">Receipt</th></>}</tr></thead>
        <tbody>{(data?.reports || []).map(row => <tr key={row.id}><th scope="row"><a href={row.selection_url}
          aria-current={row.id === selected?.id ? 'true' : undefined}>{row.reference} · v{row.version}</a></th>
          {(role === 'director' || role === 'admin') && <td>{row.campus}</td>}<td>{row.title}</td>
          <td>{row.scope === 'quarterly' ? `Quarterly · Q${row.quarter}` : row.scope}</td><td><span className="reports-status">{row.status}</span></td>
          <td>{date(row.saved_on)}</td><td>{date(row.endorsed_on)}</td>{role === 'director' && <><td>{row.submitted_on ? `Submitted · ${date(row.submitted_on)}` : 'Not submitted'}</td>
            <td>{row.receipt_recorded ? 'Recorded' : 'Not recorded'}</td></>}</tr>)}</tbody></table>
      {busy && <p className="reports-empty">Loading report versions…</p>}
      {!busy && !data?.reports.length && <p className="reports-empty">No report versions match this period.</p>}
    </div></section>

    {selected && <ReportDetail report={selected} csrf={csrf} />}

    {(role === 'director' || role === 'admin') && !selected && <section className="reports-panel" aria-labelledby="consolidation-title">
      <div className="reports-panel-heading"><div><p className="reports-kicker">University reporting</p><h2 id="consolidation-title">Saved consolidation versions</h2></div></div>
      <ul className="reports-consolidations">{(data?.consolidations || []).map(row => <li key={row.id}>
        <a href={row.url}>{row.reference} · v{row.version}</a><span>{row.quarter ? `Q${row.quarter}` : 'Annual'} · {row.status}</span>
        <time>{date(row.saved_on)}</time></li>)}</ul>
      {!busy && !data?.consolidations.length && <p className="reports-empty">No consolidation versions for this period.</p>}
    </section>}
    <p className="reports-note">Report preparation, endorsement, OVPREI submission, and receipt are recorded as separate stages.</p>
  </div>;
}

function ReportPreparation({ data, csrf, year, quarter }: {
  data: NonNullable<Workspace['preparation']>; csrf: string; year: number; quarter: number;
}) {
  return <section className="reports-panel" aria-labelledby="report-preparation">
    <h2 id="report-preparation">Prepare a report</h2>
    <details className="reports-draft-form"><summary>Quarterly report</summary>
      <ActionForm action={data.quarterly_url} csrf={csrf} label="Create quarterly draft">
        <input type="hidden" name="year" value={year} />
        <p>Includes ended activities that meet attendance and evidence requirements for {year}.</p>
        <label>Quarter<select name="quarter" required defaultValue={quarter || ''}>
          <option value="">Choose a quarter</option>
          {[1, 2, 3, 4].map(value => <option key={value} value={value}>Q{value}</option>)}
        </select></label>
      </ActionForm>
    </details>
    <details className="reports-draft-form"><summary>Project report</summary>
      {data.activities.length ? <ActionForm action={data.project_url} csrf={csrf} label="Create project draft">
        <input type="hidden" name="year" value={year} />
        <label>Project report title<input name="title" maxLength={200} required /></label>
        <fieldset><legend>Published campus activities</legend>{data.activities.map(activity =>
          <label className="reports-draft-option" key={activity.id}><input name="activity_id" type="checkbox" value={activity.id} /> {activity.title}</label>)}</fieldset>
      </ActionForm> : <p>No published campus activities are recorded for {year}.</p>}
    </details>
    <details className="reports-draft-form"><summary>Annual report</summary>
      {data.reports.length ? <ActionForm action={data.annual_url} csrf={csrf} label="Create annual draft">
        <input type="hidden" name="year" value={year} />
        <label>Annual report title<input name="title" maxLength={200} required /></label>
        <fieldset><legend>Current endorsed campus reports</legend>{data.reports.map(report =>
          <label className="reports-draft-option" key={report.id}><input name="source_report_id" type="checkbox" value={report.id} />
            {report.title} · {report.reference} v{report.version}</label>)}</fieldset>
      </ActionForm> : <p>No current endorsed reports are recorded for {year}.</p>}
    </details>
  </section>;
}

function ReportsNav({ screen, year, quarter, canConsolidate }: {
  screen: string; year: string; quarter: string; canConsolidate: boolean;
}) {
  const reports = new URL('/workspaces/reports', location.origin);
  reports.searchParams.set('tab', 'reports'); reports.searchParams.set('year', year); reports.searchParams.set('quarter', quarter);
  const consolidation = new URL('/workspaces/reports', location.origin);
  consolidation.searchParams.set('tab', 'consolidation'); consolidation.searchParams.set('year', year); consolidation.searchParams.set('quarter', quarter);
  const analytics = new URL('/workspaces/reports', location.origin);
  analytics.searchParams.set('tab', 'analytics'); analytics.searchParams.set('year', year); analytics.searchParams.set('quarter', quarter);
  return <nav className="reports-tabs" aria-label="Reports sections">
    <a href={reports.toString()} aria-current={screen === 'reports' ? 'page' : undefined}>Reports</a>
    <a href={analytics.toString()}>Analytics</a>
    {canConsolidate && <a href={consolidation.toString()} aria-current={screen === 'consolidation' ? 'page' : undefined}>Consolidation</a>}
  </nav>;
}

function ConsolidationWorkspace({ data, csrf, year, quarter }: { data: Workspace | null; csrf: string;
  year: string; quarter: string }) {
  const pageFromUrl = (key: string, total: number) => Math.min(Math.max(1, Math.ceil(total / 5)),
    Math.max(1, Number.parseInt(new URLSearchParams(location.search).get(key) || '1', 10) || 1));
  const [sourcePage, setSourcePage] = useState(() => pageFromUrl('source_page', data?.consolidation_candidates.length || 0));
  const [savedPage, setSavedPage] = useState(() => pageFromUrl('saved_page', data?.consolidations.length || 0));
  const [selectedIds, setSelectedIds] = useState(() => new Set(
    (data?.consolidation_candidates || []).filter(row => row.selected).map(row => row.id)));
  const candidates = data?.consolidation_candidates || [];
  const saved = data?.consolidations || [];
  function pagination(label: string, page: number, total: number, change: (page: number) => void) {
    const pages = Math.max(1, Math.ceil(total / 5));
    function go(nextPage: number) {
      const url = new URL(location.href);
      url.searchParams.set(label === 'Source reports' ? 'source_page' : 'saved_page', String(nextPage));
      history.replaceState(null, '', url);
      change(nextPage);
    }
    return <nav className="consolidation-pagination" aria-label={`${label} pagination`}>
      <span role="status" aria-live="polite">{total ? `${(page - 1) * 5 + 1}–${Math.min(page * 5, total)} of ${total}` : '0 records'} · Page {page} of {pages}</span>
      <div><button type="button" disabled={page === 1} onClick={() => go(page - 1)} aria-label={`Previous ${label.toLowerCase()} page`}>Previous</button>
        <button type="button" disabled={page === pages} onClick={() => go(page + 1)} aria-label={`Next ${label.toLowerCase()} page`}>Next</button></div>
    </nav>;
  }
  const selected = data?.selected_consolidation;
  if (selected && data) return <ConsolidationPackage pack={selected} csrf={csrf} campuses={data.campuses} />;
  return <div className="consolidation-selection">
    <header className="reports-header"><div><p className="reports-kicker">University reporting · {year}</p>
      <h1>Director consolidation &amp; executive package</h1>
      <p>Select current endorsed campus reports for a saved university package.</p>
    </div></header>
    <form className="reports-filters" method="get" aria-label="Consolidation period">
      <input type="hidden" name="tab" value="consolidation" />
      <label>Year<input name="year" type="number" min="2000" max="9998" defaultValue={year} required /></label>
      <label>Quarter<select name="quarter" defaultValue={quarter}><option value="0">Full year</option>{[1,2,3,4].map(q => <option key={q} value={q}>Q{q}</option>)}</select></label>
      <button className="reports-button" type="submit">Choose period</button>
    </form>
      {(data?.role === 'director') && data.consolidation_save_url && <form className="reports-panel" method="post" action={data.consolidation_save_url}>
        <input type="hidden" name="csrf_token" value={csrf} />
        <div className="reports-panel-heading"><div><h2>Current endorsed reports</h2>
          <p>Choose source versions for the selected period. Drafts are excluded.</p><span className="consolidation-selection-count">{selectedIds.size} selected across all pages</span></div>
          <button className="reports-button" type="submit" disabled={!selectedIds.size}>Save consolidation</button></div>
        <input type="hidden" name="year" value={year} />
        <input type="hidden" name="quarter" value={quarter === '0' ? '' : quarter} />
        {Array.from(selectedIds).map(id => <input type="hidden" key={id} name="report_id" value={id} />)}
        {data.consolidation_candidates.length ? <div className="reports-table-wrap" role="region" aria-label="Reports available for consolidation" tabIndex={0}>
          <table><thead><tr><th scope="col">Select</th><th scope="col">Report</th><th scope="col">Campus</th><th scope="col">Scope</th><th scope="col">Status</th></tr></thead>
            <tbody>{candidates.slice((sourcePage - 1) * 5, sourcePage * 5).map(row => <tr key={row.id}>
              <td><label className="consolidation-checkbox"><input type="checkbox" checked={selectedIds.has(row.id)} onChange={event => {
                const next = new Set(selectedIds); event.target.checked ? next.add(row.id) : next.delete(row.id); setSelectedIds(next);
              }} aria-label={`Select ${row.reference} version ${row.version}`} /></label></td>
              <th scope="row">{row.reference} · v{row.version}<span className="reports-subtext">{row.title}</span></th>
              <td>{row.campus}</td><td>{row.scope === 'quarterly' ? `Quarterly · Q${row.quarter || 'Not recorded'}` : row.scope}</td><td>{row.status}</td>
            </tr>)}</tbody></table>
        </div> : <p className="reports-empty">No current endorsed report versions are available for this period.</p>}
        {pagination('Source reports', sourcePage, candidates.length, setSourcePage)}
      </form>}
      <section className="reports-panel"><div className="reports-panel-heading"><h2>Saved consolidation versions</h2></div>
        <ul className="reports-consolidations">{saved.slice((savedPage - 1) * 5, savedPage * 5).map(row => <li key={row.id}>
          <a href={`/workspaces/reports?tab=consolidation&year=${row.year}&quarter=${row.quarter || 0}&consolidation_id=${row.id}`}>
            {row.reference} · v{row.version}</a><span>{row.year} · {row.quarter ? `Q${row.quarter}` : 'Annual'} · {row.status}</span>
          <time>{date(row.saved_on)}</time></li>)}</ul>
        {!data?.consolidations.length && <p className="reports-empty">No saved consolidation versions for this period.</p>}
        {pagination('Saved versions', savedPage, saved.length, setSavedPage)}
      </section>

  </div>;
}

function ReportDetailScreen({ report, csrf, rtab, tabUrl, backUrl, role }: {
  report: ReportSelection; csrf: string; rtab: string;
  tabUrl: (tab: string) => string; backUrl: string; role: string;
}) {
  const draft = report.status.toLowerCase().includes('draft');
  const endorsed = ['endorsed', 'submitted', 'superseded'].includes(report.status.toLowerCase());
  const items = report.items || [];
  const exclusions = report.exclusions || [];
  const excludedIds = new Set(exclusions.map(row => row.activity_id));
  const included = items.filter(item => !excludedIds.has(item.activity_id));
  const formEntries = Object.entries(report.form_statuses || {});
  const missingDecisions = report.form_kinds.filter(kind => !report.form_statuses[kind]?.status).length;
  const missingDocs = formEntries.filter(([kind, value]) =>
    value.status === 'required' && !report.form_urls[kind]?.view);
  const hasResults = Object.values(report.actual || {}).some(value => String(value || '').trim());
  const checklist = [
    { label: 'Form applicability recorded', ok: formEntries.length > 0 && missingDecisions === 0,
      note: `${formEntries.length} form${formEntries.length === 1 ? '' : 's'} with a recorded decision` },
    { label: 'Required report evidence uploaded', ok: missingDecisions === 0 && missingDocs.length === 0,
      note: missingDecisions ? 'Record form applicability before checking required report evidence'
        : missingDocs.length ? missingDocs.map(([kind]) => report.form_labels[kind] || kind).join(', ') : 'All required report forms have a document' },
    { label: 'Included activities recorded', ok: included.length > 0, note: `${included.length} included` },
    { label: 'Results supplied', ok: hasResults, note: hasResults ? 'Reported results recorded' : 'No results entered yet' },
    { label: 'Exclusions justified', ok: exclusions.every(row => !!row.reason), note: `${exclusions.length} excluded` },
  ];
  const figures = report.results || report.frozen || {};
  const completeness = report.evidence_complete;
  const period = `${report.quarter ? `Q${report.quarter}` : 'Annual'} ${report.year}`;
  const linkage = ['endorsed', 'submitted'].includes(report.status.toLowerCase())
    ? 'included when selected in consolidation' : 'not yet included';
  const endorsementEntry = (report.timeline || []).find(entry => /endors/i.test(entry.action));
  const timeline = [
    { label: 'Preparation', ok: true, note: `Saved ${date(report.saved_on)}` },
    { label: 'Campus endorsement', ok: endorsed || report.status.toLowerCase() === 'submitted',
      note: endorsed || report.status.toLowerCase() === 'submitted'
        ? `Endorsed ${date(report.endorsed_on)}` : draft ? 'Current stage' : report.status },
    { label: 'Extension Services Director review', ok: report.status.toLowerCase() === 'submitted',
      note: report.status.toLowerCase() === 'submitted' ? 'Under university review'
        : endorsed ? 'Frozen version' : 'Upcoming' },
    { label: 'Submission to OVPREI', ok: !!report.submitted_on,
      note: report.submitted_on ? `Submitted ${date(report.submitted_on)}` : 'Via university package' },
    { label: 'Receipt recorded', ok: !!report.receipt,
      note: report.receipt ? `Received ${date(report.receipt.received_at)}` : 'Upcoming' },
  ];
  const tabs: Array<[string, string]> = [['summary', 'Summary'],
    ['activities', 'Activities & evidence'], ['history', 'History']];
  const current = tabs.some(([key]) => key === rtab) ? rtab : 'summary';
  const activityUrl = (id: number, detail?: string) => {
    const next = new URL('/workspaces/activities', location.origin);
    next.searchParams.set('year', String(report.year)); next.searchParams.set('tab', 'all');
    next.searchParams.set('record', String(id)); next.searchParams.set('view', 'react');
    if (detail) next.searchParams.set('detail', detail);
    return next.toString();
  };

  return <div className="rd-screen">
    <header className="rd-head">
      <a className="rd-back" href={backUrl}>← Back to reports</a>
      <div className="rd-head-top">
        <span className="rd-ref">{report.reference} · v{report.version}</span>
        <span className={`rd-badge rd-badge--${endorsed ? 'success' : draft ? 'warning' : 'danger'}`}>{report.status}</span>
        {role === 'director' && <span className="rd-badge rd-badge--outline">Director review</span>}
      </div>
      <h2>{period} {report.campus} campus accomplishment report</h2>
      <p>{included.length} included · {exclusions.length} excluded · Generated {date(report.saved_on)} · University package linkage: {linkage}</p>
    </header>
    <ol className="rd-timeline" aria-label="Report workflow">{timeline.map((step, index) => <li key={step.label}
      aria-current={index === timeline.findIndex(entry => !entry.ok) ? 'step' : undefined}
      className={step.ok ? 'is-ok' : index === timeline.findIndex(entry => !entry.ok) ? 'is-current' : 'is-upcoming'}>
      <span aria-hidden="true">{step.ok ? '✓' : '○'}</span><div><p>{step.label}</p><span>{step.note}</span></div>
    </li>)}</ol>
    <nav className="rd-tabs" aria-label="Report detail views">{tabs.map(([key, label]) =>
      <a key={key} href={tabUrl(key)} aria-current={current === key ? 'page' : undefined}>{label}</a>)}</nav>

    {current === 'summary' && <div className="rd-tab">
      <div className="rd-metrics">
        <div className="rd-metric"><span className="rd-metric-top"><span>Included activities</span><span className="rd-badge rd-badge--info">Version</span></span>
          <strong>{figures.overall_count ?? included.length}</strong><span className="rd-metric-src">{report.reference} v{report.version}</span></div>
        <div className="rd-metric"><span className="rd-metric-top"><span>Recorded present</span><span className="rd-badge rd-badge--info">Recorded</span></span>
          <strong>{figures.attendance_verified ?? 'Not recorded'}</strong><span className="rd-metric-src">Physical presence only</span></div>
        <div className="rd-metric"><span className="rd-metric-top"><span>Beneficiaries reached</span><span className="rd-badge rd-badge--neutral">Reported</span></span>
          <strong>{figures.beneficiary_encounters ?? 'Not recorded'}</strong>
          <span className="rd-metric-src">Sum of reported activity counts; individuals may repeat</span></div>
        <div className="rd-metric"><span className="rd-metric-top"><span>Evidence completeness</span>
          <span className="rd-badge rd-badge--warning">{endorsed ? 'Frozen' : 'Draft'}</span></span>
          <strong className="rd-metric-text">{completeness === true ? 'Complete' : completeness === false ? 'Incomplete' : 'Not recorded'}</strong>
          <span className="rd-metric-src">{completeness == null ? 'Completeness was not stored in this version' : 'Required activity evidence; not authenticity or impact'}</span></div>
      </div>
      <div className="rd-split">
        <section className="rd-card"><div className="rd-card-head"><h3>Readiness &amp; endorsement</h3>
          <span className={`rd-badge rd-badge--${endorsed ? 'success' : draft ? 'warning' : 'danger'}`}>{report.status}</span></div>
          <p>{draft ? 'This version is still a campus-private draft.' : 'This version is the official endorsed record.'}</p>
          <ul className="rd-checklist">{(endorsed ? [{ label: 'Endorsed version is read-only.', ok: true, note: 'Saved figures and evidence references are retained.' }] : checklist).map(row => <li key={row.label} className={row.ok ? 'is-ok' : 'is-warn'}>
            <span aria-hidden="true">{row.ok ? '✓' : '!'}</span><span><strong>{row.label}</strong><small>{row.note}</small></span>
          </li>)}</ul>
          {draft && <div className="rd-notice"><strong>This version will become read-only.</strong>
            <p>Later corrections are saved as a new version. The previously endorsed record is never overwritten.</p></div>}
          {endorsed && <div className="rd-notice rd-notice--ok"><strong>Endorsed · read-only</strong>
            <p>Version {report.version} is frozen. Corrections create a new version and retain this record.</p></div>}
          {role === 'director' && draft && <div className="rd-notice rd-notice--warn"><strong>Director access is restricted</strong>
            <p>This draft is campus-private and not available to the Director role.</p></div>}
          {report.export_urls.pdf && <p className="rd-actions"><a href={report.export_urls.pdf}>Export PDF</a>
            <a href={report.export_urls.xlsx}>Export XLSX</a></p>}
          {report.actions.endorse && <PostForm action={report.actions.endorse} csrf={csrf}
            title="Endorse report" confirm="Endorse this report version? It will become read-only.">
            <p>Endorsement freezes this version and makes it read-only.</p></PostForm>}
          {report.actions.return_report && <PostForm action={report.actions.return_report} csrf={csrf}
            title="Return for correction" fields={[{ name: 'note', label: 'Return reason', required: true, minLength: 3, maxLength: 2000 }]} />}
          {report.actions.ovprei && <PostForm action={report.actions.ovprei} csrf={csrf} title="Record OVPREI submission"
            fields={[{ name: 'submission_reference', label: 'Submission reference', required: true, maxLength: 120 },
              { name: 'submitted_at', label: 'Submission date', type: 'date', required: true }]} />}
          {(report.actions.receipt || report.receipt) && <section className="rd-card">
            <h3>OVPREI receipt</h3>{report.receipt
              ? <p role="status">Receipt {report.receipt.reference} received {date(report.receipt.received_at)}.</p>
              : <form method="post" action={report.actions.receipt} encType="multipart/form-data">
                <input type="hidden" name="csrf_token" value={csrf} />
                <label>Receipt reference<input name="receipt_reference" required maxLength={120} /></label>
                <label>Date received<input type="date" name="received_at" required /></label>
                <label>Receipt document, if supplied<input type="file" name="receipt_document" accept=".pdf,.docx" /></label>
                <button className="rd-button" type="submit">Record receipt</button>
              </form>}
          </section>}
          {report.actions.revise && <PostForm action={report.actions.revise} csrf={csrf} title="Create corrected version"
            confirm="Create a corrected version? The endorsed version remains preserved." />}
        </section>
        <div className="rd-stack">
          <section className="rd-card"><h3>Version identity</h3><dl className="rd-kv">
            <div><dt>Reference</dt><dd className="rd-mono">{report.reference}</dd></div>
            <div><dt>Version</dt><dd className="rd-mono">v{report.version}</dd></div>
            <div><dt>Period</dt><dd>{period}</dd></div>
            <div><dt>Campus</dt><dd>{report.campus}</dd></div>
            <div><dt>Generated</dt><dd>{date(report.saved_on)}</dd></div>
            <div><dt>Reporting deadline</dt><dd>{report.deadline?.configured ? report.deadline.label : 'Not configured'}</dd></div>
            <div><dt>State</dt><dd>{report.status}</dd></div>
          </dl></section>
          <section className="rd-card"><h3>Endorsement record</h3>
            {endorsementEntry || report.endorsed_on ? <dl className="rd-kv">
              <div><dt>Endorsed by</dt><dd>{report.endorsed_by || endorsementEntry?.actor || 'Not recorded'}</dd></div>
              <div><dt>Role</dt><dd>Campus Extension Coordinator</dd></div>
              <div><dt>Date</dt><dd>{date(report.endorsed_on || endorsementEntry?.recorded_at || null)}</dd></div>
            </dl> : <p>No endorsement recorded. Drafts do not count as official accomplishments.</p>}
            <p>Endorsement is a campus action. University submission and receipt are recorded separately.</p>
          </section>
        </div>
      </div>
    </div>}

    {current === 'activities' && <div className="rd-tab">
      <div className="rd-notice"><strong>Source distinctions are preserved</strong>
        <p>Included and excluded activities are separate. Excluding an activity does not delete its attendance or evidence record.</p></div>
      <section className="rd-card"><div className="rd-card-head"><h3>Included activities</h3>
        <span className="rd-badge rd-badge--success">{included.length} included</span></div>
        <p>Expand a row for its evidence links and recorded results.</p>
        {included.length ? included.map(item => <details key={item.id} className="rd-disclose"><summary>
          <span><span className="rd-mono">{item.reference}</span> · {item.title}</span><span className="rd-badge rd-badge--outline">{item.category_codes.join(', ') || item.category}</span></summary>
          <dl className="rd-kv">
            <div><dt>Category</dt><dd>{item.category}</dd></div>
            <div><dt>Conducted</dt><dd>{item.conducted ? 'Conducted' : 'Not conducted'}</dd></div>
            <div><dt>Participation</dt><dd>{item.participated ? 'Participation recorded' : 'No participation recorded'}</dd></div>
            <div><dt>Beneficiaries</dt><dd>{item.beneficiary_encounters ?? 'Not recorded'}</dd></div>
            <div><dt>Indicators</dt><dd>{item.category_codes.join(', ') || 'None recorded'}</dd></div>
          </dl>
          <p className="rd-actions"><a href={activityUrl(item.activity_id)}>Open activity record</a><a href={activityUrl(item.activity_id, 'documents')}>View activity evidence</a></p>
        </details>) : <p>No included activities are recorded for this report.</p>}
      </section>
      <section className="rd-card"><div className="rd-card-head"><h3>Excluded activities</h3>
        <span className="rd-badge rd-badge--warning">{exclusions.length} excluded</span></div>
        {exclusions.length ? <ul className="rd-list">{exclusions.map(row => {
          const item = items.find(entry => entry.activity_id === row.activity_id);
          return <li key={row.activity_id}><span><strong className="rd-mono">{item?.reference || `Activity ${row.activity_id}`}</strong><span className="rd-excluded-title">{item?.title || 'Activity record'}</span>
            <small>Excluded reason: {row.reason || 'Not recorded'}</small></span>
            <a href={activityUrl(row.activity_id, 'documents')}>{draft && role === 'coordinator' ? 'Fix evidence' : 'View evidence'}</a></li>;
        })}</ul> : <p>No exclusions recorded for this report.</p>}
      </section>
      <section className="rd-card rd-inclusion"><h3>{report.include_url ? 'Include ready activities' : 'How activities enter this report'}</h3>
        <p>{report.scope === 'quarterly'
          ? 'Creating a quarterly draft automatically includes published activities from this campus whose start date falls in the quarter, whose delivery has ended, and whose attendance and required evidence are complete.'
          : report.scope === 'annual' ? 'Annual drafts reuse activities from the endorsed campus report versions selected when the draft is created.' : 'Project drafts include the campus activities selected when the report is created.'}</p>
        {report.include_url ? <><p>For activities completed after draft creation, select ready records below and include them before endorsement. Existing results and exclusions are retained.</p>
          {report.eligible_activities.length ? <ActionForm action={report.include_url} csrf={csrf} label="Include selected activities">
            {report.eligible_activities.map(activity => <label className="rd-include-option" key={activity.id}><input type="checkbox" name="activity_id" value={activity.id} /> <span><span className="rd-mono">{activity.reference}</span> · {activity.title}</span></label>)}
          </ActionForm> : <p>No additional ready activities in this campus and quarter. Complete missing attendance or evidence in Activities, then refresh this report.</p>}
        </> : <p>{endorsed ? 'This version is read-only. Later additions belong in a new draft or corrected version.' : 'Activity membership follows the source selection used to create this report.'}</p>}
        <a className="reports-text-link" href={`/workspaces/activities?year=${report.year}&tab=all&view=react`}>Open campus activities</a>
      </section>
      <section className="rd-card"><h3>Means of Verification index</h3>
        <div className="rd-table-wrap" tabIndex={0} role="region" aria-label="Means of Verification index"><table>
          <thead><tr><th scope="col">Form</th><th scope="col">Applicability</th><th scope="col">Latest upload</th></tr></thead>
          <tbody>{formEntries.length ? formEntries.map(([kind, value]) => <tr key={kind}>
            <th scope="row">{report.form_labels[kind] || kind}</th>
            <td>{value.status === 'not_applicable' ? 'Not applicable' : value.status === 'required' ? 'Required' : 'Not recorded'}</td>
            <td>{report.form_urls[kind]?.view
              ? <a href={report.form_urls[kind].view}>{report.form_urls[kind].name || 'View document'}</a>
              : value.status === 'not_applicable' ? (value.reason || '—') : 'Not uploaded'}</td>
          </tr>) : <tr><td colSpan={3}>No form decisions are recorded for this draft.</td></tr>}</tbody>
        </table></div>
      </section>
      {draft && report.actions.forms && <details className="rd-card rd-edit-disclosure"><summary>Edit report forms, results &amp; exclusions</summary>
        <div className="rd-editor"><ReportEditor report={report} csrf={csrf} /></div>
      </details>}
    </div>}

    {current === 'history' && <div className="rd-tab">
      <section className="rd-card"><div className="rd-card-head"><h3>Version history</h3></div>
        <p>Endorsed and superseded versions are retained. Nothing is overwritten.</p>
        <ul className="rd-list">{report.timeline.length ? report.timeline.map(entry => <li key={entry.id}>
          <span><strong className="rd-mono">{report.reference} · {entry.action}</strong>
            <small>{entry.actor} · {date(entry.recorded_at)}</small></span>
          <span className="rd-badge rd-badge--neutral">Recorded</span>
        </li>) : <li>No recorded history entries.</li>}</ul>
      </section>
      <section className="rd-card"><h3>Timeline</h3>
        <ol className="rd-timeline rd-timeline--inline">{timeline.map(step => <li key={step.label}
          className={step.ok ? 'is-ok' : 'is-upcoming'}><span aria-hidden="true">{step.ok ? '✓' : '○'}</span>
          <div><p>{step.label}</p><span>{step.note}</span></div></li>)}</ol>
      </section>
    </div>}
  </div>;
}

function ReportDetail({ report, csrf }: { report: ReportSelection; csrf: string }) {
  const stages = [
    ['Saved On', date(report.saved_on)],
    ['Endorsed On', date(report.endorsed_on)],
    ['OVPREI Submission', date(report.submitted_on)],
    ['OVPREI Receipt', report.receipt_recorded ? 'Recorded' : 'Not recorded'],
  ];
  const resultLabels = {
    overall_count: 'Activities',
    beneficiary_encounters: 'Beneficiaries Reached',
    attendance_verified: 'Recorded Present',
    reported_volunteers: 'Number of Actual Volunteers',
  };
  return <section className="reports-panel" aria-labelledby="selected-report-title">
    <div className="reports-panel-heading">
      <div><p className="reports-kicker">{report.reference} · v{report.version} · {report.status}</p>
        <h2 id="selected-report-title">{report.title}</h2></div>
    </div>
    <ol className="reports-stages" aria-label="Recorded Report Workflow">
      {stages.map(([label, value]) => <li key={label}><strong>{label}</strong><span>{value}</span></li>)}
    </ol>
    {report.results && <div className="reports-version-results">
      <h3>Endorsed Version</h3>
      <dl>{Object.entries(resultLabels).map(([key, label]) => <div key={key}>
        <dt>{label}</dt><dd>{report.results?.[key] ?? 'Not recorded'}</dd>
      </div>)}</dl>
      <p>Beneficiary counts may include the same person across multiple activities.</p>
      {report.export_urls.pdf && <p className="reports-exports">
        <a href={report.export_urls.pdf}>Download PDF</a>
        <a href={report.export_urls.xlsx}>Download Excel</a>
      </p>}
    </div>}
    {report.status.toLowerCase() === 'draft' && report.actions.forms &&
      <ReportEditor report={report} csrf={csrf} />}
    {report.frozen && Object.keys(report.frozen).length > 0 && <section className="reports-version-results">
      <h3>Frozen report snapshot</h3>
      <dl><div><dt>Overall activity count</dt><dd>{report.frozen.overall_count ?? 'Not recorded'}</dd></div>
        <div><dt>Recorded present</dt><dd>{report.frozen.attendance_verified ?? 'Not recorded'}</dd></div>
        <div><dt>Beneficiary encounters</dt><dd>{report.frozen.beneficiary_encounters ?? 'Not recorded'}</dd></div></dl>
      <p>Exports use this snapshot. Supporting documents and named rosters are excluded.</p>
    </section>}
    {report.actions.endorse && <PostForm action={report.actions.endorse} csrf={csrf}
      title="Endorse to Director" confirm="Endorse this report version? It will become read-only."><p>This version becomes read-only after endorsement.</p></PostForm>}
    {report.actions.return_report && <PostForm action={report.actions.return_report} csrf={csrf}
      title="Return for correction" fields={[{ name: 'note', label: 'Return reason', required: true, minLength: 3, maxLength: 2000 }]} />}
    {report.actions.ovprei && <PostForm action={report.actions.ovprei} csrf={csrf} title="Record OVPREI submission"
      fields={[{ name: 'submission_reference', label: 'Submission reference', required: true, maxLength: 120 },
        { name: 'submitted_at', label: 'Submission date', type: 'date', required: true }]} />}
    {(report.actions.receipt || report.receipt) && <section className="reports-panel"><h3>OVPREI receipt</h3>
      {report.receipt ? <p role="status">Receipt {report.receipt.reference} received {date(report.receipt.received_at)}.</p> :
        <form method="post" action={report.actions.receipt} encType="multipart/form-data">
          <input type="hidden" name="csrf_token" value={csrf} />
          <label>Receipt reference<input name="receipt_reference" required maxLength={120} /></label>
          <label>Date received<input type="date" name="received_at" required /></label>
          <label>Receipt document, if supplied<input type="file" name="receipt_document" accept=".pdf,.docx" /></label>
          <button className="reports-button" type="submit">Record receipt</button>
        </form>}
    </section>}
    {report.actions.revise && <PostForm action={report.actions.revise} csrf={csrf} title="Create corrected version"
      confirm="Create a corrected version? The endorsed version remains preserved." />}
    {report.timeline.length > 0 && <section className="reports-version-results" aria-labelledby="report-history-title">
      <h3 id="report-history-title">Version history</h3>
      <ol className="reports-consolidations">{report.timeline.map(entry => <li key={entry.id}>
        <strong>{entry.action}</strong><span>{entry.actor}</span><time>{date(entry.recorded_at)}</time>
      </li>)}</ol>
    </section>}
  </section>;
}

function ReportEditor({ report, csrf }: { report: ReportSelection; csrf: string }) {
  const expected = ['beneficiaries', 'beneficiary_groups', 'volunteers', 'services', 'outcomes'];
  const actual = ['beneficiaries', 'beneficiary_groups', 'reported_volunteers', 'services', 'outcomes',
    'challenges', 'recommendations', 'survey_summary', 'documented_hours'];
  const labels = (key: string) => key.replaceAll('_', ' ').replace(/\b\w/g, value => value.toUpperCase());
  return <div className="reports-edit-stack">
    <section className="reports-panel"><h3>Supplied forms</h3>
      <p>Choose Required or Not applicable for each form. A form is not mandatory until its applicability is recorded.</p>
      <form method="post" action={report.actions.forms!} encType="multipart/form-data">
        <input type="hidden" name="csrf_token" value={csrf} />
        {report.form_kinds.map(kind => <fieldset key={kind}>
          <legend>{report.form_labels[kind]}</legend>
          <label>Decision<select name={`forms.${kind}.status`} defaultValue={report.form_statuses[kind]?.status || ''}>
            <option value="">Not recorded</option><option value="required">Required</option><option value="not_applicable">Not applicable</option>
          </select></label>
          <label>Reason<input name={`forms.${kind}.reason`} maxLength={2000} defaultValue={report.form_statuses[kind]?.reason || ''} /></label>
          <label>Upload document<input type="file" name={`forms.${kind}.document`} accept=".pdf,.docx" /></label>
          {report.form_urls[kind] && <p><a href={report.form_urls[kind].view}>View current document</a></p>}
        </fieldset>)}
        <button className="reports-button" type="submit">Save form decisions</button>
      </form>
    </section>
    <section className="reports-panel"><h3>Expected and actual results</h3>
      <p>Complete expected and actual beneficiaries, beneficiary groups, volunteers, services, and outcomes before endorsing a quarterly report. Enter N/A where a measure does not apply. Attendance records presence; it does not measure impact, satisfaction, or service hours.</p>
      <form method="post" action={report.actions.results}>
        <input type="hidden" name="csrf_token" value={csrf} />
        <fieldset><legend>Expected</legend>{expected.map(key => <label key={key}>{labels(key)}
          <input name={`expected.${key}`} maxLength={2000} required={report.scope === 'quarterly'} defaultValue={report.expected[key] || ''} /></label>)}</fieldset>
        <fieldset><legend>Actual</legend>{actual.map(key => <label key={key}>{labels(key)}
          <input name={`actual.${key}`} maxLength={2000} required={report.scope === 'quarterly' && ['beneficiaries', 'beneficiary_groups', 'reported_volunteers', 'services', 'outcomes'].includes(key)} defaultValue={report.actual[key] || ''} /></label>)}</fieldset>
        <button className="reports-button" type="submit">Save results</button>
      </form>
    </section>
    <section className="reports-panel"><h3>Included activities and indicators</h3>
      {report.items.length ? <ul className="reports-edit-items">{report.items.map(item => <li key={item.id}>
        <strong>{item.title}</strong>
        <form method="post" action={item.save_url}>
          <input type="hidden" name="csrf_token" value={csrf} />
          <label>Primary category<input name="category" maxLength={50} defaultValue={item.category} /></label>
          <label className="reports-check"><input type="checkbox" name="conducted" defaultChecked={item.conducted} /> Conducted</label>
          <label className="reports-check"><input type="checkbox" name="participated" defaultChecked={item.participated} /> Participated</label>
          {report.category_groups.map(group => <fieldset key={group.code}><legend>Group {group.code} · {group.label}</legend>
            {group.items.map(category => <label className="reports-check" key={category.code}>
              <input type="checkbox" name={`item.${item.id}.codes`} value={category.code}
                defaultChecked={item.category_codes.includes(category.code)} /> {category.code} · {category.label}
            </label>)}</fieldset>)}
          <label>Beneficiary encounters<input type="number" name={`item.${item.id}.beneficiary_encounters`}
            min="0" step="1" defaultValue={item.beneficiary_encounters ?? ''} /></label>
          <label className="reports-check"><input type="checkbox" name={`item.${item.id}.distinct_person`}
            defaultChecked={item.distinct_person_supported} /> Distinct person supported</label>
          <button className="reports-button reports-button--quiet" type="submit">Save activity</button>
        </form>
      </li>)}</ul> : <p className="reports-empty">No activities are included in this report.</p>}
    </section>
    {report.items.length > 0 && <section className="reports-panel"><h3>Activity exclusions</h3>
      <form method="post" action={report.actions.exclusions}>
        <input type="hidden" name="csrf_token" value={csrf} />
        {report.items.map(item => {
          const excluded = report.exclusions.find(row => row.activity_id === item.activity_id);
          return <fieldset key={item.activity_id}><legend>{item.title}</legend>
            <label className="reports-check"><input type="checkbox" name="exclusion.activity_id" value={item.activity_id}
              defaultChecked={Boolean(excluded)} /> Exclude this activity</label>
            <label>Reason<input name={`exclusion.reason.${item.activity_id}`} maxLength={2000} defaultValue={excluded?.reason || ''} /></label>
          </fieldset>;
        })}
        <button className="reports-button reports-button--quiet" type="submit">Save exclusions</button>
      </form>
    </section>}
  </div>;
}

function PostForm({ action, csrf, title, confirm, fields, children }: { action: string; csrf: string;
  title: string; confirm?: string; fields?: Array<{ name: string; label: string; type?: string;
    required?: boolean; minLength?: number; maxLength?: number }>; children?: React.ReactNode }) {
  return <section className="reports-panel"><h3>{title}</h3>{children}
    <form method="post" action={action} onSubmit={event => {
      if (confirm && !window.confirm(confirm)) event.preventDefault();
    }}>
      <input type="hidden" name="csrf_token" value={csrf} />
      {fields?.map(field => <label key={field.name}>{field.label}
        {field.name === 'note' ? <textarea name={field.name} required={field.required}
          minLength={field.minLength} maxLength={field.maxLength} rows={3} /> :
          <input name={field.name} type={field.type || 'text'} required={field.required}
            minLength={field.minLength} maxLength={field.maxLength} />}
      </label>)}
      <button className="reports-button" type="submit">{title}</button>
    </form>
  </section>;
}

function date(value: string | null) {
  return value ? new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium' }).format(new Date(value)) : 'Not recorded';
}

if (root) createRoot(root).render(<ReportsApp />);
