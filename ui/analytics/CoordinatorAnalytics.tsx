import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import type { Analytics } from './main';

type RecordRow = {reference: string; title: string; period: string; status: string; version?: number;
  value: string | number | null; contribution?: number | null; url: string};
type Data = Analytics & {drilldowns: {attendance: {reports: RecordRow[]; live: RecordRow[]};
  processing: {records: RecordRow[]}; confirmed: {records: RecordRow[]}; completeness: {records: RecordRow[]}}};
type MetricKey = 'processing' | 'confirmed' | 'attendance' | 'completeness';
const number = (value: string | number | null | undefined) => value == null || value === '' ? 'Not recorded' : typeof value === 'number' ? new Intl.NumberFormat('en-PH').format(value) : value;

export function CoordinatorTrends({trends}: {trends: Analytics['trends']}) {
  const series = [{key:'conducted',label:'Conducted activities',basis:'Live activity records',color:'#004691'},
    {key:'verified_presence',label:'Recorded physical presence',basis:'Live attendance records',color:'#8a5100'},
    {key:'beneficiaries',label:'Beneficiary encounters',basis:'Frozen endorsed reports; encounters may repeat',color:'#156d2f'}] as const;
  return <section className="an-card ca-trends"><h2>Quarterly trend</h2><p>Full reporting year. Each chart has its own labeled scale; missing values are gaps.</p>
    <div className="ca-small-charts">{series.map(series => {
      const max = Math.max(1,...trends.points.map(point => Number(point[series.key]) || 0));
      return <figure key={series.key}><figcaption>{series.label}<small>{series.basis}</small></figcaption>
        {trends.points.some(point=>point[series.key]!=null) ? <svg viewBox="0 0 300 130" role="img" aria-label={`${series.label}; scale 0 to ${max}. Exact quarterly values in the table below.`}>
          {[0,.5,1].map(tick => <g key={tick}><line x1={30} x2={280} y1={105-tick*85} y2={105-tick*85} stroke="#c2c6d4"/><text x={25} y={109-tick*85} textAnchor="end" fontSize={10}>{number(Math.round(max*tick*10)/10)}</text></g>)}
          {trends.points.map((point,index) => {
            const value=point[series.key];if(value==null)return null;
            const x=40+index*75,y=105-Number(value)/max*85;
            const previous=index ? trends.points[index-1][series.key] : null;
            return <g key={point.quarter}>{previous!=null && <line x1={x-75} x2={x} y1={105-Number(previous)/max*85} y2={y} stroke={series.color} strokeWidth={2}/>}<circle cx={x} cy={y} r={3} fill={series.color}><title>{point.label}: {number(value)}</title></circle></g>;
          })}
          {trends.points.map((point,index)=><text key={point.quarter} x={40+index*75} y={124} textAnchor="middle" fontSize={10}>Q{point.quarter}</text>)}
        </svg> : <p>No recorded values for this measure.</p>}</figure>;
    })}</div>
    <div className="ca-table" tabIndex={0} role="region" aria-label="Quarterly trend values"><table><thead><tr><th scope="col">Quarter</th>{series.map(row=><th scope="col" key={row.key}>{row.label}</th>)}</tr></thead><tbody>{trends.points.map(point=><tr key={point.quarter}><th scope="row">{point.label}</th>{series.map(row=><td key={row.key}>{number(point[row.key])}</td>)}</tr>)}</tbody></table></div>
  </section>;
}

