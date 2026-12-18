// Only use account- and revision-scoped keys. Never store files or confirmations.
export function readTabDraft(key: string): Record<string, string[]> | undefined {
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return;
    const { expires, fields } = JSON.parse(raw);
    if (expires > Date.now() && fields && Object.values(fields).every(
      values => Array.isArray(values) && values.every(value => typeof value === 'string'))) return fields;
    sessionStorage.removeItem(key);
  } catch { /* Explicit saves still work without browser storage. */ }
}

export function writeTabDraft(key: string, fields?: Record<string, string[]>) {
  try {
    if (fields) sessionStorage.setItem(key, JSON.stringify({ expires: Date.now() + 8 * 3600000, fields }));
    else sessionStorage.removeItem(key);
    return true;
  } catch {
    return false;
  }
}
