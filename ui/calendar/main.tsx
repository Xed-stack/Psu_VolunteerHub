import React, { useEffect, useState } from 'react';
import { useInlineNavigation } from '../shared/useInlineNavigation';
import { createRoot } from 'react-dom/client';
import './calendar.css';

type EventRow = { id: number; title: string; date: string | null; end_date: string | null;
  status: string; category: string | null; location: string | null; campus: string; detail_url: string;
  sdgs: Array<{ number: number; name: string }> };
type CalendarData = { role: string; scope: { campus_id: number | null; campus_name: string };
  year: number; month: number; month_label: string; month_short: string; weekdays: string[];
  weeks: number[][]; days: Record<string, EventRow[]>; selected_day: number | null;
  selected_label: string; selected_events: EventRow[]; today_day: number | null; total: number;
  event_days: number; categories: string[]; campuses: Array<{ id: number; name: string }>;
  category: string; campus_filter: number | null; previous_url: string | null; next_url: string | null;
  today_url: string;
  drafts: Array<{ id: number; reference: string; title: string; date: string | null;
    campus: string; unit: string; can_resume: boolean; resume_url: string | null }> };
type Failure = { message: string; signIn?: string };
const root = document.getElementById('calendar-root');

function urlState() {
  const params = new URL(location.href).searchParams;
  return { year: params.get('year') || root?.dataset.defaultYear || String(new Date().getFullYear()),
    month: params.get('month') || root?.dataset.defaultMonth || String(new Date().getMonth() + 1),
    day: params.get('day') || '', category: params.get('category') || '', campus: params.get('campus_id') || '',
    status: params.get('status') || '' };
}

