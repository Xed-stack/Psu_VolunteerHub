import { useEffect, useLayoutEffect, useRef, useState } from 'react';

/** Keep the current screen mounted when only its selected record or detail tab changes. */
export function useInlineNavigation(root: HTMLElement | null, keys: string[], content: unknown) {
  const [revision, setRevision] = useState(0);
  const pendingScroll = useRef<{ x: number; y: number } | null>(null);
  useLayoutEffect(() => {
    if (!pendingScroll.current) return;
    window.scrollTo({ left: pendingScroll.current.x, top: pendingScroll.current.y, behavior: 'instant' });
    pendingScroll.current = null;
  }, [content]);
  const keyList = keys.join(',');
  useEffect(() => {
    if (!root) return;
    const allowed = new Set(keyList.split(','));
    function click(event: MouseEvent) {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const link = (event.target as Element).closest<HTMLAnchorElement>('a[href]');
      if (!link || link.hasAttribute('download') || (link.target && link.target !== '_self')) return;
      const current = new URL(location.href);
      const next = new URL(link.href, current);
      if (next.origin !== current.origin || next.pathname !== current.pathname) return;
      const scope = content as { year?: number; quarter?: number; tab?: string; campus_id?: number | null; scope?: { campus_id?: number | null } } | null;
      const campus = scope?.campus_id ?? scope?.scope?.campus_id;
      const defaults: Record<string, unknown> = { year: scope?.year, quarter: scope?.quarter,
        tab: scope?.tab ?? (current.pathname === '/workspaces/reports' ? 'reports' : undefined), campus_id: campus, campus };
      const changed = [...new Set([...current.searchParams.keys(), ...next.searchParams.keys()])]
        .filter(key => current.searchParams.getAll(key).join('\0') !== next.searchParams.getAll(key).join('\0'))
        .filter(key => !(key === 'view' && !current.searchParams.has(key) && next.searchParams.get(key) === 'react'))
        .filter(key => !(!current.searchParams.has(key) && defaults[key] != null && next.searchParams.get(key) === String(defaults[key])));
      if (!changed.length || changed.some(key => !allowed.has(key))) return;
      event.preventDefault();
      if (root?.querySelector('form[data-inline-dirty="true"]') && !window.confirm('Leave this record? Unsaved changes will be lost.')) return;
      pendingScroll.current = link.dataset.inlineScroll === 'restore' ? null : { x: window.scrollX, y: window.scrollY };
      history.pushState(null, '', next);
      setRevision(value => value + 1);
    }
    function dirty(event: Event) {
      const form = (event.target as Element).closest<HTMLFormElement>('form');
      if (form?.method.toLowerCase() === 'post' && form.dataset.managedDirty !== 'true') form.dataset.inlineDirty = 'true';
    }
    const pop = () => setRevision(value => value + 1);
    const cancelRestore = () => { pendingScroll.current = null; };
    root.addEventListener('click', click);
    root.addEventListener('input', dirty);
    root.addEventListener('change', dirty);
    window.addEventListener('popstate', pop);
    window.addEventListener('wheel', cancelRestore, { passive: true });
    window.addEventListener('touchmove', cancelRestore, { passive: true });
    window.addEventListener('keydown', cancelRestore);
    window.addEventListener('pointerdown', cancelRestore);
    return () => {
      root.removeEventListener('click', click);
      root.removeEventListener('input', dirty);
      root.removeEventListener('change', dirty);
      window.removeEventListener('popstate', pop);
      window.removeEventListener('wheel', cancelRestore);
      window.removeEventListener('touchmove', cancelRestore);
      window.removeEventListener('keydown', cancelRestore);
      window.removeEventListener('pointerdown', cancelRestore);
    };
  }, [root, keyList, content]);
  return revision;
}
