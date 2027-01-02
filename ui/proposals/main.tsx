import { ActivityLinks, type ActivityActions } from './ActivityLinks';
import { focusStep } from '../shared/focusStep';
import React, { useEffect, useId, useRef, useState } from 'react';
import { useInlineNavigation } from '../shared/useInlineNavigation';
import { createRoot } from 'react-dom/client';
import { ReviewForms, type ReviewActions, type DraftTarget, type ReviewFindings } from './ReviewForms';
import { ReviewNavigationGuard } from './ReviewNavigationGuard';
import { CoordinatorMasterlistsBoard } from './CoordinatorMasterlists';
import { ActionForm } from '../shared/ActionForm';
import { PdfPreview } from '../shared/PdfPreview';
import { ApprovalEvidenceForm, GroupedApprovalEvidenceForm, sharedApprovalDetails, type ApprovalEvidenceItem } from './ApprovalEvidenceForm';
import './proposals.css';
import { DirectorApproval } from './DirectorApproval';
import { masterlistDate } from './masterlistTime';

function reviewLabel(status?: string | null) {
  if (status === 'Confirmed') return 'Approved by Director';
  if (status === 'Endorsed') return 'Submitted to Director';
  return status;
}

type CampusCoverage = {
  campus: string; reference: string; version: number; status: string;
  commitment: number | null; units_verified: number; units_total: number; revisions: number;
  covered: number; total: number; url: string;
};

type CallPeriod = { campus: string; is_open: boolean; opens_at: string | null;
  deadline_at: string | null; commitment: number | null; commitment_submitted_at: string | null };
type CallSummary = { total: number; pending: number; accepted: number; confirmed: number; returned: number; rejected: number };
type ProposalRow = {
  review_state?: string;
  unit_verified?: boolean;
  id: number;
  reference: string;
  version: number;
  title?: string;
  year?: number;
  status_label?: string;
  planning_reference_identifier?: string | null;
  planning_verified?: boolean;
  has_planning_document?: boolean;
  university_target?: number | null;
  periods?: CallPeriod[];
  submission_summary?: CallSummary;
  planning_reference_title?: string | null;
  coverage?: CampusCoverage[];
  target_campuses?: number[];
  call_count?: number;
  open_count?: number;
  deadline?: string | null;
  department?: string;
  campus?: string;
  status?: string;
  submitted_at?: string;
  item_count?: number;
  unit_coverage?: string;
  endorsed_by?: string;
  endorsed_on?: string | null;
  updated_by?: string; updated_on?: string | null;
  url: string;
  workspace_url?: string;
  received_memorandum?: boolean; campus_memo_name?: string;
  next_action?: string;
  include?: string | null;
  call_actions?: Partial<Record<'initialize' | 'open' | 'memo_suggestions' | 'public' | 'submissions' | 'close', string>>;
};

type ProposalAction = { action: string; actor_label: string; created_at: string | null;
  version: number; stage: string; reason: string | null };
export type MasterlistOption = { id: number; call_id: number; reference: string; title: string;
  department?: string; unit_verified?: boolean; version?: number; selectable?: boolean; document_url?: string };

export type ProposalWorkspace = {
  role: string;
  scope: { campus_id: number | null; campus_name: string | null };
  year: number;
  cycle_years?: number[];
  reporting_deadline?: string | null;
  next_annual_call?: { year: number; url: string } | null;
  tab: 'call' | 'submissions' | 'masterlist';
  call_id: number | null;
  record: number | null;
  rows: ProposalRow[];
  returns?: Array<{ id: number; url: string; campus: string; reference: string; version: number }>;
  selected: null | { kind: string; id: number; reference: string; version: number; title?: string;
    campus?: string; department?: string; college?: string; status?: string; status_label?: string;
    submitted_at?: string; return_deadline?: string | null; requires_new_pdf?: boolean;
    unit_verified?: boolean; url: string;
    progress?: Array<{ label: string; meta: string; state: 'done' | 'current' | 'upcoming' | 'blocked'; date: string | null }>;
    proponent?: string | null; email?: string | null; beneficiaries?: string | number | null; volunteers?: string | number | null;
    planning_alignment?: string | null;
    target_campuses?: string[];
    target_campus_ids?: number[]; received_memorandum?: boolean; campus_memo_name?: string;
    call_actions?: Partial<Record<'edit' | 'open' | 'memo_suggestions' | 'commitment' | 'close' | 'public' | 'submissions' | 'initialize', string>>;
    planning_reference_title?: string | null; planning_reference_identifier?: string | null;
    university_target?: number | null; planning_verified?: boolean; released_at?: string | null;
    periods?: CallPeriod[]; submission_summary?: CallSummary;
    return_note?: string | null; confirmation_reference?: string | null;
    requires_correction_response?: boolean; previous_return_note?: string | null; correction_response?: string | null;
    items?: Array<ApprovalEvidenceItem & { reference: string; title: string; department: string;
      status: string; covered_revision: number | null; evidence_url: string | null;
      evidence?: { name: string; file_url: string; download_url: string } | null;
      unit_verified?: boolean; document?: { name?: string; view_url: string; download_url: string } | null;
      activity_url?: string | null; activity_label?: string | null; prepare_activity?: string | null } & ActivityActions>;
    readiness?: { can_endorse: boolean; checks: Array<{ key: string; label: string; ok: boolean }> };
    history?: ProposalAction[]; revised_id?: number | null; previous_id?: number | null;
    confirmed_on?: string | null; confirmed_by?: string | null;
    updated_by?: string; updated_on?: string | null; unit_coverage?: string;
    blocked_proposals?: Array<{ id: number; reference: string; version: number; title: string; department: string; reason: string; url: string }>;
    call_id?: number | null; endorsed_by?: string; endorsed_on?: string | null;
    coverage?: { covered: number; total: number };
    shared_documents?: Array<{ id: number; reference: string }>;
    masterlist_actions?: Record<string, string | null>;
    membership_options?: MasterlistOption[];
    review?: ReviewActions; findings?: ReviewFindings | null;
    accept_into?: DraftTarget | null;
    include_action?: string | null;
    draft_choices?: DraftChoice[];
    newer_revision_url?: string | null;
    decision_note?: string | null; rejection_reason?: string | null;
    document?: { file_url?: string; view_url: string; download_url: string } | null;
    workflow?: { stage: string; responsible: string; waiting_since: string | null;
      next_action: string; overdue: boolean; history: ProposalAction[] };
    prepare_activity?: string | null; activity_url?: string | null } & ActivityActions;
  campuses: Array<{ id: number; name: string }>;
  call_options: Array<{ id: number; label: string; status: string }>;
  masterlist_options: MasterlistOption[];
  masterlist_total?: number;
  submission_total?: number;
  masterlist_counts?: Partial<Record<'draft' | 'endorsed' | 'returned' | 'confirmed', number>>;
  actions: { new_call: string | null; create_masterlist: string | null; submissions: string; masterlists: string; calls: string };
};

type Failure = { message: string; signIn?: string };
const root = document.getElementById('proposals-root');

function selectedState() {
  const params = new URLSearchParams(window.location.search);
  const fallbackYear = Number(root?.getAttribute('data-default-year')) || new Date().getFullYear();
  const year = Number(params.get('year')) || fallbackYear;
  const initialTab = root?.getAttribute('data-initial-tab') || 'submissions';
  const tab = params.get('tab') || initialTab;
  return { year, tab, campus: params.get('campus_id') || '',
    call: params.get('call_id') || '', record: params.get('record') || '' };
}

