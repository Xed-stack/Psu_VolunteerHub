import React, { useEffect, useState } from 'react';
import { useInlineNavigation } from '../shared/useInlineNavigation';
import { createRoot } from 'react-dom/client';
import { ReviewForms, type ReviewActions, type ReviewFindings } from './ReviewForms';
import { ActionForm } from '../shared/ActionForm';
import { PdfPreview } from '../shared/PdfPreview';
import './proposals.css';

type CampusCoverage = {
  campus: string; reference: string; version: number; status: string;
  commitment: number | null; units_verified: number; revisions: number;
  covered: number; total: number; url: string;
};

type ProposalRow = {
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
  periods?: Array<{ commitment: number | null }>;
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
  url: string;
  workspace_url?: string;
  next_action?: string;
  include?: string | null;
  call_actions?: Partial<Record<'initialize', string>>;
};

type ProposalAction = { action: string; actor_label: string; created_at: string | null;
  version: number; stage: string; reason: string | null };
type MasterlistOption = { id: number; call_id: number; reference: string; title: string;
  department?: string; unit_verified?: boolean; version?: number };

type ProposalWorkspace = {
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
  selected: null | { kind: string; id: number; reference: string; version: number; title?: string;
    campus?: string; department?: string; college?: string; status?: string; status_label?: string;
    submitted_at?: string; return_deadline?: string | null; requires_new_pdf?: boolean;
    unit_verified?: boolean; url: string;
    proponent?: string | null; email?: string | null; beneficiaries?: string | number | null; volunteers?: string | number | null;
    target_campuses?: string[];
    target_campus_ids?: number[]; received_memorandum?: boolean;
    call_actions?: Partial<Record<'edit' | 'open' | 'commitment' | 'close' | 'public' | 'submissions' | 'initialize', string>>;
    planning_reference_title?: string | null; planning_reference_identifier?: string | null;
    university_target?: number | null; planning_verified?: boolean; released_at?: string | null;
    periods?: Array<{ campus: string; is_open: boolean; opens_at: string | null;
      deadline_at: string | null; commitment: number | null; commitment_submitted_at: string | null }>;
    return_note?: string | null; confirmation_reference?: string | null;
    requires_correction_response?: boolean; previous_return_note?: string | null; correction_response?: string | null;
    items?: Array<{ proposal_id: number; reference: string; version: number; title: string; department: string;
      status: string; approval_authority: string | null; approval_identifier: string | null;
      decision_date: string | null; covered_revision: number | null;
      batch_document_id: number | null; evidence_url: string | null; covered: boolean;
      evidence?: { name: string; file_url: string; download_url: string } | null;
      unit_verified?: boolean; document?: { view_url: string; download_url: string } | null }>;
    call_id?: number | null; endorsed_by?: string; endorsed_on?: string | null;
    coverage?: { covered: number; total: number };
    shared_documents?: Array<{ id: number; reference: string }>;
    masterlist_actions?: Record<string, string | null>;
    review?: ReviewActions; findings?: ReviewFindings | null;
    include_action?: string | null;
    newer_revision_url?: string | null;
    decision_note?: string | null; rejection_reason?: string | null;
    document?: { file_url?: string; view_url: string; download_url: string } | null;
    workflow?: { stage: string; responsible: string; waiting_since: string | null;
      next_action: string; overdue: boolean; history: ProposalAction[] };
    prepare_activity?: string | null; activity_url?: string | null };
  campuses: Array<{ id: number; name: string }>;
  call_options: Array<{ id: number; label: string; status: string }>;
  masterlist_options: MasterlistOption[];
  masterlist_total?: number;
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
      isCoordinatorCall && data ? <CoordinatorCallBoard data={data} csrf={csrf} tabUrl={tabUrl} /> :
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
          {data.selected.status === 'confirmed' && data.selected.prepare_activity && csrf && <div className="proposal-document-links">
            <ActionForm action={data.selected.prepare_activity} csrf={csrf}
              label="Prepare activity from this proposal" className="proposal-action-form">
              <input type="hidden" name="proposal_id" value={data.selected.id} />
            </ActionForm>
            {data.selected.activity_url && <a className="proposals-link-button" href={data.selected.activity_url}>
              Open linked activity draft</a>}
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
                confirmed: 'Institutional Approval Confirmed',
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

function CallForm({ action, csrf, year, selected, submitLabel }: { action: string; csrf: string; year: number;
  campuses: ProposalWorkspace['campuses']; selected?: NonNullable<ProposalWorkspace['selected']>;
  submitLabel?: string }) {
  return <ActionForm action={action} csrf={csrf} label={submitLabel || 'Save & publish annual call'} className="proposal-action-form">
    <label>Call title<input name="title" required maxLength={200} defaultValue={selected?.title || `${year} Annual Call`} /></label>
    <label>Annual cycle<input name="year" type="number" min={2000} max={2100} required defaultValue={year} /></label>
    <label>University activity target<input name="university_target" type="number" min={1} required defaultValue={selected?.university_target ?? ''} /></label>
    <label>Planning reference title<input name="planning_reference_title" maxLength={200} defaultValue={selected?.planning_reference_title || 'Extension Agenda'} /></label>
    <label>Planning reference identifier<input name="planning_reference_id" maxLength={120} defaultValue={selected?.planning_reference_identifier || ''} /></label>
    <label>Planning reference document<input name="planning_reference_document" type="file" accept=".pdf,.docx" /></label>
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
        <strong>{counts.confirmed ?? 0} / {counts.endorsed ?? 0} / {counts.returned ?? 0}</strong>
        <span className="pc-metric-src">{counts.confirmed ?? 0} confirmed · {counts.endorsed ?? 0} endorsed · {counts.returned ?? 0} returned</span></div>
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
          <label>Extension agenda identifier<input className="pc-input" name="planning_reference_id" defaultValue={call?.planning_reference_identifier || ''} /></label>
          <label>University memorandum title<input className="pc-input" name="title" defaultValue={call?.title || `${data.year} Annual Call`} required /></label>
          <label>University activity target <span className="pc-req">*</span><input className="pc-input" name="university_target" type="number" min={1} required defaultValue={call?.university_target ?? ''} /></label>
          <label>Call state<input className="pc-input" readOnly value={callStatus} /></label>
        </div>
        <div className="pc-actions"><button className="pc-button" type="submit">{call?.status_label === 'Draft'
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
        <p>Endorsed batches, unit coverage and authorization coverage. Unendorsed campus work stays private.</p></div></div>
      <div className="pc-table-panel"><div className="pc-table-wrap" tabIndex={0} role="region" aria-labelledby="pc-campus-title">
        <table><thead><tr><th scope="col">Campus</th><th scope="col">Masterlist</th><th scope="col">Commitment</th>
          <th scope="col">Unit coverage</th><th scope="col">Masterlist state</th><th scope="col">Approval coverage</th><th scope="col">Next action</th></tr></thead>
          <tbody>{coverage.length ? coverage.map(row => <tr key={row.url}><th scope="row">{row.campus}</th>
            <td className="pc-mono">{row.reference} v{row.version}</td>
            <td>{row.commitment ?? 'Not recorded'}</td>
            <td>{row.units_verified} / {row.revisions} units</td>
            <td><span className={`pc-badge pc-badge--${row.status === 'confirmed' ? 'success' : 'info'}`}>{row.status === 'confirmed' ? 'Institutional approval confirmed' : 'Endorsed'}</span></td>
            <td>{row.covered} / {row.total} covered</td>
            <td><a className="pc-button pc-button--secondary" href={row.url} aria-label={`Review masterlist for ${row.campus}`}>Review masterlist</a></td>
          </tr>) : <tr><td colSpan={7}>No endorsed campus masterlists for this annual call.</td></tr>}</tbody>
        </table>
      </div>
      <div className="pc-table-foot"><span>One authorization document may cover several proposal revisions.</span>
        {data.reporting_deadline && <span className={`pc-badge pc-badge--${data.reporting_deadline.includes('not configured') ? 'warning' : 'info'}`}>{data.reporting_deadline}</span>}</div></div>
    </section>
  </div>;
}

function CoordinatorCallBoard({ data, csrf, tabUrl }: {
  data: ProposalWorkspace; csrf: string; tabUrl: (tab: ProposalWorkspace['tab']) => string;
}) {
  const call: any = data.selected?.kind === 'call' ? data.selected : data.rows[0];
  const periods = call?.periods || [];
  const period = periods[0];
  const summary = call?.submission_summary || { total: 0, pending: 0, accepted: 0, confirmed: 0, returned: 0, rejected: 0 };
  const actions = call?.call_actions || {};
  const canEditCampusCall = data.role === 'coordinator' && !!call?.id;
  const openAction = actions.open || (canEditCampusCall ? `/hub/calls/${call.id}/open` : '');
  const publicUrl = actions.public || '';
  const campusState = !call ? 'No annual call' : period?.is_open ? 'Open'
    : period?.opens_at ? 'Closed' : 'Not set up';
  const masterlists = data.masterlist_options;
  const copy = () => {
    if (publicUrl && navigator.clipboard) navigator.clipboard.writeText(new URL(publicUrl, location.origin).href);
  };
  const dateOnly = (value: string | null | undefined) =>
    value ? value.slice(0, 10).split('-').reverse().join('/') : 'Not recorded';
  return <div className="proposals-coordinator-board">
    <header className="pc-head">
      <div><p className="pc-eyebrow"><span>{data.scope.campus_name || 'Campus'} · {data.year} annual cycle</span></p>
        <h1>Proposals</h1>
        <p className="pc-lede">Manage the campus call, review proposals from implementing units, and prepare the campus masterlist.<br />Unendorsed campus proposals stay private.</p></div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" aria-label="Annual cycle"><option>{data.year} annual cycle</option></select></label>
        {data.actions.create_masterlist && <a className="pc-button" href={data.actions.create_masterlist}>Prepare masterlist</a>}
      </div>
    </header>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')} aria-current="page">Calls</a>
      <a href={tabUrl('submissions')}>Submissions {summary.total ? <span className="pc-count">{summary.total}</span> : null}</a>
      <a href={tabUrl('masterlist')}>Masterlists {masterlists.length ? <span className="pc-count">{masterlists.length}</span> : null}</a>
    </nav>
    <div className="pc-metrics">
      <div className="pc-metric"><span className="pc-metric-top"><span>Campus call state</span><span className={`pc-badge ${period?.is_open ? 'pc-badge--success' : 'pc-badge--warning'}`}>{campusState}</span></span>
        <strong className="pc-metric-value">{campusState}</strong>
        <span className="pc-metric-src">Closing {dateOnly(period?.deadline_at)} · {data.year} annual cycle</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Campus commitment</span><span className="pc-badge pc-badge--gold">{data.year} annual</span></span>
        <strong className="pc-metric-value">{period?.commitment ?? 'Not recorded'}</strong><span className="pc-metric-src">Activities committed against the campus call</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Submission coverage</span><span className="pc-badge pc-badge--info">Live records</span></span>
        <strong className="pc-metric-value">{summary.total}</strong><span className="pc-metric-src">Implementing units with a submitted proposal</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Stage summary</span><span className="pc-badge pc-badge--info">Live records</span></span>
        <strong className="pc-metric-value">{summary.pending} / {summary.accepted + summary.confirmed} / {summary.returned}</strong>
        <span className="pc-metric-src">{summary.pending} pending · {summary.accepted + summary.confirmed} accepted · {summary.returned} returned</span></div>
    </div>
    <div className="pc-call-grid">
      <section className="pc-card" aria-labelledby="pc-campus-setup">
        <div className="pc-card-head"><div><h2 id="pc-campus-setup">Campus call setup</h2>
          <p><strong>{call?.title || `No university annual call has been published for ${data.year}.`}</strong></p>
          {call && <p>University activity target: {call.university_target ?? 'Not recorded'}</p>}
          <p>Extension agenda {call?.planning_reference_identifier || call?.planning_reference_title || 'not supplied'} · {data.scope.campus_name || 'Campus'}</p>
          {!period?.is_open && call && <p>Choose how many days to accept proposals and enter the campus commitment.</p>}</div>
          <span className="pc-badge pc-badge--success">University call: {call?.status_label || 'Not published'}</span></div>
        <form className="pc-form-grid" method="post" action={openAction || undefined}>
          {openAction && <input type="hidden" name="csrf_token" value={csrf} />}
          <label>Opening date<input className="pc-input" readOnly value={period?.is_open ? 'Already open' : 'Today, when saved'} /></label>
          <label>Close after (days) {!period?.is_open && <span className="pc-req">*</span>}<input className="pc-input" name="close_in_days" type="number" min={1} max={365} step={1} inputMode="numeric" required={!!openAction && !period?.is_open} readOnly={!openAction} /></label>
          <span className="pc-field-hint">Each day is 24 hours from when you save. {period?.is_open ? 'Leave days blank to keep the current deadline.' : 'Choose 1 to 365 days.'}</span>
          <label>Campus commitment (activities) <span className="pc-req">*</span><input className="pc-input" name="campus_commitment" type="number" min={1} step={1} defaultValue={period?.commitment ?? ''} required={!!openAction} readOnly={!openAction} /></label>
          <label>Extension agenda reference<input className="pc-input" readOnly value={call?.planning_reference_identifier || 'Not configured'} /></label>
          {!call?.planning_reference_identifier && <span className="pc-field-hint">The Director has not supplied an agenda reference identifier.</span>}
        <div className="pc-actions">
          <button className="pc-button" type="submit" disabled={!openAction}>
            {period?.is_open ? 'Save campus call' : 'Save and open campus call'}
          </button>
          {period?.is_open && publicUrl && <a className="pc-button pc-button--quiet" href={publicUrl}>Preview public call</a>}
        </div>
        </form>
      </section>
      <section className="pc-card" aria-labelledby="pc-public-link">
        <h2 id="pc-public-link">Public submission link</h2>
        <p>Account-free departmental intake.</p>
        <p className="pc-card-note">The link opens the compact public layout for this campus and cycle. It reveals no internal approval evidence.</p>
        {publicUrl && !period?.is_open && <p className="pc-card-note">The link is ready to copy. Proponents can submit after you open the campus call.</p>}
        <label className="pc-field-label">Call link<input className="pc-input pc-mono" readOnly value={publicUrl ? new URL(publicUrl, location.origin).href : 'Not configured'} /></label>
        <div className="pc-actions">
          <button className="pc-button" type="button" onClick={copy} disabled={!publicUrl}>Copy link</button>
          {period?.is_open && publicUrl && <a className="pc-button pc-button--quiet" href={publicUrl}>Open public portal</a>}
        </div>
        <hr className="pc-rule" />
        <div className="pc-notice"><strong>What the proponent can see</strong>
          <p>Their own submission, receipt reference, current stage and any correction note. Nothing else.</p></div>
      </section>
    </div>
  </div>;
}

function CoordinatorSubmissionsBoard({ data, tabUrl, csrf, reload, refreshing }: {
  data: ProposalWorkspace; tabUrl: (tab: ProposalWorkspace['tab']) => string; csrf: string;
  reload: () => void; refreshing: boolean;
}) {
  const params = new URLSearchParams(window.location.search);
  const filter = params.get('filter') || 'all';
  const q = (params.get('q') || '').toLowerCase();
  const rows = data.rows.filter(row => {
    const state = (row as any).review_state || row.status || '';
    const matchFilter = filter === 'all' ||
      (filter === 'pending' && state === 'Pending Review') ||
      (filter === 'accepted' && ['Accepted for Consolidation', 'Confirmed'].includes(state)) ||
      (filter === 'returned' && state === 'Returned') ||
      (filter === 'rejected' && state === 'Rejected') ||
      (filter === 'draft' && state === 'Draft');
    const matchQ = !q || ((row.title || '') + ' ' + row.reference + ' ' + ((row as any).unit || row.department || '')).toLowerCase().includes(q);
    return matchFilter && matchQ;
  });
  const counts = (data as any).filter_counts || { all: data.rows.length, pending: 0, accepted: 0, returned: 0, rejected: 0, draft: 0 };
  const filters: Array<[string, string]> = [
    ['all', 'All states'], ['pending', 'Pending review'], ['accepted', 'Accepted'],
    ['returned', 'Returned'], ['rejected', 'Rejected'], ['draft', 'Draft'],
  ];
  const link = (f: string) => {
    const next = new URL(window.location.href);
    if (f === 'all') next.searchParams.delete('filter'); else next.searchParams.set('filter', f);
    return next.toString();
  };
  return <div className="proposals-coordinator-board pc-board">
    <header className="pc-head">
      <div><p className="pc-eyebrow"><span>{data.scope.campus_name || 'Campus'} · {data.year} annual cycle</span></p>
        <h1>Proposals</h1>
        <p className="pc-lede">Manage the campus call, review proposals from implementing units, and prepare<br />the campus masterlist.</p></div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" aria-label="Annual cycle"><option>{data.year} annual cycle</option></select></label>
        {data.actions.create_masterlist && <a className="pc-button" href={data.actions.create_masterlist}>Prepare masterlist</a>}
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
        window.location.assign(next.toString());
      }}>
        <input className="pc-input" name="q" type="search" defaultValue={params.get('q') || ''} placeholder="Search title, reference or unit" aria-label="Search submissions" />
      </form>
      {callActionsPublic(data) && <a className="pc-button pc-button--quiet" href={callActionsPublic(data)!}>Open public submission link</a>}
    </div>
    <section className="pc-section" aria-labelledby="pc-submissions-title">
      <div className="pc-table-wrap" tabIndex={0} role="region" aria-label="Campus submissions">
        <table className="pc-submissions-table"><thead><tr>
          <th scope="col">Title &amp; reference</th><th scope="col">Implementing unit</th><th scope="col">Revision</th>
          <th scope="col">Review state</th><th scope="col">Correction deadline</th><th scope="col" className="actions">Next action</th>
        </tr></thead><tbody>
          {rows.length ? rows.map(row => {
            const item = row as any;
            const href = row.workspace_url || row.url;
            const state = item.review_state || row.status || '';
            const tone = state === 'Accepted for Consolidation' || state === 'Confirmed' ? 'success'
              : state === 'Returned' || state === 'Rejected' ? 'danger' : state === 'Draft' ? 'neutral' : 'warning';
            return <tr key={row.id}>
              <th scope="row"><a className="pc-table-link" href={href}><span className="pc-row-title">{row.title || row.reference}</span><span className="pc-row-meta pc-mono">{row.reference}</span></a></th>
              <td>{item.unit || row.department || 'Not recorded'}{item.unit_verified === false && <div className="pc-row-meta"><span className="pc-badge pc-badge--warning">Pending verification</span></div>}</td>
              <td><span className="pc-mono">v{row.version}</span></td>
              <td><span className={`pc-badge pc-badge--${tone}`}>{state}</span></td>
              <td>{item.correction_deadline ? new Date(item.correction_deadline).toLocaleDateString() : '—'}</td>
              <td className="actions">{item.include
                ? <form className="pc-row-action" method="post" action={item.include}>
                    <input type="hidden" name="csrf_token" value={csrf} />
                    <button className="pc-button pc-button--quiet" type="submit">{item.next_action || 'Include in masterlist'}</button>
                  </form>
                : <a className="pc-button pc-button--quiet" href={href}>{item.next_action || 'Open record'}</a>}</td>
            </tr>;
          }) : <tr><td colSpan={6}><div className="pc-empty">No submissions match this filter. Clear the filter or search term to see the full campus intake.</div></td></tr>}
        </tbody><tfoot><tr><td colSpan={6}>
          <span>{rows.length} of {data.rows.length} submissions · Coordinator campus scope</span>
          <span>Acceptance is not endorsement.</span>
        </td></tr></tfoot></table>
      </div>
    </section>
    {data.selected?.kind === 'proposal' ?
      <CoordinatorProposalDetail data={data} csrf={csrf} tabUrl={tabUrl} reload={reload} refreshing={refreshing} /> :
      <section className="pc-review-hint" aria-label="Review without leaving the queue">
        <div className="pc-doc-icon">▤</div>
        <strong>Review without leaving the queue</strong>
        <p>Select a submission above to open its PDF, verification checks and decision in this workspace.</p>
      </section>}
  </div>;
}

function callActionsPublic(data: ProposalWorkspace): string | null {
  return data.selected?.call_actions?.public || null;
}

function CoordinatorProposalDetail({ data, csrf, tabUrl, reload, refreshing }: {
  data: ProposalWorkspace; csrf: string; tabUrl: (tab: ProposalWorkspace['tab']) => string;
  reload: () => void; refreshing: boolean;
}) {
  const selected = data.selected!;
  const workflow = selected.workflow;
  const doc = selected.document;
  const state = (selected as any).review_state || selected.status_label || selected.status || '';
  const backUrl = tabUrl('submissions');
  const stages = [
    { label: 'Submitted', meta: selected.submitted_at ? formatDate(selected.submitted_at) : 'Not recorded', state: 'done' },
    { label: 'Campus review', meta: state === 'Pending Review' ? 'Current stage' : state, state: state === 'Pending Review' ? 'current' : 'done' },
    { label: 'Included in endorsed masterlist', meta: 'Upcoming', state: 'upcoming' },
    { label: 'Institutional approval confirmed', meta: 'Upcoming', state: 'upcoming' },
  ];
  return <section className="cd-detail" aria-label="Proposal review detail">
    <header className="cd-head">
      <div>
        <p className="cd-eyebrow"><span className="pc-mono">{selected.reference}</span> <span className="pc-badge pc-badge--warning">{state}</span> <span className="pc-mono">v{selected.version}</span></p>
        <h2>{selected.title || selected.reference}</h2>
        <p className="cd-meta">{selected.campus || data.scope.campus_name || 'Campus'} · {selected.department || 'Implementing unit'} · {selected.college || 'College-level'}</p>
      </div>
      <a className="pc-button pc-button--quiet" href={backUrl}>← Back to list</a>
    </header>

    <ol className="cd-timeline" aria-label="Proposal stages">
      {stages.map((stage, index) => <li key={index} className={`cd-stage cd-stage--${stage.state}`}>
        <span className="cd-dot" /> <span className="cd-stage-label">{stage.label}</span>
        <span className="cd-stage-meta">{stage.meta}</span>
      </li>)}
    </ol>

    <div className="cd-grid">
      <div className="cd-left">
        <section className="cd-card" aria-labelledby="cd-doc-title">
          <div className="cd-card-head"><div><h3 id="cd-doc-title">Proposal document verification</h3>
            <p className="pc-mono">{selected.reference} · v{selected.version}</p></div>
            <span className="pc-badge pc-badge--warning">Uploaded — Awaiting Verification</span></div>
          <div className="cd-doc-frame">
            <div className="cd-doc-tools"><span className="pc-mono">{selected.reference} v{selected.version}.pdf</span>
              {doc?.download_url && <a className="pc-button pc-button--quiet" href={doc.download_url}>Download</a>}</div>
            {doc?.file_url ? <PdfPreview title={`Submitted proposal ${selected.reference}`} url={doc.file_url} />
              : <div className="cd-doc-view cd-doc-empty" role="status">No submitted document is available to preview.</div>}
            <div className="cd-doc-foot"><span>{doc ? 'Submitted document preview' : 'Document unavailable'}</span>
              {doc?.view_url && <a href={doc.view_url}>Open full width</a>}</div>
          </div>
          <p className="cd-note">Opening the document does not verify it. No verification is recorded yet.</p>
          <div className="pc-actions">
            {selected.findings && <span className="pc-badge pc-badge--success">Review findings recorded</span>}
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
            <span className="pc-badge pc-badge--success">{selected.unit_verified ? 'Unit verified' : 'Unit unverified'}</span></div>
          <dl className="cd-facts">
            <div><dt>Implementing unit</dt><dd>{selected.department || 'Not recorded'}<div className="pc-row-meta">Department not required.</div></dd></div>
            <div><dt>Proponent</dt><dd>{selected.proponent || 'Not recorded'}{selected.email && <div className="pc-row-meta">{selected.email}</div>}</dd></div>
            <div><dt>Planning alignment</dt><dd>{selected.planning_reference_identifier || selected.planning_reference_title || 'Not recorded'}</dd></div>
            <div><dt>Beneficiaries / volunteers</dt><dd>{selected.beneficiaries != null || selected.volunteers != null
              ? `${selected.beneficiaries ?? 'Not recorded'} beneficiaries · ${selected.volunteers ?? 'Not recorded'} volunteers`
              : 'Not recorded'}</dd></div>
            <div><dt>Submitted</dt><dd>{selected.submitted_at ? formatDate(selected.submitted_at) : 'Not recorded'}</dd></div>
            <div><dt>Waiting since</dt><dd>{workflow?.waiting_since ? formatDate(workflow.waiting_since) : 'Not recorded'}</dd></div>
          </dl>
          {selected.decision_note && <p className="cd-note">{selected.decision_note}</p>}
        </section>

        <section className="cd-card" aria-labelledby="cd-decision-title">
          <div className="cd-card-head"><div><h3 id="cd-decision-title">Record your review decision</h3>
            <p>Verify the unit and completeness, then accept, return or reject this revision.</p></div></div>
          <ReviewForms key={selected.id} actions={selected.review || {}} findings={selected.findings}
            csrf={csrf} refreshing={refreshing} reload={reload} />
          {selected.include_action && <PostAction action={selected.include_action} csrf={csrf}
            label="Include in masterlist" />}
          <div className="pc-actions cd-nav">
            <button className="pc-button pc-button--quiet" type="button" onClick={() => history.back()}>← Previous submission</button>
            <button className="pc-button pc-button--quiet" type="button" onClick={() => history.forward()}>Next submission →</button>
          </div>
        </section>
      </div>
    </div>
  </section>;
}

function CoordinatorMasterlistsBoard({ data, tabUrl, csrf, reload, refreshing }: {
  data: ProposalWorkspace; tabUrl: (tab: ProposalWorkspace['tab']) => string;
  csrf: string; reload: () => void; refreshing: boolean;
}) {
  const rows = data.rows as any[];
  return <div className="proposals-coordinator-board pc-board">
    <header className="pc-head">
      <div><p className="pc-eyebrow"><span>{data.scope.campus_name || 'Campus'} · {data.year} annual cycle</span></p>
        <h1>Proposals</h1>
        <p className="pc-lede">Manage the campus call, review proposals from implementing units, and prepare<br />the campus masterlist.</p></div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" aria-label="Annual cycle"><option>{data.year} annual cycle</option></select></label>
        {data.actions.create_masterlist && <a className="pc-button" href={data.actions.create_masterlist}>Prepare masterlist</a>}
      </div>
    </header>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')}>Calls</a>
      <a href={tabUrl('submissions')}>Submissions</a>
      <a href={tabUrl('masterlist')} aria-current="page">Masterlists <span className="pc-count">{rows.length}</span></a>
    </nav>
    <section className="pc-section" aria-labelledby="pc-ml-title">
      <div className="cd-card-head"><div><h2 id="pc-ml-title">{data.scope.campus_name || 'Campus'} masterlists</h2>
        <p>Select accepted revisions, confirm readiness and endorse in place.</p></div></div>
      {rows.length ? <div className="pc-table-wrap" tabIndex={0} role="region" aria-label="Masterlists">
        <table><thead><tr><th scope="col">Masterlist</th><th scope="col">Campus</th><th scope="col">State</th>
          <th scope="col">Unit coverage</th><th scope="col">Endorsed by</th><th scope="col" className="actions">Next action</th></tr></thead><tbody>
          {rows.map(row => {
            const tone = row.status === 'Endorsed' || row.status === 'Institutional Approval Confirmed' ? 'success'
              : row.status === 'Returned' ? 'danger' : 'warning';
            return <tr key={row.id}>
              <th scope="row"><a className="pc-table-link" href={row.url}><span className="pc-mono">{row.reference} {row.version}</span></a></th>
              <td>{row.campus}</td>
              <td><span className={`pc-badge pc-badge--${tone}`}>{row.status}</span></td>
              <td>{row.unit_coverage}</td>
              <td>{row.endorsed_by}{row.endorsed_on && <div className="pc-row-meta">{new Date(row.endorsed_on).toLocaleDateString()}</div>}</td>
              <td className="actions"><a className="pc-button pc-button--quiet" href={row.url}>Open</a></td>
            </tr>;
          })}
        </tbody></table>
      </div> : <div className="pc-empty">No masterlists are available for this year and campus.</div>}
    </section>
    {data.selected?.kind === 'masterlist' ?
      <CoordinatorMasterlistDetail data={data} csrf={csrf} tabUrl={tabUrl} reload={reload} refreshing={refreshing} /> :
      <section className="pc-review-hint" aria-label="Prepare masterlist">
        <div className="pc-doc-icon">▤</div>
        <strong>Select a masterlist to prepare</strong>
        <p>Choose accepted revisions, check readiness and endorse in place.</p>
      </section>}
  </div>;
}

function CoordinatorMasterlistDetail({ data, csrf, tabUrl }: {
  data: ProposalWorkspace; csrf: string; tabUrl: (tab: ProposalWorkspace['tab']) => string;
  reload: () => void; refreshing: boolean;
}) {
  const m = data.selected!;
  const items = m.items || [];
  const allVerified = items.length > 0 && items.every(i => (i as any).unit_verified);
  const returned = m.status === 'Returned';
  const endorsed = m.status === 'Endorsed' || m.status === 'Institutional Approval Confirmed';
  const steps = [
    { label: 'Draft prepared', meta: 'Current stage', state: 'done' },
    { label: 'Campus endorsed', meta: m.endorsed_on ? new Date(m.endorsed_on).toLocaleDateString() : 'Upcoming', state: m.endorsed_on ? 'done' : 'current' },
    { label: 'Authorization mapping', meta: 'Director', state: returned ? 'blocked' : 'upcoming' },
    { label: 'Institutional approval confirmed', meta: 'Director', state: 'upcoming' },
    { label: 'Activities prefilled', meta: 'Coordinator', state: 'upcoming' },
  ];
  const unverified = items.filter(item => !item.unit_verified).length;
  const included = new Set(items.map(item => item.proposal_id));
  const canEditMembership = !endorsed && !returned && Boolean(m.masterlist_actions?.items);
  const membership = (data.masterlist_options || [])
    .filter(option => !m.call_id || option.call_id === m.call_id)
    .map(option => ({ ...option, verified: included.has(option.id)
      ? Boolean(items.find(item => item.proposal_id === option.id)?.unit_verified)
      : Boolean(option.unit_verified) }));
  return <section className="cd-detail" aria-label="Masterlist detail">
    <header className="cd-head">
      <div>
        <p className="cd-eyebrow"><span className="pc-mono">{m.reference} · {m.version}</span>
          <span className={`pc-badge ${returned ? 'pc-badge--danger' : endorsed ? 'pc-badge--success' : 'pc-badge--warning'}`}>{m.status}</span></p>
        <h2>{m.campus} campus masterlist</h2>
        <p className="cd-meta">{data.year} annual cycle · {m.coverage?.covered ?? 0} / {m.coverage?.total ?? 0} units
          {m.endorsed_by && m.endorsed_by !== '—' && ` · Endorsed by ${m.endorsed_by} on ${m.endorsed_on ? new Date(m.endorsed_on).toLocaleDateString() : ''}`}</p>
      </div>
      <a className="pc-button pc-button--quiet" href={tabUrl('masterlist')}>← Back to masterlists</a>
    </header>

    <ol className="cd-timeline" aria-label="Masterlist stages">
      {steps.map((s, i) => <li key={i} className={`cd-stage cd-stage--${s.state}`}>
        <span className="cd-dot" /> <span className="cd-stage-label">{s.label}</span><span className="cd-stage-meta">{s.meta}</span>
      </li>)}
    </ol>

    <section className="cd-card" aria-labelledby="cd-ml-doc-title">
      <div className="cd-card-head"><div><h3 id="cd-ml-doc-title">Campus endorsement record</h3>
        <p className="pc-mono">{m.reference} · {m.version}</p></div>
        <span className={`pc-badge ${endorsed ? 'pc-badge--success' : returned ? 'pc-badge--danger' : 'pc-badge--warning'}`}>
          {m.endorsed_on ? `Endorsed ${new Date(m.endorsed_on).toLocaleDateString()}` : 'Not endorsed yet'}</span></div>
      <dl className="cd-facts">
        <div><dt>Endorsed by</dt><dd>{m.endorsed_by && m.endorsed_by !== '—' ? m.endorsed_by : 'Not recorded'}</dd></div>
        <div><dt>Endorsed on</dt><dd>{m.endorsed_on ? new Date(m.endorsed_on).toLocaleDateString() : 'Not recorded'}</dd></div>
        <div><dt>Included revisions</dt><dd>{items.length}</dd></div>
        <div><dt>Approval evidence</dt><dd>{m.coverage?.covered ?? 0} of {m.coverage?.total ?? 0} revisions covered</dd></div>
      </dl>
      <p className="cd-note">Endorsement freezes this version. The Director records institutional approval evidence for each included revision.</p>
    </section>

    {returned && <div className="cd-return-notice">
      <strong>Returned by Director on {m.endorsed_on ? new Date(m.endorsed_on).toLocaleDateString() : '—'}</strong>
      <p>{m.return_note || 'The Director returned this batch for correction.'}</p>
    </div>}
    {m.previous_return_note && <section className="cd-card"><h3>Director correction request</h3><p>{m.previous_return_note}</p>
      {m.correction_response && <><h3>Coordinator correction response</h3><p>{m.correction_response}</p></>}</section>}

    <div className="cd-grid">
      <section className="cd-card" aria-labelledby="cd-membership-title">
        <div className="cd-card-head"><div><h3 id="cd-membership-title">Proposal revision membership</h3>
          <p>Accepted revisions for this campus call. Selected: {items.length}.</p></div>
          <span className="pc-badge pc-badge--info">{canEditMembership ? 'Editable' : 'Read-only'}</span></div>
        {canEditMembership ? <form className="cd-membership" method="post"
          action={m.masterlist_actions!.items!} aria-label="Edit proposal revision membership"
          onSubmit={event => {
            if (!event.currentTarget.querySelector('input[name="proposal_id"]:checked')) {
              event.preventDefault();
              window.alert('Keep at least one accepted revision in the masterlist.');
            }
          }}>
          <input type="hidden" name="csrf_token" value={csrf} />
          {membership.length ? membership.map(option => <label key={option.id} className="cd-member">
            <input type="checkbox" name="proposal_id" value={option.id}
              defaultChecked={included.has(option.id)} />
            <span className="cd-member-body"><span className="cd-row-title">{option.title}</span>
              <span className="pc-mono">{option.reference}{option.version ? ` v${option.version}` : ''}</span>
              <span className="pc-row-meta">{option.department || 'Department not recorded'}</span></span>
            <span className={`pc-badge pc-badge--${option.verified ? 'success' : 'warning'}`}>
              {option.verified ? 'Verified' : 'Pending verification'}</span>
          </label>) : <div className="pc-empty">No accepted revisions are available for this call.</div>}
          <div className="pc-actions"><button className="pc-button" type="submit">Save membership</button></div>
        </form> : <div className="cd-membership">
          {items.length ? items.map(item => <div key={item.proposal_id} className="cd-member">
            <span className="cd-member-body"><span className="cd-row-title">{item.title}</span>
              <span className="pc-mono">{item.reference} v{item.version}</span>
              <span className="pc-row-meta">{item.department}</span>
              {item.document && <a className="proposals-link-button" href={item.document.view_url}>View proposal PDF</a>}</span>
            <span className={`pc-badge pc-badge--${item.unit_verified ? 'success' : 'warning'}`}>
              {item.unit_verified ? 'Verified' : 'Pending verification'}</span>
          </div>) : <div className="pc-empty">No revisions selected. Accept at least one proposal revision before endorsing the masterlist.</div>}
        </div>}
        <p className="cd-note">Only accepted current revisions can be included; keep at least one revision in the batch.</p>
      </section>

      <div className="cd-right">
        <section className="cd-card" aria-labelledby="cd-readiness-title">
          <div className="cd-card-head"><div><h3 id="cd-readiness-title">Readiness</h3></div>
            <span className={`pc-badge ${allVerified ? 'pc-badge--success' : 'pc-badge--warning'}`}>
              {allVerified ? 'Ready to endorse' : 'Needs attention'}</span></div>
          <ul className="cd-checklist">
            <li className="cd-check cd-check--done">At least one accepted revision is included.</li>
            <li className={`cd-check cd-check--${allVerified ? 'done' : 'blocked'}`}>Every included implementing unit is verified.
              {!allVerified && <span className="pc-row-meta">{unverified} of {items.length} included revisions still need a verified implementing unit.</span>}</li>
            <li className="cd-check cd-check--done">No private draft is included.</li>
            <li className="cd-check cd-check--done">Endorsement freezes this version; later corrections create a new version.</li>
          </ul>
          <div className="pc-actions">
            {endorsed ? <button className="pc-button" type="button" disabled>Endorsed — read-only</button> :
              <PostAction action={returned ? m.masterlist_actions?.revise : m.masterlist_actions?.endorse}
                csrf={csrf} label={returned ? 'Open revised masterlist' : m.requires_correction_response ? 'Re-endorse masterlist' : 'Endorse masterlist'}
                field={!returned && m.requires_correction_response ? 'correction_response' : undefined} disabled={!allVerified} />}
          </div>
          {!allVerified && !endorsed && <p className="cd-note">Verify the unit in the proposal's review findings, or remove that revision from the batch, before endorsing.</p>}
        </section>
        <section className="cd-card" aria-labelledby="cd-version-title">
          <div className="cd-card-head"><div><h3 id="cd-version-title">Version history</h3></div></div>
          <div className="cd-history-list">
            <div className="cd-history-row"><span className="pc-mono">v{m.version}</span>
              <strong>{returned ? 'Returned by Director' : m.endorsed_on ? 'Campus endorsed' : 'Draft saved'}</strong>
              <span>{m.endorsed_on ? new Date(m.endorsed_on).toLocaleDateString() : '—'}</span></div>
            {returned && <div className="cd-history-row"><span className="pc-mono">v{m.version}</span>
              <strong>Campus endorsed</strong><span>{m.endorsed_by} · {m.endorsed_on ? new Date(m.endorsed_on).toLocaleDateString() : ''}</span></div>}
          </div>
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
  const openUrl = (url: string) => {
    const next = new URL(url, location.href);
    next.hash = 'director-masterlist-detail';
    return next.toString();
  };
  return <div className="proposals-call-board pc-board director-masterlists">
    <header className="pc-head">
      <div><h1>Proposals</h1><p className="pc-lede">Manage the university annual call and review endorsed campus masterlists. Unendorsed campus proposals stay private.</p></div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" value={data.year} onChange={event => {
          const next = new URL(tabUrl('masterlist'));
          next.searchParams.set('year', event.currentTarget.value);
          next.searchParams.delete('call_id');
          location.assign(next.toString());
        }}>{(data.cycle_years ?? [data.year]).map(year => <option key={year} value={year}>{year} annual cycle</option>)}</select></label>
        <a className="pc-button pc-button--secondary" href={`/workspaces/reports?tab=consolidation&year=${data.year}`}>Open consolidation</a>
      </div>
    </header>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')}>Calls</a>
      <a href={tabUrl('masterlist')} aria-current="page">Masterlists <span className="pc-count">{data.rows.length}</span></a>
    </nav>
    <section aria-labelledby="director-masterlists-title">
      <div className="pc-card-head"><div><h2 id="director-masterlists-title">Endorsed campus masterlists</h2>
        <p>Review authorization coverage and confirm the entire batch explicitly.</p></div></div>
      <div className="pc-table-wrap" role="region" tabIndex={0} aria-labelledby="director-masterlists-title">
        <table><thead><tr><th scope="col">Masterlist</th><th scope="col">Campus</th><th scope="col">State</th><th scope="col">Unit coverage</th><th scope="col">Endorsed by</th><th scope="col">Next action</th></tr></thead>
          <tbody>{data.rows.length ? data.rows.map(row => <tr key={row.id} className={selected?.id === row.id ? 'is-selected' : ''}>
            <th scope="row"><a href={openUrl(row.url)}>{row.reference} v{row.version}</a></th>
            <td>{row.campus}</td>
            <td><span className={`pc-badge pc-badge--${row.status === 'Confirmed' ? 'success' : 'info'}`}>{row.status === 'Confirmed' ? 'Institutional approval confirmed' : row.status}</span></td>
            <td>{row.unit_coverage || 'Not recorded'}</td>
            <td>{row.endorsed_by || 'Not recorded'}{row.endorsed_on && <div>{formatDate(row.endorsed_on)}</div>}</td>
            <td><a className="pc-button pc-button--secondary" href={openUrl(row.url)} aria-label={`Open ${row.reference} v${row.version}`}>Open</a></td>
          </tr>) : <tr><td colSpan={6}>No endorsed masterlists in this annual cycle.</td></tr>}</tbody>
        </table>
      </div>
    </section>
    {selected ? <section id="director-masterlist-detail" className="dm-detail" aria-label="Selected masterlist">
      <div className="dm-record-head"><div>
        <p className="pc-mono">{selected.reference} · v{selected.version} <span className="pc-badge pc-badge--info">{selected.status}</span></p>
        <h2>{selected.campus} campus masterlist</h2>
        <p>{data.year} annual cycle · Endorsed by {selected.endorsed_by || 'Not recorded'}{selected.endorsed_on ? ` on ${formatDate(selected.endorsed_on)}` : ''}</p>
      </div><a className="pc-button pc-button--secondary" href={tabUrl('masterlist')}>Back to masterlists</a></div>
      <ol className="dm-progress" aria-label="Masterlist stages">
        <li>Draft prepared</li><li>Campus endorsed</li>
        <li aria-current={selected.status === 'Endorsed' ? 'step' : undefined}>Authorization mapping <small>{selected.coverage?.covered ?? 0} / {selected.coverage?.total ?? 0} covered</small></li>
        <li aria-current={selected.status === 'Confirmed' ? 'step' : undefined}>Institutional approval {selected.status === 'Confirmed' ? 'confirmed' : 'pending'}</li>
        <li>Activity preparation by Coordinator</li>
      </ol>
      <MasterlistDetails key={selected.id} selected={selected} csrf={csrf} />
    </section> : <section className="dm-placeholder"><span aria-hidden="true">▤</span><strong>Select an endorsed masterlist</strong>
      <p>Review authorization coverage and confirm the entire batch.</p></section>}
  </div>;
}

