import { focusStep } from '../shared/focusStep';
import React, { useEffect, useRef, useState } from 'react';
import './director-review.css';
import { correctionPresets } from './correctionPresets';
import { readTabDraft, writeTabDraft } from '../shared/tabDraft';

type Finding = { remark?: string; label: string; href: string; link_label: string };
type Decision = { id: number; version: number; action: string; label: string; actor: string;
  reason: string | null; note: string; recorded_at: string | null };
type Activity = { id: number; reference: string | null; title: string | null; unit: string | null;
  recorded_present: number | null; beneficiary_encounters: number | null;
  evidence: Array<{ kind: string; label: string; name: string | null; version: number | null }>;
  current: null | { roster: number; present: number; unrecorded: number; evidence_gaps: string[] };
  activity_url: string | null; attendance_url: string | null };
type Review = { id: number; reference: string; version: number; title: string; campus: string; year: number;
  quarter: number | null; scope: string; status: string; endorsed_on: string | null; endorsed_by: string | null;
  deadline: { label: string | null; reference: string | null }; findings: Finding[]; checks: Finding[];
  coverage?: { total: number; received: number; missing: string[] };
  revision?: {version: number; rows: {label: string; before: string; after: string}[]} | null;
  history: Decision[]; activities: Activity[]; can_consolidate: boolean; consolidation_note: string | null;
  return_url: string | null; return_reason: string | null; decision: Decision | null;
  forms: Array<{kind: string; label: string; status: string | null; reason: string | null; uploaded: boolean}>;
  results: Record<string, number | null>; actual: Record<string, string>; expected: Record<string, string>;
  export_urls: Partial<Record<'pdf' | 'xlsx', string>> };
type Payload = { reviewer_id: number; selected: Review | null; queue: Array<{id: number; reference: string; version: number; campus: string; quarter: number | null}>;
  year: number; quarter: number; campus_id: number | null; analytics_url: string | null };