function OverviewApp() {
  const [data, setData] = useState<ProposalWorkspace | null>(null);
  useInlineNavigation(root, ['record', 'detail', 'detail_page'], data);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState(true);
  const [csrf, setCsrf] = useState('');
  const [refresh, setRefresh] = useState(0);
  const filters = selectedState();

  useEffect(() => {
    const readOnly = data?.role === 'coordinator' && data.tab === 'masterlist'
      && data.selected?.status === 'Endorsed';
    const coverage = data?.role === 'director' && data.tab === 'call';
    if (!readOnly && !coverage) return;
    function refreshVisible() {
      if (!document.hidden && !root?.querySelector('[data-inline-dirty="true"], dialog[open]'))
        setRefresh(count => count + 1);
    }
    document.addEventListener('visibilitychange', refreshVisible);
    return () => document.removeEventListener('visibilitychange', refreshVisible);
  }, [data]);

  useEffect(() => {
    if (!root) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]);
    async function load() {
      setBusy(true);
      setFailure(null);
      try {
        const sessionResponse = await fetch(root!.getAttribute('data-session-url')!, {
          credentials: 'same-origin', signal, redirect: 'error',
          headers: { Accept: 'application/json' },
        });
        if (!sessionResponse.ok) {
          const body = await sessionResponse.json().catch(() => ({}));
          throw { message: 'Your session ended. Sign in again to continue.',
            signIn: body.sign_in_url } satisfies Failure;
        }
        const session = await sessionResponse.json();
        setCsrf(session.csrf_token || '');
        const query = new URLSearchParams({ year: String(filters.year), tab: filters.tab });
        if (filters.campus) query.set('campus_id', filters.campus);
        if (filters.call) query.set('call_id', filters.call);
        if (filters.record) query.set('record', filters.record);
        const response = await fetch(`${root!.getAttribute('data-api-url')}?${query}`, {
          credentials: 'same-origin', signal, redirect: 'error',
          headers: { Accept: 'application/json', 'X-CSRFToken': session.csrf_token },
        });
        if (!response.ok) {
          const body = await response.json().catch(() => ({}));
          throw { message: body.error ?? 'Proposal workspace could not be loaded.',
            signIn: body.sign_in_url } satisfies Failure;
        }
        let workspace: ProposalWorkspace = await response.json();
        const call = workspace.selected?.kind === 'call' ? workspace.selected : workspace.rows[0];
        const initialize = workspace.role === 'coordinator' && workspace.tab === 'call'
          ? call?.call_actions?.initialize : undefined;
        if (initialize) {
          const prepared = await fetch(initialize, { method: 'POST', credentials: 'same-origin', signal,
            headers: { Accept: 'application/json', 'X-CSRFToken': session.csrf_token } });
          if (!prepared.ok) throw { message: 'Could not prepare the campus submission link. Refresh to try again.' } satisfies Failure;
          const updated = await fetch(`${root!.getAttribute('data-api-url')}?${query}`, {
            credentials: 'same-origin', signal, redirect: 'error', headers: { Accept: 'application/json' },
          });
          if (!updated.ok) throw { message: 'Could not reload the campus call. Refresh to try again.' } satisfies Failure;
          workspace = await updated.json();
        }
        setData(workspace);
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof DOMException && error.name === 'TimeoutError') {
          setFailure({ message: 'The request took too long. Check your connection and try again.' });
        } else if (typeof error === 'object' && error && 'message' in error) {
          setFailure(error as Failure);
        } else {
          setFailure({ message: 'Proposal workspace could not be loaded. Check your connection and try again.' });
        }
      } finally {
        if (!controller.signal.aborted) setBusy(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [filters.year, filters.tab, filters.campus, filters.call, filters.record, refresh]);

  function applyFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const next = new URL(window.location.href);
    next.searchParams.set('year', String(values.get('year')));
    next.searchParams.set('tab', filters.tab);
    const campus = String(values.get('campus_id') || '');
    const call = String(values.get('call_id') || '');
    campus ? next.searchParams.set('campus_id', campus) : next.searchParams.delete('campus_id');
    call ? next.searchParams.set('call_id', call) : next.searchParams.delete('call_id');
    next.searchParams.delete('record');
    window.location.assign(next.toString());
  }

  function tabUrl(tab: ProposalWorkspace['tab']) {
    const next = new URL(window.location.href);
    next.searchParams.set('tab', tab);
    next.searchParams.delete('proposal');
    next.searchParams.delete('record');
    return next.toString();
  }

  if (failure) return <section className="proposals-error" role="alert">
    <h1>Annual Proposals unavailable</h1><p>{failure.message}</p>
    {failure.signIn && <a className="proposals-button" href={failure.signIn}>Sign in again</a>}
    <button className="proposals-button proposals-button--quiet" type="button"
      onClick={() => window.location.reload()}>Try again</button>
  </section>;

  const role = data?.role || root?.getAttribute('data-role');
  const tab = data?.tab || (filters.tab as ProposalWorkspace['tab']);
  const tabs: Array<[ProposalWorkspace['tab'], string]> = [
    ['call', 'Annual Calls'], ['submissions', 'Submissions'], ['masterlist', 'Campus Masterlists'],
  ];

  const isDirectorCall = (role === 'director' || role === 'admin') && tab === 'call' && !!data;
  const isCoordinatorCall = role === 'coordinator' && tab === 'call' && !!data;
  const isCoordinatorSubmissions = role === 'coordinator' && tab === 'submissions' && !!data;
  const isCoordinatorMasterlists = role === 'coordinator' && tab === 'masterlist' && !!data;
  const isDirectorMasterlists = (role === 'director' || role === 'admin') && tab === 'masterlist' && !!data;

  return <div className="proposals-page" aria-busy={busy}>
    {isDirectorCall && data ? <DirectorCallBoard data={data} csrf={csrf} tabUrl={tabUrl} /> :
      isCoordinatorCall && data ? <CoordinatorCallBoard data={data} csrf={csrf} tabUrl={tabUrl}
        reload={() => setRefresh(count => count + 1)} refreshing={busy} /> :
        isCoordinatorSubmissions && data ? <CoordinatorSubmissionsBoard data={data} tabUrl={tabUrl} csrf={csrf}
          reload={() => setRefresh(count => count + 1)} refreshing={busy} /> :
          isDirectorMasterlists && data ? <DirectorMasterlistsBoard data={data} tabUrl={tabUrl} csrf={csrf} /> :
          isCoordinatorMasterlists && data ? <CoordinatorMasterlistsBoard data={data} tabUrl={tabUrl}
            csrf={csrf} reload={() => setRefresh(count => count + 1)} refreshing={busy} /> : <>
    <p className="proposals-status" role="status" aria-live="polite">
      {busy ? 'Loading Annual Proposals…' : data ? `${data.rows.length} records loaded for ${data.year}.` : ''}
    </p>
    <header className="proposals-heading">
      <div><p className="proposals-eyebrow">{data?.scope.campus_name || 'University Office'} · {filters.year}</p>
        <h1>Annual Proposals</h1><p className="proposals-intro">Annual calls, campus submissions, and masterlist review.</p></div>
      <form className="proposals-filters" onSubmit={applyFilters} aria-label="Proposal filters">
        <label>Year<input name="year" type="number" min="2000" max="9998" defaultValue={filters.year} autoComplete="off" /></label>
        {(role === 'director' || role === 'admin') && <label>Campus<select name="campus_id" defaultValue={filters.campus}>
          <option value="">All campuses</option>{(data?.campuses || []).map(campus =>
            <option key={campus.id} value={campus.id}>{campus.name}</option>)}
        </select></label>}
        {tab !== 'call' && <label>Submission period<select name="call_id" defaultValue={filters.call}>
          <option value="">All calls</option>{(data?.call_options || []).map(call =>
            <option key={call.id} value={call.id}>{call.label} · {call.status}</option>)}
        </select></label>}
        <button className="proposals-button" type="submit">Apply filters</button>
      </form>
    </header>

    <nav className="proposals-tabs" aria-label="Proposal sections">
      {tabs.map(([key, label]) => <a key={key} href={tabUrl(key)}
        aria-current={tab === key ? 'page' : undefined}>{label}</a>)}
    </nav>

    {busy && !data ? <div className="proposals-loading" role="status">Loading records…</div> : data && <>
      <section className="proposals-panel" aria-labelledby="proposal-list-title">
        <div className="proposals-panel-heading"><div>
          <p className="proposals-eyebrow">{tab === 'call' ? 'Annual calls' : tab === 'submissions' ? 'Submitted revisions' : 'Campus masterlists'}</p>
          <h2 id="proposal-list-title">{tabs.find(([key]) => key === tab)?.[1]}</h2>
        </div>
        </div>
        {data.actions.new_call && <details className="proposal-entry-form"><summary>Prepare annual call</summary>
          <CallForm action={data.actions.new_call} csrf={csrf} year={data.year} campuses={data.campuses}
            submitLabel="Save & publish annual call" />
        </details>}
        {tab === 'masterlist' && data.actions.create_masterlist && <details className="proposal-entry-form">
          <summary>Create a masterlist</summary>
          <MasterlistForm action={data.actions.create_masterlist} csrf={csrf} options={data.masterlist_options}
            calls={data.call_options} selectedCall={data.call_id} />
        </details>}

        {data.rows.length ? <div className="proposals-table-wrap" role="region" aria-label="Proposal records" tabIndex={0}>
          {tab === 'call' ? <table><thead><tr><th scope="col">Reference</th><th scope="col">Annual Call</th>
            <th scope="col">Submission periods</th><th scope="col">Open periods</th><th scope="col">Deadline</th></tr></thead>
            <tbody>{data.rows.map(row => <tr key={row.id}>
              <th scope="row"><a href={row.url}>{row.reference} v{row.version}</a></th><td>{row.title}</td>
              <td>{row.call_count}</td><td>{row.open_count}</td><td>{row.deadline ? formatDate(row.deadline) : 'Not recorded'}</td>
            </tr>)}</tbody></table> : tab === 'submissions' ? <table><thead><tr>
            <th scope="col">Reference</th><th scope="col">Proposal</th><th scope="col">Department or office</th>
            {(role === 'director' || role === 'admin') && <th scope="col">Campus</th>}
            <th scope="col">Status</th><th scope="col">Submitted</th></tr></thead><tbody>
            {data.rows.map(row => <tr key={row.id}><th scope="row"><a href={row.workspace_url || row.url}>{row.reference} v{row.version}</a></th>
              <td>{row.title}</td><td>{row.department}</td>
              {(role === 'director' || role === 'admin') && <td>{row.campus}</td>}
              <td>{row.status}</td><td>{formatDate(row.submitted_at!)}</td>
            </tr>)}</tbody></table> : <table><thead><tr><th scope="col">Reference</th>
              {(role === 'director' || role === 'admin') && <th scope="col">Campus</th>}
              <th scope="col">Status</th><th scope="col">Proposal revisions</th></tr></thead><tbody>
              {data.rows.map(row => <tr key={row.id}><th scope="row"><a href={row.url}>{row.reference} v{row.version}</a></th>
                {(role === 'director' || role === 'admin') && <td>{row.campus}</td>}
                <td>{row.status}</td><td>{row.item_count}</td>
              </tr>)}</tbody></table>}
        </div> : <p className="proposals-empty">No records are available for this year and scope.</p>}
        {tab === 'submissions' && (role === 'director' || role === 'admin') && <p className="proposals-note">Only endorsed or confirmed proposal revisions are available in this reviewer view.</p>}
        {tab === 'masterlist' && role === 'director' && <p className="proposals-note">Only endorsed or confirmed masterlists are shown to the Director.</p>}
      </section>

      {data.selected && <section className="proposals-selected" aria-labelledby="selected-title">
        <div><p className="proposals-eyebrow">Selected {data.selected.kind} · version {data.selected.version}</p>
          <h2 id="selected-title">{data.selected.title || data.selected.reference}</h2>
          <p>{data.selected.reference} · revision ID {data.selected.id}{data.selected.status_label ? ` · ${data.selected.status_label}` : ''}</p></div>
        {data.selected.kind === 'proposal' ? <div className="proposal-review">
          <dl className="proposal-review-facts">
            <div><dt>Department or office</dt><dd>{data.selected.department || 'Not recorded'}</dd></div>
            <div><dt>College</dt><dd>{data.selected.college || 'Not recorded'}</dd></div>
            <div><dt>Campus</dt><dd>{data.selected.campus || data.scope.campus_name || 'University-wide'}</dd></div>
            <div><dt>Submitted</dt><dd>{data.selected.submitted_at ? formatDateTime(data.selected.submitted_at) : 'Not recorded'}</dd></div>
            <div><dt>Unit verification</dt><dd>{data.selected.unit_verified ? 'Verified' : 'Not verified'}</dd></div>
            {data.selected.return_deadline && <div><dt>Correction deadline</dt><dd>{formatDateTime(data.selected.return_deadline)}</dd></div>}
            {data.selected.requires_new_pdf && <div><dt>Correction requirement</dt><dd>A revised PDF is required.</dd></div>}
          </dl>
          {data.selected.document && <div className="proposal-document-links">
            <a className="proposals-link-button" href={data.selected.document.view_url}>View submitted PDF</a>
            <a className="proposals-link-button" href={data.selected.document.download_url}>Download submitted PDF</a>
          </div>}
          {data.selected.decision_note && <p><strong>Correction Notes</strong> {data.selected.decision_note}</p>}
          {data.selected.rejection_reason && <p><strong>Rejection Reason</strong> {data.selected.rejection_reason}</p>}
          {data.selected.newer_revision_url && <p>A newer proposal revision was submitted.{' '}
            <a href={data.selected.newer_revision_url}>Open the Latest Revision</a></p>}
          {data.selected.status === 'confirmed' && (data.selected.prepare_activity || data.selected.activity_url) && csrf && <div className="proposal-document-links">
            <ActivityLinks source={data.selected} />
          </div>}
          {role === 'coordinator' && csrf && <ReviewForms key={data.selected.id}
            actions={data.selected.review || {}} findings={data.selected.findings} csrf={csrf}
            refreshing={busy}
            reload={() => setRefresh(count => count + 1)} />}
          {data.selected.workflow && <section className="proposal-workflow" aria-labelledby="proposal-workflow-title">
            <h3 id="proposal-workflow-title">Proposal Workflow</h3>
            <ol className="proposal-progress" aria-label="Proposal Stages">
              {Object.entries({
                submitted: 'Coordinator Review',
                accepted: 'Accepted for Consolidation',
                endorsed: 'Director Review',
                confirmed: 'Approved by Director',
              }).map(([key, label]) => <li key={key}
                aria-current={data.selected?.status === key ? 'step' : undefined}>{label}</li>)}
            </ol>
            <dl className="proposal-review-facts">
              <div><dt>Current stage</dt><dd>{data.selected.workflow.stage}</dd></div>
              <div><dt>Responsible role</dt><dd>{roleLabel(data.selected.workflow.responsible)}</dd></div>
              <div><dt>Waiting since</dt><dd>{data.selected.workflow.waiting_since ? formatDateTime(data.selected.workflow.waiting_since) : 'Not recorded'}</dd></div>
              <div><dt>Do Now</dt><dd>{data.selected.newer_revision_url ?
                'Review the latest revision.' : data.selected.workflow.next_action}</dd></div>
            </dl>
            {data.selected.workflow.history.length > 0 && <ol className="proposal-history" aria-label={`Workflow history for version ${data.selected.version}`}>
              {data.selected.workflow.history.map((item, index) => <li key={`${item.version}-${item.action}-${index}`}>
                <strong>{item.action.replaceAll('_', ' ')}</strong><span>{item.actor_label}</span>
                <time dateTime={item.created_at || undefined}>{item.created_at ? formatDateTime(item.created_at) : 'Time not recorded'}</time>
                {item.reason && <p>{item.reason}</p>}
              </li>)}
            </ol>}
            {data.selected.workflow.history.length === 0 && <p className="proposals-note">No workflow actions are recorded for this version.</p>}
          </section>}
        </div> : data.selected.kind === 'call' ? <section className="proposal-workflow" aria-label="Annual call details">
          <dl className="proposal-review-facts">
            <div><dt>Status</dt><dd>{data.selected.status_label || 'Not recorded'}</dd></div>
            <div><dt>Campus coverage</dt><dd>{data.selected.target_campuses?.join(', ') || 'All campuses'}</dd></div>
            <div><dt>Planning reference</dt><dd>{data.selected.planning_reference_title || 'Not configured'}</dd></div>
            <div><dt>Reference ID</dt><dd>{data.selected.planning_reference_identifier || 'Not recorded'}</dd></div>
            <div><dt>University target</dt><dd>{data.selected.university_target ?? 'Not recorded'}</dd></div>
            <div><dt>Planning verified</dt><dd>{data.selected.planning_verified ? 'Verified' : 'Not verified'}</dd></div>
          </dl>
          <h3>Campus submission periods</h3>
          {data.selected.periods?.length ? <ul className="proposal-history">{data.selected.periods.map(period =>
            <li key={period.campus}><strong>{period.campus}</strong><span>{period.is_open ? 'Open' : 'Closed'}</span>
              <span>Opens {period.opens_at ? formatDateTime(period.opens_at) : 'not set'} · Deadline {period.deadline_at ? formatDateTime(period.deadline_at) : 'not set'}</span>
              <span>Commitment {period.commitment ?? 'not recorded'}</span></li>)}</ul> : <p className="proposals-empty">No campus periods found.</p>}
          {data.selected.document?.view_url && <a className="proposals-link-button" href={data.selected.document.view_url}>View annual call memorandum</a>}
          <CallActions selected={data.selected} csrf={csrf} year={data.year} campuses={data.campuses} />
        </section> : <MasterlistDetails selected={data.selected} csrf={csrf} />}
      </section>}
    </>}
    </>}
  </div>;
}

