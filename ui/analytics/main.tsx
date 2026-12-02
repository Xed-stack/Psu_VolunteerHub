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
const priorityLabels = { high: 'High priority', medium: 'Medium priority', low: 'Low priority' };
type Finding = {
  priority: keyof typeof priorityLabels;
  reference: string;
  campus: string | null;
  message: string;
  recommendation: string;
  url: string;
};
type Analytics = {
  activity_categories?: string[];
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
    findings: Finding[];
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

function MetricGuide({ data, section }: { data: Analytics; section: View }) {
  const campusLabel = data.campus_name || data.campuses.find(row => String(row.id) === campus)?.name || 'All campuses';
  const explanations: Record<View, Array<[string, string]>> = {
    overview: [
      ['Live activities', 'Counts activity records in the selected period and scope. Live records can include activities outside endorsed reports; the count does not measure outcomes.'],
      ['Endorsed activities', 'Counts each contributing activity once across current endorsed report versions. Draft and superseded versions do not contribute to current endorsed totals.'],
      ['Beneficiaries reached', 'Adds beneficiary counts from endorsed reports. These are beneficiary encounters: the same person may appear in more than one activity.'],
      ['Recorded presence and actual volunteers', 'Recorded presence counts saved present attendance for included report activities. Actual volunteers is a separate count entered in endorsed reports. Neither registrations nor presence establish service hours or impact.'],
      ['Median proposal processing time', 'The middle number of calendar days from submission to decision, using proposals with both dates. The displayed sample size shows how many decisions contribute; proposals still awaiting a decision are excluded.'],
      ['Approved proposals', 'Shows confirmed proposal revisions out of recorded proposals for the selected year and campus. A confirmed proposal is not itself a completed activity.'],
      ['Proposal funnel', 'Each stage counts proposals, not activities or people. Stage rate = current stage count ÷ previous stage count × 100; overall rate = reported proposals ÷ recorded proposals × 100. Proposal stages use the selected year and campus; the final reporting stage also uses the selected report period.'],
      ['Evidence completeness', 'Report-ready ended activities ÷ ended activities × 100. Readiness checks attendance and required evidence records. This does not establish document authenticity or activity impact.'],
    ],
    comparisons: [
      ['University target', 'The annual activity target recorded in the Director’s call. It remains separate from the sum of campus commitments.'],
      ['Campus commitment', 'The activity count submitted by each campus for the selected year. Only recorded commitments contribute to the sum; missing commitments remain unrecorded.'],
      ['Endorsed accomplishment', 'Counts distinct contributing activities in current endorsed report versions for the full selected year. Draft reports do not contribute.'],
      ['Difference', 'Campus table difference = endorsed accomplishment − campus commitment. The summary cards state their own subtraction direction, such as commitments minus university target or commitments minus accomplishments. A difference is shown only when both values are recorded.'],
      ['Attainment', 'Endorsed accomplishment ÷ campus commitment × 100. A missing or zero denominator has no percentage. Values above 100% represent accomplishment above commitment, not a capped score.'],
    ],
    needs_attention: [
      ['Report coverage', 'Shows each campus’s recorded reporting state for the selected period. Coverage counts campuses with an endorsed or submitted report; draft reports do not establish endorsed coverage. A missing report does not mean no activities occurred.'],
      ['Ended activities with open requirements', 'Lists ended activities with missing attendance outcomes or required evidence. Open requirements count outstanding record checks, not a measure of activity quality.'],
      ['Reporting configuration', 'Shows whether planning references, deadlines, calendars and other reporting settings are recorded. Not configured means setup is missing; it is not a performance score.'],
    ],
    brief: [
      ['Recorded results', 'Live metrics use the selected period and available activity records. Endorsed activities, beneficiary encounters and recorded presence use current endorsed report versions; draft and superseded versions are excluded from those totals.'],
      ['People counts', 'Beneficiaries are reported encounters and may include the same person across activities. Recorded present is saved attendance; reported actual volunteers is a separate report value. These counts do not establish unique people, service hours or causal impact.'],
      ['Annual target progress', 'Uses the full selected year. Campus difference = endorsed accomplishment − campus commitment. Targets and commitments come from annual call records, while accomplishments come from current endorsed reports.'],
      ['Follow-up items', 'Lists missing attendance or evidence for ended activities. These are reporting gaps requiring review, not predictions of performance.'],
    ],
  };
  return <div className="analytics-guide">
    <p className="analytics-guide-scope"><strong>Active scope:</strong> {year} · {quarter && quarter !== '0' ? `Q${quarter}` : 'Full year'} · {campusLabel} · Live category: {category || 'All categories'}</p>
    <details>
      <summary>How to read these metrics</summary>
      <div className="analytics-guide-content">
        <p>Activity and report period metrics follow the selected quarter or full year. Annual commitment comparisons, proposal processing and approval counts, and quarterly trend context use the full selected year. The category filter applies to live activity records; it does not redefine endorsed totals, readiness checks or annual commitments. Figures are limited to records available to your role.</p>
        <dl>{explanations[section].map(([label, description]) => <div key={label}><dt>{label}</dt><dd>{description}</dd></div>)}</dl>
        <p>Not recorded means a value is unavailable; a recorded zero is a value of zero. Not configured identifies missing setup. Use the existing source links and report versions to review the contributing records. These measures describe recorded activity and reporting; they do not establish causality or predict future results.</p>
      </div>
    </details>
  </div>;
}
const root = document.getElementById('analytics-root');
const params = new URLSearchParams(location.search);
const year = params.get('year') || root?.dataset.year || '';
const quarter = params.get('quarter') ?? root?.dataset.quarter ?? '0';
const campus = params.get('campus_id') || '';
const category = params.get('category') || '';
const requested = params.get('view') || (params.get('tab') === 'brief' ? 'brief' : '');
const view: View = Object.hasOwn(tabs, requested) ? requested as View : 'overview';
const previousQuarter = quarter === '1' ? '4' : String(Math.max(0, Number(quarter) - 1));
const compareYear = params.get('compare_year') || (quarter === '1' || quarter === '0' ? String(Math.max(2000, Number(year) - 1)) : year);
const compareQuarter = params.get('compare_quarter') ?? previousQuarter;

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

function AnnualComparison({ data }: { data: Analytics['annual'] }) {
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

function ComparisonResults({ current, baseline }: { current: Analytics; baseline: Analytics }) {
  const period = (y: string, q: string) => q === '0' ? `Full year ${y}` : `Q${q} ${y}`;
  const currentLabel = period(year, quarter);
  const baselineLabel = period(compareYear, compareQuarter);
  const months = ['', 'Jan–Mar', 'Apr–Jun', 'Jul–Sep', 'Oct–Dec'];
  const namedPeriod = (label: string, q: string) => months[Number(q)] ? `${label} (${months[Number(q)]})` : label;
  const uncovered = (data: Analytics) => data.attention.reporting.filter(
    row => row.value === 'No endorsed report in scope',
  ).map(row => row.campus);
  const missingCurrent = uncovered(current);
  const missingBaseline = uncovered(baseline);
  const fullCoverage = (data: Analytics, missing: string[]) =>
    data.attention.reporting.length > 0 && missing.length === 0;
  const officialComparable = fullCoverage(current, missingCurrent) && fullCoverage(baseline, missingBaseline);
  const sameDuration = (quarter === '0') === (compareQuarter === '0');
  const change = (a: Value, b: Value, comparable: boolean) =>
    comparable && sameDuration && typeof a === 'number' && typeof b === 'number' && b > 0
      ? new Intl.NumberFormat('en-PH', { style: 'percent', maximumFractionDigits: 0, signDisplay: 'exceptZero' }).format((a - b) / b)
      : '—';
  const conducted = (data: Analytics) => data.live.find(row => row.label === 'Conducted activities');
  const currentActivities = conducted(current);
  const rows: { label: string; values: [Value, Value]; note: string; comparable: boolean }[] = [
    { label: 'Conducted activities', values: [currentActivities?.value ?? null, conducted(baseline)?.value ?? null], note: 'Ended live activities in the selected category scope.', comparable: true },
    { label: 'Recorded present', values: [current.endorsed.recorded_present, baseline.endorsed.recorded_present], note: 'Recorded presence from current report versions. All categories.', comparable: officialComparable },
    { label: 'Beneficiaries reached', values: [current.endorsed.beneficiaries, baseline.endorsed.beneficiaries], note: 'Reported encounters. Individuals may repeat. All categories.', comparable: officialComparable },
    { label: 'Report-ready activities', values: [current.overview.evidence_ready, baseline.overview.evidence_ready], note: 'Ended activities that meet attendance and evidence requirements. All categories.', comparable: true },
    { label: 'Endorsed reports', values: [current.endorsed.versions.length, baseline.endorsed.versions.length], note: 'Current endorsed or submitted report versions with recorded data. All categories.', comparable: officialComparable },
  ];
  const categoryCounts = (data: Analytics) => new Map(data.dimensions.find(group => group.label === 'Category')?.rows.map(row => [row.name, row.count]));
  const currentCounts = categoryCounts(current);
  const baselineCounts = categoryCounts(baseline);
  const categories = [...new Set([...currentCounts.keys(), ...baselineCounts.keys()])].sort();
  const maxCount = Math.max(1, ...currentCounts.values(), ...baselineCounts.values());

  return <>
    <div className="analytics-compare-notice">
      <strong>Named comparison period</strong>
      <p>{namedPeriod(currentLabel, quarter)} compared with {namedPeriod(baselineLabel, compareQuarter)}. {!sameDuration
        ? 'Change percentages require periods of equal length.'
        : !officialComparable ? 'Endorsed changes are unavailable while reporting coverage is partial.' : 'Changes use the comparison period as the baseline.'}</p>
    </div>
    <section className="analytics-compare-table">
      <DataTable label={`${currentLabel} compared with ${baselineLabel}`}
        columns={['Measure', currentLabel, baselineLabel, 'Change', 'Note']}
        rows={rows.map(row => [row.label, value(row.values[0]), value(row.values[1]), change(...row.values, row.comparable), row.note])} />
      <p>Figures use recorded data. A dash indicates an unavailable change, including when the baseline is zero.</p>
      <p>
        {currentActivities && <><a href={currentActivities.url}>Open {currentLabel} activity records</a>{' · '}</>}
        <a href={current.reports_url}>Current period reports</a>{' · '}
        <a href={baseline.reports_url}>Comparison period reports</a>
      </p>
    </section>
    <div className="an-grid-2 analytics-compare-cards">
      <section className="an-card">
        <h2>Category comparison</h2>
        <p>Live activity records in each period.</p>
        {categories.length ? <ul className="an-bars">{categories.flatMap(name =>
          ([[currentLabel, currentCounts.get(name) ?? 0], [baselineLabel, baselineCounts.get(name) ?? 0]] as const)
            .map(([label, count], i) => <li key={`${name}-${i}`}>
              <span>{label} · {name}</span>
              <span className="an-bar" aria-hidden="true"><i style={{ width: `${count / maxCount * 100}%`, background: i ? 'var(--analytics-gold)' : undefined }} /></span>
              <strong>{value(count)}</strong>
            </li>))}</ul> : <p>No live activity records in either period.</p>}
      </section>
      <section className="an-card">
        <h2>Coverage note</h2>
        <dl className="an-kv">
          {([[currentLabel, current, missingCurrent], [baselineLabel, baseline, missingBaseline]] as const)
            .map(([label, data, missing], i) => <div key={i}>
              <dt>{label} endorsed campuses</dt>
              <dd>{data.attention.reporting.length - missing.length} of {data.attention.reporting.length}
                {!!missing.length && <div>Without an endorsed report: {missing.join(', ')}</div>}</dd>
            </div>)}
        </dl>
        <p>{officialComparable ? 'Both periods have endorsed report coverage for every campus in scope.' : 'Partial campus coverage limits comparisons of endorsed results.'}</p>
      </section>
    </div>
    <details className="analytics-guide"><summary>Annual targets and campus commitments</summary><AnnualComparison data={current.annual} /></details>
  </>;
}

function Attention({ data }: { data: Analytics['attention'] }) {
  const priorities = (Object.keys(priorityLabels) as Finding['priority'][]).map(priority => ({
    priority, rows: data.findings?.filter(row => row.priority === priority) ?? [],
  }));
  const findings = priorities.flatMap(group => group.rows);
  return <div className="analytics-attention">
    <div className="analytics-attention-notice">
      <span aria-hidden="true">⚠</span>
      <div><strong>Findings cite the records that support them</strong>
        <p>Recommendations come from recorded reports, activities, masterlists, and reporting settings.
          Category applies to activity findings. Masterlists use the selected year.</p></div>
    </div>
    {data.findings == null ? <p role="status">Findings are unavailable. Reload Analytics after the server updates.</p>
      : findings.length ? <ul className="analytics-findings" aria-label="Findings in priority order">
        {findings.map(row => <li key={`${row.reference}-${row.url}`}>
          <div>
            <div className="analytics-finding-meta">
              <span className={`analytics-priority analytics-priority--${row.priority}`}>{priorityLabels[row.priority]}</span>
              <span className="analytics-finding-ref">{row.reference}</span>
              {row.campus && <span>{row.campus}</span>}
            </div>
            <p className="analytics-finding-message">{row.message}</p>
            <p className="analytics-finding-recommendation"><strong>Recommended:</strong> {row.recommendation}</p>
          </div>
          <a className="analytics-finding-link" href={row.url}>Open record<span className="sr-only"> for {row.reference}{row.campus ? `, ${row.campus}` : ''}</span></a>
        </li>)}
      </ul> : <p className="analytics-empty">No findings match these filters.</p>}
    <section className="analytics-recommendation-basis" aria-labelledby="analytics-recommendation-heading">
      <h2 id="analytics-recommendation-heading">Recommendation basis</h2>
      <dl>
        {priorities.map(({ priority, rows }) => <div key={priority}>
          <dt>{priorityLabels[priority]}</dt><dd>{data.findings == null ? 'Unavailable' : `${value(rows.length)} ${rows.length === 1 ? 'finding' : 'findings'}`}</dd>
        </div>)}
        <div><dt>Source</dt><dd>Recorded report, activity, masterlist and configuration state</dd></div>
      </dl>
      <a href={data.queue_url}>Open Needs Attention queue</a>
    </section>
  </div>;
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
    <MetricGuide data={data} section="overview" />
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
  const [baseline, setBaseline] = useState<Analytics>();
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    const filters = new URLSearchParams({ year, quarter, category });
    if (campus) filters.set('campus_id', campus);
    if (view === 'needs_attention') filters.set('view', view);
    async function loadPeriod(query: URLSearchParams): Promise<Analytics> {
      const response = await fetch(`${root!.dataset.api}?${query}`, {
        signal: controller.signal, credentials: 'same-origin', headers: { Accept: 'application/json' },
      });
      if (response.redirected) throw new Error('Sign in again to see analytics.');
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || 'Analytics could not load.');
      return payload;
    }
    async function load() {
      try {
        const comparisonFilters = new URLSearchParams(filters);
        comparisonFilters.set('year', compareYear);
        comparisonFilters.set('quarter', compareQuarter);
        const currentRequest = loadPeriod(filters);
        const [current, comparison] = await Promise.all([
          currentRequest,
          view === 'comparisons'
            ? (comparisonFilters.toString() === filters.toString() ? currentRequest : loadPeriod(comparisonFilters))
            : undefined,
        ]);
        setData(current);
        setBaseline(comparison);
      } catch (failure) {
        if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : 'Analytics could not load.');
      }
    }
    void load();
    return () => controller.abort();
  }, []);
  if (data && view === 'overview') return <div className="analytics-page"><AnalyticsBoard data={data} /></div>;
  if (view === 'comparisons' || view === 'needs_attention') {
    const isComparison = view === 'comparisons';
    const categoryOptions = [...new Set([...(data?.activity_categories ?? []), ...(category ? [category] : [])])];
    const periods = <><option value="0">Full year</option>{[1, 2, 3, 4].map(q => <option key={q} value={q}>Q{q}</option>)}</>;
    return <div className="analytics-page analytics-comparison">
      {isComparison ? <h1 className="sr-only">Analytics comparisons</h1>
        : <header className="an-head"><div><h1>Reports &amp; analytics</h1>
          <p>Review reporting gaps and follow up with campuses using the records behind each finding.</p></div></header>}
      <nav className="an-tabs" aria-label="Report sections">
        <a href={data?.reports_url ?? '?tab=reports'}>Reports</a>
        <a href={tabUrl('overview')} aria-current="page">Analytics</a>
      </nav>
      <div className="analytics-compare-controls">
        <form className="an-filters" action={location.pathname} aria-label={isComparison ? 'Comparison filters' : 'Needs Attention filters'}>
          <input type="hidden" name="tab" value="analytics" />
          <input type="hidden" name="view" value={view} />
          <label>Year<input type="number" name="year" min="2000" max="9998" defaultValue={year} required /></label>
          <label>Quarter<select name="quarter" defaultValue={quarter}>{periods}</select></label>
          <label>Campus{data?.campuses.length ? <select name="campus_id" defaultValue={campus}>
            <option value="">All campuses</option>
            {data.campuses.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
          </select> : <input readOnly value={data?.campus_name ?? 'Loading…'} />}</label>
          <label>Category<select name="category" defaultValue={category}>
            <option value="">All categories</option>
            {categoryOptions.map(name => <option key={name}>{name}</option>)}
          </select></label>
          {isComparison && <>
            <label>Compare with year<input type="number" name="compare_year" min="2000" max="9998" defaultValue={compareYear} required /></label>
            <label>Compare with quarter<select name="compare_quarter" defaultValue={compareQuarter}>{periods}</select></label>
          </>}
          <button className="analytics-print" type="submit">Apply filters</button>
        </form>
        <nav className="an-segmented" aria-label="Analytics views">
          {Object.entries(tabs).map(([key, label]) => <a key={key} href={tabUrl(key)}
            aria-current={key === view ? 'page' : undefined}>{label}</a>)}
        </nav>
      </div>
      {error && <p role="alert">{error}</p>}
      {!data && !error && <p role="status">{isComparison ? 'Loading comparison…' : 'Loading findings…'}</p>}
      {data && <>
        {isComparison ? baseline && <ComparisonResults current={data} baseline={baseline} /> : <Attention data={data.attention} />}
        <MetricGuide data={data} section={view} />
      </>}
    </div>;
  }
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
    {data && <MetricGuide data={data} section={view} />}
    {data && view === 'brief' && <ExecutiveBrief data={data} />}
  </div>;
}

if (root) createRoot(root).render(<App />);
