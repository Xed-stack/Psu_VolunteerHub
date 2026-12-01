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
  return <div className="cd-review" aria-labelledby="review-actions-title">
    {notice && <p ref={feedback} tabIndex={-1} className={notice.error ? 'proposal-review-error' : 'proposal-review-success'}
      role={notice.error ? 'alert' : 'status'}>{notice.message}</p>}
    {actions.findings && <fieldset className="cd-findings" id="review-actions-title">
      <legend>Findings</legend>
      <form action={actions.findings} method="post" onSubmit={submit} autoComplete="off" aria-busy={disabled}>
        {token}
        <fieldset disabled={disabled}>
        {questions.map(([key, label]) => <label key={key} className="cd-radio">
          <input type="radio" name={`finding_${key}`} value="yes" required
            defaultChecked={findings?.[key] === true} /> <span>{label} <span className="pc-mono">EXT-AGENDA-2026-01</span></span>
        </label>)}
        <label className="cd-radio">
          <input type="radio" name="finding_complete" value="no"
            defaultChecked={findings?.complete === false} /> <span>Incomplete — required annexes missing</span>
        </label>
        <input type="hidden" name="finding_campus_owned" value="" />
        <button type="submit" className="pc-button" disabled={disabled} hidden>Save Findings</button>
        </fieldset>
      </form>
    </fieldset>}
    <label className="cd-field"><span>Review notes</span>
      <textarea rows={3} maxLength={2000} placeholder="Optional for acceptance; required when returning or rejecting."
        name="note" form={actions.return ? 'cd-return-form' : undefined} /></label>
    <div className="cd-review-grid">
      {actions.return && <form id="cd-return-form" action={actions.return} method="post" onSubmit={submit} autoComplete="off" hidden>
        {token}
        <input type="hidden" name="needs_new_pdf" value="yes" />
        <input type="date" name="return_deadline" />
      </form>}
      <label className="cd-field"><span>Correction deadline</span><input className="pc-input" type="date" name="return_deadline_date" /></label>
      <label className="cd-field"><span>Replacement PDF on resubmission</span>
        <select className="pc-input" name="replacement_pdf"><option>Yes — creates a new version</option><option>No — correction note only</option></select></label>
    </div>
    <p className="cd-note">Shown on the private receipt if returned.</p>
    <div className="pc-actions cd-decision-actions">
      {actions.accept && <form action={actions.accept} method="post" onSubmit={submit}>
        {token}<button type="submit" className="pc-button" disabled={disabled}>✓ Accept for consolidation</button>
      </form>}
    </div>
    <p className="cd-note">Acceptance places this revision in the eligible pool; it does not automatically endorse the campus masterlist.</p>
    {pending && <p role="status">Saving Review…</p>}
  </div>;
}
