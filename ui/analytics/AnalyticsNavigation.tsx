import { ReportSections } from '../shared/ReportSections';

const views = [['overview', 'Overview'], ['comparisons', 'Comparisons'], ['needs_attention', 'Needs Attention'], ['brief', 'Executive Brief']];

export function AnalyticsNavigation({ reportsUrl, view, destination }: {
  reportsUrl?: string; view: string; destination: (view: string) => string;
}) {
  const links = document.getElementById('analytics-root')?.dataset;
  return <div className="analytics-navigation">
    <ReportSections className="an-tabs" current="analytics" reportsUrl={reportsUrl ?? links?.reportsUrl ?? '?tab=reports'}
      analyticsUrl={destination('overview')} consolidationUrl={links?.consolidationUrl}
      templatesUrl={links?.templatesUrl} />
    <nav className="an-segmented" aria-label="Analytics views">{views.map(([key, label]) =>
      <a key={key} href={destination(key)} aria-current={view === key ? 'page' : undefined}>{label}</a>)}</nav>
  </div>;
}
