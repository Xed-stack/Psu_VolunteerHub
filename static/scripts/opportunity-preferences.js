(() => {
  const form = document.querySelector('.discovery-search[data-preference-user]');
  if (!form) return;
  const label = form.querySelector('[data-save-preferences]');
  const remember = label.querySelector('input');
  const key = 'opportunity-filters:' + form.dataset.preferenceUser;
  const schedule = form.querySelector('.schedule-filter');

  function syncScheduleLink() {
    const url = new URL(schedule.href);
    const values = new FormData(form);
    for (const name of ['search', 'campus', 'campus_mode', 'category']) {
      url.searchParams.delete(name);
      for (const value of values.getAll(name)) {
        if (value && !(name === 'campus_mode' && !values.has('campus'))) url.searchParams.append(name, value);
      }
    }
    schedule.href = url.href;
  }
  form.addEventListener('input', syncScheduleLink);
  form.addEventListener('change', syncScheduleLink);

  function filters(params) {
    const result = new URLSearchParams();
    for (const campus of params.getAll('campus')) result.append('campus', campus);
    if (result.has('campus')) result.set('campus_mode', params.get('campus_mode') === 'exclude' ? 'exclude' : 'include');
    if (params.get('category')) result.set('category', params.get('category'));
    return result.toString();
  }

  function save(value) {
    try {
      if (value) sessionStorage.setItem(key, value);
      else sessionStorage.removeItem(key);
    } catch {
      label.hidden = true;
    }
  }

  try {
    const saved = filters(new URLSearchParams(sessionStorage.getItem(key) || ''));
    if (saved && !location.search && !location.hash) {
      location.replace(location.pathname + '?' + saved);
      return;
    }
    remember.checked = !!saved;
    label.hidden = false;
  } catch {
    return;
  }
  const savePreferences = () => save(remember.checked ? filters(new FormData(form)) : '');
  form.addEventListener('submit', savePreferences);
  schedule.addEventListener('click', savePreferences);
  document.querySelectorAll('.discovery-search .filter-actions a, .opportunities-page .filter-clear, .opportunities-page .empty-state a').forEach(link => {
    if (link.pathname === location.pathname) link.addEventListener('click', () => save(''));
  });
  document.querySelectorAll('.opportunities-page .filter-chip').forEach(link => {
    link.addEventListener('click', () => {
      if (remember.checked) save(filters(new URL(link.href).searchParams));
    });
  });
})();