function MasterlistDetails({ selected, csrf }: { selected: NonNullable<ProposalWorkspace['selected']>;
  csrf: string }) {
  const actions = selected.masterlist_actions || {};
  const documents = (selected.items ?? []).filter(item => item.evidence);
  const [previewId, setPreviewId] = useState(String(documents[0]?.proposal_id ?? ''));
  const preview = documents.find(item => String(item.proposal_id) === previewId)?.evidence;
  const uncovered = (selected.items ?? []).filter(item => !item.covered);
  return <div className="dm-review">
    <section className="pc-card">
      <div className="pc-card-head"><div><h2>Receipt evidence review</h2><p>{selected.reference} · v{selected.version}</p></div>
        <span className="pc-badge pc-badge--info">{selected.status === 'Confirmed' ? 'Institutional approval confirmed' : 'Authorization review'}</span></div>
      {preview ? <>
        <label className="dm-document-select">Supporting document<select value={previewId} onChange={event => setPreviewId(event.currentTarget.value)}>
          {documents.map(item => <option key={item.proposal_id} value={item.proposal_id}>{item.reference} · {item.evidence!.name}</option>)}
        </select></label>
        <div className="dm-document-toolbar"><span>{preview.name}</span><a className="pc-button pc-button--secondary" href={preview.download_url}>Download</a></div>
        {/\.pdf$/i.test(preview.name) ? <PdfPreview title="Approval evidence preview" url={preview.file_url} />
          : <p>Open the supporting document to review its contents.</p>}
        <p className="dm-document-footer"><a href={preview.file_url} target="_blank" rel="noopener noreferrer">Open full width</a></p>
      </> : <p>No supporting authorization document has been recorded. Use the matrix below to map the evidence.</p>}
    </section>
    <section className="pc-card" aria-labelledby="dm-matrix-title">
      <div className="pc-card-head"><div><h2 id="dm-matrix-title">Proposal revision &amp; authorization coverage</h2>
        <p>Every included revision requires complete authorization evidence before the batch can be confirmed.</p></div>
        <span className={`pc-badge pc-badge--${uncovered.length ? 'warning' : 'success'}`}>{uncovered.length ? 'Coverage incomplete' : 'Fully covered'}</span></div>
    {actions.shared_document && <details className="proposal-entry-form"><summary>Add shared approval document</summary>
      <form className="proposal-action-form" method="post" action={actions.shared_document} encType="multipart/form-data">
        <input type="hidden" name="csrf_token" value={csrf} />
        <label>Document reference<input name="document_reference" required maxLength={120} /></label>
        <label>Shared approval document<input name="shared_document" type="file" accept=".pdf,.docx" required /></label>
        <button type="submit">Save shared document</button>
      </form>
    </details>}
    {selected.items?.length ? <div className="pc-table-wrap" role="region" tabIndex={0} aria-labelledby="dm-matrix-title"><table>
      <thead><tr><th scope="col">Proposal &amp; revision</th><th scope="col">Approving authority</th><th scope="col">Authorization ID &amp; date</th><th scope="col">Supporting document</th><th scope="col">Action</th></tr></thead>
      <tbody>{selected.items.map(item => <tr key={item.proposal_id}>
      <th scope="row">{item.title}<small className="dm-row-meta">{item.reference} v{item.version}</small>
        {item.document && <a href={item.document.view_url}>View proposal PDF</a>}</th>
      <td>{item.approval_authority || <span className="pc-badge pc-badge--warning">Not recorded</span>}</td>
      <td>{item.approval_identifier || 'Not recorded'}<small className="dm-row-meta">{item.decision_date ? formatDate(item.decision_date) : 'Date not recorded'}</small></td>
      <td>{item.evidence_url ? <a href={item.evidence_url}>{item.evidence?.name || 'View approval evidence'}</a> : <span className="pc-badge pc-badge--warning">Missing coverage</span>}</td>
      <td>{actions.record_approval && <details className="dm-map"><summary>{item.covered ? 'Replace evidence' : 'Map authorization'}</summary>
        <form className="proposal-evidence-form" method="post" action={actions.record_approval} encType="multipart/form-data">
        <input type="hidden" name="csrf_token" value={csrf} /><input type="hidden" name="proposal_id" value={item.proposal_id} />
        <label>Approving authority<input name="approving_authority" required maxLength={120} defaultValue={item.approval_authority || ''} /></label>
        <label>Approval identifier<input name="approval_identifier" required maxLength={120} defaultValue={item.approval_identifier || ''} /></label>
        <label>Decision date<input name="decision_date" type="date" required defaultValue={item.decision_date || ''} /></label>
        <label>Covered revision<input name="covered_revision" type="number" required value={item.version} readOnly /></label>
        {!!selected.shared_documents?.length && <label>Shared document<select name="batch_document_id" defaultValue={item.batch_document_id ?? ''}>
          <option value="">No shared document</option>{selected.shared_documents.map(doc => <option key={doc.id} value={doc.id}>{doc.reference}</option>)}
        </select></label>}
        <label>Supporting document<input name="supporting_document" type="file" accept=".pdf,.docx" /></label>
        <button className="proposals-button proposals-button--quiet" type="submit">Save approval evidence</button>
      </form></details>}</td>
    </tr>)}</tbody></table></div> : <p className="proposals-empty">This masterlist has no included proposals.</p>}
    <p className="dm-matrix-foot">One document may cover several proposal revisions. {selected.coverage?.covered ?? 0} of {selected.coverage?.total ?? 0} revisions covered.</p>
    </section>
    {!!uncovered.length && <div className="dm-required"><strong>Required before continuing</strong>
      <p>{uncovered.map(item => `${item.reference} v${item.version}`).join(', ')} require complete authorization evidence.</p></div>}
    <section className="pc-card"><h2>Approval decision</h2>
    <div className="pc-actions">
    {actions.endorse && <PostAction action={actions.endorse} csrf={csrf} label="Endorse masterlist" />}
    {actions.revise && <PostAction action={actions.revise} csrf={csrf} label="Create revised masterlist" />}
    {actions.return_masterlist && <details className="dm-map"><summary>Return for correction</summary><PostAction action={actions.return_masterlist} csrf={csrf} label="Return masterlist" field="note" /></details>}
    {actions.record_approval && !actions.confirm && <button type="button" className="pc-button" disabled>Confirm institutional approval</button>}
    {actions.confirm && <PostAction action={actions.confirm} csrf={csrf} label="Confirm institutional approval" field="confirmation_reference" />}
    </div>
    {actions.record_approval && !actions.confirm && <p>Complete approval evidence for every included revision to enable confirmation.</p>}
    {selected.confirmation_reference && <p><strong>Confirmation reference</strong> {selected.confirmation_reference}</p>}
    {selected.return_note && <p><strong>Director note</strong> {selected.return_note}</p>}
    {selected.previous_return_note && <p><strong>Previous correction request</strong> {selected.previous_return_note}</p>}
    {selected.correction_response && <p><strong>Coordinator correction response</strong> {selected.correction_response}</p>}
    </section>
  </div>;
}

function PostAction({ action, csrf, label, field, disabled }: { action?: string | null; csrf: string; label: string; field?: string; disabled?: boolean }) {
  if (!action) return <button className="pc-button" type="button" disabled>{label}</button>;
  return <form className="proposal-action-form" method="post" action={action}>
    <input type="hidden" name="csrf_token" value={csrf} />
    {field && <label>{field === 'note' ? 'Reason for return' : field === 'correction_response' ? 'How were the corrections addressed? (required, 3–2,000 characters)' : 'Confirmation reference'}
      {field === 'note' || field === 'correction_response' ? <textarea name={field} required minLength={3} maxLength={2000} rows={3} /> :
        <input name={field} required maxLength={120} />}</label>}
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
