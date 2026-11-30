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
    try {
      const response = await fetch(form.action, {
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
  return <section className="proposal-review-actions" aria-labelledby="review-actions-title">
    <h3 id="review-actions-title">Coordinator Review</h3>
    {notice && <p ref={feedback} tabIndex={-1} className={notice.error ? 'proposal-review-error' : 'proposal-review-success'}
      role={notice.error ? 'alert' : 'status'}>{notice.message}</p>}
    {actions.findings && <details open={!findings}>
      <summary id="review-findings-title">Coordinator Findings</summary>
      <form action={actions.findings} method="post" onSubmit={submit} aria-labelledby="review-findings-title" autoComplete="off">
        {token}
        {questions.map(([key, label]) => <label key={key}>{label}
          <select name={`finding_${key}`} required
            defaultValue={findings?.[key] == null ? '' : findings[key] ? 'yes' : 'no'}>
            <option value="">Choose Yes or No</option><option value="yes">Yes</option><option value="no">No</option>
          </select>
        </label>)}
        <label>Finding Notes <textarea name="finding_notes" rows={3} maxLength={2000}
          defaultValue={findings?.notes || ''} /></label>
        <button type="submit" className="proposals-button proposals-button--quiet" disabled={disabled}>Save Findings</button>
      </form>
    </details>}
    {actions.accept && <form action={actions.accept} method="post" onSubmit={submit} aria-label="Accept for Consolidation">
      {token}
      <button type="submit" className="proposals-button" disabled={disabled}>Accept for Consolidation</button>
    </form>}
    {actions.return && <details>
      <summary id="review-return-title">Return With Notes</summary>
      <form action={actions.return} method="post" onSubmit={submit} aria-labelledby="review-return-title" autoComplete="off">
        {token}
        <label>Correction Notes <textarea name="note" rows={3} required minLength={3} maxLength={2000}
          aria-describedby="review-return-hint" /></label>
        <p id="review-return-hint">If no new PDF is required, state that in the correction notes.</p>
        <label>New PDF Required <select name="needs_new_pdf" required defaultValue="">
          <option value="">Choose Yes or No</option><option value="yes">Yes</option><option value="no">No</option>
        </select></label>
        <label>Correction Deadline <input type="date" name="return_deadline" required /></label>
        <button type="submit" className="proposals-button proposals-button--quiet" disabled={disabled}>Return With Notes</button>
      </form>
    </details>}
    {actions.reject && <details>
      <summary id="review-reject-title">Reject Proposal</summary>
      <form action={actions.reject} method="post" onSubmit={submit} aria-labelledby="review-reject-title" autoComplete="off">
        {token}
        <label>Rejection Reason <textarea name="reason" required rows={3} minLength={3} maxLength={2000} /></label>
        <button type="submit" className="proposals-button proposals-button--quiet" disabled={disabled}>Reject Proposal</button>
      </form>
    </details>}
    {pending && <p role="status">Saving Review…</p>}
  </section>;
}
