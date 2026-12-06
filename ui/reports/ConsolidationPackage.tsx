import React, { useState } from 'react';
import { ActionForm } from '../shared/ActionForm';
import './consolidation.css';

type Source = { reference: string; version: number; campus: string; campus_id: number; period: string; activity_count: number | null; url: string | null };
export type SavedPackage = { id: number; reference: string; version: number; year: number;
  quarter: number | null; status: string; frozen: Record<string, any>; sources: Source[];
  endorse_url: string | null; workflow_url: string | null; pdf_url: string | null; xlsx_url: string | null;
  receipt_urls: null | { name: string; file: string; view: string; download: string } };
const value = (n: unknown) => n === null || n === undefined || n === '' ? 'Not recorded' : typeof n === 'number' ? n.toLocaleString() : String(n);
const date = (s: string) => s ? new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(new Date(s)) : 'Not recorded';
function Help({ children }: { children: React.ReactNode }) {
  return <details className="cons-help"><summary>ⓘ What to do</summary><p>{children}</p></details>;
}
function Table({ title, headings, rows }: { title: string; headings: string[]; rows: React.ReactNode[][] }) {
  return <div className="cons-table" role="region" aria-label={title} tabIndex={0}><table>
    <caption className="cons-sr">{title}</caption><thead><tr>{headings.map(h => <th scope="col" key={h}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={i}>{row.map((cell, j) => j === 0 ? <th scope="row" key={j}>{cell}</th> : <td key={j}>{cell}</td>)}</tr>)}</tbody>
  </table>{!rows.length && <p>No records in this selection.</p>}</div>;
}

