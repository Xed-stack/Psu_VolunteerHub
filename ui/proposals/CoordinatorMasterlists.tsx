import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import type { MasterlistOption, ProposalWorkspace } from './main';
import { SelectEligible } from '../shared/SelectEligible';
import { ActionForm } from '../shared/ActionForm';
import { ReviewNavigationGuard } from './ReviewNavigationGuard';
import './masterlists.css';

type Props = { data: ProposalWorkspace; csrf: string; reload: () => void; refreshing: boolean;
  tabUrl: (tab: ProposalWorkspace['tab']) => string };
const labels: Record<string, string> = { Draft: 'Draft', Returned: 'Returned · Frozen', Endorsed: 'Campus endorsed · Awaiting Director', Confirmed: 'Institutional approval confirmed' };
const date = (value?: string | null) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila' }).format(new Date(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : `${value}Z`)) : 'Not recorded';
const shortDate = (value?: string | null) => value ? new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeZone: 'Asia/Manila' }).format(new Date(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : `${value}Z`)) : 'Not recorded';
const statusTone = (status?: string) => status === 'Confirmed' ? 'success' : status === 'Returned' ? 'warning' : 'info';

async function post(action: string, body: FormData) {
  const response = await fetch(action, { method: 'POST', body, credentials: 'same-origin',
    headers: { Accept: 'application/json' }, signal: AbortSignal.timeout(15000) });
  const result = await response.json().catch(() => ({}));
  if (response.status === 401 || response.redirected) throw new Error('Sign in again before saving. Your edits remain on this screen.');
  if (!response.ok || !result.message) throw new Error(result.error || 'Could not save. Review your selections and try again.');
  return result as { message: string; record?: number };
}

