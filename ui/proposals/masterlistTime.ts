const date = new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeZone: 'Asia/Manila' });
const timestamp = new Intl.DateTimeFormat('en', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila',
});

function format(value: string | null | undefined, formatter: Intl.DateTimeFormat) {
  if (!value) return 'Not recorded';
  const utc = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : `${value}Z`;
  return formatter.format(new Date(utc));
}

export const masterlistDate = (value?: string | null) => format(value, date);
export const masterlistTime = (value?: string | null) => format(value, timestamp);