function CalendarBoard({ data, filters, selectedDayUrl }: {
  data: CalendarData; filters: ReturnType<typeof urlState>;
  selectedDayUrl: (day: number) => string;
}) {
  const role = data.role || root?.dataset.role || '';
  const status = filters.status || '';
  const matches = (item: EventRow) => !status || item.status.toLowerCase().includes(status.toLowerCase());
  const statuses = Array.from(new Set(Object.values(data.days).flat().map(item => item.status)));
  const statusLabel = (value: string) => ({ approved: 'Published', cancelled: 'Cancelled', draft: 'Draft' }[value] || value);
  const monthNames = Array.from({ length: 12 }, (_, index) =>
    new Intl.DateTimeFormat(undefined, { month: 'long' }).format(new Date(2020, index, 1)));
  const selectedEvents = (data.selected_events || []).filter(matches);
  return <div className="cy-board">
    <header className="cy-head">
      <div><p className="cy-eyebrow">
        <span>{data.scope.campus_name || 'All campuses'} · {role === 'coordinator' ? 'Coordinator' : 'Director'} · {data.month_label}</span></p>
        <h1>Calendar</h1>
        <p>All schedules use Philippine Time (PHT). Click any date to inspect activities without crowding cells.</p></div>
      <a className="cy-primary" href={`/workspaces/activities?year=${data.year}&view=react`}>+ Prepare activity</a>
    </header>
    <section className="cy-card" aria-labelledby="cy-month-title">
      <div className="cy-month-head"><div><h2 id="cy-month-title">{data.month_label} (PHT)</h2>
        <p>Previous, Today and Next preserve the selected filters.</p></div>
        <nav className="cy-nav" aria-label="Calendar month navigation">
          {data.previous_url ? <a href={data.previous_url}>‹ Previous month</a> : <span aria-disabled="true">‹ Previous month</span>}
          <a href={data.today_url}>Today</a>
          {data.next_url ? <a href={data.next_url}>Next month ›</a> : <span aria-disabled="true">Next month ›</span>}
        </nav>
      </div>
      <form className="cy-filters" method="get" aria-label="Calendar filters">
        <input type="hidden" name="tab" value="calendar" />
        <label>Month<select name="month" defaultValue={data.month}>{monthNames.map((name, index) =>
          <option key={name} value={index + 1}>{name} {data.year}</option>)}</select></label>
        {(role === 'director' || role === 'admin') ? <label>Campus<select name="campus_id" defaultValue={filters.campus}>
          <option value="">All Campuses ({data.campuses.length})</option>
          {data.campuses.map(campus => <option key={campus.id} value={campus.id}>{campus.name}</option>)}
        </select></label> : <div className="cy-fixed"><span>Campus</span><strong>{data.scope.campus_name || 'Assigned campus'}</strong></div>}
        <label>Category<select name="category" defaultValue={filters.category}>
          <option value="">All Categories</option>{data.categories.map(category => <option key={category} value={category}>{category}</option>)}
        </select></label>
        <label>Status<select name="status" defaultValue={status}>
          <option value="">All Statuses</option>
          {Array.from(new Set(['approved', 'cancelled', 'draft', ...statuses])).map(item =>
            <option key={item} value={item}>{{ approved: 'Published', cancelled: 'Cancelled', draft: 'Unpublished draft' }[item] || item}</option>)}
        </select></label>
        <button className="cy-button" type="submit">Apply filters</button>
      </form>
      <table className="cy-grid">
        <caption className="cy-sr-only">{data.month_label} activity dates</caption>
        <thead><tr>{(data.weekdays || []).map(day => <th key={day} scope="col">{day}</th>)}</tr></thead>
        <tbody>{(data.weeks || []).map((week, weekIndex) => <tr key={weekIndex}>
          {week.map((day, dayIndex) => {
            const events = day ? (data.days[String(day)] || []).filter(matches) : [];
            return <td key={dayIndex} className={`cy-day${day === 0 ? ' cy-day--outside' : ''}${day === data.selected_day ? ' cy-day--selected' : ''}`}>
              {day > 0 ? <><a className="cy-day-number" href={selectedDayUrl(day)}>{day}</a>
                <ul>{events.slice(0, 3).map(item => <li key={item.id}>
                  <a className="cy-chip" href={item.detail_url} title={item.title}>{item.title.split(' ')[0]}</a>
                </li>)}</ul>
                {events.length > 3 && <a className="cy-more" href={selectedDayUrl(day)}>+{events.length - 3} more</a>}
              </> : <span aria-hidden="true">&nbsp;</span>}
            </td>;
          })}
        </tr>)}</tbody>
      </table>
    </section>
    {data.selected_day && <section className="cy-card cy-selected" aria-labelledby="cy-selected-title">
      <h2 id="cy-selected-title">Selected Day Detail — {data.selected_label}</h2>
      <div className="cy-table-wrap" tabIndex={0} role="region" aria-label="Selected day activities">
        <table><thead><tr><th scope="col">Activity</th><th scope="col">Campus</th><th scope="col">Time (PHT)</th>
          <th scope="col">Category</th><th scope="col">Status</th><th scope="col">Action</th></tr></thead>
          <tbody>{selectedEvents.length ? selectedEvents.map(item => <tr key={item.id}>
            <th scope="row">{item.title}</th><td>{item.campus}</td>
            <td>{item.date ? formatTime(item.date) : 'Not recorded'}{item.end_date ? `–${formatTime(item.end_date)}` : ''}</td>
            <td>{item.category || 'Not categorized'}</td>
            <td><span className={`cy-badge cy-badge--${item.status === 'approved' ? 'success' : item.status === 'cancelled' ? 'danger' : 'neutral'}`}>{statusLabel(item.status)}</span></td>
            <td><a className="cy-action" href={item.detail_url}>Open</a></td>
          </tr>) : <tr><td colSpan={6}>No activities are scheduled on this day.</td></tr>}</tbody></table>
      </div>
      <p className="cy-note">All times Philippine Time (PHT / UTC+8). Simultaneous activities are shown independently, not as conflicts.</p>
    </section>}
    <section className="cy-card cy-drafts" aria-labelledby="cy-drafts-title">
      <div className="cy-drafts-head"><div><h2 id="cy-drafts-title">Unpublished Drafts (Separated From Published Calendar)</h2>
        <p>Drafts are not visible on the public or staff published schedule.</p></div>
        <span className="cy-count">{data.drafts.length} draft{data.drafts.length === 1 ? '' : 's'}</span></div>
      <div className="cy-table-wrap" tabIndex={0} role="region" aria-label="Unpublished drafts">
        <table><thead><tr><th scope="col">Draft</th><th scope="col">Proposed</th><th scope="col">Unit</th><th scope="col">Action</th></tr></thead>
          <tbody>{data.drafts.length ? data.drafts.map(draft => <tr key={draft.id}>
            <th scope="row"><span className="cy-mono">{draft.reference}</span>
              <span className="cy-draft-title">{draft.title}</span></th>
            <td>{formatProposed(draft.date)}</td><td>{draft.unit}</td>
            <td>{draft.can_resume && draft.resume_url
              ? <a className="cy-action" href={draft.resume_url}>Resume draft</a>
              : <span className="cy-count">Not available to Director</span>}</td>
          </tr>) : <tr><td colSpan={4}>No unpublished drafts are available in this workspace. <a href="/workspace/drafts">Open saved drafts</a></td></tr>}</tbody></table>
      </div>
    </section>
  </div>;
}

