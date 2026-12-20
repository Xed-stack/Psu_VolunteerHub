import { useEffect, useId, useRef, useState } from 'react';
import { focusStep } from '../shared/focusStep';
import type { ReportSelection } from './main';

function matchingFields(form: HTMLFormElement, report: ReportSelection, blankDecisions = false) {
  return report.form_kinds.flatMap(kind => {
    const suggestion = report.reason_suggestions?.[kind];
    const decision = form.elements.namedItem(`forms.${kind}.status`);
    const field = form.elements.namedItem(`forms.${kind}.reason`);
    if (!suggestion || !(decision instanceof HTMLSelectElement) || decision.value !== (blankDecisions ? '' : suggestion.status)
        || !(field instanceof HTMLInputElement) || field.value.trim()) return [];
    const upload = form.elements.namedItem(`forms.${kind}.document`);
    const reuse = form.elements.namedItem(`forms.${kind}.reuse`);
    if (blankDecisions && suggestion.status === 'not_applicable' &&
        ((upload instanceof HTMLInputElement && upload.files?.length) ||
         (reuse instanceof HTMLSelectElement && reuse.value) || report.form_urls[kind])) return [];
    return [{ kind, field, reason: suggestion.reason, decision, status: suggestion.status }];
  });
}

function markSuggestion(decision: HTMLSelectElement, value: string) {
  const marker = decision.form?.elements.namedItem(decision.name.replace(/\.status$/, '.suggested'));
  if (marker instanceof HTMLInputElement) marker.value = value;
}

function hasUnsavedScopeChanges(form: HTMLFormElement) {
  return Boolean(form.closest('.cr-preparation')?.querySelector(
    'form[data-inline-dirty="true"]:is([action$="/include-activities"],[action$="/exclusions"])',
  ));
}

