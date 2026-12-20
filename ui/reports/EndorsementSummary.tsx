import type { ReportSelection } from './main';

export type EndorsementEdits = {
  revision: string | undefined;
  results?: FormData;
  forms?: FormData;
  activities: Map<number, FormData>;
  exclusions?: FormData;
  additions?: FormData;
};

export const resultRows = [
  ['Beneficiaries', 'beneficiaries', 'beneficiaries'],
  ['Beneficiary groups', 'beneficiary_groups', 'beneficiary_groups'],
  ['Volunteers', 'volunteers', 'reported_volunteers'],
  ['Services', 'services', 'services'],
  ['Outcomes', 'outcomes', 'outcomes'],
] as const;

export function expectedValue(report: ReportSelection, key: string) {
  return report.expected[key] ?? report.expected_defaults?.[key] ?? '';
}

export const additionalActualResults = [
  ['Challenges', 'challenges'],
  ['Recommendations', 'recommendations'],
  ['Survey summary', 'survey_summary'],
  ['Documented hours', 'documented_hours'],
] as const;

function textField(form: FormData, name: string) {
  const value = form.get(name);
  return typeof value === 'string' ? value.trim() : '';
}

export const reasonFieldId = (kind: string) => `cr-form-reason-${kind}`;

function currentFormDecision(report: ReportSelection, kind: string, edits?: FormData) {
  return edits ? {
    status: textField(edits, `forms.${kind}.status`),
    reason: textField(edits, `forms.${kind}.reason`),
  } : {
    status: report.form_statuses[kind]?.status,
    reason: report.form_statuses[kind]?.reason?.trim(),
  };
}

export function missingReasonKinds(report: ReportSelection, edits?: FormData) {
  return report.form_kinds.filter(kind => {
    const { status, reason } = currentFormDecision(report, kind, edits);
    return (status === 'required' || status === 'not_applicable') && !reason;
  });
}

function attachment(report: ReportSelection, kind: string, edits?: FormData) {
  const savedFile = report.form_urls[kind]?.name;
  const decision = edits ? textField(edits, `forms.${kind}.status`) : report.form_statuses[kind]?.status;
  const reuse = edits ? textField(edits, `forms.${kind}.reuse`) : '';
  const source = report.reuse_options?.[kind]?.find(option => option.id === reuse);
  const upload = edits?.get(`forms.${kind}.document`);

  if (reuse && (!source || decision !== 'required')) {
    return source ? `Suggested only · ${source.label}` : 'Selected activity file is unavailable';
  }
  const file = source?.label || (upload instanceof File && upload.name ? upload.name : '')
    || ((!edits || decision === 'required') ? savedFile : '');
  if (file && decision) return decision === 'not_applicable' ? `Not applicable · ${file}` : file;
  if (decision === 'required') return 'Required file missing';
  if (decision === 'not_applicable') return 'Not applicable';
  if (!edits && kind === 'terminal_report' && report.terminal_report_suggestion) {
    const suggested = report.reuse_options?.[kind]?.find(option => option.id === report.terminal_report_suggestion);
    return suggested ? `Suggested only · ${suggested.label}` : 'Suggested file is unavailable';
  }
  return 'Decision needed';
}

function ActivityWarnings({ report, edits }: { report: ReportSelection; edits: EndorsementEdits | null }) {
  const excluded = new Set(edits?.exclusions
    ? edits.exclusions.getAll('exclusion.activity_id').map(Number)
    : report.exclusions.map(row => row.activity_id));
  const additions = new Set(edits?.additions?.getAll('activity_id').map(Number));
  const pending = report.eligible_activities.filter(item => additions.has(item.id));
  const gaps = report.items.flatMap(item => {
    if (excluded.has(item.activity_id)) return [];
    const form = edits?.activities.get(item.id);
    const suggestion = report.terminal_items?.[item.id];
    const classified = form ? form.has('conducted') || form.has('participated') : item.conducted || item.participated || !!suggestion?.role;
    const encounters = form ? textField(form, `item.${item.id}.beneficiary_encounters`) !== ''
      : item.beneficiary_encounters != null || suggestion?.encounters != null;
    if (classified && encounters) return [];
    return [{ item, classified, encounters }];
  });
  const count = gaps.length + pending.length;
  return <div role="status">{count > 0 && <section className="cr-notice is-warning cr-activity-gaps">
    <h4>Missing activity details ({count})</h4>
    <p>You can still endorse.{' '}
      {(pending.length > 0 || gaps.some(gap => !gap.classified)) && 'Unclassified activities count toward neither Conducted nor Participated. '}
      {(pending.length > 0 || gaps.some(gap => !gap.encounters)) && 'A blank encounter count leaves the quarterly encounter total unreported.'}
    </p>
    <ul>
      {gaps.map(({ item, classified, encounters }) => <li key={item.id}>
        <strong>{item.title}</strong> · {item.reference}
        <div>
          {!classified && <a href={`#cr-classification-${item.id}`} aria-label={`Choose Conducted or Participated for ${item.title}`}>Choose Conducted or Participated</a>}
          {!encounters && <a href={`#cr-encounters-${item.id}`} aria-label={`Enter beneficiary encounters for ${item.title}`}>Enter beneficiary encounters</a>}
        </div>
      </li>)}
      {pending.map(item => <li key={`new-${item.id}`}><strong>{item.title}</strong> · {item.reference}</li>)}
    </ul>
    {pending.length > 0 && <p>Choose Save all changes to add classifications and encounters for newly selected activities before endorsement.</p>}
  </section>}</div>;
}