export function CoordinatorMasterlistsBoard({ data, csrf, tabUrl, reload, refreshing }: Props) {
  const params = new URLSearchParams(location.search);
  const filter = params.get('ml_status') || 'all';
  const rows = data.rows.filter(row => filter === 'all' || row.status?.toLowerCase() === filter);
  const create = useRef<HTMLDialogElement>(null);
  const createTitle = useId();
  const [createCall, setCreateCall] = useState(String(data.call_id || data.masterlist_options[0]?.call_id || ''));
  const options = data.masterlist_options.filter(option => String(option.call_id) === createCall && option.selectable !== false);
  const [createIds, setCreateIds] = useState<number[]>([]);
  const [creating, setCreating] = useState(false);
  const createLock = useRef(false);
  const [createError, setCreateError] = useState('');
  const scroll = useRef(0);
  const selected = data.selected?.kind === 'masterlist' ? data.selected : null;
  useEffect(() => { if (!selected) window.scrollTo({ top: scroll.current, behavior: 'instant' }); }, [selected?.id]);
  useEffect(() => {
    const heading = document.querySelector<HTMLElement>('.ml-detail .cd-head h2');
    if (selected && heading) { heading.tabIndex = -1; heading.focus({ preventScroll: true }); heading.scrollIntoView({ block: 'start', behavior: 'instant' }); }
  }, [selected?.id]);
  function recordUrl(id: number) { const next = new URL(location.href); next.searchParams.set('record', String(id)); return next.toString(); }
  async function createDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (createLock.current) return;
    if (!createIds.length) { setCreateError('Select at least one accepted revision.'); return; }
    const form = event.currentTarget;
    createLock.current = true; setCreating(true); setCreateError('');
    try {
      const body = new FormData(form);
      const result = await post(data.actions.create_masterlist!, body);
      if (!result.record) throw new Error('The draft was saved. Refresh to find it in the list.');
      form.removeAttribute('data-inline-dirty');
      setCreateIds([]); create.current?.close(); location.assign(recordUrl(result.record));
    } catch (error) { setCreateError(error instanceof Error ? error.message : 'Could not create the draft. Try again.'); }
    finally { createLock.current = false; setCreating(false); }
  }
  return <div className="proposals-coordinator-board pc-board pc-masterlists-refined" onClickCapture={event => {
    if (!selected && (event.target as Element).closest('a[href*="record="]')) scroll.current = window.scrollY;
  }}>
    <ReviewNavigationGuard record={selected?.id} selector='.pc-masterlists-refined [data-inline-dirty="true"]'
      heading="Unsaved masterlist changes" description="Leaving this masterlist will discard unsaved membership or correction-response edits." />
    <header className="pc-head"><div><p className="pc-eyebrow">{data.scope.campus_name || 'Campus'} · {data.year} annual cycle</p>
      <h1>Proposals</h1><p className="pc-lede">Manage the campus call, review proposals from implementing units, and prepare the campus masterlist.</p></div>
      <div className="pc-controls"><form method="get" className="ml-cycle-form">
        <input type="hidden" name="tab" value="masterlist" />
        <input type="hidden" name="ml_status" value={filter} />
        <label>Annual cycle<select className="pc-select" name="year" defaultValue={data.year}>
          {[...new Set([data.year, ...(data.cycle_years || [])])].sort((a, b) => b - a).map(year => <option key={year} value={year}>{year} annual cycle</option>)}
        </select></label><button className="pc-button pc-button--quiet" type="submit">Apply</button></form>
        {data.actions.create_masterlist && <button className="pc-button" type="button" onClick={() => create.current?.showModal()}>Prepare masterlist</button>}
      </div></header>
    <nav className="pc-tabs" aria-label="Proposal sections"><a href={tabUrl('call')}>Calls</a><a href={tabUrl('submissions')}>Submissions</a>
      <a href={tabUrl('masterlist')} aria-current="page">Masterlists <span className="pc-count">{data.rows.length}</span></a></nav>
    <section className="cd-card ml-list" aria-labelledby="ml-list-title"><div className="ml-list-head"><h2 id="ml-list-title">{data.scope.campus_name || 'Campus'} masterlists</h2>
      <p>Select accepted revisions, save draft membership, check readiness, and endorse to the Director.</p>
      <nav className="pc-segmented" aria-label="Masterlist statuses">{[['all', 'All'], ['draft', 'Draft'], ['returned', 'Returned'], ['endorsed', 'Campus endorsed'], ['confirmed', 'Confirmed']].map(([key, label]) => {
        const next = new URL(tabUrl('masterlist')); next.searchParams.set('ml_status', key);
        return <a key={key} href={next.toString()} aria-current={key === filter ? 'page' : undefined}>{label} ({key === 'all' ? data.rows.length : data.rows.filter(row => row.status?.toLowerCase() === key).length})</a>;
      })}</nav></div>
      <div className="pc-table-wrap" role="region" aria-label="Campus masterlists" tabIndex={0}><table><thead><tr>
        <th scope="col">Masterlist &amp; version</th><th scope="col">Campus</th><th scope="col">Status</th><th scope="col">Unit verification coverage</th><th scope="col">Updated by / date</th><th scope="col">Next action</th>
      </tr></thead><tbody>{rows.length ? rows.map(row => <tr key={row.id} className={selected?.id === row.id ? 'ml-selected' : undefined}>
        <th scope="row"><a href={recordUrl(row.id)} aria-current={selected?.id === row.id ? 'true' : undefined}>{row.reference} · v{row.version}</a></th>
        <td>{row.campus}</td><td><span className={`pc-badge pc-badge--${row.status === 'Draft' && row.version > 1 ? 'warning' : statusTone(row.status)}`}>{row.status === 'Draft' && row.version > 1 ? 'Draft · Revised' : row.status === 'Returned' ? 'Returned' : labels[row.status || ''] || row.status}</span></td><td>{row.unit_coverage}</td>
        <td>{row.updated_by || 'Not recorded'}<small>{shortDate(row.updated_on)}</small></td><td><a className="pc-button pc-button--quiet" href={recordUrl(row.id)}>{row.status === 'Draft' ? 'Open draft' : row.status === 'Returned' ? 'View return & revised draft' : row.status === 'Confirmed' ? 'View confirmed masterlist' : 'View endorsement'}</a></td>
      </tr>) : <tr><td colSpan={6}><div className="pc-empty">{data.rows.length ? 'No masterlists match this status.' : 'No masterlists for this annual cycle.'} <a href={tabUrl('submissions')}>Open Submissions</a></div></td></tr>}</tbody></table></div>
    </section>
    {selected ? <MasterlistDetail key={selected.id} data={data} csrf={csrf} tabUrl={tabUrl} reload={reload} refreshing={refreshing} recordUrl={recordUrl} />
      : <section className="pc-review-hint"><strong>Select a masterlist to open its saved membership and history.</strong></section>}
    <dialog className="ml-dialog" ref={create} aria-labelledby={createTitle} onCancel={event => { if (creating) event.preventDefault(); }} onClose={() => { setCreateIds([]); setCreateError(''); }}>
      <h1 id={createTitle}>Prepare masterlist</h1>
      {data.masterlist_options.length ? <form className="ml-create-form" onSubmit={createDraft} method="post" action={data.actions.create_masterlist || ''} data-inline-dirty={createIds.length ? 'true' : undefined}>
        <input type="hidden" name="csrf_token" value={csrf} />
        <label>Campus call<select name="call_id" disabled={creating} value={createCall} onChange={event => { setCreateCall(event.target.value); setCreateIds([]); }}>
          {data.call_options.filter(call => data.masterlist_options.some(option => option.call_id === call.id)).map(call => <option key={call.id} value={call.id}>{call.label}</option>)}
        </select></label><fieldset disabled={creating}><legend>Accepted proposal revisions</legend>
          <SelectEligible ids={options.map(option => option.id)} selected={createIds} change={setCreateIds}
            className="pc-button pc-button--quiet" label="eligible proposals" />
          {options.map(option => <label className="ml-choice" key={option.id}>
            <input type="checkbox" name="proposal_id" value={option.id} checked={createIds.includes(option.id)} onChange={event => setCreateIds(ids => event.target.checked ? [...ids, option.id] : ids.filter(id => id !== option.id))} />
            <span>{option.title}<small>{option.reference} · v{option.version}</small></span></label>)}
        </fieldset>{createError && <p role="alert" className="proposal-review-error">{createError}</p>}
        <div className="pc-actions"><button className="pc-button" disabled={creating} type="submit">{creating ? 'Saving…' : 'Create draft'}</button>
          <button className="pc-button pc-button--quiet" type="button" disabled={creating} onClick={() => create.current?.close()}>Cancel</button></div>
      </form> : <><p>No eligible accepted revisions are available for this cycle.</p><a href={tabUrl('submissions')}>Open Submissions</a><button type="button" className="pc-button pc-button--quiet" onClick={() => create.current?.close()}>Close</button></>}
    </dialog>
  </div>;
}

