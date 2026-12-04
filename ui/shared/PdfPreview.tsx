import { useEffect, useRef, useState } from 'react';
import './pdf-preview.css';

export function PdfPreview({ url, title }: { url: string; title: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(0);
  const [text, setText] = useState('');
  const [status, setStatus] = useState('Loading document…');
  const [failed, setFailed] = useState(false);
  useEffect(() => { setPage(1); setPages(0); }, [url]);
  useEffect(() => {
    let cancelled = false;
    let destroy: (() => void) | undefined;
    let cancelRender: (() => void) | undefined;
    setStatus('Loading document…');
    setFailed(false);
    setText('');
    (async () => {
      const pdfjs = await import('pdfjs-dist');
      const worker = await import('pdfjs-dist/build/pdf.worker.min.mjs?url');
      if (cancelled) return;
      pdfjs.GlobalWorkerOptions.workerSrc = worker.default;
      const loading = pdfjs.getDocument({ url });
      destroy = () => { void loading.destroy(); };
      const document = await loading.promise;
      if (cancelled) return;
      setPages(document.numPages);
      const content = await document.getPage(Math.min(page, document.numPages));
      if (cancelled || !canvas.current) return;
      const viewport = content.getViewport({ scale: 1.5 });
      const target = canvas.current;
      target.width = Math.ceil(viewport.width);
      target.height = Math.ceil(viewport.height);
      const rendering = content.render({ canvas: target, viewport });
      cancelRender = () => rendering.cancel();
      await rendering.promise;
      const extracted = await content.getTextContent();
      if (cancelled) return;
      setText(extracted.items.map(item => 'str' in item ? item.str : '').join(' '));
      setStatus(`Page ${page} of ${document.numPages}`);
    })().catch(() => {
      if (!cancelled) {
        setFailed(true);
        setStatus('Preview unavailable. Open or download the document to review it.');
      }
    });
    return () => { cancelled = true; cancelRender?.(); destroy?.(); };
  }, [url, page]);
  return <section className="pdf-preview" aria-label={title}>
    <div className="pdf-preview-controls">
      <button type="button" disabled={page <= 1} onClick={() => setPage(value => value - 1)}>Previous page</button>
      <p role="status">{status}</p>
      <button type="button" disabled={!pages || page >= pages} onClick={() => setPage(value => value + 1)}>Next page</button>
    </div>
    <canvas ref={canvas} role="img" aria-label={`${title}, page ${page}`} hidden={failed}>Document preview. Use the page text or open the PDF.</canvas>
    {text && <details><summary>Read page text</summary><p>{text}</p></details>}
    <a href={url} target="_blank" rel="noopener noreferrer">Open PDF in a new tab</a>
  </section>;
}
