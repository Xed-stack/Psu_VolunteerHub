import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ReviewForms, type ReviewActions, type ReviewFindings } from './ReviewForms';
import { ActionForm } from '../shared/ActionForm';
import './proposals.css';

type ProposalRow = {
  id: number;
  reference: string;
  version: number;
  title?: string;
  year?: number;
  target_campuses?: number[];
  call_count?: number;
  open_count?: number;
  deadline?: string | null;
  department?: string;
  campus?: string;
  status?: string;
  submitted_at?: string;
  item_count?: number;
  url: string;
  workspace_url?: string;
};

type ProposalAction = { action: string; actor_label: string; created_at: string | null;
  version: number; stage: string; reason: string | null };
type MasterlistOption = { id: number; call_id: number; reference: string; title: string };

type ProposalWorkspace = {
  role: string;
  scope: { campus_id: number | null; campus_name: string | null };
  year: number;
  tab: 'call' | 'submissions' | 'masterlist';
  call_id: number | null;
  record: number | null;
  rows: ProposalRow[];
  selected: null | { kind: string; id: number; reference: string; version: number; title?: string;
    campus?: string; department?: string; college?: string; status?: string; status_label?: string;
    submitted_at?: string; return_deadline?: string | null; requires_new_pdf?: boolean;
    unit_verified?: boolean; url: string;
    target_campuses?: string[]; priority_summary?: string | null;
    target_campus_ids?: number[]; received_memorandum?: boolean;
    call_actions?: Partial<Record<'edit' | 'release' | 'open' | 'commitment' | 'close' | 'public' | 'submissions', string>>;
    planning_reference_title?: string | null; planning_reference_identifier?: string | null;
    university_target?: number | null; planning_verified?: boolean; released_at?: string | null;
    periods?: Array<{ campus: string; is_open: boolean; opens_at: string | null;
      deadline_at: string | null; commitment: number | null; commitment_submitted_at: string | null }>;
    return_note?: string | null; confirmation_reference?: string | null;
    items?: Array<{ proposal_id: number; reference: string; version: number; title: string; department: string;
      status: string; approval_authority: string | null; approval_identifier: string | null;
      decision_date: string | null; covered_revision: number | null;
      batch_document_id: number | null; evidence_url: string | null; covered: boolean }>;
    coverage?: { covered: number; total: number };
    shared_documents?: Array<{ id: number; reference: string }>;
    masterlist_actions?: Record<string, string | null>;
    review?: ReviewActions; findings?: ReviewFindings | null;
    newer_revision_url?: string | null;
    decision_note?: string | null; rejection_reason?: string | null;
    document?: { view_url: string; download_url: string } | null;
    workflow?: { stage: string; responsible: string; waiting_since: string | null;
      next_action: string; overdue: boolean; history: ProposalAction[] };
    prepare_activity?: string | null; activity_url?: string | null };
  campuses: Array<{ id: number; name: string }>;
  call_options: Array<{ id: number; label: string; status: string }>;
  masterlist_options: MasterlistOption[];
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
        setData(await response.json());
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
  const isCoordinatorCall = tab === 'call' && !!data && data.selected?.kind === 'call';

  return <div className="proposals-page" aria-busy={busy}>
    {isDirectorCall && data ? <DirectorCallBoard data={data} csrf={csrf} tabUrl={tabUrl} /> :
      isCoordinatorCall && data ? <CoordinatorCallBoard data={data} csrf={csrf} tabUrl={tabUrl} /> : <>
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
          <CallForm action={data.actions.new_call} csrf={csrf} year={data.year} campuses={data.campuses} />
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
            <div><dt>Target campuses</dt><dd>{data.selected.target_campuses?.join(', ') || 'None recorded'}</dd></div>
            <div><dt>Planning reference</dt><dd>{data.selected.planning_reference_title || 'Not configured'}</dd></div>
            <div><dt>Reference ID</dt><dd>{data.selected.planning_reference_identifier || 'Not recorded'}</dd></div>
            <div><dt>University target</dt><dd>{data.selected.university_target ?? 'Not recorded'}</dd></div>
            <div><dt>Planning verified</dt><dd>{data.selected.planning_verified ? 'Verified' : 'Not verified'}</dd></div>
            <div><dt>Priority summary</dt><dd>{data.selected.priority_summary || 'Not recorded'}</dd></div>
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

function CallForm({ action, csrf, year, campuses, selected }: { action: string; csrf: string; year: number;
  campuses: ProposalWorkspace['campuses']; selected?: NonNullable<ProposalWorkspace['selected']> }) {
  return <ActionForm action={action} csrf={csrf} label="Save annual call" className="proposal-action-form">
    <label>Call title<input name="title" required maxLength={200} defaultValue={selected?.title || ''} /></label>
    <label>Annual cycle<input name="year" type="number" min={2000} max={2100} required defaultValue={year} /></label>
    <fieldset><legend>Target campuses</legend>
      {campuses.map(campus => <label className="proposal-option" key={campus.id}><input type="checkbox" name="campuses"
        value={campus.id} defaultChecked={selected?.target_campus_ids?.includes(campus.id)} /> {campus.name}</label>)}
    </fieldset>
    <label>University activity target<input name="university_target" type="number" min={1} defaultValue={selected?.university_target ?? ''} /></label>
    <label>Planning reference title<input name="planning_reference_title" maxLength={200} defaultValue={selected?.planning_reference_title || 'Extension Agenda'} /></label>
    <label>Planning reference identifier<input name="planning_reference_id" maxLength={120} defaultValue={selected?.planning_reference_identifier || ''} /></label>
    <label>Planning reference document<input name="planning_reference_document" type="file" accept=".pdf,.docx" /></label>
    <label>Priority summary<textarea name="priority_summary" rows={3} maxLength={2000} defaultValue={selected?.priority_summary || ''} /></label>
    <label>Call memorandum<input name="document" type="file" accept=".pdf,.docx" required={!selected} /></label>
  </ActionForm>;
}

function CallActions({ selected, csrf, year, campuses }: { selected: NonNullable<ProposalWorkspace['selected']>;
  csrf: string; year: number; campuses: ProposalWorkspace['campuses'] }) {
  const actions = selected.call_actions || {};
  const period = selected.periods?.[0];
  return <>
    {actions.edit && <details className="proposal-entry-form"><summary>Edit annual call</summary>
      <CallForm action={actions.edit} csrf={csrf} year={year} campuses={campuses} selected={selected} />
    </details>}
    {actions.release && <ActionForm action={actions.release} csrf={csrf} label="Release memorandum"
      confirm="Release this memorandum to its target campuses?" className="proposal-action-form">{null}</ActionForm>}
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
  const call: any = data.selected?.kind === 'call' ? data.selected : data.rows[0];
  const periods = call?.periods || [];
  const commitments = periods.reduce((sum, period) => sum + (period.commitment || 0), 0);
  const masterlists = data.masterlist_options;
  const editAction = call?.call_actions?.edit ||
    (call?.id ? `/hub/calls/${call.id}/edit` : null);
  return <div className="pc-board">
    <header className="pc-head">
      <div><p className="pc-eyebrow">
        <span>{data.scope.campus_name || 'University-Wide'} · {data.year} annual cycle</span></p>
        <h1>Proposals</h1>
        <p className="pc-lede">Manage the university annual call and review endorsed campus masterlists.<br />Unendorsed campus proposals stay private.</p>
      </div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" aria-label="Annual cycle"><option>{data.year} annual cycle</option></select></label>
        {call?.url && <a className="pc-button" href={call.url}>Open annual call</a>}
        <a className="pc-button" href={`/workspaces/reports?tab=consolidation&year=${data.year}`}>Open consolidation</a>
      </div>
    </header>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')} aria-current="page">Calls</a>
      <a href={tabUrl('masterlist')}>Masterlists <span className="pc-count">{masterlists.length}</span></a>
    </nav>
    <div className="pc-metrics">
      <div className="pc-metric"><span className="pc-metric-top"><span>University annual call</span><span className="pc-badge pc-badge--success">{call?.status_label || 'Not recorded'}</span></span>
        <strong>{data.year}</strong><span className="pc-metric-src">University memorandum · {data.year} annual cycle</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Agenda reference</span><span className="pc-badge pc-badge--warning">{call?.planning_reference_identifier ? 'Configured' : 'Unconfigured'}</span></span>
        <strong>{call?.planning_reference_identifier || 'Not configured'}</strong><span className="pc-metric-src">Document not supplied; reference shown as configured placeholder.</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Target vs. commitments</span><span className="pc-badge pc-badge--gold">2026 annual</span></span>
        <strong>{call?.university_target ?? 'Not recorded'} / {commitments || 'Not recorded'}</strong><span className="pc-metric-src">University target vs. summed campus commitments</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Masterlist coverage</span><span className="pc-badge pc-badge--info">Live records</span></span>
        <strong>{call?.coverage ? `${call.coverage.covered} / ${call.coverage.total} / 0` : masterlists.length}</strong>
        <span className="pc-metric-src">Confirmed · endorsed · returned</span></div>
    </div>
    <section className="pc-card" aria-labelledby="pc-call-title">
      <div className="pc-card-head"><div><h2 id="pc-call-title">University annual call</h2>
        <p>Release the memorandum and configure the annual activity target.</p></div>
        <span className="pc-badge pc-badge--success">{call?.status_label || 'Not recorded'} · {data.year}</span></div>
      {editAction ? <CallForm action={editAction} csrf={csrf}
        year={data.year} campuses={data.campuses} selected={call} /> :
        <div className="pc-form-grid">
          <label>Extension agenda identifier<input className="pc-input" readOnly value={call?.planning_reference_identifier || 'Not configured'} /></label>
          <label>University memorandum<input className="pc-input" readOnly value={call?.reference || 'Not recorded'} /></label>
          <label>University activity target<input className="pc-input" readOnly value={call?.university_target ?? 'Not recorded'} /></label>
        </div>}
      <div className="pc-form-grid">
        <label>Call state<select className="pc-input" disabled aria-label="Call state">
          <option>{call?.status_label || 'Not recorded'}</option>
        </select></label>
      </div>
      <div className="pc-notice"><strong>Director intake rule</strong>
        <p>The Director reviews endorsed masterlists only. Unendorsed campus submissions are not searchable, previewable, downloadable or exportable from this role.</p></div>
    </section>
    <section className="pc-section" aria-labelledby="pc-campus-title">
      <div className="pc-card-head"><div><h2 id="pc-campus-title">Campus &amp; masterlist</h2>
        <p>Endorsed batches, unit coverage and authorization coverage. Unendorsed campus work stays private.</p></div></div>
      <div className="pc-table-wrap" tabIndex={0} role="region" aria-label="Campus and masterlist coverage">
        <table><thead><tr><th scope="col">Campus</th><th scope="col">Masterlist</th><th scope="col">Commitment</th>
          <th scope="col">Unit coverage</th><th scope="col">Masterlist state</th><th scope="col">Approval coverage</th></tr></thead>
          <tbody>{periods.length ? periods.map(period => {
            const masterlist = masterlists.find(option => option.title.toLowerCase().includes(period.campus.toLowerCase()));
            return <tr key={period.campus}><th scope="row">{period.campus}</th>
              <td className="pc-mono">{masterlist?.reference || 'Not recorded'}</td>
              <td>{period.commitment ?? 'Not recorded'}</td><td>Not recorded</td>
              <td>{masterlist ? 'Recorded' : 'Not recorded'}</td><td>Not recorded</td></tr>;
          }) : <tr><td colSpan={6}>No campus submission periods are recorded for this call.</td></tr>}</tbody>
        </table>
      </div>
      <div className="pc-table-foot"><span>One authorization document may cover several proposal revisions.</span>
        <span className="pc-badge pc-badge--warning">Reporting deadline not configured</span></div>
    </section>
  </div>;
}

function CoordinatorCallBoard({ data, csrf, tabUrl }: {
  data: ProposalWorkspace; csrf: string; tabUrl: (tab: ProposalWorkspace['tab']) => string;
}) {
  const call = data.selected;
  const period = call?.periods?.[0];
  const summary = call?.submission_summary || { total: 0, pending: 0, accepted: 0, confirmed: 0, returned: 0, rejected: 0 };
  const actions = call?.call_actions || {};
  const publicUrl = actions.public || '';
  const copy = () => {
    if (publicUrl && navigator.clipboard) navigator.clipboard.writeText(new URL(publicUrl, location.origin).href);
  };
  const dateOnly = (value: string | null | undefined) =>
    value ? value.slice(0, 10).split('-').reverse().join('/') : 'Not recorded';
  return <div className="pc-board">
    <header className="pc-head">
      <div><p className="pc-eyebrow"><span>{data.scope.campus_name || 'Campus'} · {data.year} annual cycle</span></p>
        <h1>Proposals</h1>
        <p>Manage the campus call, review proposals from implementing units, and prepare the campus masterlist.</p></div>
      <div className="pc-controls">
        <label>Annual cycle<select className="pc-select" aria-label="Annual cycle"><option>{data.year} annual cycle</option></select></label>
        {data.actions.create_masterlist && <a className="pc-button" href={data.actions.create_masterlist}>Prepare masterlist</a>}
      </div>
    </header>
    <nav className="pc-tabs" aria-label="Proposal sections">
      <a href={tabUrl('call')} aria-current="page">Calls</a>
      <a href={tabUrl('submissions')}>Submissions {summary.total ? <span className="pc-count">{summary.total}</span> : null}</a>
      <a href={tabUrl('masterlist')}>Masterlists {data.masterlist_options.length ? <span className="pc-count">{data.masterlist_options.length}</span> : null}</a>
    </nav>
    <div className="pc-metrics">
      <div className="pc-metric"><span className="pc-metric-top"><span>Campus call state</span><span className="pc-badge pc-badge--success">{period?.is_open ? 'Open' : call?.status_label || 'Not recorded'}</span></span>
        <strong>{period?.is_open ? 'Open' : call?.status_label || 'Not recorded'}</strong>
        <span className="pc-metric-src">Closing {dateOnly(period?.deadline_at)} · {data.year} annual cycle</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Campus commitment</span><span className="pc-badge pc-badge--gold">2026 annual</span></span>
        <strong>{period?.commitment ?? 'Not recorded'}</strong><span className="pc-metric-src">Activities committed against the campus call</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Submission coverage</span><span className="pc-badge pc-badge--info">Live records</span></span>
        <strong>{summary.total}</strong><span className="pc-metric-src">Submitted revisions in this campus call</span></div>
      <div className="pc-metric"><span className="pc-metric-top"><span>Stage summary</span><span className="pc-badge pc-badge--info">Live records</span></span>
        <strong>{summary.pending} / {summary.accepted + summary.confirmed} / {summary.returned}</strong>
        <span className="pc-metric-src">{summary.pending} pending · {summary.accepted + summary.confirmed} accepted · {summary.returned} returned</span></div>
    </div>
    <section className="pc-card" aria-labelledby="pc-campus-setup">
      <div className="pc-card-head"><div><h2 id="pc-campus-setup">Campus call setup</h2>
        <p>Extension agenda {call?.planning_reference_identifier || call?.planning_reference_title || 'not supplied'} · {data.scope.campus_name || 'Campus'}</p></div>
        <span className="pc-badge pc-badge--success">{period?.is_open ? `Open until ${dateOnly(period?.deadline_at)}` : call?.status_label || 'Not recorded'}</span></div>
      <div className="pc-form-grid">
        <label>Extension agenda reference<input className="pc-input" readOnly value={call?.planning_reference_identifier || 'Not configured'} /></label>
        <label>University target<input className="pc-input" readOnly value={call?.university_target ?? 'Not recorded'} /></label>
      </div>
      {actions.open && <ActionForm action={actions.open} csrf={csrf} label="Save submission dates" className="proposal-action-form">
        <label>Opening date<input name="opens_at" type="datetime-local" defaultValue={period?.opens_at?.slice(0, 16)} required /></label>
        <label>Closing deadline<input name="deadline_at" type="datetime-local" defaultValue={period?.deadline_at?.slice(0, 16)} required /></label>
      </ActionForm>}
      {actions.commitment && <ActionForm action={actions.commitment} csrf={csrf} label="Save campus call" className="proposal-action-form">
        <label>Campus commitment (activities)<input name="campus_commitment" type="number" min={1} defaultValue={period?.commitment ?? ''} required /></label>
      </ActionForm>}
      {actions.submissions && <div className="pc-actions"><a className="pc-button" href={actions.submissions}>Review submissions</a></div>}
    </section>
    <section className="pc-card" aria-labelledby="pc-public-link">
      <h2 id="pc-public-link">Public submission link</h2>
      <p>Account-free departmental intake for this campus and annual cycle.</p>
      <div className="pc-form-grid"><label>Call link<input className="pc-input" readOnly value={publicUrl ? new URL(publicUrl, location.origin).href : 'Not configured'} /></label></div>
      <div className="pc-actions">
        <button className="pc-button" type="button" onClick={copy}>Copy link</button>
        {publicUrl && <a className="pc-button" href={publicUrl}>Open public portal</a>}
      </div>
      <div className="pc-notice"><strong>What the proponent can see</strong>
        <p>Their own submission, receipt reference, current stage and any correction note. Nothing else.</p></div>
    </section>
  </div>;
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

function MasterlistDetails({ selected, csrf }: { selected: NonNullable<ProposalWorkspace['selected']>;
  csrf: string }) {
  const actions = selected.masterlist_actions || {};
  return <section className="proposal-workflow" aria-label="Masterlist details">
    <dl className="proposal-review-facts">
      <div><dt>Campus</dt><dd>{selected.campus || 'Not recorded'}</dd></div>
      <div><dt>Status</dt><dd>{selected.status_label || selected.status || 'Not recorded'}</dd></div>
      {selected.confirmation_reference && <div><dt>Confirmation reference</dt><dd>{selected.confirmation_reference}</dd></div>}
      {selected.return_note && <div><dt>Director note</dt><dd>{selected.return_note}</dd></div>}
    </dl>
    <h3>Proposal coverage</h3>
    {selected.coverage && <p>{selected.coverage.covered} of {selected.coverage.total} included proposals have complete approval evidence.</p>}
    {actions.shared_document && <details className="proposal-entry-form"><summary>Add shared approval document</summary>
      <form className="proposal-action-form" method="post" action={actions.shared_document} encType="multipart/form-data">
        <input type="hidden" name="csrf_token" value={csrf} />
        <label>Document reference<input name="document_reference" required maxLength={120} /></label>
        <label>Shared approval document<input name="shared_document" type="file" accept=".pdf,.docx" required /></label>
        <button type="submit">Save shared document</button>
      </form>
    </details>}
    {selected.items?.length ? <ul className="proposal-history">{selected.items.map(item => <li key={item.proposal_id}>
      <strong>{item.reference} v{item.version} · {item.title}</strong><span>{item.department} · {item.status}</span>
      {item.covered ? <span>{item.approval_authority} · {item.approval_identifier} · {item.decision_date ? formatDate(item.decision_date) : 'Date not recorded'} · Revision {item.covered_revision}</span>
        : <span>Institutional approval evidence incomplete.</span>}
      {item.evidence_url && <a href={item.evidence_url}>View approval evidence</a>}
      {actions.record_approval && <form className="proposal-evidence-form" method="post" action={actions.record_approval} encType="multipart/form-data">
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
      </form>}
    </li>)}</ul> : <p className="proposals-empty">This masterlist has no included proposals.</p>}
    {actions.endorse && <PostAction action={actions.endorse} csrf={csrf} label="Endorse masterlist" />}
    {actions.revise && <PostAction action={actions.revise} csrf={csrf} label="Create revised masterlist" />}
    {actions.return_masterlist && <PostAction action={actions.return_masterlist} csrf={csrf} label="Return masterlist" field="note" />}
    {actions.record_approval && !actions.confirm && <p>Complete approval evidence for each included revision to confirm the masterlist.</p>}
    {actions.confirm && <PostAction action={actions.confirm} csrf={csrf} label="Confirm institutional approval" field="confirmation_reference" />}
  </section>;
}

function PostAction({ action, csrf, label, field }: { action: string; csrf: string; label: string; field?: string }) {
  return <form className="proposal-action-form" method="post" action={action}>
    <input type="hidden" name="csrf_token" value={csrf} />
    {field && <label>{field === 'note' ? 'Reason for return' : 'Confirmation reference'}
      {field === 'note' ? <textarea name={field} required minLength={3} maxLength={2000} rows={3} /> :
        <input name={field} required maxLength={120} />}</label>}
    <button className="proposals-button" type="submit">{label}</button>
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