function MasterlistDetail({ data, csrf, reload, refreshing, tabUrl, recordUrl }: Props & { recordUrl: (id: number) => string }) {
  const m = data.selected!;
  const items = m.items || [];
  const editable = m.status === 'Draft' && !!m.masterlist_actions?.items;
  const confirmed = m.status === 'Confirmed';
  const returned = m.status === 'Returned';
  const endorsed = m.status === 'Endorsed' || confirmed;
  const [savedIds, setSavedIds] = useState(items.map(item => item.proposal_id));
  const [draftIds, setDraftIds] = useState(savedIds);
  const [response, setResponse] = useState(m.correction_response || '');
  const [responseBase, setResponseBase] = useState(m.correction_response || '');
  const [pending, setPending] = useState(false);
  const lock = useRef(false);
  const [feedback, setFeedback] = useState<{ message: string; error: boolean; kind?: 'membership' | 'endorse' | 'response' } | null>(null);
  const feedbackRef = useRef<HTMLDivElement>(null);
  const confirmationError = useRef<HTMLParagraphElement>(null);
  const confirm = useRef<HTMLDialogElement>(null);
  const title = useId();
  const responseInput = useRef<HTMLTextAreaElement>(null);
  const membershipForm = useRef<HTMLFormElement>(null);
  const [responseInteracted, setResponseInteracted] = useState(false);
  const responseHelp = useId();
  const responseError = useId();
  const membershipDirty = [...draftIds].sort().join(',') !== [...savedIds].sort().join(',');
  const dirty = editable && (membershipDirty || response !== responseBase);
  const responseValid = !m.requires_correction_response || (response.trim().length >= 3 && response.trim().length <= 2000);
  useEffect(() => { const ids = (m.items || []).map(item => item.proposal_id); setSavedIds(ids); setDraftIds(ids); }, [m.items]);
  useEffect(() => { if (feedback) (feedback.kind === 'response' ? responseInput.current : confirm.current?.open ? confirmationError.current : feedbackRef.current)?.focus(); }, [feedback]);
  const disabled = pending || refreshing;
  const membership = (m.membership_options || []).filter(option => !m.call_id || option.call_id === m.call_id)
    .sort((a, b) => Number(savedIds.includes(b.id)) - Number(savedIds.includes(a.id)));
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (lock.current || disabled) return;
    if (!draftIds.length) { setFeedback({ message: 'Keep at least one eligible proposal in this masterlist.', error: true, kind: 'membership' }); return; }
    lock.current = true; setPending(true); setFeedback(null);
    try { const body = new FormData(event.currentTarget); const result = await post(m.masterlist_actions!.items!, body);
      setSavedIds([...draftIds]); setFeedback({ message: result.message, error: false }); reload();
    } catch (error) { setFeedback({ message: error instanceof Error ? error.message : 'Could not save membership. Try again.', error: true, kind: 'membership' }); }
    finally { lock.current = false; setPending(false); }
  }
  function requestEndorse() {
    if (membershipDirty || !m.readiness?.can_endorse || disabled) return;
    if (!responseValid) { setResponseInteracted(true); setFeedback({ message: 'Enter a correction response of 3–2,000 characters before re-endorsement.', error: true, kind: 'response' }); responseInput.current?.focus(); return; }
    setFeedback(null); confirm.current?.showModal();
  }
  async function endorse() {
    if (lock.current || disabled || membershipDirty || !responseValid || !m.readiness?.can_endorse) return;
    lock.current = true; setPending(true); setFeedback(null);
    try { const body = new FormData(); body.set('csrf_token', csrf); if (m.requires_correction_response) body.set('correction_response', response.trim());
      body.set('expected_membership', items.map(item => `${item.proposal_id}:${item.version}`).sort().join(','));
      const result = await post(m.masterlist_actions!.endorse!, body); setResponseBase(response); confirm.current?.close(); setFeedback({ message: result.message, error: false }); reload();
    } catch (error) { setFeedback({ message: error instanceof Error ? error.message : 'Could not endorse. Try again.', error: true, kind: 'endorse' }); }
    finally { lock.current = false; setPending(false); }
  }
  const selectedOutsideFilter = new URLSearchParams(location.search).get('ml_status');
  const noEligible = editable && !membership.some(option => option.selectable !== false);
  const revised = data.rows.find(row => row.id === m.revised_id);
  const previous = data.rows.find(row => row.id === m.previous_id);
  const returnEvent = [...(m.history || [])].reverse().find(entry => entry.stage === 'returned' && entry.version <= m.version);
  const stateLabel = returned ? 'Returned · Frozen historical version' : editable && m.requires_correction_response ? 'Revised draft · Response required' : labels[m.status || ''] || m.status;
  return <section className="cd-detail ml-detail" aria-label="Masterlist detail" data-inline-dirty={dirty ? 'true' : undefined}>
    {feedback && <div ref={feedbackRef} tabIndex={-1} role={feedback.error ? 'alert' : 'status'} className={`ml-feedback ${feedback.error ? 'ml-feedback--error' : 'ml-feedback--success'}`}><span className="ml-feedback-icon" aria-hidden="true">{feedback.error ? '!' : '✓'}</span><div><strong>{feedback.error ? feedback.kind === 'membership' ? 'Unable to save membership changes' : feedback.kind === 'response' ? 'Correction response required' : 'Unable to endorse this version' : 'Changes saved'}</strong><p>{feedback.message}</p></div><div className="pc-actions">{feedback.error && feedback.kind === 'membership' && editable && <button className="pc-button" type="button" disabled={disabled} onClick={() => membershipForm.current?.requestSubmit()}>Retry save</button>}<button type="button" className="pc-button pc-button--quiet" onClick={() => { setFeedback(null); (membershipForm.current?.querySelector<HTMLElement>('button[type=submit]') || document.querySelector<HTMLElement>('.ml-detail .cd-head h2'))?.focus(); }}>Dismiss</button></div></div>}
    <header className="cd-head"><div><p className="pc-mono">{m.reference} · v{m.version} <span className={`pc-badge pc-badge--${returned || editable && m.requires_correction_response ? 'warning' : statusTone(m.status)}`}>{stateLabel}</span>
      {dirty && <span className="pc-badge pc-badge--warning">Unsaved changes</span>}</p><h2>{m.campus} campus masterlist</h2>
      <p>{data.year} annual cycle · {noEligible && !savedIds.length ? 'No eligible revisions available' : `Saved membership: ${savedIds.length} revisions · Unit verification: ${m.unit_coverage}`}</p>
      {selectedOutsideFilter && selectedOutsideFilter !== 'all' && selectedOutsideFilter !== m.status?.toLowerCase() && <p className="cd-note">This version is outside the current list filter.</p>}
    </div><a className="pc-button pc-button--quiet" href={tabUrl('masterlist')}>← Back to masterlists</a></header>
    {(returned || m.previous_return_note || m.requires_correction_response) && <section className="ml-correction" aria-label="Director return reason and Coordinator response"><div className="cd-card-head"><div><h3>{returned || editable ? 'Director return reason & required Coordinator response' : 'Director return reason & recorded Coordinator response'}</h3><span className="pc-badge pc-badge--warning">{returned ? `Frozen historical version${revised ? ` · Replaced by v${revised.version}` : ''}` : editable ? 'Action required before re-endorsement' : m.correction_response ? 'Correction response recorded' : 'Historical correction request'}</span></div>{m.revised_id && <a className="pc-button" href={recordUrl(m.revised_id)}>Open revised draft{revised ? ` (v${revised.version})` : ''}</a>}</div><blockquote>{m.return_note || m.previous_return_note || 'Correction note not recorded.'}</blockquote>
      {returnEvent && <p className="cd-note">Returned by {returnEvent.actor_label} on {shortDate(returnEvent.created_at)} · {returned ? 'Historical version' : 'From historical version'} {m.reference} · v{returnEvent.version}</p>}
      {m.previous_id && <a className="ml-previous-link" href={recordUrl(m.previous_id)}>View returned frozen version{previous ? ` (v${previous.version})` : ''}</a>}
      {!editable && m.correction_response && <p className="ml-recorded-response"><strong>Recorded Coordinator response</strong><br />{m.correction_response}</p>}
      {editable && m.requires_correction_response && <div className="ml-response"><div className="ml-response-title"><label htmlFor={responseHelp + '-input'}>Required Coordinator response</label><span>{response.length.toLocaleString()} / 2,000 characters</span></div><p id={responseHelp}>Explain how the Director’s corrections were addressed (3–2,000 characters). Saved with re-endorsement.</p><textarea id={responseHelp + '-input'} ref={responseInput} name="correction_response" required minLength={3} maxLength={2000} rows={4} value={response} disabled={disabled} aria-invalid={responseInteracted && !responseValid} aria-describedby={`${responseHelp}${responseInteracted && !responseValid ? ` ${responseError}` : ''}`} onBlur={event => { if (event.currentTarget.matches(':user-invalid') || response !== responseBase) setResponseInteracted(true); }} onChange={event => { const value = event.target.value; setResponse(value); if (feedback?.kind === 'response' && value.trim().length >= 3 && value.trim().length <= 2000) setFeedback(null); }} />{responseInteracted && !responseValid && <p id={responseError} className="ml-response-error">Enter 3–2,000 characters, excluding leading and trailing spaces.</p>}</div>}
      {returned && !m.revised_id && m.masterlist_actions?.revise && <ActionForm action={m.masterlist_actions.revise} csrf={csrf} label="Create revised draft" className="proposal-action-form"><></></ActionForm>}
    </section>}
    <ol className="ml-stages" aria-label="Masterlist workflow">{[
      ['Draft prepared', 'Saved', 'complete'], ['Campus endorsed', returned ? 'Returned · Frozen' : m.endorsed_on ? shortDate(m.endorsed_on) : noEligible ? 'No eligible proposals' : membershipDirty ? 'Save membership changes' : !responseValid ? 'Response required' : m.readiness?.can_endorse ? m.requires_correction_response ? 'Ready to re-endorse' : 'Ready to endorse' : 'Not yet endorsed', m.endorsed_on && !returned ? 'complete' : 'current'],
      ['Approval evidence', returned ? 'See revised draft' : endorsed ? `${m.coverage?.covered || 0} of ${m.coverage?.total || 0} covered` : 'Recorded after endorsement', endorsed && m.coverage?.total && m.coverage.covered === m.coverage.total ? 'complete' : ''],
      ['Institutional approval', returned ? 'Returned for correction' : confirmed ? 'Confirmed' : 'Awaiting Director', confirmed ? 'complete' : ''], ['Activity preparation', confirmed ? 'Available to Coordinator' : 'Locked until confirmed', confirmed ? 'available' : ''],
    ].map(([label, value, tone]) => <li key={label} className={tone ? `ml-stage--${tone}` : undefined}><strong>{label}</strong><span>{value}</span></li>)}</ol>
    <section className="cd-card ml-endorsement"><div className="cd-card-head"><div><h3>Campus endorsement record</h3><p className="pc-mono">{m.reference} · v{m.version}</p></div><span className={`pc-badge pc-badge--${returned || editable && m.requires_correction_response ? 'warning' : statusTone(m.status)}`}>{stateLabel}</span></div><dl className="ml-record-facts">
      <div><dt>Endorsed by</dt><dd>{m.endorsed_by === '—' ? m.requires_correction_response ? 'Pending Coordinator re-endorsement' : 'Pending Coordinator endorsement' : m.endorsed_by}</dd></div><div><dt>Endorsed on</dt><dd>{m.endorsed_on ? <time title={date(m.endorsed_on)}>{shortDate(m.endorsed_on)}</time> : '—'}</dd></div>
      <div><dt>Included revisions</dt><dd>{savedIds.length}</dd></div><div><dt>Approval evidence</dt><dd>{returned ? 'Returned for correction — see revised draft' : endorsed ? `${m.coverage?.covered || 0} of ${m.coverage?.total || 0} revisions covered${confirmed ? '' : ' (awaiting Director)'}` : 'Not yet applicable — recorded by the Director after campus endorsement.'}</dd></div>
    </dl><p className="cd-note">Endorsement freezes this version. The Director records institutional approval evidence for its included revisions.</p>
      {confirmed && <p className="ml-confirmed">Confirmation reference: {m.confirmation_reference || 'Not recorded'} · {date(m.confirmed_on)} · {m.confirmed_by || 'Actor not recorded'}</p>}
    </section>
    <div className="ml-grid"><div className="ml-left"><section className="cd-card"><div className="cd-card-head"><div>
      <h3>{editable ? 'Eligible proposals (accepted revisions)' : 'Frozen included revisions'}</h3><p>{noEligible && !savedIds.length ? 'No accepted revisions are currently eligible for masterlist inclusion.' : `Saved membership: ${savedIds.length} revisions.`}</p></div><div className="ml-membership-badges">{membershipDirty && <span className="pc-badge pc-badge--warning">Unsaved changes</span>}<span className={`pc-badge pc-badge--${editable ? 'info' : 'muted'}`}>{editable ? 'Editable draft' : 'Read-only · Frozen'}</span></div></div>
      {editable ? <form ref={membershipForm} method="post" action={m.masterlist_actions!.items!} onSubmit={save} aria-label="Draft membership">
        <input type="hidden" name="csrf_token" value={csrf} /><fieldset disabled={disabled}><legend className="ml-visually-hidden">Proposal revision membership</legend>
          {noEligible && <div className="ml-no-eligible"><strong>No eligible proposals yet</strong><p>Accept eligible proposal revisions in Submissions before preparing or endorsing a campus masterlist.</p><a className="pc-button" href={tabUrl('submissions')}>Open Submissions</a></div>}
          <SelectEligible ids={membership.filter(option => option.selectable !== false).map(option => option.id)}
            selected={draftIds} change={ids => { setDraftIds(ids); setFeedback(null); }}
            className="pc-button pc-button--quiet" label="eligible proposals" />
          {membership.length ? membership.map(option => <ProposalChoice key={option.id} option={option} checked={draftIds.includes(option.id)} onChange={checked => {
            setDraftIds(ids => checked ? [...ids, option.id] : ids.filter(id => id !== option.id)); setFeedback(null);
          }} />) : null}
        </fieldset>{membership.length > 0 && <><p className="ml-membership-note">Keep at least one eligible proposal in this masterlist.</p><button className="pc-button pc-button--quiet" type="submit" disabled={disabled || !membership.length}>{pending ? 'Saving…' : 'Save draft membership'}</button></>}
      </form> : <div>{items.map(item => <article className="ml-proposal ml-proposal-frozen" key={`${item.proposal_id}-${item.version}`} id={`included-proposal-${item.proposal_id}`} tabIndex={-1}><strong className="ml-frozen-title"><span aria-hidden="true">✓</span>{item.title}</strong>
        <span className="pc-mono">{item.reference} · v{item.version}</span><span>{item.department || 'Implementing unit not recorded'}</span>
        <span className={`pc-badge ml-unit-badge pc-badge--${item.unit_verified ? 'success' : 'warning'}`}>{item.unit_verified ? 'Verified' : 'Unverified'}</span>
        <div className="pc-actions">{item.document && <a className="pc-button pc-button--quiet" target="_blank" rel="noopener" href={item.document.view_url}>View proposal PDF</a>}
          {confirmed && item.activity_url && <a className="pc-button" href={item.activity_url}>{item.activity_label}</a>}
          {confirmed && item.prepare_activity && <ActionForm action={item.prepare_activity} csrf={csrf} label="Prepare activity" className="proposal-action-form"><input type="hidden" name="proposal_id" value={item.proposal_id} /></ActionForm>}
        </div>{confirmed && !item.activity_url && !item.prepare_activity && <p className="cd-note">Activity preparation requires this exact proposal revision to have confirmed approval. Current proposal status: {item.status}.</p>}</article>)}{!items.length && <p>No revisions recorded for this version.</p>}</div>}
      {membership.some(option => !option.unit_verified) && <p className="cd-note">Unit verification is shown separately. Eligibility and exact revision checks determine endorsement readiness.</p>}
    </section>
      {!!m.blocked_proposals?.length && <section className="cd-card"><h3>Blocked proposals</h3><p>{editable ? 'Resolve the issue in Submissions before including these revisions.' : 'Other proposals in this campus call. Resolve their issues in Submissions before adding them to a draft.'}</p>
        <span className="pc-badge pc-badge--warning">{m.blocked_proposals.length} blocked</span>{m.blocked_proposals.map(proposal => <article className="ml-proposal ml-blocked" key={proposal.id}><div><strong>{proposal.title}</strong> <span className="pc-mono">{proposal.reference} · v{proposal.version}</span></div><span>{proposal.department}</span><p>{proposal.reason}</p><a className="pc-button pc-button--quiet" href={proposal.url}>{proposal.reason.startsWith('Superseded') ? 'View current revision' : proposal.reason.startsWith('Returned') ? 'Open correction record in Submissions' : 'Review submission'}</a></article>)}
      </section>}
    </div><div className="ml-right"><section className="cd-card"><div className="cd-card-head"><h3>Readiness</h3>
      <span className={`pc-badge pc-badge--${m.readiness?.can_endorse && !membershipDirty && responseValid || confirmed || endorsed && !returned ? 'success' : 'warning'}`}>{confirmed ? 'Institutional approval confirmed' : returned ? 'Returned · Frozen' : endorsed ? 'Campus endorsed · Awaiting Director' : noEligible ? 'No eligible proposals' : membershipDirty ? 'Unsaved membership changes' : m.readiness?.can_endorse && responseValid ? 'Ready to endorse' : 'Needs attention'}</span></div>
      {editable && <><ul className="ml-checks">{m.readiness?.checks.map(check => <li key={check.key} className={check.ok ? undefined : 'ml-check--missing'}>{check.ok ? '✓' : '○'} {check.label}</li>)}</ul>
        {m.requires_correction_response && <p className={`ml-response-check ${responseValid ? 'is-ok' : ''}`}>{responseValid ? '✓ Required correction response supplied (3–2,000 characters).' : '○ Required correction response needed (3–2,000 characters).'}</p>}
        {membershipDirty && <p className="ml-warning" role="status">Save membership changes before endorsement.</p>}
        <button type="button" className="pc-button ml-primary" disabled={disabled || membershipDirty || !m.readiness?.can_endorse} onClick={requestEndorse}>{m.requires_correction_response ? 'Re-endorse to Director' : 'Endorse to Director'}</button>
      </>}
      {!editable && <><ul className="ml-checks">{[
        [items.length > 0, 'Saved revisions retained in this frozen version.'],
        [items.length > 0 && items.every(item => item.version > 0), 'Exact included revision numbers are preserved.'],
        [true, 'Later membership changes use a new masterlist version.'],
      ].map(([ok, label]) => <li key={String(label)}>{ok ? '✓' : '○'} {label}</li>)}</ul><p className="ml-frozen-status">{stateLabel}</p></>}
      {returned && m.revised_id && <a className="pc-button" href={recordUrl(m.revised_id)}>Open revised draft</a>}
      {endorsed && !confirmed && <p>Membership is frozen while the Director reviews institutional approval evidence.</p>}
      {confirmed && <p>Prepare or resume an activity from its exact included proposal in the membership panel.</p>}
      {confirmed && items.some(item => item.activity_url || item.prepare_activity) && <nav className="ml-activity-actions" aria-label="Permitted activity preparation"><p>Permitted activity preparation</p>{items.map(item => item.activity_url ? <a key={item.proposal_id} className="pc-button" href={item.activity_url}>{item.activity_label}<span className="pc-mono">{item.reference}</span></a> : item.prepare_activity ? <button key={item.proposal_id} className="pc-button" type="button" disabled={refreshing} onClick={() => { const card = document.getElementById(`included-proposal-${item.proposal_id}`); const form = card?.querySelector<HTMLFormElement>('form'); card?.focus({ preventScroll: true }); card?.scrollIntoView({ block: 'center' }); form?.requestSubmit(); }}>Prepare activity<span className="pc-mono">{item.reference}</span></button> : null)}</nav>}
    </section><section className="cd-card"><h3>Version history</h3><ol className="ml-history">{m.history?.length ? [...m.history].reverse().map((entry, index) => <li key={index}>
      <time className="pc-mono" dateTime={entry.created_at || undefined} title={date(entry.created_at)}>v{entry.version} · {shortDate(entry.created_at)}</time><strong>{entry.action}</strong><span>{entry.actor_label}</span>{entry.reason && <p>{entry.reason}</p>}
    </li>) : <li>No workflow events recorded.</li>}</ol></section></div></div>
    <dialog className="ml-dialog" ref={confirm} aria-labelledby={title} onCancel={event => { if (pending) event.preventDefault(); }}>
      <h1 id={title}>{m.requires_correction_response ? 'Re-endorse to Director' : 'Endorse to Director'}</h1><p>{m.reference} · v{m.version} · {savedIds.length} saved revisions</p>
      <p>Endorsement freezes this version. Later corrections use a new revision.</p>
      {m.requires_correction_response && <p>Correction response: {response}</p>}
      {feedback?.error && <p role="alert" tabIndex={-1} ref={confirmationError}>{feedback.message}</p>}
      <div className="pc-actions"><button className="pc-button pc-button--quiet" autoFocus type="button" disabled={pending} onClick={() => confirm.current?.close()}>Keep editing</button>
        <button className="pc-button" disabled={disabled} type="button" onClick={() => void endorse()}>{pending ? 'Saving…' : m.requires_correction_response ? 'Re-endorse to Director' : 'Endorse to Director'}</button></div>
    </dialog>
  </section>;
}

function ProposalChoice({ option, checked, onChange }: { option: MasterlistOption; checked: boolean; onChange: (checked: boolean) => void }) {
  return <article className={`ml-proposal ml-proposal-choice${checked ? ' ml-proposal--selected' : ''}`}><label className="ml-choice"><input type="checkbox" name="proposal_id" value={option.id} checked={checked} disabled={option.selectable === false} onChange={event => onChange(event.target.checked)} />
    <strong>{option.title}</strong></label><span className="pc-mono">{option.reference} · v{option.version}</span><span>{option.department || 'Implementing unit not recorded'}</span>
    <span className={`pc-badge ml-unit-badge pc-badge--${option.unit_verified ? 'success' : 'warning'}`}>{option.unit_verified ? 'Verified' : 'Unverified'}</span>
    {option.selectable === false && <p>Unavailable carried revision. Remove it by saving membership and select its current eligible replacement.</p>}
    {option.document_url && <a className="pc-button pc-button--quiet" href={option.document_url} target="_blank" rel="noopener">View proposal PDF</a>}
  </article>;
}
