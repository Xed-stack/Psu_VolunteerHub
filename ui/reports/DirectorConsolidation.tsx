import React, { useEffect, useRef, useState } from 'react';
import type { Workspace } from './main';
import { ConsolidationPackage } from './ConsolidationPackage';
import './director-consolidation.css';

type Candidate = {id: number; reference: string; version: number; campus_id: number; campus: string;
  scope: string; quarter: number | null; year: number; endorsed_at: string | null; activity_count: number | null; url: string};
type PackageRow = {id: number; reference: string; version: number; year: number; quarter: number | null;
  status: string; raw_status: string; historical: boolean; actor: string | null; saved_on: string | null};
export type ConsolidationUI = {year: number; quarter: number; candidates: Candidate[]; packages: PackageRow[];
  selected_ids: number[]; invalid_sources: Array<{id: number; reference: string; version: number | null; reason: string}>;
  historical: boolean; stage: string; history: Array<{id: number; version: number; actor: string; note: string; reason: string | null; date: string | null}>};
type Feedback = {tone: string; title: string; message: string};
const shown = (value: unknown) => value == null || value === '' ? 'Not recorded' : typeof value === 'number' ? value.toLocaleString('en-PH') : String(value);
const period = (year: number, quarter: number | null) => `${quarter ? `Q${quarter}` : 'Full year'} ${year}`;
function date(value: string | null) {
  if (!value) return 'Not recorded';
  const parsed = new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : value.length === 10 ? `${value}T00:00:00Z` : `${value}Z`);
  return Number.isNaN(parsed.valueOf()) ? 'Not recorded' : new Intl.DateTimeFormat('en-PH', {dateStyle:'medium', timeZone:'Asia/Manila'}).format(parsed);
}
function Badge({children, tone = ''}: {children: React.ReactNode; tone?: string}) { return <span className={`uc-badge ${tone ? `is-${tone}` : ''}`}>{children}</span>; }
function formSignature(form: FormData) {
  return JSON.stringify([...form.entries()].filter(([key]) => !['csrf_token','request_key'].includes(key)).map(([key,value]) =>
    [key, value instanceof File ? [value.name,value.size,value.lastModified] : value]));
}