export function MatchingReasons({ report }: { report: ReportSelection }) {
  const anchor = useRef<HTMLDivElement>(null);
  const initialized = useRef<HTMLFormElement | null>(null);
  const hintId = useId();
  const applied = useRef(new Map<HTMLInputElement, { reason: string; decision: HTMLSelectElement; status: string }>());
  const suggestedFiles = useRef(new Map<HTMLSelectElement, string>());
  const suggestedDecisions = useRef(new Set<HTMLSelectElement>());
  const [match, setMatch] = useState({ blanks: [] as string[], kinds: [] as string[], scopeChanged: false, filled: 0 });

  function applyReason({ field, reason, decision }: ReturnType<typeof matchingFields>[number]) {
    applied.current.set(field, { reason, decision, status: decision.value });
    field.value = reason;
    field.dispatchEvent(new Event('input', { bubbles: true }));
  }

  useEffect(() => {
    const form = anchor.current?.closest('form');
    if (!form) return;
    const preparation = form.closest('.cr-preparation') || form;
    const suggestions = applied.current;
    let frame = 0;
    function clearInvalidSuggestions(scopeChanged: boolean) {
      if (scopeChanged) {
        for (const decision of suggestedDecisions.current) {
          markSuggestion(decision, '');
          decision.value = '';
          decision.dispatchEvent(new Event('change', { bubbles: true }));
        }
        suggestedDecisions.current.clear();
        for (const [reuse, id] of suggestedFiles.current) {
          if (reuse.value !== id) continue;
          reuse.value = '';
          reuse.dispatchEvent(new Event('change', { bubbles: true }));
        }
        suggestedFiles.current.clear();
      }
      for (const [field, { reason, decision, status }] of suggestions) {
        if (!scopeChanged && decision.value === status) continue;
        suggestions.delete(field);
        if (field.value !== reason) continue;
        field.value = '';
        field.dispatchEvent(new Event('input', { bubbles: true }));
      }
    }
    function update() {
      if (!form) return;
      const scopeChanged = hasUnsavedScopeChanges(form);
      clearInvalidSuggestions(scopeChanged);
      setMatch({
        blanks: matchingFields(form, report, true).map(({ kind }) => kind),
        kinds: matchingFields(form, report).map(({ kind }) => kind),
        scopeChanged,
        filled: suggestions.size,
      });
    }
    function schedule(event: Event) {
      if (event.isTrusted && event.target instanceof HTMLInputElement) suggestions.delete(event.target);
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(update);
    }
    function suggestAfterDecision(event: Event) {
      const decision = event.target;
      if (!form || !event.isTrusted || !(decision instanceof HTMLSelectElement) || decision.form !== form) return;
      suggestedFiles.current.delete(decision);
      if (decision.name.endsWith('.status')) markSuggestion(decision, '');
      suggestedDecisions.current.delete(decision);
      const scopeChanged = hasUnsavedScopeChanges(form);
      clearInvalidSuggestions(scopeChanged);
      if (scopeChanged) return;
      const suggestion = matchingFields(form, report).find(match => match.decision === decision);
      if (suggestion) applyReason(suggestion);
    }
    for (const marker of form.querySelectorAll<HTMLInputElement>('input[name$=".suggested"]')) {
      if (!marker.value) continue;
      const decision = form.elements.namedItem(marker.name.replace('.suggested', '.status'));
      const field = form.elements.namedItem(marker.name.replace('.suggested', '.reason'));
      if (!(decision instanceof HTMLSelectElement) || !(field instanceof HTMLInputElement)) continue;
      suggestedDecisions.current.add(decision);
      if (field.value === marker.value) suggestions.set(field, { reason: marker.value, decision, status: decision.value });
    }
    if (initialized.current !== form) {
      initialized.current = form;
      fillDecisions(form, false);
    }
    update();
    form.addEventListener('change', suggestAfterDecision);
    preparation.addEventListener('input', schedule);
    preparation.addEventListener('change', schedule);
    return () => {
      form.removeEventListener('change', suggestAfterDecision);
      preparation.removeEventListener('input', schedule);
      preparation.removeEventListener('change', schedule);
      cancelAnimationFrame(frame);
    };
  }, [report]);

  function fillDecisions(form: HTMLFormElement | null, focus = true) {
    if (!form || hasUnsavedScopeChanges(form)) return;
    const matches = matchingFields(form, report, true);
    for (const match of matches) {
      match.decision.value = match.status;
      suggestedDecisions.current.add(match.decision);
      markSuggestion(match.decision, match.reason);
      match.decision.dispatchEvent(new Event('change', { bubbles: true }));
      applyReason(match);
      const files = report.reuse_options?.[match.kind];
      const reuse = form.elements.namedItem(`forms.${match.kind}.reuse`);
      const upload = form.elements.namedItem(`forms.${match.kind}.document`);
      if (match.status === 'required' && files?.length === 1 && files[0].id.startsWith('milestone-')
          && !report.form_urls[match.kind] && reuse instanceof HTMLSelectElement && !reuse.value
          && upload instanceof HTMLInputElement && !upload.files?.length) {
        reuse.value = files[0].id;
        suggestedFiles.current.set(reuse, reuse.value);
        reuse.dispatchEvent(new Event('change', { bubbles: true }));
      }
    }
    if (focus) focusStep(matches[0]?.decision);
  }

  function fillMatchingReasons(form: HTMLFormElement | null) {
    if (!form || hasUnsavedScopeChanges(form)) return;
    const matches = matchingFields(form, report);
    for (const match of matches) applyReason(match);
    focusStep(matches[0]?.field);
  }

  return <div ref={anchor} className="cr-matching-reasons" hidden={!match.blanks.length && !match.kinds.length && !match.filled}>
    {match.blanks.length > 0 && <>
      <button type="button" className="reports-button" disabled={match.scopeChanged}
        aria-describedby={hintId + '-decisions'} onClick={event => fillDecisions(event.currentTarget.form)}>
        Use {match.blanks.length} matching {match.blanks.length === 1 ? 'decision' : 'decisions'}
      </button>
      <p id={hintId + '-decisions'}>{match.scopeChanged
        ? 'Save activity changes to refresh the suggested decisions.'
        : `Fill blank decisions and editable reasons for ${match.blanks.map(kind => report.form_labels[kind]).join(', ')}. A single matching verified file is selected automatically. Review before endorsement.`}</p>
    </>}
    {match.kinds.length > 0 && <>
      <button type="button" className="reports-button" disabled={match.scopeChanged}
        aria-describedby={hintId} onClick={event => fillMatchingReasons(event.currentTarget.form)}>
        {match.kinds.length === 1 ? 'Use suggested reason' : `Use ${match.kinds.length} matching reasons`}
      </button>
      <p id={hintId}>{match.scopeChanged
        ? 'Save activity changes to refresh the matching reasons.'
        : `Fills blank reasons for ${match.kinds.map(kind => report.form_labels[kind]).join(', ')}.`}</p>
    </>}
    <div role="status">{match.filled > 0 && `Suggested reasons for ${match.filled} ${match.filled === 1 ? 'form' : 'forms'} from included activity records. You can edit them before endorsement.`}</div>
  </div>;
}
