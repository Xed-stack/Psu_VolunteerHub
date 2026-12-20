import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ActionForm } from '../shared/ActionForm';
import './reports.css';
import type { SavedPackage } from './ConsolidationPackage';
import { DirectorConsolidation, type ConsolidationUI } from './DirectorConsolidation';
import { useInlineNavigation } from '../shared/useInlineNavigation';
import { CoordinatorReports } from './CoordinatorReports';
import './coordinator.css';
import { correctionPresets, focusCorrection } from './correctionPresets';
import { DirectorReportReview } from './DirectorReportReview';
import { DirectorReportsBoard, type DirectorDirectory } from './DirectorReportsBoard';
import { additionalActualResults, expectedValue, reasonFieldId, resultRows } from './EndorsementSummary';
import { FormReview, formNumbers, ratingNote, type SourceReview } from './FormReview';
import { MatchingReasons } from './MatchingReasons';

export type RecoveryEntries = [string, [string, string][]][];
export type Report = {
  recovery_url?: string; recovery?: {entries: RecoveryEntries; token: string} | null;
  draft_url?: string; draft_owner?: number; draft_revision?: string; id: number; reference: string; version: number; title: string;
  campus: string; scope: string; year: number; quarter: number | null; status: string;
  saved_on: string | null; endorsed_on: string | null; submitted_on: string | null;
  receipt_recorded: boolean; url: string; selection_url: string;
  item_count: number; exclusion_count: number; return_reason?: string | null; replaces_version?: number | null; revise_url?: string | null; revised_draft?: {id: number; version: number} | null };
export type ReportSelection = Report & {
  attendance_lock_ms?: number;
  readiness_checks: Array<{label: string; ok: boolean; section: string}>; results: Record<string, string | number | null> | null;
  include_url: string | null; eligible_activities: Array<{ id: number; reference: string; title: string }>;
  evidence_complete: boolean | null; endorsed_by: string | null;
  export_urls: Partial<Record<'pdf' | 'xlsx', string>>;
  expected: Record<string, string>; actual: Record<string, string>;
  preview?: import('./Reconciliation').Totals;
  requirements?: ActivityRequirement[];
  expected_defaults?: Record<string, string>; recorded_present?: number | null;
  reported_volunteer_suggestion?: number | null;
  impact_suggestion?: { base: string; value: string | null; count: number; automatic: boolean };
  correction?: { original: Record<string, string | number>; options: Record<string, { value: string; label: string; source_id: string; source_field: string }> };
  supporting_suggestions?: Record<string, { value: string; source_id: string; label: string; kind: string }>;
  evidence_conflicts?: Record<string, { value: string; source_id: string; label: string; kind: string; source_field: string }[]>;
  terminal_items?: Record<number, { source_id: string; label: string; role?: 'conducted' | 'participated'; encounters?: number }>;
  terminal_actual_suggestion?: { source_id: string; label: string; values: Record<string, string> };
  expected_sources?: string[];
  reason_suggestions?: Record<string, { status: string; reason: string; activities: number }>;
  form_reviews?: Record<string, SourceReview>;
  reuse_options?: Record<string, Array<{id: string; label: string}>>;
  terminal_attachment_source?: string | null;
  terminal_report_suggestion?: string | null;
  form_statuses: Record<string, { status?: string; reason?: string }>;
  form_kinds: string[]; form_labels: Record<string, string>;
  form_urls: Record<string, { view: string; download: string; name: string }>;
  frozen: Record<string, any>; exclusions: Array<{ activity_id: number; reason: string }>;
  items: Array<{ id: number; activity_id: number; impact_review_date?: string | null; reference: string; title: string; category: string;
    conducted: boolean; participated: boolean; beneficiary_encounters: number | null;
    distinct_person_supported: boolean; category_codes: string[]; save_url: string; unit?: string | null; readiness_note?: string | null; activity_url?: string; evidence_versions?: Record<string, {name?: string; version?: number}> }>;
  category_groups: Array<{ code: string; label: string; items: Array<{ code: string; label: string }> }>;
  actions: Partial<Record<'forms' | 'results' | 'exclusions' | 'endorse' | 'return_report' |
    'ovprei' | 'receipt' | 'revise', string>>;
  timeline: Array<{ id: number; action: string; actor: string; recorded_at: string | null }>;
  receipt: { reference: string; received_at: string } | null;
  deadline: { configured: boolean; label: string; reference?: string | null } };
