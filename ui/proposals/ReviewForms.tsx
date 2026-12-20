import { focusStep } from '../shared/focusStep';
import { useEffect, useRef, useState, type FormEvent } from 'react';

export type ReviewActions = Partial<Record<'findings' | 'accept' | 'return' | 'reject', string>>;
export type DraftTarget = { url: string; call: string; draft: string };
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

function today() { return new Intl.DateTimeFormat('sv-SE', {timeZone: 'Asia/Manila'}).format(new Date()); }

export function ReviewForms({ actions, findings, csrf, reload, refreshing, cycleYear, onSaved, nextReview, acceptInto, reference }: {
  reference?: string;
  acceptInto?: DraftTarget | null;
  nextReview?: string;
  actions: ReviewActions;
  findings?: ReviewFindings | null;
  csrf: string;
  reload: () => void;
  refreshing: boolean;
  cycleYear?: number;
  onSaved?: (action: keyof ReviewActions, message: string) => void;
}) {
  const heading = useRef<HTMLLegendElement>(null);
  useEffect(() => {
    if (reference) focusStep(heading.current, 'start');
  }, [reference]);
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
      form.removeAttribute('data-inline-dirty');
      if (nextReview && submitter?.dataset.advance && !form.closest('.cd-review')?.querySelector('form[data-inline-dirty="true"]')) {
        location.assign(nextReview);
        return;
      }
      if (payload.url && payload.masterlist_id) {
        location.assign(payload.url);
        return;
      }
      onSaved?.((Object.keys(actions) as Array<keyof ReviewActions>).find(key => new URL(actions[key]!, location.href).href === action) || 'findings', payload.message);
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
    {reviewAction ? <form aria-label="Review findings" action={reviewAction} method="post" onSubmit={submit} autoComplete="off" aria-busy={disabled}>
      {token}
      <fieldset className="cd-findings" disabled={disabled}>
        <legend ref={heading} id="review-actions-title">Findings{reference && ` for ${reference}`}</legend>
        <button type="button" className="pc-button pc-button--quiet" onClick={event => {
          const group = event.currentTarget.closest('fieldset')!;
          for (const option of group.querySelectorAll<HTMLInputElement>('input[type=radio][value=yes]')) {
            if (!group.querySelector('input[name="' + option.name + '"]:checked')) option.click();
          }
        }}>Mark unanswered findings Yes</button>
        {questions.map(([key, label]) => <div key={key} className="cd-finding" role="group" aria-label={label}>
          <span className="cd-finding-label">{label}</span>
          <label className="cd-radio"><input type="radio" name={`finding_${key}`} value="yes" required
            defaultChecked={findings?.[key] === true} /> <span>Yes</span></label>
          <label className="cd-radio"><input type="radio" name={`finding_${key}`} value="no" required
            defaultChecked={findings?.[key] === false} /> <span>No</span></label>
        </div>)}
        <label className="cd-field"><span>Review notes</span>
          <textarea rows={3} maxLength={2000} name="finding_notes" defaultValue={findings?.notes || ''}
            placeholder="Optional notes saved with these findings…" />
        </label>
      </fieldset>
      <p className="cd-note">Accepting the proposal verifies the implementing unit automatically. If any answer is No, return the proposal for correction or reject it.</p>
      {acceptInto && <p className="cd-note">Draft destination for {acceptInto.call} is {acceptInto.draft}. Endorsement is a separate step.</p>}
      <div className="pc-actions cd-decision-actions workflow-actions">
        {acceptInto && <button type="submit" formAction={acceptInto.url} data-advance={nextReview ? 'true' : undefined}
          className="pc-button" disabled={disabled}>{nextReview ? 'Accept, include in draft and review next' : 'Accept and include in draft'}</button>}
        {actions.findings && <button type="submit" className="pc-button pc-button--quiet" disabled={disabled}>Save findings</button>}
        {actions.accept && <button type="submit" formAction={actions.accept} className={acceptInto ? 'pc-button pc-button--quiet' : 'pc-button'} disabled={disabled}>✓ Accept for consolidation</button>}
        {actions.accept && nextReview && <button type="submit" formAction={actions.accept} data-advance="true" className="pc-button pc-button--quiet" disabled={disabled}>Accept and review next</button>}
      </div>
      {pending && <p role="status">Saving Review…</p>}
    </form> : null}
    {actions.return && <details className="cd-alternative"><summary>Return for correction</summary><form aria-label="Return for correction" action={actions.return} method="post" onSubmit={submit} autoComplete="off" aria-busy={disabled}>
      {token}
      <p className="cd-note">Save any edited findings above before recording a separate correction decision.</p>
      <fieldset className="cd-findings" disabled={disabled}>
        <legend>Return for correction</legend>
        <label className="cd-field"><span>Correction note <span className="pc-req">*</span></span>
          <textarea rows={3} name="note" required minLength={3} maxLength={2000}
            placeholder="What must the department correct before resubmitting?" /></label>
        <div className="cd-review-grid">
          <label className="cd-field"><span>Correction deadline <span className="pc-req">*</span></span>
            <input className="pc-input" type="date" name="return_deadline" required
              min={cycleYear ? [today(), `${cycleYear}-01-01`].sort().at(-1) : today()}
              max={cycleYear ? `${cycleYear}-12-31` : undefined} /></label>
          <label className="cd-field"><span>Replacement PDF on resubmission</span>
            <select className="pc-input" name="needs_new_pdf" defaultValue="no">
              <option value="yes">Yes — a new PDF is required</option>
              <option value="no">No — correction note only</option>
            </select></label>
        </div>
      </fieldset>
      <p className="cd-note">Corrections are due by 11:59 PM Philippine time on the selected date. Closing the call manually also closes revisions.</p>
      {cycleYear && today() > `${cycleYear}-12-31` && <p role="status" className="cd-note">This annual cycle has ended. A new correction deadline cannot be recorded for this cycle.</p>}
      <div className="pc-actions cd-decision-actions">
        <button type="submit" className="pc-button pc-button--danger" data-advance={nextReview ? 'true' : undefined}
          disabled={disabled || !!(cycleYear && today() > `${cycleYear}-12-31`)}>
          {nextReview ? 'Return with notes and review next' : 'Return with notes'}
        </button>
      </div>
    </form></details>}
    {actions.reject && <details className="cd-alternative"><summary>Reject proposal</summary><form aria-label="Reject proposal" action={actions.reject} method="post" onSubmit={submit} autoComplete="off" aria-busy={disabled}>
      {token}
      <fieldset className="cd-findings" disabled={disabled}>
        <legend>Reject proposal</legend>
        <label className="cd-field"><span>Rejection reason <span className="pc-req">*</span></span>
          <textarea rows={2} name="reason" required minLength={3} maxLength={2000}
            placeholder="Why is this revision outside the annual call scope?" /></label>
      </fieldset>
      <div className="pc-actions cd-decision-actions">
        <button type="submit" className="pc-button pc-button--danger" data-advance={nextReview ? 'true' : undefined} disabled={disabled}>
          {nextReview ? 'Reject proposal and review next' : 'Reject proposal'}
        </button>
      </div>
    </form></details>}
    <p className="cd-note">Acceptance places this revision in the eligible pool; it does not automatically endorse the campus masterlist.</p>
  </div>;
}