function PlanningDocument({ csrf }: { csrf: string }) {
  const [message, setMessage] = useState('');
  const applied = useRef(new Map<HTMLInputElement, string>());
  const hint = useId();
  async function preview(input: HTMLInputElement) {
    const form = input.form!;
    const file = input.files?.[0];
    for (const [field, value] of applied.current) {
      if (field.value === value) field.value = '';
    }
    applied.current.clear();
    if (!file) { setMessage(''); return; }
    if (file.size > 10 * 1024 * 1024) { setMessage('Choose a file up to 10 MB.'); return; }
    const current = () => input.isConnected && input.files?.[0] === file;
    const body = new FormData();
    body.set(input.name, file);
    setMessage('Reading planning document…');
    try {
      const response = await fetch('/hub/calls/planning-suggestions', { method: 'POST', body,
        headers: { Accept: 'application/json', 'X-CSRFToken': csrf }, signal: AbortSignal.timeout(15000) });
      if (!response.ok) throw new Error();
      const { values } = await response.json();
      if (!current()) return;
      const found: string[] = [];
      for (const [name, label] of [['planning_reference_id', 'Reference'], ['university_target', 'Target']]) {
        const field = form.elements.namedItem(name);
        if (!(field instanceof HTMLInputElement) || !values[name]) continue;
        found.push(label + ' ' + values[name]);
        if (!field.value.trim()) {
          field.value = values[name];
          applied.current.set(field, field.value);
          field.dispatchEvent(new Event('input', { bubbles: true }));
        }
      }
      setMessage(found.length ? found.join(' · ') + '. Check both fields before saving. Existing entries are kept.'
        : 'No clear planning details found. Enter the reference and target manually.');
    } catch {
      if (current()) setMessage('Could not read the document. Enter the reference and target manually.');
    }
  }
  return <div className="pc-planning-document">
    <label>Planning reference document (optional)<input name="planning_reference_document" type="file"
      accept=".pdf,.docx" aria-describedby={hint} onChange={event => void preview(event.currentTarget)} /></label>
    <small id={hint}>PDF or DOCX up to 10 MB. Labeled planning details fill blank fields.</small>
    <div role="status">{message}</div>
  </div>;
}

function AnnualSummary() {
  const output = useRef<HTMLOutputElement>(null);
  useEffect(() => {
    const node = output.current;
    const form = node?.form;
    if (!node || !form) return;
    function update() {
      const value = (name: string) => (form!.elements.namedItem(name) as HTMLInputElement)?.value || 'Not set';
      node!.value = `Year ${value('year')} / Target ${value('university_target')}`;
    }
    update();
    form.addEventListener('input', update);
    return () => form.removeEventListener('input', update);
  }, []);
  return <output ref={output} />;
}

function CallForm({ action, csrf, year, selected, submitLabel }: { action: string; csrf: string; year: number;
  campuses: ProposalWorkspace['campuses']; selected?: NonNullable<ProposalWorkspace['selected']>;
  submitLabel?: string }) {
  return <ActionForm action={action} csrf={csrf} label={submitLabel || 'Save & publish annual call'} className="proposal-action-form pc-annual-form" saveContext={<AnnualSummary />}>
    <label>Call title<input name="title" required maxLength={200} defaultValue={selected?.title || `${year} Annual Call`} /></label>
    <label>Annual cycle<input name="year" type="number" min={2000} max={2100} required defaultValue={year} /></label>
    <PlanningDocument csrf={csrf} />
    <label>University activity target<input name="university_target" type="number" min={1} required defaultValue={selected?.university_target ?? ''} /></label>
    <label>Planning reference title<input name="planning_reference_title" maxLength={200} defaultValue={selected?.planning_reference_title || 'Extension Agenda'} /></label>
    <label>Planning reference identifier<input name="planning_reference_id" maxLength={120} defaultValue={selected?.planning_reference_identifier || ''} /></label>
  </ActionForm>;
}

function CallActions({ selected, csrf, year, campuses }: { selected: NonNullable<ProposalWorkspace['selected']>;
  csrf: string; year: number; campuses: ProposalWorkspace['campuses'] }) {
  const actions = selected.call_actions || {};
  const period = selected.periods?.[0];
  return <>
    {actions.edit && <details className="proposal-entry-form"><summary>Edit annual call</summary>
      <CallForm action={actions.edit} csrf={csrf} year={year} campuses={campuses} selected={selected}
        submitLabel={selected.status_label?.toLowerCase() === 'draft'
          ? 'Save & publish annual call' : 'Save annual call changes'} />
    </details>}
    {actions.open && <details className="proposal-entry-form"><summary>{period?.is_open ? 'Change submission dates' : 'Open campus submission period'}</summary>
      <ActionForm action={actions.open} csrf={csrf} label={period?.is_open ? 'Save submission dates' : 'Open submission period'} className="proposal-action-form">
        {(!period?.is_open || !selected.received_memorandum) && <label><input type="checkbox" name="memo_confirmed" value="1" required /> I received the university memorandum and issued the campus memorandum.</label>}
        <label>Opening date and time<input name="opens_at" type="datetime-local" required defaultValue={period?.opens_at?.slice(0, 16)} /></label>
        <label>Closing date and time<input name="deadline_at" type="datetime-local" required defaultValue={period?.deadline_at?.slice(0, 16)} /></label>
      </ActionForm>
    </details>}
    {actions.commitment && <details className="proposal-entry-form"><summary>Record campus commitment</summary>
      <ActionForm action={actions.commitment} csrf={csrf} label="Save campus commitment" className="proposal-action-form">
        <label>Campus commitment<input name="campus_commitment" type="number" min={1} required defaultValue={period?.commitment ?? ''} /></label>
        <label className="proposal-option"><input type="checkbox" name="received_memorandum" value="1" defaultChecked={selected.received_memorandum} /> Campus memorandum received</label>
        <label>Campus memorandum file<input name="campus_memorandum" type="file" accept=".pdf,.docx" /></label>
      </ActionForm>
    </details>}
    {actions.public && <a className="proposals-link-button" href={actions.public}>Public department submission link</a>}
    {actions.submissions && <a className="proposals-link-button" href={actions.submissions}>Review submitted proposals</a>}
    {actions.close && <ActionForm action={actions.close} csrf={csrf} label="Close submission period"
      confirm="Close this campus submission period?" className="proposal-action-form">{null}</ActionForm>}
  </>;
}

function DirectorCallBoard({ data, csrf, tabUrl }: { data: ProposalWorkspace; csrf: string; tabUrl: (tab: ProposalWorkspace['tab']) => string }) {
  const [saveError, setSaveError] = useState('');
  const call = data.rows.find(row => row.id === data.selected?.id) ?? data.rows[0];
  const commitments = (call?.periods ?? []).flatMap(period => period.commitment == null ? [] : [period.commitment]);
  const coverage = call?.coverage ?? [];
  const counts = data.masterlist_counts || {};
  const published = call?.status_label === 'Published';
  const callStatus = published ? 'Released' : call?.status_label ?? 'Not recorded';
  const statusTone = published ? 'success' : 'warning';
  const editable = data.role === 'director' && csrf && call?.id;
  return <div className="proposals-call-board pc-board">
    <header className="pc-head">
      <div><h1>Proposals</h1>
        <p className="pc-lede">Manage the university annual call and review endorsed campus masterlists. Unendorsed campus proposals stay private.</p>
      </div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" value={data.year} onChange={event => {
          const next = new URL(tabUrl('call'), location.href);
          next.searchParams.set('year', event.currentTarget.value);
          next.searchParams.delete('call_id');
          location.assign(next.toString());
        }}>{(data.cycle_years ?? [data.year]).map(year => <option key={year} value={year}>{year} annual cycle</option>)}</select></label>
        <a className="pc-button pc-button--secondary" href={`/workspaces/reports?tab=consolidation&year=${data.year}`}>Open consolidation</a>
        {published && data.next_annual_call &&
          <a className="pc-button" href={data.next_annual_call.url}>Prepare {data.next_annual_call.year} annual call</a>}
      </div>
    </header>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')} aria-current="page">Calls</a>
      <a href={tabUrl('masterlist')}>Masterlists <span className="pc-count">{(counts.confirmed ?? 0) + (counts.endorsed ?? 0)}</span></a>
    </nav>
    <div className="pc-metrics">
      <div className="pc-metric"><span className="pc-metric-top"><span>University annual call</span><span className={`pc-badge pc-badge--${statusTone}`}>{callStatus}</span></span>
        <strong>{data.year}</strong><span className="pc-metric-src">University memorandum · {data.year} annual cycle</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Agenda reference</span><span className={`pc-badge pc-badge--${call?.planning_verified ? 'success' : 'warning'}`}>{call?.planning_verified ? 'Verified' : call?.planning_reference_identifier ? 'Unverified' : 'Unconfigured'}</span></span>
        <strong className="pc-agenda-value">{call?.planning_reference_identifier || 'Not configured'}</strong><span className="pc-metric-src">{call?.has_planning_document ? 'Agenda document on file.' : 'Agenda document has not been supplied.'}</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Target vs. commitments</span><span className="pc-badge pc-badge--gold">{data.year} annual</span></span>
        <strong className="pc-target-value">{call?.university_target ?? 'Not recorded'} / {commitments.length ? commitments.reduce((sum, value) => sum + value, 0) : 'Not recorded'}</strong><span className="pc-metric-src">University target vs. summed campus commitments</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Masterlist coverage</span><span className="pc-badge pc-badge--info">Live records</span></span>
        <strong>{counts.endorsed ?? 0} awaiting review</strong>
        <span className="pc-metric-src">{counts.confirmed ?? 0} confirmed</span></div>
    </div>
    <section className="pc-card" aria-labelledby="pc-call-title">
      <div className="pc-card-head"><div><h2 id="pc-call-title">University annual call</h2>
        <p>{call?.status_label === 'Draft'
          ? 'Save this draft to publish it and notify coordinators at all campuses.'
          : call?.id
            ? 'Published to all campuses. Saving changes updates this call without sending duplicate notifications.'
            : 'Saving a new annual call publishes it and notifies coordinators at all campuses.'}</p></div>
        <span className={`pc-badge pc-badge--${statusTone}`}>{callStatus} · {data.year}</span></div>
      {editable ? <form className="proposal-action-form" method="post"
        action={data.selected?.call_actions?.edit ?? `/hub/calls/${call.id}/edit`}
        onSubmit={(event) => {
          setSaveError('');
          const form = event.currentTarget;
          const button = form.querySelector('button[type="submit"]');
          if (button) { button.textContent = 'Saving…'; (button as HTMLButtonElement).disabled = true; }
          fetch(form.action, {
            method: 'POST', credentials: 'same-origin',
            headers: { Accept: 'application/json' }, body: new FormData(form),
          }).then(async (response) => {
            const payload = await response.json().catch(() => ({}));
            if (!response.ok) {
              const message = Object.values(payload.errors || {})[0];
              throw new Error(typeof message === 'string' ? message : 'The annual call could not be saved.');
            }
            window.location.assign(payload.redirect_url || window.location.href);
          }).catch((error) => {
            if (button) {
              (button as HTMLButtonElement).disabled = false;
              button.textContent = call?.status_label === 'Draft'
                ? 'Save & publish annual call' : 'Save annual call changes';
            }
            setSaveError(error instanceof Error ? error.message : 'The annual call could not be saved.');
          });
          event.preventDefault();
        }}>
        <input type="hidden" name="csrf_token" value={csrf} />
        {(call.target_campuses?.length ? call.target_campuses : data.campuses.map(c => c.id)).map(id =>
          <input key={id} type="hidden" name="campuses" value={id} />)}
        <div className="pc-form-grid">
          <PlanningDocument csrf={csrf} />
          <label>Extension agenda identifier<input className="pc-input" name="planning_reference_id" maxLength={120} defaultValue={call?.planning_reference_identifier || ''} /></label>
          <label>University memorandum title<input className="pc-input" name="title" defaultValue={call?.title || `${data.year} Annual Call`} required /></label>
          <label>University activity target <span className="pc-req">*</span><input className="pc-input" name="university_target" type="number" min={1} required defaultValue={call?.university_target ?? ''} /></label>
          <label>Call state<input className="pc-input" readOnly value={callStatus} /></label>
        </div>
        <div className="pc-actions workflow-actions"><AnnualSummary /><button className="pc-button" type="submit">{call?.status_label === 'Draft'
          ? 'Save & publish annual call' : 'Save annual call changes'}</button>
          {call.url && data.selected?.id !== call.id && <a className="pc-button pc-button--secondary" href={call.url}>Open annual call</a>}
        </div>
        <details className="pc-year-editor"><summary>Edit call year</summary><label>Annual call year
          <input className="pc-input" name="year" type="number" min={2000} max={2100} required defaultValue={call.year || data.year} />
        </label></details>
        {saveError && <p role="alert" className="proposal-review-error">{saveError}</p>}
      </form> : call?.id ?
        <div className="pc-form-grid">
          <label>Annual Call Year <span className="pc-req">*</span><input className="pc-input" readOnly value={call?.year || data.year} /></label>
          <label>Extension agenda identifier<input className="pc-input" readOnly value={call?.planning_reference_identifier || 'Not configured'} /></label>
          <label>University activity target <span className="pc-req">*</span><input className="pc-input" readOnly value={call?.university_target ?? 'Not recorded'} /></label>
          <label>Call title<input className="pc-input" readOnly value={call?.title || `${data.year} Annual Call`} /></label>
        </div> : null}
      {!call?.id && data.actions.new_call && <div className="pc-notice">
        <strong>No annual call has been created for {data.year}.</strong>
        <p>Enter the call details below. Saving publishes it and notifies coordinators at all campuses.</p>
        <CallForm action={`${data.actions.new_call}?year=${data.year}`} csrf={csrf} year={data.year}
          campuses={data.campuses} submitLabel="Save & publish annual call" />
      </div>}
      <div className="pc-notice pc-intake"><strong>Director intake rule</strong>
        <p>The Director reviews endorsed masterlists only. Unendorsed campus submissions are not searchable, previewable, downloadable or exportable from this role.</p></div>
    </section>
    <section className="pc-section" aria-labelledby="pc-campus-title">
      <div className="pc-card-head"><div><h2 id="pc-campus-title">Campus &amp; masterlist</h2>
        <p>Check which proposals have proof of approval. Campus drafts stay private.</p></div></div>
      <div className="pc-table-panel"><div className="pc-table-wrap" tabIndex={0} role="region" aria-labelledby="pc-campus-title">
        <table><thead><tr><th scope="col">Campus</th><th scope="col">Masterlist</th><th scope="col">Commitment</th>
          <th scope="col">Verified units</th><th scope="col">Masterlist status</th><th scope="col">Proof of approval</th><th scope="col">Next action</th></tr></thead>
          <tbody>{coverage.length ? coverage.map(row => <tr key={row.url}><th scope="row">{row.campus}</th>
            <td className="pc-mono">{row.reference} v{row.version}</td>
            <td>{row.commitment ?? 'No commitment submitted'}</td>
            <td>{row.units_verified} / {row.units_total} units</td>
            <td><span className={`pc-badge pc-badge--${row.status === 'confirmed' ? 'success' : 'info'}`}>{row.status === 'confirmed' ? 'Approved by Director' : 'Submitted to Director'}</span></td>
            <td>{row.covered} of {row.total} {row.total === 1 ? 'revision' : 'revisions'} covered</td>
            <td><a className="pc-button pc-button--secondary" href={row.url} aria-label={`Review masterlist ${row.reference} v${row.version} for ${row.campus}`}>Review masterlist</a></td>
          </tr>) : <tr><td colSpan={7}>No endorsed campus masterlists for this annual call.</td></tr>}</tbody>
        </table>
      </div>
      <div className="pc-table-foot"><span>One approval document may cover several proposal revisions.</span>
        {data.reporting_deadline && <span className={`pc-badge pc-badge--${data.reporting_deadline.includes('not configured') ? 'warning' : 'info'}`}>{data.reporting_deadline}</span>}</div></div>
    </section>
  </div>;
}

