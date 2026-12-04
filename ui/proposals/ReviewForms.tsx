import { useEffect, useRef, useState, type FormEvent } from 'react';

export type ReviewActions = Partial<Record<'findings' | 'accept' | 'return' | 'reject', string>>;
export type ReviewFindings = {
  campus_owned: boolean | null;
  complete: boolean | null;
  aligned: boolean | null;
  notes: string | null;
};

const questions = [
  ['campus_owned', 'Campus-Owned Submission'],
  ['complete', 'Complete Submission'],
  ['aligned', 'Aligned With the Annual Call'],
] as const;

function today() {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${String(now.getDate()).padStart(2, '0')}`;
}

export function ReviewForms({ actions, findings, csrf, reload, refreshing }: {
  actions: ReviewActions;
  findings?: ReviewFindings | null;
  csrf: string;
  reload: () => void;
  refreshing: boolean;
}) {
  const [pending, setPending] = useState(false);
  const submitting = useRef(false);
  const feedback = useRef<HTMLParagraphElement>(null);
  const [notice, setNotice] = useState<{ message: string; error: boolean }>();

  useEffect(() => {
    if (notice) feedback.current?.focus();
  }, [notice]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current || refreshing) return;
    submitting.current = true;
    setPending(true);
    setNotice(undefined);
    const form = event.currentTarget;
    const submitter = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    try {
      const action = submitter?.hasAttribute('formaction') ? submitter.formAction : form.action;
      const response = await fetch(action, {
        method: 'POST', body: new FormData(form), credentials: 'same-origin',
        headers: { Accept: 'application/json' },
      });
      const payload = await response.json().catch(() => ({}));
      if (response.redirected || response.status === 401) {
        throw new Error('Sign in again to submit this review.');
      }
      if (!response.ok || !payload.message) throw new Error(payload.error || 'The review could not be saved.');
      setNotice({ message: payload.message, error: false });
      reload();
    } catch (error) {
      setNotice({ message: error instanceof Error ? error.message : 'The review could not be saved.', error: true });
    } finally {
      submitting.current = false;
      setPending(false);
    }
  }

  if (!Object.keys(actions).length && !notice) return null;
  const disabled = pending || refreshing;
  const token = <input type="hidden" name="csrf_token" value={csrf} />;
  const reviewAction = actions.findings || actions.accept;
  return <div className="cd-review" aria-labelledby="review-actions-title">
    {notice && <p ref={feedback} tabIndex={-1} className={notice.error ? 'proposal-review-error' : 'proposal-review-success'}
      role={notice.error ? 'alert' : 'status'}>{notice.message}</p>}
    {reviewAction ? <form action={reviewAction} method="post" onSubmit={submit} autoComplete="off" aria-busy={disabled}>
      {token}
      <fieldset className="cd-findings" disabled={disabled}>
        <legend id="review-actions-title">Findings</legend>
        {questions.map(([key, label]) => <div key={key} className="cd-finding" role="group" aria-label={label}>
          <span className="cd-finding-label">{label}</span>
          <label className="cd-radio"><input type="radio" name={`finding_${key}`} value="yes" required
            defaultChecked={findings?.[key] === true} /> <span>Yes</span></label>
          <label className="cd-radio"><input type="radio" name={`finding_${key}`} value="no" required
            defaultChecked={findings?.[key] === false} /> <span>No</span></label>
        </div>)}
        <label className="cd-field"><span>Review notes</span>
          <textarea rows={3} maxLength={2000} name="finding_notes" defaultValue={findings?.notes || ''}
            placeholder="Optional when saving or accepting; record the correction needed when returning." />
        </label>
      </fieldset>
      <p className="cd-note">Campus ownership plus completeness marks the revision's unit verified. Acceptance alone does not.</p>
      <div className="pc-actions cd-decision-actions">
        {actions.findings && <button type="submit" className="pc-button pc-button--quiet" disabled={disabled}>Save findings</button>}
        {actions.accept && <button type="submit" formAction={actions.accept} className="pc-button" disabled={disabled}>✓ Accept for consolidation</button>}
      </div>
      {pending && <p role="status">Saving Review…</p>}
    </form> : null}
    {actions.return && <form action={actions.return} method="post" onSubmit={submit} autoComplete="off" aria-busy={disabled}>
      {token}
      <fieldset className="cd-findings" disabled={disabled}>
        <legend>Return for correction</legend>
        <label className="cd-field"><span>Correction note <span className="pc-req">*</span></span>
          <textarea rows={3} name="note" required minLength={3} maxLength={2000}
            placeholder="What must the department correct before resubmitting?" /></label>
        <div className="cd-review-grid">
          <label className="cd-field"><span>Correction deadline <span className="pc-req">*</span></span>
            <input className="pc-input" type="date" name="return_deadline" required min={today()} /></label>
          <label className="cd-field"><span>Replacement PDF on resubmission</span>
            <select className="pc-input" name="needs_new_pdf" defaultValue="no">
              <option value="yes">Yes — a new PDF is required</option>
              <option value="no">No — correction note only</option>
            </select></label>
        </div>
      </fieldset>
      <p className="cd-note">The deadline must fall in the same annual cycle and the private receipt shows the note.</p>
      <div className="pc-actions cd-decision-actions">
        <button type="submit" className="pc-button pc-button--danger" disabled={disabled}>Return with notes</button>
      </div>
    </form>}
    {actions.reject && <form action={actions.reject} method="post" onSubmit={submit} autoComplete="off" aria-busy={disabled}>
      {token}
      <fieldset className="cd-findings" disabled={disabled}>
        <legend>Reject proposal</legend>
        <label className="cd-field"><span>Rejection reason <span className="pc-req">*</span></span>
          <textarea rows={2} name="reason" required minLength={3} maxLength={2000}
            placeholder="Why is this revision outside the annual call scope?" /></label>
      </fieldset>
      <div className="pc-actions cd-decision-actions">
        <button type="submit" className="pc-button pc-button--danger" disabled={disabled}>Reject proposal</button>
      </div>
    </form>}
    <p className="cd-note">Acceptance places this revision in the eligible pool; it does not automatically endorse the campus masterlist.</p>
  </div>;
}