export type ActivityRequirement = {id: number; title: string; quarter: number; locked: boolean;
  missing: number; evidence: string[]; attendance_url: string; evidence_url: string};

export type Workspace = {
  role: string; year: number; quarter: number; campus_id: number | null; campus_name: string | null;
  reports: Report[];
  selected: ReportSelection | null;
  consolidations: Array<{ id: number; reference: string; version: number; year: number;
    quarter: number | null; status: string; saved_on: string | null; url: string }>;
  consolidation_candidates: Array<{ id: number; reference: string; version: number; title: string;
    campus: string; quarter: number | null; scope: string; status: string; selected: boolean }>;
  selected_consolidation: SavedPackage | null;
  consolidation_ui: ConsolidationUI | null;
  consolidate_url: string | null;
  consolidation_save_url: string | null;
  deadline_url: string | null;
  templates_url: string | null;
  deadline: { configured: boolean; label: string; reference?: string | null; overdue?: boolean };
  preparation: null | { requirements: ActivityRequirement[]; quarterly_url: string; project_url: string; annual_url: string;
    activities: Array<{ id: number; title: string }>;
    reports: Array<{ id: number; title: string; reference: string; version: number }> };
  campuses: Array<{ id: number; name: string }>;
  analytics_url: string;
  annual_progress: null | { target: number | null; actual: number; endorsed_reports?: number };
  history: Report[];
  directory: Report[];
  director_directory: DirectorDirectory | null;
};
type Failure = { message: string; signIn?: string };
const root = document.getElementById('reports-root');


function stateFromUrl() {
  const params = new URL(location.href).searchParams;
  return { year: params.get('year') || root?.dataset.year || String(new Date().getFullYear()),
    quarter: params.get('quarter') || root?.dataset.quarter || '0', campus: params.get('campus_id') || '',
    record: params.get('record') || '', rtab: params.get('rtab') || 'summary' };
}