function CoordinatorCallBoard({ data, csrf, tabUrl, reload, refreshing }: {
  data: ProposalWorkspace; csrf: string; tabUrl: (tab: ProposalWorkspace['tab']) => string;
  reload: () => void; refreshing: boolean;
}) {
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState('');
  const opened = useRef(false);
  const nextSubmission = useRef<HTMLAnchorElement>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [copyMessage, setCopyMessage] = useState('');
  const [manualDays, setManualDays] = useState<string>();
  const [manualCommitment, setManualCommitment] = useState<string>();
  const [memoValues, setMemoValues] = useState<{ close_in_days?: number; campus_commitment?: number }>({});
  const [memoStatus, setMemoStatus] = useState('');
  const [readingMemo, setReadingMemo] = useState(false);
  const [deadlineClock, setDeadlineClock] = useState(() => Date.now());
  const linkId = useId();
  const linkRef = useRef<HTMLInputElement>(null);
  const call = data.selected?.kind === 'call' ? data.selected : data.rows[0];
  const periods = call?.periods || [];
  const period = periods[0];
  const summary = call?.submission_summary || { total: 0, pending: 0, accepted: 0, confirmed: 0, returned: 0, rejected: 0 };
  const actions = call?.call_actions || {};
  const openAction = actions.open || '';
  const closingDays = manualDays ?? String(memoValues.close_in_days ?? '');
  const commitment = manualCommitment ?? String(period?.commitment ?? memoValues.campus_commitment ?? '');
  const days = Number(closingDays);
  const hasDeadlinePreview = /^\d+$/.test(closingDays) && days >= 1 && days <= 365;
  useEffect(() => {
    setManualDays(undefined);
    setManualCommitment(undefined);
    setMemoValues({});
    setMemoStatus('');
    setReadingMemo(false);
  }, [call?.id, period?.deadline_at, period?.commitment]);
  useEffect(() => {
    if (!hasDeadlinePreview) return;
    const timer = window.setInterval(() => setDeadlineClock(Date.now()), 15000);
    return () => window.clearInterval(timer);
  }, [hasDeadlinePreview]);
  const publicUrl = actions.public || '';
  const utcDate = (value: string) => new Date(/[zZ]$|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
  const isOpen = !!period?.is_open && (!period.deadline_at || utcDate(period.deadline_at).getTime() > Date.now());
  useEffect(() => {
    if (opened.current && isOpen && !refreshing) {
      opened.current = false;
      focusStep(nextSubmission.current);
    }
  }, [isOpen, refreshing]);

  async function readMemo(input: HTMLInputElement) {
    const file = input.files?.[0];
    setMemoValues({});
    setMemoStatus('');
    setReadingMemo(false);
    if (!file || !actions.memo_suggestions || !file.name.toLowerCase().endsWith('.pdf')) return;
    if (file.size > 10 * 1024 * 1024) {
      setMemoStatus('For suggestions, choose a PDF up to 10 MB.');
      return;
    }
    const current = () => input.isConnected && input.files?.[0] === file;
    const body = new FormData();
    body.set('campus_memorandum', file);
    setReadingMemo(true);
    try {
      const response = await fetch(actions.memo_suggestions, { method: 'POST', body,
        headers: { Accept: 'application/json', 'X-CSRFToken': csrf }, signal: AbortSignal.timeout(15000) });
      if (!response.ok) throw new Error();
      const { values } = await response.json();
      if (!current()) return;
      setMemoValues({ ...values, close_in_days: isOpen ? undefined : values.close_in_days });
      setDeadlineClock(Date.now());
      setMemoStatus(Object.keys(values).length
        ? 'Check the details before saving.'
        : 'No clear submission period or commitment found. Enter the details manually.');
    } catch {
      if (current()) setMemoStatus('Could not read this PDF. Enter the details manually.');
    } finally {
      if (current()) setReadingMemo(false);
    }
  }
  const campusState = !call ? 'No annual call' : isOpen ? 'Open' : period?.opens_at ? 'Closed' : 'Not yet open';
  const fullPublicUrl = publicUrl ? new URL(publicUrl, location.origin).href : '';
  const copy = async () => {
    if (!isOpen || !fullPublicUrl) return;
    try {
      await navigator.clipboard.writeText(fullPublicUrl);
      setCopyMessage(old => old === 'Link copied' ? 'Link copied\u00a0' : 'Link copied');
    } catch {
      setCopyMessage('Could not copy the link. Select the full link and copy it manually.');
      linkRef.current?.focus();
      linkRef.current?.select();
    }
  };
  useEffect(() => {
    const field = linkRef.current;
    const handler = (event: Event) => {
      if ((event as Event & { command: string }).command === '--copy') void copy();
    };
    field?.addEventListener('command', handler);
    return () => field?.removeEventListener('command', handler);
  }, [fullPublicUrl, isOpen]);
  useEffect(() => {
    if (!copyMessage) return;
    const timer = window.setTimeout(() => setCopyMessage(''), 5000);
    return () => window.clearTimeout(timer);
  }, [copyMessage]);
  const dateTime = (value: string | null | undefined) => {
    if (!value) return 'Not recorded';
    const date = utcDate(value);
    return Number.isNaN(date.getTime()) ? 'Not recorded' : `${new Intl.DateTimeFormat('en-PH', {
      dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila',
    }).format(date)} · Philippine time (UTC+8)`;
  };
  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!openAction || saving || refreshing || readingMemo) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    setSaving(true); setErrors({}); setFeedback('');
    try {
      const response = await fetch(openAction, { method: 'POST', body: values, credentials: 'same-origin',
        redirect: 'error', signal: AbortSignal.timeout(20000),
        headers: { Accept: 'application/json', 'X-CSRFToken': csrf } });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        setErrors(body.errors || { form: body.error || 'Call settings could not be saved. Check the values and try again.' });
        requestAnimationFrame(() => {
          const name = Object.keys(body.errors || {})[0];
          const field = form.elements.namedItem(name) as HTMLInputElement | null;
          if (field instanceof HTMLInputElement) field.focus();
        });
        return;
      }
      opened.current = !isOpen;
      setFeedback(isOpen ? 'Call settings updated.' : 'Campus call opened. The public submission link is now active.');
      reload();
    } catch {
      setErrors({ form: 'Could not confirm the save. Reload the Calls page to check its saved state before trying again.' });
    } finally { setSaving(false); }
  }
  function changeYear(value: string) {
    const next = new URL(location.href);
    next.searchParams.set('year', value);
    next.searchParams.delete('record'); next.searchParams.delete('call_id');
    location.assign(next.toString());
  }
  const commitmentField = <label><span>Campus commitment (activities) <span className="pc-req">*</span></span><input className="pc-input" name="campus_commitment" type="number" min={1} step={1} inputMode="numeric" autoComplete="off" value={commitment} onChange={event => setManualCommitment(event.currentTarget.value)} required={!!openAction} disabled={!openAction || saving || refreshing} aria-invalid={!!errors.campus_commitment} /></label>;
  return <div className="proposals-coordinator-board pc-calls-refined">
    <header className="pc-head">
      <div><p className="pc-eyebrow"><span>{data.scope.campus_name || 'Campus'} · {data.year} annual cycle</span></p>
        <h1>Proposals</h1>
        <p className="pc-lede">Manage the campus call, review proposals from implementing units, and prepare the campus masterlist.<br />Unendorsed campus proposals stay private.</p></div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" value={data.year} onChange={event => changeYear(event.target.value)}>
          {[data.year-1, data.year, data.year+1].filter(year => year >= 2000 && year <= 9998).map(year => <option key={year} value={year}>{year} annual cycle</option>)}
        </select></label>
        {openAction && !isOpen && <button type="button" className="pc-button"
          onClick={() => focusStep(document.querySelector('.pc-call-fields input:invalid, .pc-call-fields button[type=submit]'))}>
          Next: Set up campus call
        </button>}
        {summary.accepted > 0 && <a className="pc-button pc-button--quiet" href={tabUrl('masterlist')}>View masterlists</a>}
        {(isOpen || summary.total > 0) && <a ref={nextSubmission} className="pc-button" href={actions.submissions || tabUrl('submissions')}>Review submissions</a>}
      </div>
    </header>
    <section className="pc-workflow" aria-label="Proposal workflow progress">
      <ol><li className={isOpen ? 'is-done' : 'is-current'} aria-current={!isOpen ? 'step' : undefined}>1. Set up call</li>
        <li className={isOpen ? 'is-current' : ''} aria-current={isOpen ? 'step' : undefined}>2. Review submissions</li><li>3. Prepare masterlist</li></ol>
      <p>Reviewing submissions and preparing masterlists may overlap while the call is open.</p>
    </section>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')} aria-current="page">Calls</a>
      {call ? <a href={tabUrl('submissions')}>Submissions <span className="pc-count">{data.submission_total ?? 0}</span></a> : <span aria-disabled="true">Submissions</span>}
      {call ? <a href={tabUrl('masterlist')}>Masterlists <span className="pc-count">{data.masterlist_total ?? 0}</span></a> : <span aria-disabled="true">Masterlists</span>}
    </nav>
    <p className="pc-save-feedback" role="status">{feedback}</p>
    {isOpen && <div className="pc-call-open"><strong>Campus call opened on {dateTime(period?.opens_at)}</strong><p>Closes {dateTime(period?.deadline_at)}. Public submission link is active for implementing units.</p></div>}
    <details className="pc-call-summary" open={isOpen || summary.total > 0}>
      <summary>Campus call summary ({summary.total} submissions)</summary>
    <div className="pc-metrics">
      <div className="pc-metric"><span className="pc-metric-top"><span>Campus call state</span><span className={`pc-badge ${isOpen ? 'pc-badge--success' : 'pc-badge--warning'}`}>{campusState}</span></span>
        <strong className="pc-metric-value">{campusState}</strong>
        <span className="pc-metric-src">{period?.deadline_at ? `Closes ${dateTime(period.deadline_at)}` : call ? 'Opens when saved' : 'Waiting for university call release'}</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Campus commitment</span><span className="pc-badge pc-badge--gold">{data.year} annual</span></span>
        <strong className="pc-metric-value">{period?.commitment ?? 'Not recorded'}</strong><span className="pc-metric-src">Activities committed against the campus call</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Proposals received</span><span className="pc-badge pc-badge--info">Live records</span></span>
        <strong className="pc-metric-value">{summary.total}</strong><span className="pc-metric-src">Proposal records submitted to this campus call</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Stage summary</span><span className="pc-badge pc-badge--info">Live records</span></span>
        <dl className="pc-stage-counts"><div><dt>Pending</dt><dd>{summary.pending}</dd></div><div><dt>Accepted / confirmed</dt><dd>{summary.accepted + summary.confirmed}</dd></div><div><dt>Returned</dt><dd>{summary.returned}</dd></div></dl>
        {summary.rejected > 0 && <span className="pc-metric-src">{summary.rejected} rejected</span>}</div>
    </div>
    </details>
    <div className="pc-call-grid">
      <section className={`pc-card${call ? '' : ' pc-card--unpublished'}`} aria-labelledby="pc-campus-setup">
        <div className="pc-card-head"><div><h2 id="pc-campus-setup">Campus call setup</h2>
          <p><strong>{call?.title || `No university annual call has been published for ${data.year}.`}</strong></p>
          {call && <p>Reference: {call.reference} · Released by Director</p>}
          {!call && <p>The Director has not published the {data.year} annual call. Campus call setup is unavailable until then.</p>}</div>
          <span className={`pc-badge ${call ? 'pc-badge--success' : 'pc-badge--warning'}`}>University call: {call ? 'Released' : 'Not published'}</span></div>
        {Object.keys(errors).length > 0 && <div className="pc-call-error" role="alert">{Object.entries(errors).map(([key, message]) => <p key={key}>{message}</p>)}</div>}
        <form key={`${call?.id}-${period?.deadline_at}-${period?.commitment}`} className="pc-form-grid" method="post" action={openAction || undefined} onSubmit={save}>
          <fieldset disabled={!call} className="pc-call-fields">
          {openAction && <input type="hidden" name="csrf_token" value={csrf} />}
          {call && openAction && <>
            {isOpen && call.received_memorandum ? <p>Memorandum receipt recorded.</p> :
              <label className="pc-memo-check"><input type="checkbox" name="memo_confirmed" value="1" required disabled={saving || refreshing} />
                <span>I received the university memorandum and issued the campus memorandum. <span className="pc-req">*</span></span></label>}
            <label>Campus memorandum (optional PDF or DOCX)
              {call.campus_memo_name && <span>On file · {call.campus_memo_name}</span>}
              <input className="pc-input" type="file" name="campus_memorandum" accept=".pdf,.docx" disabled={saving || refreshing}
                onChange={event => void readMemo(event.currentTarget)} />
            </label>
            <p role="status" hidden={!readingMemo && !memoStatus} className="pc-field-hint">{readingMemo ? 'Reading campus memorandum…' : memoStatus}
              {manualDays == null && memoValues.close_in_days != null && ' Submission period suggested from the PDF.'}
              {manualCommitment == null && period?.commitment == null && memoValues.campus_commitment != null && ' Campus commitment suggested from the PDF.'}
            </p>
          </>}
          <div className="pc-readonly-field"><span>Opening date</span><p className="pc-input pc-saved-value">{period?.opens_at ? dateTime(period.opens_at) : call ? 'Opens when saved' : 'University call not released'}</p></div>
          {period?.deadline_at && <div className="pc-readonly-field"><span>Closing date and time</span><p className="pc-input pc-saved-value">{dateTime(period.deadline_at)}</p></div>}
          <label><span>{isOpen ? 'Reset closing period (days)' : 'Close after (days)'} {!isOpen && <span className="pc-req">*</span>}</span><input className="pc-input" name="close_in_days" type="number" autoComplete="off" min={1} max={365} step={1} inputMode="numeric" required={!!openAction && !isOpen} disabled={!openAction || saving || refreshing} aria-invalid={!!errors.close_in_days}
            aria-describedby={hasDeadlinePreview ? 'pc-closing-hint pc-closing-preview' : 'pc-closing-hint'}
            value={closingDays} onChange={event => { setManualDays(event.currentTarget.value); setDeadlineClock(Date.now()); }}
            placeholder={isOpen ? '1–365 days (optional)' : 'e.g. 30'} /></label>
          {isOpen && commitmentField}
          <p id="pc-closing-hint" className="pc-field-hint">{isOpen ? 'Leave blank to keep the current deadline. Entering days sets a new deadline from when you save.' : 'The closing period starts when you save and open the campus call (1 to 365 days, measured in 24-hour days).'}</p>
          {hasDeadlinePreview && <p id="pc-closing-preview" className="pc-field-hint">
            <strong>Closes if saved now</strong>{' · '}{dateTime(new Date(deadlineClock + days * 86400000).toISOString())}
          </p>}
          {!isOpen && commitmentField}
          <label className={isOpen ? 'pc-call-reference' : ''}>Extension agenda reference<input className="pc-input" readOnly value={call?.planning_reference_identifier || 'Not supplied by the Director.'} /></label>
          {!isOpen && <div className="pc-notice pc-call-explanation"><strong>What opening the call does</strong><p>Saving and opening activates the public submission link, records your campus commitment, and starts the submission countdown.</p></div>}
        <div className="pc-actions workflow-actions">
          <button className={`pc-button ${isOpen ? 'pc-button--quiet' : ''}`} type="submit" disabled={!openAction || saving || refreshing || readingMemo}>
            {saving ? 'Saving…' : isOpen ? 'Update call settings' : period?.opens_at ? 'Save and reopen campus call' : 'Save and open campus call'}
          </button>
        </div>
          </fieldset>
        </form>
      </section>
      <section className="pc-card" aria-labelledby="pc-public-link">
        <h2 id="pc-public-link">Public submission link</h2>
        <p>Account-free departmental intake.</p>
        <p className="pc-card-note">The link opens the compact public layout for this campus and cycle. It reveals no internal approval evidence.</p>
        <label className="pc-field-label">Call link<input id={linkId} ref={linkRef} className="pc-input pc-mono" readOnly value={isOpen && fullPublicUrl ? fullPublicUrl : 'Unavailable until campus call opens'} /></label>
        <div className="pc-actions">
          <button className="pc-button pc-button--quiet" type="button" {...({ command: '--copy', commandfor: linkId } as any)} onClick={() => { if (!('CommandEvent' in window)) void copy(); }} disabled={!isOpen || !publicUrl}>Copy link</button>
          {isOpen && publicUrl && <a className="pc-button pc-button--quiet" href={publicUrl}>Preview public call</a>}
        </div>
        <p className="pc-copy-feedback" role="status">{copyMessage}</p>
        <hr className="pc-rule" />
        <div className="pc-notice"><strong>What the proponent can see</strong>
          <p>Their own submission, receipt reference, current stage and any correction note. Nothing else.</p></div>
      </section>
    </div>
  </div>;
}

