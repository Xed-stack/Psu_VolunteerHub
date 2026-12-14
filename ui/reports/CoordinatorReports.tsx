import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { Figures } from './Reconciliation';
import type { Workspace, Report, ActivityRequirement } from './main';

const status = (row: Report) => row.status.toLowerCase();
const released = (row: Report) => ['endorsed', 'submitted'].includes(status(row));
const formSignature = (form: HTMLFormElement) => JSON.stringify([...form.elements].flatMap(element => {
  if (!(element instanceof HTMLInputElement || element instanceof HTMLSelectElement || element instanceof HTMLTextAreaElement) || !element.name || element.name === 'csrf_token') return [];
  if (element instanceof HTMLInputElement && ['checkbox', 'radio'].includes(element.type) && !element.checked) return [];
  if (element instanceof HTMLInputElement && element.type === 'file') return [[element.name, [...(element.files || [])].map(file => `${file.name}:${file.size}:${file.lastModified}`).join('|')]];
  if (element instanceof HTMLSelectElement && element.multiple) return [...element.selectedOptions].map(option => [element.name, option.value]);
  return [[element.name, element.value]];
}));

function Requirements({rows}: {rows: ActivityRequirement[]}) {
  if (!rows.length) return null;
  return <ul className="cr-requirements">{rows.map(row => <li key={row.id}>
    <strong>{row.title}</strong>
    {row.evidence.map(gap => <p key={gap}>{gap.replaceAll('_', ' ')}</p>)}
    {row.missing > 0 && <a href={row.attendance_url}>{row.locked ? 'View locked attendance' : 'Record attendance'} ({row.missing} unmarked)</a>}
    {row.evidence.length > 0 && <a href={row.evidence_url}>Review evidence ({row.evidence.length})</a>}
  </li>)}</ul>;
}

