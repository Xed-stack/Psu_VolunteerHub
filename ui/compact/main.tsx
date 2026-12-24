import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './compact.css';

type Identity = {
  name: string;
  role: 'coordinator' | 'director' | 'admin';
  campus_name: string | null;
  permissions: string[];
};
type Session = { identity: Identity; sign_in_url?: string };
type Metric = { key: string; label: string; value: number | null; unit: string; note: string };
type Overview = {
  role: string;
  scope: { label: string };
  period: { year: number; quarter: number; label: string };
  metrics: Metric[];
  operations: { activity_count: number | null };
  queue: { title: string; campus: string; evidence: string; url: string }[];
  queue_total: number;
  reporting: { campus: string; status: string; deadline: string }[];
  campuses: { id: number; name: string }[];
  unconfigured: { label: string; value: string; note: string }[];
};
type NavItem = { label: string; href: string; permission?: string };
const root = document.getElementById('compact-root');
const nav: { group: string; items: NavItem[] }[] = [
  { group: 'Main', items: [
    { label: 'Overview', href: '/workspaces/compact-preview' },
    { label: 'Proposals', href: '/workspaces/annual', permission: 'campus_workspaces|university_workspaces' },
    { label: 'Activities', href: '/workspaces/activities', permission: 'campus_workspaces|university_workspaces' },
    { label: 'Reports', href: '/workspaces/reports', permission: 'campus_reports|university_workspaces' },
  ] },
  { group: 'Operations', items: [
    { label: 'Calendar', href: '/workspaces/calendar', permission: 'campus_workspaces|university_workspaces' },
    { label: 'Tasks and reviews', href: '/workspace/follow-up', permission: 'campus_workspaces|university_workspaces' },
  ] },
  { group: 'Administration', items: [
    { label: 'Partners', href: '/workspace/partners', permission: 'campus_workspaces' },
    { label: 'Director administration', href: '/admin_dash', permission: 'administrator' },
  ] },
  { group: 'Support', items: [
    { label: 'Saved Drafts', href: '/workspace/drafts', permission: 'campus_workspaces|university_workspaces' },
    { label: 'How to use the Hub', href: '/help' },
  ] },
];