type DraftChoice = { id: number; label: string };

function IncludeProposal({ action, csrf, choices = [] }: {
  action: string; csrf: string; choices?: DraftChoice[];
}) {
  return <form className="pc-row-action" method="post" action={action}>
    <input type="hidden" name="csrf_token" value={csrf} />
    {choices.length > 1 ? <label>Destination draft
      <select className="pc-select" name="draft_id" required defaultValue="">
        <option value="" disabled>Choose a draft</option>
        {choices.map(choice => <option key={choice.id} value={choice.id}>{choice.label}</option>)}
      </select>
    </label> : <input type="hidden" name="draft_id" value={choices[0]?.id ?? 'new'} />}
    <button className="pc-button pc-button--quiet" type="submit">Include in masterlist</button>
  </form>;
}

function CoordinatorSubmissionsBoard({ data, tabUrl, csrf, reload, refreshing }: {
  data: ProposalWorkspace; tabUrl: (tab: ProposalWorkspace['tab']) => string; csrf: string;
  reload: () => void; refreshing: boolean;
}) {
  const [saved, setSaved] = useState<{ id: number; action: keyof ReviewActions; message: string }>();
  const savedFeedback = useRef<HTMLElement>(null);
  const queueScroll = useRef(0);
  const reviewQueue = useRef<HTMLElement>(null);
  const selectedId = data.selected?.kind === 'proposal' ? data.selected.id : undefined;
  useEffect(() => {
    if (saved && saved.id === selectedId && !refreshing) savedFeedback.current?.focus();
  }, [saved, selectedId, refreshing]);
  useEffect(() => {
    if (!selectedId && queueScroll.current) window.scrollTo({ top: queueScroll.current, behavior: 'instant' });
    const queue = reviewQueue.current;
    if (selectedId && queue?.offsetWidth) {
      const current = queue.querySelector<HTMLElement>('[aria-current="page"]');
      if (current) {
        const list = current.parentElement!;
        const offset = current.getBoundingClientRect().top - list.getBoundingClientRect().top;
        if (offset < 0 || offset + current.offsetHeight > list.clientHeight) list.scrollTop += offset;
      }
    }
  }, [selectedId]);
  const params = new URLSearchParams(window.location.search);
  const requestedFilter = params.get('filter') || 'all';
  const filter = ['pending', 'accepted', 'confirmed', 'endorsed', 'returned', 'rejected', 'draft'].includes(requestedFilter)
    ? requestedFilter : 'all';
  const q = (params.get('q') || '').trim().toLowerCase();
  const rows = data.rows.filter(row => {
    const state = (row as any).review_state || row.status || '';
    const matchFilter = filter === 'all' ||
      (filter === 'pending' && state === 'Pending Review') ||
      (filter === 'accepted' && state === 'Accepted for Consolidation') ||
      (filter === 'confirmed' && state === 'Confirmed') ||
      (filter === 'endorsed' && state === 'Endorsed') ||
      (filter === 'returned' && state === 'Returned') ||
      (filter === 'rejected' && state === 'Rejected') ||
      (filter === 'draft' && state === 'Draft');
    const matchQ = !q || ((row.title || '') + ' ' + row.reference + ' ' + ((row as any).unit || row.department || '')).toLowerCase().includes(q);
    return matchFilter && matchQ;
  });
  const counts: Record<string, number> = { all: data.rows.length };
  for (const row of data.rows) {
    const state = (row as any).review_state || row.status || '';
    const key = ({ 'Pending Review': 'pending', 'Accepted for Consolidation': 'accepted', Confirmed: 'confirmed', Endorsed: 'endorsed', Returned: 'returned', Rejected: 'rejected', Draft: 'draft' } as Record<string, string>)[state];
    if (key) counts[key] = (counts[key] || 0) + 1;
  }
  const filters: Array<[string, string]> = [
    ['all', 'All states'], ['pending', 'Needs review'], ['returned', 'Returned'],
    ['accepted', 'Accepted'], ['endorsed', 'Submitted to Director'], ['confirmed', 'Approved by Director'], ['rejected', 'Rejected'],
    ...(counts.draft ? [['draft', 'Draft'] as [string, string]] : []),
  ];
  const link = (f: string) => {
    const next = new URL(window.location.href);
    if (f === 'all') next.searchParams.delete('filter'); else next.searchParams.set('filter', f);
    next.searchParams.delete('record');
    return next.toString();
  };
  const recordUrl = (row: Pick<ProposalRow, 'id'>) => {
    const next = new URL(window.location.href);
    next.searchParams.set('record', String(row.id));
    next.searchParams.set('tab', 'submissions');
    return next.toString();
  };
  const nextPending = rows.find(row => row.id !== selectedId && row.review_state === 'Pending Review');
  const remaining = new URL(link('pending'));
  remaining.searchParams.delete('q');
  const [cycle, setCycle] = useState(data.year);
  const reviewTotal = counts.all - (counts.draft || 0);
  const showQueue = !!selectedId && data.rows.length > 1 && rows.length > 0;
  return <div className="proposals-coordinator-board pc-board pc-submissions-refined" onClickCapture={event => {
    if (!selectedId && (event.target as Element).closest('a[href*="record="]')) queueScroll.current = window.scrollY;
  }}>
    <ReviewNavigationGuard record={selectedId} />
    <header className="pc-head">
      <div><p className="pc-eyebrow"><span>{data.scope.campus_name || 'Campus'} · {data.year} annual cycle</span></p>
        <h1>Proposals</h1>
        <p className="pc-lede">Manage the campus call, review proposals from implementing units, and prepare the campus masterlist. Unendorsed campus proposals stay private.</p></div>
      <div className="pc-controls">
        <form method="get" className="pc-cycle-filter">
          <input type="hidden" name="tab" value="submissions" />
          {data.call_id && cycle === data.year && <input type="hidden" name="call_id" value={data.call_id} />}
          {params.get('filter') && <input type="hidden" name="filter" value={params.get('filter')!} />}
          {params.get('q') && <input type="hidden" name="q" value={params.get('q')!} />}
          <label>Annual cycle<select name="year" className="pc-select" value={cycle}
            onChange={event => setCycle(Number(event.target.value))}>
            {[...new Set([data.year, ...(data.cycle_years || [])])].sort((a, b) => b - a).map(year => <option key={year} value={year}>{year} annual cycle</option>)}
          </select></label><button className="pc-button pc-button--quiet" type="submit">Apply</button>
        </form>
      </div>
    </header>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')}>Calls</a>
      <a href={tabUrl('submissions')} aria-current="page">Submissions <span className="pc-count">{counts.all}</span></a>
      <a href={tabUrl('masterlist')}>Masterlists <span className="pc-count">{data.masterlist_total ?? 0}</span></a>
    </nav>
    <div className="pc-toolbar">
      <div className="pc-segmented" role="group" aria-label="Filter by review state">
        {filters.map(([id, label]) => <a key={id} href={link(id)} aria-current={filter === id ? 'page' : undefined}>
          {label} <span className="pc-count">{counts[id as keyof typeof counts] ?? 0}</span>
        </a>)}
      </div>
      <form className="pc-search" role="search" onSubmit={(event) => {
        event.preventDefault();
        const next = new URL(window.location.href);
        const value = new FormData(event.currentTarget).get('q') || '';
        if (value) next.searchParams.set('q', String(value)); else next.searchParams.delete('q');
        next.searchParams.delete('record');
        window.location.assign(next.toString());
      }}>
        <input className="pc-input" name="q" type="search" defaultValue={params.get('q') || ''} placeholder="Search title, reference or unit" aria-label="Search submissions" />
        <button type="submit" className="pc-button pc-button--quiet">Search</button>
      </form>
      {callActionsPublic(data) && <a className="pc-button pc-button--quiet" href={callActionsPublic(data)!}>Open public submission link</a>}
    </div>
    <section className={showQueue ? 'pc-section cd-full-list' : 'pc-section'} aria-label="Submissions queue">
      <div className="pc-table-wrap" tabIndex={0} role="region" aria-label="Campus submissions">
        <table className="pc-submissions-table"><caption className="sr-only">Campus proposal submissions</caption><thead><tr>
          <th scope="col">Title &amp; reference</th><th scope="col">Implementing unit</th><th scope="col">Revision</th>
          <th scope="col">Review state</th><th scope="col">Correction deadline</th><th scope="col" className="actions">Next action</th>
        </tr></thead><tbody>
          {rows.length ? rows.map(row => {
            const item = row as any;
            const href = recordUrl(row);
            const state = item.review_state || row.status || '';
            const tone = state === 'Accepted for Consolidation' || state === 'Confirmed' ? 'success'
              : state === 'Returned' || state === 'Rejected' ? 'danger' : state === 'Draft' ? 'neutral' : 'warning';
            return <tr key={row.id} className={selectedId === row.id ? 'pc-selected-row' : undefined}>
              <th scope="row"><a className="pc-table-link" href={href} aria-current={selectedId === row.id ? 'true' : undefined}><span className="pc-row-title">{row.title || row.reference}</span><span className="pc-row-meta pc-mono">{row.reference}</span></a></th>
              <td>{item.unit || row.department || 'Not recorded'}{item.unit_verified === false && <div className="pc-row-meta"><span className="pc-badge pc-badge--warning">Pending verification</span></div>}</td>
              <td><span className="pc-mono">v{row.version}</span></td>
              <td><span className={`pc-badge pc-badge--${tone}`}>{reviewLabel(state)}</span></td>
              <td>{item.correction_deadline ? new Date(item.correction_deadline).toLocaleDateString() : '—'}</td>
              <td className="actions">{item.include
                ? <IncludeProposal action={item.include} csrf={csrf} choices={item.draft_choices} />
                : <a className="pc-button pc-button--quiet" href={href}>{item.next_action || 'Open record'}</a>}</td>
            </tr>;
          }) : <tr><td colSpan={6}><div className="pc-empty">{data.rows.length ? <>No submissions match this filter or search. <a href={(() => { const next = new URL(tabUrl('submissions')); next.searchParams.delete('q'); next.searchParams.delete('filter'); return next.toString(); })()}>Clear filter and search</a></>
            : <>No proposals have been submitted for this annual cycle. <a href={tabUrl('call')}>View campus call</a></>}</div></td></tr>}
        </tbody><tfoot><tr><td colSpan={6}><div className="pc-queue-foot">
          <span>{rows.length} of {data.rows.length} submissions · Coordinator campus scope</span>
          <span>Acceptance is not endorsement.</span>
        </div></td></tr></tfoot></table>
      </div>
    </section>
    {saved && saved.id === selectedId && <section ref={savedFeedback} tabIndex={-1} className="cd-saved-decision" role="status">
      <div><strong>{saved.message}</strong><p>{saved.action === 'findings' ? 'Findings saved. Continue reviewing this proposal to record a decision.' : 'The queue and proposal status have been updated.'}</p></div>
      {saved.action === 'findings' ? <a className="pc-button pc-button--quiet" href="#cd-decision-title">Continue reviewing current</a>
        : nextPending ? <a className="pc-button" href={recordUrl(nextPending)}>Review next in this queue →</a>
        : (counts.pending || 0) > 0 ? <a className="pc-button" href={remaining.href}>Review remaining submissions</a>
        : (counts.accepted || 0) > 0 ? <a className="pc-button" href={tabUrl('masterlist')}>Prepare masterlist</a>
        : <p>No other proposals need review in the current filter and search.</p>}
    </section>}
    <div className={showQueue ? 'cd-split' : undefined}>
    {showQueue && <nav ref={reviewQueue} className="cd-queue" aria-label="Filtered proposal queue">
      <strong>{reviewTotal - (counts.pending || 0)} of {reviewTotal} reviewed</strong>
      <p className="cd-note">All submissions · {counts.pending || 0} pending</p>
      <div className="cd-queue-list">
        {rows.map(row => <a key={row.id} href={recordUrl(row)} aria-current={row.id === selectedId ? 'page' : undefined}>
          <strong>{row.title || row.department || row.reference}</strong>
          <span>{row.reference} · v{row.version}</span>
          <span>{reviewLabel(row.review_state || row.status)}{row.unit_verified === false && ' · Unit unverified'}</span>
        </a>)}
      </div>
    </nav>}
    {data.selected?.kind === 'proposal' ?
      <CoordinatorProposalDetail key={selectedId} data={data} csrf={csrf} tabUrl={tabUrl} reload={reload} refreshing={refreshing}
        rows={rows} recordUrl={recordUrl} onSaved={(action, message) => setSaved({ id: selectedId!, action, message })} /> :
      data.rows.length > 0 && <section className="pc-review-hint" aria-label="Review without leaving the queue">
        <div className="pc-doc-icon">▤</div>
        <strong>Review without leaving the queue</strong>
        <p>Select a submission above to open its PDF, verification checks and decision in this workspace.</p>
      </section>}
    </div>
  </div>;
}