function CalendarApp() {
  const filters = urlState();
  const [data, setData] = useState<CalendarData | null>(null);
  const inlineNavigation = useInlineNavigation(root, ['day'], data);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState(true);
  useEffect(() => {
    if (!root) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]);
    async function load() {
      setBusy(true); setFailure(null);
      try {
        const sessionResponse = await fetch(root!.dataset.sessionUrl!, { credentials: 'same-origin', signal,
          redirect: 'error', headers: { Accept: 'application/json' } });
        const session = await sessionResponse.json().catch(() => ({}));
        if (!sessionResponse.ok) throw { message: 'Your session ended. Sign in again to continue.', signIn: session.sign_in_url };
        const query = new URLSearchParams({ year: filters.year, month: filters.month });
        if (filters.day) query.set('day', filters.day);
        if (filters.category) query.set('category', filters.category);
        if (filters.campus) query.set('campus_id', filters.campus);
        const response = await fetch(`${root!.dataset.apiUrl}?${query}`, { credentials: 'same-origin', signal,
          redirect: 'error', headers: { Accept: 'application/json', 'X-CSRFToken': session.csrf_token } });
        const body = await response.json().catch(() => ({}));
        if (!response.ok) throw { message: body.error || 'Calendar could not be loaded.', signIn: body.sign_in_url };
        setData(body as CalendarData);
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof DOMException && error.name === 'TimeoutError') setFailure({ message: 'Request took too long. Check connection and try again.' });
        else if (typeof error === 'object' && error && 'message' in error) setFailure(error as Failure);
        else setFailure({ message: 'Calendar could not be loaded. Check connection and try again.' });
      } finally { if (!controller.signal.aborted) setBusy(false); }
    }
    void load(); return () => controller.abort();
  }, [filters.year, filters.month, filters.day, filters.category, filters.campus]);

  useEffect(() => {
    if (!inlineNavigation && data?.selected_day && window.location.hash === '#calendar-selected-title') {
      document.getElementById('calendar-selected-title')?.focus();
    }
  }, [data, inlineNavigation]);

  function calendarUrl(changes: Record<string, string>) {
    const next = new URL(window.location.href);
    for (const [key, value] of Object.entries(changes)) value ? next.searchParams.set(key, value) : next.searchParams.delete(key);
    return next.toString();
  }

  function selectedDayUrl(day: number) {
    const next = new URL(calendarUrl({ year: String(data?.year), month: String(data?.month), day: String(day) }));
    next.hash = 'calendar-selected-title';
    return next.toString();
  }

  function applyFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); const values = new FormData(event.currentTarget);
    const next = new URL(window.location.href);
    next.searchParams.set('year', String(values.get('year')));
    next.searchParams.set('month', String(values.get('month')));
    next.searchParams.set('category', String(values.get('category') || ''));
    const campus = String(values.get('campus_id') || '');
    campus ? next.searchParams.set('campus_id', campus) : next.searchParams.delete('campus_id');
    const status = String(values.get('status') || '');
    status ? next.searchParams.set('status', status) : next.searchParams.delete('status');
    next.searchParams.delete('day');
    next.hash = '';
    window.location.assign(next.toString());
  }

  if (failure) return <section className="calendar-error" role="alert"><h1>Calendar unavailable</h1><p>{failure.message}</p>
    {failure.signIn && <a className="calendar-button" href={failure.signIn}>Sign in again</a>}
    <button className="calendar-button calendar-button--quiet" onClick={() => location.reload()}>Try again</button></section>;

  const role = data?.role || root?.dataset.role || '';
  const years = Array.from({ length: 9 }, (_, index) => Number(filters.year) - 4 + index).filter(year => year >= 1 && year <= 9999);
  if (data) return <div className="calendar-page" aria-busy={busy}>
    <CalendarBoard data={data} filters={filters} selectedDayUrl={selectedDayUrl} />
  </div>;
  return <div className="calendar-page" aria-busy={busy}>
    <p className="calendar-live" role="status" aria-live="polite">{busy ? 'Loading calendar…' : `${data?.total || 0} activities across ${data?.event_days || 0} days in ${data?.month_label}.`}</p>
    <header className="calendar-header"><div><p className="calendar-kicker">{data?.scope.campus_name || (role === 'coordinator' ? 'Assigned campus' : 'All campuses')} · Activity schedule</p>
      <h1>Calendar</h1><p>Browse activity dates and open existing activity records.</p></div>
      <nav className="calendar-month-nav" aria-label="Calendar month navigation">
        {data?.previous_url ? <a href={data.previous_url} aria-label="Previous month">← Previous</a> : <span aria-disabled="true">← Previous</span>}
        <a href={data?.today_url || '#'}>Today</a>
        {data?.next_url ? <a href={data.next_url} aria-label="Next month">Next →</a> : <span aria-disabled="true">Next →</span>}
      </nav>
    </header>
    <form className="calendar-filters" onSubmit={applyFilters} aria-label="Calendar filters">
      <label>Month<select name="month" defaultValue={filters.month}>{Array.from({ length: 12 }, (_, i) => <option key={i + 1} value={i + 1}>{new Intl.DateTimeFormat(undefined, { month: 'long' }).format(new Date(2020, i, 1))}</option>)}</select></label>
      <label>Year<select name="year" defaultValue={filters.year}>{years.map(year => <option key={year} value={year}>{year}</option>)}</select></label>
      {(role === 'director' || role === 'admin') && <label>Campus<select name="campus_id" defaultValue={filters.campus}>
        <option value="">All campuses</option>{data?.campuses.map(campus => <option key={campus.id} value={campus.id}>{campus.name}</option>)}</select></label>}
      {role === 'coordinator' && <div className="calendar-fixed-scope"><span>Campus scope</span><strong>{data?.scope.campus_name || 'Assigned campus'}</strong></div>}
      <label>Category<select name="category" defaultValue={filters.category}><option value="">All categories</option>
        {data?.categories.map(category => <option key={category} value={category}>{category}</option>)}</select></label>
      <button className="calendar-button">Apply filters</button>
    </form>

    <section className="calendar-grid-panel" aria-labelledby="calendar-month-title">
      <div className="calendar-grid-heading"><div><p className="calendar-kicker">{data?.month_short}</p><h2 id="calendar-month-title">{data?.month_label || 'Calendar month'}</h2></div>
        <p>{data?.total || 0} schedules · {data?.event_days || 0} days</p></div>
      <table className="calendar-month-grid"><caption className="calendar-sr-only">{data?.month_label || 'Selected month'} activity dates</caption>
        <thead><tr>{(data?.weekdays || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']).map(day => <th scope="col" key={day}>{day}</th>)}</tr></thead>
        <tbody>{(data?.weeks || []).map((week, weekIndex) => <tr key={`${data?.year}-${data?.month}-${weekIndex}`}>
          {week.map((day, dayIndex) => {
            const events = day ? data?.days[String(day)] || [] : [];
            return <td className={`calendar-day${day === 0 ? ' calendar-day--outside' : ''}${day && day === data?.selected_day ? ' calendar-day--selected' : ''}`} key={`${weekIndex}-${dayIndex}`}>
              {day > 0 ? <><div className="calendar-day-head"><a className="calendar-day-number" href={selectedDayUrl(day)}
                aria-current={data?.selected_day === day ? 'date' : undefined}
                aria-label={`Show activities for ${new Intl.DateTimeFormat(undefined, { weekday: 'long' }).format(new Date(Number(data?.year), Number(data?.month) - 1, day))}, ${data?.month_label} ${day}, ${data?.year}`}>{day}</a>{day === data?.today_day && <span className="calendar-today-mark">Today</span>}</div>
                <ul>{events.slice(0, 3).map(item => <li key={item.id}><a className={`calendar-event${item.status === 'cancelled' ? ' calendar-event--cancelled' : ''}`} href={item.detail_url} title={item.title}>
                  <span>{item.title}</span><small>{item.date ? formatTime(item.date) : 'Time not recorded'}{item.campus ? ` · ${item.campus}` : ''}</small></a></li>)}</ul>
                {events.length > 3 && <a className="calendar-more" href={selectedDayUrl(day)}>+{events.length - 3} more</a>}
                {events.length === 0 && <span className="calendar-empty-day">No activities</span>}
              </> : <span aria-hidden="true">&nbsp;</span>}
            </td>;
          })}
        </tr>)}</tbody>
      </table>
    </section>

    {data?.selected_day && <section className="calendar-selected" aria-labelledby="calendar-selected-title">
      <header><div><p className="calendar-kicker">Selected day · {data.selected_events.length} activities</p>
        <h2 id="calendar-selected-title" tabIndex={-1}>{data.selected_label}</h2></div></header>
      {data.selected_events.length ? <ul className="calendar-selected-list">{data.selected_events.map(item => <li key={item.id}>
        <article><div className="calendar-selected-top"><span>{item.campus}</span><span className={`calendar-status${item.status === 'cancelled' ? ' calendar-status--cancelled' : ''}`}>{item.status}</span></div>
          <h3>{item.title}</h3><dl><div><dt>Time</dt><dd>{item.date ? formatTime(item.date) : 'Not recorded'}{item.end_date ? ` – ${formatTime(item.end_date)}` : ''}</dd></div>
            <div><dt>Category</dt><dd>{item.category || 'Not categorized'}</dd></div>{item.location && <div><dt>Location</dt><dd>{item.location}</dd></div>}</dl>
          {item.sdgs.length > 0 && <p className="calendar-sdgs">{item.sdgs.map(goal => `SDG ${goal.number}: ${goal.name}`).join(' · ')}</p>}
          <a className="calendar-button" href={item.detail_url}>Open activity record</a>
        </article>
      </li>)}</ul> : <p className="calendar-empty-selected">No activities are scheduled on this day.</p>}
    </section>}
  </div>;
}

function formatTime(value: string) {
  return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date(value));
}

function formatProposed(value: string | null) {
  if (!value) return 'Not recorded';
  const stamp = new Date(value);
  if (Number.isNaN(stamp.getTime())) return 'Not recorded';
  const day = new Intl.DateTimeFormat('en-PH', { day: '2-digit', month: 'short', year: 'numeric' }).format(stamp);
  const time = new Intl.DateTimeFormat('en-PH', { hour: '2-digit', minute: '2-digit', hour12: false }).format(stamp);
  return `${day}, ${time} PHT`;
}

if (root) createRoot(root).render(<CalendarApp />);
