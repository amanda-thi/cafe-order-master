const dateTimeFormatter = new Intl.DateTimeFormat('id-ID', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

const dateFormatter = new Intl.DateTimeFormat('id-ID', {
  weekday: 'short',
  day: 'numeric',
  month: 'short',
});

const shortDateFormatter = new Intl.DateTimeFormat('id-ID', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
});

function parse(value) {
  if (!value) return null;
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** e.g. "22 Des 2026, 16.30" */
export function formatDateTime(value) {
  const date = parse(value);
  return date ? dateTimeFormatter.format(date) : '—';
}

/** e.g. "Sel, 22 Des" for chart axes. */
export function formatChartDay(value) {
  const date = parse(value);
  return date ? dateFormatter.format(date) : String(value ?? '');
}

/** e.g. "22 Des 2026" for date-only strings (YYYY-MM-DD). */
export function formatDate(value) {
  if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const [year, month, day] = value.split('-').map(Number);
    return shortDateFormatter.format(new Date(year, month - 1, day));
  }
  const date = parse(value);
  return date ? shortDateFormatter.format(date) : '—';
}