function callActionsPublic(data: ProposalWorkspace): string | null {
  return data.selected?.call_actions?.public || null;
}

function CoordinatorProposalDetail({ data, csrf, tabUrl, reload, refreshing, rows, recordUrl, onSaved }: {
  data: ProposalWorkspace; csrf: string; tabUrl: (tab: ProposalWorkspace['tab']) => string;
  reload: () => void; refreshing: boolean;
  rows: ProposalRow[]; recordUrl: (row: Pick<ProposalRow, 'id'>) => string;
  onSaved: (action: keyof ReviewActions, message: string) => void;
}) {
  const selected = data.selected!;
  const workflow = selected.workflow;
  const doc = selected.document;
  const state = ({ submitted: 'Needs review', accepted: 'Accepted for consolidation', endorsed: 'Submitted to Director', confirmed: 'Approved by Director' } as Record<string, string>)[selected.status || ''] || selected.status_label || selected.status || '';
  const backUrl = tabUrl('submissions');
  const newerId = selected.newer_revision_url ? Number(new URL(selected.newer_revision_url, location.href).searchParams.get('record')) : null;
  const position = rows.findIndex(row => row.id === selected.id);
  const pending = [...rows.slice(position + 1), ...rows.slice(0, Math.max(0, position))]
    .find(row => row.id !== selected.id && (row as ProposalRow & {review_state?: string}).review_state === 'Pending Review');
  const editable = !selected.newer_revision_url && !!Object.keys(selected.review || {}).length;
  const tone = ['accepted', 'confirmed'].includes(selected.status || '') ? 'success'
    : selected.status === 'endorsed' ? 'info' : ['returned', 'rejected'].includes(selected.status || '') ? 'danger' : 'warning';
  const findingsRecorded = selected.findings && [selected.findings.campus_owned, selected.findings.complete, selected.findings.aligned].every(value => typeof value === 'boolean');
  const stateMessage = selected.newer_revision_url ? 'This revision has been superseded. Open the newer revision to continue review.'
    : selected.status === 'returned' && selected.requires_new_pdf ? 'Waiting for a replacement PDF. Review the new revision before accepting this proposal.'
    : selected.status === 'returned' ? 'Returned for correction. The department can reuse the current attachment.'
    : selected.status === 'endorsed' ? 'The Director is reviewing this masterlist. Campus review is read-only.'
    : selected.status === 'confirmed' ? 'Approved by Director. Review decisions for this revision are read-only.'
    : selected.status === 'accepted' ? 'Include this accepted revision in the campus masterlist before submitting it to the Director.'
    : selected.status === 'rejected' ? 'This revision was rejected. Its document, findings and audit trail remain available.'
    : !editable ? 'Review decisions are unavailable for this revision.' : '';
  const stages = [
    { label: 'Submitted', meta: selected.submitted_at ? formatDate(selected.submitted_at) : 'Not recorded', state: 'done' },
    { label: 'Campus review', meta: state, state: ['accepted', 'endorsed', 'confirmed'].includes(selected.status || '')
      ? 'done' : ['returned', 'rejected'].includes(selected.status || '') ? 'blocked' : 'current' },
    ...(selected.progress || [
      { label: 'Masterlist submission', meta: 'Not recorded', state: 'upcoming', date: null },
      { label: 'Director approval', meta: 'Upcoming', state: 'upcoming', date: null },
    ]).map(stage => ({ ...stage, meta: stage.date ? `${stage.meta} · ${formatDate(stage.date)}` : stage.meta })),
  ];
  return <section className="cd-detail" aria-label="Proposal review detail">
    {stateMessage && <div className="pc-notice cd-state-notice" role="status"><strong>{state}</strong><p>{stateMessage}</p>
      {selected.newer_revision_url && <a className="pc-button pc-button--quiet" href={newerId ? recordUrl({ id: newerId }) : selected.newer_revision_url}>View newer revision →</a>}
      {selected.return_deadline && <p>Correction deadline: {formatDate(selected.return_deadline)}, 11:59 PM Philippine time · {selected.requires_new_pdf ? 'Replacement PDF required' : 'Correction note only'}</p>}
      {selected.rejection_reason && <p>{selected.rejection_reason}</p>}
    </div>}
    <header className="cd-head">
      <div>
        <p className="cd-eyebrow"><span className="pc-mono">{selected.reference}</span> <span className={`pc-badge pc-badge--${tone}`}>{state}</span> <span className="pc-mono">v{selected.version}</span></p>
        <h2>{selected.title || selected.reference}</h2>
        <p className="cd-meta">{selected.campus || data.scope.campus_name || 'Campus'} · {selected.department || 'Implementing unit'} · {selected.college || 'College-level'}</p>
      </div>
      <a className="pc-button pc-button--quiet" href={backUrl}>← Back to list</a>
    </header>

    <ol className="cd-timeline" role="list" aria-label="Proposal stages">
      {stages.map((stage, index) => <li key={index} className={`cd-stage cd-stage--${stage.state}`}
        aria-current={stage.state === 'current' ? 'step' : undefined}>
        <span className="cd-dot" /> <span className="cd-stage-label">{stage.label}</span>
        <span className="cd-stage-meta">{stage.meta}</span>
      </li>)}
    </ol>

    <div className="cd-grid">
      <div className="cd-left">
        <section className="cd-card" aria-labelledby="cd-doc-title">
          <div className="cd-card-head"><div><h3 id="cd-doc-title">Proposal document verification</h3>
            <p className="pc-mono">{selected.reference} · v{selected.version}</p></div>
            <span className={`pc-badge pc-badge--${findingsRecorded ? 'info' : 'warning'}`}>{findingsRecorded ? 'Document findings recorded' : 'Awaiting document review'}</span></div>
          <div className="cd-doc-frame">
            <div className="cd-doc-tools"><span className="pc-mono">{selected.reference} v{selected.version}.pdf</span>
              {doc?.download_url && <a className="pc-button pc-button--quiet" href={doc.download_url} download>Download</a>}</div>
            {doc?.file_url ? <PdfPreview title={`Submitted proposal ${selected.reference}`} url={doc.file_url} />
              : <div className="cd-doc-view cd-doc-empty" role="status">No submitted document is available to preview.</div>}
            <div className="cd-doc-foot"><span>{doc ? 'Submitted document preview' : 'Document unavailable'}</span>
              {doc?.view_url && <a href={doc.view_url} target="_blank" rel="noopener">Open document viewer in a new tab</a>}</div>
          </div>
          <p className="cd-note">Opening the document does not verify it. Document completeness, annual-call alignment and unit verification are recorded separately.</p>
          <div className="pc-actions">
            {findingsRecorded && <dl className="cd-facts cd-saved-findings">
              <div><dt>Completeness</dt><dd>{selected.findings!.complete ? 'Complete' : 'Incomplete'}</dd></div>
              <div><dt>Annual-call alignment</dt><dd>{selected.findings!.aligned ? 'Aligned' : 'Not aligned'}</dd></div>
            </dl>}
          </div>
        </section>

        <details className="cd-history">
          <summary>Revision history &amp; audit trail ({workflow?.history.length || 0} events)</summary>
          <div className="cd-history-list">
            {workflow?.history.length ? workflow.history.map((item, index) => <div key={index} className="cd-history-row">
              <span className="pc-mono">v{item.version}</span>
              <strong>{item.action.replaceAll('_', ' ')}</strong>
              <span>{item.created_at ? formatDateTime(item.created_at) : 'Time not recorded'} · {item.actor_label}</span>
              {item.reason && <p>{item.reason}</p>}
            </div>) : <p>No workflow actions are recorded for this version.</p>}
          </div>
        </details>
      </div>

      <div className="cd-right">
        <section className="cd-card" aria-labelledby="cd-sub-title">
          <div className="cd-card-head"><div><h3 id="cd-sub-title">Submission information</h3></div>
            <span className={`pc-badge pc-badge--${selected.unit_verified ? 'success' : 'warning'}`}>{selected.unit_verified ? 'Unit verified' : 'Unit unverified'}</span></div>
          <dl className="cd-facts">
            <div><dt>Implementing unit</dt><dd>{selected.department || 'Not recorded'}<div className="pc-row-meta">Department not required.</div></dd></div>
            <div><dt>Proponent</dt><dd>{selected.proponent || 'Not recorded'}{selected.email && <div className="pc-row-meta">{selected.email}</div>}</dd></div>
            <div><dt>Planning alignment</dt><dd>{selected.planning_alignment || selected.planning_reference_identifier || selected.planning_reference_title || 'Not recorded'}</dd></div>
            <div><dt>Beneficiaries / volunteers</dt><dd>{selected.beneficiaries != null || selected.volunteers != null
              ? `${selected.beneficiaries ?? 'Not recorded'} beneficiaries · ${selected.volunteers ?? 'Not recorded'} volunteers`
              : 'Not recorded'}</dd></div>
            <div><dt>Submitted</dt><dd>{selected.submitted_at ? formatDate(selected.submitted_at) : 'Not recorded'}</dd></div>
            <div><dt>Waiting since</dt><dd>{workflow?.waiting_since ? formatDate(workflow.waiting_since) : 'Not recorded'}</dd></div>
          </dl>
          {selected.decision_note && <p className="cd-note">{selected.decision_note}</p>}
        </section>

        <section className="cd-card" aria-labelledby="cd-decision-title">
          <div className="cd-card-head"><div><h3 id="cd-decision-title" tabIndex={-1}>Record your review decision</h3>
            <p>{editable ? 'Record findings, then accept this revision or expand an alternative decision.' : 'Review the saved findings and permitted next steps.'}</p></div></div>
          {editable ? <ReviewForms key={selected.id} reference={selected.reference} actions={selected.review || {}} findings={selected.findings}
            acceptInto={selected.accept_into}
            nextReview={pending ? recordUrl(pending) : undefined}
            csrf={csrf} refreshing={refreshing} reload={reload} cycleYear={data.year} onSaved={onSaved} />
            : <div className="cd-readonly"><strong>Review is read-only</strong>
              {selected.findings ? <dl className="cd-facts">
                {([['campus_owned', 'Campus-owned submission'], ['complete', 'Complete submission'], ['aligned', 'Aligned with annual call']] as const).map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{selected.findings![key] === true ? 'Yes' : selected.findings![key] === false ? 'No' : 'Not recorded'}</dd></div>)}
                <div><dt>Review notes</dt><dd>{selected.findings.notes || 'Not recorded'}</dd></div>
              </dl> : <p>No review findings recorded.</p>}</div>}
          {!selected.newer_revision_url && selected.include_action && <IncludeProposal action={selected.include_action} csrf={csrf} choices={selected.draft_choices} />}
          {(selected.prepare_activity || selected.activity_url) && <div className="pc-actions">
            <ActivityLinks source={selected} />
          </div>}
          <div className="pc-actions cd-nav">
            {position > 0 ? <a className="pc-button pc-button--quiet" href={recordUrl(rows[position - 1])}>← Previous submission</a>
              : <button className="pc-button pc-button--quiet" disabled>← Previous submission</button>}
            {position >= 0 && position < rows.length - 1 ? <a className="pc-button pc-button--quiet" href={recordUrl(rows[position + 1])}>Next submission →</a>
              : <button className="pc-button pc-button--quiet" disabled>Next submission →</button>}
          </div>
          <p className="cd-note">{position >= 0 ? `${position + 1} of ${rows.length} in the current filter and search.` : 'This record is outside the current filter and search. Back to list retains your queue.'}</p>
        </section>
      </div>
    </div>
  </section>;
}

