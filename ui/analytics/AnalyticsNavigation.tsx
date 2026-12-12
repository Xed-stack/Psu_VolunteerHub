const views = [['overview', 'Overview'], ['comparisons', 'Comparisons'], ['needs_attention', 'Needs Attention'], ['brief', 'Executive Brief']];

export function AnalyticsNavigation({ reportsUrl, view, destination }: {
  reportsUrl: string; view: string; destination: (view: string) => string;
}) {
  return <div className="analytics-navigation">
    <nav className="an-tabs" aria-label="Report sections"><a href={reportsUrl}>Reports</a><a href={destination('overview')} aria-current="page">Analytics</a></nav>
    <nav className="an-segmented" aria-label="Analytics views">{views.map(([key, label]) =>
      <a key={key} href={destination(key)} aria-current={view === key ? 'page' : undefined}>{label}</a>)}</nav>
  </div>;
}
