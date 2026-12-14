(() => {
  document.querySelector('.activity-review [aria-invalid="true"]')?.focus();
  const form = document.querySelector('form[data-check-url]');
  if (!form || !window.fetch) return;
  const button = form.querySelector('button[type=submit]');
  const notice = form.querySelector('[data-join-status]');
  const initial = button.textContent;
  let uncertain = false;

  function show(message) {
    notice.hidden = false;
    notice.textContent = message;
    notice.scrollIntoView({ block: 'center' });
  }

  async function checkRegistration() {
    button.textContent = 'Checking registration…';
    const response = await fetch(form.dataset.checkUrl, { cache: 'no-store' });
    if (!response.ok) throw new Error('Check unavailable');
    const { registrations } = await response.json();
    const saved = registrations.find(row => String(row.event_id) === form.dataset.eventId && row.status !== 'cancelled');
    if (saved) {
      const url = new URL(saved.detail_url, location.origin);
      url.search = location.search;
      location.assign(url);
      return;
    }
    uncertain = false;
    show('No active registration was found. Review the agreements and try again.');
    button.disabled = false;
    button.textContent = initial;
    form.removeAttribute('aria-busy');
  }

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    form.setAttribute('aria-busy', 'true');
    if (!uncertain) {
      button.textContent = 'Joining…';
      try {
        const response = await fetch(form.action, {
          method: 'POST', body: new FormData(form), headers: { 'X-Volunteer-Join': '1' }
        });
        if (response.redirected) {
          location.assign(response.url);
          return;
        }
        if (response.ok) {
          const { destination } = await response.json();
          if (destination) {
            location.assign(destination);
            return;
          }
        }
      } catch {
        // A lost response may still have committed the registration.
      }
      uncertain = true;
    }
    try {
      await checkRegistration();
    } catch {
      show('Unable to check your registration. Check again or open My activities before retrying.');
      button.textContent = 'Check registration';
      button.disabled = false;
      form.removeAttribute('aria-busy');
    }
  });
  window.addEventListener('pageshow', event => {
    if (event.persisted) location.reload();
  });
})();