function MasterlistForm({ action, csrf, options, calls, selectedCall }: { action: string; csrf: string;
  options: MasterlistOption[]; calls: ProposalWorkspace['call_options']; selectedCall: number | null }) {
  const available = calls.filter(call => options.some(option => option.call_id === call.id));
  const [callId, setCallId] = useState(selectedCall || available[0]?.id || 0);
  if (!available.length) return <p>No accepted proposals are available in this view.</p>;
  return <form className="proposal-action-form" method="post" action={action} autoComplete="off">
    <input type="hidden" name="csrf_token" value={csrf} />
    <label>Campus call<select name="call_id" value={callId} onChange={event => setCallId(Number(event.target.value))}>
      {available.map(call => <option key={call.id} value={call.id}>{call.label}</option>)}
    </select></label>
    <fieldset><legend>Accepted proposals</legend>{options.filter(option => option.call_id === callId).map(option =>
      <label className="proposal-option" key={option.id}><input type="checkbox" name="proposal_id" value={option.id} />
        {option.title} · {option.reference}</label>)}</fieldset>
    <button className="proposals-button" type="submit">Save masterlist draft</button>
  </form>;
}

function DirectorMasterlistsBoard({ data, csrf, tabUrl }: {
  data: ProposalWorkspace; csrf: string; tabUrl: (tab: ProposalWorkspace['tab']) => string;
}) {
  const selected = data.selected?.kind === 'masterlist' ? data.selected : null;
  const pending = data.rows.filter(row => row.status === 'Endorsed');
  const ordered = [...pending, ...data.rows.filter(row => row.status !== 'Endorsed')];
  const approved = selected?.status === 'Confirmed';
  const nextReview = approved && data.role === 'director' ? pending[0] : undefined;
  const openUrl = (url: string) => {
    const next = new URL(url, location.href);
    next.hash = 'director-masterlist-detail';
    return next.toString();
  };
  if (selected?.status === 'Returned') return <div className="ml-review" id="director-masterlist-detail">
    <nav aria-label="Masterlist navigation" className="line">
      <a className="control" href={tabUrl('masterlist').split('#')[0]}>← Back to masterlists</a>
    </nav>
    <header className="panel">
      <h1>Masterlist {selected.reference} · v{selected.version}</h1>
      <p>{selected.campus} · Annual cycle {data.year} · Returned for correction</p>
    </header>
    <section className="notice bad" aria-labelledby="return-reason">
      <h2 id="return-reason">Correction requested</h2>
      <p className="return-note">{selected.return_note || 'No correction note recorded.'}</p>
    </section>
    <p>This decision is read-only. The Coordinator’s revisions remain private until resubmission.</p>
  </div>;
  if (selected) return <DirectorApproval key={selected.id} record={selected} csrf={csrf} year={data.year}
    back={tabUrl('masterlist').split('#')[0]} next={nextReview && openUrl(nextReview.url)} director={data.role === 'director'} />;
  return <div className="proposals-call-board pc-board director-masterlists">
    <header className="pc-head">
      <div><h1>Campus masterlists</h1><p className="pc-lede">{pending.length
        ? `${pending.length} ${pending.length === 1 ? 'masterlist needs' : 'masterlists need'} Director review. Pending masterlists appear first.`
        : 'No masterlists are waiting for Director review in this list.'}</p></div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" value={data.year} onChange={event => {
          const next = new URL(tabUrl('masterlist'));
          next.searchParams.set('year', event.currentTarget.value);
          next.searchParams.delete('call_id');
          location.assign(next.toString());
        }}>{(data.cycle_years ?? [data.year]).map(year => <option key={year} value={year}>{year} annual cycle</option>)}</select></label>
        <a className="pc-button pc-button--secondary" href={`/workspaces/reports?tab=consolidation&year=${data.year}`}>View campus reports</a>
      </div>
    </header>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')}>Calls</a>
      <a href={tabUrl('masterlist')} aria-current="page">Masterlists <span className="pc-count">{data.rows.length}</span></a>
    </nav>
    <section aria-labelledby="director-masterlists-title">
      <div className="pc-card-head"><div><h2 id="director-masterlists-title">Submitted masterlists for {data.year}</h2></div></div>
      <div className="pc-table-wrap" role="region" tabIndex={0} aria-labelledby="director-masterlists-title">
        <table><thead><tr><th scope="col">Masterlist</th><th scope="col">Campus</th><th scope="col">State</th><th scope="col">Verified units</th><th scope="col">Endorsed by</th><th scope="col">Next action</th></tr></thead>
          <tbody>{ordered.length ? ordered.map(row => <tr key={row.id}>
            <th scope="row"><a href={openUrl(row.url)}>{row.reference} v{row.version}</a></th>
            <td>{row.campus}</td>
            <td><span className={`pc-badge pc-badge--${row.status === 'Confirmed' ? 'success' : 'info'}`}>{reviewLabel(row.status)}</span></td>
            <td>{row.unit_coverage || 'Not recorded'}</td>
            <td>{row.endorsed_by || 'Not recorded'}{row.endorsed_on && <div>{masterlistDate(row.endorsed_on)}</div>}</td>
            <td><a className="pc-button pc-button--secondary" href={openUrl(row.url)}
              aria-label={`${row.status === 'Confirmed' ? 'View approval' : 'Review masterlist'} for ${row.campus}, ${row.reference} v${row.version}`}>
              {row.status === 'Confirmed' ? 'View approval' : 'Review masterlist'}</a></td>
          </tr>) : <tr><td colSpan={6}>No endorsed masterlists in this annual cycle.</td></tr>}</tbody>
        </table>
      </div>
    </section>
    {!!data.returns?.length && <section aria-labelledby="returned-masterlists">
      <div className="pc-card-head"><h2 id="returned-masterlists">Returned for correction ({data.returns.length})</h2></div>
      <div className="pc-table-wrap" role="region" tabIndex={0} aria-labelledby="returned-masterlists">
        <table><thead><tr><th scope="col">Masterlist</th><th scope="col">Campus</th><th scope="col">Decision</th></tr></thead>
          <tbody>{data.returns.map(row => <tr key={row.id}>
            <th scope="row">{row.reference} v{row.version}</th><td>{row.campus}</td>
            <td><a className="pc-button pc-button--secondary" href={openUrl(row.url)}
              aria-label={`View correction for ${row.reference} v${row.version}`}>View correction</a></td>
          </tr>)}</tbody>
        </table>
      </div>
    </section>}
  </div>;
}