function ReportsApp() {
  const filters = stateFromUrl();
  const [data, setData] = useState<Workspace | null>(null);
  const [refresh, setRefresh] = useState(0);
  const navigationRevision = useInlineNavigation(root, ['record', 'rtab', 'review', 'report_page', 'report_history', 'history_page', 'consolidation_id', 'ctab', 'source_page', 'saved_page', 'return_to'], data);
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
        if (filters.record && root!.dataset.role === 'coordinator') query.set('record', filters.record);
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
  }, [refresh, filters.year, filters.quarter, filters.campus, filters.record, new URLSearchParams(location.search).get('consolidation_id')]);

  function apply(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); const values = new FormData(event.currentTarget); const next = new URL(location.href);
    next.searchParams.set('year', String(values.get('year')));
    next.searchParams.set('quarter', String(values.get('quarter')));
    const campus = String(values.get('campus_id') || '');
    campus ? next.searchParams.set('campus_id', campus) : next.searchParams.delete('campus_id');
    for (const key of ['record','rtab','report_page','history_page','report_history','review','return_to']) next.searchParams.delete(key); location.assign(next.toString());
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
    next.searchParams.delete('review');
    next.searchParams.set('tab', 'reports'); next.searchParams.set('view', 'react');
    return next.toString();
  }

  if (failure) return <section className="reports-error" role="alert"><h1>Reports unavailable</h1><p>{failure.message}</p>
    {failure.signIn && <a className="reports-button" href={failure.signIn}>Sign in again</a>}
    <button className="reports-button" type="button" onClick={() => location.reload()}>Try again</button></section>;

  const role = data?.role || root?.dataset.role;
  const quarterLabel = filters.quarter === '0' ? 'Full year' : `Q${filters.quarter}`;
  const selected = data?.selected;
  if (screen === 'reports' && ['director', 'admin'].includes(role || '') &&
    (filters.record || new URLSearchParams(location.search).get('review') === 'awaiting')) {
    return <DirectorReportReview key={`${filters.year}-${filters.quarter}-${filters.campus}-${filters.record}-${navigationRevision}`}
      filters={filters} csrf={csrf} backUrl={backToReports()} />;
  }
  if (screen === 'reports' && data) {
    if (role === 'coordinator') return <CoordinatorReports data={data} filters={filters} apply={apply} csrf={csrf} backUrl={backToReports()} onRefresh={() => setRefresh(value => value + 1)} editor={selected?.status === 'Draft' ? <ReportEditor key={selected.draft_revision || selected.id} report={selected} csrf={csrf} /> : null} />;
    return <div className="reports-workspace" aria-busy={busy}>
      <DirectorReportsBoard data={data} filters={filters} apply={apply} />
      {selected && <section className="reports-inline-detail" aria-label="Selected campus report">
        <ReportDetailScreen key={selected.id} report={selected} csrf={csrf} rtab={filters.rtab}
          tabUrl={detailUrl} backUrl={backToReports()} role={role || ''} />
      </section>}
    </div>;
  }
  if (screen === 'consolidation') {
    const requested = new URLSearchParams(location.search).get('consolidation_id');
    const loaded = data && (requested ? String(data.selected_consolidation?.id) === requested : !data.selected_consolidation);
    return busy || !loaded ? <p className="reports-loading" role="status">Loading consolidation package…</p>
      : <ConsolidationWorkspace key={navigationRevision} data={data} csrf={csrf} year={filters.year} quarter={filters.quarter} />;
  }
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
        {role === 'director' && <><th scope="col">Historical submission</th><th scope="col">Historical receipt</th></>}</tr></thead>
        <tbody>{(data?.reports || []).map(row => <tr key={row.id}><th scope="row"><a href={row.selection_url}
          aria-current={row.id === selected?.id ? 'true' : undefined}>{row.reference} · v{row.version}</a></th>
          {(role === 'director' || role === 'admin') && <td>{row.campus}</td>}<td>{row.title}</td>
          <td>{row.scope === 'quarterly' ? `Quarterly · Q${row.quarter}` : row.scope}</td><td><span className="reports-status">{row.status}</span></td>
          <td>{date(row.saved_on)}</td><td>{date(row.endorsed_on)}</td>{role === 'director' && <><td>{row.submitted_on ? `Submitted · ${date(row.submitted_on)}` : '—'}</td>
            <td>{row.receipt_recorded ? 'Recorded' : '—'}</td></>}</tr>)}</tbody></table>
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
    <p className="reports-note">Prepare the OVPREI report outside this system using a saved university consolidation CSV. Earlier submission records remain available as history.</p>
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
  return data ? <DirectorConsolidation key={`${year}-${quarter}-${data.selected_consolidation?.id || 'new'}`}
    initial={data} csrf={csrf} /> : <p role="status">Loading consolidation package…</p>;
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
    ...(report.submitted_on ? [{ label: 'Historical OVPREI submission', ok: true,
      note: `Submitted ${date(report.submitted_on)}` }] : []),
    ...(report.receipt ? [{ label: 'Historical receipt', ok: true,
      note: `Received ${date(report.receipt.received_at)}` }] : []),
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
          {report.receipt && <section className="rd-card"><h3>Historical OVPREI receipt</h3>
            <p>Receipt {report.receipt.reference} received {date(report.receipt.received_at)}.</p></section>}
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
            <p>Endorsement is a campus action. The Director prepares the OVPREI report outside this system from the saved consolidation CSV.</p>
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
    {report.receipt && <section className="reports-panel"><h3>Historical OVPREI receipt</h3>
      <p>Receipt {report.receipt.reference} received {date(report.receipt.received_at)}.</p></section>}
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

function FollowUp({ suggestion }: { suggestion: NonNullable<ReportSelection['impact_suggestion']> }) {
  const { base, value, count } = suggestion;
  const [current, setCurrent] = useState(suggestion.automatic ? value : base);
  const container = React.useRef<HTMLDivElement>(null);
  useEffect(() => {
    const form = container.current?.closest('form');
    const field = form?.elements.namedItem('actual.recommendations');
    if (!form || !(field instanceof HTMLInputElement)) return;
    const sync = () => {
      const marker = form.elements.namedItem('impact_follow_up');
      if (marker instanceof HTMLInputElement) marker.disabled = !value || field.value !== value;
      setCurrent(field.value);
    };
    sync();
    field.addEventListener('input', sync);
    form.addEventListener('draft:restored', sync);
    return () => {
      field.removeEventListener('input', sync);
      form.removeEventListener('draft:restored', sync);
    };
  }, [value]);
  const added = current === value;
  return <div ref={container} className="cr-follow-up">
    <input type="hidden" name="impact_follow_up" value="1" disabled={!added} />
    {!value ? <small>Five-year follow-ups exceed the 2,000-character limit. Add a shorter recommendation manually.</small>
      : (added || current === base) && <>
        <small>{count === 1 ? 'One five-year follow-up' : count + ' five-year follow-ups'} {added ? 'included' : 'available'}.</small>
        <button type="button" className="reports-button cr-impact-review" onClick={event => {
          const field = event.currentTarget.form?.elements.namedItem('actual.recommendations');
          if (!(field instanceof HTMLInputElement) || field.value !== current) return;
          field.value = added ? base : value;
          field.dispatchEvent(new Event('input', { bubbles: true }));
          field.focus();
        }}>{added ? 'Remove' : 'Add'} {count === 1 ? 'follow-up' : 'follow-ups'}</button>
      </>}
  </div>;
}

