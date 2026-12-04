import { createRoot } from 'react-dom/client';
import { PdfPreview } from '../shared/PdfPreview';

const element = document.getElementById('pdf-document-preview');
if (element?.dataset.url) createRoot(element).render(
  <PdfPreview url={element.dataset.url} title={element.dataset.title || 'Document preview'} />,
);