function MasterlistDetails({ selected, csrf }: { selected: NonNullable<ProposalWorkspace['selected']>;
  csrf: string }) {
  useEffect(() => {
    if (!location.hash || location.hash === '#director-masterlist-detail') focusStep(document.getElementById('director-masterlist-detail'), 'start');
  }, [selected.id]);
  const actions = selected.masterlist_actions || {};
  const documents = (selected.items ?? []).filter(item => item.evidence);
  const [previewId, setPreviewId] = useState(String(documents[0]?.proposal_id ?? ''));
  const preview = documents.find(item => String(item.proposal_id) === previewId)?.evidence;
  const uncovered = (selected.items ?? []).filter(item => !item.covered);
  const sharedSuggestions = sharedApprovalDetails(selected.items ?? []);
  const identifiers = (selected.items ?? []).map(item => item.approval_identifier?.trim());
  const suggestedReference = identifiers[0] && !uncovered.length && identifiers.every(id => id === identifiers[0])
    ? identifiers[0] : undefined;
  const duplicate = selected.readiness?.checks.some(check => check.key === 'duplicate');
  const showDecision = actions.endorse || actions.revise || actions.return_masterlist || actions.confirm
    || selected.return_note || selected.previous_return_note || selected.correction_response;
  return <div className="dm-review">
    {preview && <section className="pc-card">
      <div className="pc-card-head"><h2>Saved approval documents</h2>
        {actions.confirm && <button type="button" className="pc-button pc-button--secondary" onClick={() =>
          focusStep(document.querySelector('.dm-review [name=confirmation_reference]'))}>Go to approval decision</button>}
      </div>
        <label className="dm-document-select">Supporting document<select value={previewId} onChange={event => setPreviewId(event.currentTarget.value)}>
          {documents.map(item => <option key={item.proposal_id} value={item.proposal_id}>{item.reference} · {item.evidence!.name}</option>)}
        </select></label>
        <div className="dm-document-toolbar"><span>{preview.name}</span><a className="pc-button pc-button--secondary" href={preview.download_url}>Download</a></div>
        {/\.pdf$/i.test(preview.name) ? <PdfPreview title="Approval document preview" url={preview.file_url} />
          : <p>Open the supporting document to review its contents.</p>}
        <p className="dm-document-footer"><a href={preview.file_url} target="_blank" rel="noopener noreferrer">Open full width</a></p>
    </section>}
    <section className="pc-card" aria-labelledby="dm-matrix-title">
      <div className="pc-card-head"><div><h2 id="dm-matrix-title">Proof of approval by proposal</h2>
        {actions.record_approval && uncovered.length > 0 && <p>Check each proposal and add its approval document below.</p>}</div>
        {!!selected.items?.length && <span className={`pc-badge pc-badge--${uncovered.length ? 'warning' : 'success'}`}>
          {uncovered.length ? `Missing proof for ${uncovered.length} of ${selected.items.length}` : 'All documents recorded'}
        </span>}</div>
    {actions.record_approval && uncovered.length > 0 && (selected.items?.length ?? 0) > 1 &&
      <button type="button" className="pc-button pc-button--secondary" onClick={() =>
        focusStep(document.getElementById(`dm-map-${uncovered[0].proposal_id}`)?.querySelector('input:not([type=hidden])'))}>
        Go to first missing document
      </button>}
    {actions.shared_document && <details className="proposal-entry-form"><summary>Add shared approval document</summary>
      <form className="proposal-action-form" method="post" action={actions.shared_document} encType="multipart/form-data">
        <input type="hidden" name="csrf_token" value={csrf} />
        <label>Document reference<input name="document_reference" required maxLength={120} /></label>
        <label>Shared approval document<input name="shared_document" type="file" accept=".pdf,.docx" required /></label>
        <button type="submit">Save shared document</button>
      </form>
    </details>}
    {actions.group_approval && <GroupedApprovalEvidenceForm key={selected.id} items={selected.items ?? []} reference={selected.reference}
      preview={actions.approval_suggestions} action={actions.group_approval} csrf={csrf} documents={selected.shared_documents} suggestions={sharedSuggestions} />}
    {selected.items?.length ? <div className="pc-table-wrap" role="region" tabIndex={0} aria-labelledby="dm-matrix-title"><table>
      <thead><tr><th scope="col">Proposal &amp; revision</th><th scope="col">Approved by</th><th scope="col">Approval reference and date</th><th scope="col">Approval document</th></tr></thead>
      <tbody>{selected.items.map(item => <React.Fragment key={item.proposal_id}><tr>
      <th scope="row">{item.title}<small className="dm-row-meta">{item.reference} v{item.version}</small>
        {item.document && <a className="pc-button pc-button--secondary" href={item.document.view_url}>View proposal PDF</a>}</th>
      <td>{item.approval_authority || <span className="pc-badge pc-badge--warning">Not recorded</span>}</td>
      <td>{item.approval_identifier || 'Not recorded'}<small className="dm-row-meta">{item.decision_date ? formatDate(item.decision_date) : 'Date not recorded'}</small></td>
      <td>{item.evidence_url ? <a href={item.evidence_url}>{item.evidence?.name || 'View approval document'}</a> : <span className="pc-badge pc-badge--warning">Proof of approval needed</span>}</td>
      </tr>{actions.record_approval && <tr><td colSpan={4}><details id={`dm-map-${item.proposal_id}`} className="dm-map" open={item === uncovered[0]}>
        <summary>{item.covered ? 'Approval saved · Replace document' : 'Record proof of approval'} for {item.reference} v{item.version}</summary>
        <ApprovalEvidenceForm key={selected.id} item={item} single={selected.items?.length === 1} reference={selected.reference} preview={actions.approval_suggestions} action={actions.record_approval} csrf={csrf}
          documents={selected.shared_documents} suggestions={sharedSuggestions} />
      </details></td></tr>}
    </React.Fragment>)}</tbody></table></div> : <p className="proposals-empty">This masterlist has no included proposals.</p>}
    </section>
    {showDecision && <section className="pc-card"><h2>{actions.confirm ? 'Approval decision' : 'Corrections'}</h2>
    <div className="pc-actions">
    {actions.endorse && <PostAction action={actions.endorse} csrf={csrf} label="Submit masterlist to Director" />}
    {actions.revise && <PostAction action={actions.revise} csrf={csrf} label="Create revised masterlist" />}
    {actions.return_masterlist && <details className="dm-map"><summary>Send back for corrections</summary><PostAction action={actions.return_masterlist} csrf={csrf} label="Send correction request" field="note" /></details>}

    {actions.confirm && <PostAction key={selected.id} action={actions.confirm} csrf={csrf}
      label="Approve masterlist" field="confirmation_reference" suggestedValue={suggestedReference} />}
    </div>
    {duplicate && actions.return_masterlist && <p role="alert">A proposal version is already on another active masterlist. Return this masterlist for correction.</p>}
    {selected.return_note && <p><strong>Director note</strong> {selected.return_note}</p>}
    {selected.previous_return_note && <p><strong>Previous correction request</strong> {selected.previous_return_note}</p>}
    {selected.correction_response && <p><strong>Coordinator correction response</strong> {selected.correction_response}</p>}
    </section>}
  </div>;
}

function PostAction({ action, csrf, label, field, disabled, suggestedValue }: {
  action?: string | null; csrf: string; label: string; field?: string; disabled?: boolean; suggestedValue?: string;
}) {
  if (!action) return <button className="pc-button" type="button" disabled>{label}</button>;
  return <form className="proposal-action-form" method="post" action={action}>
    <input type="hidden" name="csrf_token" value={csrf} />
    {field && <label>{field === 'note' ? 'Reason for return' : field === 'correction_response' ? 'How were the corrections addressed? (required, 3–2,000 characters)' : 'Confirmation reference'}
      {field === 'note' || field === 'correction_response' ? <textarea name={field} required minLength={3} maxLength={2000} rows={3} /> :
        <input name={field} required maxLength={120} defaultValue={suggestedValue} />}
      {suggestedValue && <small>Check the saved reference number. Change it if the masterlist has a different reference.</small>}</label>}
    <button className="pc-button" type="submit" disabled={disabled}>{label}</button>
  </form>;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value));
}

function formatDateTime(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));
}

function roleLabel(role: string) {
  if (role === 'coordinator') return 'Campus Extension Coordinator';
  if (role === 'director') return 'Extension Services Director';
  return role.replaceAll('_', ' ').replace(/\b\w/g, letter => letter.toUpperCase());
}

if (root) createRoot(root).render(<OverviewApp />);
