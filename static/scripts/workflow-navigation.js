(() => {
  const main = document.getElementById('main-content');
  const bar = document.getElementById('form-jumps');
  if (!main || !bar) return;

  const desktop = matchMedia('(min-width: 1024px)');
  const groups = '.workflow-actions, .dm-evidence-actions, .dm-group-submit, .join-actions, .drr-form-footer, .av-preview-action';
  const buttons = [...bar.querySelectorAll('button')];
  const visible = el => el.getClientRects().length && !el.closest('[hidden], [inert], [aria-hidden="true"]');
  let context;
  let frame;

  function targets() {
    const active = [...main.querySelectorAll(groups)].filter(visible);
    if (!active.length || !main.contains(context)) context = null;
    const group = active.find(el => el.contains(context) || (el.closest('form') && el.closest('form') === context?.closest('form')))
      || (active.length === 1 && active[0]);
    if (!group) return {};

    const scope = group.closest('form') || group;
    const fields = [...scope.querySelectorAll('input, select, textarea')].filter(el =>
      !el.matches(':disabled, [readonly], [type=hidden]') &&
      (el.matches(':invalid') || el.getAttribute('aria-invalid') === 'true') &&
      (visible(el) || (el.closest('details:not([open])') && !el.closest('[hidden], [inert], [aria-hidden="true"]'))));
    const next = fields[fields.indexOf(context) + 1] || fields[0];
    const find = selector => [...group.querySelectorAll(selector)].find(visible);
    const step = find('button.workflow-next:enabled');
    const draft = find('button[name=save_draft]:enabled');
    const action = step || find('button[name=confirm_masterlist]:enabled, button[name=create_quarterly_draft]:enabled, .cr-primary:enabled, button.ml-primary:enabled, button.av-primary:enabled')
      || find('button[type=submit]:enabled:not([name=save_draft], .pc-button--quiet)')
      || find('button[type=submit]:enabled:not([name=save_draft])');
    return { next, action, draft };
  }

  function refresh() {
    frame = null;
    for (const field of errors.keys()) {
      if (!field.isConnected || field.validity.valid) clearError(field);
    }
    const available = desktop.matches ? targets() : {};
    for (const button of buttons) button.hidden = !available[button.dataset.jump];
    bar.hidden = buttons.every(button => button.hidden);
  }

  function schedule() {
    if (!frame) frame = requestAnimationFrame(refresh);
  }

  function reveal(field) {
    for (let node = field.parentElement; node && node !== main; node = node.parentElement) {
      if (node instanceof HTMLDetailsElement) node.open = true;
    }
  }

  function jump(button) {
    const target = targets()[button.dataset.jump];
    if (!target) return;
    reveal(target);
    target.focus({ preventScroll: true });
    if (document.activeElement !== target) return;
    if (!target.classList.contains('workflow-jump-target')) {
      target.classList.add('workflow-jump-target');
      target.addEventListener('blur', () => target.classList.remove('workflow-jump-target'), { once: true });
    }
    target.scrollIntoView({ block: 'center', behavior: 'instant' });
  }

  document.addEventListener('focusin', event => {
    if (!bar.contains(event.target)) {
      context = main.contains(event.target) ? event.target : null;
      schedule();
    }
  });
  let errorId = 0;
  const errors = new Map();
  function clearError(field) {
    const message = errors.get(field);
    if (!message) return;
    message.remove();
    errors.delete(field);
    const ids = (field.getAttribute('aria-describedby') || '').split(' ').filter(id => id !== message.id);
    if (ids.length) field.setAttribute('aria-describedby', ids.join(' '));
    else field.removeAttribute('aria-describedby');
  }

  main.addEventListener('invalid', event => {
    const field = event.target;
    if (!field.form?.querySelector(groups) || field.form.hasAttribute('data-workspace-validation')) return;
    reveal(field);
    if (field.matches('[aria-invalid=true], [type=radio]') || !field.validationMessage) return;
    const message = errors.get(field) || document.createElement('span');
    message.textContent = field.validationMessage;
    if (errors.has(field)) return;
    message.id = 'workflow-error-' + ++errorId;
    message.className = 'workflow-error';
    field.setAttribute('aria-describedby', [field.getAttribute('aria-describedby'), message.id].filter(Boolean).join(' '));
    (field.closest('label') || field).after(message);
    errors.set(field, message);
  }, true);
  main.addEventListener('input', event => clearError(event.target));
  main.addEventListener('reset', event => [...event.target.elements].forEach(clearError));
  for (const button of buttons) button.addEventListener('click', () => jump(button));
  document.addEventListener('keydown', event => {
    if (event.defaultPrevented || event.repeat || event.isComposing || !desktop.matches ||
        !event.altKey || !event.shiftKey || event.ctrlKey || event.metaKey ||
        document.querySelector('dialog[open], [aria-modal="true"]:not([hidden])') ||
        event.target.closest('[contenteditable="true"]')) return;
    const button = buttons.find(el => el.getAttribute('aria-keyshortcuts') === 'Alt+Shift+' + event.key.toUpperCase());
    if (!button || !targets()[button.dataset.jump]) return;
    event.preventDefault();
    jump(button);
  });
  for (const type of ['input', 'change', 'reset', 'toggle']) main.addEventListener(type, schedule, true);
  desktop.addEventListener('change', schedule);
  new MutationObserver(schedule).observe(main, {
    childList: true, subtree: true, attributes: true,
    attributeFilter: ['hidden', 'disabled', 'required', 'open', 'aria-invalid', 'value', 'checked', 'class']
  });
  refresh();
})();
