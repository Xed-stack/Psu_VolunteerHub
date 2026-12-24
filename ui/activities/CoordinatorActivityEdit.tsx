import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react';
import type { EditableActivity } from './main';

const defaults = (data: EditableActivity) => ({
  title: data.title, description: data.description, conducting_department: data.department || '',
  category: data.category || '', date: data.date.slice(0, 16), end_date: data.end_date?.slice(0, 16) || '',
  location: data.location || '', slots: String(data.slots), target_participants: String(data.target ?? ''),
  expected_partner_participants: String(data.partner_target ?? ''), cancellation_days: String(data.withdrawal_days),
  sdg_ids: data.selected_sdgs, required_skills: data.selected_skills, aop_goal_ids: data.selected_goals,
});
type Draft = ReturnType<typeof defaults>;
type Field = keyof Draft;
const dateLabel = (value: string) => value ? new Intl.DateTimeFormat('en-PH', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila',
}).format(new Date(`${value}+08:00`)) : 'Select a date and time.';

export function CoordinatorActivityEdit({ data, csrf, reference, status }: {
  data: EditableActivity; csrf: string; reference: string; status: string;
}) {
  const id = useId();
  const form = useRef<HTMLFormElement>(null);
  const feedback = useRef<HTMLDivElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const submitting = useRef(false);
  const focusError = useRef(false);
  const savedKey = `psu-activity-edit:${new URL(data.action, location.href).pathname}`;
  const [saved, setSaved] = useState(() => {
    try { const at = Number(sessionStorage.getItem(savedKey)); sessionStorage.removeItem(savedKey); return at > Date.now() - 300000; }
    catch { return false; }
  });
  const [draft, setDraft] = useState(() => defaults(data));
  const [hasFile, setHasFile] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [failure, setFailure] = useState('');
  const [announcement, setAnnouncement] = useState('');
  const [locked, setLocked] = useState(data.readonly_reason || '');
  const original = defaults(data);
  const dirty = hasFile || (Object.keys(original) as Field[]).some(name => {
    const current = draft[name], savedValue = original[name];
    return Array.isArray(current) && Array.isArray(savedValue)
      ? JSON.stringify([...current].sort()) !== JSON.stringify([...savedValue].sort()) : current !== savedValue;
  });
  const errorCount = Object.keys(errors).length;
  const [open, setOpen] = useState(saved || new URLSearchParams(location.search).get('edit') === '1');

  useEffect(() => { if (form.current) form.current.dataset.inlineDirty = String(dirty); }, [dirty]);
  useEffect(() => {
    if (!focusError.current) return;
    focusError.current = false;
    const name = Object.keys(errors)[0];
    const input = name ? form.current?.querySelector<HTMLElement>(`[name="${name}"]`) : null;
    const group = input?.closest('details.ae-choices');
    if (group instanceof HTMLDetailsElement) group.open = true;
    input?.focus();
  }, [errors]);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (form.current?.dataset.inlineDirty === 'true') { event.preventDefault(); event.returnValue = ''; }
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, []);

  function validate(): Partial<Record<Field, string>> {
    const result: Partial<Record<Field, string>> = {};
    form.current?.querySelectorAll<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>('input[name],select[name],textarea[name]').forEach(input => {
      if (!input.disabled && !input.validity.valid) result[input.name as Field] = input.validity.valueMissing ? 'Complete this field.' : input.validationMessage;
    });
    if (draft.date && new Date(`${draft.date}+08:00`).getTime() <= Date.now()) result.date = 'Choose a future start date and time (UTC+8).';
    if (draft.end_date && draft.date && draft.end_date <= draft.date) result.end_date = 'End date and time must be later than Start (UTC+8).';
    if (Number(draft.slots) < (data.registrations || 0)) result.slots = `Enter at least ${data.registrations} volunteer slots.`;
    if (data.sdgs.length && !draft.sdg_ids.length) result.sdg_ids = 'Select at least one Sustainable Development Goal.';
    return result;
  }
  function change(name: Field, value: string | string[]) {
    setDraft(current => ({ ...current, [name]: value })); setSaved(false); setFailure('');
    setErrors(current => { const next = { ...current }; delete next[name]; if (name === 'date') delete next.end_date; return next; });
  }
  function blur(name: Field) {
    const error = validate()[name];
    setErrors(current => { const next = { ...current }; if (error) next[name] = error; else delete next[name]; return next; });
    setAnnouncement(error || '');
  }
  function reset() {
    setDraft(defaults(data)); if (file.current) file.current.value = '';
    setHasFile(false); setErrors({}); setFailure(''); setSaved(false); setAnnouncement('Changes cancelled. Saved values restored.');
    if (form.current) form.current.dataset.inlineDirty = 'false';
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (locked || submitting.current || !dirty) return;
    const invalid = validate(); setErrors(invalid); setFailure('');
    if (Object.keys(invalid).length) {
      focusError.current = true;
      setAnnouncement('Correct the highlighted fields before saving.');
      return;
    }
    const body = new FormData(event.currentTarget);
    submitting.current = true; setBusy(true); setAnnouncement('Saving changes.');
    try {
      const response = await fetch(data.action, { method: 'POST', body, credentials: 'same-origin', headers: { Accept: 'application/json' } });
      const result = await response.json().catch(() => ({}));
      if (response.ok && typeof result.redirect_url === 'string') {
        if (form.current) form.current.dataset.inlineDirty = 'false';
        try { sessionStorage.setItem(savedKey, String(Date.now())); } catch { /* Saving does not depend on browser storage. */ }
        const destination = new URL(location.href);
        const year = new URL(result.redirect_url, location.href).searchParams.get('year');
        if (year) destination.searchParams.set('year', year);
        if (destination.href === location.href) location.reload(); else location.assign(destination.href);
        return;
      }
      const message = response.status === 401 || response.redirected ? 'Sign in again before saving. Your changes are still on this page.'
        : result.error || 'Could not save changes. Your changes are still on this page. Try again.';
      if (response.status === 409) setLocked(message);
      setFailure(message);
    } catch { setFailure('Could not reach the server. Check your connection and retry. Your changes are still on this page.'); }
    finally { submitting.current = false; setBusy(false); requestAnimationFrame(() => feedback.current?.focus()); }
  }

  function field(name: Field, label: string, input: ReactNode, hint?: string) {
    return <div className="ae-field"><label htmlFor={`${id}-${name}`}>{label}</label>{input}
      {hint && <small id={`${id}-${name}-hint`}>{hint}</small>}
      {errors[name] && <p className="ae-error" id={`${id}-${name}-error`}>{errors[name]}</p>}</div>;
  }
  function attrs(name: Field, hint = false) {
    return { id: `${id}-${name}`, name, 'aria-invalid': !!errors[name],
      'aria-describedby': [hint ? `${id}-${name}-hint` : '', errors[name] ? `${id}-${name}-error` : ''].filter(Boolean).join(' ') || undefined,
      onBlur: (event: React.FocusEvent<HTMLElement>) => {
        // Let submission validate before inserting feedback that could move its button.
        if ((event.relatedTarget as HTMLElement | null)?.closest('button')) return;
        blur(name);
      } };
  }
  function input(name: Exclude<Field, 'sdg_ids' | 'required_skills' | 'aop_goal_ids'>, type = 'text', extra = {}) {
    return <input {...attrs(name, !['title', 'location'].includes(name))} type={type} value={draft[name]} onChange={e => change(name, e.target.value)} {...extra} />;
  }
  function choices(name: 'sdg_ids' | 'required_skills' | 'aop_goal_ids', label: string, rows: EditableActivity['sdgs']) {
    return <details className="ae-choices"><summary>{label}<span>{draft[name].length} selected</span></summary>
      {rows.length ? <fieldset><legend className="ae-sr">{label}</legend>{rows.map(row => <label key={row.key}>
        <input {...attrs(name)} type="checkbox" id={`${id}-${name}-${row.key}`} value={row.key} checked={draft[name].includes(row.key)}
          onChange={e => change(name, e.target.checked ? [...draft[name], row.key] : draft[name].filter(key => key !== row.key))} />{row.label}</label>)}</fieldset>
        : <p>No {label.toLowerCase()} configured.</p>}
      {errors[name] && <p className="ae-error" id={`${id}-${name}-error`}>{errors[name]}</p>}</details>;
  }
  const badge = locked ? 'Read-only' : busy ? 'Saving…' : failure || errorCount ? 'Needs attention' : dirty ? 'Unsaved changes' : saved ? 'Saved' : '';
  return <details className="ae-editor" open={open} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Edit scheduled activity{badge && <span className={`ae-badge ${locked ? '' : busy ? '' : failure || errorCount ? 'is-error' : dirty ? 'is-warning' : saved ? 'is-success' : ''}`}>{badge}</span>}</summary>
    <form ref={form} method="post" action={data.action} encType="multipart/form-data" autoComplete="off" noValidate onSubmit={submit} aria-busy={busy}
      data-managed-dirty="true" data-inline-dirty={dirty ? 'true' : 'false'}>
      <input type="hidden" name="csrf_token" value={csrf} /><input type="hidden" name="aop_goals_present" value="1" />
      <div className="ae-record"><div><code>{reference}</code> <strong>{data.title}</strong></div><span className="ae-badge is-warning">{status}</span></div>
      <div className="ae-sr" role="status" aria-live="polite">{announcement}</div>
      {locked && <div className="ae-feedback"><strong>Editing unavailable:</strong> {locked}</div>}
      {failure && <div className="ae-feedback is-error" role="alert" tabIndex={-1} ref={feedback}><div><strong>Save failed:</strong> {failure}</div>{!locked && <button type="submit" className="ac-button ac-button--quiet" disabled={busy}>Retry</button>}</div>}
      {!failure && errorCount > 0 && <div className="ae-feedback is-error" role="alert"><strong>{errorCount} {errorCount === 1 ? 'field needs' : 'fields need'} attention:</strong> Fix the highlighted errors below before saving.</div>}
      {!locked && !failure && !errorCount && (busy || saved || dirty) && <div className={`ae-feedback ${busy ? 'is-saving' : saved ? 'is-success' : 'is-warning'}`} role="status">
        <strong>{busy ? 'Saving changes…' : saved ? 'Saved successfully:' : 'Unsaved changes:'}</strong>{' '}
        {busy ? 'Updating scheduled activity details. Duplicate submissions are disabled.' : saved ? `Changes for ${reference} are saved and reflected in Record details above.` : 'Save or cancel your changes before closing this record or switching tabs.'}</div>}
      <fieldset className="ae-body" disabled={busy || !!locked}>
        <legend className="ae-sr">Scheduled activity details</legend>
        <section><h4>Activity information</h4>
          {field('title', 'Activity title *', input('title', 'text', { required: true, maxLength: 200 }))}
          {field('description', 'Public activity description *', <textarea {...attrs('description', true)} required maxLength={10000} rows={3} value={draft.description} onChange={e => change('description', e.target.value)} />, 'Visible to students, faculty, staff, and external volunteers.')}
          <div className="ae-grid">{field('conducting_department', 'Conducting department', <select {...attrs('conducting_department')} value={draft.conducting_department} onChange={e => change('conducting_department', e.target.value)}><option value="">No department selected</option>{data.departments.map(row => <option key={row}>{row}</option>)}</select>)}
          {field('category', 'Category *', <select {...attrs('category')} required value={draft.category} onChange={e => change('category', e.target.value)}><option value="">Choose a category</option>{data.categories.map(row => <option key={row}>{row}</option>)}</select>)}</div>
        </section>
        <section><h4>Schedule <span>Philippine time (UTC+8)</span></h4><div className="ae-grid">
          {field('date', 'Start (Philippine time) *', input('date', 'datetime-local', { required: true }), `Philippine time (UTC+8): ${dateLabel(draft.date)}`)}
          {field('end_date', 'End (Philippine time) *', input('end_date', 'datetime-local', { required: true }), `Philippine time (UTC+8): ${dateLabel(draft.end_date)}`)}
        </div></section>
        <section><h4>Location and capacity</h4><div className="ae-grid">
          {field('location', 'Location', input('location'))}
          {field('cancellation_days', 'Days before the activity when withdrawal closes *', input('cancellation_days', 'number', { required: true, min: 0, max: 365, step: 1 }), 'Days prior to start date when volunteers may withdraw (0–365).')}
        </div><div className="ae-grid ae-grid--three">
          {field('slots', 'Maximum volunteers *', input('slots', 'number', { required: true, min: Math.max(1, data.registrations || 0), max: data.max_slots, step: 1 }), `Occupied slots: ${data.registrations ?? 0}. Maximum slots: ${data.max_slots}.`)}
          {field('target_participants', 'Expected total participants', input('target_participants', 'number', { min: 1, step: 1 }), 'Optional. Enter a positive whole number.')}
          {field('expected_partner_participants', 'Expected partner participants', input('expected_partner_participants', 'number', { min: 0, max: 999999999, step: 1, placeholder: 'Optional' }), 'External partner headcount, if applicable.')}
        </div>
        {!locked && <div className="ae-field"><label htmlFor={`${id}-cover`}>Replace activity cover</label><input ref={file} id={`${id}-cover`} name="cover_image" type="file" accept=".jpg,.jpeg,.png,.webp" onChange={e => { setHasFile(!!e.target.files?.length); setSaved(false); setFailure(''); }} /><small>{data.cover ? `Current cover: ${data.cover}. Leave blank to keep it.` : 'Optional. Leave blank to keep your current activity cover.'}</small></div>}
        </section>
        <div className="ae-option-groups">{choices('sdg_ids', 'Sustainable Development Goals', data.sdgs)}{choices('required_skills', 'Required skills', data.skills)}{choices('aop_goal_ids', 'AOP goals', data.goals)}</div>
      </fieldset>
      <footer><small>{locked ? 'Read-only view.' : 'Fields marked with * are required.'}</small>{!locked && <div><button type="button" className="ac-button ac-button--quiet" disabled={busy || !dirty} onClick={reset}>Cancel changes</button><button type="submit" className="ac-button" disabled={busy || !dirty}>{busy ? 'Saving changes…' : 'Save changes'}</button></div>}</footer>
    </form>
  </details>;
}
