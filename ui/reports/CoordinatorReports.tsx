import { readableRequirement } from '../shared/evidenceLabels';
import { focusStep } from '../shared/focusStep';
import { correctionPresets, focusCorrection } from './correctionPresets';
import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { SelectEligible } from '../shared/SelectEligible';
import { Figures } from './Reconciliation';
import type { Workspace, Report, ActivityRequirement, RecoveryEntries } from './main';
import { EndorsementSummary, resultRows, missingReasonKinds, reasonFieldId, type EndorsementEdits } from './EndorsementSummary';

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
    {row.evidence.map(gap => <p key={gap}>{readableRequirement(gap)}</p>)}
    {row.missing > 0 && <a href={row.attendance_url}>{row.locked ? 'View locked attendance' : 'Record attendance'} ({row.missing} unmarked)</a>}
    {row.evidence.length > 0 && <a href={row.evidence_url}>Review documents ({row.evidence.length})</a>}
  </li>)}</ul>;
}

function ActivitySelection({report, csrf}: {report: NonNullable<Workspace['selected']>; csrf: string}) {
  const [selected, setSelected] = useState<number[]>([]);
  const form = useRef<HTMLFormElement>(null);
  const rows = report.eligible_activities;
  return <form ref={form} method="post" action={report.include_url!} onInput={event =>
    setSelected(new FormData(event.currentTarget).getAll('activity_id').map(Number))}>
    <input type="hidden" name="csrf_token" value={csrf} />
    <SelectEligible ids={rows.map(row => row.id)} selected={selected} label="eligible activities"
      className="cr-button" change={ids => {
        const controls = form.current!.querySelectorAll<HTMLInputElement>('input[name=activity_id]');
        controls.forEach(input => { input.checked = ids.includes(Number(input.value)); });
        setSelected(ids);
        controls[0].dispatchEvent(new Event('input', {bubbles:true}));
      }} />
    {rows.map(row => <label key={row.id}><input type="checkbox" name="activity_id" value={row.id} />
      {row.reference} · {row.title}</label>)}
    {!!selected.length && <div role="status"><strong>{selected.length} {selected.length === 1 ? 'activity' : 'activities'} selected for this draft</strong>
      <ul>{rows.filter(row => selected.includes(row.id)).map(row => <li key={row.id}>{row.title}</li>)}</ul>
    </div>}
    <button type="submit" disabled={!selected.length} className="cr-button">Include selected activities</button>
  </form>;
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
  function checkList(complete: boolean) {
    const entries = checks.filter(check => check.ok === complete);
    return entries.length ? <ul className="cr-checks">{entries.map((check,index) =>
      <li key={index} className={complete ? 'is-ok' : 'is-warning'}>
        <span>{check.label}</span>
        <a href={check.section === 'activities' ? '#cr-requirements' : '#cr-' + check.section}>Open {check.section}</a>
      </li>)}</ul> : null;
  }
  const requirements = report?.requirements || [];
  const editable = report?.status === 'Draft';
  const lastReport = useRef<number | null>(null);
  useEffect(() => {
    if (report) {
      lastReport.current = report.id;
    } else if (!filters.record && lastReport.current !== null) {
      const row = root.current?.querySelector<HTMLAnchorElement>(`[data-report-link="${lastReport.current}"]`);
      lastReport.current = null;
      focusStep(row);
    }
  }, [report, filters.record]);
  const requested = correctionPresets.filter(item => report?.return_reason?.includes(item.note));
  const frozen = report && ['endorsed', 'submitted', 'superseded'].includes(status(report));
  const included = report?.items.filter(item => !report.exclusions.some(row => row.activity_id === item.activity_id)) || [];
  const hasSuggestedResults = report?.impact_suggestion?.automatic || report?.reported_volunteer_suggestion != null || !!report?.terminal_actual_suggestion
    || Object.keys(report?.supporting_suggestions ?? {}).length > 0
    || (report && resultRows.some(([, key]) => report.expected[key] == null && report.expected_defaults?.[key]));
  const hasSuggestedItems = included.some(item => report?.terminal_items?.[item.id]);
  const counts = included.map(item => item.beneficiary_encounters ?? report?.terminal_items?.[item.id]?.encounters);
  const preview = hasSuggestedItems && report?.preview ? {
    ...report.preview,
    conducted_count: included.filter(item => item.conducted || report.terminal_items?.[item.id]?.role === 'conducted').length,
    participated_count: included.filter(item => item.participated || report.terminal_items?.[item.id]?.role === 'participated').length,
    beneficiary_encounters: counts.every(value => value != null) ? counts.reduce((sum, value) => sum + value, 0) : null,
  } : report?.preview;
  const saveAndEndorse = (dirty || hasSuggestedResults || hasSuggestedItems) && report?.scope === 'quarterly' && Boolean(report.draft_url);

  useEffect(() => { setDirty(false); setError(''); failedForm.current = null; }, [report?.id]);
  const recoveryKey = editable && report?.draft_owner && report.draft_revision
    ? ['psu-draft',report.draft_owner,report.id,report.draft_revision].join('-') : '';
  const [backup, setBackup] = useState('');
  const [endorsementEdits, setEndorsementEdits] = useState<EndorsementEdits | null>(null);
  const reviewFrame = useRef(0);
  useLayoutEffect(() => () => cancelAnimationFrame(reviewFrame.current), [report?.draft_revision]);

  function updateEndorsementSummary() {
    if (report?.scope !== 'quarterly' || !editable) return;
    cancelAnimationFrame(reviewFrame.current);
    reviewFrame.current = requestAnimationFrame(() => {
      if (!root.current || sending.current) return;
      function editedForm(id: string) {
        const form = root.current?.querySelector<HTMLFormElement>(`#${id} form[data-inline-dirty="true"]`);
        return form ? new FormData(form) : undefined;
      }
      const activities = new Map<number, FormData>();
      root.current.querySelectorAll<HTMLFormElement>('form[data-report-item][data-inline-dirty=true]').forEach(form => {
        activities.set(Number(form.dataset.reportItem), new FormData(form));
      });
      setEndorsementEdits({ revision: report?.draft_revision, activities, exclusions: editedForm('cr-exclusions'),
        additions: editedForm('cr-activities'),
        results: editedForm('cr-results'), forms: editedForm('cr-forms') });
    });
  }

  const recovery = useRef({timer: 0, token: null as string | null, pending: Promise.resolve(), restoring: false});
  function sectionName(form: HTMLFormElement) {
    const base = new URL(report!.draft_url!, location.href).pathname.replace(/draft$/, '');
    return new URL(form.action).pathname.slice(base.length);
  }

  function storePrivate(entries: RecoveryEntries) {
    const state = recovery.current;
    const send = async () => {
      const response = await fetch(report!.recovery_url!, {
        method: 'POST', credentials: 'same-origin', redirect: 'error',
        headers: {'Content-Type':'application/json', Accept:'application/json', 'X-CSRFToken':csrf},
        body: JSON.stringify({revision: report!.draft_revision, token:state.token, entries})
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Private autosave failed. Save changes before leaving.');
      state.token = result.token;
    };
    const task = state.pending.then(send);
    state.pending = task.catch(() => {});
    return task;
  }

  function backupDraft() {
    if (!recoveryKey || !root.current || !report?.recovery_url || sending.current) return;
    const state = recovery.current;
    clearTimeout(state.timer);
    const sections = [...root.current.querySelectorAll<HTMLFormElement>('.cr-preparation form[data-inline-dirty=true]')];
    const entries: RecoveryEntries = sections.map(form => [sectionName(form), [...new FormData(form)].filter(
      (pair): pair is [string,string] => pair[0] !== 'csrf_token' && typeof pair[1] === 'string')]);
    try {
      if (entries.length) sessionStorage.setItem(recoveryKey, JSON.stringify(entries));
      else sessionStorage.removeItem(recoveryKey);
    } catch { /* Account recovery works without browser storage. */ }
    setBackup('Saving private edits…');
    const timer = window.setTimeout(async () => {
      try {
        await storePrivate(entries);
        if (state !== recovery.current || state.timer !== timer) return;
        try { sessionStorage.removeItem(recoveryKey); } catch { /* Storage unavailable. */ }
        setBackup(entries.length ? 'Autosaved to your account. Save all changes to update the shared draft. Reselect files after reopening.' : '');
      } catch (error) {
        if (state === recovery.current && state.timer === timer) {
          setBackup(error instanceof TypeError || error instanceof SyntaxError
            ? 'Private autosave failed. Check your connection and save before leaving.' : (error as Error).message);
        }
      }
    }, 750);
    state.timer = timer;
  }

  useEffect(() => {
    const state = {timer:0, token:report?.recovery?.token || null, pending:Promise.resolve(), restoring:false};
    recovery.current = state;
    return () => clearTimeout(state.timer);
  }, [recoveryKey]);

  useEffect(() => {
    setBackup('');
    if (!recoveryKey || !root.current) return;
    recovery.current.restoring = true;
    try {
      let saved = null;
      try { saved = sessionStorage.getItem(recoveryKey); } catch { /* Use account recovery. */ }
      if (!saved && !report?.recovery) return;
      const entries = new Map<string, [string,string][]>(saved ? JSON.parse(saved) : report!.recovery!.entries);
      for (const form of root.current.querySelectorAll<HTMLFormElement>('.cr-preparation form')) {
        const values = entries.get(sectionName(form)) || entries.get(form.action);
        if (!values) continue;
        const fields = new URLSearchParams(values);
        const savedTerminal = fields.get('terminal_item_source');
        const changedTerminal = savedTerminal && new FormData(form).get('terminal_item_source') !== savedTerminal;
        const attendanceSource = form.elements.namedItem('volunteer_attendance_suggestion');
        const recoveredSource = fields.get('volunteer_attendance_suggestion');
        if (recoveredSource && recoveredSource === fields.get('actual.reported_volunteers')
            && (!(attendanceSource instanceof HTMLInputElement) || attendanceSource.value !== recoveredSource)) {
          fields.delete('actual.reported_volunteers');
        } else if (attendanceSource instanceof HTMLInputElement && recoveredSource === '') {
          attendanceSource.value = '';
        }
        for (const [name, source] of values) {
          if (name.endsWith('.suggested') && source) {
            const kind = name.split('.')[1];
            const suggestion = report?.reason_suggestions?.[kind];
            const status = `forms.${kind}.status`;
            const reason = `forms.${kind}.reason`;
            if (!suggestion || suggestion.status !== fields.get(status) || suggestion.reason !== source) {
              fields.delete(status);
              if (fields.get(reason) === source) fields.delete(reason);
              continue;
            }
            const marker = form.elements.namedItem(name);
            if (marker instanceof HTMLInputElement) marker.value = source;
          }
          const prefix = name.startsWith('evidence_source.') ? 'evidence_source.' : 'terminal_actual_source.';
          if (!name.startsWith(prefix)) continue;
          const current = form.elements.namedItem(name);
          if (source && current instanceof HTMLInputElement && current.dataset.correctionSource === source) {
            current.value = source;
          }
          if (source && (!(current instanceof HTMLInputElement) || current.value !== source)) {
            fields.delete(`actual.${name.slice(prefix.length)}`);
          } else if (current instanceof HTMLInputElement && !source) {
            current.value = '';
          }
        }
        for (const input of [...form.querySelectorAll<HTMLInputElement | HTMLSelectElement>('input,select')]) {
          if (!input.name || ['file','hidden'].includes(input.type)) continue;
          if (changedTerminal && (input.name === 'conducted' || input.name === 'participated'
              || input.name.endsWith('.beneficiary_encounters'))) continue;
          if (input instanceof HTMLInputElement && input.type === 'checkbox') {
            input.checked = fields.getAll(input.name).includes(input.value);
          } else if (fields.has(input.name)) {
            input.value = fields.get(input.name)!;
            if (input.name.endsWith('.reuse') || input.name.endsWith('.status'))
              input.dispatchEvent(new Event('change', {bubbles:true}));
          }
        }
        form.dispatchEvent(new Event('draft:restored'));
        form.dataset.inlineDirty = String(formSignature(form) !== originals.current.get(form));
        if (form.action.endsWith('/include-activities')) form.querySelector('input[name=activity_id]')?.dispatchEvent(new Event('input', {bubbles:true}));
      }
      setDirty(!!root.current.querySelector('form[data-inline-dirty=true]'));
      updateEndorsementSummary();
      setBackup('Recovered private edits. Check your selections and reselect any uploads before saving.');
      if (saved) queueMicrotask(backupDraft);
    } catch { setBackup('Could not recover private edits.'); }
    finally { recovery.current.restoring = false; }
  }, [recoveryKey]);



  useEffect(() => {
    const delay = report?.attendance_lock_ms;
    if (!delay || delay > 2147483647 || dirty || busy) return;
    const timer = window.setTimeout(onRefresh, delay);
    return () => window.clearTimeout(timer);
  }, [report, dirty, busy]);

  useEffect(() => {
    const source = Number(new URLSearchParams(location.search).get('activity'));
    if (!report && !filters.record && source && quarter) {
      return focusStep(root.current?.querySelector('.cr-create .cr-section-head .cr-primary'), 'center');
    }
    if (!report || String(report.id) !== filters.record) return;

    const firstRequest = requested.find(item => item.field);
    const correction = editable && firstRequest
      ? root.current?.querySelector<HTMLInputElement>(`[name="${firstRequest.field}"]`) : null;
    if (correction && firstRequest) return focusCorrection(correction, report.correction?.original[firstRequest.field.slice('actual.'.length)]);
    const activity = root.current?.querySelector<HTMLInputElement>(`#cr-activities input[name="activity_id"][value="${source}"]`);
    if (activity) return focusStep(activity);
    const section = root.current?.querySelector<HTMLElement>('.cr-detail');
    if (!section) return;
    if (editable && report.impact_suggestion?.automatic && !source && !location.hash
        && window.matchMedia('(min-width: 1024px)').matches) {
      // Let form decisions and recovered edits settle before choosing the review field.
      const frame = requestAnimationFrame(() => {
        const review = section.querySelector<HTMLInputElement>('#cr-recommendations');
        if (review && review.value === report.impact_suggestion?.value && !nextRequirement())
          focusStep(review);
        else focusStep(section, 'start');
      });
      return () => cancelAnimationFrame(frame);
    }
    focusStep(section, 'start');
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
      if (!window.confirm('Leave this report? Only changes saved to the server are available outside this tab.')) { event.stopImmediatePropagation(); window.history.pushState(null, '', current); }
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
      if (!window.confirm('Leave this report? Only changes saved to the server are available outside this tab.')) { event.preventDefault(); event.stopPropagation(); }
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
    if (form.closest('.cr-preparation') && !recovery.current.restoring) queueMicrotask(backupDraft);
    setSuccess('');
    if (input.validity?.valid) {
      input.removeAttribute('aria-invalid');
      const errorNote = input.parentElement?.querySelector('.cr-field-error');
      if (errorNote) {
        errorNote.remove();
        if (input.getAttribute('aria-describedby') === errorNote.id) input.removeAttribute('aria-describedby');
      }
    }
    setDirty(!!root.current?.querySelector('form[data-inline-dirty=true]'));
    if (form.closest('#cr-results, #cr-forms, #cr-exclusions, #cr-activities, [data-report-item]')) updateEndorsementSummary();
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
      setError('Complete the highlighted fields before saving.'); focusStep(invalid[0]); return;
    }
    const sources = form.querySelectorAll('input[name=activity_id],input[name=source_report_id]');
    if (sources.length && !form.querySelector('input[name=activity_id]:checked,input[name=source_report_id]:checked')) { setError('Select at least one source record before creating or updating this report.'); return; }
    const body = new FormData(form);
    if (submitter instanceof HTMLButtonElement && submitter.name) body.append(submitter.name, submitter.value);
    if (form.action.endsWith('/endorse') && dirty) { setError('Save all changed preparation sections before endorsing.'); return; }
    return {form, body};
  }
  async function save(form?: HTMLFormElement, submitter?: HTMLElement | null, endorse = false) {
    if (sending.current) return;
    const batch = !form || !!form.closest('.cr-preparation');
    const forms = !batch && form ? [form] : [...root.current!.querySelectorAll<HTMLFormElement>('.cr-preparation form[data-inline-dirty=true]')];
    if (endorse && hasSuggestedResults) {
      const results = root.current?.querySelector<HTMLFormElement>('#cr-results form');
      if (results && !forms.includes(results)) forms.push(results);
    }
    if (!form && hasSuggestedItems) {
      const exclusions = forms.find(section => section.closest('#cr-exclusions'));
      const excluded = new FormData(exclusions).getAll('exclusion.activity_id').map(Number);
      for (const item of included) {
        if (excluded.includes(item.activity_id)) continue;
        const section = root.current?.querySelector<HTMLFormElement>(`form[data-report-item="${item.id}"][data-suggested]`);
        if (section && !forms.includes(section)) forms.push(section);
      }
    }
    if (batch && form && (!forms.length || (form.dataset.suggested && !forms.includes(form)))) forms.push(form);
    const requests = [];
    for (const section of forms) {
      const request = prepare(section, submitter);
      if (!request) {
        if (endorse) failedForm.current = null;
        return;
      }
      requests.push(request);
    }
    if (!requests.length) return;
    if (endorse && report) {
      const formEdits = requests.find(request => sectionName(request.form) === 'forms')?.body;
      const missing = missingReasonKinds(report, formEdits);
      if (missing.length) {
        failedForm.current = null;
        setError(`Add ${missing.length === 1 ? 'a reason' : 'reasons'} for ${missing.map(kind => report.form_labels[kind]).join(', ')} before endorsing.`);
        document.getElementById(reasonFieldId(missing[0]))?.focus();
        return;
      }
    }
    const body = batch ? new FormData() : requests[0].body;
    const action = batch ? report!.draft_url! : requests[0].form.action;
    if (batch) {
      body.set('csrf_token', csrf);
      body.set('revision', report!.draft_revision!);
      if (endorse) body.set('endorse_after_save', '1');
      for (const request of requests) {
        const section = sectionName(request.form);
        body.append('section', section);
        for (const [name, value] of request.body) {
          if (name !== 'csrf_token') body.append(section + ':' + name, value);
        }
      }
    }
    sending.current = true; setBusy(true); setError(''); setSuccess('');
    try {
      if (batch) {
        const state = recovery.current;
        clearTimeout(state.timer);
        state.timer = 0;
        await state.pending;
        body.set('recovery_token', state.token || '');
      }
      const response = await fetch(action, {method:'POST', body, credentials:'same-origin', headers:{Accept:'application/json'}});
      const result = await response.json().catch(() => ({}));
      if (response.status === 401 || response.redirected && !result.redirect_url) throw new Error('Sign in again before saving. Your entered values are retained.');
      if (!response.ok || !result.redirect_url) throw new Error(result.error || 'Could not confirm the save. Check the report before retrying.');
      for (const section of forms) {
        section.dataset.inlineDirty = 'false';
        originals.current.set(section, formSignature(section));
      }
      if (batch) {
        recovery.current.token = null;
        try { sessionStorage.removeItem(recoveryKey); } catch { /* Storage unavailable. */ }
        setBackup('');
      }
      setDirty(false); failedForm.current = null;
      setSuccess(result.status === 'endorsed' ? 'Endorsed and frozen' : action.endsWith('/revise') ? 'Revised draft opened' : 'Changes saved');
      const next = new URL(location.href);
      next.searchParams.set('record', String(result.record_id || new URL(result.redirect_url, location.href).searchParams.get('record')));
      if (action === new URL(prep?.quarterly_url || '', location.href).href)
        next.searchParams.set('quarter', String(body.get('quarter')));
      next.searchParams.delete('rtab');
      if (next.href !== location.href) {
        window.history.pushState(null, '', next); window.dispatchEvent(new PopStateEvent('popstate'));
      }
      onRefresh();
    } catch (failure) {
      if (endorse) {
        failedForm.current = null;
        requestAnimationFrame(backupDraft);
      }
      setError(failure instanceof TypeError ? 'Could not reach the server. Check your connection and retry.' : (failure as Error).message);
      requestAnimationFrame(() => feedback.current?.focus());
    } finally { sending.current = false; setBusy(false); if (batch && failedForm.current) requestAnimationFrame(backupDraft); }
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
      {rows.length ? rows.map(row => <tr key={row.id} className={report?.id === row.id ? 'is-selected' : ''}><th scope="row"><a data-report-link={row.id} href={link(row.id)}>{row.reference}</a></th><td>{row.scope === 'project' ? row.title : `${row.quarter ? `Q${row.quarter}` : 'Annual'} ${row.year}`} · {row.campus}</td>
        <td>v{row.version}<small>{status(row) === 'superseded' ? 'Historical version' : row.replaces_version ? `Replaces v${row.replaces_version}` : status(row) === 'returned' ? 'Returned · Read-only' : status(row) === 'draft' ? 'Current draft' : 'Endorsed · Read-only'}</small></td>
        <td><span className={`cr-badge ${released(row) ? 'is-ok' : status(row) === 'returned' ? 'is-error' : ''}`}>{row.status}</span></td><td>{row.item_count} included{row.exclusion_count ? ` · ${row.exclusion_count} excluded` : ''}</td>
        <td>{row.id !== report?.id && status(row) === 'returned' && !row.revised_draft && row.revise_url ? mutation(row.revise_url, 'Start correction') : <a className={`cr-button ${status(row) === 'draft' ? 'cr-primary' : status(row) === 'returned' ? 'is-warning' : ''}`} href={link(row.revised_draft?.id || row.id)}>{status(row) === 'draft' ? row.replaces_version ? 'Open correction draft' : 'Resume draft' : status(row) === 'returned' ? row.revised_draft ? `Fix and resubmit (v${row.revised_draft.version})` : 'Review return' : status(row) === 'superseded' ? 'View historical version' : 'View endorsed version'}</a>}</td></tr>) : <tr><td colSpan={6}>No reports for this section in {year}.</td></tr>}
    </tbody></table></div>;
  }
  const prep = data.preparation;
  const incomplete = prep?.requirements?.filter(row => type === 'project' ||
    (type === 'quarterly' && row.quarter === (quarter || 4))) || [];
  function nextRequirement() {
    const draft = root.current;
    if (!draft || !report) return;
    const forms = draft.querySelector<HTMLFormElement>('#cr-forms form');
    if (forms) {
      const values = new FormData(forms);
      for (const kind of report.form_kinds) {
        const key = `forms.${kind}.`;
        const decision = values.get(key + 'status');
        const field = (suffix: string) => ({
          target: forms.elements.namedItem(key + suffix) as HTMLElement,
          label: report.form_labels[kind] + ' ' + (suffix === 'status' ? 'decision' : suffix === 'reuse' ? 'document' : suffix),
        });
        if (!decision) return field('status');
        if (!String(values.get(key + 'reason') || '').trim()) return field('reason');
        const file = values.get(key + 'document');
        if (decision === 'required' && !report.form_urls[kind] && !values.get(key + 'reuse') &&
            !(file instanceof File && file.name)) {
          return field(values.has(key + 'reuse') ? 'reuse' : 'document');
        }
      }
    }
    const missing = [...draft.querySelectorAll<HTMLInputElement>('#cr-results input:required')]
      .find(input => !input.value.trim() || !input.validity.valid);
    if (missing) return { target: missing, label: missing.name.replace(/[._]/g, ' ') };
    for (const item of report.items) {
      const excluded = draft.querySelector<HTMLInputElement>(`[name="exclusion.activity_id"][value="${item.activity_id}"]`);
      if (excluded?.checked) {
        const reason = draft.querySelector<HTMLInputElement>(`[name="exclusion.reason.${item.activity_id}"]`);
        if (reason && !reason.value.trim()) return { target: reason, label: 'Exclusion reason' };
      }
    }
  }

  const [next, setNext] = useState<string>();
  useLayoutEffect(() => {
    if (!editable || report?.scope !== 'quarterly') return;
    setNext(nextRequirement()?.label);
  }, [editable, report?.id, report?.draft_revision, endorsementEdits, busy]);

  function goToRequirement() {
    const pending = nextRequirement();
    if (pending) return focusStep(pending.target);
    focusStep(root.current?.querySelector('#cr-endorsement-summary') || root.current?.querySelector('#cr-checks'), 'start');
  }

  const reportDirectory = <>
    {prep && <section className="cr-create"><div className="cr-section-head"><div><h2>Create campus report</h2><p>{year} · {type === 'quarterly' ? period : type === 'annual' ? 'Full year' : 'Project'}. Only your campus can see a draft until you endorse it.</p></div>
      {draft ? <a className="cr-button cr-primary" href={link(draft.id)}>Resume {type === 'quarterly' ? period : 'annual'} draft</a>
        : existingAnnual ? <a className="cr-button cr-primary" href={link(existingAnnual.id)}>Open annual report</a>
        : existingQuarter ? <a className="cr-button cr-primary" href={link(existingQuarter.id)}>Open Q{existingQuarter.quarter} report</a>
        : type === 'quarterly' && <form method="post" action={prep.quarterly_url}><input type="hidden" name="csrf_token" value={csrf} /><input type="hidden" name="year" value={year} /><input type="hidden" name="quarter" value={quarter || 4} /><button type="submit" className="cr-primary" disabled={busy}>Create {quarter ? period : 'Q4'} report draft</button></form>}</div>
      <div className="cr-types" role="group" aria-label="Report type">{([['quarterly', 'Quarterly accomplishment', 'Q1–Q4', 'Consolidates completed activities for the selected quarter. Drafts remain campus-private until endorsed.'], ['annual', 'Annual accomplishment', 'Full cycle', 'Distinct annual summary across endorsed quarterly accomplishments for the selected reporting year.'], ['project', 'Project / special activity', 'Project', 'Standalone report for a multi-session extension project or special partner deliverable.']] as const).map(([value, title, tag, text]) => <button type="button" key={value} aria-pressed={type === value} onClick={() => { const form = root.current?.querySelector('.cr-create-fields[data-inline-dirty=true]'); if (!form || window.confirm('Change report type? Unsaved creation fields will be lost.')) setType(value); }}><strong>{title}<span className="cr-badge">{tag}</span></strong><span>{text}</span></button>)}</div>
      {incomplete.length > 0 && <details className="cr-incomplete">
        <summary>Activities missing attendance or documents <span className="cr-missing-count">{incomplete.length}</span></summary>
        <p>Complete the items below to include these activities in a new report.</p>
        <Requirements rows={incomplete} />
      </details>}
      {!draft && !existingAnnual && type !== 'quarterly' && <form key={type} method="post" action={type === 'annual' ? prep.annual_url : prep.project_url} className="cr-create-fields"><input type="hidden" name="csrf_token" value={csrf} /><input type="hidden" name="year" value={year} />
        {<><label>{type === 'project' ? 'Project title' : 'Annual report title'}<input name="title" required maxLength={200} defaultValue={type === 'annual' ? `${year} ${data.campus_name} Annual Accomplishment Report` : ''} /></label><fieldset><legend>{type === 'project' ? 'Completed campus activities with attendance and evidence' : 'Current endorsed quarterly sources'}</legend>{(type === 'project' ? prep.activities : prep.reports).map(row => <label key={row.id}><input type="checkbox" name={type === 'project' ? 'activity_id' : 'source_report_id'} value={row.id} />{row.title}</label>)}{!(type === 'project' ? prep.activities : prep.reports).length && <p>{type === 'project' ? 'No completed activities with full attendance and evidence for this year.' : 'No endorsed quarterly reports for this year.'}</p>}</fieldset></>}
        <button className="cr-primary" disabled={busy} type="submit">Create {type} report</button></form>}
    </section>}
    <form className="cr-filters" onSubmit={apply} aria-label="Report filters"><label>Year<select name="year" defaultValue={year}>{Array.from(new Set([year - 1, year, year + 1])).sort((a,b)=>b-a).map(value => <option key={value}>{value}</option>)}</select></label><label>Period<select name="quarter" defaultValue={quarter}>{[4,3,2,1,0].map(q => <option key={q} value={q}>{q ? `Q${q} (${['','Jan–Mar','Apr–Jun','Jul–Sep','Oct–Dec'][q]})` : 'Annual'}</option>)}</select></label><button className="cr-primary" type="submit">Apply filters</button><span className="cr-badge">{period} {year}: {data.deadline.label}</span></form>
    <div className="cr-metrics">{[
      ['Selected quarter drafts', selectedRows.filter(row=>status(row)==='draft').length, 'Campus-private · not visible to the Director'],
      [`Endorsed (${year})`, data.annual_progress?.endorsed_reports ?? 0, 'Current endorsed quarterly versions'],
      ['Endorsed activities / annual commitment', data.annual_progress?.target == null ? 'Not recorded' : `${data.annual_progress.actual} / ${data.annual_progress.target}`, 'Distinct activities from current endorsed quarterly versions only. Annual/project copies excluded.'],
      ['Deadline status', data.deadline.configured ? `${data.deadline.overdue ? 'Overdue · ' : ''}${data.deadline.label}` : 'Not configured', data.deadline.reference || `No dated reference recorded for ${year} ${period}`],
    ].map(([title,value,note], index) => <section key={title}><h2>{title}<span className={`cr-badge ${index === 1 || index === 3 && data.deadline.configured ? 'is-ok' : ''}`}>{['Draft', 'Endorsed', `${year} annual`, data.deadline.configured ? data.deadline.overdue ? 'Overdue' : 'Configured' : 'Not configured'][index]}</span></h2><strong>{value}</strong><p>{note}</p></section>)}</div>
    <section><h2>Selected period: {period} {year} campus accomplishment report</h2><p>Matches the selected quarter and year. A draft is not an official accomplishment.</p>{table(quarter ? selectedRows : annual, 'Selected period reports')}<div className="cr-table-note"><span>Drafts stay campus-private until endorsed.</span><span>Version-freezing applies at endorsement.</span></div></section>
    <details key={report ? `other-reports-${report.id}` : 'directory'} className="cr-history">
      <summary>Earlier quarters, annual and project reports</summary>
    <section><h2>Earlier quarterly accomplishment reports — {year}</h2><p>Quarters earlier than the selected quarter in the selected year.</p>{table(quarterly.filter(row => !!row.quarter && row.quarter < (quarter || 5)), 'Earlier quarterly reports')}</section>
    <section><h2>Annual accomplishment reports</h2><p>Distinct from quarterly accomplishment reports.</p>{table(annual, 'Annual reports')}</section>
    <section><h2>Project accomplishment reports</h2><p>Standalone reports for multi-session extension projects and partner engagements.</p>{table(projects, 'Project reports')}</section>
    </details>
    <details className="cr-history"><summary>Superseded report versions (history · {history.length})</summary>{table(history, 'Historical reports')}</details>
  </>;

  return <div ref={root} className="cr-workspace" onSubmitCapture={submit} onInputCapture={markDirty} onChangeCapture={markDirty}>
    <header><p>{data.campus_name} · {year} reporting year</p><h1>Reports &amp; analytics</h1><p>Manage {data.campus_name} accomplishment reports, endorse versions, and inspect annual report history separately.</p></header>
    <nav className="cr-tabs" aria-label="Report sections"><a href={backUrl} aria-current="page">Reports</a><a href={data.analytics_url}>Analytics</a>
      {data.templates_url && <a href={data.templates_url}>Forms</a>}</nav>
    {success && <div className="cr-notice is-ok" role="status">{success}</div>}
    {editable && report.scope === 'quarterly'
      ? <details className="cr-history cr-directory" key={`directory-${report.id}`}>
          <summary>Report list, filters and annual progress · {year}</summary>
          {reportDirectory}
        </details>
      : reportDirectory}
    {report ? <section className="cr-detail" key={report.id} aria-label="Selected campus report"><header><a href={backUrl} data-inline-scroll="restore">× Close report details</a> <code>{report.reference} · v{report.version}</code> <span className={`cr-badge ${released(report) ? 'is-ok' : status(report)==='returned' ? 'is-error' : ''}`}>{report.status}</span>
      <h2>{report.title}</h2><p>{report.quarter ? `Q${report.quarter}` : report.scope === 'project' ? 'Project' : 'Annual'} {report.year} · {report.campus} · {included.length} included{report.replaces_version ? ` · Replaces v${report.replaces_version}` : ''}</p><span className="cr-badge">List filter preserved: {year} · {period}</span><p className="cr-record-deadline">Report deadline: {report.deadline.label}{report.deadline.reference ? ` · ${report.deadline.reference}` : ''}</p></header>
      {error && <div ref={feedback} tabIndex={-1} className="cr-notice is-error" role="alert">{error}{failedForm.current && <button type="button" className="cr-button" disabled={busy} onClick={()=>void save(failedForm.current!)}>Retry</button>}</div>}
      {busy && <div role="status" className="cr-notice">Saving… Duplicate submissions are disabled until completion.</div>}
      {report.return_reason && <section className="cr-notice is-error cr-correction-note">
        <h3>{editable ? 'Original Director return reason' : 'Director return reason (historical record)'}</h3>
        <p>{report.return_reason}</p>
        {editable && <div className="cr-correction-links">
          {requested.filter(item => item.field).map(item =>
            <button type="button" className="cr-button" key={item.field} onClick={() => {
              const field = root.current?.querySelector<HTMLInputElement>(`[name="${item.field}"]`);
              if (field) focusCorrection(field, report.correction?.original[item.field.slice('actual.'.length)]);
            }}>Edit {item.label.toLowerCase()}</button>)}
          <a className="cr-button" href="#cr-results">Edit results</a>
          <a className="cr-button" href="#cr-forms" onClick={() => {
            const details = root.current?.querySelector('#cr-forms')?.closest('details');
            if (details) details.open = true;
          }}>Edit attachments</a>
        </div>}
      </section>}
      {status(report)==='returned' && <div className="cr-notice"><p>This returned version is read-only. Open a private correction draft and endorse it after reviewing your changes.</p>{report.revised_draft ? <a className="cr-button cr-primary" href={link(report.revised_draft.id)}>Open correction draft (v{report.revised_draft.version})</a> : report.actions.revise && mutation(report.actions.revise, 'Start correction')}</div>}
      {frozen ? <div className="cr-notice is-ok">{status(report)==='superseded' ? 'Historical version — read-only.' : 'Endorsed & frozen — read-only.'} Saved figures and evidence references are retained.</div> : editable && <section id="cr-checks" tabIndex={-1}><h3>Saved draft checks</h3>
        <p>These checks reflect the last save. Review suggested values and any edits below before endorsing.</p>
        {report.scope === 'quarterly' && <p role="status">{next ? `Missing in this draft: ${next}.`
          : (hasSuggestedResults || hasSuggestedItems || dirty) && 'Required fields filled. Review suggestions and edits before saving.'}</p>}
        {checkList(false)}
        {checks.some(check => check.ok) && <details className="cr-other">
          <summary>Completed checks ({checks.filter(check => check.ok).length})</summary>
          {checkList(true)}
        </details>}
        <div id="cr-requirements" className="cr-requirements" tabIndex={-1}>
          <Requirements rows={requirements} />
          <a href="#cr-included">Review included activities</a>
          {report.include_url && <a href="#cr-activities">Add activities ({report.eligible_activities.length})</a>}
          {report.scope === 'quarterly' && !report.correction && report.items.some(item => item.impact_review_date) &&
            <a href="#cr-recommendations">Review recommendations</a>}
          <a href="#cr-preview">Review totals</a>
        </div>
      </section>}
      <section id="cr-included" tabIndex={-1}><h3>Included accomplishments ({included.length})</h3><div className="cr-table" tabIndex={0} role="region" aria-label="Included accomplishments"><table><thead><tr>{['Reference','Activity','Unit','Evidence & status','Section link'].map(label=><th scope="col" key={label}>{label}</th>)}</tr></thead><tbody>{included.length ? included.map(item=><tr key={item.id}><td><code>{item.reference}</code></td><td>{item.title}</td><td>{item.unit || (frozen ? 'Not recorded in snapshot' : 'Not recorded')}</td><td>{frozen ? 'Frozen evidence references' : item.readiness_note || 'See readiness checks'}{Object.values(item.evidence_versions || {}).map((document,index)=><small key={index}>{document.name || 'Document'} · v{document.version || 1}</small>)}</td><td><a href={item.activity_url}>Open current activity record</a></td></tr>):<tr><td colSpan={5}>No included activities.</td></tr>}</tbody></table></div></section>
      {editable && <fieldset disabled={busy} className="cr-preparation"><legend>Report preparation</legend>{backup && <p role="status">{backup}</p>}{dirty && <div className="cr-notice is-warning">All edited sections save together.{' '}
        <button className="cr-button" type="button" disabled={busy} onClick={async () => {
          if (!window.confirm('Discard your private edits and reload the shared draft?')) return;
          clearTimeout(recovery.current.timer);
          recovery.current.timer = 0;
          setBusy(true);
          try { await storePrivate([]); }
          catch { setBusy(false); setError('Could not discard private edits. Check your connection and other tabs.'); return; }
          try { sessionStorage.removeItem(recoveryKey); } catch { setBusy(false); setError('Unable to clear saved edits.'); return; }
          root.current?.querySelectorAll<HTMLFormElement>('form').forEach(form => { form.dataset.inlineDirty = 'false'; });
          location.reload();
        }}>Discard edits</button></div>}

        {editor}
        <section id="cr-activities"><h3>Add activities to this draft</h3>{report.include_url && (report.eligible_activities.length ? <ActivitySelection key={report.draft_revision} report={report} csrf={csrf} /> : <p>No additional ready activities in this quarter.</p>)}<a href={`/workspaces/activities?year=${report.year}&view=react`}>Review campus activities</a></section>
        <section className="report-preview" id="cr-preview" tabIndex={-1} aria-live="polite">
          <h3>Activity totals</h3>
          {dirty ? <p>Save changes to refresh the totals.</p> : preview && <>
            {hasSuggestedItems && <p>These totals include editable suggestions from verified terminal reports.</p>}
            <Figures totals={preview} excluded={report.exclusions.length} />
            {report.exclusions.map(row => <p key={row.activity_id}>Excluded · {report.items.find(item => item.activity_id === row.activity_id)?.title || row.activity_id} — {row.reason}</p>)}
            {report.attendance_lock_ms != null && <p>Attendance can still change until midnight Philippine time.</p>}
          </>}
          {checks.some(check => !check.ok) && <a className="cr-preview-link" href="#cr-checks">Review outstanding checks</a>}
        </section>
      </fieldset>}
      {editable && report.scope === 'quarterly' && report.actions.endorse &&
        <EndorsementSummary report={report} edits={endorsementEdits} />}
      {editable && <div className="cr-endorse workflow-actions" aria-label={`Draft actions for ${report.reference}`} role="group">
        <p id="cr-endorse-scope">{saveAndEndorse && report.actions.endorse
          ? `Save & endorse checks readiness and freezes ${report.reference} v${report.version} for Director review.`
          : checks.length > 0 && checks.every(check => check.ok) && !dirty
            ? 'Saved draft is ready for endorsement. Endorsement freezes this version.'
            : 'Resolve the readiness checks and save any edits before endorsing.'}</p>
        <div className="cr-endorse-actions">
          {report.scope === 'quarterly' && checks.some(check => !check.ok) &&
            <a className="cr-button" href="#cr-checks">Saved issues ({checks.filter(check => !check.ok).length})</a>}
          {report.scope === 'quarterly' && <button type="button" className={next ? "cr-button workflow-next" : "cr-button"} disabled={busy}
            onClick={goToRequirement}>{next ? `Next: ${next}` : 'Review before endorsement'}</button>}
          {dirty && <button type="button" className="cr-button" disabled={busy} onClick={() => void save()}>Save all changes</button>}
          {report.actions.endorse && (saveAndEndorse
            ? <button type="button" className="cr-primary" disabled={busy} aria-describedby="cr-endorse-scope"
                onClick={() => void save(undefined, undefined, true)}>{busy ? 'Saving…' : 'Save & endorse'}</button>
            : mutation(report.actions.endorse, report.replaces_version ? 'Resubmit revised report' : 'Endorse report',
              dirty || !checks.length || checks.some(check => !check.ok)))}
        </div>
      </div>}
      <details className="cr-history"><summary>Version history &amp; endorsement record</summary><p>Endorsed by {report.endorsed_by || 'Not recorded'} · {report.endorsed_on ? new Intl.DateTimeFormat('en-PH',{dateStyle:'medium'}).format(new Date(report.endorsed_on)) : 'No endorsement date recorded'}</p>{table(directory.filter(row=>row.reference===report.reference),'Report versions')}</details>
    </section> : <section className="cr-placeholder"><h2>Select a report to open its details.</h2><p>Choose a quarterly, annual, project or historical report above.</p><span className="cr-badge">List filter: {year} · {period}</span></section>}
    {!report && error && <div ref={feedback} className="cr-notice is-error" role="alert" tabIndex={-1}>{error}{failedForm.current && <button className="cr-button" onClick={()=>void save(failedForm.current!)} disabled={busy}>Retry</button>}</div>}
    {!report && busy && <p role="status">Creating report…</p>}
  </div>;
}