export function EndorsementSummary({ report, edits }: { report: ReportSelection; edits: EndorsementEdits | null }) {
  const current = edits?.revision === report.draft_revision ? edits : null;
  const missingReasons = missingReasonKinds(report, current?.forms);
  const terminal = currentFormDecision(report, 'terminal_report', current?.forms);
  const choices = report.reuse_options?.terminal_report ?? [];
  const verified = report.terminal_actual_suggestion ?? (choices.length === 1 && choices[0].id.startsWith('milestone-')
    ? { source_id: choices[0].id, label: choices[0].label } : undefined);
  const selected = current?.forms && textField(current.forms, 'forms.terminal_report.reuse');
  const upload = current?.forms?.get('forms.terminal_report.document');
  const attached = selected || (upload instanceof File && upload.name ? '' : report.terminal_attachment_source);
  const sourceMissing = verified && (terminal.status !== 'required' || attached !== verified.source_id);
  function expectedCell(key: string) {
    const value = current?.results ? textField(current.results, `expected.${key}`) : expectedValue(report, key).trim();
    const suggested = value && report.expected[key] == null && value === report.expected_defaults?.[key]?.trim();
    return <td>{value || 'Not recorded'}{suggested && <small>Suggested from proposal</small>}</td>;
  }
  function actualValue(key: string) {
    if (current?.results) return textField(current.results, `actual.${key}`);
    if (key === 'recommendations' && report.impact_suggestion?.automatic) return report.impact_suggestion.value || '';
    return report.actual[key]?.trim()
      || report.supporting_suggestions?.[key]?.value
      || report.terminal_actual_suggestion?.values[key]
      || (key === 'reported_volunteers' && report.reported_volunteer_suggestion != null
        ? String(report.reported_volunteer_suggestion) : '');
  }
  const extra = additionalActualResults.flatMap(([label, key]) => {
    const value = actualValue(key);
    return value ? [[label, value] as const] : [];
  });
  return <section className="cr-endorsement-summary" aria-labelledby="cr-endorsement-summary">
    <h3 id="cr-endorsement-summary">Review before endorsement</h3>
    {report.replaces_version && report.return_reason && <div className="cr-notice is-warning">
      <h4>Director’s correction request for v{report.replaces_version}</h4>
      <p>{report.return_reason}</p>
    </div>}
    <div className="cr-endorsement-summary-grid">
      <div>
        <table aria-label="Results to endorse">
          <thead><tr><th scope="col">Result</th><th scope="col">Expected</th><th scope="col">Actual</th></tr></thead>
          <tbody>{resultRows.map(([label, expected, actual]) => <tr key={expected}>
            <th scope="row">{label}</th>
            {expectedCell(expected)}
            <td>{actualValue(actual) || 'Not recorded'}</td>
          </tr>)}</tbody>
        </table>
        {extra.length > 0 && <dl>{extra.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>}
        <a href="#cr-results">Edit results</a>
      </div>
      <div>
        <h4>Attachments</h4>
        <dl>{report.form_kinds.map(kind => {
          const { status: decision, reason } = currentFormDecision(report, kind, current?.forms);
          return <div key={kind}>
            <dt>{report.form_labels[kind]}</dt><dd>{attachment(report, kind, current?.forms)}</dd>
            {decision && reason && <dd>Reason · {reason}</dd>}
          </div>;
        })}</dl>
        <a href="#cr-forms">Edit attachments</a>
      </div>
    </div>
    <ActivityWarnings report={report} edits={current} />
    {sourceMissing && <div className="cr-notice is-warning" role="status">
      <strong>Verified activity file will not be attached to this quarterly report</strong>
      <p>{verified.label}</p>
      <p>Results and attachments are separate. {terminal.status === 'not_applicable'
        ? 'The Director will see Not applicable for the terminal report.'
        : 'The Director will see only the attachments listed above.'}</p>
      <a href="#cr-attachment-terminal_report">Review the terminal decision and file</a>
    </div>}
    {missingReasons.length > 0 && <section className="cr-notice is-warning cr-missing-reasons" aria-labelledby="cr-missing-reasons">
      <h4 id="cr-missing-reasons">Reasons needed before endorsement</h4>
      <ul>{missingReasons.map(kind => <li key={kind}>
        <a href={`#${reasonFieldId(kind)}`}>Add reason for {report.form_labels[kind]}</a>
      </li>)}</ul>
    </section>}
  </section>;
}
