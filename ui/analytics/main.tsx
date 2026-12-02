import { useEffect, useState, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import './analytics.css';

type Value = string | number | null;
type Metric = { label: string; value: Value; url: string; note: string };
type TrendPoint = {
  quarter: number; label: string; activities: Value; conducted: Value;
  verified_presence: Value; beneficiaries: Value; endorsed_activities: Value;
  endorsed_reports: Value; url: string;
};
type FunnelStage = { key: string; label: string; count: Value; rate: Value; url: string };
type Analytics = {
  campuses: { id: number; name: string }[];
  live: Metric[];
  dimensions: { label: string; rows: { name: string; count: number; url: string | null }[]; url: string }[];
  endorsed: {
    activities: Value; beneficiaries: Value; recorded_present: Value; reported_volunteers: Value;
    versions: Metric[]; history: Metric[];
    categories: { code: string; group: string; label: string; count: number }[];
  };
  annual: {
    planning: { title: string; label: string; url: string; note: string };
    metrics: Metric[];
    campuses: { campus: string; commitment: Value; accomplishment: Value; difference: Value; url: string }[];
  };
  attention: {
    reporting: { campus: string; value: string; deadline: string; reference: string | null; url: string }[];
    configuration: Metric[];
    incomplete: { title: string; reference: string; gaps: number; url: string }[];
    queue_url: string;
  };
  reports_url: string;
  campus_name: string | null;
  trends: { points: TrendPoint[]; basis: string };
  attainment: {
    rows: { campus: string; commitment: Value; accomplishment: Value; attainment: Value; difference: Value; url: string }[];
    overall: { commitment: Value; accomplishment: Value; attainment: Value; difference: Value };
    campuses_recorded: number; at_or_above: number; below: number; basis: string;
  };
  funnel: { stages: FunnelStage[]; overall_rate: Value; basis: string };
  overview: {
    processing_time: number | null; processing_n: number; approved: number; proposals_total: number;
    evidence_percent: number | null; evidence_ready: number; evidence_ended: number;
    ended_incomplete: number; draft_reports: number; missing_report: number;
    masterlists_awaiting: number; endorsed_campuses: number; total_campuses: number;
  };
};

const tabs = { overview: 'Overview', comparisons: 'Comparisons', needs_attention: 'Needs Attention', brief: 'Executive Brief' };
type View = keyof typeof tabs;
const root = document.getElementById('analytics-root');
const params = new URLSearchParams(location.search);
const year = params.get('year') || root?.dataset.year || '';
const quarter = params.get('quarter') ?? root?.dataset.quarter ?? '0';
const campus = params.get('campus_id') || '';
const category = params.get('category') || '';
const requested = params.get('view') || (params.get('tab') === 'brief' ? 'brief' : '');
const view: View = Object.hasOwn(tabs, requested) ? requested as View : 'overview';

function value(input: Value) {
  if (input == null || input === '') return 'Not recorded';
  return typeof input === 'number' ? new Intl.NumberFormat('en-PH').format(input) : input;
}

function percent(input: Value) {
  return input == null || input === '' ? 'Not recorded' : `${value(input)}%`;
}

function tabUrl(key: string) {
  const next = new URLSearchParams(params);
  next.set('tab', 'analytics');
  next.set('view', key);
  return `?${next}`;
}

function Metrics({ metrics }: { metrics: Metric[] }) {
  return <ul className="analytics-metrics">
    {metrics.map(metric => <li key={metric.label}>
      <span>{metric.label}</span>
      <a href={metric.url} aria-label={`${metric.label}: ${value(metric.value)}. View source`}>{value(metric.value)}</a>
      {metric.note && <small>{metric.note}</small>}
    </li>)}
  </ul>;
}

function DataTable({ label, columns, rows }: { label: string; columns: string[]; rows: ReactNode[][] }) {
  if (!rows.length) return <p className="analytics-empty">No {label.toLowerCase()} in this scope.</p>;
  return <div className="analytics-table" tabIndex={0} role="region" aria-label={label}>
    <table>
      <thead><tr>{columns.map(column => <th key={column} scope="col">{column}</th>)}</tr></thead>
      <tbody>{rows.map(([first, ...rest], index) => <tr key={index}>
        <th scope="row">{first}</th>
        {rest.map((cell, column) => <td key={column}>{cell}</td>)}
      </tr>)}</tbody>
    </table>
  </div>;
}

function VersionTable({ label, rows }: { label: string; rows: Metric[] }) {
  return <DataTable label={label} columns={['Version', 'Status', 'Period and Coverage']} rows={
    rows.map(row => [<a href={row.url}>{row.label}</a>, value(row.value), row.note])} />;
}

function AnalyticsOverview({ data }: { data: Analytics }) {
  const results = data.endorsed;
  return <>
    <section className="analytics-panel" aria-labelledby="analytics-live">
      <h2 id="analytics-live">Live Activity Results</h2>
      <Metrics metrics={data.live} />
      {data.dimensions.map(group => <details key={group.label}>
        <summary>{group.label} Breakdown</summary>
        <DataTable label={`${group.label} results`} columns={[group.label, 'Activities']}
          rows={group.rows.map(row => [
            row.url ? <a href={row.url}>{row.name}</a> : row.name, value(row.count),
          ])} />
        <p><a href={group.url}>Open Filtered Activity Records</a></p>
      </details>)}
    </section>
    <section className="analytics-panel" aria-labelledby="analytics-endorsed">
      <h2 id="analytics-endorsed">Endorsed Accomplishments</h2>
      <Metrics metrics={[
        { label: 'Activities', value: results.activities, url: '#current-versions', note: 'One count per contributing activity.' },
        { label: 'Beneficiaries Reached', value: results.beneficiaries, url: '#current-versions', note: 'Individuals may be counted across activities.' },
        { label: 'Recorded Present', value: results.recorded_present, url: '#current-versions', note: 'Attendance records show presence.' },
        { label: 'Number of Actual Volunteers', value: results.reported_volunteers, url: '#current-versions', note: 'Count entered in the endorsed reports.' },
      ]} />
      <h3>Indicator Categories</h3>
      <DataTable label="Indicator totals" columns={['Code', 'Category', 'Activities']}
        rows={results.categories.map(row => [row.code, row.label, value(row.count)])} />
      <h3 id="current-versions">Current Endorsed Versions</h3>
      <VersionTable label="Current endorsed versions" rows={results.versions} />
      <h3>Superseded Versions</h3>
      <VersionTable label="Superseded versions" rows={results.history} />
    </section>
  </>;
}

function Comparisons({ data }: { data: Analytics['annual'] }) {
  return <section className="analytics-panel" aria-labelledby="annual-title">
    <p className="analytics-kicker">{year} Calendar Year</p>
    <h2 id="annual-title">University Target and Campus Commitments</h2>
    <p>Annual progress includes the full selected year.</p>
    <p><a href={data.planning.url}>{data.planning.label}</a></p>
    <Metrics metrics={data.metrics} />
    <DataTable label="Annual campus comparisons"
      columns={['Campus', 'Commitment', 'Endorsed Activities', 'Difference']}
      rows={data.campuses.map(row => [<a href={row.url}>{row.campus}</a>,
        value(row.commitment), value(row.accomplishment), value(row.difference)])} />
  </section>;
}

function Attention({ data }: { data: Analytics['attention'] }) {
  return <section className="analytics-panel" aria-labelledby="attention-title">
    <h2 id="attention-title">Reporting Completeness</h2>
    <p><a href={data.queue_url}>Open Needs Attention Queue</a></p>
    <DataTable label="Campus reporting states" columns={['Campus', 'Report Status', 'Recorded Deadline']}
      rows={data.reporting.map(row => [<a href={row.url}>{row.campus}</a>, row.value,
        row.reference ? `${row.deadline} · ${row.reference}` : row.deadline])} />
    <h3>Ended Activities With Open Requirements</h3>
    <DataTable label="Ended activities with open requirements" columns={['Activity', 'Reference', 'Open Requirements']}
      rows={data.incomplete.map(row => [<a href={row.url}>{row.title}</a>, row.reference, value(row.gaps)])} />
    <h3>Reporting Configuration</h3>
    <Metrics metrics={data.configuration} />
  </section>;
}

function ExecutiveBrief({ data }: { data: Analytics }) {
  const briefMetrics = [...data.live.slice(0, 3),
    { label: 'Endorsed Activities', value: data.endorsed.activities,
      url: data.reports_url, note: 'Counts from current endorsed report versions.' },
    { label: 'Beneficiaries Reached', value: data.endorsed.beneficiaries,
      url: data.reports_url, note: 'Reported beneficiary encounters; individuals may recur.' },
    { label: 'Recorded Present', value: data.endorsed.recorded_present,
      url: data.reports_url, note: 'Attendance records showing physical presence.' }];
  return <article className="analytics-brief" aria-labelledby="brief-title">
    <header><div><p className="analytics-kicker">{quarter && quarter !== '0' ? `Q${quarter} · ${year}` : `Full Year · ${year}`}</p>
      <h2 id="brief-title">Extension Services Executive Brief</h2>
      <p>{data.annual.planning.title}. {data.annual.planning.note}</p></div>
      <button type="button" className="analytics-print" onClick={() => window.print()}>Print brief</button>
    </header>
    <section className="analytics-panel" aria-labelledby="brief-results">
      <h3 id="brief-results">Recorded results</h3><Metrics metrics={briefMetrics} />
    </section>
    <section className="analytics-panel" aria-labelledby="brief-progress">
      <h3 id="brief-progress">Annual target progress</h3>
      <Metrics metrics={data.annual.metrics} />
      <DataTable label="Campus target progress" columns={['Campus', 'Commitment', 'Completed', 'Difference']}
        rows={data.annual.campuses.map(row => [<a href={row.url}>{row.campus}</a>,
          value(row.commitment), value(row.accomplishment), value(row.difference)])} />
    </section>
    <section className="analytics-panel" aria-labelledby="brief-open-items">
      <h3 id="brief-open-items">Reporting items needing follow-up</h3>
      <DataTable label="Incomplete reporting items" columns={['Activity', 'Reference', 'Open requirements']}
        rows={data.attention.incomplete.map(row => [<a href={row.url}>{row.title}</a>, row.reference, value(row.gaps)])} />
      <p><a href={data.attention.queue_url}>Open Needs Attention</a></p>
    </section>
    <p className="analytics-source-note">Figures reflect records available to your role and selected period.</p>
  </article>;
}

function Trends({ trends }: { trends: Analytics['trends'] }) {
  const series = [
    { key: 'conducted', label: 'Conducted activities', color: 'var(--an-color-live)' },
    { key: 'verified_presence', label: 'Verified presence', color: 'var(--an-color-endorsed)' },
    { key: 'beneficiaries', label: 'Beneficiaries', color: 'var(--an-color-ok)' },
  ] as const;
  const width = 420;
  const height = 180;
  const padX = 36;
  const padY = 18;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;
  const points = trends.points;
  const xFor = (index: number) => padX + (points.length <= 1 ? innerW / 2 : (index / (points.length - 1)) * innerW);
  return <section className="an-card" aria-labelledby="an-trends">
    <h2 id="an-trends">Quarterly trend</h2>
    <p>Q1–Q4 {year} from the same scoped sources. Each series scaled to its own maximum; exact values in the table below.</p>
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Quarterly trend chart" className="an-trend-chart">
      {[0, 0.25, 0.5, 0.75, 1].map(tick => (
        <line key={tick} x1={padX} x2={width - padX} y1={padY + innerH * (1 - tick)} y2={padY + innerH * (1 - tick)} stroke="var(--analytics-line)" strokeWidth="1" />
      ))}
      {series.map(s => {
        const max = Math.max(1, ...points.map(point => Number(point[s.key]) || 0));
        const d = points.map((point, index) => `${index === 0 ? 'M' : 'L'} ${xFor(index)} ${padY + innerH * (1 - (Number(point[s.key]) || 0) / max)}`).join(' ');
        return <g key={s.key}>
          <path d={d} fill="none" stroke={s.color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
          {points.map((point, index) => (
            <circle key={index} cx={xFor(index)} cy={padY + innerH * (1 - (Number(point[s.key]) || 0) / max)} r="3.5" fill={s.color} />
          ))}
        </g>;
      })}
      {points.map((point, index) => (
        <text key={index} x={xFor(index)} y={height - 2} textAnchor="middle" fontSize="11" fill="var(--analytics-muted)">{point.label}</text>
      ))}
    </svg>
    <div className="an-legend">{series.map(s => <span key={s.key}><i className="an-legend-swatch" style={{ background: s.color }} />{s.label}</span>)}</div>
    <table className="an-trend-table">
      <thead><tr><th scope="col">Quarter</th>{series.map(s => <th key={s.key} scope="col">{s.label}</th>)}</tr></thead>
      <tbody>{points.map(point => <tr key={point.quarter}>
        <th scope="row">{point.label}</th>
        {series.map(s => <td key={s.key}>{value(point[s.key])}</td>)}
      </tr>)}</tbody>
    </table>
    <p className="an-note">{trends.basis}</p>
  </section>;
}

function Funnel({ funnel }: { funnel: Analytics['funnel'] }) {
  const max = Math.max(1, ...funnel.stages.map(stage => Number(stage.count) || 0));
  return <section className="an-card" aria-labelledby="an-funnel">
    <h2 id="an-funnel">Proposal-to-report funnel</h2>
    <p>Stage counts are proposals; the final stage requires an activity in an in-scope report.</p>
    <ol className="an-funnel">
      {funnel.stages.map(stage => {
        const count = Number(stage.count);
        return <li key={stage.key}>
          <a href={stage.url}>{stage.label}</a>
          <span className="an-bar"><i style={{ width: `${Number.isFinite(count) ? (count / max) * 100 : 0}%` }} /></span>
          <strong>{value(stage.count)}</strong>
          <span className="an-funnel-rate">{stage.rate == null ? '—' : `${stage.rate}%`}</span>
        </li>;
      })}
    </ol>
    <p className="an-note">Rates compare with the previous stage. {funnel.overall_rate == null
      ? 'Overall conversion is not available.'
      : `${funnel.overall_rate}% of recorded proposals reach a report.`} {funnel.basis}</p>
  </section>;
}

function AnalyticsBoard({ data }: { data: Analytics }) {
  const campusName = data.campus_name || (campus
    ? (data.campuses.find(row => String(row.id) === campus)?.name || 'Campus') : 'University-Wide');
  const campusRows = data.dimensions.find(group => group.label === 'Campus')?.rows || [];
  const categoryRows = data.dimensions.find(group => group.label === 'Category')?.rows || [];
  const sexRows = data.dimensions.find(group => group.label === 'Sex')?.rows || [];
  const sdgRows = data.dimensions.find(group => group.label === 'Sustainable Development Goal')?.rows || [];
  const maxCampus = Math.max(1, ...campusRows.map(row => row.count));
  const maxSdg = Math.max(1, ...sdgRows.map(row => row.count));
  const sexTotal = sexRows.reduce((sum, row) => sum + (Number(row.count) || 0), 0);
  const categoryColors = ['#00408b', '#f6bf22', '#728499', '#1b7a1b', '#a44b00', '#8b5cf6'];
  const sexColors = ['#00408b', '#f6bf22', '#728499', '#c9d2e3'];
  const reporting = data.attention.reporting;
  const overview = data.overview;
  const deadline = data.attention.configuration.find(row => row.label === 'Reporting deadline');
  const deadlineConfigured = !!deadline
    && !String(deadline.value ?? '').toLowerCase().includes('not configured');
  const attainmentByCampus = new Map(data.attainment.rows.map(row => [row.campus, row]));
  return <div className="an-board">
    <header className="an-head">
      <div><p className="an-eyebrow">
        <span>{campusName} · {year} reporting year</span></p>
        <h1>Reports &amp; analytics</h1>
        <p>Manage {campusName} accomplishment reports, endorse versions, and inspect annual report history separately.</p></div>
    </header>
    <nav className="an-tabs" aria-label="Report sections">
      <a href={data.reports_url}>Reports</a>
      <a href={tabUrl('overview')} aria-current="page">Analytics</a>
    </nav>
    <form className="an-filters" action={location.pathname} autoComplete="off" aria-label="Analytics filters">
      <input type="hidden" name="tab" value="analytics" />
      <input type="hidden" name="view" value="overview" />
      <label>Year<select name="year" defaultValue={year} onChange={event => {
        const quarterSelect = event.currentTarget.form?.elements.namedItem('quarter') as HTMLSelectElement | null;
        if (quarterSelect) quarterSelect.value = '0';
      }}>
        {Array.from(new Set([2027, Number(year), Number(year) - 1])).sort((a, b) => b - a).map(value => <option key={value} value={value}>{value}</option>)}
      </select></label>
      <label>Quarter<select name="quarter" defaultValue={quarter || '0'}>
        {[4, 3, 2, 1].map(number => <option key={number} value={number}>Q{number} {year}</option>)}
        <option value="0">Full year</option>
      </select></label>
      <label>Category<select name="category" defaultValue={category}>
        <option value="">All categories</option>
        {categoryRows.map(row => <option key={row.name} value={row.name}>{row.name}</option>)}
      </select></label>
      <button type="submit">Apply filters</button>
      <nav className="an-segmented" aria-label="Analytics views">
        {[['overview', 'Overview'], ['comparisons', 'Comparisons'], ['needs_attention', 'Needs attention']]
          .map(([key, label]) => <a key={key} href={tabUrl(key)}
            aria-current={key === 'overview' ? 'page' : undefined}>{label}</a>)}
      </nav>
    </form>
    <div className="an-metrics">
      <div className="an-metric"><span className="an-metric-top"><span>Median proposal processing time</span><span className="an-badge an-badge--info">Live records</span></span>
        <strong>{overview.processing_time == null ? 'Not recorded' : `${overview.processing_time} days`}</strong>
        <span className="an-metric-src">From submission to campus decision · n = {overview.processing_n} decided</span></div>
      <div className="an-metric"><span className="an-metric-top"><span>Approved proposals</span><span className="an-badge an-badge--info">Live records</span></span>
        <strong>{overview.approved} / {overview.proposals_total}</strong>
        <span className="an-metric-src">Accepted revisions eligible for a masterlist.</span></div>
      <div className="an-metric"><span className="an-metric-top"><span>Verified attendance</span><span className="an-badge an-badge--success">Endorsed</span></span>
        <strong>{value(data.endorsed.recorded_present)}</strong>
        <span className="an-metric-src">{quarter && quarter !== '0' ? `Q${quarter}` : 'Annual'} {year} · included report activities</span></div>
      <div className="an-metric"><span className="an-metric-top"><span>Evidence completeness</span><span className="an-badge an-badge--warning">Live records</span></span>
        <strong>{overview.evidence_percent == null ? 'Not recorded' : `${overview.evidence_percent}%`}</strong>
        <span className="an-metric-src">{overview.evidence_ready} of {overview.evidence_ended} ended activities report-ready</span></div>
    </div>
    <div className="an-grid-2">
      <Trends trends={data.trends} />
      <Funnel funnel={data.funnel} />
    </div>
    <div className="an-grid-2">
      <section className="an-card" aria-labelledby="an-delivery">
        <h2 id="an-delivery">Live delivery by campus</h2>
        <p>Live {quarter && quarter !== '0' ? `Q${quarter}` : 'annual'} activities by campus. Operational counts, not endorsed totals. Exact values, no ranking.</p>
        {campusRows.length ? <ul className="an-bars">{campusRows.map(row => <li key={row.name}>
          <span>{row.name}</span><span className="an-bar"><i style={{ width: `${(row.count / maxCampus) * 100}%` }} /></span><strong>{row.count}</strong>
        </li>)}</ul> : <p className="an-empty-state">No live activities by campus in this scope.</p>}
        <p className="an-note">Live counts include every activity in scope, including campuses without an endorsed report.</p>
      </section>
      <section className="an-card" aria-labelledby="an-categories">
        <h2 id="an-categories">Live category breakdown</h2>
        <p>Live activity mix; each activity is counted once. Not part of endorsed totals.</p>
        {categoryRows.length ? <>
        <div className="an-stack">
          {categoryRows.map((row, idx) => <span key={row.name} style={{ flex: row.count, background: categoryColors[idx % categoryColors.length] }} title={`${row.name}: ${row.count}`} />)}
        </div>
        <div className="an-legend">{categoryRows.map((row, idx) => <span key={row.name}><i className="an-legend-swatch" style={{ background: categoryColors[idx % categoryColors.length] }} />{row.name} · {row.count}</span>)}</div>
        </> : <p className="an-empty-state">No live activities in this scope.</p>}
        <p className="an-note">Beneficiaries reached: {value(data.endorsed.beneficiaries)}. Reported totals may include the same person in more than one activity.</p>
      </section>
    </div>
    <div className="an-grid-2">
      <section className="an-card" aria-labelledby="an-sex">
        <h2 id="an-sex">Live sex breakdown</h2>
        <p>Verified present attendance by recorded sex. Operational counts, not endorsed totals.</p>
        {sexRows.length && sexTotal > 0 ? (
          <div className="an-donut-wrap">
            <svg viewBox="0 0 120 120" role="img" aria-label="Verified presence by recorded sex" className="an-donut">
              <circle cx="60" cy="60" r="44" fill="none" stroke="var(--analytics-line)" strokeWidth="18" />
              {(() => {
                const r = 44;
                const circ = 2 * Math.PI * r;
                let offset = 0;
                return sexRows.map((row, idx) => {
                  const count = Number(row.count) || 0;
                  const len = (count / sexTotal) * circ;
                  const el = <circle key={row.name} cx="60" cy="60" r={r} fill="none"
                    stroke={sexColors[idx % sexColors.length]} strokeWidth="18"
                    strokeDasharray={`${len} ${circ - len}`} strokeDashoffset={-offset}
                    transform="rotate(-90 60 60)" />;
                  offset += len;
                  return el;
                });
              })()}
              <text x="60" y="56" textAnchor="middle" fontSize="20" fontWeight="700" fill="var(--analytics-ink)">{sexTotal}</text>
              <text x="60" y="74" textAnchor="middle" fontSize="10" fill="var(--analytics-muted)">verified present</text>
            </svg>
            <ul className="an-donut-legend">
              {sexRows.map((row, idx) => (
                <li key={row.name}>
                  <span className="an-donut-swatch" style={{ background: sexColors[idx % sexColors.length] }} />
                  <span>{row.name}</span>
                  <strong>{row.count}</strong>
                  <span className="an-donut-pct">{Math.round((Number(row.count) || 0) / sexTotal * 100)}%</span>
                </li>
              ))}
            </ul>
          </div>
        ) : <p className="an-empty-state">No verified presence records in this scope.</p>}
      </section>
      <section className="an-card" aria-labelledby="an-sdg">
        <h2 id="an-sdg">Live SDG usage</h2>
        <p>Activities tagged with a Sustainable Development Goal. Operational counts, not endorsed totals.</p>
        {sdgRows.length ? <ul className="an-bars">{sdgRows.map(row => <li key={row.name}>
          <span>{row.name}</span><span className="an-bar"><i style={{ width: `${(row.count / maxSdg) * 100}%` }} /></span><strong>{row.count}</strong>
        </li>)}</ul> : <p className="an-empty-state">No activities are tagged with an SDG in this scope. Tag activities with an SDG in the activity form to populate this panel.</p>}
      </section>
    </div>
    <section className="an-section" aria-labelledby="an-sources">
      <div className="an-section-head"><div><h2 id="an-sources">Campus source records</h2>
        <p>Every metric expands its authorized source records in this workspace.</p>
        <p>Overall commitment attainment: {percent(data.attainment.overall.attainment)} ({value(data.attainment.overall.accomplishment)} of {value(data.attainment.overall.commitment)}). {data.attainment.at_or_above} campuses at or above 100%; {data.attainment.below} below.</p></div></div>
      <div className="an-table-wrap" tabIndex={0} role="region" aria-label="Campus source records">
        <table><thead><tr><th scope="col">Campus</th><th scope="col">Annual commitment</th>
          <th scope="col">Annual accomplishment</th><th scope="col">Attainment</th><th scope="col">Q4 report</th><th scope="col">Package coverage</th></tr></thead>
          <tbody>{data.annual.campuses.map(row => {
            const report = reporting.find(item => item.campus === row.campus);
            const included = !!report && report.value.includes('Endorsed');
            const attainment = attainmentByCampus.get(row.campus);
            return <tr key={row.campus}><th scope="row">{row.campus}</th>
              <td>{value(row.commitment)}</td><td>{value(row.accomplishment)}</td>
              <td><div className="an-attain"><div className="an-attain-track"><div className="an-attain-fill" style={{ width: `${Math.min(100, Number(attainment?.attainment) || 0)}%` }} /></div><span>{percent(attainment?.attainment ?? null)}</span></div></td>
              <td>{report ? report.value : 'Not created'}</td>
              <td><span className={`an-badge ${included ? 'an-badge--success' : 'an-badge--warning'}`}>{included ? 'Included' : 'Excluded'}</span></td>
            </tr>;
          })}</tbody></table>
      </div>
      <div className="an-table-foot"><span>Official endorsed accomplishments are separate from live operational records.</span>
        {deadlineConfigured
          ? <span className="an-badge an-badge--success">{deadline?.value}</span>
          : <span className="an-badge an-badge--warning">Reporting deadline not configured</span>}</div>
    </section>
    <div className="an-grid-2 an-bottom">
      <section className="an-card" aria-labelledby="an-signals">
        <h2 id="an-signals">Live operational signals</h2>
        <p>Not part of endorsed accomplishment totals.</p>
        <dl className="an-kv">
          <div><dt>Ended incomplete records</dt><dd>{overview.ended_incomplete}</dd></div>
          <div><dt>Drafts excluded from package</dt><dd>{overview.draft_reports}</dd></div>
          <div><dt>Campuses without a report in scope</dt><dd>{overview.missing_report} of {overview.total_campuses}</dd></div>
          <div><dt>Masterlists awaiting coverage</dt><dd>{overview.masterlists_awaiting}</dd></div>
        </dl>
      </section>
      <section className="an-card" aria-labelledby="an-coverage">
        <h2 id="an-coverage">Data coverage</h2>
        <ul className="an-checklist">
          <li className={overview.endorsed_campuses ? 'is-ok' : 'is-warn'}>
            <span aria-hidden="true">{overview.endorsed_campuses ? '✓' : '!'}</span>
            <span>{overview.endorsed_campuses} of {overview.total_campuses} campuses have endorsed reports for this period. {overview.total_campuses - overview.endorsed_campuses} are excluded from aggregate totals.</span>
          </li>
          <li className="is-ok"><span aria-hidden="true">✓</span><span>Recorded present and actual volunteers are separate measures.</span></li>
          <li className="is-ok"><span aria-hidden="true">✓</span><span>Missing values are not zero; denominators are stated.</span></li>
        </ul>
      </section>
    </div>
  </div>;
}

function App() {
  const [data, setData] = useState<Analytics>();
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    const filters = new URLSearchParams({ year, quarter, category });
    if (campus) filters.set('campus_id', campus);
    async function load() {
      try {
        const response = await fetch(`${root!.dataset.api}?${filters}`, {
          signal: controller.signal, credentials: 'same-origin', headers: { Accept: 'application/json' },
        });
        if (response.redirected) throw new Error('Sign in again to see analytics.');
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.error || 'Analytics could not load.');
        setData(payload);
      } catch (failure) {
        if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : 'Analytics could not load.');
      }
    }
    void load();
    return () => controller.abort();
  }, []);
  if (data && view === 'overview') return <div className="analytics-page"><AnalyticsBoard data={data} /></div>;
  return <div className="analytics-page">
    <header className="analytics-heading">
      <div><p className="analytics-kicker">{quarter && quarter !== '0' ? `Q${quarter} · ${year}` : `Full Year · ${year}`}</p>
        <h1>Analytics</h1></div>
      {data && <a href={data.reports_url}>Open Reports</a>}
    </header>
    <nav className="analytics-tabs" aria-label="Analytics Sections">
      {Object.entries(tabs).map(([key, label]) =>
        <a key={key} href={tabUrl(key)} aria-current={key === view ? 'page' : undefined}>{label}</a>)}
    </nav>
    <form className="analytics-filters" action={location.pathname} autoComplete="off" aria-label="Analytics Filters">
      <input type="hidden" name="tab" value="analytics" />
      <input type="hidden" name="view" value={view} />
      <label>Year <input type="number" name="year" min="2000" max="9998" defaultValue={year} required /></label>
      <label>Quarter <select name="quarter" defaultValue={quarter || '0'}>
        <option value="0">Full Year</option>
        {[1, 2, 3, 4].map(number => <option key={number} value={number}>Q{number}</option>)}
      </select></label>
      {!!data?.campuses.length && <label>Campus <select name="campus_id" defaultValue={campus}>
        <option value="">All Campuses</option>
        {data.campuses.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
      </select></label>}
      <label>Live Activity Category <input name="category" maxLength={50} defaultValue={category} /></label>
      <button type="submit">Apply Filters</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {!data && !error && <p role="status">Loading Analytics…</p>}
    {data && (view === 'overview' ? null :
      view === 'comparisons' ? <Comparisons data={data.annual} /> :
      view === 'needs_attention' ? <Attention data={data.attention} /> : <ExecutiveBrief data={data} />)}
  </div>;
}

if (root) createRoot(root).render(<App />);
