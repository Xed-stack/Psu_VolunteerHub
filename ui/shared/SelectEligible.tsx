export function SelectEligible({ids, selected, change, label, className, disabled}: {
  ids: number[]; selected: number[]; change: (ids: number[]) => void;
  label: string; className: string; disabled?: boolean;
}) {
  if (ids.length < 2) return null;
  const eligible = new Set(ids);
  const count = selected.filter(id => eligible.has(id)).length;
  const all = count === eligible.size;
  return <div>
    <button type="button" className={className} disabled={disabled} onClick={() =>
      change(all ? selected.filter(id => !eligible.has(id)) : [...new Set([...selected, ...ids])])}>
      {all ? 'Clear' : 'Select all'} {label}
    </button>{' '}
    <span role="status">{count} of {eligible.size} selected</span>
  </div>;
}
