import { useEffect, useId, useRef } from 'react';
import { writeTabDraft } from '../shared/tabDraft';

export function ActivityNavigationGuard({ record }: { record: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const pending = useRef<(() => void) | null>(null);
  const id = useId();
  useEffect(() => {
    let current = location.href;
    const forms = () => document.querySelectorAll<HTMLFormElement>('.ac-refined form[data-inline-dirty="true"]');
    const ask = (fn: () => void) => { pending.current = fn; if (!dialog.current?.open) dialog.current?.showModal(); };
    function dirty(event: Event) {
      const form = (event.target as Element).closest<HTMLFormElement>('.ac-refined form');
      if (form?.method.toLowerCase() === 'post' && form.dataset.managedDirty !== 'true') form.dataset.inlineDirty = 'true';
    }
    function navigate(event: Event) {
      if (!forms().length) return;
      event.preventDefault(); ask((event as CustomEvent<() => void>).detail);
    }
    function click(event: MouseEvent) {
      if (!forms().length || event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const link = (event.target as Element).closest<HTMLAnchorElement>('a[href]');
      if (!link || link.hasAttribute('download') || (link.target && link.target !== '_self') || link.href === location.href) return;
      event.preventDefault(); event.stopPropagation(); ask(() => link.click());
    }
    function unload(event: BeforeUnloadEvent) { if (forms().length) { event.preventDefault(); event.returnValue = ''; } }
    function submit(event: Event) {
      const form = event.target as HTMLFormElement;
      queueMicrotask(() => { if (!event.defaultPrevented && form.method?.toLowerCase() === 'post') form.dataset.inlineDirty = 'false'; });
    }
    function pop(event: PopStateEvent) {
      if (!forms().length) { current = location.href; return; }
      const destination = location.href; event.stopImmediatePropagation();
      history.pushState(null, '', current); ask(() => location.assign(destination));
    }
    document.addEventListener('input', dirty);
    document.addEventListener('change', dirty);
    document.addEventListener('click', click, true);
    document.addEventListener('submit', submit);
    window.addEventListener('activity:navigate', navigate);
    window.addEventListener('beforeunload', unload);
    window.addEventListener('popstate', pop, true);
    return () => {
      document.removeEventListener('input', dirty); document.removeEventListener('change', dirty);
      document.removeEventListener('click', click, true); document.removeEventListener('submit', submit);
      window.removeEventListener('activity:navigate', navigate); window.removeEventListener('beforeunload', unload);
      window.removeEventListener('popstate', pop, true);
    };
  }, [record]);
  return <dialog ref={dialog} className="ac-unsaved-dialog" aria-labelledby={id}>
    <h1 id={id}>Unsaved activity changes</h1><p>Keep editing, or discard your edits before leaving this activity.</p>
    <form method="dialog"><button type="button" autoFocus className="ac-button" onClick={() => dialog.current?.close()}>Keep editing</button>
      <button type="button" className="ac-button ac-button--quiet" onClick={() => {
        document.querySelectorAll<HTMLFormElement>('.ac-refined form[data-inline-dirty]').forEach(form => {
          const posting = form.closest<HTMLElement>('[data-posting-key]')?.dataset.postingKey;
          if (posting && form.dataset.inlineDirty === 'true') writeTabDraft(posting);
          form.dataset.inlineDirty = 'false';
        });
        dialog.current?.close(); const fn = pending.current; pending.current = null; fn?.();
      }}>Discard changes</button></form>
  </dialog>;
}
