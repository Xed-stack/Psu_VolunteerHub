import { useRef, useState } from 'react';
import { SelectEligible } from '../shared/SelectEligible';

const fields = ['approving_authority', 'approval_identifier', 'decision_date'] as const;
type Field = typeof fields[number];
type Details = Record<Field, string>;

export type ApprovalEvidenceItem = {
  proposal_id: number;
  version: number;
  approval_authority: string | null;
  approval_identifier: string | null;
  decision_date: string | null;
  batch_document_id: number | null;
  covered: boolean;
  has_approval_record?: boolean;
  has_individual_approval_document?: boolean;
};

export function sharedApprovalDetails(items: ApprovalEvidenceItem[]) {
  const suggestions = new Map<number, Details | null>();
  for (const item of items) {
    const id = item.batch_document_id;
    if (id == null || suggestions.get(id) === null) continue;
    const details = {
      approving_authority: item.approval_authority?.trim() || '',
      approval_identifier: item.approval_identifier?.trim() || '',
      decision_date: item.decision_date || '',
    };
    const previous = suggestions.get(id);
    const agrees = !previous || fields.every(field => previous[field] === details[field]);
    suggestions.set(id, item.covered && !item.has_individual_approval_document && agrees
      && fields.every(field => details[field]) ? details : null);
  }
  return suggestions;
}

type DocumentOptions = {
  preview?: string | null;
  documents?: Array<{ id: number; reference: string }>;
  suggestions: ReturnType<typeof sharedApprovalDetails>;
};

