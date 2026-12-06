import { useEffect, useId, useRef } from 'react';

export function ReviewNavigationGuard({ record, selector = '.pc-submissions-refined .cd-review form[data-inline-dirty="true"]', heading = 'Unsaved findings or decision notes', description = 'Leaving this proposal will discard your unsaved review changes.' }: {
  record?: number; selector?: string; heading?: string; description?: string;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const pending = useRef<(() => void) | undefined>(undefined);
  const title = useId();
  useEffect(() => {
    let currentUrl = location.href;
    const dirty = () => !!document.querySelector(selector);
    const ask = (navigate: () => void) => {
      pending.current = navigate;
      if (!dialog.current?.open) dialog.current?.showModal();
    };
    function click(event: MouseEvent) {
      if (!dirty() || event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const link = (event.target as Element).closest<HTMLAnchorElement>('a[href]');
      if (!link || link.download || link.hasAttribute('download') || (link.target && link.target !== '_self') || link.href === location.href) return;
      event.preventDefault();
      event.stopPropagation();
      ask(() => link.click());
    }
    function unload(event: BeforeUnloadEvent) {
      if (dirty()) { event.preventDefault(); event.returnValue = ''; }
    }
    function pop(event: PopStateEvent) {
      if (!dirty()) { currentUrl = location.href; return; }
      const destination = location.href;
      event.stopImmediatePropagation();
      history.pushState(null, '', currentUrl);
      ask(() => location.assign(destination));
    }
    document.addEventListener('click', click, true);
    window.addEventListener('beforeunload', unload);
    window.addEventListener('popstate', pop, true);
    return () => {
      document.removeEventListener('click', click, true);
      window.removeEventListener('beforeunload', unload);
      window.removeEventListener('popstate', pop, true);
    };
  }, [record, selector]);
  return <dialog className="cd-unsaved-dialog" ref={dialog} aria-labelledby={title}>
    <h1 id={title}>{heading}</h1>
    <p>{description}</p>
    <form method="dialog" className="pc-actions">
      <button type="button" className="pc-button" autoFocus onClick={() => dialog.current?.close()}>Keep editing</button>
      <button type="button" className="pc-button pc-button--quiet" onClick={() => {
        document.querySelectorAll(selector).forEach(form => form.removeAttribute('data-inline-dirty'));
        dialog.current?.close();
        pending.current?.();
        pending.current = undefined;
      }}>Discard changes</button>
    </form>
  </dialog>;
}