function allowed(item: NavItem, identity: Identity) {
  return !item.permission || item.permission.split('|').some(value => identity.permissions.includes(value));
}
function initialFilters() {
  const params = new URLSearchParams(location.search);
  const now = new Date();
  const year = Number(params.get('year')) || now.getFullYear();
  const quarter = Number(params.get('quarter')) || Math.ceil((now.getMonth() + 1) / 3);
  return { year, quarter, campus: params.get('campus_id') || '' };
}
function App() {
  const [identity, setIdentity] = useState<Identity | null>(null);
  const [data, setData] = useState<Overview | null>(null);
  const [failure, setFailure] = useState('');
  const [busy, setBusy] = useState(true);
  const [drawer, setDrawer] = useState(false);
  const [mobile, setMobile] = useState(() => matchMedia('(max-width: 719px)').matches);
  const [filters, setFilters] = useState(initialFilters);
  const menu = useRef<HTMLButtonElement>(null);
  const firstNav = useRef<HTMLAnchorElement>(null);
  const sidebar = useRef<HTMLElement>(null);

  useEffect(() => {
    const query = matchMedia('(max-width: 719px)');
    const update = () => { setMobile(query.matches); if (!query.matches) setDrawer(false); };
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      if (!root) return;
      setBusy(true);
      setFailure('');
      try {
        const sessionResponse = await fetch(root.dataset.sessionUrl!, {
          credentials: 'same-origin', headers: { Accept: 'application/json' }, signal: controller.signal,
        });
        if (sessionResponse.status === 401) {
          const body = await sessionResponse.json() as Session;
          location.assign(body.sign_in_url || '/auth/login');
          return;
        }
        if (!sessionResponse.ok) throw new Error('Your session could not be checked.');
        const session = await sessionResponse.json() as Session;
        if (!['director', 'coordinator', 'admin'].includes(session.identity.role)) {
          throw new Error('This workspace is not available for your account.');
        }
        setIdentity(session.identity);
        const query = new URLSearchParams({ year: String(filters.year), quarter: String(filters.quarter) });
        if (filters.campus && session.identity.role !== 'coordinator') query.set('campus_id', filters.campus);
        const response = await fetch(`${root.dataset.overviewUrl}?${query}`, {
          credentials: 'same-origin', headers: { Accept: 'application/json' }, signal: controller.signal,
        });
        const body = await response.json();
        if (!response.ok) throw new Error(body.error || 'Overview could not be loaded.');
        setData(body as Overview);
      } catch (error) {
        if (!controller.signal.aborted) setFailure(error instanceof Error ? error.message : 'Overview could not be loaded.');
      } finally {
        if (!controller.signal.aborted) setBusy(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [filters.year, filters.quarter, filters.campus]);

  useEffect(() => {
    if (drawer) firstNav.current?.focus();
  }, [drawer]);

  function apply(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const next = {
      year: Number(fields.get('year')),
      quarter: Number(fields.get('quarter')),
      campus: String(fields.get('campus_id') || ''),
    };
    const url = new URL(location.href);
    url.searchParams.set('year', String(next.year));
    url.searchParams.set('quarter', String(next.quarter));
    if (next.campus) url.searchParams.set('campus_id', next.campus);
    else url.searchParams.delete('campus_id');
    history.replaceState(null, '', url);
    setFilters(next);
  }

  function closeDrawer() {
    setDrawer(false);
    requestAnimationFrame(() => menu.current?.focus());
  }

  return <div className="compact-app">
    <a className="compact-skip" href="#compact-main">Skip to main content</a>
    {drawer && <button className="compact-scrim" type="button" aria-label="Close navigation"
      onClick={closeDrawer} />}
    <aside className={`compact-sidebar${drawer ? ' is-open' : ''}`} id="compact-sidebar" ref={sidebar}
      aria-label="Staff navigation" role={mobile && drawer ? 'dialog' : undefined}
      aria-modal={mobile && drawer ? true : undefined} inert={mobile && !drawer}
      onKeyDown={event => {
        if (!mobile || !drawer) return;
        if (event.key === 'Escape') { closeDrawer(); return; }
        if (event.key !== 'Tab') return;
        const items = Array.from(sidebar.current?.querySelectorAll<HTMLElement>('a, button') || []);
        const first = items[0], last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }}>
      <div className="compact-brand"><img src="/static/assets/PSU-logo.png" alt="" width="40" height="40" />
        <div><strong>Volunteer Hub</strong><small>{identity?.campus_name || 'University-wide'} · {identity?.role || 'Staff'}</small></div>
        <button type="button" className="compact-close" onClick={closeDrawer} aria-label="Close navigation">×</button>
      </div>
      <nav>{identity && nav.map(group => {
        const items = group.items.filter(item => allowed(item, identity));
        return items.length ? <div key={group.group} className="compact-nav-group">
          <p>{group.group}</p>{items.map((item, index) => <a key={item.label} href={item.href}
            ref={group.group === 'Main' && index === 0 ? firstNav : undefined}
            aria-current={item.label === 'Overview' ? 'page' : undefined}>{item.label}</a>)}
        </div> : null;
      })}</nav>
      <div className="compact-identity"><span className="compact-avatar" aria-hidden="true">{identity?.name?.slice(0, 1) || 'P'}</span>
        <div><strong>{identity?.name || 'Staff'}</strong><small>{identity?.role === 'coordinator' ? 'Extension Coordinator' : identity?.role === 'director' ? 'Extension Director' : 'Staff'}</small></div>
      </div>
    </aside>
    <div className="compact-main-col" inert={mobile && drawer}>
      <header className="compact-mobilebar"><button type="button" ref={menu} aria-expanded={drawer}
        aria-controls="compact-sidebar" onClick={() => setDrawer(!drawer)}>☰ <span>Menu</span></button>
        <strong>PSU Volunteer Hub</strong><span>{identity?.role || ''}</span></header>
      <main id="compact-main" tabIndex={-1} className="compact-workspace" aria-busy={busy}>
        <header className="compact-page-head"><div><p className="compact-eyebrow">{data?.scope.label || 'Staff workspace'} · {data?.period.label || ''}</p>
          <h1>{identity?.role === 'director' ? 'Director overview' : identity?.role === 'admin' ? 'Administration overview' : 'Coordinator overview'}</h1>
          <p>Reporting progress and work that needs your attention.</p></div>
          <form onSubmit={apply} aria-label="Reporting filters" autoComplete="off">
            <label>Year<input name="year" type="number" min="2000" max="9998" defaultValue={filters.year} autoComplete="off" required /></label>
            <label>Quarter<select name="quarter" defaultValue={filters.quarter}>{[1, 2, 3, 4].map(q => <option key={q} value={q}>Q{q}</option>)}</select></label>
            {identity?.role !== 'coordinator' && data && <label>Campus<select name="campus_id" defaultValue={filters.campus}>
              <option value="">All campuses</option>{data.campuses.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>}
            <button type="submit">Apply</button>
          </form>
        </header>
        <p role="status" aria-live="polite" className="compact-status">{busy ? 'Loading overview…' : failure}</p>
        {failure && <button type="button" onClick={() => location.reload()}>Try again</button>}
        {data && !failure && <>
          <section className="compact-panel" aria-labelledby="summary-heading"><div className="compact-panel-head"><div><p className="compact-eyebrow">{data.period.label}</p><h2 id="summary-heading">{identity?.role === 'coordinator' ? 'Campus Summary' : 'University Summary'}</h2></div>
            <span>{data.operations.activity_count ?? 'Not recorded'} activities in scope</span></div>
            <div className="compact-metrics">{data.metrics.map(metric => <article key={metric.key}><p>{metric.label}</p><strong>{metric.value === null ? 'Not recorded' : metric.value.toLocaleString()}</strong><small>{metric.note}</small></article>)}</div>
            {data.unconfigured.map(item => <p className="compact-note" key={item.label}><strong>{item.label}: </strong>{item.value}. {item.note}</p>)}
          </section>
          <div className="compact-columns"><section className="compact-panel" aria-labelledby="queue-heading"><div className="compact-panel-head"><div><p className="compact-eyebrow">Next actions</p><h2 id="queue-heading">Tasks and reviews</h2></div><span>{data.queue_total} items</span></div>
            {data.queue.length ? <ul className="compact-list">{data.queue.map((row, index) => <li key={`${row.url}-${index}`}><div><strong>{row.title}</strong><small>{row.campus} · {row.evidence}</small></div><a href={row.url}>Review</a></li>)}</ul> : <p className="compact-note">No items need attention in this period.</p>}</section>
            {identity?.role !== 'coordinator' && <section className="compact-panel" aria-labelledby="reporting-heading"><div className="compact-panel-head"><div><p className="compact-eyebrow">{data.period.label}</p><h2 id="reporting-heading">Campus reporting</h2></div></div>
              <div className="compact-table-wrap" role="region" aria-label="Campus reporting coverage" tabIndex={0}><table><thead><tr><th scope="col">Campus</th><th scope="col">Status</th><th scope="col">Deadline</th></tr></thead><tbody>{data.reporting.map(row => <tr key={row.campus}><th scope="row">{row.campus}</th><td>{row.status}</td><td>{row.deadline}</td></tr>)}</tbody></table></div>
              <p className="compact-note">Campus-private drafts are excluded.</p></section>}
          </div>
        </>}
      </main>
      <footer className="compact-footer">PSU Volunteer Hub · Pangasinan State University</footer>
    </div>
  </div>;
}

if (root) createRoot(root).render(<App />);
