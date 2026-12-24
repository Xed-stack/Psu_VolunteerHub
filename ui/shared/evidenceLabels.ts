const forms: Record<string, string> = {
  proposal: 'PSU Outreach & Volunteerism Proposal Form',
  post_evaluation: 'Outreach & Volunteer Evaluation Form',
  terminal_report: 'Extension Terminal Report',
  client_survey: 'Client Satisfaction Survey',
  report: 'Supporting evidence',
};

export function evidenceLabel(kind: string) {
  return forms[kind] || kind.replace(/_/g, ' ').replace(/\b\w/g, letter => letter.toUpperCase());
}

export function readableRequirement(value: string) {
  return value.replace(/\b(post_evaluation|terminal_report|client_survey)\b/g, evidenceLabel)
    .replace(/\bproposal:/g, forms.proposal + ':')
    .replaceAll('required form has no document', 'upload the required file')
    .replaceAll('Terminal report applicability not recorded', 'No decision was recorded on whether the terminal report is required')
    .replaceAll('Terminal report not applicable needs a reason', 'A reason is required for marking the terminal report not applicable')
    .replaceAll('No supporting evidence file recorded', 'No supporting document has been saved');
}
