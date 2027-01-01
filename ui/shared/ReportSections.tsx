type ReportSectionsProps = {
  className: string;
  current: 'reports' | 'analytics' | 'consolidation';
  reportsUrl: string;
  analyticsUrl: string;
  consolidationUrl?: string;
  templatesUrl?: string | null;
  onLeaveReports?: () => void;
};

export function ReportSections({
  className, current, reportsUrl, analyticsUrl, consolidationUrl, templatesUrl, onLeaveReports,
}: ReportSectionsProps) {
  return <nav className={className} aria-label="Report sections">
    <a href={reportsUrl} aria-current={current === 'reports' ? 'page' : undefined}>Reports</a>
    <a href={analyticsUrl} aria-current={current === 'analytics' ? 'page' : undefined} onClick={onLeaveReports}>Analytics</a>
    {consolidationUrl && <a href={consolidationUrl} aria-current={current === 'consolidation' ? 'page' : undefined} onClick={onLeaveReports}>Consolidation</a>}
    {templatesUrl && <a href={templatesUrl} onClick={onLeaveReports}>Forms</a>}
  </nav>;
}