export function ApprovalFields({ errors, item, documents, suggestions, preview, inlineUpload = false }: DocumentOptions & {
  item?: ApprovalEvidenceItem;
  inlineUpload?: boolean;
  errors?: Record<string, string>;
}) {
  const pending = useRef<AbortController | null>(null);
  const filled = useRef<Partial<Details>>({});
  const upload = useRef<HTMLInputElement>(null);
  const [hasFile, setHasFile] = useState(false);
  const [feedback, setFeedback] = useState('');
  const [uploadNew, setUploadNew] = useState(inlineUpload);
  const [shared, setShared] = useState(Boolean(item?.batch_document_id));
  const needsFile = !item?.covered && !item?.has_individual_approval_document && !shared;
  const [approvalId, setApprovalId] = useState('');
  const [referenceOverride, setReferenceOverride] = useState<string | null>(null);
  const inferredReference = referenceOverride === null && Boolean(approvalId.trim());
  function clearUntouchedSuggestions(form: HTMLFormElement) {
    pending.current?.abort();
    for (const field of fields) {
      const input = form.elements.namedItem(field);
      if (input instanceof HTMLInputElement && input.value === filled.current[field]) input.value = '';
    }
    filled.current = {};
    if (inlineUpload) setApprovalId((form.elements.namedItem('approval_identifier') as HTMLInputElement).value);
    setFeedback('');
  }

  function selectDocument(select: HTMLSelectElement) {
    const form = select.form;
    if (!form) return;
    if (inlineUpload) setUploadNew(!select.value);
    setShared(Boolean(select.value));
    const supporting = form.elements.namedItem('supporting_document');
    if (supporting instanceof HTMLInputElement) supporting.setCustomValidity('');
    clearUntouchedSuggestions(form);
    const file = form.elements.namedItem('supporting_document');
    if (!select.value || item?.has_individual_approval_document
        || (file instanceof HTMLInputElement && file.files?.length)) return;
    const details = suggestions.get(Number(select.value));
    if (details) suggest(form, details, 'saved evidence');
  }

  function suggest(form: HTMLFormElement, details: Partial<Details>, source: string) {
    for (const field of fields) {
      const input = form.elements.namedItem(field);
      if (!(input instanceof HTMLInputElement) || input.value.trim()) continue;
      const value = details[field];
      if (!value) continue;
      input.value = value;
      filled.current[field] = value;
      if (inlineUpload && field === 'approval_identifier') setApprovalId(value);
    }
    if (Object.keys(filled.current).length) {
      const names = Object.keys(filled.current).map(key => key.replaceAll('_', ' '));
      setFeedback(`Suggested ${names.join(', ')} from ${source}. Review or edit before saving.`);
    } else {
      setFeedback('No clear matches for blank fields. Review the details and enter any missing values.');
    }
  }

  async function readPdf(input: HTMLInputElement) {
    const form = input.form;
    if (!form) return;
    clearUntouchedSuggestions(form);
    const file = input.files?.[0];
    setHasFile(Boolean(file));
    if (file && window.matchMedia('(min-width: 1024px)').matches) {
      const review = form.querySelector('.dm-evidence-actions') ? form : input.closest('.dm-approval-fields');
      review?.scrollIntoView({ block: 'center' });
    }
    if (!file || !preview || !file.name.toLowerCase().endsWith('.pdf')) return;
    if (file.size > 10 * 1024 * 1024) {
      setFeedback('Choose a PDF up to 10 MB.');
      return;
    }
    const request = new AbortController();
    pending.current = request;
    const body = new FormData();
    body.set('document', file);
    body.set('csrf_token', (form.elements.namedItem('csrf_token') as HTMLInputElement).value);
    setFeedback(`Reading ${file.name} for suggestions…`);
    try {
      const response = await fetch(preview, { method: 'POST', body, signal: request.signal,
        headers: { Accept: 'application/json' } });
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (!request.signal.aborted && input.isConnected && input.files?.[0] === file)
        suggest(form, data.values, file.name);
    } catch {
      if (!request.signal.aborted) setFeedback('Could not read this PDF. Enter approval details manually.');
    }
  }

  function message(name: string) {
    return errors?.[name] && <span className="dm-required" role="alert">{errors[name]}</span>;
  }
  return <div className="dm-approval-fields"
    onInput={event => {
      const input = event.target;
      if (!(input instanceof HTMLInputElement)) return;
      delete filled.current[input.name as Field];
      if (inlineUpload && input.name === 'approval_identifier') setApprovalId(input.value);
    }}>
    {uploadNew && <label>Shared approval PDF<input name="shared_document" type="file" accept=".pdf"
      onChange={event => void readPdf(event.currentTarget)} required />{message('shared_document')}</label>}
    {item && <label><span>Approval document {needsFile && <span className="dm-required" aria-hidden="true">*</span>}</span>
      <input ref={upload} name="supporting_document" type="file" accept=".pdf,.docx" required={needsFile}
        onInvalid={({ currentTarget }) => currentTarget.setCustomValidity(documents?.length
          ? 'Upload an approval document or choose a shared document.'
          : 'Upload an approval document before saving.')}
        onChange={({ currentTarget }) => { currentTarget.setCustomValidity(''); void readPdf(currentTarget); }} />{message('supporting_document')}</label>}
    {item && hasFile && errors && <div className="line">
      <button type="button" onClick={() => upload.current?.click()}>Replace</button>
      <button type="button" onClick={() => {
        if (!upload.current) return;
        upload.current.value = '';
        void readPdf(upload.current);
      }}>Remove</button>
    </div>}
    {(uploadNew || item) && <p className="pc-field-hint">A PDF up to 10&nbsp;MB can fill in approval details. Check the suggested values before saving.</p>}
    <label>Approved by<input name="approving_authority" required maxLength={120} defaultValue={item?.approval_authority || ''} />{message('approving_authority')}</label>
    <label>Approval reference number<input name="approval_identifier" spellCheck={false} required maxLength={120} defaultValue={item?.approval_identifier || ''} />{message('approval_identifier')}</label>
    <label>Date of approval<input name="decision_date" type="date" required defaultValue={item?.decision_date || ''} />{message('decision_date')}</label>
    {item && <label>Proposal revision<input name="covered_revision" type="number" required value={item.version} readOnly /></label>}
    {(!!documents?.length || (errors && item)) && <label>Shared approval document<select disabled={!documents?.length} name="batch_document_id" defaultValue={item?.batch_document_id ?? ''}
      onChange={event => selectDocument(event.currentTarget)}>
      <option value="">{inlineUpload ? 'Upload a new PDF' : 'No shared document'}</option>{documents?.map(doc => <option key={doc.id} value={doc.id}>{doc.reference}</option>)}
    </select></label>}
    <p className="pc-field-hint dm-shared-feedback" role="status">{feedback}</p>
    {uploadNew && <>
      <label>Document reference<input name="document_reference" autoComplete="off" required maxLength={120}
        value={referenceOverride ?? approvalId.trim()}
        aria-describedby={inferredReference ? 'dm-group-reference-hint' : undefined}
        onChange={event => setReferenceOverride(event.target.value)} /></label>
      {inferredReference && <p id="dm-group-reference-hint" className="pc-field-hint">Suggested from the approval reference number. Edit it if the PDF has a separate reference.</p>}
    </>}
  </div>;
}