export function CoordinatorReports({ data, filters, apply, csrf, backUrl, editor, onRefresh }: {
  data: Workspace; filters: {year: string; quarter: string; record: string};
  apply: (event: FormEvent<HTMLFormElement>) => void; csrf: string; backUrl: string; editor: ReactNode; onRefresh: () => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const originals = useRef(new WeakMap<HTMLFormElement, string>());
  const sending = useRef(false);
  const feedback = useRef<HTMLDivElement>(null);
  const failedForm = useRef<HTMLFormElement | null>(null);
  const [type, setType] = useState<'quarterly' | 'annual' | 'project'>(Number(filters.quarter) ? 'quarterly' : 'annual');
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(() => {
    try { const saved = JSON.parse(sessionStorage.getItem('psu-report-feedback') || 'null'); sessionStorage.removeItem('psu-report-feedback'); return saved && Date.now() - saved.at < 300000 ? String(saved.message) : ''; } catch { return ''; }
  });
  const report = data.selected;
  const year = Number(filters.year), quarter = Number(filters.quarter);
  const period = quarter ? `Q${quarter}` : 'Annual';
  const directory = data.directory.filter(row => row.year === year);
  const active = directory.filter(row => status(row) !== 'superseded');
  const quarterly = active.filter(row => row.scope === 'quarterly');
  const selectedRows = quarterly.filter(row => row.quarter === quarter);
  const annual = active.filter(row => row.scope === 'annual');
  const projects = active.filter(row => row.scope === 'project');
  const history = data.history.filter(row => row.year === year);
  const sameType = type === 'quarterly' ? selectedRows : type === 'annual' ? annual : [];
  const draft = sameType.find(row => status(row) === 'draft');
  const existingAnnual = type === 'annual' && annual[0];
  const existingQuarter = type === 'quarterly' && quarterly.find(row => row.quarter === (quarter || 4));
  const checks = report?.readiness_checks || [];
  const requirements = report?.requirements || [];
  const editable = report?.status === 'Draft';
  const frozen = report && ['endorsed', 'submitted', 'superseded'].includes(status(report));
  const included = report?.items.filter(item => !report.exclusions.some(row => row.activity_id === item.activity_id)) || [];

  useEffect(() => { setDirty(false); setError(''); failedForm.current = null; }, [filters.record]);

  useEffect(() => {
    const delay = report?.attendance_lock_ms;
    if (!delay || delay > 2147483647) return;
    const timer = window.setTimeout(onRefresh, delay);
    return () => window.clearTimeout(timer);
  }, [report]);

  useEffect(() => {
    if (!report || String(report.id) !== filters.record) return;
    const source = Number(new URLSearchParams(location.search).get('activity'));
    const destination = report.eligible_activities?.some(row => row.id === source)
      ? '#cr-activities' : '.cr-detail';
    const section = root.current?.querySelector<HTMLElement>(destination);
    if (section) {
      section.tabIndex = -1;
      section.focus({preventScroll: true});
      section.scrollIntoView({block: 'start'});
    }
  }, [report?.id, filters.record]);

  useLayoutEffect(() => {
    root.current?.querySelectorAll<HTMLFormElement>('form[method=post]').forEach(form => {
      form.noValidate = true; form.dataset.managedDirty = 'true'; form.autocomplete = 'off';
      form.querySelectorAll('input:not([aria-invalid]),select:not([aria-invalid]),textarea:not([aria-invalid])').forEach(input => input.setAttribute('aria-invalid', 'false'));
      if (!originals.current.has(form)) originals.current.set(form, formSignature(form));
    });
  });
  useEffect(() => {
    const current = location.href;
    const pop = (event: PopStateEvent) => {
      if (location.href.split('#')[0] === current.split('#')[0]) return;
      if (!root.current?.querySelector('form[data-inline-dirty=true]')) return;
      if (!window.confirm('Leave this report? Unsaved changes will be lost.')) { event.stopImmediatePropagation(); window.history.pushState(null, '', current); }
      else root.current?.querySelectorAll<HTMLFormElement>('form').forEach(form => { form.dataset.inlineDirty = 'false'; });
    };
    const guard = (event: BeforeUnloadEvent) => {
      if (root.current?.querySelector('form[data-inline-dirty=true]')) { event.preventDefault(); event.returnValue = ''; }
    };
    const navigate = (event: MouseEvent) => {
      const link = (event.target as Element)?.closest<HTMLAnchorElement>('a[href]');
      if (link?.getAttribute('href')?.startsWith('#')) return;
      if (!link || event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || link.target === '_blank' || link.hasAttribute('download')) return;
      if (!root.current?.querySelector('form[data-inline-dirty=true]')) return;
      if (!window.confirm('Leave this report? Unsaved changes will be lost.')) { event.preventDefault(); event.stopPropagation(); }
      else root.current.querySelectorAll<HTMLFormElement>('form').forEach(form => { form.dataset.inlineDirty = 'false'; });
    };
    window.addEventListener('popstate', pop, true); window.addEventListener('beforeunload', guard); document.addEventListener('click', navigate, true);
    return () => { window.removeEventListener('popstate', pop, true); window.removeEventListener('beforeunload', guard); document.removeEventListener('click', navigate, true); };
  }, [filters.record, filters.year, filters.quarter]);
  function markDirty(event: FormEvent<HTMLDivElement>) {
    const input = event.target as HTMLInputElement;
    const form = input.closest('form');
    if (!form || form.method !== 'post') return;
    form.dataset.inlineDirty = String(formSignature(form) !== originals.current.get(form));
    if (input.validity?.valid) { input.removeAttribute('aria-invalid'); input.parentElement?.querySelector('.cr-field-error')?.remove(); input.removeAttribute('aria-describedby'); }
    setDirty(!!root.current?.querySelector('form[data-inline-dirty=true]'));
  }
  function prepare(form: HTMLFormElement, submitter?: HTMLElement | null) {
    failedForm.current = form;
    if (dirty && !form.closest('.cr-preparation')) { setError('Save preparation changes before creating another report or revised version.'); return; }
    const invalid = [...form.querySelectorAll<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>('input,select,textarea')].filter(input => !input.validity.valid);
    if (invalid.length) {
      invalid.forEach((input, index) => {
        input.setAttribute('aria-invalid', 'true');
        const container = input.closest('label') || input.parentElement;
        container?.querySelector('.cr-field-error')?.remove();
        const note = document.createElement('small'); note.className = 'cr-field-error'; note.id = `report-error-${index}`; note.textContent = input.validationMessage;
        container?.append(note); input.setAttribute('aria-describedby', note.id);
        const details = input.closest('details'); if (details) details.open = true;
      });
      setError('Complete the highlighted fields before saving.'); invalid[0].focus(); return;
    }
    const sources = form.querySelectorAll('input[name=activity_id],input[name=source_report_id]');
    if (sources.length && !form.querySelector('input[name=activity_id]:checked,input[name=source_report_id]:checked')) { setError('Select at least one source record before creating or updating this report.'); return; }
    const body = new FormData(form);
    if (submitter instanceof HTMLButtonElement && submitter.name) body.append(submitter.name, submitter.value);
    if (form.action.endsWith('/endorse') && dirty) { setError('Save all changed preparation sections before endorsing.'); return; }
    return {form, body};
  }
  async function save(form?: HTMLFormElement, submitter?: HTMLElement | null) {
    if (sending.current) return;
    const forms = form ? [form] : [...root.current!.querySelectorAll<HTMLFormElement>('.cr-preparation form[data-inline-dirty=true]')];
    const requests = [];
    for (const section of forms) {
      const request = prepare(section, submitter);
      if (!request) return;
      requests.push(request);
    }
    if (!requests.length) return;
    let completed = 0;
    sending.current = true; setBusy(true); setError(''); setSuccess('');
    try {
      for (const {form, body} of requests) {
        failedForm.current = form;
        const response = await fetch(form.action, {method: 'POST', body, credentials: 'same-origin', headers: {Accept: 'application/json'}});
        const result = await response.json().catch(() => ({}));
        if (response.status === 401 || response.redirected && !result.redirect_url) throw new Error('Sign in again before saving. Your entered values are retained.');
        if (!response.ok || !result.redirect_url) throw new Error(result.error || 'Could not save this report. Your entered values are retained.');
        const next = new URL(location.href), destination = new URL(result.redirect_url, location.href);
        next.searchParams.set('record', String(result.record_id || destination.searchParams.get('record')));
        next.searchParams.delete('rtab');
        form.dataset.inlineDirty = 'false';
        originals.current.set(form, formSignature(form));
        setDirty(!!root.current?.querySelector('form[data-inline-dirty=true]'));
        completed++;
        failedForm.current = null;
        setSuccess(`${result.status === 'endorsed' ? 'Endorsed and frozen' : form.action.endsWith('/revise') ? 'Revised draft created' : 'Saved successfully'} · v${result.version || ''}`);
        if (next.href !== location.href) {
          window.history.pushState(null, '', next); window.dispatchEvent(new PopStateEvent('popstate'));
        }
      }
      if (completed > 1) setSuccess(`Saved ${completed} report sections.`);
    } catch (failure) {
      setSuccess('');
      const partial = completed ? `Saved ${completed} of ${requests.length} sections. Remaining changes are unsaved. ` : '';
      setError(partial + (failure instanceof TypeError ? 'Could not reach the server. Your entered values and selected files are retained. Retry when connected.' : (failure as Error).message));
      requestAnimationFrame(() => feedback.current?.focus());
    } finally { sending.current = false; setBusy(false); if (completed) onRefresh(); }
  }
  function submit(event: FormEvent<HTMLDivElement>) {
    const form = event.target as HTMLFormElement;
    if (form.method !== 'post') return;
    event.preventDefault(); event.stopPropagation(); void save(form, (event.nativeEvent as SubmitEvent).submitter);
  }
  function link(id: number) { const next = new URL(location.href); next.searchParams.set('record', String(id)); next.searchParams.delete('rtab'); return next.href; }
  function mutation(action: string, label: string, disabled = false) {
    return <form method="post" action={action}><input type="hidden" name="csrf_token" value={csrf} /><button type="submit" className="cr-primary" disabled={disabled || busy}>{label}</button></form>;
  }
  function table(rows: Report[], name: string) {
    return <div className="cr-table" tabIndex={0} role="region" aria-label={name}><table><thead><tr>{['Report reference', name === 'Project reports' ? 'Project & campus' : 'Period & campus', 'Version', 'Status', 'Coverage', 'Action'].map(label => <th key={label} scope="col">{label}</th>)}</tr></thead><tbody>
      {rows.length ? rows.map(row => <tr key={row.id} className={report?.id === row.id ? 'is-selected' : ''}><th scope="row"><a href={link(row.id)}>{row.reference}</a></th><td>{row.scope === 'project' ? row.title : `${row.quarter ? `Q${row.quarter}` : 'Annual'} ${row.year}`} · {row.campus}</td>
        <td>v{row.version}<small>{status(row) === 'superseded' ? 'Historical version' : row.replaces_version ? `Replaces v${row.replaces_version}` : status(row) === 'returned' ? 'Returned · Read-only' : status(row) === 'draft' ? 'Current draft' : 'Endorsed · Read-only'}</small></td>
        <td><span className={`cr-badge ${released(row) ? 'is-ok' : status(row) === 'returned' ? 'is-error' : ''}`}>{row.status}</span></td><td>{row.item_count} included{row.exclusion_count ? ` · ${row.exclusion_count} excluded` : ''}</td>
        <td>{status(row) === 'returned' && !row.revised_draft && row.revise_url ? mutation(row.revise_url, 'Create revised draft') : <a className={`cr-button ${status(row) === 'draft' ? 'cr-primary' : status(row) === 'returned' ? 'is-warning' : ''}`} href={link(row.revised_draft?.id || row.id)}>{status(row) === 'draft' ? row.replaces_version ? `Resume revised draft (v${row.version})` : 'Resume draft' : status(row) === 'returned' ? row.revised_draft ? `Resume revised draft (v${row.revised_draft.version})` : 'Review return' : status(row) === 'superseded' ? 'View historical version' : 'View endorsed version'}</a>}</td></tr>) : <tr><td colSpan={6}>No reports for this section in {year}.</td></tr>}
    </tbody></table></div>;
  }
  const prep = data.preparation;
  const incomplete = prep?.requirements?.filter(row => type === 'project' ||
    (type === 'quarterly' && row.quarter === (quarter || 4))) || [];
  return <div ref={root} className="cr-workspace" onSubmitCapture={submit} onInputCapture={markDirty} onChangeCapture={markDirty}>
    <header><p>{data.campus_name} · {year} reporting year</p><h1>Reports &amp; analytics</h1><p>Manage {data.campus_name} accomplishment reports, endorse versions, and inspect annual report history separately.</p></header>
    <nav className="cr-tabs" aria-label="Report sections"><a href={backUrl} aria-current="page">Reports</a><a href={data.analytics_url}>Analytics</a></nav>
    {prep && <section className="cr-create"><div className="cr-section-head"><div><h2>Create campus report</h2><p>Target period: {year} · {type === 'quarterly' ? period : type === 'annual' ? 'Full year' : 'Project'}. Selecting a type previews its scope without creating a draft.</p></div>
      {draft ? <a className="cr-button cr-primary" href={link(draft.id)}>Resume {type === 'quarterly' ? period : 'annual'} draft</a>
        : existingAnnual ? <a className="cr-button cr-primary" href={link(existingAnnual.id)}>Open annual report</a>
        : existingQuarter ? <a className="cr-button cr-primary" href={link(existingQuarter.id)}>Open Q{existingQuarter.quarter} report</a>
        : type === 'quarterly' && <form method="post" action={prep.quarterly_url}><input type="hidden" name="csrf_token" value={csrf} /><input type="hidden" name="year" value={year} /><input type="hidden" name="quarter" value={quarter || 4} /><button type="submit" className="cr-primary" disabled={busy}>Create {quarter ? period : 'Q4'} report</button></form>}</div>
      <div className="cr-types" role="group" aria-label="Report type">{([['quarterly', 'Quarterly accomplishment', 'Q1–Q4', 'Consolidates completed activities for the selected quarter. Drafts remain campus-private until endorsed.'], ['annual', 'Annual accomplishment', 'Full cycle', 'Distinct annual summary across endorsed quarterly accomplishments for the selected reporting year.'], ['project', 'Project / special activity', 'Project', 'Standalone report for a multi-session extension project or special partner deliverable.']] as const).map(([value, title, tag, text]) => <button type="button" key={value} aria-pressed={type === value} onClick={() => { const form = root.current?.querySelector('.cr-create-fields[data-inline-dirty=true]'); if (!form || window.confirm('Change report type? Unsaved creation fields will be lost.')) setType(value); }}><strong>{title}<span className="cr-badge">{tag}</span></strong><span>{text}</span></button>)}</div>
      {incomplete.length > 0 && <details className="cr-incomplete">
        <summary>Activities missing attendance or evidence ({incomplete.length})</summary>
        <p>These activities stay out of new reports until all requirements are met.</p>
        <Requirements rows={incomplete} />
      </details>}
      {!draft && !existingAnnual && type !== 'quarterly' && <form key={type} method="post" action={type === 'annual' ? prep.annual_url : prep.project_url} className="cr-create-fields"><input type="hidden" name="csrf_token" value={csrf} /><input type="hidden" name="year" value={year} />
        {<><label>{type === 'project' ? 'Project title' : 'Annual report title'}<input name="title" required maxLength={200} defaultValue={type === 'annual' ? `${year} ${data.campus_name} Annual Accomplishment Report` : ''} /></label><fieldset><legend>{type === 'project' ? 'Completed campus activities with attendance and evidence' : 'Current endorsed quarterly sources'}</legend>{(type === 'project' ? prep.activities : prep.reports).map(row => <label key={row.id}><input type="checkbox" name={type === 'project' ? 'activity_id' : 'source_report_id'} value={row.id} />{row.title}</label>)}{!(type === 'project' ? prep.activities : prep.reports).length && <p>{type === 'project' ? 'No completed activities with full attendance and evidence for this year.' : 'No endorsed quarterly reports for this year.'}</p>}</fieldset></>}
        <button className="cr-primary" disabled={busy} type="submit">Create {type} report</button></form>}
    </section>}
    <form className="cr-filters" onSubmit={apply} aria-label="Report filters"><label>Year<select name="year" defaultValue={year}>{Array.from(new Set([year - 1, year, year + 1])).sort((a,b)=>b-a).map(value => <option key={value}>{value}</option>)}</select></label><label>Period<select name="quarter" defaultValue={quarter}>{[4,3,2,1,0].map(q => <option key={q} value={q}>{q ? `Q${q} (${['','Jan–Mar','Apr–Jun','Jul–Sep','Oct–Dec'][q]})` : 'Annual'}</option>)}</select></label><button className="cr-primary" type="submit">Apply filters</button><span className="cr-badge">{period} {year}: {data.deadline.label}</span></form>
    {success && <div className="cr-notice is-ok" role="status">{success}</div>}
    <div className="cr-metrics">{[
      ['Selected quarter drafts', selectedRows.filter(row=>status(row)==='draft').length, 'Campus-private · not visible to the Director'],
      [`Endorsed (${year})`, data.annual_progress?.endorsed_reports ?? 0, 'Current endorsed quarterly versions'],
      ['Endorsed activities / annual commitment', data.annual_progress?.target == null ? 'Not recorded' : `${data.annual_progress.actual} / ${data.annual_progress.target}`, 'Distinct activities from current endorsed quarterly versions only. Annual/project copies excluded.'],
      ['Deadline status', data.deadline.configured ? `${data.deadline.overdue ? 'Overdue · ' : ''}${data.deadline.label}` : 'Not configured', data.deadline.reference || `No dated reference recorded for ${year} ${period}`],
    ].map(([title,value,note], index) => <section key={title}><h2>{title}<span className={`cr-badge ${index === 1 || index === 3 && data.deadline.configured ? 'is-ok' : ''}`}>{['Draft', 'Endorsed', `${year} annual`, data.deadline.configured ? data.deadline.overdue ? 'Overdue' : 'Configured' : 'Not configured'][index]}</span></h2><strong>{value}</strong><p>{note}</p></section>)}</div>
    <section><h2>Selected period: {period} {year} campus accomplishment report</h2><p>Matches the selected quarter and year. A draft is not an official accomplishment.</p>{table(quarter ? selectedRows : annual, 'Selected period reports')}<div className="cr-table-note"><span>Drafts stay campus-private until endorsed.</span><span>Version-freezing applies at endorsement.</span></div></section>
    <section><h2>Earlier quarterly accomplishment reports — {year}</h2><p>Quarters earlier than the selected quarter in the selected year.</p>{table(quarterly.filter(row => !!row.quarter && row.quarter < (quarter || 5)), 'Earlier quarterly reports')}</section>
    <section><h2>Annual accomplishment reports</h2><p>Distinct from quarterly accomplishment reports.</p>{table(annual, 'Annual reports')}</section>
    <section><h2>Project accomplishment reports</h2><p>Standalone reports for multi-session extension projects and partner engagements.</p>{table(projects, 'Project reports')}</section>
    <details className="cr-history"><summary>Superseded report versions (history · {history.length})</summary>{table(history, 'Historical reports')}</details>
    {report ? <section className="cr-detail" key={report.id} aria-label="Selected campus report"><header><a href={backUrl}>× Close report details</a> <code>{report.reference} · v{report.version}</code> <span className={`cr-badge ${released(report) ? 'is-ok' : status(report)==='returned' ? 'is-error' : ''}`}>{report.status}</span>
      <h2>{report.title}</h2><p>{report.quarter ? `Q${report.quarter}` : report.scope === 'project' ? 'Project' : 'Annual'} {report.year} · {report.campus} · {included.length} included{report.replaces_version ? ` · Replaces v${report.replaces_version}` : ''}</p><span className="cr-badge">List filter preserved: {year} · {period}</span><p className="cr-record-deadline">Report deadline: {report.deadline.label}{report.deadline.reference ? ` · ${report.deadline.reference}` : ''}</p></header>
      {error && <div ref={feedback} tabIndex={-1} className="cr-notice is-error" role="alert">{error}{failedForm.current && <button type="button" className="cr-button" disabled={busy} onClick={()=>void save(failedForm.current!)}>Retry</button>}</div>}
      {busy && <div role="status" className="cr-notice">Saving… Duplicate submissions are disabled until completion.</div>}
      {report.return_reason && <section className="cr-notice is-error"><h3>{editable ? 'Original Director return reason' : 'Director return reason (historical record)'}</h3><p>{report.return_reason}</p></section>}
      {frozen ? <div className="cr-notice is-ok">{status(report)==='superseded' ? 'Historical version — read-only.' : 'Endorsed & frozen — read-only.'} Saved figures and evidence references are retained.</div> : editable && <section id="cr-checks" tabIndex={-1}><h3>Readiness &amp; evidence checks</h3><ul className="cr-checks">{checks.map((check,index) => <li key={index} className={check.ok ? 'is-ok' : 'is-warning'}><span>{check.ok ? '✓' : '○'} {check.label}</span><a href={check.section === 'activities' ? '#cr-requirements' : `#cr-${check.section}`}>Open {check.section}</a></li>)}</ul>
        <div id="cr-requirements" className="cr-requirements" tabIndex={-1}>
          <Requirements rows={requirements} />
          <a href="#cr-included">Review included activities</a>
          {report.include_url && <a href="#cr-activities">Add activities ({report.eligible_activities.length})</a>}
          <a href="#cr-preview">Review totals</a>
        </div>
      </section>}
      <section id="cr-included" tabIndex={-1}><h3>Included accomplishments ({included.length})</h3><div className="cr-table" tabIndex={0} role="region" aria-label="Included accomplishments"><table><thead><tr>{['Reference','Activity','Unit','Evidence & status','Section link'].map(label=><th scope="col" key={label}>{label}</th>)}</tr></thead><tbody>{included.length ? included.map(item=><tr key={item.id}><td><code>{item.reference}</code></td><td>{item.title}</td><td>{item.unit || (frozen ? 'Not recorded in snapshot' : 'Not recorded')}</td><td>{frozen ? 'Frozen evidence references' : item.readiness_note || 'See readiness checks'}{Object.values(item.evidence_versions || {}).map((document,index)=><small key={index}>{document.name || 'Document'} · v{document.version || 1}</small>)}</td><td><a href={item.activity_url}>Open current activity record</a></td></tr>):<tr><td colSpan={5}>No included activities.</td></tr>}</tbody></table></div></section>
      {editable && <fieldset disabled={busy} className="cr-preparation"><legend>Report preparation</legend>{dirty && <div className="cr-notice is-warning">Unsaved changes. <button className="cr-button" type="button" disabled={busy} onClick={() => void save()}>Save all changes</button></div>}

        {editor}
        <section id="cr-activities"><h3>Include additional ready activities</h3>{report.include_url && (report.eligible_activities.length ? <form method="post" action={report.include_url}><input type="hidden" name="csrf_token" value={csrf} />{report.eligible_activities.map(row=><label key={row.id}><input type="checkbox" name="activity_id" value={row.id} />{row.reference} · {row.title}</label>)}<button type="submit" className="cr-button">Include selected activities</button></form> : <p>No additional ready activities in this quarter.</p>)}<a href={`/workspaces/activities?year=${report.year}&view=react`}>Review campus activities</a></section>
        <section className="report-preview" id="cr-preview" tabIndex={-1} aria-live="polite">
          <h3>Endorsement preview</h3>
          {dirty ? <p>Save changes to refresh the totals.</p> : report.preview && <>
            <Figures totals={report.preview} excluded={report.exclusions.length} />
            {report.exclusions.map(row => <p key={row.activity_id}>Excluded · {report.items.find(item => item.activity_id === row.activity_id)?.title || row.activity_id} — {row.reason}</p>)}
            {report.attendance_lock_ms != null && <p>Attendance can still change until midnight Philippine time.</p>}
          </>}
          {checks.some(check => !check.ok) && <a className="cr-preview-link" href="#cr-checks">Review outstanding checks</a>}
        </section>
        <div className="cr-endorse">{dirty && <button type="button" className="cr-button" disabled={busy} onClick={() => void save()}>Save all changes</button>}<p>{checks.every(check=>check.ok) && !dirty ? 'Saved draft is ready for endorsement. Endorsement freezes this version.' : 'Endorsement blocked: save changes and resolve the readiness checks above.'}</p>{report.actions.endorse && mutation(report.actions.endorse, report.replaces_version ? 'Endorse revised version' : 'Endorse report', dirty || !checks.length || checks.some(check=>!check.ok))}</div>
      </fieldset>}
      {status(report)==='returned' && <div className="cr-notice"><p>This returned version is read-only. Correct and save a revised draft, then endorse it separately.</p>{report.revised_draft ? <a className="cr-button cr-primary" href={link(report.revised_draft.id)}>Resume revised draft (v{report.revised_draft.version})</a> : report.actions.revise && mutation(report.actions.revise,'Create revised draft')}</div>}
      <details className="cr-history"><summary>Version history &amp; endorsement record</summary><p>Endorsed by {report.endorsed_by || 'Not recorded'} · {report.endorsed_on ? new Intl.DateTimeFormat('en-PH',{dateStyle:'medium'}).format(new Date(report.endorsed_on)) : 'No endorsement date recorded'}</p>{table(directory.filter(row=>row.reference===report.reference),'Report versions')}</details>
    </section> : <section className="cr-placeholder"><h2>Select a report to open its details.</h2><p>Choose a quarterly, annual, project or historical report above.</p><span className="cr-badge">List filter: {year} · {period}</span></section>}
    {!report && error && <div ref={feedback} className="cr-notice is-error" role="alert" tabIndex={-1}>{error}{failedForm.current && <button className="cr-button" onClick={()=>void save(failedForm.current!)} disabled={busy}>Retry</button>}</div>}
    {!report && busy && <p role="status">Creating report…</p>}
  </div>;
}