export function DirectorConsolidation({initial, csrf}: {initial: Workspace; csrf: string}) {
  const [data,setData] = useState(initial);
  const meta = data.consolidation_ui!;
  const pack = data.selected_consolidation;
  const params = new URLSearchParams(location.search);
  const revise = params.get('revise') === '1' && !meta.historical;
  const [selection,setSelection] = useState<number[]>(meta.selected_ids);
  const [year,setYear] = useState(String(meta.year));
  const [quarter,setQuarter] = useState(String(meta.quarter));
  const [busy,setBusy] = useState('');
  const [feedback,setFeedback] = useState<Feedback | null>(null);
  const [retry,setRetry] = useState<{action: string; form: FormData; label: string; element?: HTMLFormElement} | null>(null);
  const [formDirty,setFormDirty] = useState(false);
  const [sourcePage,setSourcePage] = useState(()=>Math.max(1,parseInt(params.get('source_page')||'1',10)||1));
  const dialog = useRef<HTMLDialogElement>(null);
  const notice = useRef<HTMLDivElement>(null);
  const sourceRegion = useRef<HTMLDivElement>(null);
  const inFlight = useRef(false);
  const requestKeys = useRef(new Map<string,{signature:string; key:string}>());
  const frozen = pack?.frozen || {};
  const historical = meta.historical;
  const locked = Boolean(pack && (historical || pack.status !== 'draft') && !revise);
  const sourceDirty = selection.slice().sort((a,b)=>a-b).join(',') !== meta.selected_ids.slice().sort((a,b)=>a-b).join(',');
  const dirty = sourceDirty || formDirty;
  const submission = frozen.onward_submission;
  const receipt = frozen.package_receipt;
  const isDirector = data.role === 'director';
  const invalid = meta.invalid_sources.filter(row => selection.includes(row.id));
  const canSave = isDirector && !locked && !historical && !busy && selection.length > 0 && !invalid.length && (sourceDirty || !pack || revise);
  const canEndorse = isDirector && pack?.status === 'draft' && selection.length > 0 && !historical && !revise && !sourceDirty && !invalid.length && !busy;
  const activeTab = ['summary','sources','annex','receipt'].includes(params.get('ctab') || '') ? params.get('ctab')! : 'summary';
  const sourceCount = new Set((locked ? pack?.sources || [] : meta.candidates.filter(row=>selection.includes(row.id))).map(row=>row.campus_id)).size;
  const includedNames = [...new Set((locked ? pack?.sources || [] : meta.candidates.filter(row=>selection.includes(row.id))).map(row=>row.campus))];
  const includedIds = new Set((locked ? pack?.sources || [] : meta.candidates.filter(row=>selection.includes(row.id))).map(row=>row.campus_id));
  const outside = data.campuses.filter(row=>!includedIds.has(row.id));
  const record = meta.packages.find(row=>row.id===pack?.id);
  const state = historical ? `Historical version · ${meta.stage}` : revise ? 'Preparing revised draft' : sourceDirty ? 'Draft · Unsaved source changes' : meta.stage;
  const done = !pack ? 0 : receipt ? 5 : submission ? 4 : pack.status === 'endorsed' ? 3 : 2;
  const currentStep = !pack ? selection.length ? 1 : 0 : sourceDirty || revise ? 1 : done;
  const pages = Math.max(1,Math.ceil(meta.candidates.length/10));
  const currentPage = Math.min(sourcePage,pages);
  function url(id?: number, tab?: string) {
    const next = new URL('/workspaces/reports',location.origin);
    next.searchParams.set('tab','consolidation'); next.searchParams.set('year',String(meta.year)); next.searchParams.set('quarter',String(meta.quarter));
    if (id) next.searchParams.set('consolidation_id',String(id));
    if (tab) next.searchParams.set('ctab',tab);
    for(const key of ['source_campus','source_category']) if(params.get(key)) next.searchParams.set(key,params.get(key)!);
    if(params.get('return_to')) next.searchParams.set('return_to',params.get('return_to')!);
    return next.toString();
  }
  function sourcePageTo(page:number) {
    const next=new URL(location.href);next.searchParams.set('source_page',String(page));history.replaceState(null,'',next);setSourcePage(page);
  }
  let back = `/workspaces/reports?tab=reports&year=${meta.year}&quarter=${meta.quarter}`;
  try {
    const supplied=params.get('return_to');
    if(supplied){const target=new URL(supplied,location.origin);if(target.origin===location.origin&&target.pathname==='/workspaces/reports'&&target.searchParams.get('tab')==='reports')back=target.toString();}
  }catch{/* Invalid return URLs use the scoped reports list. */}

  useEffect(()=>{
    let current = location.href;
    function click(event: MouseEvent) {
      const link=(event.target as Element).closest<HTMLAnchorElement>('a[href]');
      if (!link || (new URL(link.href).pathname===location.pathname && new URL(link.href).search===location.search && new URL(link.href).hash)) return;
      if (inFlight.current || (dirty && !window.confirm('Leave this package? Unsaved source changes or entered values will be lost.'))) {
        event.preventDefault(); event.stopImmediatePropagation();
      }
    }
    function unload(event:BeforeUnloadEvent) { if(inFlight.current || dirty) {event.preventDefault();event.returnValue='';} }
    function pop(event:PopStateEvent) {
      if (!inFlight.current && (!dirty || window.confirm('Leave this package? Unsaved changes will be lost.'))) {current=location.href;return;}
      event.stopImmediatePropagation();history.pushState(null,'',current);
    }
    document.addEventListener('click',click,true);window.addEventListener('beforeunload',unload);window.addEventListener('popstate',pop,true);
    return ()=>{document.removeEventListener('click',click,true);window.removeEventListener('beforeunload',unload);window.removeEventListener('popstate',pop,true);};
  },[dirty]);

  function navigate(destination:string) {
    if(inFlight.current || dirty && !window.confirm('Leave this package? Unsaved changes will be lost.')) return;
    location.assign(destination);
  }
  async function load(id?:number) {
    const query=new URLSearchParams({year:String(meta.year),quarter:String(meta.quarter)});
    if(id) query.set('consolidation_id',String(id));
    const response=await fetch(`/api/v1/workspaces/reports?${query}`,{credentials:'same-origin',redirect:'error',signal:AbortSignal.timeout(20000),headers:{Accept:'application/json'}});
    const body=await response.json();
    if(!response.ok || !body.consolidation_ui) throw new Error(body.error || 'Unable to refresh the saved package.');
    return body as Workspace;
  }
  async function mutate(action:string, form:FormData, label:string, element?:HTMLFormElement) {
    if(inFlight.current || !csrf) return;
    const signature=formSignature(form);
    const saved=requestKeys.current.get(action);
    const key=saved?.signature===signature ? saved.key : crypto.randomUUID();
    requestKeys.current.set(action,{signature,key});
    form.set('request_key',key);form.set('csrf_token',csrf);
    inFlight.current=true;setBusy(label);setRetry(null);
    setFeedback({tone:'info',title:`${label}…`,message:'Saving this action. Duplicate submissions and navigation are guarded.'});
    try {
      const response=await fetch(action,{method:'POST',body:form,credentials:'same-origin',redirect:'error',signal:AbortSignal.timeout(25000),headers:{Accept:'application/json','X-CSRFToken':csrf}});
      const body=await response.json().catch(()=>({}));
      if(!response.ok || !body.package_id) throw new Error(body.error || 'Unable to confirm whether the action completed.');
      const fresh=await load(body.package_id);
      setData(fresh);
      if(action===data.consolidation_save_url) setSelection(fresh.consolidation_ui!.selected_ids);
      element?.reset();if(element) element.dataset.ucDirty='false';
      setFormDirty(Boolean(document.querySelector('.uc form[data-uc-dirty=true]')));
      const next=new URL(url(body.package_id,activeTab));
      if(params.get('source_campus')) next.searchParams.set('source_campus',params.get('source_campus')!);
      if(params.get('source_category')) next.searchParams.set('source_category',params.get('source_category')!);
      history.replaceState(null,'',next);
      setFeedback({tone:'success',title:`Saved ${body.reference} · v${body.version}`,message:action===data.consolidation_save_url
        ? 'The saved source versions and university totals have been refreshed. This action did not endorse or submit the package.'
        : 'The recorded package stage, dates and references have been refreshed.'});
    } catch(failure) {
      setFeedback({tone:'error',title:'Unable to confirm the package action',message:`${failure instanceof Error && !(failure instanceof DOMException) && !(failure instanceof SyntaxError) ? failure.message : 'Connection interrupted.'} Your selection and entered values have been retained. Retry checks the saved request before repeating it.`});
      setRetry({action,form,label,element});
      // Refresh eligibility without discarding the attempted selection or entered forms.
      try {setData(await load(pack?.id));} catch { /* The retained values remain usable for Retry. */ }
    } finally {inFlight.current=false;setBusy('');requestAnimationFrame(()=>notice.current?.focus());}
  }
  function save() {
    if(!canSave || !data.consolidation_save_url) return;
    const form=new FormData();form.set('year',String(meta.year));form.set('quarter',String(meta.quarter));
    if(pack) form.set('base_id',String(pack.id));selection.forEach(id=>form.append('report_id',String(id)));
    void mutate(data.consolidation_save_url,form,'Saving package');
  }
  function workflowForm(action:string,label:string,children?:React.ReactNode,disabled=false) {
    return <form className="uc-workflow-form" method="post" action={pack?.workflow_url || ''} data-managed-dirty="true" onSubmit={event=>{
      event.preventDefault(); if(!pack?.workflow_url || disabled || busy) return;
      const form=event.currentTarget;
      const text=form.querySelector<HTMLInputElement|HTMLTextAreaElement>('input[type=text],input:not([type]),textarea');
      if(text && text.required && !text.value.trim()) {text.setCustomValidity('Enter a reference or explanation with visible characters.');text.reportValidity();return;}
      void mutate(pack.workflow_url,new FormData(form),label,form);
    }}><fieldset disabled={disabled || Boolean(busy) || !pack?.workflow_url || !isDirector || historical}>
      <legend className="uc-sr">{label}</legend>
      <input type="hidden" name="csrf_token" value={csrf}/><input type="hidden" name="action" value={action}/>
      {children}<div className="uc-form-actions"><button className="uc-button" type="submit" disabled={!csrf}>{label}</button></div>
    </fieldset></form>;
  }
  if(params.get('brief')==='1' && pack) return <ConsolidationPackage pack={pack} csrf={csrf} campuses={data.campuses}/>;
  return <div className="uc" aria-busy={Boolean(busy)} onInputCapture={event=>{
    if(event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) event.target.setCustomValidity('');
    const form=(event.target as Element).closest<HTMLFormElement>('.uc-workflow-form');
    if(form){form.dataset.ucDirty='true';setFormDirty(true);}
  }} onChangeCapture={event=>{
    const form=(event.target as Element).closest<HTMLFormElement>('.uc-workflow-form');
    if(form){form.dataset.ucDirty='true';setFormDirty(true);}
  }}>
    <div className="uc-top"><a className="uc-button is-quiet" href={back} aria-disabled={Boolean(busy)||undefined}>← Back to Reports &amp; analytics</a>
      <nav aria-label="Breadcrumb">Home / Reports &amp; Analytics / <span className="uc-ref">{pack?`${pack.reference} · v${pack.version}`:'Consolidation'}</span></nav>
      {dirty&&<Badge tone="warning">Unsaved changes</Badge>}</div>
    <nav className="uc-main-tabs" aria-label="Reports sections"><a href={back}>Reports</a><a href={`/workspaces/reports?tab=analytics&year=${meta.year}&quarter=${meta.quarter}`}>Analytics</a><a href={url(pack?.id)} aria-current="page">Consolidation</a></nav>
    <section className="uc-panel"><div className="uc-heading"><div><h1>University Consolidation Package</h1>
      <p>Select current campus-endorsed report versions, save a university consolidation draft, and endorse that saved package. Onward submission to OVPREI and receipt recording are separate actions.</p></div><Badge tone={sourceDirty?'warning':historical?'':pack?.status==='endorsed'?'success':''}>{state}</Badge></div>
      <div className="uc-filters"><form aria-label="Consolidation period" onSubmit={event=>{event.preventDefault();navigate(`/workspaces/reports?tab=consolidation&year=${year}&quarter=${quarter}`);}}>
        <label>Year<input type="number" name="year" min="2000" max="9998" value={year} onChange={event=>setYear(event.target.value)} required disabled={Boolean(busy)}/></label>
        <label>Reporting period<select name="quarter" value={quarter} onChange={event=>setQuarter(event.target.value)} disabled={Boolean(busy)}>
          <option value="0">Full year</option>{[1,2,3,4].map(q=><option key={q} value={q}>Q{q} ({['Jan–Mar','Apr–Jun','Jul–Sep','Oct–Dec'][q-1]})</option>)}</select></label><button className="uc-button" disabled={Boolean(busy)}>Apply</button></form>
        <div className="uc-package-filter"><label htmlFor="uc-saved-package">Saved package</label><select id="uc-saved-package" value={pack?.id||''} disabled={Boolean(busy)} onChange={event=>navigate(url(Number(event.target.value)||undefined))}>
          <option value="">New package — no saved version selected</option>{meta.packages.map(row=><option key={row.id} value={row.id}>{row.reference} · v{row.version} · {period(row.year,row.quarter)} · {row.historical?'Historical · ':''}{row.status}</option>)}</select></div></div>
      <ol className="uc-steps" aria-label="Package workflow">{['Select sources','Save package','Director endorsement','OVPREI submission','Receipt recorded'].map((label,index)=>{
        const recorded=index<done && !(index===0 && !pack);const current=!historical && index===currentStep && currentStep<5;
        return <li key={label} className={current?'is-current':recorded?'is-done':''} aria-current={current?'step':undefined}><span aria-hidden="true">{recorded?'✓':index+1}</span><div>{index+1}. {label}<small>{current?'Current step':recorded?'Recorded':historical?'Not recorded':'Upcoming'}</small></div></li>;
      })}</ol></section>
    {(feedback || sourceDirty || revise) && <div className={`uc-banner is-${feedback?.tone||'warning'}`} ref={notice} tabIndex={-1} role={feedback?.tone==='error'?'alert':'status'}>
      <div><strong>{feedback?.title || (revise?'Preparing a revised package draft':'Unsaved source changes')}</strong><p>{feedback?.message||'The current selection differs from the last saved package. Saved totals remain unchanged until Save package succeeds.'}</p></div>
      {retry && !busy && <button className="uc-button is-danger" onClick={()=>void mutate(retry.action,retry.form,retry.label,retry.element)}>Retry action</button>}</div>}
    <section className="uc-panel" id="uc-sources"><h2>{locked?'Campus coverage & frozen source versions':'Campus coverage & source selection'}</h2>
      <p>{locked?'Exact source versions saved in this package. Current campus report revisions do not replace these frozen sources.':'Only current eligible campus-endorsed report versions are selectable. Campus-private drafts, returned versions and superseded versions are excluded. Opening a report does not select or endorse it.'}</p>
      <Badge>{locked?`${pack?.sources.length||0} saved sources`:`${selection.filter(id=>meta.candidates.some(row=>row.id===id)).length} of ${meta.candidates.length} eligible selected`}</Badge>
      <div className="uc-coverage"><div><strong>{locked?'Included campuses (saved package)':'Included campuses (current selection)'}</strong><small>{sourceCount} campuses</small><p>{includedNames.join(', ')||'No campuses selected.'}</p></div>
        <div><strong>{locked?'Campuses outside this saved package':'Campuses without a selected eligible source'}</strong><small>{outside.length} campuses</small><p>{outside.map(row=>row.name).join(', ')||'All current campuses are represented.'} Unselected does not mean a campus has no report or private draft.</p></div></div>
      {!locked && invalid.length>0 && <div className="uc-invalid" role="alert"><strong>Selected source versions need attention</strong><ul>{invalid.map(row=><li key={row.id}>{row.reference} · v{shown(row.version)}: {row.reason}</li>)}</ul>
        <button className="uc-button is-quiet" disabled={Boolean(busy)} onClick={()=>setSelection(ids=>ids.filter(id=>!invalid.some(row=>row.id===id)))}>Remove unavailable selections</button></div>}
      {locked ? <div className="uc-table" tabIndex={0} role="region" aria-label="Saved campus source versions"><table><thead><tr>{['Campus','Report reference','Version','Saved period','Activities','Review'].map(label=><th scope="col" key={label}>{label}</th>)}</tr></thead>
        <tbody>{pack?.sources.map(source=><tr key={`${source.reference}-${source.version}`}><th scope="row">{source.campus}</th><td className="uc-ref">{source.reference}</td><td>v{source.version}</td><td>{source.period}</td><td>{shown(source.activity_count)}</td><td>{source.url?<a href={source.url}>Review frozen source report</a>:'Source link unavailable'}</td></tr>)}</tbody></table></div>
      : meta.candidates.length ? <><div className="uc-table" ref={sourceRegion} tabIndex={0} role="region" aria-label="Eligible campus report source selection"><table><thead><tr>{['Select','Campus','Report reference','Version','Scope / Period','Endorsement date','Activities','Review'].map(label=><th scope="col" key={label}>{label}</th>)}</tr></thead>
        <tbody>{meta.candidates.slice((currentPage-1)*10,currentPage*10).map(row=><tr key={row.id} className={selection.includes(row.id)?'is-selected':''}>
          <td><input type="checkbox" checked={selection.includes(row.id)} disabled={Boolean(busy)||!isDirector} aria-label={`Include ${row.campus} ${row.reference} v${row.version}`} onChange={event=>{
            setSelection(ids=>event.target.checked?[...ids,row.id]:ids.filter(id=>id!==row.id));setFeedback(null);setRetry(null);
          }}/></td><th scope="row">{row.campus}</th><td className="uc-ref">{row.reference}</td><td><Badge>v{row.version}</Badge></td><td>{row.scope} · {period(row.year,row.quarter)}</td><td>{date(row.endorsed_at)}</td><td>{shown(row.activity_count)}</td><td><a href={row.url}>Review campus report</a></td></tr>)}</tbody></table></div>
          {pages>1&&<nav className="uc-pagination" aria-label="Source pages"><span>{selection.length} selected across all pages · Page {currentPage} of {pages}</span><div><button className="uc-button is-quiet" disabled={currentPage===1||Boolean(busy)} onClick={()=>sourcePageTo(currentPage-1)}>Previous</button><button className="uc-button is-quiet" disabled={currentPage===pages||Boolean(busy)} onClick={()=>sourcePageTo(currentPage+1)}>Next</button></div></nav>}</>
      : <div className="uc-empty"><span aria-hidden="true">ⓘ</span><h3>No eligible campus-endorsed reports for this period</h3><p>No current eligible source versions are available for {period(meta.year,meta.quarter)}. Existing saved packages remain available below.</p><a className="uc-button" href={back}>Open campus reports</a></div>}</section>
    {pack && <section className="uc-panel"><div className="uc-tags"><span className="uc-ref">{pack.reference}</span><Badge>v{pack.version}</Badge><Badge>{period(pack.year,pack.quarter)}</Badge><Badge tone={pack.status==='endorsed'?'success':''}>{historical?'Historical · ':''}{meta.stage}</Badge></div>
      <h2>{historical?'Historical saved package & university totals':'Last saved package & university totals'}</h2><p>Saved by {record?.actor||'Not recorded'} on {date(frozen.saved_on||record?.saved_on||null)}. These figures belong to this exact saved version; current selections and activity edits do not recalculate them.</p>
      <div className="uc-actions">{pack.pdf_url&&<a className="uc-button is-quiet" href={pack.pdf_url}>Export PDF ({pack.reference} v{pack.version})</a>}{pack.xlsx_url&&<a className="uc-button is-quiet" href={pack.xlsx_url}>Export Excel ({pack.reference} v{pack.version})</a>}<a className="uc-button is-quiet" href={`${url(pack.id)}&brief=1`}>Printable A4 brief</a></div>
      <p className="uc-export-note">Downloading an export does not record OVPREI submission.</p>
      <dl className="uc-metrics">{[['Included activities',frozen.overall_count,'Repeated activities counted once','activities'],['Recorded physical presence',frozen.attendance_verified,'Separate from distinct people','recorded presences'],['Reported volunteers',frozen.reported_volunteers,'Saved source reports; separate from presence','volunteers'],['Beneficiary encounters',frozen.beneficiary_encounters,'Individuals may repeat','encounters'],['Distinct people reached',frozen.distinct_people,'Not inferred from presence or encounters','people']].map(([label,value,note,unit])=><div key={String(label)}><dt>{label}</dt><dd>{shown(value)}{value!=null&&value!==''?` ${unit}`:''}</dd><small>{note}</small></div>)}</dl>
      <div className="uc-saved-sources"><div className="uc-section-head"><h3>Saved source versions in this package</h3><small>{pack.sources.length} saved sources</small></div><ul>{pack.sources.map(source=><li key={`${source.reference}-${source.version}`}><div>{source.campus}<small className="uc-ref">{source.reference} · v{source.version}</small></div>{source.url&&<a href={source.url}>View frozen source</a>}</li>)}</ul></div>
      <nav className="uc-detail-tabs" aria-label="Package details">{[['summary','Summary'],['sources','Source details'],['annex','Detailed annex'],['receipt','Receipt evidence']].map(([key,label])=><a key={key} href={url(pack.id,key)} aria-current={activeTab===key?'page':undefined}>{label}</a>)}</nav>
      {activeTab!=='summary'&&<div className="uc-legacy"><ConsolidationPackage pack={pack} csrf={csrf} campuses={data.campuses} renderPost={workflowForm}/></div>}
      {activeTab==='summary'&&(frozen.category_totals||[]).length>0&&<details className="uc-categories"><summary>Saved indicator category breakdown</summary><p>Categories can overlap. Each value comes from this saved package.</p><dl>{frozen.category_totals.map((row:{code:string;label:string;count:number})=><div key={row.code}><dt>{row.code} · {row.label}</dt><dd>{shown(row.count)} activities</dd></div>)}</dl></details>}
    </section>}
    {(pack || meta.candidates.length>0) && <section className="uc-panel"><div className="uc-section-head"><h2>Package actions</h2><Badge tone={locked?'success':''}>{historical?'Historical · Read-only':locked?meta.stage:'Draft workflow'}</Badge></div>
      <p>{historical?'This historical version is read-only. Open the current package to continue the workflow.':locked?'Source membership and totals are frozen. Onward submission and receipt recording remain separate actions.':'Save the selected eligible sources as a draft before endorsing. Endorsement freezes the package and its exact source versions.'}</p>
      <div className="uc-decision-grid"><section className="uc-subpanel"><h3>A. Save package &amp; B. Endorse package</h3><p>Saving creates a saved draft version without endorsing or submitting it.</p>
        <div className="uc-actions"><button className="uc-button" disabled={!canSave||!csrf} onClick={save}>{busy==='Saving package'?'Saving package…':revise?'Save revised draft':'Save package'}</button><button className="uc-button is-quiet" disabled={!canEndorse||!csrf} onClick={()=>dialog.current?.showModal()}>Endorse package</button></div>
        {sourceDirty&&<p>Save source changes before endorsement.</p>}{locked&&!historical&&isDirector&&<a className="uc-revise" href={`${url(pack?.id)}&revise=1`}>Prepare a revised package draft</a>}
        {pack?.status==='endorsed'&&<p>Endorsed by {shown(frozen.endorsed_by)} · {date(frozen.endorsed_at||null)}</p>}</section>
        <section className="uc-subpanel"><h3>C. Record OVPREI submission</h3><p>Record the official reference and date after actual submission. Downloading a file does not submit the package.</p>
          {submission?<div className="uc-record"><strong>Submission recorded</strong><p>{submission.reference} · {date(submission.date)}</p></div>:workflowForm('submission','Record OVPREI submission',<div className="uc-fields"><label>Submission reference<input name="submission_reference" autoComplete="off" required maxLength={120} placeholder="e.g. OVPREI-SUB-2026-0412…"/></label><label>Submission date<input name="submitted_at" type="date" required/></label></div>,!pack||pack.status!=='endorsed'||revise||historical)}
          {!submission&&pack?.status!=='endorsed'&&<small>Endorse the saved package before recording submission.</small>}</section>
        <section className="uc-subpanel uc-receipt"><h3>D. Record receipt</h3><p>After submission is recorded, capture the official receipt reference, date received, and optional supporting document.</p>
          {receipt?<div className="uc-record"><strong>Receipt recorded</strong><p>{receipt.reference} · {date(receipt.date)}</p><p>{receipt.reviewed_at?`Evidence review recorded ${date(receipt.reviewed_at)}`:receipt.correction_reason?`Correction requested: ${receipt.correction_reason}`:'Receipt recording does not imply evidence verification.'}</p><a href={url(pack!.id,'receipt')}>Open receipt evidence &amp; review</a></div>
            :workflowForm('receipt','Record receipt',<div className="uc-fields uc-receipt-fields"><label>Receipt reference<input name="receipt_reference" autoComplete="off" required maxLength={120} placeholder="e.g. OVPREI-RCPT-2026-0891…"/></label><label>Date received<input name="received_at" type="date" min={submission?.date?.slice(0,10)} required/></label><label>Supporting document (optional)<input type="file" name="receipt_document" accept=".pdf,.docx"/></label></div>,!submission||revise||historical)}
          {!receipt&&!submission&&<small>Record OVPREI submission before recording receipt.</small>}</section></div>
    </section>}
    {(pack || meta.packages.length>0 || meta.candidates.length>0) && <section className="uc-panel"><h2>Package &amp; source version history (Read-only)</h2><p>Saved package versions for {period(meta.year,meta.quarter)}. A newer draft does not supersede an endorsed package. Source details retain the versions saved in each package.</p>
      <div className="uc-table" tabIndex={0} role="region" aria-label="Saved package versions"><table><thead><tr>{['Package reference','Version','Period','Status','Saved by / date','Action'].map(label=><th scope="col" key={label}>{label}</th>)}</tr></thead><tbody>{meta.packages.map(row=><tr key={row.id} className={row.id===pack?.id?'is-selected':''}>
        <th scope="row" className="uc-ref">{row.reference}</th><td>v{row.version}</td><td>{period(row.year,row.quarter)}</td><td><Badge tone={row.raw_status==='endorsed'?'success':''}>{row.historical?'Historical · ':''}{row.status}</Badge></td><td>{row.actor||'Not recorded'} · {date(row.saved_on)}</td><td><a href={url(row.id)}>Open exact version</a></td></tr>)}{!meta.packages.length&&<tr><td colSpan={6}>No saved university packages for this period.</td></tr>}</tbody></table></div>
      {meta.history.length>0&&<details className="uc-history"><summary>Recorded decisions for {pack?.reference}</summary><ol>{meta.history.map(entry=><li key={entry.id}><strong>v{entry.version} · {entry.note}</strong><span>{entry.actor} · {date(entry.date)}</span>{entry.reason&&<p>{entry.reason}</p>}</li>)}</ol></details>}</section>}
    <dialog ref={dialog} className="uc-confirm" aria-labelledby="uc-confirm-title"><h1 id="uc-confirm-title">Endorse this package?</h1><p>{pack?.reference} · v{pack?.version} · {period(meta.year,meta.quarter)}</p>
      <p>This freezes the saved totals and {pack?.sources.length||0} exact source versions. Later changes require a revised package. This does not record OVPREI submission.</p>
      <form method="dialog"><button autoFocus className="uc-button is-quiet" value="cancel">Keep reviewing</button><button className="uc-button" value="endorse" onClick={()=>{
        if(!canEndorse||!pack?.endorse_url) return;void mutate(pack.endorse_url,new FormData(),'Endorsing package');
      }}>Confirm endorsement</button></form></dialog>
  </div>;
}