export function ConsolidationPackage({ pack, csrf, campuses, renderPost }: { pack: SavedPackage; csrf: string; campuses: { id: number; name: string }[];
  renderPost?: (action: string, label: string, children?: React.ReactNode, disabled?: boolean) => React.ReactNode }) {
  const f = pack.frozen;
  const params = new URLSearchParams(location.search);
  const tab = params.get('ctab') || 'summary';
  const brief = params.get('brief') === '1';
  const [campus, setCampus] = useState(params.get('source_campus') || '');
  const [category, setCategory] = useState(params.get('source_category') || '');
  function filter(key: string, selection: string) {
    const next = new URL(location.href);
    selection ? next.searchParams.set(key, selection) : next.searchParams.delete(key);
    history.replaceState(null, '', next);
    key === 'source_campus' ? setCampus(selection) : setCategory(selection);
  }
  const period = `${pack.quarter ? `Q${pack.quarter} ` : 'Full year '}${pack.year}`;
  const base = `/workspaces/reports?tab=consolidation&year=${pack.year}&quarter=${pack.quarter || 0}&consolidation_id=${pack.id}${params.get('return_to') ? `&return_to=${encodeURIComponent(params.get('return_to')!)}` : ''}`;
  const sources = pack.sources || [];
  const included = new Set(sources.map(s => s.campus_id));
  const excluded = campuses.filter(c => !included.has(c.id));
  const activities: Record<string, any>[] = f.activities || [];
  const categories: { code: string; label: string; count: number }[] = f.category_totals || [];
  const filtered = activities.filter(a => (!campus || a.campus === campus) && (!category || (a.categories || []).includes(category)));
  const isFiltered = Boolean(campus || category);
  const sum = (key: string) => filtered.length && filtered.every(a => typeof a[key] === 'number') ? filtered.reduce((n, a) => n + a[key], 0) : null;
  const submission = f.onward_submission;
  const receipt = f.package_receipt;
  const endorsed = pack.status === 'endorsed';
  const steps = ['Select sources', 'Consolidate', 'Director endorsement', 'Submission to OVPREI', 'Receipt recorded'];
  const stage = receipt ? 5 : submission ? 4 : endorsed ? 3 : 2;
  const metric = (label: string, n: unknown, note: string) => <div className="cons-metric"><span>{label}</span><strong>{value(n)}</strong><small>{note}</small></div>;
  const post = (action: string, label: string, children?: React.ReactNode, disabled = false) => renderPost ? renderPost(action, label, children, disabled) : <fieldset className="cons-form" disabled={disabled || !pack.workflow_url}>
    <ActionForm action={pack.workflow_url || ''} csrf={csrf} label={label}><input type="hidden" name="action" value={action} />{children}</ActionForm>
  </fieldset>;
  const sourceTable = <Table title="Campus source versions and reporting coverage" headings={['Campus', 'Source version', 'Period', 'Source report activities']} rows={sources.map(s => [s.campus,
    <span>{s.reference} · v{s.version}</span>, s.period, value(s.activity_count)])} />;
  const activityTable = (rows: Record<string, any>[], printing = false) => <Table title="Contributing activities" headings={['Activity reference', 'Title & campus', 'Classification', 'Recorded present', 'Beneficiaries']} rows={rows.map(a => [a.reference,
    <>{a.title}{printing ? (String(a.title).includes(a.campus) ? '' : ` · ${a.campus}`) : <small>{a.campus} · {a.start ? date(a.start) : 'Date not recorded'}</small>}</>,
    (a.categories || [a.category]).join(', '), value(a.recorded_present), value(a.beneficiary_encounters)])} />;
  const evidenceTable = <Table title="Means of Verification index" headings={['Activity reference', 'Form', 'Document', 'Version']} rows={(f.evidence_index || []).map((e: any) => [e.activity, e.kind, e.document, value(e.version)])} />;
  const exclusionNote = <><h3>Authorized exclusions &amp; coverage</h3><p>{included.size} campus sources included. {excluded.length} campuses are outside this saved package, compared with the current campus directory. This does not establish their endorsement status.</p>
    <p>Named participant rosters, private file paths and document binaries are excluded. Beneficiaries are reported encounters; individuals may appear in more than one activity. Recorded presence and reported volunteers are separate measures.</p>
    <p>{(f.exclusions || []).length} saved activity exclusions. Evidence completeness does not verify authenticity or prove impact.</p></>;
  const summaryMetrics = <div className="cons-metrics">
    {metric('Included activities', isFiltered ? filtered.length : f.overall_count, 'One activity counted once in the saved package')}
    {metric('Recorded present', isFiltered ? sum('recorded_present') : f.attendance_verified, 'Recorded physical presence only')}
    {metric('Beneficiaries reached', isFiltered ? sum('beneficiary_encounters') : f.beneficiary_encounters, 'Reported encounters; individuals may repeat')}
    {metric('Reported actual volunteers', isFiltered ? null : f.reported_volunteers, 'From saved source reports; separate from attendance')}
  </div>;

  if (brief) return <div className="cons cons-brief">
    <header className="cons-head cons-no-print"><div><h1>Executive brief &amp; detailed annex</h1><p>Saved package · A4 summary, activity appendix and evidence index.</p></div><div className="cons-actions"><a href={base}>Back to consolidation</a><button className="cons-primary" onClick={() => window.print()}>Print A4 brief</button></div></header>
    <article className="cons-print-area">
      <section className="cons-print-section"><div className="cons-letterhead"><div className="cons-identity"><img src="/static/assets/PSU-logo.png" width="40" height="40" alt="" /><div><strong>Pangasinan State University</strong><small>Extension Services</small></div></div><div>{pack.reference} · v{pack.version}<small>Saved on {date(f.saved_on)} · {pack.status}</small></div></div>
        <h1>{period} University Extension Executive Brief</h1>{summaryMetrics}
        <h2>Category breakdown</h2><Table title="Category breakdown" headings={['Indicator category', 'Activities']} rows={categories.map(c => [`${c.code} · ${c.label}`, c.count])} />
        <h2>Factual findings &amp; reporting coverage</h2>{exclusionNote}<p>Figures come from this saved consolidation version. Corrections to source reports do not recalculate this package. Indicator categories can overlap.</p>
      </section>
      <section className="cons-print-section"><h2>Detailed annex — {pack.reference} v{pack.version}</h2><h3>1. Campus source versions &amp; coverage</h3>{sourceTable}<h3>2. All contributing activities ({activities.length})</h3>{activityTable(activities, true)}</section>
      <section className="cons-print-section"><h2>Detailed annex — MOVs index &amp; exclusions</h2><h3>3. Means of Verification index</h3>{evidenceTable}{exclusionNote}
        <p>Generated from saved consolidation {pack.reference} v{pack.version}. Print page count adapts to the number of records.</p></section>
    </article>
  </div>;

  return <div className="cons">
    <header className="cons-head"><div><h1>Director consolidation &amp; executive package</h1><p>{period} · {included.size} campus sources included. Exporting does not record onward submission.</p></div>
      <div className="cons-actions"><a href={`/workspaces/reports?year=${pack.year}&quarter=${pack.quarter || 0}`}>← Back to reports</a><a href={`${base}&brief=1`}>Printable brief</a></div></header>
    <ol className="cons-timeline" aria-label="Package progress">{steps.map((s, i) => <li key={s} className={i < stage ? 'done' : i === stage ? 'current' : ''} aria-current={i === stage ? 'step' : undefined}><span>{i < stage ? '✓' : i + 1}</span><div>{s}<small>{i < stage ? 'Recorded' : i === stage ? 'Current step' : 'Upcoming'}</small></div></li>)}</ol>
    <div className="cons-filters"><label>Year<select defaultValue={pack.year} disabled><option>{pack.year}</option></select></label>
      <label>Quarter<select defaultValue={pack.quarter || 0} disabled><option value={pack.quarter || 0}>{pack.quarter ? `Q${pack.quarter}` : 'Full year'}</option></select></label>
      <label>Campus<select value={campus} onChange={e => filter('source_campus', e.target.value)}><option value="">All included ({included.size})</option>{Array.from(new Set(sources.map(s => s.campus))).map(c => <option key={c}>{c}</option>)}</select></label>
      <label>Category<select value={category} onChange={e => filter('source_category', e.target.value)}><option value="">All categories</option>{categories.map(c => <option key={c.code} value={c.code}>{c.code} · {c.label}</option>)}</select></label>
      <label>Figure basis<select defaultValue="snapshot"><option value="snapshot">Endorsed source figures (snapshot)</option></select></label>
      <a href={`/workspaces/reports?tab=consolidation&year=${pack.year}&quarter=${pack.quarter || 0}`}>Choose another period / package</a></div>
    <aside className="cons-notice"><strong>ⓘ Figure basis</strong><p>Campus-private drafts are excluded. This saved version is a frozen snapshot. Campus and category filters narrow the on-screen activity view; printable brief, PDF and Excel use the full saved package. Demographic, SDG and annual target figures are not stored in this snapshot.</p></aside>
    <nav className="cons-tabs" aria-label="Consolidation sections">{[['summary', 'Summary & Brief'], ['receipt', 'Receipt Evidence'], ['annex', 'Detailed Annex'], ['sources', 'Source Versions']].map(([id, label]) => <a key={id} href={`${base}&ctab=${id}&source_campus=${encodeURIComponent(campus)}&source_category=${encodeURIComponent(category)}`} aria-current={tab === id ? 'page' : undefined}>{label}</a>)}</nav>
    {tab === 'summary' && <>
      <section className="cons-hero"><div><small>{pack.reference} · v{pack.version} · {pack.status}</small><h2>{period} endorsed source accomplishments</h2><p>{isFiltered ? `${campus || 'All included campuses'} · ${category || 'All categories'}` : 'Saved university package'} · Saved {date(f.saved_on)}</p></div></section>
      {summaryMetrics}<div className="cons-category">{categories.filter(c => !category || c.code === category).map(c => <section className="cons-card" key={c.code}><small>{c.code}</small><h3>{c.label}</h3><strong>{campus ? filtered.filter(a => (a.categories || []).includes(c.code)).length : c.count} activities</strong></section>)}</div>
      <div className="cons-grid"><section className="cons-card"><h2>Executive brief preview</h2><p>Printable A4 brief and Excel workbook from this saved version.</p><p>{included.size} campus sources are included. {excluded.length} campuses are outside this package. Missing values remain “Not recorded”.</p><div className="cons-actions"><a href={`${base}&brief=1`}>Open printable A4 brief</a>{pack.pdf_url && <a href={pack.pdf_url}>Export PDF</a>}{pack.xlsx_url && <a href={pack.xlsx_url}>Export Excel</a>}</div><small>Named rosters and private document binaries are excluded.</small></section>
        <section className="cons-card"><h2>Source versions</h2><p>{sources.length} saved report versions · {included.size} campuses</p><p className="cons-source-summary">{sources.map(s => `${s.campus} · ${s.reference} v${s.version}`).join(' • ')}</p><a href={`${base}&ctab=sources`}>Review source coverage</a></section></div>
    </>}
    {tab === 'sources' && <div className="cons-grid"><section className="cons-card"><h2>Included endorsed versions</h2><p>Exact source versions saved in this package. Later revisions do not replace them.</p><ul className="cons-list">{sources.map(s => <li key={`${s.reference}-${s.version}`}><span>{s.campus}<small>{s.reference} · v{s.version} · {s.period}</small></span>{s.url && <a href={s.url}>Open report</a>}</li>)}</ul></section><section className="cons-card"><h2>Campuses outside this package</h2><p>Compared with the current campus directory. Exclusion may reflect source selection; it does not imply the campus has no endorsed report.</p><ul className="cons-list">{excluded.map(c => <li key={c.id}>{c.name}<span className="cons-pill">Excluded</span></li>)}</ul>{!excluded.length && <p>All current campuses are represented.</p>}<small>Campus-private draft contents are never exposed.</small></section></div>}
    {tab === 'annex' && <><section className="cons-card"><h2>Campus source versions &amp; reporting coverage</h2>{sourceTable}</section><section className="cons-card"><h2>All contributing activities ({filtered.length} shown)</h2>{activityTable(filtered)}<p>Sum of reported beneficiary encounters. Individuals may repeat across activities.</p></section><section className="cons-card"><h2>Means of Verification (MOVs) index &amp; exclusions</h2>{evidenceTable}{exclusionNote}<p>Excel sheets: Summary, Activities, Means of Verification, Campus Comparison, Categories, Exclusions.</p></section></>}
    {tab === 'receipt' && <section className="cons-card"><div className="cons-card-head"><h2>Receipt evidence review</h2><span className="cons-pill">{receipt?.correction_reason ? 'Correction requested' : receipt?.reviewed_at ? 'Review recorded' : pack.receipt_urls ? 'Uploaded — awaiting review' : 'Not uploaded'}</span></div><p>{pack.reference} · v{pack.version}</p>
      {pack.receipt_urls ? <><div className="cons-document"><header>{pack.receipt_urls.name}<a href={pack.receipt_urls.download}>Download</a></header>{/\.(pdf|png|jpe?g|webp)$/i.test(pack.receipt_urls.name) ? <iframe title="Package receipt evidence preview" src={pack.receipt_urls.file} /> : <p>This file format is available through the protected download link.</p>}<footer><span>Protected document preview</span><a href={pack.receipt_urls.view} target="_blank" rel="noopener">Open full width</a></footer></div><p>Opening this document does not verify it. Review the reference, date and issuing office against the actual receipt.</p>{receipt?.reviewed_at ? <p>Director review recorded on {date(receipt.reviewed_at)}.</p> : post('review', 'Verify uploaded evidence')}</> : <p>No package receipt evidence is attached. Record a submission, then attach the receipt in Step 3 below.</p>}{receipt && <div className="cons-receipt-actions">
        {receipt.correction_reason && <p role="status">Correction requested: {receipt.correction_reason}</p>}
        <details className="cons-help"><summary>{pack.receipt_urls ? 'Replace receipt evidence' : 'Attach receipt evidence'}</summary>{post('receipt_evidence', 'Save receipt evidence', <label>Receipt file (PDF or DOCX)<input type="file" name="receipt_document" accept=".pdf,.docx" required /></label>)}</details>
        {pack.receipt_urls && <details className="cons-help"><summary>Request correction</summary>{post('correction', 'Record correction request', <label>Correction reason (required)<textarea name="reason" required maxLength={1000} rows={3} /></label>)}<small>Records the request here. Contact the issuing office separately.</small></details>}
      </div>}</section>}
    {(tab === 'summary' || tab === 'receipt') && <div className="cons-grid cons-workflow"><section className="cons-card"><h2>Step 1 — Director endorsement</h2><Help>Review the saved figures, included source versions and coverage. Record endorsement only after the package is ready. This locks the saved version; source corrections require a new package.</Help>
      {pack.endorse_url ? <ActionForm action={pack.endorse_url} csrf={csrf} label="Record Director endorsement" confirm="Endorse this saved package? Later corrections require a new package.">{null}</ActionForm> : <p>{endorsed ? `Endorsed ${date(f.endorsed_at)}` : 'Endorsement is unavailable for this account.'}</p>}
      <h3>Step 2 — Submission to OVPREI</h3><Help>After endorsement and actual submission, enter the official transmittal or submission reference and submission date. Exporting a PDF or workbook does not submit it to OVPREI.</Help>
      {submission ? <p>Submission {submission.reference} · {date(submission.date)}</p> : post('submission', 'Record submission to OVPREI', <div className="cons-fields"><label>Submission reference (required)<input name="submission_reference" autoComplete="off" spellCheck={false} required maxLength={120} disabled={!endorsed} /></label><label>Submission date (required)<input type="date" name="submitted_at" required disabled={!endorsed} /></label></div>, !endorsed)}
      {!endorsed && <small>Record Director endorsement before recording submission.</small>}</section>
      <section className="cons-card"><h2>Step 3 — Receipt recorded</h2><Help>Once OVPREI acknowledges receipt, enter its receipt reference and received date. Attach the issued receipt if available. Receipt recording is separate from submission; a later review records a human check of the evidence.</Help>
      {receipt ? <p>Receipt {receipt.reference} · {date(receipt.date)}. {pack.receipt_urls ? <a href={`${base}&ctab=receipt`}>Review receipt evidence</a> : 'No evidence attached.'}</p> : post('receipt', 'Record receipt', <><div className="cons-fields"><label>Receipt reference (required)<input name="receipt_reference" autoComplete="off" spellCheck={false} required maxLength={120} disabled={!submission} /></label><label>Receipt date (required)<input name="received_at" type="date" min={submission?.date?.slice(0, 10)} required disabled={!submission} /></label></div><label>Supporting receipt evidence (PDF or DOCX, optional)<input name="receipt_document" type="file" accept=".pdf,.docx" disabled={!submission} /></label></>, !submission)}
      {!submission && <small>Record submission to OVPREI before recording receipt.</small>}</section></div>}
  </div>;
}