function ConfirmWithEvidence({ reference, count }: { reference: string; count: number }) {
  return <>
    <p className="pc-field-hint">{reference} will cover {count} of {count} {count === 1 ? 'revision' : 'revisions'}. Approving the masterlist uses this approval reference number as the confirmation reference and notifies the campus Coordinator.</p>
    <button className="pc-button" type="submit" name="confirm_masterlist" value="1">
      Save document and approve masterlist
    </button>
  </>;
}

export function ApprovalEvidenceForm({ item, action, csrf, documents, suggestions, preview, single, reference }: DocumentOptions & {
  single: boolean; reference: string;
  item: ApprovalEvidenceItem;
  action: string;
  csrf: string;
}) {
  return <form className="proposal-evidence-form" method="post" action={action} encType="multipart/form-data">
    <input type="hidden" name="csrf_token" value={csrf} />
    <input type="hidden" name="proposal_id" value={item.proposal_id} />
    <ApprovalFields preview={preview} item={item} documents={documents} suggestions={suggestions} />
    {item.covered && <p className="dm-saved">Approval saved</p>}
    <div className="dm-evidence-actions">
      <button className={single && !item.covered ? 'pc-button pc-button--quiet' : 'pc-button'} type="submit">Save approval document only</button>
      {single && !item.covered && <ConfirmWithEvidence reference={reference} count={1} />}
    </div>
  </form>;
}

export function GroupedApprovalEvidenceForm({ items, action, csrf, documents, suggestions, preview, reference }: DocumentOptions & {
  reference: string;
  items: Array<ApprovalEvidenceItem & { reference: string; title: string }>;
  action: string;
  csrf: string;
}) {
  const [selected, setSelected] = useState<number[]>([]);
  const eligible = items.filter(item => !item.covered && !item.has_approval_record);
  if (eligible.length < 2) return null;
  const ids = eligible.map(item => item.proposal_id);
  const selectedCount = selected.filter(id => ids.includes(id)).length;
  return <section className="dm-group-approval" aria-labelledby="dm-group-approval-title">
    <h3 id="dm-group-approval-title">Use one approval document for several versions</h3>
    <p>Select only the exact revisions this document covers. Use the individual forms for revisions that already have evidence.</p>
    <form className="proposal-evidence-form" method="post" action={action} encType="multipart/form-data">
      <input type="hidden" name="csrf_token" value={csrf} />
      <ApprovalFields preview={preview} documents={documents} suggestions={suggestions} inlineUpload />
      <fieldset className="dm-group-revisions">
        <legend>Proposal versions without proof of approval</legend>
        <SelectEligible ids={ids} selected={selected} change={setSelected}
          label="uncovered revisions" className="pc-button pc-button--quiet" />
        {eligible.map(item => <label className="dm-group-choice" key={item.proposal_id}>
          <input type="checkbox" name="revision" value={`${item.proposal_id}:${item.version}`}
            checked={selected.includes(item.proposal_id)}
            onChange={event => {
              const checked = event.currentTarget.checked;
              setSelected(old => checked ? [...old, item.proposal_id] : old.filter(id => id !== item.proposal_id));
            }} />
          <input type="hidden" name="uncovered_revision" value={`${item.proposal_id}:${item.version}`} />
          <span><strong>{item.title}</strong><small>{item.reference} · v{item.version}</small></span>
        </label>)}
      </fieldset>
      <div className="dm-group-submit">
        <button className="pc-button" type="submit" disabled={!selectedCount}>Save document for selected versions</button>
        {!selectedCount && <>
          <p id="dm-group-all-scope">Use this action if the shared document covers every revision listed above.</p>
          <button className="pc-button pc-button--quiet" type="submit" name="coverage_scope" value="all_uncovered"
            aria-describedby="dm-group-all-scope">Save document for all {eligible.length} versions without proof</button>
          {eligible.length === items.length && <ConfirmWithEvidence reference={reference} count={eligible.length} />}
        </>}
      </div>
    </form>
  </section>;
}