export function CoordinatorAnalytics({api,initialYear,initialQuarter,initialCategory,campus,view,renderBoard,renderComparisons,renderAttention,renderBrief}: {
  api:string; initialYear:string; initialQuarter:string; initialCategory:string; campus:string; view:string;
  renderBoard:(data:Analytics)=>ReactNode;renderComparisons:(data:Analytics,baseline:Analytics)=>ReactNode;
  renderAttention:(data:Analytics)=>ReactNode;renderBrief?:(data:Analytics)=>ReactNode;
}) {
  const [data,setData]=useState<Data>();
  const [baseline,setBaseline]=useState<Analytics>();
  const [selection,setSelection]=useState({year:initialYear,quarter:initialQuarter,category:initialCategory});
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [attempt,setAttempt]=useState(0);
  const [metric,setMetric]=useState<MetricKey | null>(()=>{
    const value=new URLSearchParams(location.search).get('metric');return ['processing','confirmed','attendance','completeness'].includes(value || '') ? value as MetricKey : null;
  });
  const details=useRef<HTMLElement>(null);
  const trigger=useRef<HTMLButtonElement | null>(null);
  const previousScroll=useRef(0);
  const appliedPeriod=initialQuarter==='0' ? 'Full year' : `Q${initialQuarter}`;
  const pending=selection.year!==initialYear || selection.quarter!==initialQuarter || selection.category!==initialCategory;
  const url=new URL(location.href);
  const compareYear=url.searchParams.get('compare_year') || (['0','1'].includes(initialQuarter) ? String(Number(initialYear)-1) : initialYear);
  const compareQuarter=url.searchParams.get('compare_quarter') ?? (initialQuarter==='1' ? '4' : String(Math.max(0,Number(initialQuarter)-1)));
  useEffect(()=>{
    const controller=new AbortController();let active=true;let timedOut=false;
    const timer=setTimeout(()=>{timedOut=true;controller.abort();},20000);
    const query=new URLSearchParams({year:initialYear,quarter:initialQuarter,category:initialCategory,view});
    async function read(query:URLSearchParams) {
      const response=await fetch(`${api}?${query}`,{signal:controller.signal,credentials:'same-origin',headers:{Accept:'application/json'}});
      if(response.redirected)throw new Error('Sign in again to view Analytics.');
      const result=await response.json().catch(()=>({}));if(!response.ok || !result.overview)throw new Error(result.error || 'Analytics could not load. Retry with your retained filters.');return result;
    }
    setLoading(true);setError('');setData(undefined);
    const comparison=new URLSearchParams(query);comparison.set('year',compareYear);comparison.set('quarter',compareQuarter);
    Promise.all([read(query),view==='comparisons' ? read(comparison) : undefined]).then(([current,previous])=>{
      if(active){setData(current);setBaseline(previous);}
    }).catch(failure=>{if(active)setError(timedOut ? 'Loading took too long. Retry with your retained filters.' : failure instanceof TypeError ? 'Could not reach the server. Retry when connected.' : failure.message || 'Analytics could not load. Retry with your retained filters.');}).finally(()=>{clearTimeout(timer);if(active)setLoading(false);});
    return()=>{active=false;clearTimeout(timer);controller.abort();};
  },[api,initialYear,initialQuarter,initialCategory,view,attempt,compareYear,compareQuarter]);
  function destination(nextView:string) {const next=new URL(location.href);next.searchParams.set('tab','analytics');next.searchParams.set('view',nextView);next.searchParams.delete('metric');return next.href;}
  function apply(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();const values=new FormData(event.currentTarget),next=new URL(location.href);
    for(const key of ['year','quarter','category','compare_year','compare_quarter']) {
      const value=values.get(key);if(value!=null)next.searchParams.set(key,String(value));
    }
    next.searchParams.delete('metric');setLoading(true);setError('');setData(undefined);location.assign(next.href);
  }
  function clear(){const next=new URL(location.href);next.searchParams.set('category','');next.searchParams.delete('metric');location.assign(next.href);}
  function open(key:MetricKey,button:HTMLButtonElement){trigger.current=button;previousScroll.current=window.scrollY;setMetric(key);const next=new URL(location.href);next.searchParams.set('metric',key);window.history.replaceState(null,'',next);requestAnimationFrame(()=>{details.current?.scrollIntoView({block:'start',behavior:'instant'});details.current?.focus({preventScroll:true});});}
  function close(){setMetric(null);const next=new URL(location.href);next.searchParams.delete('metric');window.history.replaceState(null,'',next);trigger.current?.focus({preventScroll:true});window.scrollTo({top:previousScroll.current,behavior:'instant'});}
  const categories=[...new Set([...(data?.activity_categories || []),...(selection.category ? [selection.category]:[])])];
  const cards=data ? [
    {key:'processing',title:'Median proposal processing time',value:data.overview.processing_time==null ? 'Not recorded' : `${data.overview.processing_time} days`,basis:'Live records',period:`${initialYear} annual proposal cycle`,note:`Submission to campus decision · n = ${data.overview.processing_n} decided revisions`,action:'View decided proposals'},
    {key:'confirmed',title:'Confirmed proposals',value:`${data.overview.approved} / ${data.overview.proposals_total}`,basis:'Live records',period:`${initialYear} annual proposal cycle`,note:'Confirmed revisions out of recorded proposal revisions; confirmation is not activity delivery.',action:'View proposal revisions'},
    {key:'attendance',title:'Recorded attendance (physical presence)',value:number(data.endorsed.recorded_present),basis:'Endorsed',period:`${initialYear} · ${appliedPeriod}`,note:'Frozen current endorsed versions. Presence records, not unique people, hours or impact.',action:'View contributing reports'},
    {key:'completeness',title:'Evidence completeness',value:data.overview.evidence_percent==null ? 'Not recorded' : `${data.overview.evidence_percent}%`,basis:'Live records',period:`${initialYear} · ${appliedPeriod} · all categories`,note:`${data.overview.evidence_ready} of ${data.overview.evidence_ended} ended activities report-ready. Applicable attendance and evidence checks.`,action:'View contributing activities'},
  ] as const:[];
  function records(rows:RecordRow[],frozen=false){return <div className="ca-table" tabIndex={0} role="region" aria-label={frozen ? 'Frozen contributing report versions':'Contributing records'}><table><thead><tr>{['Reference','Record / status','Period',frozen ? 'Saved report presence':'Measured value',...(frozen ? ['Contribution to scoped total']:[]),'Record'].map(label=><th scope="col" key={label}>{label}</th>)}</tr></thead><tbody>{rows.length ? rows.map((row,index)=><tr key={`${row.reference}-${index}`}><th scope="row"><code>{row.reference}{row.version ? ` · v${row.version}`:''}</code></th><td>{row.title}<small>{row.status}</small></td><td>{row.period}</td><td>{number(row.value)}</td>{frozen && <td>{number(row.contribution)}</td>}<td><a href={row.url}>{frozen ? 'View endorsed version':'Open record'}</a></td></tr>):<tr><td colSpan={frozen ? 6:5}>No contributing records in this scope.</td></tr>}</tbody></table></div>;}
  return <div className="ca-workspace">
    <header><p>{campus} · {initialYear} reporting year</p><h1>Reports &amp; analytics</h1><p>Explore campus performance, reporting coverage, and activity trends for the selected period.</p></header>
    <nav className="ca-tabs" aria-label="Report sections"><a href={data?.reports_url || `/workspaces/reports?year=${initialYear}&quarter=${initialQuarter}`}>Reports</a><a href={destination('overview')} aria-current="page">Analytics</a></nav>
    <div className="ca-controls"><form onSubmit={apply} autoComplete="off" aria-label="Analytics filters"><label>Year<select name="year" value={selection.year} onChange={event=>setSelection(current=>({...current,year:event.target.value}))}>{Array.from(new Set([Number(initialYear)-1,Number(initialYear),Number(initialYear)+1])).sort((a,b)=>b-a).map(year=><option key={year}>{year}</option>)}</select></label><label>Quarter<select name="quarter" value={selection.quarter} onChange={event=>setSelection(current=>({...current,quarter:event.target.value}))}>{[4,3,2,1,0].map(quarter=><option key={quarter} value={quarter}>{quarter ? `Q${quarter} ${selection.year}`:`Full year ${selection.year}`}</option>)}</select></label><label>Category<select name="category" value={selection.category} onChange={event=>setSelection(current=>({...current,category:event.target.value}))}><option value="">All categories</option>{categories.map(category=><option key={category}>{category}</option>)}</select></label>
      {view==='comparisons' && <><label>Compare year<input type="number" name="compare_year" min={2000} max={9998} required defaultValue={compareYear}/></label><label>Compare quarter<select name="compare_quarter" defaultValue={compareQuarter}>{[0,1,2,3,4].map(quarter=><option key={quarter} value={quarter}>{quarter ? `Q${quarter}`:'Full year'}</option>)}</select></label></>}
      <button className="ca-primary" disabled={loading} type="submit">{loading ? 'Applying…':'Apply filters'}</button><button type="button" onClick={clear} disabled={loading}>Clear category filter</button></form>
      <nav className="ca-segmented" aria-label="Analytics views">{[['overview','Overview'],['comparisons','Comparisons'],['needs_attention','Needs attention'],['brief','Executive Brief']].map(([key,label])=><a key={key} href={destination(key)} aria-current={key===view ? 'page':undefined}>{label}</a>)}</nav></div>
    {loading && <p className="ca-banner" role="status">Loading Analytics for {initialYear} · {appliedPeriod} · {initialCategory || 'All categories'}…</p>}
    {error && <div className="ca-banner is-error" role="alert">{error} Your selected filters are retained.<button onClick={()=>setAttempt(value=>value+1)}>Retry</button></div>}
    <section className="ca-guide"><div><p><strong>{loading ? 'Requested scope':error ? 'Selected scope — data unavailable':'Active scope'}:</strong> {initialYear} · {appliedPeriod} · {campus} · Live category: {initialCategory || 'All categories'}</p><span className={`ca-badge ${loading || error || pending ? '':'is-ok'}`}>{loading ? 'Applying selected filters…':error ? 'Data unavailable':pending ? 'Pending changes — apply filters':'Applied filters match selection'}</span></div>
      <details><summary>How to read these metrics</summary><p>Proposal processing, confirmation and funnel proposal stages use the annual cycle. The funnel’s reporting stage uses the selected report period. Category filters apply to live activity panels, not endorsed totals, proposal measures, readiness or annual commitments. Trends show full-year context.</p><p>Official totals use current endorsed or submitted versions, counting repeated underlying activities once. Live attendance can differ from frozen report attendance. Both count physical presence records; neither establishes unique people, service hours or impact. Missing values remain Not recorded; percentages require a measured, nonzero denominator.</p><a href={destination('brief')}>Open executive brief</a></details></section>
    {!data && <div className="ca-metrics" aria-busy={loading}>{[1,2,3,4].map(index=><section key={index}><h2>{error ? 'Unavailable':'Loading metric…'}</h2><strong>—</strong><p>{error ? 'Retry to load the selected scope.':'Loading metrics for the requested period…'}</p></section>)}</div>}
    {data && view==='overview' && <>
      {(data.attainment.overall.commitment==null || data.overview.ended_incomplete>0) && <p className="ca-banner is-warning">{data.attainment.overall.commitment==null ? 'Annual commitment is Not recorded. Attainment is unavailable. ':''}{data.overview.ended_incomplete>0 ? `${data.overview.ended_incomplete} ended ${data.overview.ended_incomplete===1 ? 'activity has' : 'activities have'} open attendance or evidence requirements for ${initialYear} ${appliedPeriod}.`:''}</p>}
      {!data.overview.proposals_total && !data.overview.evidence_ended && !data.endorsed.versions.length && <p className="ca-banner">No proposal, ended-activity or endorsed-report records for the relevant scopes. Missing targets remain Not recorded.</p>}
      <div className="ca-metrics">{cards.map(card=><section key={card.key}><h2>{card.title}<span className={`ca-badge ${card.basis==='Endorsed' ? 'is-ok':''}`}>{card.basis}</span></h2><strong>{card.value}</strong><small>{card.period}</small><p>{card.note}</p><button type="button" onClick={event=>open(card.key,event.currentTarget)}>{card.action}</button></section>)}</div>
      <div className="ca-overview">{renderBoard(data)}</div>
    </>}
    {data && view==='comparisons' && baseline && <section className="ca-comparison"><h2>Comparisons</h2><p>Current: {initialYear} · {appliedPeriod}. Baseline: {compareYear} · {compareQuarter==='0' ? 'Full year':`Q${compareQuarter}`}.</p>{renderComparisons(data,baseline)}</section>}
    {data && view==='needs_attention' && <section className="ca-attention"><h2>Needs attention</h2>{renderAttention(data)}</section>}
    {data && view==='brief' && renderBrief?.(data)}
    {data && metric && <section ref={details} tabIndex={-1} className="ca-drilldown" aria-label="Metric contributing records"><header><div><span className="ca-badge">Metric drill-down</span><h2>{cards.find(card=>card.key===metric)?.title} — Contributing records</h2><p>{metric==='processing' || metric==='confirmed' ? `${initialYear} annual proposal cycle`:`${initialYear} · ${appliedPeriod}`} · {campus}. {metric==='attendance' ? 'Frozen endorsed versions; live category filter does not change this total.':metric==='completeness' ? 'Readiness across all ended activities in this campus and period.':'Proposal revisions across the annual cycle.'}</p></div><button onClick={close}>Close details</button></header>
      <p><strong>Metric value: {cards.find(card=>card.key===metric)?.value}</strong></p>
      {metric==='attendance' ? <><h3>Frozen contributing report versions</h3><p>Saved report totals can overlap. Contribution removes repeated activities using the same source rules as the metric. Unavailable contributions remain Not recorded.</p>{records(data.drilldowns.attendance.reports,true)}<h3>Current live activity context — excluded from the endorsed total</h3><p>This separate context follows the live category filter. Its current values do not replace frozen report figures.</p>{records(data.drilldowns.attendance.live)}</> : records(data.drilldowns[metric].records)}
    </section>}
  </div>;
}