type Filters = { year: string; quarter: string; campus: string; record: string };
const display = (value: unknown) => value == null || value === '' ? 'Not recorded' : typeof value === 'number' ? value.toLocaleString('en-PH') : String(value);
function date(value: string | null, time = false) {
  if (!value) return 'Not recorded';
  const parsed = new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`);
  return Number.isNaN(parsed.valueOf()) ? 'Not recorded' : new Intl.DateTimeFormat('en-PH', {
    dateStyle: 'medium', ...(time ? { timeStyle: 'short' as const } : {}), timeZone: 'Asia/Manila',
  }).format(parsed) + (time ? ' (UTC+8)' : '');
}
function Badge({ children, tone = '' }: { children: React.ReactNode; tone?: string }) {
  return <span className={`drr-badge ${tone ? `is-${tone}` : ''}`}>{children}</span>;
}

export function DirectorReportReview({ filters, csrf, backUrl }: { filters: Filters; csrf: string; backUrl: string }) {
  const [data, setData] = useState<Payload | null>(null);
  const [loadError, setLoadError] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [fieldError, setFieldError] = useState('');
  const [saving, setSaving] = useState(false);
  const [returnedNow, setReturnedNow] = useState(false);
  const [queueError, setQueueError] = useState(false);
  const [advance, setAdvance] = useState(true);
  const input = useRef<HTMLTextAreaElement>(null);
  const announcement = useRef<HTMLDivElement>(null);
  const inFlight = useRef(false);
  const confirmedRecord = useRef('');
  const selected = data?.selected;
  const noteKey = selected?.return_url ? `return:${data?.reviewer_id}:${selected.id}:${selected.version}` : '';
  const [noteStatus, setNoteStatus] = useState('');
  const [backupFailed, setBackupFailed] = useState(false);
  useEffect(() => {
    const saved = noteKey && readTabDraft(noteKey)?.note?.[0];
    const remarks = selected?.findings.flatMap(item => item.remark ? [item.remark] : []) || [];
    const suggestion = noteKey && remarks.join('\n');
    const prefill = suggestion.length <= 2000 ? suggestion : '';
    setReason(saved || prefill);
    if (saved) focusStep(input.current);
    setBackupFailed(false);
    setNoteStatus(saved ? 'Restored an unsent note from this tab.'
      : prefill ? 'Suggested from recorded findings. Review or edit before returning.' : '');
  }, [noteKey]);
  function editReason(value: string) {
    setReason(value);
    if (value.trim().length >= 3) setFieldError('');
    const saved = writeTabDraft(noteKey, value ? { note: [value] } : undefined);
    setBackupFailed(!saved);
    setNoteStatus(!saved ? 'Tab recovery unavailable. Keep this page open.'
      : value ? 'Unsent note saved in this tab for up to 8 hours.' : '');
  }
  const returned = selected?.status === 'returned';
  const dirty = backupFailed && Boolean(reason.trim()) && !returned;
  const query = new URLSearchParams({ year: filters.year, quarter: filters.quarter });
  if (filters.campus) query.set('campus_id', filters.campus);
  if (filters.record) query.set('record', filters.record);
  const api = `/api/v1/workspaces/report-review?${query}`;
  const period = `${filters.quarter === '0' ? 'Full year' : `Q${filters.quarter}`} ${filters.year}`;
  function recordUrl(id: number) {
    const next = new URL(backUrl, location.origin);
    next.searchParams.set('record', String(id)); next.searchParams.set('review', 'awaiting');
    return next.toString();
  }
  const consolidation = new URL(backUrl, location.origin);
  consolidation.searchParams.set('tab', 'consolidation'); consolidation.searchParams.delete('review');
  consolidation.searchParams.delete('record');
  consolidation.searchParams.set('return_to', backUrl);
  const queueUrl = new URL(backUrl, location.origin); queueUrl.searchParams.set('review', 'awaiting');

  useEffect(() => {
    const controller = new AbortController();
    setLoadError('');
    const requestUrl = new URL(api, location.origin);
    if (confirmedRecord.current) requestUrl.searchParams.set('record', confirmedRecord.current);
    void fetch(requestUrl, { credentials: 'same-origin', signal: AbortSignal.any([controller.signal, AbortSignal.timeout(20000)]),
      headers: { Accept: 'application/json' }, redirect: 'error' }).then(async response => {
      const body = await response.json();
      if (!response.ok || !Array.isArray(body.queue)) throw new Error(body.error || 'Review could not be loaded.');
      if (!controller.signal.aborted) setData(body);
    }).catch(() => { if (!controller.signal.aborted) setLoadError('Unable to load the campus report review. Check your connection or sign in again, then retry.'); });
    return () => controller.abort();
  }, [api, refresh]);

  useEffect(() => {
    let current = location.href;
    function click(event: MouseEvent) {
      const link = (event.target as Element).closest<HTMLAnchorElement>('a[href]');
      if (!link || (new URL(link.href).pathname === location.pathname && new URL(link.href).search === location.search && new URL(link.href).hash)) return;
      if (inFlight.current || (dirty && !window.confirm('Leave this review? Your unsaved return reason will be lost.'))) {
        event.preventDefault(); event.stopImmediatePropagation();
      }
    }
    function unload(event: BeforeUnloadEvent) { if (inFlight.current || dirty) { event.preventDefault(); event.returnValue = ''; } }
    function pop(event: PopStateEvent) {
      if (!inFlight.current && (!dirty || window.confirm('Leave this review? Your unsaved return reason will be lost.'))) { current = location.href; return; }
      event.stopImmediatePropagation(); history.pushState(null, '', current);
    }
    document.addEventListener('click', click, true);
    window.addEventListener('beforeunload', unload);
    window.addEventListener('popstate', pop, true);
    return () => { document.removeEventListener('click', click, true); window.removeEventListener('beforeunload', unload); window.removeEventListener('popstate', pop, true); };
  }, [dirty]);

  async function submit(event?: React.FormEvent) {
    event?.preventDefault();
    if (!selected?.return_url || inFlight.current || !csrf) return;
    const note = reason.trim();
    if (Array.from(note).length < 3 || Array.from(note).length > 2000) {
      setFieldError('Enter a reason of 3–2,000 characters explaining what must be corrected.');
      input.current?.focus(); return;
    }
    inFlight.current = true; setSaving(true); setError(''); setFieldError('');
    const form = new FormData(); form.set('note', note); form.set('csrf_token', csrf);
    try {
      const response = await fetch(selected.return_url, { method: 'POST', body: form, credentials: 'same-origin', redirect: 'error',
        signal: AbortSignal.timeout(20000), headers: { Accept: 'application/json', 'X-CSRFToken': csrf } });
      const body = await response.json().catch(() => ({}));
      if (!response.ok || body.selected?.status !== 'returned') throw new Error(response.ok ? 'Unable to confirm the saved decision.' : body.error || 'Unable to confirm the return.');
      writeTabDraft(noteKey);
      setReturnedNow(true); setReason('');
      confirmedRecord.current = String(selected.id);
      const retained = new URL(location.href); retained.searchParams.set('record', String(selected.id));
      history.replaceState(null, '', retained);
      setData(previous => previous && ({ ...previous, selected: body.selected, queue: previous.queue.filter(row => row.id !== selected.id) }));
      // Keep the confirmed success even if the independent queue refresh fails.
      setQueueError(false);
      try {
        const queueRequest = new URL(api, location.origin);
        queueRequest.searchParams.set('record', String(selected.id));
        const queued = await fetch(queueRequest, { credentials: 'same-origin', redirect: 'error', signal: AbortSignal.timeout(15000), headers: { Accept: 'application/json' } });
        const fresh = await queued.json();
        if (!queued.ok || !Array.isArray(fresh.queue)) throw new Error();
        setData(fresh);
        if (advance && next && location.href === retained.href) {
          const pending = (fresh as Payload).queue.filter(row => row.id !== selected.id);
          const destination = pending.find(row => row.id === next.id) || pending[0];
          if (destination) {
            inFlight.current = false;
            location.assign(recordUrl(destination.id));
          }
        }
      } catch { setQueueError(true); }
    } catch (failure) {
      setError(failure instanceof Error && failure.message && !(failure instanceof DOMException) && !(failure instanceof SyntaxError)
        ? failure.message : 'The connection was interrupted.');
    } finally {
      inFlight.current = false; setSaving(false);
      requestAnimationFrame(() => announcement.current?.focus());
    }
  }

  const position = data?.queue.findIndex(row => row.id === selected?.id) ?? -1;
  const next = position >= 0 ? data?.queue[position + 1] || data?.queue.find(row => row.id !== selected?.id)
    : returned && selected ? data?.queue.find(row => row.id !== selected.id) : undefined;
  const state = selected?.status === 'endorsed' ? 'Campus-endorsed · Awaiting Director review'
    : returned ? 'Returned for correction' : selected?.status === 'superseded' ? 'Superseded · Historical version' : 'Onward submission recorded';
  const findings = selected?.findings || [];
  const count = findings.length;
  const findingsLabel = `${count} ${returned ? count === 1 ? 'finding recorded at return' : 'findings recorded at return' : count === 1 ? 'recorded finding' : 'recorded findings'}`;
  const queueCount = queueError ? 'Queue count unavailable' : position >= 0
    ? `Queue position: ${position + 1} of ${data?.queue.length} awaiting review` : `${data?.queue.length || 0} awaiting review remaining`;
  const buttons = <div className="drr-actions">
    {returned && next && !queueError && <a className="drr-button" href={recordUrl(next.id)}>Next report awaiting review</a>}
    <a className="drr-button is-quiet" aria-disabled={saving || undefined} href={queueUrl.toString()}>Back to review queue</a>
  </div>;
  return <div className="drr" aria-busy={saving || !data && !loadError}>
    <div className="drr-top"><a className="drr-button is-quiet" href={backUrl} data-inline-scroll="restore" aria-disabled={saving || undefined}>← Back to review queue</a>
      <nav aria-label="Breadcrumb">Home / Reports &amp; Analytics / {period} · Awaiting review / <span className="drr-ref">{selected?.reference || 'Queue'}</span></nav>
      <Badge>{data ? queueCount : 'Loading review…'}</Badge>
      {!returned && next && !saving && !queueError &&
        <a className="drr-button" href={recordUrl(next.id)}>Next report</a>}</div>
    {loadError ? <section className="drr-banner is-error" role="alert"><div><h1>Report review unavailable</h1><p>{loadError}</p></div>
      <button className="drr-button" onClick={() => setRefresh(n => n + 1)}>Retry loading review</button></section>
      : !data ? <section className="drr-panel" role="status">Loading campus report review…</section>
      : !selected ? <section className="drr-panel drr-empty"><span className="drr-empty-icon" aria-hidden="true">✓</span>
        <h1>No reports awaiting review match these filters</h1><p>No campus-endorsed reports currently await Director review for the selected period and filters.
          Adjust your filters in Reports &amp; analytics to inspect other periods or campuses, or open the University Consolidation Package.</p>
        <div className="drr-tags"><Badge>Period: {period}</Badge><Badge>Filter: Awaiting Director review</Badge></div>
        <div className="drr-actions"><a className="drr-button" href={backUrl}>← Back to Reports &amp; analytics</a>
          <a className="drr-button is-quiet" href={consolidation.toString()}>Open University Consolidation Package</a></div></section>
      : <>
        {(saving || error || returnedNow) && <div ref={announcement} tabIndex={-1} role={error ? 'alert' : 'status'} className={`drr-banner ${error ? 'is-error' : returnedNow ? 'is-warning' : 'is-info'}`}>
          <div><strong>{saving ? `Returning ${selected.reference} (v${selected.version})…` : error ? `Unable to confirm return for ${selected.reference} (v${selected.version})` : `Returned ${selected.reference} (v${selected.version}) for correction`}</strong>
            <p>{saving ? 'Saving the return reason. Competing actions and duplicate submissions are disabled while this request is pending.'
              : error ? `${error} Your entered reason is preserved below. Retry checks the current state and completes the return if needed.`
                : 'This frozen version remains preserved in history. The Coordinator can create a revised draft.'}</p>
            {returnedNow && <div className="drr-saved-reason"><small>Saved return reason</small>{selected.return_reason}</div>}
            {queueError && <p>Return confirmed. The latest queue count could not be loaded. <button className="drr-text-button" onClick={() => setRefresh(n => n + 1)}>Refresh queue</button></p>}</div>
          {error ? <button className="drr-button is-danger" type="button" onClick={() => void submit()}>Retry return</button> : buttons}
        </div>}
        <section className="drr-panel">
          <header className="drr-report-header"><div className="drr-tags"><span className="drr-ref">{selected.reference}</span><Badge>{selected.campus} Campus</Badge>
            <Badge>{selected.quarter ? `Q${selected.quarter}` : 'Annual'} {selected.year}</Badge><Badge>v{selected.version}</Badge>
            <Badge tone={returned ? 'warning' : ''}>{state}</Badge><Badge tone={count ? 'error' : 'success'}>{count ? returned ? 'Historical review findings' : 'Review findings unresolved' : selected.can_consolidate ? 'Ready for consolidation' : 'Frozen version'}</Badge></div>
            <h1>{selected.scope === 'project' ? selected.title : `${selected.campus} ${selected.quarter ? `Q${selected.quarter} ` : 'Annual '}${selected.year} Campus Accomplishment Report`}</h1>
            <p>Campus version endorsed by {selected.endorsed_by || 'Not recorded'} · {date(selected.endorsed_on)}
              {selected.deadline.label && <> · {selected.deadline.label}{selected.deadline.reference ? ` (${selected.deadline.reference})` : ''}</>}</p>
            <div className="drr-actions drr-report-links">
              {!returned && selected.can_consolidate && !saving && <a className="drr-button drr-compact-link" href={consolidation.toString()}>Continue to consolidation</a>}
              {!returned && <button className={selected.can_consolidate ? 'drr-button is-quiet' : 'drr-button'} type="button" disabled={saving}
                onClick={() => focusStep(document.getElementById('director-actions'), 'start')}>{selected.can_consolidate ? 'Review correction options' : 'Review next actions'}</button>}
              {data.analytics_url && <a className="drr-button is-quiet" href={data.analytics_url} aria-disabled={saving || undefined}>
                Open {selected.quarter ? `Q${selected.quarter} ` : ''}{selected.year} analytics
              </a>}
            </div></header>
          <div className={returned ? undefined : 'drr-workbench'}>
          <div className="drr-facts">
          {!queueError && data.queue.length > 1 && <nav className="drr-campus-queue" aria-label="Reports awaiting review">
            {data.queue.map(row => {
              const label = <>{row.campus}{row.quarter ? ` · Q${row.quarter}` : ''}<small>{row.reference} · v{row.version}</small></>;
              return row.id === selected.id || saving
                ? <span key={row.id} aria-current={row.id === selected.id ? 'page' : undefined}>{label}</span>
                : <a key={row.id} href={recordUrl(row.id)}>{label}</a>;
            })}
          </nav>}
          {selected.revision && <section className="drr-subpanel" aria-labelledby="revision-heading">
            <h2 id="revision-heading">Changes since v{selected.revision.version} ({selected.revision.rows.length})</h2>
            {selected.revision.rows.length ? <ul style={{overflowWrap:'anywhere'}}>{selected.revision.rows.map(row =>
              <li key={row.label}><strong>{row.label}</strong>
                <div className="drr-change"><span>Previous: {row.before}</span><strong>Now: {row.after}</strong></div>
              </li>)}</ul> : <p>No changes found in the compared fields.</p>}
            <small>Compares saved results, activities, form decisions and evidence labels. File contents are excluded.</small>
          </section>}
          <section className="drr-overview" aria-label="Report summary">
            {count > 0 && <a href="#review-findings">{findings[0].label}{count > 1 ? ` (+${count - 1} more)` : ''}</a>}
            {selected.coverage && <div>
              <strong>Q{selected.quarter} {selected.year} university coverage</strong>
              <p>{selected.coverage.received} of {selected.coverage.total} campuses have an endorsed report.</p>
              {!!selected.coverage.missing.length && <p><strong>Missing</strong> {selected.coverage.missing.join(', ')}</p>}
            </div>}
            <div><strong>{selected.campus} · Frozen v{selected.version}</strong>
              <p>Activities {display(selected.results.overall_count)} · Recorded presences {display(selected.results.attendance_verified)} · Beneficiary encounters {display(selected.results.beneficiary_encounters)}</p>
            </div>
          </section>
          <p className="drr-lock"><span aria-hidden="true">▣</span> Corrections create a new version. This report and its evidence stay frozen.</p>
          <div className="drr-review-grid"><section className="drr-subpanel"><div className="drr-section-head"><h2 id="review-findings" tabIndex={-1}>Review findings</h2><Badge tone={count ? 'error' : 'success'}>{findingsLabel}</Badge></div>
            <p>{returned ? 'These findings belong to the returned frozen version. Corrections are saved in a revised Coordinator draft.' : count ? 'Inspect the recorded findings before including this version in a University Consolidation Package.' : 'No saved findings. Current activity checks appear under Evidence.'}</p>
            {count > 0 && <><h3>{returned ? 'Findings recorded at return' : 'Recorded unresolved findings'}</h3><ul className="drr-checks">{findings.map((finding, index) => <li className="is-error" key={index}>
              <span aria-hidden="true">ⓘ</span><div>{finding.label}<a href={finding.href}>{finding.link_label}</a></div></li>)}</ul></>}
            <details key={selected.id} className="drr-completed">
              <summary>Completed checks ({selected.checks.length})</summary><ul className="drr-checks">{selected.checks.map((check, index) => <li className="is-success" key={index}>
              <span aria-hidden="true">✓</span><div>{check.label}<a href={check.href}>{check.link_label}</a></div></li>)}</ul>
            {!selected.checks.length && <p>No completed checks were saved with this version.</p>}
            </details>
          </section><section className="drr-subpanel drr-history"><details key={selected.id} className="drr-completed">
            <summary>Prior decisions ({selected.history.length})</summary>
            {selected.history.length ? <ol>{selected.history.map(entry => <li key={entry.id}><div><strong>v{entry.version} · {entry.label}</strong><time>{date(entry.recorded_at, true)}</time></div>
              <p>{entry.actor} · {entry.reason || entry.note}</p></li>)}</ol> : <p>No prior decisions are recorded.</p>}</details></section></div>
          </div>
        {returned ? <section className="drr-panel"><div className="drr-section-head"><h2>Saved Director decision (Read-only)</h2><Badge tone="warning">Returned for correction</Badge></div>
          <p>This frozen campus version has been returned for correction. Consolidation and repeat-return actions are closed for this version.</p>
          <div className="drr-saved-grid"><div><small>Decision metadata</small><p>{selected.decision?.actor || 'Not recorded'}<br />{date(selected.decision?.recorded_at || null, true)}</p></div>
            <div><small>Saved return reason</small><p>{display(selected.return_reason)}</p></div></div></section>
        : <section className="drr-review-actions"><h2 id="director-actions">Director actions</h2>
          <Badge tone={selected.can_consolidate ? 'success' : 'error'}>{selected.can_consolidate ? 'Ready for consolidation' : 'Not ready for consolidation'}</Badge>
          <div className="drr-decision-grid"><section className="drr-subpanel drr-continue"><h3>A. Consolidation</h3>
            <p>{selected.can_consolidate ? 'Select campuses on the next screen.' : selected.consolidation_note || 'Inspect the saved findings before including this version. Corrections belong in a revised campus draft.'}</p>
            {selected.can_consolidate && !saving ? <a className="drr-button" href={consolidation.toString()}>Continue to consolidation</a> : <button className="drr-button" disabled>Continue to consolidation</button>}</section>
            <section className="drr-subpanel"><h3 id="drr-return-title">B. Return for correction</h3>
              {selected.return_url ? <><p>Add a remark or write your own. Returning the report notifies the Coordinator and keeps this version frozen.</p>
                <form action={selected.return_url} method="post" data-managed-dirty="true" aria-labelledby="drr-return-title" noValidate onSubmit={event => void submit(event)}>
                  <input type="hidden" name="csrf_token" value={csrf} />
                  <div className="drr-actions drr-topics" role="group" aria-label="Add a standard remark">
                    {correctionPresets.map(({ label, note }) => {
                      const added = reason.includes(note);
                      const combined = [reason.trim(), note].filter(Boolean).join('\n');
                      return <button key={label} type="button" className="drr-button is-quiet"
                        disabled={saving || added || combined.length > 2000}
                        onClick={() => { editReason(combined); input.current?.focus(); }}>
                        {added ? '✓ ' : '+ '}{label}
                      </button>;
                    })}
                  </div>
                  <div className="drr-return-fields">
                    <div className="drr-section-head"><label htmlFor="drr-reason">Reason for returning report <span aria-hidden="true">*</span></label><small>{Array.from(reason.trim()).length.toLocaleString()} / 2,000 characters</small></div>
                    <textarea ref={input} id="drr-reason" name="note" autoComplete="off" required minLength={3} maxLength={2000} disabled={saving}
                      aria-invalid={Boolean(fieldError)} aria-describedby={`drr-reason-help${fieldError ? ' drr-reason-error' : ''}`}
                      value={reason} onChange={event => editReason(event.target.value)}
                      placeholder="State which activity, attendance count, or applicable evidence requirement must be corrected (3–2,000 characters)…" />
                    <small role="status">{noteStatus}</small>
                    {fieldError && <p id="drr-reason-error" className="drr-field-error">{fieldError}</p>}
                    {next && <label className="drr-advance">
                      <input type="checkbox" checked={advance} disabled={saving}
                        onChange={event => setAdvance(event.currentTarget.checked)} />
                      Open {next.campus} · {next.reference} after returning this report
                    </label>}
                    <div className="drr-form-footer"><small id="drr-reason-help">Required: 3–2,000 characters</small><button className="drr-button is-return" disabled={saving || !csrf} type="submit">{saving ? 'Returning report…' : 'Return for correction'}</button></div>
                  </div>
                </form></> : <p>This version is read-only. Return is available to the Director for current campus-endorsed versions.</p>}</section></div></section>}
          </div>
        </section>
        <section className="drr-panel" id="review-evidence"><h2>Evidence &amp; activities (Frozen report snapshot)</h2>
          <p>Frozen activity references and evidence versions are preserved below. Current checks are separate context. A roster may include absent volunteers; uploaded files are not automatically verified.</p>
          <Badge tone={count ? 'error' : 'success'}>{findingsLabel}</Badge>
          <div className="drr-table" role="region" aria-label="Frozen evidence and current activity context" tabIndex={0}><table><caption className="drr-sr">Frozen activity evidence and separately labeled current records</caption>
            <thead><tr>{['Activity reference', 'Title & unit', 'Frozen vs. current attendance', 'Frozen evidence references', 'Current activity context'].map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead>
            <tbody>{selected.activities.map(activity => <tr key={activity.id}>
              <th scope="row" className="drr-ref">{display(activity.reference)}</th><td><strong>{display(activity.title)}</strong><small>{display(activity.unit)}</small></td>
              <td>Frozen recorded presence: {display(activity.recorded_present)}<br />Current roster: {display(activity.current?.roster)}<br />Current presence: {display(activity.current?.present)}</td>
              <td>{activity.evidence.length ? <details className="drr-files" key={selected.id}
                open={!activity.current || !!activity.current.evidence_gaps.length || !!activity.current.unrecorded || activity.current.present !== activity.recorded_present}>
                <summary>Saved files ({activity.evidence.length})</summary>
                {activity.evidence.map(evidence => <div key={evidence.kind}>{evidence.label}: {display(evidence.name)}{evidence.version != null ? ` · v${evidence.version}` : ''} (Saved reference)</div>)}</details> : 'No evidence references recorded in this snapshot.'}
                <small>Per-activity applicability reasons were not stored in this snapshot.</small></td>
              <td>{activity.current ? <><Badge tone={activity.current.unrecorded || activity.current.evidence_gaps.length ? 'warning' : 'success'}>{activity.current.unrecorded || activity.current.evidence_gaps.length ? 'Current checks need attention' : 'Current checks satisfied'}</Badge>
                {activity.current.unrecorded > 0 && <p>{activity.current.unrecorded} attendance outcomes not recorded.</p>}{activity.current.evidence_gaps.map(gap => <p key={gap}>{gap}</p>)}
                {activity.current.present !== activity.recorded_present && <p>Current presence differs from the saved snapshot. Inspect records before drawing a conclusion.</p>}</> : <Badge>Current record unavailable</Badge>}
                {activity.attendance_url && <a href={activity.attendance_url}>Open current attendance</a>}{activity.activity_url && <a href={activity.activity_url}>Open current activity record</a>}</td>
            </tr>)}{!selected.activities.length && <tr><td colSpan={5}>No activity-level details were stored in this snapshot.</td></tr>}</tbody></table></div>
          <details className="drr-forms" id="review-report-forms" key={selected.id + '-forms'}
            open={selected.forms.some(form => form.status === 'required' ? !form.uploaded : form.status !== 'not_applicable' || !form.reason)}>
            <summary>Frozen report form decisions ({selected.forms.length})</summary><p>Required / Not applicable decisions below belong to this saved report version.</p>
            {selected.forms.length ? <ul>{selected.forms.map(form => <li key={form.kind}><strong>{form.label}</strong>: {form.status === 'not_applicable' ? `Not applicable — ${form.reason || 'Reason not recorded'}` : form.status === 'required' ? `Required — ${form.uploaded ? 'Document recorded' : 'No document recorded'}` : 'Decision not recorded'}</li>)}</ul> : <p>No report-level form decisions were recorded in this version.</p>}</details>
        </section>
        <section className="drr-panel" id="review-results"><div className="drr-section-head"><h2>Results &amp; narrative</h2><Badge>Frozen snapshot · v{selected.version}</Badge></div>
          <p>Figures from the frozen v{selected.version} report snapshot. Physical presence and reported beneficiary encounters remain unaffected by subsequent live activity edits.</p>
          <dl className="drr-metrics">{[['Conducted activities', 'conducted_count'], ['Frozen recorded presence', 'attendance_verified'], ['Reported beneficiary encounters', 'beneficiary_encounters'], ['Partner agencies', 'partner_agencies']].map(([label, key]) =>
            <div key={key}><dt>{label}</dt><dd>{display(selected.results[key])}{selected.results[key] != null ? key === 'attendance_verified' ? ' recorded presences' : key === 'beneficiary_encounters' ? ' encounters' : key === 'conducted_count' ? ' activities' : ' agencies' : ''}</dd></div>)}</dl>
          <div className="drr-narrative"><h3>Coordinator recorded results (Frozen v{selected.version})</h3><p>{display(selected.actual.outcomes)}</p>
            <details><summary>Other frozen results and expectations</summary><dl>{[['Expected', selected.expected], ['Actual', selected.actual]].map(([label, values]) =>
              Object.entries(values).map(([key, value]) => <div key={`${label}-${key}`}><dt>{label as string}: {key.replaceAll('_', ' ')}</dt><dd>{display(value)}</dd></div>))}</dl></details></div>
          {selected.export_urls.pdf && <div className="drr-actions drr-exports"><a href={selected.export_urls.pdf}>Download frozen PDF</a><a href={selected.export_urls.xlsx}>Download frozen Excel</a></div>}
        </section>
      </>}
  </div>;
}
