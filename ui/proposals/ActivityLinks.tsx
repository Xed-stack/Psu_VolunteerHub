export type ActivityActions = {
  activities?: { url: string; title: string; reference: string; label: string; status: string }[];
  compose_url?: string;
};

export function ActivityLinks({ source, reference }: { source: ActivityActions; reference?: string }) {
  const activities = source.activities ?? [];
  return <>
    {activities.map(activity => <a key={activity.url} href={activity.url}
      className={activity.status === 'draft' ? 'pc-button' : 'pc-button pc-button--quiet'}>
      {activity.label} · {activity.title} ({activity.reference})
    </a>)}
    {source.compose_url && <a className="pc-button" href={source.compose_url}>
      {activities.length ? 'Prepare another activity' : 'Prepare activity'}{reference && ' / ' + reference}
    </a>}
  </>;
}
