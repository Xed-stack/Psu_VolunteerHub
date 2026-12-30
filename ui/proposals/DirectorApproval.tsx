import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { ProposalWorkspace } from './main';
import { ApprovalFields, sharedApprovalDetails } from './ApprovalEvidenceForm';
import './director-approval.css';

type Masterlist = NonNullable<ProposalWorkspace['selected']>;
type Item = NonNullable<Masterlist['items']>[number];
type Dialog = 'group_approval' | 'confirm' | 'return_masterlist' | 'shared_document';
const stamp = (value?: string | null) => value && new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
const revision = (row: Item) => row.reference + ' · v' + row.version;
const badge = (row: Item) => <span className={row.covered ? 'pill good' : 'pill'}>{row.covered ? 'Proof complete' : 'Proof needed'}</span>;

export function DirectorApproval({ record, csrf, year, back, next, director }: {
  record: Masterlist; csrf: string; year: number; back: string; next?: string; director: boolean;
}) {
  const rows = record.items ?? [];
  const count = rows.length;
  const units = new Set(rows.map(row => row.department).filter(Boolean)).size;
  const done = rows.filter(row => row.covered).length;
  const percent = count ? Math.round(100 * done / count) : 0;
  const [returned, setReturned] = useState('');
  const approved = record.status === 'Confirmed';
  const actions = !returned && !approved ? record.masterlist_actions ?? {} : {};
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('All');
  const [active, setActive] = useState(Number(new URLSearchParams(location.search).get('proposal')) || rows[0]?.proposal_id);
  const [checked, setChecked] = useState<number[]>([]);
  const [modal, setModal] = useState<Dialog>();
  const dialog = useRef<HTMLDialogElement>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [dirty, setDirty] = useState(false);
  const [reset, setReset] = useState(0);
  const [mobileList, setMobileList] = useState(false);
  const eligible = rows.filter(row => !row.covered && !row.has_approval_record);
  const group = eligible.filter(row => checked.includes(row.proposal_id));
  const visible = rows.filter(row => (filter === 'All' || (filter === 'Complete') === row.covered)
    && [row.title, row.department, revision(row)].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
  const item = rows.find(row => row.proposal_id === active) ?? rows[0];
  const index = visible.indexOf(item);
  const fields = { documents: record.shared_documents, preview: actions.approval_suggestions, suggestions: sharedApprovalDetails(rows) };
  const duplicate = record.readiness?.checks.some(check => check.key === 'duplicate');
  const history = record.history ?? [];
  const events = history.length + Number(!!returned);
  const titles = { group_approval: 'Apply shared approval proof', confirm: 'Confirm masterlist approval',
    return_masterlist: 'Return masterlist for correction', shared_document: 'Add shared approval document' };
  const blocked = dirty || busy || !actions.confirm;
  const status = returned ? 'Returned for correction' : approved ? 'Approved' : 'Pending Director Approval';
  const commonRef = rows.every(row => row.approval_identifier === item?.approval_identifier) ? item?.approval_identifier : '';
  const pending = useRef(false);
  const leaving = useRef(false);
  const [invalid, setInvalid] = useState<Record<string, string>>({});
  function validate(event: FormEvent<HTMLFormElement>) {
    const input = event.target;
    if (!(input instanceof HTMLInputElement || input instanceof HTMLTextAreaElement)) return;
    const message = event.type === 'invalid' ? input.validationMessage : '';
    setInvalid(old => old[input.name] === message ? old : { ...old, [input.name]: message });
  }
  useEffect(() => {
    if (modal) dialog.current?.showModal();
  }, [modal]);
  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (!leaving.current && (dirty || pending.current)) event.preventDefault();
    };
    window.addEventListener('beforeunload', guard);
    return () => window.removeEventListener('beforeunload', guard);
  }, [dirty]);

  function discard() {
    setDirty(false);
    setError('');
    setInvalid({});
    setReset(value => value + 1);
  }
  function inspect(row: Item) {
    if (row !== item) {
      if (dirty && !window.confirm('Discard unsaved approval details and open another proposal?')) return;
      discard();
      setActive(row.proposal_id);
      const url = new URL(location.href);
      url.searchParams.set('proposal', String(row.proposal_id));
      window.history.replaceState(null, '', url);
    }
    setMobileList(false);
    if (mobileList) requestAnimationFrame(() => document.getElementById('inspected-proposal')?.focus());
  }
  function open(kind: Dialog) {
    setError('');
    setInvalid({});
    setModal(kind);
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending.current) return;
    const form = event.currentTarget;
    const body = new FormData(form);
    body.set('csrf_token', csrf);
    const submitter = (event.nativeEvent as SubmitEvent).submitter;
    if (submitter instanceof HTMLButtonElement && submitter.name === 'confirm_masterlist') {
      if (!window.confirm('Save this proof and approve ' + record.reference + ' using its approval reference? The campus Coordinator will be notified.')) return;
      body.set('confirm_masterlist', '1');
    }
    pending.current = true;
    setBusy(true);
    setError('');
    try {
      const response = await fetch(form.action, { method: 'POST', body, headers: { Accept: 'application/json' }, redirect: 'error' });
      const result = await response.json();
      if (!response.ok || !result.saved) {
        setError(result.error || 'Check your details and try again.');
        return;
      }
      setDirty(false);
      if (modal === 'return_masterlist') {
        setReturned(reason.trim());
        setChecked([]);
        setModal(undefined);
        window.scrollTo(0, 0);
      } else {
        leaving.current = true;
        const target = new URL(location.href);
        target.searchParams.set('proposal', String(item.proposal_id));
        target.hash = '';
        window.history.replaceState(null, '', target);
        location.reload();
      }
    } catch {
      setError('Could not confirm the save. Your entries are still here. Check the saved record before retrying.');
    } finally {
      if (!leaving.current) {
        pending.current = false;
        setBusy(false);
      }
    }
  }
  const alert = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (error) alert.current?.focus(); }, [error]);
  const failure = error && <p ref={alert} tabIndex={-1} className="notice bad" role="alert">{error}</p>;
  return <div className={'ml-review' + (mobileList ? ' show-list' : '')} id="director-masterlist-detail">
    <nav aria-label="Masterlist navigation" className="line"><a className="control" href={back}>← Back to masterlists</a>
      <span>Home / Annual Proposals / Masterlists / <code>{record.reference}</code></span>
      {count > 1 && <button className="mobile" onClick={() => setMobileList(!mobileList)}>{mobileList ? 'Back to review' : 'View proposals (' + count + ')'}</button>}
    </nav>
    <header className="panel">
      <div className="spread summary">
        <div><div className="line"><h1>Masterlist {record.reference}</h1>
          <span className={'pill ' + (approved ? 'good' : returned ? 'bad' : '')}>● {status}</span></div>
          <p>{record.campus} · Annual cycle {year} · Submitted by <b>{record.endorsed_by}</b>{record.endorsed_on && ' · ' + stamp(record.endorsed_on)}</p>
          <p>{count} {count === 1 ? 'proposal' : 'proposals'} · {units} implementing {units === 1 ? 'unit' : 'units'}</p>
        </div>
        {actions.return_masterlist ? <div className="decision">
          <div className="line"><button className="danger" disabled={dirty || busy} onClick={() => open('return_masterlist')}>Return for correction</button>
            <button className="primary" disabled={blocked} onClick={() => open('confirm')}>Approve masterlist</button></div>
          <p className={blocked ? 'warn' : 'ready'}>{dirty ? 'Save or discard your changes before a decision.' : duplicate ? 'A revision is already on another active masterlist. Return for correction.' : actions.confirm ? '✓ Ready for Director approval' : 'Complete approval proof for the remaining ' + (count - done) + (count - done === 1 ? ' proposal.' : ' proposals.')}</p>
        </div> : <div>{approved && <><b>Finalized and read-only</b><p>{record.confirmed_by} · {stamp(record.confirmed_on)} · {record.confirmation_reference}</p></>}
          {returned && <b>Returned and read-only</b>}
          {next && <a href={next}>Review next masterlist</a>}
          {approved && director && <a href={'/workspace/follow-up?review_tab=reviewed&period=all&year=' + year}>View completed reviews</a>}</div>}
      </div>
      <div className="line divider"><b>{done} of {count} {count === 1 ? 'proposal has' : 'proposals have'} complete approval proof</b>
        <progress className={done === count ? 'complete' : undefined} aria-label="Approval proof completion" max={count || 1} value={done} />{percent}% complete
        <span className="totals">{count} total · <span className="ready">{done} with complete proof</span> · {count - done} missing proof</span></div>
    </header>
    {returned && <div role="status" className="notice bad"><b>Returned to the campus Coordinator</b><p>{returned}</p></div>}
    {record.previous_return_note && <div className="notice">Previous correction request — {record.previous_return_note}<p>Coordinator response — {record.correction_response || 'Not recorded'}</p></div>}
    {!!group.length && actions.group_approval && <div className="notice spread"><span><b>{group.length} selected</b> · Apply one signed document to these revisions.</span>
      <div className="line"><button disabled={busy} onClick={() => setChecked([])}>Clear selection</button>
        <button className="primary" disabled={busy || dirty} onClick={() => open('group_approval')}>Apply shared approval proof</button></div></div>}
    {!count && <p role="status" className="notice">This masterlist contains no proposal revisions.</p>}
    <div className={count > 1 ? 'split' : ''}>
      {count > 1 && <aside className="panel">
        <div className="list-head">
          <div className="spread"><h2>Proposals in masterlist ({count})</h2>
            {actions.group_approval && !!eligible.length && <label className="line"><input type="checkbox" disabled={busy} checked={group.length === eligible.length}
              onChange={event => setChecked(event.target.checked ? eligible.map(row => row.proposal_id) : [])}/>Select eligible</label>}</div>
          <input type="search" name="proposal_search" autoComplete="off" aria-label="Search proposals or implementing units" placeholder="Search proposals or units…" value={query} onChange={e => setQuery(e.target.value)}/>
          <div className="line">{['All','Needs proof','Complete'].map((name,i) => <button key={name} aria-pressed={filter === name} onClick={() => setFilter(name)}>{name} ({[count,count-done,done][i]})</button>)}</div>
        </div>
        {visible.map(row => <div className={'entry' + (item === row ? ' active' : '')} key={row.proposal_id}>
          {actions.group_approval && eligible.includes(row) && <label className="pick"><input type="checkbox" aria-label={'Select ' + revision(row)} disabled={busy} checked={checked.includes(row.proposal_id)}
            onChange={event => setChecked(event.target.checked ? [...checked,row.proposal_id] : checked.filter(id => id !== row.proposal_id))}/></label>}
          <button disabled={busy} aria-current={row === item} onClick={() => inspect(row)}>
            <span className="spread"><code>{revision(row)}</code>{badge(row)}</span>
            <b>{row.department || row.title}</b><span>{row.approval_identifier ? 'Reference ' + row.approval_identifier : 'Awaiting approval document'}</span>
          </button>
        </div>)}
        {!visible.length && <div className="list-head"><b>No matching proposals</b><button onClick={() => {setQuery('');setFilter('All');}}>Clear filters</button></div>}
      </aside>}
      {item && <section className="panel">
        <div className="spread">
          <div className="line"><code>{revision(item)}</code>{badge(item)}</div>
          {count > 1 && <div className="line">
            {index < 0 ? 'Outside current filter' : (index + 1) + ' of ' + visible.length}
            <button disabled={busy || index <= 0} onClick={() => inspect(visible[index-1])}>‹ Previous</button>
            <button disabled={busy || index + 1 >= visible.length} onClick={() => inspect(visible[index+1])}>Next ›</button>
          </div>}
        </div>
        <h2 tabIndex={-1} id="inspected-proposal">{item.department || item.title}</h2>
        {item.department !== item.title && <p>{item.title}</p>}
        <p>Submitted by {record.endorsed_by}{record.endorsed_on && ' · ' + stamp(record.endorsed_on)}</p>
        <div className="divider">
          <div className="file spread">{item.document?.name || 'Original proposal'} · v{item.version}
            {item.document ? <a className="control" target="_blank" rel="noopener" href={item.document.view_url}>View proposal{item.document.name?.toLowerCase().endsWith('.pdf') && ' PDF'} ↗</a> : 'Document unavailable'}</div>
          {item.evidence && <div className="file spread"><a target="_blank" rel="noopener" href={item.evidence_url || item.evidence.file_url}>{item.evidence.name} ↗</a>
            <a href={item.evidence.download_url}>Download proof</a></div>}
        </div>
        {actions.record_approval ? <form autoComplete="off" onInvalid={validate} onInput={validate} key={item.proposal_id + '-' + reset} method="post" action={actions.record_approval} onSubmit={submit} onChange={() => setDirty(true)}>
          <fieldset disabled={busy} aria-busy={busy}>
            {!modal && failure}
            <div className="spread"><h3>Record proof of approval</h3>{actions.shared_document && <button type="button" disabled={dirty} onClick={() => open('shared_document')}>Add shared document</button>}</div>
            <input type="hidden" name="csrf_token" value={csrf}/>
            <input type="hidden" name="proposal_id" value={item.proposal_id}/>
            <ApprovalFields errors={invalid} item={item} {...fields}/>
            <p className="divider">Saving proof updates readiness for this revision only.</p>
            <div className="line submit">
              <button type="button" onClick={discard}>Discard changes</button>
              <button type="submit" className={count === 1 && !item.covered ? '' : 'primary'}>{busy && !modal ? 'Saving approval proof…' : error && !modal ? 'Retry save' : count === 1 ? 'Save approval document only' : 'Save approval proof'}</button>
              {count === 1 && !item.covered && !duplicate && <button type="submit" name="confirm_masterlist" className="primary">Save document and approve masterlist</button>}
            </div>
          </fieldset>
        </form> : <div className="file"><h3>Approval proof · Read-only</h3>
          <p>Approved by {item.approval_authority || '—'} · Reference {item.approval_identifier || '—'} · Approval date {item.decision_date || '—'}</p></div>}
      </section>}
    </div>
    <details className="panel" open={approved || !!returned}>
      <summary>Masterlist approval history ({events} recorded {events === 1 ? 'event' : 'events'} · Read-only)</summary>
      {returned && <p className="divider">Returned for correction · {returned}</p>}
      {!!history.length && <div className="events">
        <div><b>Date and time</b><b>Actor</b><b>Recorded action</b><b>Reference and revision</b><b>Remarks</b></div>
        {history.map((entry,i) => <div key={i}>
          <span>{stamp(entry.created_at)}</span><span>{entry.actor_label}</span><b>{entry.action}</b>
          <code>{record.reference} · v{entry.version}</code><span>{entry.reason || '—'}</span>
        </div>)}
      </div>}
      {!history.length && !returned && <p>No recorded events.</p>}
    </details>
    {modal && <dialog ref={dialog} aria-labelledby="approval-title" onCancel={e => {if (busy) e.preventDefault();}} onClose={() => {setInvalid({});setModal(undefined);setError('');}}>
      <form autoComplete="off" onInvalid={validate} onInput={validate} method="post" action={actions[modal] || undefined} onSubmit={submit}>
        <fieldset disabled={busy} aria-busy={busy}>
          <div className="spread"><h2 id="approval-title">{titles[modal]}</h2><button type="button" aria-label="Close" onClick={() => dialog.current?.close()}>×</button></div>
          <input type="hidden" name="csrf_token" value={csrf}/>
          {failure}
          {modal === 'group_approval' && <>
            <div className="file"><b>Selected proposal revisions ({group.length})</b>
              {group.map(row => <p key={row.proposal_id}>{revision(row)} · {row.department}<input type="hidden" name="revision" value={row.proposal_id + ':' + row.version}/></p>)}</div>
            <ApprovalFields errors={invalid} {...fields} inlineUpload/>
            <p className="notice">This document will cover the selected revisions. Final masterlist approval remains a separate step.</p>
          </>}
          {modal === 'shared_document' && <>
            <label>Document reference<input name="document_reference" required maxLength={120}/></label>
            <label>Shared approval document<input type="file" name="shared_document" accept=".pdf,.docx" required/></label>
            <p>Select the saved document on each revision it covers.</p>
          </>}
          {(modal === 'confirm' || modal === 'return_masterlist') && <>
            <div className="file"><b>{record.reference} · {record.campus} · {year}</b><p>{count} covered proposal revisions</p>
              {rows.map(row => <p key={row.proposal_id}>{revision(row)} {row.approval_identifier && ' · Ref ' + row.approval_identifier}</p>)}</div>
            {modal === 'confirm' ? <><label>Confirmation reference<input required name="confirmation_reference" maxLength={120} defaultValue={commonRef || ''}/></label>
              <p>Approval records your final decision and notifies the campus Coordinator.</p></> :
              <><label>Correction reason ({reason.length} / 2,000)<textarea required minLength={3} maxLength={2000} rows={4} name="note" value={reason} onChange={e => setReason(e.target.value)}/></label>
                <p>The campus Coordinator will receive this reason and a new draft for revision.</p></>}
          </>}
          <div className="line divider"><button type="button" onClick={() => dialog.current?.close()}>Cancel</button>
            <button className={modal === 'return_masterlist' ? 'reject' : 'primary'} type="submit">{busy ? 'Saving…' : modal === 'return_masterlist' ? 'Return for correction' : modal === 'group_approval' ? 'Apply approval proof' : titles[modal]}</button></div>
        </fieldset>
      </form>
    </dialog>}
  </div>;
}
