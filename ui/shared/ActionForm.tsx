import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';

export function ActionForm({ action, csrf, label, children, className, confirm, submitName, submitValue, onResult, onInvalidResponse, disabled, onSaved, saveBar, hasChanges, nextStep, saveContext, allowDraft }: {
  saveContext?: ReactNode;
  nextStep?: ReactNode;
  allowDraft?: boolean;
  action: string; csrf: string; label: string; children: ReactNode; className?: string; confirm?: string;
  submitName?: string; submitValue?: string;
  onInvalidResponse?: (result: Record<string, unknown>) => void;
  onResult?: (result: Record<string, unknown>) => boolean;
  disabled?: boolean; onSaved?: () => void;
  saveBar?: ReactNode; hasChanges?: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [savingDraft, setSavingDraft] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const feedback = useRef<HTMLDivElement>(null);
  const submitting = useRef(false);
  const dirty = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    function warn(event: BeforeUnloadEvent) {
      if (!dirty.current || formRef.current?.dataset.inlineDirty === 'false') return;
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled || submitting.current || (confirm && !window.confirm(confirm))) return;
    const form = event.currentTarget;
    const submitter = (event.nativeEvent as SubmitEvent).submitter;
    const draft = allowDraft && submitter instanceof HTMLButtonElement && submitter.name === 'save_draft';
    const body = new FormData(form, submitter);
    if (draft) body.set('save_draft', 'yes');
    setSavingDraft(Boolean(draft));
    submitting.current = true;
    setBusy(true);
    setErrors([]);
    try {
      const response = await fetch(action, { method: 'POST', body, credentials: 'same-origin',
        redirect: 'follow', headers: { Accept: 'application/json' } });
      const result = await response.json().catch(() => ({}));
      if (response.ok && response.redirected && form.closest('.ac-refined') && new URL(response.url).pathname === location.pathname) {
        dirty.current = false; form.dataset.inlineDirty = 'false'; onSaved?.(); location.reload(); return;
      }
      if (response.ok && typeof result.redirect_url === 'string') {
        dirty.current = false;
        form.dataset.inlineDirty = 'false';
        onSaved?.();
        if (!allowDraft && form.closest('.ac-refined') && new URL(result.redirect_url, location.href).pathname === location.pathname) {
          location.reload(); return;
        }
        location.assign(result.redirect_url);
        return;
      }
      if (response.ok && onResult?.(result)) { dirty.current = false; form.dataset.inlineDirty = 'false'; onSaved?.(); return; }
      if (response.status === 401 || response.redirected) {
        setErrors(['Sign in again before saving this form.']);
      } else {
        if (response.status === 400) onInvalidResponse?.(result);
        const fields = Object.values(result.errors || {}).filter((value): value is string => typeof value === 'string');
        setErrors(fields.length ? fields : [result.error || 'Could not save. Review the form and try again.']);
      }
    } catch {
      setErrors(['Could not reach the server. Check your connection and try again.']);
    } finally {
      submitting.current = false;
      setSavingDraft(false);
      setBusy(false);
      requestAnimationFrame(() => feedback.current?.focus());
    }
  }

  const save = <button type="submit" name={submitName} value={submitValue} disabled={busy || disabled}>{busy && !savingDraft ? 'Saving…' : label}</button>;
  return <form ref={formRef} className={className} method="post" action={action} encType="multipart/form-data"
    data-managed-dirty={hasChanges !== undefined || undefined} data-inline-dirty={hasChanges}
    autoComplete="off" onChange={() => { dirty.current = true; if (formRef.current) formRef.current.dataset.inlineDirty = 'true'; }} onSubmit={submit} aria-busy={busy}>
    {errors.length > 0 && <div ref={feedback} role="alert" tabIndex={-1}>
      {errors.map((error, index) => <p key={index}>{error}</p>)}
    </div>}
    <input type="hidden" name="csrf_token" value={csrf} />
    {saveBar ? <><fieldset disabled={busy}>{children}</fieldset>
      <div className="attendance-save workflow-actions">{saveBar}{save}</div></> : <>{children}{allowDraft ?
        <div className="ac-compose-actions workflow-actions">
          {nextStep}
          <button type="submit" className="ac-secondary" name="save_draft" value="yes" formNoValidate disabled={busy || disabled}>{savingDraft ? 'Saving draft…' : 'Save and finish later'}</button>
          {save}
        </div> : saveContext ? <div className="workflow-actions">{saveContext}{save}</div> : save}</>}
  </form>;
}
