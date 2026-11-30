import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ActionForm } from '../shared/ActionForm';
import './activities.css';

type Item = { id: number; title: string; date: string | null; end_date: string | null;
  status: string; category: string | null; department: string | null; campus: string | null;
  detail_url: string;
  summary?: { registered: number; present: number; uploaded: number; gaps: number;
    stage: string; next_action: string } };
type Preparation = { proposal: string | null; proposal_version: number; campus: string | null;
  unit: string | null; annual_cycle: number | null; planning_alignment: string | null;
  external_agency: boolean; approval_reference: string | null; approval_date: string | null;
  endorsement: string | null; deadline_note: string | null; clearances: string[];
  due_date: string | null; calendar_reference: string | null; calendar_configured: boolean;
  save_url: string | null };
type EditableActivity = {
  action: string; title: string; description: string; date: string; end_date: string | null;
  location: string | null; category: string | null; department: string | null; slots: number;
  max_slots: number; target: number | null; partner_target: number | null; withdrawal_days: number;
  cover: string | null; departments: string[]; categories: string[];
  skills: Choice[]; selected_skills: string[]; sdgs: Choice[]; selected_sdgs: string[];
  goals: Choice[]; selected_goals: string[];
};
type Choice = { key: string; label: string };
type Selected = Item & { description: string; location: string | null; slots: number;
  workflow: { stage: string; requirements: string[];
  publish_blockers: string[]; attendance_missing: number; evidence_missing_count: number;
  attendance_url: string | null; documents_url: string | null; publish_url: string | null;
  preview_url: string | null;
  reference: string | null; preparation?: Preparation; edit?: EditableActivity; cancel_url?: string };
  detail: string; detail_data?: {
    total?: number; can_edit?: boolean; submit_url?: string;
    aggregate_only?: boolean; external_attendance?: boolean;
    summary?: { registered: number; external: number; present: number };
    external_form?: { action: string; mark_present: boolean; agencies: Option[] };
    registrations?: Array<{ id: number; name: string; email: string | null; kind: string;
      registration_status: string; attendance_status: string; attendance_default: boolean }>;
    page?: number; pages?: number;
    documents?: Array<{ id: number; filename: string; category: string; uploaded_at: string | null;
      unavailable: boolean; download_url: string | null }>;
    announcements?: Array<{ id: number; kind: string; message: string; created_at: string | null }>;
    upload_url?: string | null; announcement_url?: string | null;
    announcement_types?: Record<string, string>; max_upload_bytes?: number;
    results?: Array<{ reference: string; version: number; status: string; category: string;
      conducted: boolean; participated: boolean; beneficiary_encounters: number | null; category_codes: string[]; url: string }>;
    attendance_summary?: { registered: number; external: number; present: number };
    attendance_gaps?: number; evidence_gaps?: string[];
    roster?: Array<{ id: number; name: string; kind: string; registration_status: string;
      attendance_status: string; attendance_default: boolean }>;
    evidence_decisions?: Array<{ kind: string; status: string; reason: string | null;
      document: Record<string, unknown> | null }>;
    details?: { location: string | null; department: string | null; campus: string | null;
      reference: string | null; approval_reference: string | null };
  } };
type Option = { id: number; label: string };
type Compose = {
  proposal_id: number; proposal_reference: string; proposal_version: number; proposal_title: string;
  unit: string; action: string; categories: string[]; max_slots: number; departments: string[];
  values: Record<string, string[]>; partnership: { partnership_status?: string; agency_id?: string; additional_agency_ids?: string[] };
  capture_checks: string[]; cover: string | null;
  sdgs: Option[]; skills: Option[]; goals: Option[]; agencies: Option[];
  agreements: Array<Option & { agency_id: number }>;
};
type Payload = { year: number; tab: string; campus_id: number | null;
  campuses: Array<{ id: number; name: string }>; items: Item[]; total: number; truncated: boolean;
  selected: Selected | null; calendar_url: string | null;
  start: { proposals: Option[]; saved_id: number | null; has_other_draft: boolean; saved_drafts_url: string;
    form: Compose | null } | null };
type Failure = { message: string; signIn?: string };
const root = document.getElementById('activities-root');

