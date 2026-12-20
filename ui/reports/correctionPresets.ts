import { focusStep } from '../shared/focusStep';

export function focusCorrection(input: HTMLInputElement, original: unknown) {
  focusStep(input);
  if (input.value && input.value === String(original ?? '') && window.matchMedia('(min-width: 1024px)').matches) {
    input.select();
  }
}

export const correctionPresets = [
  { label: 'Services delivered', note: 'Specify the services delivered and describe each one.', field: 'actual.services' },
  { label: 'Beneficiary count', note: 'Reconcile the beneficiary count with the verified evaluation.', field: 'actual.beneficiaries' },
  { label: 'Volunteer count', note: 'Check the reported volunteer count against the attendance records.', field: 'actual.reported_volunteers' },
  { label: 'Activity outcomes', note: 'Describe the observed outcomes supported by the activity records.', field: 'actual.outcomes' },
  { label: 'Supporting documents', note: 'Check the attached forms and replace any incorrect evidence.', field: '' },
];