function ImpactReview({ item }: { item: ReportSelection['items'][number] }) {
  return <button type="button" className="reports-button cr-impact-review" onClick={event => {
    const form = event.currentTarget.form;
    const field = form?.elements.namedItem('actual.recommendations');
    if (!(field instanceof HTMLInputElement)) return;
    const note = `Assess the impact of ${item.title} on ${item.impact_review_date}.`;
    field.focus();
    if (field.value.includes(note)) return;
    const previous = field.value.trim();
    const value = previous ? previous + (/[.!?]$/.test(previous) ? ' ' : '. ') + note : note;
    if (value.length > field.maxLength) {
      field.setCustomValidity('Shorten the recommendation to fit the five-year follow-up.');
      field.reportValidity();
      field.setCustomValidity('');
      return;
    }
    const source = form?.elements.namedItem('terminal_actual_source.recommendations');
    if (source instanceof HTMLInputElement) source.value = '';
    field.value = value;
    field.dispatchEvent(new Event('input', { bubbles: true }));
  }}>Add five-year impact review for {item.title} on {item.impact_review_date}</button>;
}

function ReportEditor({ report, csrf }: { report: ReportSelection; csrf: string }) {
  const suggestedId = report.terminal_report_suggestion;
  const suggestedFile = report.reuse_options?.terminal_report?.find(file => file.id === suggestedId);
  const [reuse, setReuse] = useState((): Record<string, string> => suggestedFile
    ? { terminal_report: suggestedFile.id } : {});
  const [decisions, setDecisions] = useState<Record<string, string>>({});
  const formsRef = React.useRef<HTMLFormElement>(null);
  const [summaries, setSummaries] = useState<Record<string, { text: string; missing: boolean }>>({});
  const refreshFrame = React.useRef(0);
  function scheduleForms() {
    cancelAnimationFrame(refreshFrame.current);
    refreshFrame.current = requestAnimationFrame(refreshForms);
  }
  function refreshForms() {
    const form = formsRef.current;
    if (!form) return;
    const entries = new FormData(form);
    const next: typeof summaries = {};
    for (const kind of report.form_kinds) {
      const prefix = 'forms.' + kind + '.';
      const status = entries.get(prefix + 'status');
      const upload = entries.get(prefix + 'document');
      const file = upload instanceof File && upload.name;
      const source = String(entries.get(prefix + 'reuse') || '');
      const reason = String(entries.get(prefix + 'reason') || '').trim();
      const saved = report.form_urls[kind]?.name;
      const missing = !status || !reason || (status === 'required' && !file && !source && !saved);
      const text = !status ? 'Choose a decision' : !reason ? 'Add a reason'
        : status === 'not_applicable' ? 'Not applicable'
        : file ? 'Selected · ' + file : source ? 'Selected · ' + (report.reuse_options?.[kind]?.find(item => item.id === source)?.label || source)
        : saved ? 'Attached · ' + saved : 'Attach a document';
      next[kind] = { text, missing };
    }
    setSummaries(next);
  }
  useEffect(() => {
    scheduleForms();
    return () => cancelAnimationFrame(refreshFrame.current);
  }, [report, reuse, decisions]);
  useEffect(() => {
    for (const [kind, entry] of Object.entries(summaries)) {
      if (!entry.missing) continue;
      const row = formsRef.current?.querySelector<HTMLDetailsElement>(`details[data-kind="${kind}"]`);
      if (row) {
        row.open = true;
        const group = row.closest('.cr-other');
        if (group instanceof HTMLDetailsElement) group.open = true;
      }
    }
  }, [summaries]);
  const defaults = report.expected_defaults || {};
  const sources = report.expected_sources || [];
  const expected = resultRows.map(([, key]) => key);
  const actual = [...resultRows.map(([, , key]) => key), ...additionalActualResults.map(([, key]) => key)];
  const volunteerSuggestion = report.reported_volunteer_suggestion;
  const terminalActual = report.terminal_actual_suggestion;
  const requested = correctionPresets.filter(p => report.correction && report.return_reason?.includes(p.note));
  const targets = requested.filter(p => p.field).map(p => p.field.slice('actual.'.length));
  const focused = targets.length > 0 && targets.length === requested.length;
  const optional = (label: string, content: React.ReactNode) => focused
    ? <details className="cr-other"><summary>{label}</summary>{content}</details> : content;
  const labels = (key: string) => key.replaceAll('_', ' ').replace(/\b\w/g, value => value.toUpperCase());
  const paired = report.scope === 'quarterly' && !report.correction;
  const completeForms = report.form_kinds.filter(kind => summaries[kind] && !summaries[kind].missing).length;
  const ratingNotes = report.form_kinds.map(kind => ratingNote(report.form_reviews?.[reuse[kind]])).filter(Boolean);
  const expectedInput = (key: string) => <label key={key}>{paired ? 'Expected ' + labels(key).toLowerCase() : labels(key)}
    <input name={`expected.${key}`} maxLength={2000} required={report.scope === 'quarterly'} defaultValue={expectedValue(report, key)} />
    {report.expected[key] == null && defaults[key] && <small>Suggested from the included proposals</small>}
  </label>;
  const followUp = paired && report.items.some(item => item.impact_review_date);
  const orderedActual = followUp
    ? ['recommendations', ...actual.filter(key => key !== 'recommendations')]
    : actual;
  return <div className={paired ? 'reports-edit-stack cr-quarterly-edit' : 'reports-edit-stack'}>
    <details className="cr-other cr-supplied" key={report.id}>
      <summary>Supplied forms · <span role="status">{completeForms} of {report.form_kinds.length} decisions complete</span>
        {ratingNotes.map((note, index) => <small key={index}> {note}</small>)}
      </summary>
      <section id="cr-forms" className="reports-panel" tabIndex={-1} aria-label="Supplied forms">
      <p>Expand a form to review its source, decision and reason.</p>
      <form ref={formsRef} onInput={scheduleForms} onChange={scheduleForms} method="post" action={report.actions.forms!} encType="multipart/form-data">
        <input type="hidden" name="csrf_token" value={csrf} />
        {report.reason_suggestions && Object.keys(report.reason_suggestions).length > 0 &&
          <MatchingReasons report={report} />}
        {report.form_kinds.map(kind => {
          const suggestion = report.reason_suggestions?.[kind];
          const decision = decisions[kind] ?? report.form_statuses[kind]?.status;
          const sourceId = reuse[kind] || '';
          const note = ratingNote(report.form_reviews?.[sourceId]);
          return <details className="cr-form-row" key={kind} data-kind={kind}>
          <summary><strong>{formNumbers[kind]} {report.form_labels[kind]}</strong>
            <span>{summaries[kind]?.text}</span>{note && <small>{note}</small>}</summary>
          <fieldset id={`cr-attachment-${kind}`} tabIndex={-1}>
          <legend>{report.form_labels[kind]}</legend>
          <FormReview key={sourceId} report={report} kind={kind} sourceId={sourceId} />
          <input type="hidden" name={`forms.${kind}.suggested`} defaultValue="" />
          <label>Decision<select name={`forms.${kind}.status`} defaultValue={report.form_statuses[kind]?.status || ''}
            onChange={event => {
              const value = event.currentTarget.value;
              setDecisions(previous => ({ ...previous, [kind]: value }));
              if (value === 'not_applicable' && reuse[kind])
                setReuse(previous => ({ ...previous, [kind]: '' }));
            }}>
            <option value="">Not recorded</option><option value="required">Required</option><option value="not_applicable">Not applicable</option>
          </select></label>
          <label>Reason<input id={reasonFieldId(kind)} name={`forms.${kind}.reason`} maxLength={2000} defaultValue={report.form_statuses[kind]?.reason || ''} /></label>
          {suggestion && report.form_statuses[kind]?.reason !== suggestion.reason && <div className="cr-reason-suggestion">
            <p><strong>Suggested reason</strong> · {suggestion.reason}</p>
            <p>{suggestion.activities === 1 ? 'From the included activity.' : `Based on all ${suggestion.activities} included activities.`}{' '}
              {decision !== suggestion.status && `Choose ${suggestion.status === 'required' ? 'Required' : 'Not applicable'} to use it.`}</p>
          </div>}
          {kind === 'terminal_report' && suggestedId && (suggestedFile
            ? reuse[kind] === suggestedFile.id && <p className="cr-terminal-suggestion">
                <strong>Suggested verified file</strong>{' · '}{suggestedFile.label}.
                {' '}{decision === 'required' ? 'Review or change the selection below.' : 'Choose Required to attach it, or change the selection below.'}
              </p>
            : <p className="cr-terminal-suggestion">The suggested verified file is no longer available. Select a current activity document or upload a replacement.</p>)}
          {report.reuse_options?.[kind]?.length && <label>Use activity document
            <select name={`forms.${kind}.reuse`} value={reuse[kind] || ''}
              onChange={event => { const value = event.target.value; setReuse(previous => ({...previous, [kind]: value})); }}>
              <option value="">{report.form_urls[kind] ? 'Keep current file or upload a replacement'
                : kind === 'terminal_report' && suggestedId ? 'No activity document selected' : 'Upload a new file'}</option>
              {report.reuse_options[kind].map(file => <option key={file.id} value={file.id}>{file.label}</option>)}
            </select></label>}
          {!reuse[kind] && <label>Upload document<input type="file" name={`forms.${kind}.document`} accept=".pdf,.docx" /></label>}
          {report.form_urls[kind] && <p><a href={report.form_urls[kind].view}>View {report.form_urls[kind].name}</a></p>}
        </fieldset></details>;
        })}
        <button className="reports-button" type="submit">Save form decisions</button>
      </form>
      </section>
    </details>
    <section id="cr-results" className="reports-panel" tabIndex={-1}><h3>Expected and actual results</h3>
      <p>Complete expected and actual beneficiaries, beneficiary groups, volunteers, services, and outcomes before endorsing a quarterly report. Enter N/A where a measure does not apply. Attendance records presence; it does not measure impact, satisfaction, or service hours.</p>
      <form method="post" action={report.actions.results}>
        <input type="hidden" name="csrf_token" value={csrf} />
        {optional('Expected results', <fieldset><legend>{paired ? 'Proposal sources' : 'Expected'}</legend>
          {report.scope === 'quarterly' && <p>Review the suggested values before saving. Blank fields need your input.</p>}
          {sources.length > 0 && expected.some(key => defaults[key] && report.expected[key] == null) &&
            <p className="cr-source-note"><strong>Proposal sources</strong> · {sources.slice(0, 3).join(' · ')}
              {sources.length > 3 ? ` · ${sources.length - 3} more` : ''}. Each proposal counts once.</p>}
          {!paired && expected.map(expectedInput)}</fieldset>)}
        {volunteerSuggestion != null && <input type="hidden" name="volunteer_attendance_suggestion" defaultValue={volunteerSuggestion} />}
        <fieldset><legend>{paired ? 'Expected and actual' : 'Actual'}</legend>
          {terminalActual && <p id="cr-terminal-actual-source" className="cr-source-note">
            <strong>Suggested from verified terminal report</strong>{' · '}{terminalActual.label}. Review or edit the suggested results.
          </p>}
          {[true, false].map(target => {
            const keys = target ? targets.filter(key => orderedActual.includes(key)) : orderedActual.filter(key => !targets.includes(key));
            if (!keys.length) return null;
            const fields = keys.map((key, index) => {
              const nextKey = target && keys[index + 1];
              const suggestVolunteer = key === 'reported_volunteers' && volunteerSuggestion != null;
              const terminalValue = terminalActual?.values[key];
              const evidence = report.supporting_suggestions?.[key];
              const conflict = report.evidence_conflicts?.[key];
              const option = target ? report.correction?.options[key] : undefined;
              const sourceField = evidence ? `evidence_source.${key}` : suggestVolunteer ? 'volunteer_attendance_suggestion'
                : terminalValue ? `terminal_actual_source.${key}` : option?.source_field || '';
              const saved = String(report.actual[key] ?? '');
              const follow = key === 'recommendations' && report.impact_suggestion;
              const initial = follow && follow.automatic ? follow.value! : saved.trim() ? saved : evidence?.value ?? terminalValue ?? (suggestVolunteer ? String(volunteerSuggestion) : '');
              const original = String(report.correction?.original[key] ?? '');
              const offer = option && option.value !== initial && option.value !== original;
              const request = requested.find(item => item.field === `actual.${key}`);
              const source = option && report.form_reviews?.[option.source_id];
              const description = evidence ? `cr-source-${key}` : suggestVolunteer ? 'cr-volunteer-source'
                : terminalValue ? 'cr-terminal-actual-source' : undefined;
              const planned = paired && resultRows.find(row => row[2] === key)?.[1];
              return <React.Fragment key={key}><div className={target ? 'cr-compare' : planned ? 'cr-paired' : undefined}>
                {planned && expectedInput(planned)}
                {request && <div id={`cr-request-${key}`} className="cr-evidence-option">
                  <strong>Director’s request</strong>
                  <p>{requested.length === 1 ? report.return_reason : request.note}</p>
                </div>}
                {target && <div><strong>Returned v{report.replaces_version}</strong><p>{original || 'Blank'}</p></div>}
                <label>{target ? 'Corrected ' + labels(key).toLowerCase() : planned ? 'Actual ' + labels(planned).toLowerCase() : labels(key)}
                {offer && !terminalValue && !evidence && !suggestVolunteer && <input type="hidden" name={sourceField} data-correction-source={option.source_id} defaultValue="" />}
                {evidence && <input type="hidden" name={sourceField} defaultValue={evidence.source_id} />}
                {terminalValue && <input type="hidden" name={sourceField} defaultValue={terminalActual?.source_id} />}
                <input name={`actual.${key}`} id={followUp && key === 'recommendations' ? 'cr-recommendations' : undefined} maxLength={2000} required={report.scope === 'quarterly' && ['beneficiaries', 'beneficiary_groups', 'reported_volunteers', 'services', 'outcomes'].includes(key)}
                  defaultValue={initial}
                  aria-describedby={[request && `cr-request-${key}`, conflict && `cr-conflict-${key}`, description].filter(Boolean).join(' ') || undefined}
                  onChange={conflict ? event => {
                    for (const choice of conflict) {
                      const marker = event.currentTarget.form?.elements.namedItem(choice.source_field);
                      if (marker instanceof HTMLInputElement) marker.value = '';
                    }
                  } : sourceField ? event => {
                    const source = event.currentTarget.form?.elements.namedItem(sourceField);
                    if (source instanceof HTMLInputElement) {
                      const restored = follow && (event.currentTarget.value === follow.value || event.currentTarget.value === follow.base);
                      source.value = restored && terminalValue ? terminalActual?.source_id || '' : '';
                    }
                  } : undefined} />
                {evidence && <small id={`cr-source-${key}`}>Suggested from verified {report.form_labels[evidence.kind].toLowerCase()} ({evidence.label}).</small>}
                {suggestVolunteer && <small id="cr-volunteer-source">Closed volunteer attendance recorded {volunteerSuggestion} present. Edit if your reportable total differs.</small>}
              </label>
              {conflict && <div className="cr-evidence-option">
                <strong id={`cr-conflict-${key}`}>Verified forms disagree. Choose a value or enter your own.</strong>
                {conflict.map(choice => <div key={choice.source_id}>
                  <input type="hidden" name={choice.source_field} data-correction-source={choice.source_id} defaultValue="" />
                  <p>{choice.value}</p>
                  <button type="button" className="reports-button" onClick={event => {
                    const form = event.currentTarget.form;
                    const field = form?.elements.namedItem(`actual.${key}`);
                    if (!(field instanceof HTMLInputElement)) return;
                    if (field.value && field.value !== choice.value && !window.confirm('Replace the current value with this verified result?')) return;
                    field.value = choice.value;
                    for (const other of conflict) {
                      const marker = form?.elements.namedItem(other.source_field);
                      if (marker instanceof HTMLInputElement) marker.value = other === choice ? choice.source_id : '';
                    }
                    field.dispatchEvent(new Event('input', { bubbles: true }));
                    field.focus();
                  }}>Use {report.form_labels[choice.kind]} value</button>
                </div>)}
              </div>}
              {option &&
                <div className="cr-evidence-option"><strong>Verified evidence</strong>{' '}
                  {source ? <a href={source.url} target="_blank" rel="noopener noreferrer">{option.label}</a> : option.label}
                  <p>{option.value === original ? 'Matches the returned value. Enter any additional detail requested.' : option.value}</p>
                  {offer && <button type="button" className="reports-button" onClick={event => {
                    const input = event.currentTarget.form?.elements.namedItem(`actual.${key}`);
                    if (!(input instanceof HTMLInputElement)) return;
                    if (input.value !== original && input.value && !window.confirm('Replace your edited value with the verified result?')) return;
                    const marker = input.form?.elements.namedItem(sourceField);
                    if (!(marker instanceof HTMLInputElement)) return;
                    marker.value = option.source_id;
                    input.value = option.value;
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                    input.focus();
                  }}>Use verified {labels(key).toLowerCase()}</button>}
                </div>}
              </div>
              {nextKey && <button type="button" className="reports-button" onClick={event => {
                const field = event.currentTarget.form?.elements.namedItem(`actual.${nextKey}`);
                if (field instanceof HTMLInputElement) focusCorrection(field, report.correction?.original[nextKey]);
              }}>Next request · {labels(nextKey).toLowerCase()}</button>}
              {key === 'reported_volunteers' && volunteerSuggestion == null && report.recorded_present != null && <button type="button" className="reports-button" onClick={event => {
                const field = event.currentTarget.form?.elements.namedItem('actual.reported_volunteers');
                if (field instanceof HTMLInputElement) {
                  if (field.value.trim() && !window.confirm('Replace the current reported volunteer count with the attendance total?')) return;
                  field.value = String(report.recorded_present);
                  field.dispatchEvent(new Event('input', { bubbles: true }));
                  field.focus();
                }
              }}>Use attendance total ({report.recorded_present})</button>}
              {follow && <FollowUp suggestion={follow} />}
              {key === 'recommendations' && !paired && report.items.map(item => item.impact_review_date &&
                <ImpactReview key={item.id} item={item} />)}
              </React.Fragment>;
            });
            return <React.Fragment key={String(target)}>{target ? fields : optional('Other actual results', fields)}</React.Fragment>;
          })}
        </fieldset>
        <button className="reports-button" type="submit">Save results</button>
      </form>
    </section>
    {optional('Included activities and indicators', <section id="cr-indicators" className="reports-panel" tabIndex={-1}><h3>Included activities and indicators</h3>
      {report.items.length ? <ul className="reports-edit-items">{report.items.map(item => {
        const suggestion = report.terminal_items?.[item.id];
        return <li key={item.id}>
        <strong>{item.title}</strong>
        <form data-report-item={item.id} data-suggested={suggestion ? 'true' : undefined} method="post" action={item.save_url}>
          <input type="hidden" name="csrf_token" value={csrf} />
          {suggestion && <>
            <input type="hidden" name="terminal_item_source" value={suggestion.source_id} />
            <p className="cr-terminal-suggestion">Review or edit the {[suggestion.role && 'campus role',
              suggestion.encounters != null && 'beneficiary encounters'].filter(Boolean).join(' and ')} suggested by the verified terminal report ({suggestion.label}).</p>
          </>}
          <label>Primary category<input name="category" maxLength={50} defaultValue={item.category} /></label>
          <label className="reports-check"><input id={`cr-classification-${item.id}`} type="checkbox" name="conducted" defaultChecked={item.conducted || suggestion?.role === 'conducted'} /> Conducted</label>
          <label className="reports-check"><input type="checkbox" name="participated" defaultChecked={item.participated || suggestion?.role === 'participated'} /> Participated</label>
          <label>Beneficiary encounters<input id={`cr-encounters-${item.id}`} type="number" name={`item.${item.id}.beneficiary_encounters`}
            min="0" step="1" inputMode="numeric" autoComplete="off" defaultValue={item.beneficiary_encounters ?? suggestion?.encounters ?? ''} /></label>
          {report.category_groups.map(group => <fieldset key={group.code}><legend>Group {group.code} · {group.label}</legend>
            {group.items.map(category => <label className="reports-check" key={category.code}>
              <input type="checkbox" name={`item.${item.id}.codes`} value={category.code}
                defaultChecked={item.category_codes.includes(category.code)} /> {category.code} · {category.label}
            </label>)}</fieldset>)}
          <label className="reports-check"><input type="checkbox" name={`item.${item.id}.distinct_person`}
            defaultChecked={item.distinct_person_supported} /> Distinct person supported</label>
          <button className="reports-button reports-button--quiet" type="submit">Save activity</button>
        </form>
      </li>; })}</ul> : <p className="reports-empty">No activities are included in this report.</p>}
    </section>)}
    {report.items.length > 0 && optional('Activity exclusions (' + report.exclusions.length + ')', <section id="cr-exclusions" className="reports-panel"><h3>Activity exclusions</h3>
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
    </section>)}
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