function DirectorActivitiesBoard({ payload, filters, apply, tabUrl }: {
  payload: Payload; filters: ReturnType<typeof stateFromUrl>;
  apply: (event: React.FormEvent<HTMLFormElement>) => void;
  tabUrl: (tab: string) => string;
}) {
  const items = payload.items || [];
  const categories = Array.from(new Set(items.map(item => item.category).filter(Boolean))) as string[];
  const states = [['all', 'All schedule states'], ['upcoming', 'Upcoming'], ['ongoing', 'Ongoing'],
    ['past', 'Ended'], ['cancelled', 'Cancelled']];
  const role = root?.dataset.role || 'director';
  return <div className="ac-board">
    <header className="ac-head">
      <div><p className="ac-eyebrow">
        <span>{payload.campus_id ? (payload.campuses.find(c => c.id === payload.campus_id)?.name || 'Campus') : 'University-Wide'} · Q4 {filters.year}</span></p>
        <h1>Activities</h1><p>What is scheduled, what has ended, and what needs completion.</p></div>
      <div className="ac-header-actions">
        <nav className="ac-view" aria-label="Activity views">
          <a href={tabUrl('all')} aria-current="page">List</a>
          {payload.calendar_url && <a href={payload.calendar_url}>Calendar</a>}
        </nav>
        <span className="ac-badge">Authorized read-only records</span>
      </div>
    </header>
    <form className="ac-filters" onSubmit={apply} aria-label="Activity filters">
      <input type="hidden" name="year" value={filters.year} />
      <label>Schedule state<select name="tab" defaultValue={filters.tab}>
        {states.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label>Category<select name="category" defaultValue=""><option value="">All categories</option>
        {categories.map(category => <option key={category} value={category}>{category}</option>)}
      </select></label>
      <button className="ac-button" type="submit">Apply filters</button>
      <span className="ac-hint">{role === 'director' || role === 'admin' ? 'Director view excludes unpublished drafts.' : 'Campus view shows authorized records only.'}</span>
    </form>
    <div className="ac-table-wrap" tabIndex={0} role="region" aria-label="Activity records">
      <table><thead><tr><th scope="col">Activity title</th><th scope="col">Unit</th><th scope="col">Schedule range</th>
        <th scope="col">Workflow state</th><th scope="col">Attendance / evidence</th><th scope="col">Next action</th></tr></thead>
        <tbody>{items.length ? items.map(item => <tr key={item.id}>
          <th scope="row"><span className="ac-row-title">{item.title}</span>
            <span className="ac-row-meta">{item.campus || 'Campus not recorded'} · {item.department || item.category || 'Unit not recorded'}</span></th>
          <td>{item.department || item.category || 'Not recorded'}</td>
          <td>{item.date ? `${formatDate(item.date)}${item.end_date ? `–${formatDate(item.end_date)}` : ''}` : 'Not recorded'}</td>
          <td><span className={`ac-badge ac-badge--${item.status.toLowerCase().replace(/[^a-z]/g, '-')}`}>{item.status}</span></td>
          <td>Not recorded in this view</td>
          <td><a className="ac-action" href={item.detail_url}>Open record</a></td>
        </tr>) : <tr><td colSpan={6}>No activities match these filters.</td></tr>}</tbody>
      </table>
    </div>
  </div>;
}

function stateFromUrl() {
  const params = new URL(location.href).searchParams;
  const requestedTab = params.get('tab') || 'all';
  const detailTab = ['details', 'participants', 'attendance', 'documents', 'results'].includes(requestedTab);
  return { year: params.get('year') || root?.getAttribute('data-year') || String(new Date().getFullYear()),
    tab: detailTab ? 'all' : requestedTab, campus: params.get('campus') || '', category: params.get('category') || '',
    record: params.get('record') || '',
    detail: params.get('detail') || (requestedTab === 'details' ? 'summary' : detailTab ? requestedTab : 'summary'),
    detailPage: params.get('detail_page') || '1', compose: params.get('compose') || '',
    preview: params.get('preview') === '1', roster: params.get('roster') || 'psu' };
}

function CoordinatorActivitiesBoard({ payload, filters, apply, tabUrl, recordUrl }: {
  payload: Payload; filters: ReturnType<typeof stateFromUrl>;
  apply: (event: React.FormEvent<HTMLFormElement>) => void;
  tabUrl: (tab: string) => string;
  recordUrl: (id: number, detail?: string) => string;
}) {
  const items = payload.items || [];
  const categories = Array.from(new Set(items.map(item => item.category).filter(Boolean))) as string[];
  const quarter = Math.ceil((new Date().getMonth() + 1) / 3);
  const schedule = [['all', 'All schedule states'], ['upcoming', 'Upcoming'],
    ['ongoing', 'Ongoing'], ['past', 'Past'], ['cancelled', 'Cancelled']];
  const start = payload.start;
  return <div className="ac-board">
    <header className="ac-head">
      <div><p className="ac-eyebrow"><span>{payload.campus_id ? (payload.campuses.find(c => c.id === payload.campus_id)?.name || 'Campus') : 'All campuses'} · Q{quarter} {filters.year}</span></p>
        <h1>Activities</h1><p>What is scheduled, what has ended, and what needs completion.</p></div>
      <div className="ac-header-actions">
        <div className="ac-view-row">
          <nav className="ac-view" aria-label="Activity views">
            <a href={tabUrl('all')} aria-current="page">List</a>
            {payload.calendar_url && <a href={payload.calendar_url}>Calendar</a>}
          </nav>
          <details className="ac-prepare"><summary>Prepare activity</summary>
            {start?.proposals?.length ? <form className="ac-prepare-form" method="get">
              <label>Confirmed proposal<select name="compose" required defaultValue="">
                <option value="">Choose a proposal</option>
                {start.proposals.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
              </select></label>
              <button className="ac-button" type="submit">Start draft</button>
            </form> : <p>No confirmed proposals are available for your campus.</p>}
          </details>
        </div>
      </div>
    </header>
    <form className="ac-filters" onSubmit={apply} aria-label="Activity filters">
      <label>Schedule state<select name="tab" defaultValue={filters.tab}>
        {schedule.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label>Category<select name="category" defaultValue={filters.category}>
        <option value="">All categories</option>{categories.map(category => <option key={category} value={category}>{category}</option>)}
      </select></label>
      <button className="ac-button" type="submit">Apply</button>
      <span className="ac-hint">Simultaneous activities across campuses are shown independently.</span>
    </form>
    <div className="ac-table-wrap" tabIndex={0} role="region" aria-label="Activity records">
      <table><thead><tr><th scope="col">Activity title</th><th scope="col">Unit</th>
        <th scope="col">Schedule range</th><th scope="col">Workflow state</th>
        <th scope="col">Attendance / evidence</th><th scope="col">Next action</th></tr></thead>
        <tbody>{items.length ? items.map(item => {
          const summary = item.summary || { registered: 0, present: 0, uploaded: 0, gaps: 0, stage: item.status, next_action: 'Edit details' };
          return <tr key={item.id}>
            <th scope="row"><span className="ac-row-title">{item.title}</span>
              <span className="ac-row-meta">{item.campus || 'Campus'} · {item.department || item.category || 'Unit'}</span></th>
            <td>{item.department || item.category || 'Not recorded'}</td>
            <td>{item.date ? `${formatDate(item.date)}${item.end_date ? `–${formatDate(item.end_date)}` : ''}` : 'Not recorded'}</td>
            <td><span className={`ac-badge ac-badge--${String(summary.stage).toLowerCase().replace(/[^a-z]+/g, '-')}`}>{summary.stage}</span></td>
            <td>{summary.registered} registered{summary.present ? ` · ${summary.present} recorded present` : ''}{summary.uploaded ? ` · ${summary.uploaded} evidence file${summary.uploaded === 1 ? '' : 's'}` : ''}{summary.gaps ? ` · ${summary.gaps} outstanding` : ''}</td>
            <td><a className="ac-action" href={summary.next_action === 'Complete evidence'
              ? recordUrl(item.id, 'documents') : summary.next_action === 'View report'
                ? recordUrl(item.id, 'results') : item.detail_url}>{summary.next_action}</a></td>
          </tr>;
        }) : <tr><td colSpan={6}>No activities match these filters.</td></tr>}</tbody>
      </table>
    </div>
    <div className="ac-table-foot"><span>{items.length} records · campus scope</span>
      <span>Attendance is presence only; impact is not inferred.</span></div>
    <div className="ac-detail-placeholder" role="status">
      <span className="ac-placeholder-icon" aria-hidden="true">calendar_month</span>
      <h2>Select an activity to open its record</h2>
      <p>Details, participants, documents and results open in place without leaving the schedule.</p>
    </div>
  </div>;
}

function ActivitiesApp() {
  const filters = stateFromUrl();
  const [payload, setPayload] = useState<Payload | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState(true);
  useEffect(() => {
    if (!root) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]);
    async function load() {
      setBusy(true); setFailure(null);
      try {
        const sessionRes = await fetch(root!.dataset.sessionUrl!, { credentials: 'same-origin', signal,
          redirect: 'error', headers: { Accept: 'application/json' } });
        const session = await sessionRes.json().catch(() => ({}));
        if (!sessionRes.ok) throw { message: 'Your session ended. Sign in again to continue.', signIn: session.sign_in_url };
        const query = new URLSearchParams({ year: filters.year, tab: filters.tab, detail: filters.detail,
          detail_page: filters.detailPage });
        if (filters.campus) query.set('campus', filters.campus);
        if (filters.category) query.set('category', filters.category);
        if (filters.record) query.set('record', filters.record);
        if (filters.compose) query.set('compose', filters.compose);
        if (filters.roster === 'external') query.set('roster', 'external');
        const response = await fetch(`${root!.dataset.apiUrl}?${query}`, { credentials: 'same-origin', signal,
          redirect: 'error', headers: { Accept: 'application/json', 'X-CSRFToken': session.csrf_token } });
        const body = await response.json().catch(() => ({}));
        if (!response.ok) throw { message: body.error || 'Activities could not be loaded.', signIn: body.sign_in_url };
        setPayload(body as Payload);
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof DOMException && error.name === 'TimeoutError') setFailure({ message: 'Request took too long. Check connection and try again.' });
        else if (typeof error === 'object' && error && 'message' in error) setFailure(error as Failure);
        else setFailure({ message: 'Activities could not be loaded. Check connection and try again.' });
      } finally { if (!controller.signal.aborted) setBusy(false); }
    }
    void load(); return () => controller.abort();
  }, [filters.year, filters.tab, filters.campus, filters.category, filters.record, filters.detail, filters.detailPage, filters.compose, filters.roster]);

  function apply(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); const values = new FormData(event.currentTarget); const next = new URL(location.href);
    next.searchParams.set('year', String(values.get('year') || filters.year));
    const tab = values.get('tab');
    if (tab !== null) next.searchParams.set('tab', String(tab));
    const campus = values.get('campus');
    if (campus !== null) campus ? next.searchParams.set('campus', String(campus)) : next.searchParams.delete('campus');
    const category = values.get('category');
    if (category !== null) category ? next.searchParams.set('category', String(category)) : next.searchParams.delete('category');
    next.searchParams.delete('record'); next.searchParams.delete('detail'); next.searchParams.delete('detail_page');
    next.searchParams.set('view', 'react'); location.assign(next.toString());
  }
  function tabUrl(tab: string) { const next = new URL(location.href); next.searchParams.set('tab', tab); next.searchParams.set('view', 'react'); next.searchParams.delete('record'); next.searchParams.delete('detail'); next.searchParams.delete('detail_page'); return next.toString(); }
  function detailUrl(detail: string, page = 1) { const next = new URL(location.href); next.searchParams.set('detail', detail); next.searchParams.set('detail_page', String(page)); next.searchParams.set('view', 'react'); return next.toString(); }
  function recordUrl(id: number, detail?: string) {
    const next = new URL(location.href);
    next.searchParams.set('year', filters.year); next.searchParams.set('tab', 'all');
    next.searchParams.set('record', String(id)); next.searchParams.set('view', 'react');
    next.searchParams.delete('compose'); next.searchParams.delete('detail'); next.searchParams.delete('detail_page');
    if (detail) next.searchParams.set('detail', detail);
    return next.toString();
  }

  if (failure) return <section className="activities-error" role="alert"><h1>Activities unavailable</h1><p>{failure.message}</p>
    {failure.signIn && <a className="activities-button" href={failure.signIn}>Sign in again</a>}
    <button className="activities-button activities-button--quiet" onClick={() => location.reload()}>Try again</button></section>;

  if (payload?.start?.form) return <ActivityComposer data={payload.start.form} csrf={root?.dataset.csrfToken || ''} />;

  const role = root?.dataset.role || '';
  const tabs = [['all', 'All activities'], ['upcoming', 'Upcoming'], ['ongoing', 'Ongoing'], ['past', 'Past'], ['cancelled', 'Cancelled']];
  const selected = payload?.selected;
  if (selected && filters.detail === 'documents') {
    return <div className="activities-page evidence-page" aria-busy={busy}>
      <EvidenceScreen key={selected.id} selected={selected} csrf={root?.dataset.csrfToken || ''}
        role={role} detailUrl={detailUrl} backUrl={tabUrl('all')} />
    </div>;
  }
  const workflow = selected?.workflow;
  const steps = ['Preparation', 'Scheduled', 'Delivery', 'Reporting'];
  const currentStep = workflow?.stage.startsWith('Report') || workflow?.stage === 'Ready for Reporting'
    ? 'Reporting' : workflow?.stage;
  const nextAction = workflow && ({
    Preparation: 'Review the saved activity and its linked approval.',
    Scheduled: 'Review the schedule and open the activity record for registration details.',
    Delivery: role === 'coordinator' ? 'Open the activity record to manage attendance.' : 'Open the activity record to review delivery.',
    'Reporting Requirements': 'Review the remaining reporting requirements below.',
    'Ready for Reporting': 'Attendance and evidence are complete for reporting.',
    Cancelled: 'Open the activity record to review the cancellation.',
  } as Record<string, string>)[workflow.stage];
  if (!selected && !payload?.start?.form && payload) {
    if (role === 'director' || role === 'admin') {
      return <div className="activities-page" aria-busy={busy}>
        <DirectorActivitiesBoard payload={payload} filters={filters} apply={apply} tabUrl={tabUrl} />
      </div>;
    }
    if (role === 'coordinator') {
      return <div className="activities-page" aria-busy={busy}>
        <CoordinatorActivitiesBoard payload={payload} filters={filters} apply={apply} tabUrl={tabUrl} recordUrl={recordUrl} />
      </div>;
    }
  }
  return <div className="activities-page" aria-busy={busy}>
    <p className="activities-live" role="status" aria-live="polite">{busy ? 'Loading activities…' : `${payload?.items.length || 0} of ${payload?.total || 0} activities for ${filters.year}.`}</p>
    <header className="activities-header"><div><p className="activities-kicker">{role === 'coordinator' ? 'Campus workspace' : 'University workspace'} · {filters.year}</p>
      <h1>Activities</h1><p>Review preparation, delivery, attendance, and evidence for campus activities.</p></div>
      <form className="activities-filters" onSubmit={apply} aria-label="Activity filters">
        <label>Calendar year<input name="year" type="number" min="2000" max="9999" defaultValue={filters.year} /></label>
        {(role === 'director' || role === 'admin') && <label>Campus<select name="campus" defaultValue={filters.campus}>
          <option value="">All campuses</option>{payload?.campuses.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>}
        <button className="activities-button">Apply filters</button>
      </form>
    </header>
    <nav className="activities-tabs" aria-label="Activity Sections">
      {tabs.map(([key, label]) => <a key={key} href={tabUrl(key)} aria-current={filters.tab === key ? 'page' : undefined}>{label}</a>)}
      {payload?.calendar_url && <a className="activities-calendar" href={payload.calendar_url}>Calendar</a>}
    </nav>
    {payload?.start && <section className="activities-create" aria-label="Start activity preparation">
      {payload.start.saved_id && payload.start.proposals.some(row => row.id === payload.start?.saved_id) ?
        <a className="activities-button" href={`?compose=${payload.start.saved_id}`}>Resume posting draft</a> :
        payload.start.has_other_draft || payload.start.saved_id ?
          <a className="activities-button" href={payload.start.saved_drafts_url}>Open saved drafts</a> :
          <details><summary>Create activity from an approved proposal</summary>
            {payload.start.proposals.length ? <form className="activities-reference-form" method="get">
              <label>Confirmed proposal<select name="compose" required defaultValue="">
                <option value="">Choose a proposal</option>
                {payload.start.proposals.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
              </select></label>
              <button type="submit">Prepare activity</button>
            </form> : <p>No confirmed proposals are available for your campus.</p>}
          </details>}
    </section>}
    <div className="activities-grid">
      <section className="activities-list" aria-label="Activity records"><h2>Activity records</h2>
        {!busy && payload?.items.length === 0 && <p className="activities-empty">No activity records match this year and status.</p>}
        {payload?.truncated && <p className="activities-empty">Showing newest 250 records. Narrow year, status, or campus to find another activity.</p>}
        <ul>{payload?.items.map(item => <li key={item.id}><a href={`${location.pathname}?${new URLSearchParams({ year: filters.year, tab: filters.tab, view: 'react', ...(filters.campus ? { campus: filters.campus } : {}), record: String(item.id) })}`} aria-current={filters.record === String(item.id) ? 'true' : undefined}>
          <span className="activities-row-title">{item.title}</span><span>{item.date ? formatDate(item.date) : 'Date not recorded'} · {item.status}</span>
          {item.campus && <span>{item.campus}</span>}</a></li>)}</ul>
      </section>
      <section className="activities-detail" aria-label="Selected activity">
        {selected ? <>{root?.dataset.calendarReturn && <a href={root.dataset.calendarReturn}>Back to selected calendar day</a>}
          <p className="activities-kicker">{workflow?.reference || `Activity #${selected.id}`}</p><h2>{selected.title}</h2>
          <nav className="activities-detail-tabs" aria-label="Selected activity views">
            {(['summary', 'participants', 'attendance', 'documents', 'results'] as const).map(view =>
              <a key={view} href={detailUrl(view)} aria-current={filters.detail === view ? 'page' : undefined}>
                {view === 'summary' ? 'Details' : view === 'participants' ? 'Participants' : view === 'attendance' ? 'Attendance' : view === 'documents' ? 'Documents' : 'Results'}
              </a>)}
          </nav>
          {filters.detail !== 'summary' && <ActivityDetail selected={selected} detail={filters.detail}
            page={Number(filters.detailPage)} csrf={root?.dataset.csrfToken || ''} />}
          {filters.detail === 'summary' && <>
          {filters.preview && workflow?.preview_url && (() => {
            const back = new URL(location.href);
            back.searchParams.delete('preview');
            return <section className="activities-subview" aria-label="Public posting preview">
              <h3>Public posting preview</h3>
              <p>This is what volunteers will see after publication. Internal proposal and approval references stay hidden.</p>
              <dl><div><dt>Title</dt><dd>{selected.title}</dd></div>
                <div><dt>Schedule</dt><dd>{selected.date ? formatDateTime(selected.date) : 'Not recorded'}{selected.end_date ? ` – ${formatDateTime(selected.end_date)}` : ''}</dd></div>
                <div><dt>Location</dt><dd>{selected.location || 'Not recorded'}</dd></div>
                <div><dt>Volunteer slots</dt><dd>{selected.slots}</dd></div>
                {selected.category && <div><dt>Category</dt><dd>{selected.category}</dd></div>}</dl>
              <p>{selected.description}</p>
              <a className="activities-button activities-button--quiet" href={back.toString()}>Back to draft</a>
            </section>;
          })()}
          {workflow && workflow.stage !== 'Cancelled' &&
            <ol className="activities-progress" aria-label="Activity Workflow">
              {steps.map(step => <li key={step} aria-current={step === currentStep ? 'step' : undefined}>{step}</li>)}
            </ol>}
          <p>{selected.description}</p>
          <dl><div><dt>Status</dt><dd>{selected.status}</dd></div><div><dt>Schedule</dt><dd>{selected.date ? formatDateTime(selected.date) : 'Not recorded'}{selected.end_date ? ` – ${formatDateTime(selected.end_date)}` : ''}</dd></div>
            <div><dt>Location</dt><dd>{selected.location || 'Not recorded'}</dd></div><div><dt>Volunteer slots</dt><dd>{selected.slots}</dd></div>
            {selected.category && <div><dt>Category</dt><dd>{selected.category}</dd></div>}{selected.department && <div><dt>Department</dt><dd>{selected.department}</dd></div>}{selected.campus && <div><dt>Campus</dt><dd>{selected.campus}</dd></div>}</dl>
          {workflow && <div className="activities-next">
            <h3>Do Now</h3>
            <p>{nextAction}</p>
            {workflow.requirements.length > 0 && <><h4>Required Before Continuing</h4>
              <ul>{workflow.requirements.map(requirement => <li key={requirement}>{requirement}</li>)}</ul></>}
            {workflow.publish_blockers.length > 0 && <><h4>Publish blocked</h4>
              <ul>{workflow.publish_blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul></>}
            {workflow.attendance_missing > 0 && <p><a href={detailUrl('attendance')}>Record activity attendance</a></p>}
            {workflow.evidence_missing_count > 0 && <p><a href={detailUrl('documents')}>Review activity documents</a></p>}
          </div>}
          {workflow?.preparation && <ActivityPreparation data={workflow.preparation} csrf={root?.dataset.csrfToken || ''} />}
          {workflow?.edit && <ActivityEdit data={workflow.edit} csrf={root?.dataset.csrfToken || ''} />}
          {workflow?.cancel_url && <details className="activities-subview"><summary>Cancel activity</summary>
            <form className="activities-reference-form" method="post" action={workflow.cancel_url}
              onSubmit={event => { if (!window.confirm('Cancel this activity and notify registered volunteers?')) event.preventDefault(); }}>
              <input type="hidden" name="csrf_token" value={root?.dataset.csrfToken || ''} />
              <label>Cancellation reason<textarea name="reason" required minLength={3} maxLength={2000} rows={3} /></label>
              <button type="submit">Cancel activity</button>
            </form>
          </details>}
          {workflow?.preview_url && !filters.preview && <p><a href={workflow.preview_url}>Review publication preview</a></p>}
          {workflow?.publish_url && root?.dataset.csrfToken && <form className="activities-publish-form"
            method="post" action={workflow.publish_url}>
            <input type="hidden" name="csrf_token" value={root.dataset.csrfToken} />
            <button className="activities-button" type="submit" onClick={event => {
              if (!window.confirm('Publish this approved activity to the campus workspace?')) event.preventDefault();
            }}>Publish Activity</button>
          </form>}
          </>}
        </> : <><h2>Choose an activity</h2><p>Select a row to review its summary and workflow.</p></>}
      </section>
    </div>
  </div>;
}

function ActivityEdit({ data, csrf }: { data: EditableActivity; csrf: string }) {
  const opened = new URLSearchParams(location.search).get('edit') === '1';
  function options(name: string, label: string, choices: Choice[], current: string[]) {
    return choices.length > 0 && <fieldset><legend>{label}</legend>{choices.map(choice =>
      <label key={choice.key}><input type="checkbox" name={name} value={choice.key}
        defaultChecked={current.includes(choice.key)} /> {choice.label}</label>)}</fieldset>;
  }
  return <details className="activities-subview" open={opened}><summary>Edit scheduled activity</summary>
    <ActionForm action={data.action} csrf={csrf} label="Save activity changes" className="activities-reference-form">
      <input type="hidden" name="aop_goals_present" value="1" />
      <label>Activity title<input name="title" required maxLength={200} defaultValue={data.title} /></label>
      <label>Public activity description<textarea name="description" rows={4} required maxLength={10000} defaultValue={data.description} /></label>
      <label>Start (Philippine time)<input name="date" type="datetime-local" required defaultValue={data.date.slice(0, 16)} /></label>
      <label>End (Philippine time)<input name="end_date" type="datetime-local" required defaultValue={data.end_date?.slice(0, 16)} /></label>
      <label>Location<input name="location" defaultValue={data.location || ''} /></label>
      <label>Conducting department<select name="conducting_department" defaultValue={data.department || ''}>
        <option value="">No department selected</option>{data.departments.map(row => <option key={row}>{row}</option>)}
      </select></label>
      <label>Category<select name="category" defaultValue={data.category || ''} required>
        <option value="">Choose a category</option>{data.categories.map(row => <option key={row}>{row}</option>)}
      </select></label>
      <label>Volunteer slots<input name="slots" type="number" required min={1} max={data.max_slots} defaultValue={data.slots} /></label>
      <label>Total participant target<input name="target_participants" type="number" min={1} defaultValue={data.target ?? ''} /></label>
      <label>Expected partner participants<input name="expected_partner_participants" type="number" min={0} defaultValue={data.partner_target ?? ''} /></label>
      <label>Withdrawal closes (days before start)<input name="cancellation_days" type="number" min={0} max={365} required defaultValue={data.withdrawal_days} /></label>
      <label>Replace activity cover<input type="file" name="cover_image" accept=".jpg,.jpeg,.png,.webp" /></label>
      {data.cover && <p>Current cover: {data.cover}</p>}
      {options('sdg_ids', 'Sustainable Development Goals', data.sdgs, data.selected_sdgs)}
      {options('required_skills', 'Required skills', data.skills, data.selected_skills)}
      {options('aop_goal_ids', 'AOP goals', data.goals, data.selected_goals)}
    </ActionForm>
  </details>;
}

function ActivityComposer({ data, csrf }: { data: Compose; csrf: string }) {
  const [partnership, setPartnership] = useState(data.partnership.partnership_status || '');
  const [agency, setAgency] = useState(data.partnership.agency_id || '');
  const value = (name: string) => data.values[name]?.[0] || '';
  const participating = partnership && partnership !== 'none';
  function checkboxGroup(name: string, title: string, options: Option[], checked = data.values[name] || []) {
    return options.length > 0 && <fieldset><legend>{title}</legend>{options.map(option =>
      <label key={option.id}><input type="checkbox" name={name} value={option.id}
        defaultChecked={checked.includes(String(option.id))} /> {option.label}</label>)}</fieldset>;
  }
  return <div className="activities-page">
    <a href={location.pathname}>Back to Activities</a>
    <header className="activities-header"><div><h1>Prepare activity</h1>
      <p><span translate="no">{data.proposal_reference}</span> · Version {data.proposal_version} · {data.unit}</p></div></header>
    <section className="activities-detail">
      <ActionForm action={data.action} csrf={csrf} label="Save and review activity" className="activities-reference-form">
        <input type="hidden" name="proposal_id" value={data.proposal_id} />
        <input type="hidden" name="aop_goals_present" value="1" />
        <input type="hidden" name="pr.present.additional_agency_ids" value="1" />
        <h2>Activity details</h2>
        <label>Activity title<input name="title" required maxLength={200} defaultValue={value('title') || data.proposal_title} /></label>
        <label>Public activity description<textarea name="description" rows={4} maxLength={10000} required defaultValue={value('description')} /></label>
        <label>Start (Philippine time)<input name="date" type="datetime-local" required defaultValue={value('date')} /></label>
        <label>End (Philippine time)<input name="end_date" type="datetime-local" required defaultValue={value('end_date')} /></label>
        <label>Location<input name="location" defaultValue={value('location')} /></label>
        <label>Conducting department<select name="conducting_department" defaultValue={
          value('conducting_department') || (data.departments.includes(data.unit) ? data.unit : '')}>
          <option value="">No department selected</option>
          {data.departments.map(item => <option key={item}>{item}</option>)}
        </select></label>
        <label>Category<select name="category" required defaultValue={value('category')}>
          <option value="">Choose a category</option>
          {data.categories.map(category => <option key={category}>{category}</option>)}
        </select></label>
        <label>Activity cover image<input name="cover_image" type="file" accept=".jpg,.jpeg,.png,.webp" /></label>
        {data.cover && <p>Saved cover: {data.cover}</p>}
        {checkboxGroup('sdg_ids', 'Sustainable Development Goals', data.sdgs)}
        {checkboxGroup('required_skills', 'Required skills', data.skills)}
        {checkboxGroup('aop_goal_ids', 'AOP goals with a campus commitment', data.goals)}
        <h2>Registration settings</h2>
        <label>Volunteer slots<input name="slots" type="number" min={1} max={data.max_slots} required defaultValue={value('slots')} /></label>
        <label>Total participant target<input name="target_participants" type="number" min={1} defaultValue={value('target_participants')} /></label>
        <label>Withdrawal closes (days before start)<input name="cancellation_days" type="number" min={0} max={365} required defaultValue={value('cancellation_days') || '2'} /></label>
        <label>Participant type<select name="participant_type" defaultValue={value('participant_type')}>
          <option value="">Choose a type</option>{['Volunteer', 'Mixed', 'External'].map(item => <option key={item}>{item}</option>)}
        </select></label>
        {data.departments.length > 0 &&
          <fieldset><legend>Notify audience departments</legend>{data.departments.map(item =>
            <label key={item}><input name="departments" type="checkbox" value={item} defaultChecked={data.values.departments?.includes(item)} /> {item}</label>)}</fieldset>}
        <h2>Partners and agreements</h2>
        <label>Partnership status<select name="pr.partnership_status" required value={partnership}
          onChange={event => { setPartnership(event.target.value); if (event.target.value === 'none') setAgency(''); }}>
          <option value="">Choose a status</option><option value="none">No external partner</option>
          <option value="existing">Existing MOA</option><option value="renewal">For renewal</option><option value="new">New partnership</option>
        </select></label>
        {participating ? <>
          <label>Primary agency<select name="pr.agency_id" required value={agency} onChange={event => setAgency(event.target.value)}>
            <option value="">Choose an agency</option>{data.agencies.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select></label>
          {checkboxGroup('pr.additional_agency_ids', 'Additional partners', data.agencies.filter(item => String(item.id) !== agency),
            data.partnership.additional_agency_ids)}
          <label>Signed MOA<select name="agreement_id" key={agency} required={partnership === 'existing'} defaultValue={String(data.partnership.agency_id) === agency ? value('agreement_id') : ''}>
            <option value="">No agreement selected</option>
            {data.agreements.filter(item => String(item.agency_id) === agency).map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select></label>
          <label>Expected partner participants<input name="expected_partner_participants" type="number" min={0} defaultValue={value('expected_partner_participants')} /></label>
          <label>Draft partnership agreement<input name="partnership_document" type="file" accept=".pdf,.docx" /></label>
        </> : <><input type="hidden" name="pr.agency_id" value="" /><input type="hidden" name="agreement_id" value="" />
          <input type="hidden" name="expected_partner_participants" value="" /></>}
        {data.capture_checks.map(key => <label key={key}><input type="checkbox" name="capture_confirmed" value={key} required />
          I checked {key.replaceAll('_', ' ')} against the approved proposal.</label>)}
        <label><input type="checkbox" name="proposal_reviewed" value="yes" required /> I checked the posting details against the approved proposal.</label>
        <button type="submit" name="save_draft" value="yes" formNoValidate>Save incomplete draft</button>
      </ActionForm>
    </section>
  </div>;
}

function ActivityPreparation({ data, csrf }: { data: Preparation; csrf: string }) {
  return <>
    <section className="activities-subview">
      <h3>Confirmed proposal</h3>
      <dl>
        <div><dt>Proposal</dt><dd>{data.proposal ? `${data.proposal} · Version ${data.proposal_version}` : 'Not recorded'}</dd></div>
        <div><dt>Campus</dt><dd>{data.campus || 'Not recorded'}</dd></div>
        <div><dt>Implementing unit</dt><dd>{data.unit || 'Not recorded'}</dd></div>
        <div><dt>Annual cycle</dt><dd>{data.annual_cycle || 'Not recorded'}</dd></div>
        <div><dt>Planning alignment</dt><dd>{data.planning_alignment || 'Not recorded'}</dd></div>
      </dl>
    </section>
    {(data.external_agency || data.save_url) && <section className="activities-subview">
      <h3>External agency requirements</h3>
      {data.external_agency && <dl>
        <div><dt>Report due</dt><dd>{data.due_date ? formatDate(data.due_date) : 'Reporting deadline not configured'}</dd></div>
        <div><dt>University calendar</dt><dd>{data.calendar_reference ||
          (data.calendar_configured ? 'Calendar reference not recorded' : 'University calendar not configured')}</dd></div>
        <div><dt>Participant clearances</dt><dd>{data.clearances.join(', ') || 'None recorded'}</dd></div>
      </dl>}
      {data.save_url && <details><summary>Edit clearance and approval references</summary>
        <form className="activities-reference-form" method="post" action={data.save_url} autoComplete="off">
          <input type="hidden" name="csrf_token" value={csrf} />
          <label><input type="checkbox" name="is_external_agency" value="1" defaultChecked={data.external_agency} /> Involves an external agency</label>
          <label>Presidential approval reference<input name="presidential_approval_reference" maxLength={120} defaultValue={data.approval_reference || ''} /></label>
          <label>Presidential approval date<input name="presidential_approval_date" type="date" defaultValue={data.approval_date || ''} /></label>
          <label>Endorsement reference<input name="endorsement_reference" maxLength={120} defaultValue={data.endorsement || ''} /></label>
          <label>Report timing note<textarea name="report_deadline_note" rows={2} maxLength={2000} defaultValue={data.deadline_note || ''} /></label>
          <label>Participant clearance references (one per line)<textarea name="participant_clearance" rows={3} maxLength={2000} defaultValue={data.clearances.join('\n')} /></label>
          <button type="submit" className="activities-button">Save references</button>
        </form>
      </details>}
    </section>}
  </>;
}

const EVIDENCE_KINDS: Array<[string, string]> = [
  ['post_evaluation', 'Form 2 — Post-activity evaluation'],
  ['impact_analysis', 'Form 3 — Impact analysis'],
  ['terminal_report', 'Form 4 — Extension terminal report'],
  ['client_survey', 'Client survey'],
  ['proposal', 'Proposal'],
  ['report', 'Supporting evidence'],
];
function evidenceLabel(kind: string) {
  const known = EVIDENCE_KINDS.find(([key]) => key === kind);
  return known ? known[1] : kind.replace(/_/g, ' ').replace(/\b\w/g, letter => letter.toUpperCase());
}

function EvidenceScreen({ selected, csrf, role, detailUrl, backUrl }: {
  selected: Selected; csrf: string; role: string;
  detailUrl: (detail: string) => string; backUrl: string;
}) {
  const data = selected.detail_data;
  const [tab, setTab] = useState<'movs' | 'attendance' | 'participants' | 'details'>('movs');
  const [docId, setDocId] = useState<number | null>(null);
  const [query, setQuery] = useState('');
  if (!data) return <p className="activities-empty" role="status">Loading activity details…</p>;

  const canEdit = role === 'coordinator';
  const workflow = selected.workflow;
  const summary = data.attendance_summary;
  const docs = data.documents || [];
  const gaps = data.evidence_gaps || [];
  const attendanceGaps = data.attendance_gaps || 0;
  const requirements = workflow?.requirements || [];
  const results = data.results || [];
  const meta = data.details;
  const doc = docs.find(row => row.id === docId) || docs[0] || null;
  const ended = Boolean(selected.end_date && new Date(selected.end_date) <= new Date());
  const ready = !gaps.length && !attendanceGaps && !requirements.length;
  const stageLabel = workflow?.stage === 'Cancelled' ? 'Cancelled'
    : ended && !ready ? 'Ended — Incomplete Evidence' : workflow?.stage || selected.status;

  const lifecycle = [
    { label: 'Preparation', ok: Boolean(workflow?.reference), note: workflow?.reference || 'No linked proposal reference' },
    { label: 'Published', ok: selected.status === 'approved', note: selected.status },
    { label: 'Participation & Attendance', ok: attendanceGaps === 0,
      note: attendanceGaps ? `${attendanceGaps} outcome${attendanceGaps === 1 ? '' : 's'} not recorded`
        : `${summary?.present || 0} recorded present` },
    { label: 'Evidence & Results', ok: gaps.length === 0,
      note: gaps[0] || 'All required evidence recorded' },
    { label: 'Report Ready (Calculated)', ok: ready, note: ready ? 'Ready for reporting' : 'Blocked' },
  ];

  const movRows = [
    ...docs.map(row => ({ key: `doc-${row.id}`, title: evidenceLabel(row.category),
      subtitle: `${row.filename} · ${row.uploaded_at ? formatDate(row.uploaded_at) : 'Date not recorded'}`,
      status: row.unavailable ? 'File unavailable' : 'Uploaded', tone: row.unavailable ? 'warn' : 'ok',
      select: row.id })),
    ...(data.evidence_decisions || []).map(row => ({ key: `decision-${row.kind}`,
      title: evidenceLabel(row.kind),
      subtitle: row.status === 'not_applicable' ? (row.reason || 'Marked not applicable by the campus coordinator.')
        : row.document ? `Required · ${String((row.document as { name?: string } | null)?.name || 'document attached')}`
          : 'Required · No document recorded',
      status: row.status === 'not_applicable' ? 'Not Applicable' : 'Required',
      tone: row.status === 'not_applicable' ? 'neutral' : 'warn', select: null })),
    ...gaps.map((gap, index) => ({ key: `gap-${index}`, title: 'Outstanding requirement', subtitle: gap,
      status: 'Not Uploaded', tone: 'warn', select: null })),
  ];

  const roster = (data.roster || []).filter(row =>
    !query || row.name.toLowerCase().includes(query.toLowerCase()));
  const tabs: Array<['movs' | 'attendance' | 'participants' | 'details', string]> = [
    ['movs', 'Means of Verification (MOVs)'],
    ['attendance', `Attendance (${summary?.present || 0})`],
    ['participants', `Participants (${summary?.registered || 0})`],
    ['details', 'Details'],
  ];

  return <div className="evidence-screen">
    <header className="ev-head">
      <div className="ev-head-top">
        <a href={backUrl}>← Back to Activities</a>
        <span className="ev-ref">{workflow?.reference || `Activity #${selected.id}`}</span>
        <span className={`ev-badge ev-badge--${stageLabel === 'Ready for Reporting' ? 'ready'
          : stageLabel === 'Cancelled' ? 'cancelled' : 'warn'}`}>{stageLabel}</span>
      </div>
      <h2>{selected.title}</h2>
      <p>{meta?.campus || 'Campus'} · {meta?.department || selected.category || 'Unit'} · {selected.date
        ? formatDateTime(selected.date) : 'Schedule not recorded'}{selected.end_date
        ? ` – ${formatDateTime(selected.end_date)}` : ''}</p>
    </header>

    <nav className="ev-lifecycle" aria-label="Activity Lifecycle Progress"><ol>
      {lifecycle.map((step, index) => <li key={step.label} className={step.ok ? 'is-ok'
        : index === 4 ? 'is-blocked' : 'is-warn'}>
        <span aria-hidden="true">{step.ok ? '✓' : index === 4 ? '○' : '!'}</span>
        <div><p>{step.label}</p><span>{step.note}</span></div>
      </li>)}
    </ol></nav>

    <div className="ev-layout">
      <section className="ev-main" aria-label="Delivery Sections">
        <nav className="ev-tabs" role="tablist" aria-label="Delivery Sections">
          {tabs.map(([key, label]) => <button key={key} type="button" role="tab"
            aria-selected={tab === key} className={tab === key ? 'is-active' : ''}
            onClick={() => setTab(key)}>{label}</button>)}
        </nav>

        {tab === 'movs' && <div className="ev-panel">
          <div className="ev-mov-list">
            {movRows.length ? movRows.map(row => <div key={row.key}
              className={`ev-mov-row ev-mov-row--${row.tone}`}>
              <div><p>{row.title}</p><span>{row.subtitle}</span></div>
              {row.select !== null ? <button type="button" className="ev-small-button"
                onClick={() => setDocId(row.select)}>Inspect Document</button>
                : <span className="ev-tag">{row.status}</span>}
            </div>) : <p className="ev-empty">No evidence requirements or documents are recorded for this activity.</p>}
          </div>

          <div className="ev-preview">
            <div className="ev-preview-head">
              <div><div className="ev-preview-labels">
                <span className="ev-file-name">{doc ? doc.filename : 'No file uploaded'}</span>
                {doc && <span className="ev-tag">{evidenceLabel(doc.category)}</span>}
              </div>
                <p>{doc ? `${doc.uploaded_at ? formatDate(doc.uploaded_at) : 'Date not recorded'}`
                  : 'Not uploaded yet.'}</p></div>
              {doc?.download_url && <a className="ev-small-button" href={doc.download_url}>Download</a>}
            </div>
            {doc && !doc.unavailable ? <div className="ev-preview-body">
              <p className="ev-preview-kicker">Recorded evidence · {evidenceLabel(doc.category)}</p>
              <h3>{selected.title}</h3>
              <p>{meta?.campus || 'Campus'} · {meta?.department || 'Unit'} · {selected.date ? formatDate(selected.date) : 'Date not recorded'}</p>
              <p>The file is held in private storage. Download it to review the full document; opening it does not record verification.</p>
            </div> : <div className="ev-preview-state">
              <span aria-hidden="true">{doc ? 'description' : 'upload_file'}</span>
              <p>{doc ? 'In-Browser Preview Unavailable for This File' : 'No Document Uploaded for Selected Requirement'}</p>
              <span>{doc ? 'This file cannot be rendered inline. Download it to review it.'
                : 'Upload the required means of verification before reporting.'}</span>
            </div>}
          </div>

          {docs.length > 1 && <details className="ev-versions"><summary>Previous versions ({docs.length - 1})</summary>
            {docs.slice(1).map(row => <div key={row.id}><span>{row.filename}</span>
              <time>{row.uploaded_at ? formatDate(row.uploaded_at) : 'Date not recorded'}</time></div>)}
          </details>}

          <div className="ev-results"><h3>Structured results</h3>
            {results.length ? <dl>{results.map((row, index) => <div key={`${row.reference}-${row.version}-${index}`}>
              <dt>{row.reference} v{row.version} · {row.status}</dt>
              <dd>{row.category} · {row.conducted ? 'Conducted' : 'Not conducted'} · {row.participated ? 'Participation recorded' : 'No participation recorded'} · Beneficiaries: {row.beneficiary_encounters ?? 'Not recorded'}</dd>
              <dd><a href={row.url}>Open report version</a></dd>
            </div>)}</dl> : <p>No report results include this activity yet.</p>}
            <p>Recorded presence is physical attendance only; impact, satisfaction and service hours are not inferred from it.</p>
          </div>

          {data.upload_url && <details id="ev-upload" className="ev-upload"><summary>Upload evidence</summary>
            <ActionForm action={data.upload_url} csrf={csrf} label="Upload evidence" className="ev-form">
              <label>Requirement<select name="category" defaultValue="report">
                {EVIDENCE_KINDS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select></label>
              <label>Evidence file<input name="file" type="file" required
                accept=".jpg,.jpeg,.png,.webp,.pdf,.docx" /></label>
              <p>JPEG, PNG, WebP, PDF, or DOCX{data.max_upload_bytes
                ? ` up to ${data.max_upload_bytes / 1048576} MB` : ''}.</p>
            </ActionForm>
          </details>}
          <DetailPager detail="documents" page={data.page || 1} pages={data.pages || 1} />
        </div>}

        {tab === 'attendance' && <div className="ev-panel ev-table-panel">
          <div className="ev-panel-head">
            <input type="search" aria-label="Search attendance" placeholder="Search participant name..."
              value={query} onChange={event => setQuery(event.target.value)} />
            <p>Attendance records physical presence only. Open the attendance view to record or review it.</p>
          </div>
          {roster.length ? <table><thead><tr><th scope="col">Participant</th>
            <th scope="col">Account Type</th><th scope="col">Presence</th></tr></thead><tbody>
            {roster.map(row => <tr key={row.id}><th scope="row">{row.name}</th><td>{row.kind}</td>
              <td><span className={`ev-tag ev-tag--${row.attendance_status === 'present' ? 'ok' : 'warn'}`}>
                {row.attendance_status ? row.attendance_status.replace('_', ' ').replace(/\b\w/g, c => c.toUpperCase())
                  : 'Not recorded'}{row.attendance_default ? ' (system default)' : ''}</span></td></tr>)}
          </tbody></table> : <p className="ev-empty">No registered participants match this search.</p>}
          <p><a href={detailUrl('attendance')}>Open attendance view</a></p>
        </div>}

        {tab === 'participants' && <div className="ev-panel"><dl className="ev-summary">
          <div><dt>Advance registrations</dt><dd>{summary?.registered || 0}</dd></div>
          <div><dt>PSU accounts</dt><dd>{(summary?.registered || 0) - (summary?.external || 0)}</dd></div>
          <div><dt>External participants</dt><dd>{summary?.external || 0}</dd></div>
          <div><dt>Recorded present</dt><dd>{summary?.present || 0}</dd></div>
        </dl>
          {roster.length ? <ul className="ev-roster">{roster.map(row => <li key={row.id}>
            <span>{row.name}<small>{row.kind} · {row.registration_status}</small></span>
            <span>{row.attendance_status || 'Not recorded'}</span></li>)}</ul>
            : <p className="ev-empty">No registered participants.</p>}
        </div>}

        {tab === 'details' && <div className="ev-panel"><dl className="ev-details">
          <div><dt>Venue</dt><dd>{meta?.location || 'Not recorded'}</dd></div>
          <div><dt>Implementing unit</dt><dd>{meta?.department || selected.category || 'Not recorded'}</dd></div>
          <div><dt>Campus</dt><dd>{meta?.campus || 'Not recorded'}</dd></div>
          <div><dt>Proposal</dt><dd>{meta?.reference || 'Not recorded'}</dd></div>
          <div><dt>Approval reference</dt><dd>{meta?.approval_reference || 'Not recorded'}</dd></div>
        </dl>
          <h3>Announcements</h3>
          {canEdit && data.announcement_url && <details className="ev-upload"><summary>Compose announcement</summary>
            <ActionForm action={data.announcement_url} csrf={csrf} label="Publish announcement"
              confirm="Publish this announcement to pending and confirmed PSU volunteers?" className="ev-form">
              <label>Announcement type<select name="announcement_type" defaultValue="" required>
                <option value="">Choose a type</option>
                {Object.entries(data.announcement_types || {}).map(([value, label]) =>
                  <option key={value} value={value}>{label}</option>)}
              </select></label>
              <label>Message<textarea name="message" maxLength={1000} rows={5} required /></label>
            </ActionForm>
          </details>}
          {(data.announcements || []).length ? <ul className="ev-roster">
            {(data.announcements || []).map(row => <li key={row.id}><span>{row.kind}<small>{row.message}</small></span>
              <time>{row.created_at ? formatDate(row.created_at) : 'Date not recorded'}</time></li>)}
          </ul> : <p className="ev-empty">No announcements recorded.</p>}
        </div>}
      </section>

      <aside className="ev-aside" aria-label="Report Readiness Action Panel">
        <div className="ev-card ev-do-now"><p>Do Now</p>
          <p>{ready ? 'All attendance and evidence requirements are recorded. The activity is ready for reporting.'
            : (requirements[0] || gaps[0] || (attendanceGaps ? `${attendanceGaps} attendance outcome(s) are not recorded.` : 'Review the outstanding requirements.'))}</p>
        </div>
        <div className={`ev-card ${ready ? 'ev-card--ok' : 'ev-card--warn'}`}>
          <p>Required Before Continuing</p>
          <p>{ready ? 'No outstanding requirements.' : (requirements.length
            ? requirements.join(' ') : [...gaps, ...(attendanceGaps ? [`${attendanceGaps} attendance outcome(s) not recorded.`] : [])].join(' '))}</p>
        </div>
        <div className="ev-card ev-verification"><div className="ev-verification-head">
          <span>Requirement Being Verified</span>
          <span className={`ev-tag ev-tag--${doc ? 'ok' : 'warn'}`}>{doc ? 'Uploaded' : 'Not Uploaded'}</span>
        </div>
          <p>{doc ? evidenceLabel(doc.category) : gaps[0] || 'Means of Verification'}</p>
          <p>{doc ? `${doc.filename} · ${doc.uploaded_at ? formatDate(doc.uploaded_at) : 'Date not recorded'}`
            : 'No document recorded for this requirement.'}</p>
          <p>Opening a document does not verify it. Form applicability and institutional approval are recorded in the quarterly report workflow.</p>
          <div className="ev-verification-actions">
            {canEdit && data.upload_url && <a href="#ev-upload" onClick={() => setTab('movs')}>Upload evidence</a>}
            {canEdit && <a href={detailUrl('attendance')}>Review attendance</a>}
            {results.length > 0 && <a href={detailUrl('results')}>Open reported results</a>}
          </div>
        </div>
        <div className="ev-next"><span>Next:</span> Readiness is recalculated after saving based on all applicable attendance and Means of Verification requirements.</div>
      </aside>
    </div>
  </div>;
}

function ActivityDetail({ selected, detail, page, csrf }: { selected: Selected; detail: string; page: number; csrf: string }) {
  const data = selected.detail_data;
  if (!data) return <p className="activities-empty" role="status">Loading activity details…</p>;
  const attendance = detail === 'attendance';
  function rosterUrl(kind: string) {
    const next = new URL(location.href);
    next.searchParams.set('roster', kind);
    next.searchParams.delete('detail_page');
    return next.toString();
  }
  if (detail === 'participants' || detail === 'attendance') return <section className="activities-subview">
    <h3>{attendance ? 'Attendance' : 'Participants'}</h3>
    {data.summary && <dl>
      <div><dt>Advance registrations</dt><dd>{data.summary.registered}</dd></div>
      <div><dt>External participants</dt><dd>{data.summary.external}</dd></div>
      <div><dt>Recorded present</dt><dd>{data.summary.present}</dd></div>
    </dl>}
    {data.aggregate_only ? <p>Participant totals for this activity.</p> : <>
    {data.external_form && <ExternalRegistration data={data.external_form} csrf={csrf} />}
    {attendance && <nav className="activities-detail-tabs" aria-label="Attendance rosters">
      <a href={rosterUrl('psu')} aria-current={!data.external_attendance ? 'page' : undefined}>PSU volunteers</a>
      <a href={rosterUrl('external')} aria-current={data.external_attendance ? 'page' : undefined}>External participants</a>
    </nav>}
    <p>{data.total || 0} roster entries · page {data.page || page} of {data.pages || 1}.</p>
    {attendance && !data.can_edit && <p className="activities-empty">Attendance is read-only outside the activity window.</p>}
    {data.registrations?.length ? attendance ? <form method="post" action={data.submit_url}>
      <input type="hidden" name="csrf_token" value={csrf} /><input type="hidden" name="event_id" value={selected.id} />
      {data.external_attendance && <><input type="hidden" name="action" value="attendance" />
        <input type="hidden" name="workspace_view" value="1" /></>}
      <div className="activities-table-wrap" role="region" aria-label="Attendance roster" tabIndex={0}><table>
        <thead><tr><th scope="col">Participant</th><th scope="col">Registration</th><th scope="col">Attendance</th></tr></thead>
        <tbody>{data.registrations.map(row => <tr key={row.id}>
          <th scope="row"><input type="hidden" name="registration_id" value={row.id} />{row.name}<span className="activities-subtext">{row.email || row.kind}</span></th>
          <td>{row.registration_status}</td><td><label className="activities-sr-only" htmlFor={`attendance-${row.id}`}>Attendance for {row.name}</label>
            <select id={`attendance-${row.id}`} name="status" defaultValue={row.attendance_status} disabled={!data.can_edit}>
              <option value="">Not marked</option><option value="present">Present</option><option value="absent">Absent</option>
              {row.attendance_status === 'excused' && <option value="excused">Excused</option>}
            </select>{row.attendance_default && <span className="activities-subtext">System default</span>}</td></tr>)}</tbody>
      </table></div>
      {data.can_edit && <button className="activities-button" type="submit">Save attendance</button>}
    </form> : <div className="activities-table-wrap" role="region" aria-label="Activity participants" tabIndex={0}><table>
      <thead><tr><th scope="col">Participant</th><th scope="col">Type</th><th scope="col">Registration</th><th scope="col">Attendance</th></tr></thead>
      <tbody>{data.registrations.map(row => <tr key={row.id}><th scope="row">{row.name}<span className="activities-subtext">{row.email || ''}</span></th>
        <td>{row.kind}</td><td>{row.registration_status}</td><td>{row.attendance_status || 'Not marked'}{row.attendance_default ? ' (System default)' : ''}</td></tr>)}</tbody>
    </table></div> : <p className="activities-empty">No registered participants.</p>}
    <DetailPager detail={detail} page={data.page || page} pages={data.pages || 1} />
    </>}
  </section>;
  if (detail === 'results') return <section className="activities-subview"><h3>Reported results</h3>
    {data.results?.length ? <ul className="activities-record-list">{data.results.map((row, index) =>
      <li key={`${row.reference}-${row.version}-${index}`}><span><strong>{row.reference} v{row.version} · {row.status}</strong>
        <span>{row.category} · {row.conducted ? 'Conducted' : 'Not conducted'} · {row.participated ? 'Participation recorded' : 'No participation recorded'}</span>
        <span>Beneficiary encounters: {row.beneficiary_encounters ?? 'Not recorded'} · Indicators: {row.category_codes.join(', ') || 'None recorded'}</span>
        <a href={row.url}>Open report version</a></span></li>)}</ul>
      : <p className="activities-empty">No accessible report results include this activity.</p>}
    <DetailPager detail={detail} page={data.page || page} pages={data.pages || 1} />
  </section>;
  return null;
}

function ExternalRegistration({ data, csrf }: {
  data: NonNullable<NonNullable<Selected['detail_data']>['external_form']>; csrf: string;
}) {
  return <details><summary>Add external participants</summary>
    <ActionForm action={data.action} csrf={csrf} label="Save external participants" className="activities-reference-form">
      <label>Agency or organization<select name="agency_id" defaultValue="">
        <option value="">Unaffiliated / Other</option>
        {data.agencies.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
      </select></label>
      <label>Group name<input name="group_name" maxLength={150} /></label>
      <label>Participant names<textarea name="roster" rows={5} maxLength={100000} aria-describedby="external-roster-format" /></label>
      <p id="external-roster-format">Enter up to 100 people, one per line. Add an optional email after a comma.</p>
      <label>Or upload a UTF-8 CSV<input name="roster_file" type="file" accept=".csv,text/csv" aria-describedby="external-csv-format" /></label>
      <p id="external-csv-format">Use name,email without a header. The file takes precedence over typed names.</p>
      {data.mark_present && <label><input type="checkbox" name="mark_present" value="yes" /> Mark these participants present</label>}
    </ActionForm>
  </details>;
}

function DetailPager({ detail, page, pages }: { detail: string; page: number; pages: number }) {
  if (pages <= 1) return null;
  function url(nextPage: number) {
    const next = new URL(location.href);
    next.searchParams.set('detail', detail);
    next.searchParams.set('detail_page', String(nextPage));
    return next.toString();
  }
  return <nav className="activities-detail-pager" aria-label={`${detail} pages`}>
    {page > 1 ? <a href={url(page - 1)}>Previous</a> : <span aria-disabled="true">Previous</span>}
    <span>Page {page} of {pages}</span>
    {page < pages ? <a href={url(page + 1)}>Next</a> : <span aria-disabled="true">Next</span>}
  </nav>;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value));
}

function formatDateTime(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));
}

if (root) createRoot(root).render(<ActivitiesApp />);
