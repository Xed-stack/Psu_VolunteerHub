import React, { useEffect, useState } from 'react';
import type { Workspace } from './main';
import './director-list.css';

type PackageMembership = {id:number; reference:string; version:number; year:number; quarter:number|null;
  status:string; historical:boolean; endorsed:boolean; url:string};
type DirectoryRow = {id:number; reference:string; version:number; campus_id:number; campus:string;
  year:number; quarter:number|null; scope:string; status:string; eligible:boolean; awaiting_review:boolean;
  legacy_submission:boolean; packages:PackageMembership[]; action:string; url:string};
export type DirectorDirectory = {rows:DirectoryRow[]; history:DirectoryRow[]; packages:PackageMembership[];
  eligible_campuses:number; campus_count:number; without_eligible:number; endorsed_package_campuses:number;
  eligible_versions:number; awaiting_review:number};
type Filters = {year:string; quarter:string; campus:string};

export function DirectorReportsBoard({data,filters,apply}:{data:Workspace;filters:Filters;apply:(event:React.FormEvent<HTMLFormElement>)=>void}) {
  const directory=data.director_directory!;
  const params=new URLSearchParams(location.search);
  const [page,setPage]=useState(()=>Math.max(1,parseInt(params.get('report_page')||'1',10)||1));
  const [historyPage,setHistoryPage]=useState(()=>Math.max(1,parseInt(params.get('history_page')||'1',10)||1));
  const [historyOpen,setHistoryOpen]=useState(params.get('report_history')==='1');
  const pages=Math.max(1,Math.ceil(directory.rows.length/10));
  const currentPage=Math.min(page,pages);
  const period=filters.quarter==='0'?'Full year':`Q${filters.quarter}`;
  const scope=data.campus_id ? data.campuses.find(c=>c.id===data.campus_id)?.name||'Campus' : 'University-wide';
  const official=directory.packages.find(pack=>pack.endorsed&&!pack.historical);
  const draft=directory.packages.find(pack=>!pack.endorsed&&!pack.historical);
  const packageSummary=official||draft;
  const nextReview=directory.rows.find(row=>row.awaiting_review);
  const deadlineLabel=data.deadline.configured?data.deadline.label:'Not configured';
  const storageKey=`psu:director-report-list:${filters.year}:${filters.quarter}:${filters.campus}`;
  function listUrl(tab='reports') {
    const next=new URL('/workspaces/reports',location.origin);
    next.searchParams.set('tab',tab);next.searchParams.set('year',filters.year);next.searchParams.set('quarter',filters.quarter);
    if(filters.campus)next.searchParams.set('campus_id',filters.campus);
    if(tab==='reports') {
      next.searchParams.set('report_page',String(currentPage));
      if(historyOpen)next.searchParams.set('report_history','1');
      if(historyPage>1)next.searchParams.set('history_page',String(historyPage));
    }
    return next;
  }
  function remember(id?:number) {
    const table=id?document.getElementById(`director-report-${id}`)?.closest('.rp-table-wrap'):null;
    try{sessionStorage.setItem(storageKey,JSON.stringify({page:currentPage,y:window.scrollY,table:table?.scrollTop||0,id}));}catch{/* Storage is optional. */}
  }
  function reportUrl(row:DirectoryRow) {
    const next=listUrl();next.searchParams.set('record',String(row.id));return next.toString();
  }
  function packageUrl(pack?:PackageMembership) {
    const next=pack?new URL(pack.url,location.origin):listUrl('consolidation');
    if(filters.campus)next.searchParams.set('campus_id',filters.campus);
    next.searchParams.set('return_to',listUrl().toString());return next.toString();
  }
  function changePage(nextPage:number,historical=false) {
    const next=listUrl();next.searchParams.set(historical?'history_page':'report_page',String(nextPage));
    history.replaceState(null,'',next);historical?setHistoryPage(nextPage):setPage(nextPage);
  }
  useEffect(()=>{
    let frame=0;
    try{
      const raw=sessionStorage.getItem(storageKey);
      if(raw){const saved=JSON.parse(raw);if(saved.page===currentPage&&Number.isFinite(saved.y)) {
        frame=requestAnimationFrame(()=>{
          window.scrollTo({top:saved.y,behavior:'instant'});
          if(saved.id){
            const target=document.getElementById(`director-report-${saved.id}`);
            const table=target?.closest('.rp-table-wrap');
            if(table)table.scrollTop=saved.table||0;
            target?.focus({preventScroll:true});
            target?.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});
          }
          sessionStorage.removeItem(storageKey);
        });
      }}
    }catch{/* Returning to the list also works with storage disabled. */}
    return ()=>cancelAnimationFrame(frame);
  },[directory,currentPage,storageKey]);
  function membership(row:DirectoryRow) {
    if(!row.packages.length)return <span>Not included in a saved package</span>;
    const primary=row.packages.find(pack=>pack.endorsed&&!pack.historical)||row.packages.find(pack=>!pack.historical)||row.packages[0];
    const others=row.packages.filter(pack=>pack.id!==primary.id);
    const entries=(packages:PackageMembership[])=><ul className="rp-membership">{packages.map(pack=><li key={pack.id}>
      <span className={`rp-badge rp-badge--${pack.historical?'neutral':pack.endorsed?'success':'warning'}`}>{pack.historical?'Historical package · ':''}{pack.status}</span>
      <a href={packageUrl(pack)} onClick={()=>remember(row.id)}>{pack.reference} · v{pack.version}</a>
      <small>{pack.quarter?`Q${pack.quarter}`:'Full year'} {pack.year} · Exact saved source version</small>
    </li>)}</ul>;
    return <>{entries([primary])}{others.length>0&&<details className="rp-other-packages"><summary>{others.length} other saved {others.length===1?'package':'packages'}</summary>{entries(others)}</details>}</>;
  }
  function table(rows:DirectoryRow[],historical=false) {
    return <div className="rp-table-wrap" tabIndex={0} role="region" aria-label={historical?'Historical campus report versions':'Campus report directory'}>
      <table><caption className="rp-sr">{historical?'Historical':'Current released'} campus report versions for {period} {filters.year}</caption>
        <thead><tr><th scope="col">Campus</th><th scope="col">{period} report</th><th scope="col">State</th><th scope="col">Package coverage</th><th scope="col">Action</th></tr></thead>
        <tbody>{rows.map(row=><tr key={row.id}><th scope="row">{row.campus}</th>
          <td><span className="rp-mono">{row.reference} · v{row.version}</span><small>{row.scope} · {row.quarter?`Q${row.quarter}`:'Full year'} {row.year}</small></td>
          <td><span className={`rp-badge rp-badge--${row.status==='Returned for correction'?'danger':row.awaiting_review?'warning':historical?'neutral':'success'}`}>{row.status}</span>
            {row.legacy_submission&&<small>Campus-level record. University submission is shown in package coverage.</small>}</td>
          <td>{membership(row)}</td><td><a id={`director-report-${row.id}`} className={`rp-action${row.awaiting_review?' rp-action--primary':''}`} href={reportUrl(row)} onClick={()=>remember(row.id)}>{row.action}</a></td>
        </tr>)}{!rows.length&&<tr><td colSpan={5}>No released frozen campus report versions match these filters.</td></tr>}</tbody></table>
    </div>;
  }
  function pagination(total:number,historical=false) {
    const count=Math.max(1,Math.ceil(total/10));const selected=Math.min(historical?historyPage:currentPage,count);
    if(count===1)return null;
    return <nav className="rp-pagination" aria-label={historical?'Historical report pages':'Campus report pages'}><span>Page {selected} of {count} · {total} versions</span>
      <div><button type="button" className="rp-action" disabled={selected===1} onClick={()=>changePage(selected-1,historical)}>Previous</button><button type="button" className="rp-action" disabled={selected===count} onClick={()=>changePage(selected+1,historical)}>Next</button></div></nav>;
  }
  const historicalPage=Math.min(historyPage,Math.max(1,Math.ceil(directory.history.length/10)));
  return <div className="rp-board rp-aligned">
    <header className="rp-head"><div><p className="rp-eyebrow">{scope} · {filters.year} reporting year</p><h1>Reports &amp; analytics</h1>
      <p>Review campus-endorsed reports and track their exact inclusion in university consolidation packages.</p></div>
      {nextReview?<a className="rp-primary" href={reportUrl(nextReview)} onClick={()=>remember(nextReview.id)}>Start report review</a>
        :<a className="rp-primary" href={packageUrl(draft||official)} onClick={()=>remember()}>Open consolidation</a>}</header>
    <nav className="rp-tabs" aria-label="Report sections"><a href={listUrl().toString()} aria-current="page">Reports</a><a href={listUrl('analytics').toString()} onClick={()=>remember()}>Analytics</a><a href={packageUrl()} onClick={()=>remember()}>Consolidation</a>
      {data.templates_url && <a href={data.templates_url} onClick={()=>remember()}>Forms</a>}</nav>
    <form className="rp-filters" onSubmit={apply} aria-label="Report filters">
      <label htmlFor="director-report-year">Year<input id="director-report-year" name="year" autoComplete="off" type="number" min="2000" max="9998" required defaultValue={filters.year}/></label>
      <div className="rp-filter-field"><label htmlFor="director-report-period">Period</label><select id="director-report-period" name="quarter" defaultValue={filters.quarter}><option value="0">Full year</option>{[1,2,3,4].map(q=><option value={q} key={q}>Q{q} ({['Jan–Mar','Apr–Jun','Jul–Sep','Oct–Dec'][q-1]})</option>)}</select></div>
      <div className="rp-filter-field"><label htmlFor="director-report-campus">Campus</label><select id="director-report-campus" name="campus_id" defaultValue={filters.campus}><option value="">All campuses</option>{data.campuses.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
      <span className="rp-badge rp-badge--warning">{deadlineLabel}</span><button type="submit" className="rp-primary">Apply filters</button></form>
    <div className="rp-metrics">
      <div className="rp-metric"><span className="rp-metric-top"><span>Campuses with eligible endorsed reports</span><span className="rp-badge rp-badge--success">{period}</span></span><strong>{directory.eligible_campuses} / {directory.campus_count}</strong><span className="rp-metric-src">{directory.eligible_versions} eligible report versions · Distinct campuses in the selected scope</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>University consolidation package</span><span className="rp-badge rp-badge--gold">{packageSummary?.status||'Not recorded'}</span></span><strong>{packageSummary?`${packageSummary.reference} v${packageSummary.version}`:'Not recorded'}</strong><span className="rp-metric-src">{period} {filters.year} · University package; campus filtering does not alter its contents.{draft&&official&&<><br/>Separate draft: {draft.reference} v{draft.version}</>}</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>Campuses without an eligible endorsed report</span><span className="rp-badge rp-badge--warning">Coverage gap</span></span><strong>{directory.without_eligible}</strong><span className="rp-metric-src">Selected campus and period scope. Private drafts and historical versions are excluded.</span></div>
      <div className="rp-metric"><span className="rp-metric-top"><span>Reporting deadline</span><span className={`rp-badge rp-badge--${data.deadline.configured?'success':'warning'}`}>{data.deadline.configured?'Configured':'Unconfigured'}</span></span><strong>{deadlineLabel}</strong><span className="rp-metric-src">{data.deadline.reference?`Reference ${data.deadline.reference}`:'No reporting deadline recorded for this scope.'}</span></div>
    </div>
    <section className="rp-section" aria-labelledby="rp-directory-title"><div className="rp-section-head"><div><h2 id="rp-directory-title">Campus report directory</h2><p>{directory.awaiting_review} awaiting review · Current released versions for {period} {filters.year}. Drafts remain campus-private.</p></div></div>
      {table(directory.rows.slice((currentPage-1)*10,currentPage*10))}{pagination(directory.rows.length)}
      <div className="rp-table-foot"><span>Availability does not mean package inclusion. Package coverage identifies exact saved versions.</span><span className="rp-badge rp-badge--warning">{deadlineLabel}</span></div></section>
    {directory.history.length>0&&<details className="rp-history" open={historyOpen} onToggle={event=>{
      const open=event.currentTarget.open;setHistoryOpen(open);const next=listUrl();open?next.searchParams.set('report_history','1'):next.searchParams.delete('report_history');history.replaceState(null,'',next);
    }}><summary>Historical campus report versions ({directory.history.length})</summary><p>Earlier and superseded versions remain readable. They are excluded from current campus coverage.</p>{table(directory.history.slice((historicalPage-1)*10,historicalPage*10),true)}{pagination(directory.history.length,true)}</details>}
    <section className="rp-section rp-consolidation" aria-labelledby="rp-consolidation-title"><div className="rp-section-head"><div><h2 id="rp-consolidation-title">University consolidation</h2><p>{directory.eligible_campuses} of {directory.campus_count} campuses have eligible endorsed sources in this scope. {directory.endorsed_package_campuses} have a current source in an endorsed package; exact package periods and versions appear above.</p></div>
      <a className="rp-primary" href={packageUrl(draft||official)} onClick={()=>remember()}>Open consolidation package</a></div>
      <div className="rp-notice"><strong>Prepare the OVPREI report</strong><p>Download the activity CSV from the saved university consolidation and use it outside this system. Earlier submission records remain readable as history.</p></div></section>
  </div>;
}
