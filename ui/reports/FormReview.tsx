import { useState } from 'react';
import { PdfPreview } from '../shared/PdfPreview';
import type { ReportSelection } from './main';

export type SourceReview = {
  url: string;
  pdf: boolean;
  values?: Record<string, string>;
  ratings?: (number | null)[];
  responses?: number | null;
  score?: number | null;
  rating?: string | null;
};

export const formNumbers: Record<string, string> = {
  proposal: '1.1', post_evaluation: '1.2', terminal_report: '1.4', client_survey: '1.5',
};

export function ratingNote(source?: SourceReview) {
  if (!source) return '';
  if (source.ratings) {
    const missing = source.ratings.filter(value => value == null).length;
    if (!source.ratings.length) return 'Check ratings in the file';
    return missing ? `${missing} unclear or blank ratings` : `${source.ratings.length} ratings read`;
  }
  if ('rating' in source) {
    if (source.score == null || !source.rating) return 'Check missing score or rating';
    if (!source.values?.survey_summary) return 'Check score and percentage';
    return source.rating + ' individual rating';
  }
  return '';
}

export function FormReview({ report, kind, sourceId }: {
  report: ReportSelection; kind: string; sourceId: string;
}) {
  const [preview, setPreview] = useState(false);
  const source = report.form_reviews?.[sourceId];
  if (!source) return null;
  const title = report.form_labels[kind];
  const values = kind === 'proposal' && report.expected_sources?.length === 1
    ? report.expected_defaults : source.values;
  return <div className="cr-file-review">
    <div>
      {source.pdf && <button type="button" className="reports-button" aria-expanded={preview}
        onClick={() => setPreview(!preview)}>{preview ? 'Hide PDF' : 'Preview PDF'}</button>}
      <a href={source.url} target="_blank" rel="noopener noreferrer">
        {source.pdf ? 'Open PDF in new tab' : 'Download Word document'}
      </a>
      {preview && source.pdf && <PdfPreview title={title} url={source.url} />}
    </div>
    <div>
      <strong>{kind === 'proposal' ? 'Planned results' : 'Verified source'}</strong>
      {source.ratings && <p>{source.ratings.map((value, index) =>
        `Item ${index + 1}: ${value ?? 'Check'}`).join(' · ')}</p>}
      {'score' in source && <p>Score {source.score == null ? 'unavailable' : `${source.score}/50`} · Rating {source.rating || 'unavailable'} · Responses {source.responses ?? 'not recorded'}</p>}
      {values && Object.entries(values).map(([key, value]) =>
        <p key={key}><strong>{key.replaceAll('_', ' ')}</strong> {value}</p>)}
      {!Object.keys(values || {}).length && <p>Review the original document for details.</p>}
    </div>
  </div>;
}
